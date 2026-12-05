# Foundational Tasks: Q&A, Summarization, Classification, Extraction, and Content Generation

Spring AI Core provides unified APIs for Spring Boot applications to send requests to language models and receive results. Once a `ChatModel` is configured with an appropriate provider, the application can use the same approach for question answering, text summarization, request classification, structured data extraction, and generating new content.

This lesson focuses on five common tasks and how to implement them using `ChatClient`, `Prompt`, `PromptTemplate`, and `ChatResponse`. This serves as the foundation for working with streaming, structured output, multimodality, and different providers in Spring AI.

After this lesson, you will be able to:

- Distinguish the roles of `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`.
- Build prompts with clear instructions and parameterized inputs.
- Choose the appropriate invocation style for each task: returning text or mapping results to DTOs.
- Validate, handle errors for, and evaluate model-generated results.

## 1. Core APIs Behind an AI Task

An AI request typically goes through these steps: the application normalizes the input, builds a prompt, sends the prompt to the model, receives a response, and validates the result before using it in business logic.

```mermaid
flowchart LR
    A["Application input"] --> B["Validate and normalize"]
    B --> C["Prompt / PromptTemplate"]
    C --> D["ChatClient"]
    D --> E["ChatModel and provider"]
    E --> F["ChatResponse"]
    F --> G["Read content or map DTO"]
    G --> H["Validate result"]
    H --> I["Return or process business logic"]
```

The main components have distinct roles:

| Component | Role | When to Use |
|---|---|---|
| `ChatModel` | Low-level abstraction representing the configured provider's chat model. | When you need to call the model directly with a `Prompt` or need low-level flow control. |
| `ChatClient` | High-level fluent API that makes building prompts and reading results convenient. | Most AI calls inside application services. |
| `Prompt` | Wraps the messages sent to the model, usually including system instructions and user content. | When constructing explicit requests or calling `ChatModel` directly. |
| `PromptTemplate` | Parameterized prompt template for reuse across multiple input datasets. | When the same task is executed for many questions or documents. |
| `ChatResponse` | Complete response from the model, including generated content and accompanying metadata. | When you need to inspect generations, finish info, usage, or response metadata. |

With `ChatClient`, `call().content()` is a concise way to retrieve text content. When more complete information is needed, you can retrieve `ChatResponse` via the corresponding `ChatClient` response API. At the lower level, `ChatModel.call(Prompt)` returns a `ChatResponse`; the content is typically found in the generation's output.

Example of calling a model directly with a prompt:

```java
Prompt prompt = new Prompt(
    new UserMessage("Explain dependency injection in Spring with a short example.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

In typical applications, `ChatClient` helps separate prompt construction from model-invocation details:

```java
String answer = chatClient.prompt()
    .system("You are a Spring technical assistant. Answer in English, clearly and accurately.")
    .user("What is a Spring Bean?")
    .call()
    .content();
```

The concrete provider is determined by the application's Spring AI configuration. Thanks to this abstraction, business code can keep a similar invocation style when changing providers, though quality, feature support, token limits, costs, and error handling still depend on the selected model/provider.

## 2. Prompt Design Across the Five Tasks

A prompt is part of application design. A useful prompt should clearly specify:

1. **Role and goal:** what task the model is performing.
2. **Context:** what information it is allowed to use to answer.
3. **Input:** the user data or document to process.
4. **Constraints:** language, length, scope, and what to avoid.
5. **Output format:** plain text, list, JSON, or a specific structure.

Do not assemble dynamic data through ad-hoc string concatenation. Use variables in prompt templates for readability, testability, and maintainability:

```java
PromptTemplate template = new PromptTemplate("""
    Answer the following question in English.
    If the context does not contain information to conclude, state that clearly.

    Context:
    {context}

    Question:
    {question}
    """);

Prompt prompt = template.create(Map.of(
    "context", context,
    "question", question
));

ChatResponse response = chatModel.call(prompt);
```

With `ChatClient`, variables can be declared directly inside the message content:

```java
String result = chatClient.prompt()
    .user(user -> user.text("""
        Explain the following term for a beginner:
        {term}
        Use at most three paragraphs and include one example.
        """).param("term", term))
    .call()
    .content();
```

Content inside a user message must be treated as input data. Wrapping data in delimiters or tags such as `<document>` can make the prompt easier to follow, but by itself it is not a security defense against prompt injection. Do not allow document content to override system instructions, and do not put secrets, API keys, or unnecessary personal data into prompts.

## 3. Context-Grounded Question Answering

Question answering takes a question and returns a natural-language answer. It is the simplest task in terms of API usage, yet you must clearly define the information source the model is permitted to use.

If you send only the question, the model may rely on its pre-trained knowledge and produce a plausible-sounding answer that does not match your application's private data. When answers must follow your documents or business data, include relevant context in the prompt or pair it with a retrieval mechanism such as Retrieval-Augmented Generation (RAG). Never assume the model inherently knows what is in your application's database.

```java
public String answerQuestion(String question, String context) {
    return chatClient.prompt()
        .system("""
            You are a user support assistant.
            Use only the provided context to answer questions about the system.
            If the context is insufficient, clearly state what information is missing.
            Do not fabricate feature names, figures, or policies.
            """)
        .user(user -> user.text("""
            Context:
            <context>
            {context}
            </context>

            Question:
            {question}
            """)
            .param("context", context)
            .param("question", question))
        .call()
        .content();
}
```

In practice, `context` should be bounded in length and contain only relevant excerpts. If data comes from multiple sources, the application should preserve source identifiers so citations can be displayed or answers traced. The model's answer does not replace access control checks: retrieve and place into the prompt only data the current user is authorized to view.

## 4. Text Summarization

Summarization turns a long document into shorter content. Before invoking the model, identify the target reader, desired length, and key information to retain. An executive summary may emphasize decisions and risks; an engineering summary may need root causes, execution steps, and technical details.

```java
public String summarize(String document) {
    return chatClient.prompt()
        .system("""
            You are a technical editor.
            Summarize only information present in the document.
            Preserve proper names, numbers, and timestamps.
            Do not infer or add new facts.
            """)
        .user(user -> user.text("""
            Summarize the following document in English:
            - Length of about 5 bullet points.
            - State the purpose, main points, decisions, and action items if any.
            - If the document does not mention an item, do not add it yourself.

            Document:
            <document>
            {document}
            </document>
            """).param("document", document))
        .call()
        .content();
}
```

Documents exceeding the model's context limit must be processed before sending. You can split the document into chunks, summarize each chunk, and then synthesize the summaries; however, synthesis can lose details or introduce false links between sections. For important documents, keep track of the provenance of each part and verify the summary against the original text.

## 5. Content Classification

Classification maps an input to a predefined set of labels—for example, classifying a ticket as `BILLING`, `TECHNICAL`, `ACCOUNT`, or `OTHER`. Because the application usually branches business logic on the result, structured output is more convenient than free-form prose.

Declare a DTO for the result:

```java
public record TicketClassification(
    String category,
    String reason
) {}
```

Call the model and request mapping the result:

```java
public TicketClassification classifyTicket(String ticketText) {
    return chatClient.prompt()
        .system("""
            You classify support requests.
            Choose only one label: BILLING, TECHNICAL, ACCOUNT, OTHER.
            category must contain exactly one label from the list.
            reason briefly explains why based on the ticket content.
            If information is insufficient, choose OTHER and state the reason.
            """)
        .user(user -> user.text("""
            Classify the following ticket:
            <ticket>
            {ticket}
            </ticket>
            """).param("ticket", ticketText))
        .call()
        .entity(TicketClassification.class);
}
```

`entity(TicketClassification.class)` instructs Spring AI to convert the response into the declared Java type. Structured output capability still depends on the configured model, provider, and converter. The application must still verify that `category` belongs to the valid label set before using it to route tickets. Never let an arbitrary string from the model directly decide access control, payments, or high-impact actions.

If the label set is stable, include clear definitions and examples for each label in the prompt. Labels with close meanings need explicit distinguishing rules. With real-world data, track misclassification rates per label rather than looking only at overall accuracy.

## 6. Data Extraction from Text

Extraction turns information mentioned in text into structured fields. For example, from a contact inquiry, the application might extract name, email, and phone number to populate a form.

```java
public record ContactData(
    String fullName,
    String email,
    String phone,
    List<String> missingFields
) {}
```

```java
public ContactData extractContact(String text) {
    return chatClient.prompt()
        .system("""
            Extract contact details explicitly appearing in the text.
            Do not guess or fill in missing values.
            Fields absent from the text must be null.
            missingFields lists the names of fields not found.
            """)
        .user(user -> user.text("""
            Extract fullName, email, and phone from the following content:
            <message>
            {text}
            </message>
            """).param("text", text))
        .call()
        .entity(ContactData.class);
}
```

After mapping the DTO, the application must validate the data according to business rules. For example: validate email format, normalize phone numbers, and confirm required fields. A syntactically valid value can still be unfaithful to the source text; for critical workflows, store the source excerpt or offset as evidence for each field.

Do not treat `null`, an empty string, and an absent field as the same state if the business logic needs to distinguish them. Define clear conventions and validate results before writing to a database.

## 7. Generating New Content

Content generation creates new text tailored to a given goal, audience, and tone. Common examples include email drafts, product descriptions, FAQ entries, or user guides.

```java
public String draftReply(String request, String tone) {
    return chatClient.prompt()
        .system("""
            You help draft replies for staff.
            Do not promise timelines, prices, policies, or outcomes that were not provided.
            If critical facts are missing, mark [NEEDS CONFIRMATION].
            Generate only a draft for a human to review before sending.
            """)
        .user(user -> user.text("""
            Draft a reply in English.
            Tone: {tone}
            Request and provided information:
            <request>
            {request}
            </request>
            Keep it concise, polite, and on point.
            """)
            .param("tone", tone)
            .param("request", request))
        .call()
        .content();
}
```

Prompts should specify the reader, goal, tone, length, and output format. If generated content will appear publicly or be sent to customers, require review by an accountable human. Never send automatically solely because the AI call succeeded.

## 8. Organizing Shared Services

The examples above can be grouped into a Spring service. Spring AI auto-configuration provides `ChatClient.Builder` once the application declares the appropriate starter and model configuration. Align Spring AI versions via the BOM and choose the right starter for the provider used by your project.

```java
@Service
public class AiTaskService {

    private final ChatClient chatClient;

    public AiTaskService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    // Place answerQuestion, summarize,
    // classifyTicket, extractContact, and draftReply methods here.
}
```

In larger applications, each task group can be split into separate services to manage prompts, DTOs, output checks, and error policies independently. If multiple tasks share instructions, define constants or versioned prompt configurations; prompt changes can alter behavior and should be reviewed like business logic changes.

## 9. Streaming and Complete Responses

For long content-generation tasks, streaming lets the application receive partial results while the model is generating. The `ChatClient` API can return a content stream:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Write a short guide on how to create a REST controller in Spring Boot.")
    .stream()
    .content();
```

The application can forward chunks to the UI via an appropriate streaming mechanism. Handle cases where the stream terminates abnormally, the client disconnects, or the provider returns an error mid-stream. Content received before an error is not guaranteed to form a complete answer.

If you need to inspect metadata rather than just content, keep the response as a `ChatResponse`. Metadata helps observe the model used, finish reason, and token counts depending on what the provider supplies. Not every provider returns all metadata fields.

## 10. Error Handling, Security, and Cost

A model call can fail due to misconfiguration, invalid credentials, rate limits, quota exhaustion, timeouts, network errors, a model lacking a requested feature, or a response that cannot be converted into a DTO.

Classify errors by recoverability:

- **Configuration or authentication errors:** fix the configuration/secret; retries rarely resolve these.
- **Rate-limit or transient errors:** may be retried with backoff and bounded attempts; respect provider retry hints if present.
- **Timeouts or disconnections:** set appropriate timeouts, record status, and consider controlled retries.
- **Formatting or validation errors:** inspect the prompt, converter, and response; do not blindly resend repeatedly.
- **Business errors:** return an actionable status to the caller, or ask the user to provide additional data.

Principles to maintain in services:

1. Validate inputs and limit text size before calling the model.
2. Store API keys in a secret manager or environment variables; never hardcode them or write secrets to logs.
3. Minimize personal data sent to the provider; mask or strip unnecessary fields.
4. Treat model-returned content as untrusted data. Escape when rendering HTML, use prepared statements for SQL, and never execute generated commands.
5. Validate DTOs, enums, lengths, and business constraints before persisting data or triggering actions.
6. Bound timeouts, retry counts, and token consumption; track costs per task.

Falling back to another provider or model can improve availability, though results may differ in format, quality, and behavior. Test the fallback path separately rather than assuming two models are equivalent.

## 11. Testing and Evaluating Results

Do not test AI tasks by requiring the output string to match a sample answer verbatim. Natural-language output can vary across runs, even with the same prompt. Instead, verify the properties required by the business:

| Task | Suggested Test Criteria |
|---|---|
| Q&A | Answer relies on context; states clearly when data is missing; does not disclose out-of-permission info. |
| Summarization | Preserves accurate figures and main points; does not invent facts; stays within acceptable length bounds. |
| Classification | Label always belongs to the allowed set; measure accuracy and per-label confusion rates. |
| Extraction | Fields match the source; missing values follow conventions; DTO passes validation. |
| Generation | Matches target audience and tone; makes no unprovided promises or claims; includes human review where needed. |

An evaluation suite should include representative cases for normal data, missing data, long inputs, ambiguous content, special characters, and inputs attempting to steer the model against its task. For classification, track precision, recall, and the confusion matrix per label. For extraction, compare each field against ground truth. For Q&A and summarization, combine automated checks with human review on sample datasets.

In unit tests, replace the AI-calling layer with a fake collaborator or mock to verify business flows, validation, and error handling. Reserve integration tests for calling real models/providers; keep them separate from routine test runs because they consume time, tokens, and cost. Store sample prompts with versions so you can compare across model or prompt changes.

Low temperature can make outputs steadier on some models, but it does not guarantee identical results across runs. Temperature and other generation parameters depend on the provider/model. Whenever upgrading a model version, editing a prompt, or switching providers, re-run the evaluation suite before release.

## 12. Practice Exercise

Build a service that handles customer support inquiries and provides five functions:

1. Answer a question based on a provided FAQ snippet.
2. Summarize ticket content into at most five bullet points.
3. Classify the ticket into one of four defined labels.
4. Extract name, email, and phone number if present.
5. Generate a draft reply with a polite tone.

After implementing, add validation for inputs and DTOs, handle provider timeouts/errors, and write a test suite with sample data. Run the same input multiple times to observe output variance. Finally, change the prompt or model and compare quality, latency, and token usage.

## 13. Key Takeaways

- `ChatClient` is the convenient choice for most chat calls; `ChatModel` and `Prompt` are useful when lower-level control is needed.
- Q&A requires a trusted context source; models do not automatically have access to business data.
- Summarization requires clear constraints on what content must be preserved and what must not be inferred.
- Classification and extraction should use DTOs/structured output followed by application-level validation rules.
- Generated content is a draft that must be evaluated before use in critical workflows.
- AI calls must be guarded with validation, secret management, cost limits, error handling, and business-aligned testing.
