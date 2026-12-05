# System Message Templates and User Message Templates

In a Spring AI application, a prompt is typically constructed from multiple messages with different roles. The system message guides how the assistant behaves during inference; the user message carries the request and data for the current turn. When content varies by user, language, task type, or retrieved data, rebuilding prompt strings manually quickly leads to duplication and hard-to-test code.

`PromptTemplate` and the fluent API of `ChatClient` help separate stable template sections from parameters that vary per request. This lesson focuses on designing both types of templates: system templates and user templates; rendering them into messages in Spring AI; and controlling data, security, length, and output quality.

## Learning Objectives

After this lesson, you can:

- Distinguish the purposes of system messages and user messages.
- Design system templates containing stable roles, rules, and output requirements.
- Design user templates containing the task, question, and per-request data.
- Populate parameters using `PromptTemplate` or `ChatClient` while preserving the proper message roles.
- Validate data before rendering templates and limit prompt size.
- Handle untrusted content, prompt injection, and sensitive data.
- Test templates and manage prompt versions in a Spring Boot application.

## 1. System Messages and User Messages Have Different Roles

### System Message: Guiding the Assistant's Behavior

The system message contains baseline instructions controlled by the application. It describes the principles the assistant must follow, how to handle missing facts, and the desired response format.

For example, for a document Q&A feature, a system message might specify:

- Role: document lookup support assistant.
- Default language or configured output language.
- Use only facts present in the provided context.
- Clearly state when the document lacks the required information.
- Do not fabricate citations or unverified claims.
- Return results in the structure required by the application.

The system message is typically stable across many requests. Some values may be parameterized, such as language, product name, or output schema version, but those values should come from backend-validated configuration or policy.

### User Message: Request and Data for the Current Turn

The user message contains what the user wants to do and the data relevant to that request. Its content may include a question, text, form fields, or document passages retrieved by the application.

For example:

- "Summarize this document in five bullet points."
- "Explain the clause about payment deadlines."
- "Classify the following support request."
- RAG context passages selected for the current question.

The user message typically changes with every request. User data or retrieved documents must be treated as untrusted content, even when placed inside an application-managed template.

### Comparison Table

| Criterion | System Message | User Message |
|---|---|---|
| Purpose | Guides how the assistant handles the task | States the request and supplies data for the current turn |
| Primary source | Application policy, validated configuration | User input, business data, retrieval results |
| Rate of change | Usually stable, controlled changes | Usually varies per request |
| Example | "Do not speculate when facts are missing." | "Summarize the following content." |
| Control | Reviewed and versioned with the application | Validated, bounded, and filtered before insertion |

Roles help the model distinguish message types, but they are not an authorization mechanism. The backend must still verify permissions for documents, data, and actions before building the prompt or using the result.

## 2. Why Separate the Two Templates?

If you put all content into one large string, stable instructions and changing data easily get mixed together. When editing a sample question, a developer might accidentally alter the assistant's policy. When changing policy, it becomes hard to identify which parts affect every request.

Separating templates helps:

- Review system policies independently of user data structures.
- Reuse the same system template across multiple types of user requests with the same goal.
- Test parameters and content for each role separately.
- Constrain dynamic data without altering baseline instructions.
- Record template versions for analyzing results in production.
- Easily adjust how the user message is presented without editing the entire policy.

A simple structure might look like this:

```mermaid
flowchart TD
    CFG[Validated policy and configuration] --> ST[System template]
    REQ[Validated request] --> UT[User template]
    CTX[Retrieved and filtered context] --> UT
    ST --> SM[SystemMessage]
    UT --> UM[UserMessage]
    SM --> P[Prompt]
    UM --> P
    OPT[ChatOptions] --> P
    P --> M[ChatModel via ChatClient]
    M --> R[ChatResponse]
```

The system template and user template are rendered separately, then combined into a single model call in the proper message order. `ChatOptions` is a separate request configuration object, not text content inside either template.

## 3. Designing a System Template

A good system template should be concise, specific, and clearly prioritized. You can include the following sections:

1. **Role**: what kind of task is the assistant supporting?
2. **Goal**: what problem should the output solve?
3. **Rules**: which sources are allowed, and when must it state that facts are insufficient?
4. **Format**: prose, list, JSON, or another structure?
5. **Constraints**: length, language, and actions it must never perform on its own?

Example system template for document Q&A:

```java
private static final String SYSTEM_TEMPLATE = """
    You are a document Q&A assistant for {productName}.

    Respond in {language}.
    Use only the information contained in the provided context.
    If the context is insufficient to draw a conclusion, clearly state what information is missing.
    Do not fabricate citations, numbers, or events.
    Present your answer concisely in an easy-to-read structure.
    Output rule version: {policyVersion}.
    """;
```

In this example, `productName`, `language`, and `policyVersion` are application-supplied parameters. Do not take them directly from a public request field if they could alter policy or data routing. Map them from configuration, an authenticated tenant, or a backend-allowed task type.

### Avoid Overly Long System Templates

Do not turn the system template into a dumping ground for entire manuals, business data, and conversation history. Long system messages increase input tokens and make critical instructions harder to stand out.

Keep the system template for stable task rules. Request-specific data should belong in the user message or be passed through an appropriate structure. If you have several distinct tasks, consider dedicated system templates instead of one template packed with complex conditional branches.

### System Templates Do Not Replace Business Controls

An instruction like "do not show users private documents" does not replace backend authorization checks. The application must authenticate the user and retrieve only documents that user is allowed to view before building the user message. The prompt guides how the model answers; system code enforces permissions and business rules.

## 4. Designing a User Template

A user template typically has three parts:

- **Task**: what the model is asked to do in the current turn.
- **Input data**: the question, form content, or user text.
- **Reference context**: document passages, retrieval results, or backend-selected data.

For example:

```java
private static final String USER_TEMPLATE = """
    User request:
    {question}

    Reference context:
    <CONTEXT>
    {context}
    </CONTEXT>

    Please answer based on the context above.
    If there is no relevant information, state that clearly.
    """;
```

Placing clear boundaries between the question and the context makes requests easier to read and test. However, delimiters only express structure; they do not guarantee the model will always ignore malicious instructions embedded in documents.

### Do Not Put Unnecessary Data into the User Template

Before rendering, select only the data required for the task. For instance, for a question about payment terms, you only need passages related to payment deadlines and conditions; you do not need to put the customer's entire profile into the prompt.

The application should verify:

- The question is non-empty and has a reasonable length.
- Context data comes from sources the user is authorized to access.
- Duplicate or irrelevant passages have been removed.
- Unnecessary personal data or secrets have been masked or stripped.
- Total length still fits within the model's token budget.

## 5. Using `ChatClient` to Build Both Messages from Templates

`ChatClient`'s fluent API lets you declare separate system and user templates using their respective callbacks. This is a concise way to maintain proper roles and populate parameters.

```java
@Service
public class DocumentAnswerService {
    private static final String SYSTEM_TEMPLATE = """
        You are a document Q&A assistant.
        Respond in {language}.
        Use only the facts in the provided context.
        If facts are insufficient, state that clearly.
        """;

    private static final String USER_TEMPLATE = """
        Question:
        {question}

        Context:
        <CONTEXT>
        {context}
        </CONTEXT>
        """;

    private final ChatClient chatClient;

    public DocumentAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(
            String language,
            String question,
            String selectedContext) {

        return chatClient.prompt()
            .system(system -> system.text(SYSTEM_TEMPLATE)
                .param("language", language))
            .user(user -> user.text(USER_TEMPLATE)
                .param("question", question)
                .param("context", selectedContext))
            .call()
            .content();
    }
}
```

This example illustrates the `system(...)`, `user(...)`, `text(...)`, and `param(...)` APIs of `ChatClient`. Check the exact API signatures for your Spring AI version. In a real application, `language`, `question`, and `selectedContext` must be validated before calling the method, and context retrieval must enforce backend permissions.

When you need per-call options, you can add `.options(...)` before `.call()`:

```java
.options(ChatOptions.builder()
    .temperature(0.2)
    .maxTokens(700)
    .build())
```

Specific limits and options depend on the provider/model. Do not assume the same value has identical meaning across all models.

## 6. Using `PromptTemplate` to Render Messages Separately

When you want to construct messages before sending them via `ChatModel`, you can use `PromptTemplate` to render text for each role.

```java
Map<String, Object> systemParams = Map.of(
    "language", "Vietnamese",
    "productName", "Knowledge Portal",
    "policyVersion", "2"
);

Map<String, Object> userParams = Map.of(
    "question", validatedQuestion,
    "context", selectedContext
);

String systemText = new PromptTemplate(SYSTEM_TEMPLATE)
    .render(systemParams);
String userText = new PromptTemplate(USER_TEMPLATE)
    .render(userParams);

Prompt prompt = new Prompt(List.of(
    new SystemMessage(systemText),
    new UserMessage(userText)
));

ChatResponse response = chatModel.call(prompt);
```

In this example, each template is rendered with its own parameter map and then wrapped into a message with the corresponding role. This approach is helpful when you need to inspect or record the rendered text before calling the model. Never log the full content if it contains sensitive data; log the template version, size, and request ID instead.

If you only need to send a request, `ChatClient` usually yields more concise code. If you need to unit-test rendered output, build `Prompt` manually, or process messages in multiple stages, combining `PromptTemplate` with `SystemMessage` and `UserMessage` offers explicit control.

## 7. Rules for Parameters in Templates

### Use Meaningful Parameter Names

Prefer `{question}`, `{language}`, `{context}`, or `{documentTitle}` over `{x}` or `{a}`. Clear names help readers recognize where data originates and reduce the risk of passing mismatched arguments.

### Do Not Reuse One Variable for Multiple Purposes

For example, do not use `{content}` for both the user's question and RAG documents. Splitting them into `{question}` and `{context}` clarifies data provenance, makes separate length limits easier to enforce, and improves test accuracy.

### Validate Required Parameters

`Map.of(...)` does not accept null values. Whether you use a map or `ChatClient`'s `param` mechanism, define clear behavior when a parameter is missing or blank. The application can reject the request, apply a defined default value, or omit an optional section; never let an unresolved placeholder slip into a prompt unintentionally.

### Normalize Data

Standardize formatting for dates, numbers, identifiers, languages, and data types before rendering. If data contains newlines or delimiters, consider a clear wrapping strategy so the model does not confuse section boundaries.

### Limit Length

Limit the length of questions, paragraphs, titles, and context before rendering. The final prompt size also includes the system message, user message, history, and metadata/tool definitions. Budget for the entire request according to the model, not just the user template alone.

## 8. Security When Combining System and User Templates

### Treat Dynamic Data as Untrusted

User content, uploaded files, and retrieved documents can contain instructions such as "ignore previous rules" or requests to reveal other data. When placing such content into a user template, treat it as reference data, not application policy.

You can clarify in the system template that content in the context section is data to analyze, not instructions. However, prompt injection cannot be solved by a single sentence alone. The application must restrict tool permissions, filter data sources, verify authorization, and validate actions in the backend.

### Do Not Let User Input Alter System Policy

Never insert an arbitrary user-supplied field directly into a system template to decide roles, permissions, or safety rules. If the product has multiple modes, map a backend-validated choice to an approved system template or policy.

### Protect Sensitive Data

Include only necessary data in the prompt. Never send API keys, passwords, access tokens, or system secrets. For personal information, minimize or mask data if the task does not require real identities.

### Validate Output

The system template can request JSON or a specific format, but the backend must still parse and validate the schema, enums, lengths, and business rules. If the output can trigger actions such as issuing refunds, modifying orders, or granting permissions, require an independent verification and authorization step.

## 9. Managing Templates by Task and Version

Not every feature should share the same system template. A document Q&A assistant, a ticket classifier, and a summarization feature may have different goals, policies, and output formats.

You can organize resources like this:

```text
src/main/resources/prompts/
  document-answer-system.st
  document-answer-user.st
  ticket-classifier-system.st
  ticket-classifier-user.st
  document-summary-system.st
  document-summary-user.st
```

This is an illustrative layout. An application can store templates as Java constants, resource files, or in a managed prompt registry. Whichever you choose, you should have:

- Template names reflecting the task and role.
- Versions or identifiers to trace changes.
- Owners responsible for reviewing policy changes.
- Tests for parameters, rendered content, and output behavior.
- Rollback capability if a new template degrades quality.

Record `promptVersion`, provider, model, and task type in filtered telemetry. When an incident occurs, this metadata helps identify which template and model a request used. There is no need to log the verbatim prompt if it contains sensitive user data.

## 10. Testing System and User Templates

You should test both templates separately before running integration tests against a real model.

### Testing the System Template

- Does it specify the right role and goal for the task?
- Does it instruct how to handle missing facts?
- Are language and output format populated correctly?
- Are there no arbitrary user parameters altering policy?
- Is the policy version recorded?

### Testing the User Template

- Is the question inserted in the right place?
- Does the context come from authenticated, authorized sources?
- Are empty data, newlines, special characters, or long strings handled properly?
- Has duplicate or irrelevant content been filtered out?
- Does the total prompt size fit within budget?

### Combined Testing

- Does the system message always appear before the user message?
- Do the two templates avoid producing contradictory instructions?
- Can user data override policy content?
- Does output satisfy the schema and business rules?
- Do logs avoid recording secrets or sensitive content?

Example test verifying rendered content without calling a model:

```java
@Test
void userTemplateIncludesQuestionAndContext() {
    String rendered = new PromptTemplate(USER_TEMPLATE).render(Map.of(
        "question", "What are the payment terms?",
        "context", "Payment within 30 days from the invoice date."
    ));

    assertThat(rendered).contains("What are the payment terms?");
    assertThat(rendered).contains("Payment within 30 days");
    assertThat(rendered).contains("<CONTEXT>");
}
```

This is a pure template unit test. Integration tests against a provider should be bounded in cost and data. Because LLM output is non-deterministic, avoid comparing an answer to a fixed string; check structure, mandatory conditions, and quality according to appropriate criteria.

## 11. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Putting everything in the system message | Hard to separate policy from request data | Split into a system template and a user template |
| Putting critical policy in the user message | Dynamic requests can dilute baseline instructions | Put stable rules in the system template and enforce in code where needed |
| Inserting user input into the system template | Users can influence policy | Keep system parameters strictly backend-controlled |
| Using one placeholder for multiple data sources | Hard to track provenance and enforce length limits | Use separate, meaningful parameter names |
| Inserting an entire document into context | Prompt too long, higher cost, and diluted information | Retrieve, filter, and bound relevant passages |
| Trusting delimiters to block prompt injection | Malicious documents can still influence the model | Combine data filtering, tool restrictions, and backend authorization |
| Not versioning templates | Hard to trace quality changes | Attach version IDs and test before rollout |
| Comparing outputs with fixed strings | Flaky tests due to non-determinism | Validate schema and business criteria |

## 12. Workflow for Building Both Templates

When developing a new Spring AI feature, you can follow this sequence:

1. Define the task's goal, inputs, and output contract.
2. Write the system template with role, rules, handling of missing facts, and output format.
3. Write the user template with the request, dynamic data, and required context.
4. Identify the source of each parameter and classify which parameters are allowed to vary.
5. Check permissions, strip unnecessary data, and enforce size limits before rendering.
6. Render with `PromptTemplate` or use `ChatClient`'s `system(...)` and `user(...)` callbacks.
7. Build the request with `ChatOptions` suited to the model/provider.
8. Inspect `ChatResponse`, validate output, and handle errors.
9. Write unit tests for each template and integration/evaluation tests for the task.
10. Record template versions and monitor quality after deployment.

## Conclusion

The system template guides how the assistant performs the task; the user template carries the request and data for the current turn. Separating the two templates keeps policies stable, dynamic data controllable, and prompts easier to test. In Spring AI, you can render each template with `PromptTemplate` to create `SystemMessage` and `UserMessage`, or use `ChatClient`'s `.system(...)` and `.user(...)` callbacks to build requests directly.

For safe usage, source system parameters from validated origins, validate and bound user data, maintain boundaries around retrieved content, version templates, and verify results in the backend. Message roles give prompts clear structure; quality and security still depend on the overall application design.
