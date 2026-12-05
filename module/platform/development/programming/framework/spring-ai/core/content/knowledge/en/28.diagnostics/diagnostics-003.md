# Diagnosing Wrong Prompts, Unreplaced Template Variables, and Lost Context

When a model gives a wrong answer or ignores data, the root cause can lie at several stages: the template was never rendered, an input variable was missing, content was misinterpreted as a placeholder, the prompt was built properly but lacked messages/context, or conversation history was not resent. You must determine whether the fault lies in prompt construction or in how the model processes the prompt before rewriting instruction text.

In Spring AI 2.1, `PromptTemplate` uses a `TemplateRenderer`; the default is `StTemplateRenderer`, based on StringTemplate. Default template variables use `{variable}` syntax. The renderer validates referenced variables and throws `IllegalStateException` by default if a variable is missing. `ChatClient` also uses this template mechanism for system text and user text. Placeholder substitution only builds prompt content; it does not automatically persist conversation history or retrieve application data.

## 1. Distinguishing Template Errors from Model Errors

An AI call typically passes through the following steps:

~~~mermaid
flowchart TD
    A[Request input] --> B[Normalize and validate data]
    B --> C[Map template variables]
    C --> D[PromptTemplate / TemplateRenderer]
    D --> E{Render succeeded?}
    E -- No --> F[Check placeholders and missing variables]
    E -- Yes --> G[Prompt with system/user/history/context]
    G --> H{Sufficient context?}
    H -- No --> I[Check memory, RAG, and messages]
    H -- Yes --> J[ChatModel / ChatClient]
    J --> K[ChatResponse]
    K --> L[Check content, metadata, and finish reason]
~~~

Classify the symptom first:

| Symptom | First Place to Check |
| --- | --- |
| `IllegalStateException` reporting missing variables | Template and input variable map |
| Final prompt still contains literal `{customerName}` | Renderer, delimiters, or rendering step |
| Prompt has the variable, but its value is empty | Input data, null/blank handling, and default rules |
| JSON inside the prompt is malformed or missing braces | Template delimiters and JSON content |
| Model does not know earlier questions | Message history / session memory |
| Model lacks internal document data | RAG/retrieval and the context variable |
| Model ignores part of a long input | Context window, token limits, or history filtering |

If rendering fails, no valid request was sent to the model. If rendering succeeds but the model answers without context, inspect the messages actually placed into `Prompt` and the history loaded for the request.

## 2. How PromptTemplate Substitutes Variables

`PromptTemplate` takes template text, finds variable expressions, and renders them using supplied data. Example:

~~~java
String templateText = """
    You are a customer support assistant.

    Customer: {customerName}
    Response language: {language}
    Question: {question}
    """;

PromptTemplate template = PromptTemplate.builder()
    .template(templateText)
    .build();

Map<String, Object> variables = Map.of(
    "customerName", "Alex Nguyen",
    "language", "en",
    "question", "I want to check the status of my order."
);

String rendered = template.render(variables);
~~~

The rendered content looks like:

~~~text
You are a customer support assistant.

Customer: Alex Nguyen
Response language: en
Question: I want to check the status of my order.
~~~

Variable names must match the keys in the map exactly. For example, `{customerName}` differs from `{customername}` and `{customer_name}`. There is no automatic conversion from camelCase to snake_case or implicit variable name inference.

### 2.1. Creating a Prompt to Call ChatModel

You can use `create(Map)` to render and build a `Prompt` in one step:

~~~java
PromptTemplate template = PromptTemplate.builder()
    .template("""
        Please answer the question from {customerName}.
        Question: {question}
        Context: {context}
        """)
    .build();

Prompt prompt = template.create(Map.of(
    "customerName", "Alex Nguyen",
    "question", "What is the exchange policy?",
    "context", "The customer purchased the item within the last 7 days."
));

ChatResponse response = chatModel.call(prompt);
~~~

If you need to inspect the text before sending it to the model, call `render(Map)` and create a `UserMessage` from the rendered string:

~~~java
String renderedText = template.render(variables);
Prompt prompt = new Prompt(new UserMessage(renderedText));
ChatResponse response = chatModel.call(prompt);
~~~

Choose a single prompt-creation path per request. Do not render once and then pass that string through another `PromptTemplate` with the same delimiters unintentionally; multi-pass rendering easily causes placeholders from an outer pass to be substituted unexpectedly.

### 2.2. Using Variables in ChatClient

`ChatClient` supports declaring templates directly in its fluent API:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user(user -> user
        .text("""
            Please answer the question from {customerName}.
            Question: {question}
            """)
        .param("customerName", "Alex Nguyen")
        .param("question", "How long do I have to exchange a product?")
    )
    .call()
    .content();
~~~

`param("customerName", ...)` supplies the value for `{customerName}` within that specific user template. If the template contains `{question}` but the code only passes `customerName`, the renderer will report `question` as missing under the default mode.

System messages can also use variables:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .system(system -> system
        .text("Reply in {language}, with a {tone} tone.")
        .param("language", "English")
        .param("tone", "clear and polite")
    )
    .user("Explain how Spring AI works.")
    .call()
    .content();
~~~

If the system template and user template have separate variables, pass the appropriate parameters on each message. Do not assume parameters on one template automatically populate the other.

If the prompt string is already complete and needs no placeholder replacement, you can use `NoOpTemplateRenderer`. This renderer returns the template verbatim; therefore placeholders such as `{question}` remain intact if the application expects them to be replaced. Do not use it for templates that rely on `.param(...)` or `render(Map)`.

## 3. Diagnosing Unreplaced Variables

Common error:

~~~text
java.lang.IllegalStateException:
Not all variables were replaced in the template.
Missing variable names are: [customerName, context]
~~~

This means the template references variables that have no values in the render data. With `StTemplateRenderer`, the default mode is `ValidationMode.THROW`.

### 3.1. Comparing Placeholders and Keys

Example template:

~~~java
String templateText = """
    Customer: {customerName}
    Order: {orderId}
    Question: {question}
    """;
~~~

Map missing `orderId`:

~~~java
Map<String, Object> variables = Map.of(
    "customerName", "Alex Nguyen",
    "question", "Has my order been shipped yet?"
);

String rendered = new PromptTemplate(templateText).render(variables);
~~~

To fix it, check each variable:

- Is the placeholder misspelled or using the wrong letter case?
- Does the map contain the exact key?
- Did a conditional code branch omit adding the variable for a certain business case?
- Was the variable renamed during a DTO or prompt-file refactor?
- Did the code call `render(Map)`, `create(Map)`, or `.param(...)` properly?
- Is a renderer with different delimiters than the template being used?

Standardize variable names using constants or a dedicated map-builder class instead of repeating raw string keys across multiple services.

### 3.2. Validating the Map Before Rendering

You can validate required variables in the application layer:

~~~java
private static String requireText(String name, String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(
            "Missing required data: " + name
        );
    }
    return value.trim();
}

Map<String, Object> variables = Map.of(
    "customerName", requireText("customerName", request.customerName()),
    "orderId", requireText("orderId", request.orderId()),
    "question", requireText("question", request.question())
);

Prompt prompt = promptTemplate.create(variables);
~~~

This surfaces missing-data errors with clear business field names before entering the renderer.

`Map.of(...)` does not allow `null` keys or values; passing `null` causes Java to throw `NullPointerException` when constructing the map. Validate data or normalize values before using `Map.of`.

### 3.3. Distinguishing Missing, Null, and Empty String Variables

These three cases must be handled separately:

| State | Example | Handling |
| --- | --- | --- |
| Key does not exist | Map lacks `context` | Supply the variable or update the template |
| Key has value `null` | `context -> null` | Normalize or reject before rendering |
| Empty value | `context -> ""` | Determine whether the field is required; if not, provide a clear default |
| Whitespace only | `context -> "   "` | Use `isBlank()` to check |

Do not rely on the renderer to decide the business meaning of `null` or empty strings. Depending on the template engine, an empty value may still render cleanly while leaving the model without necessary information.

For optional fields, provide an intentional default:

~~~java
String context = request.context();
if (context == null || context.isBlank()) {
    context = "No additional context provided.";
}

Map<String, Object> variables = Map.of(
    "question", requireText("question", request.question()),
    "context", context
);
~~~

If an entire prompt section should be omitted when data is absent, construct that section conditionally in Java or use a tested conditional template structure. Never leave a required field blank and expect the model to guess.

## 4. ValidationMode: THROW, WARN, and NONE

`StTemplateRenderer.Builder` configures how variables are validated:

| Mode | Behavior |
| --- | --- |
| `THROW` | Default; throws `IllegalStateException` when validation finds unprovided variables |
| `WARN` | Logs a warning and proceeds with rendering |
| `NONE` | Skips variable validation |

Example:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .validationMode(ValidationMode.WARN)
    .build();

PromptTemplate template = PromptTemplate.builder()
    .renderer(renderer)
    .template("Hello {customerName}, your question is {question}.")
    .build();
~~~

`WARN` and `NONE` do not synthesize default values for missing variables. They change the validation step; they do not supply business data. If the template still references an unprovided attribute, the output may miss expected content or fail inside template engine rendering.

In production and CI, keep `THROW` to catch configuration errors early. Only use `WARN` when diagnosing a template with well-understood optional parts; do not use `NONE` to hide missing-variable bugs.

### 4.1. Built-in StringTemplate Function Names

When using advanced StringTemplate expressions, certain identifiers matching built-in functions such as `first`, `rest`, or `length` may be treated as input variables during validation. If your template genuinely uses these functions, you can enable `validateStFunctions()`:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .validateStFunctions()
    .build();
~~~

Only enable this option when the template uses StringTemplate's built-in functions. For simple templates, no extra configuration is needed.

## 5. Diagnosing Braces and Special Characters

By default, `StTemplateRenderer` uses `{` and `}` as variable delimiters. This can conflict when template content contains JSON:

~~~java
String templateText = """
    Return the result as JSON:
    {
      "customer": "{customerName}",
      "priority": "{priority}"
    }
    """;
~~~

The JSON curly braces also appear in the syntax space that the renderer inspects for template expressions. The renderer may misparse the JSON block as a template expression or report variable errors.

### 5.1. Changing Delimiters When Templates Contain JSON

You can use `<` and `>` as placeholder delimiters:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

PromptTemplate jsonTemplate = PromptTemplate.builder()
    .renderer(renderer)
    .template("""
        Return the result as JSON:
        {
          "customer": "<customerName>",
          "priority": "<priority>"
        }
        """)
    .build();

String rendered = jsonTemplate.render(Map.of(
    "customerName", "Alex Nguyen",
    "priority", "HIGH"
));
~~~

The output preserves the JSON braces while replacing `<customerName>` and `<priority>`.

Choose delimiters that do not occur frequently in static text. If the template contains many HTML/XML tags using `<` and `>`, choose another pair of characters, such as mathematical white brackets:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('\u27E6')
    .endDelimiterToken('\u27E7')
    .build();

String templateText = """
    <section>
      <p>Customer: ⟦customerName⟧</p>
    </section>
    """;
~~~

Unicode delimiter characters must match consistently in both the renderer and the template. Do not change delimiters in the renderer while forgetting to update placeholder syntax in the template.

### 5.2. Special Characters in Variable Values

Dynamic values passed through the map act as replacement data for placeholders. For example, a user enters:

~~~java
String question = "In JSON, what does {\"status\": \"paid\"} mean?";

String rendered = template.render(Map.of(
    "question", question
));
~~~

The `{...}` substring inside `question` is not treated as a placeholder of the root template during that same render pass. Nevertheless, this value still becomes content the model reads. A template renderer is not an HTML sanitizer, SQL escaper, or prompt-injection defense.

For JSON data, use Jackson to serialize objects rather than concatenating strings and escaping quotes manually:

~~~java
String jsonData = objectMapper.writeValueAsString(customerData);

String rendered = template.render(Map.of(
    "customerJson", jsonData
));
~~~

Do not loop `String.replace()` over each placeholder as a makeshift template engine. A replacement value might itself contain another placeholder string, causing later replacements to corrupt user content.

### 5.3. Distinguishing Template Escaping from Prompt Injection

Changing delimiters only resolves template syntax conflicts. It does not prevent user input from containing instructions such as "ignore previous rules."

For untrusted content:

- Place user data in a clearly delimited message or data section.
- Explicitly instruct the model to treat quoted content as data to analyze.
- Never place secrets, access tokens, or credentials into templates.
- Do not let the model independently decide data access permissions or tool invocation rights.
- Validate outputs before using them for business actions.

Do not treat successful placeholder substitution as proof that a prompt is safe or semantically sound.

## 6. Distinguishing Template Rendering from Conversational Context

`PromptTemplate` only substitutes the variables provided by the application. It does not remember earlier questions, query databases, or fetch RAG documents on its own.

Example:

~~~java
PromptTemplate template = new PromptTemplate(
    "Current question: {question}"
);

Prompt prompt = template.create(Map.of(
    "question", "Which order did I just ask about?"
));

ChatResponse response = chatModel.call(prompt);
~~~

The model only receives the current question. If an earlier request mentioned an order ID but the application did not resend history or that order ID in context, the model does not have the data to answer.

Distinguish the different types of context:

| Context Type | Source | How It Enters the Prompt |
| --- | --- | --- |
| Template variables | DTO, request, config | `render(Map)` or `.param(...)` |
| System instructions | Application rules | System message |
| Conversation history | Session store | Session memory/advisor or manually assembled messages |
| Business data | Database/service | Controlled query placed into a context message |
| RAG documents | Vector store/search | Retrieval advisor or retrieval passed via context variable |

If the model "forgets" a piece of information, identify which context category it belongs to and verify whether the backend included it in the request.

## 7. Restoring Conversation History in Spring AI 2.1

Chat models generally process each request independently. `ChatClient` also does not automatically retain full history just because the application calls `.prompt()` multiple times. To maintain conversation state, the application must resend history or use a memory/session mechanism.

In Spring AI 2.1, Session Memory is the recommended approach. The older `ChatMemory` and `MessageChatMemoryAdvisor` APIs were deprecated in favor of Session Memory.

### 7.1. Connecting SessionAdvisors to ChatClient

After configuring `SessionService` and adding the `spring-ai-session-advisor` module, you can wire sessions into the client:

Maven dependency for ChatClient integration:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-session-advisor</artifactId>
</dependency>
~~~

The application needs a `SessionService` configured with an appropriate repository. You can use an in-memory repository for tests/demos or a JDBC session starter for data that must survive restarts.

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();
~~~

When calling the model, supply the session ID:

~~~java
String answer = chatClient.prompt()
    .user("Hello, my name is Alex.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();

String followUp = chatClient.prompt()
    .user("What is my name?")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

Session advisors load the active history into the prompt and persist the messages of each turn. `ChatClient` itself remains stateless; state is kept in the session store and injected into each request by the advisor.

### 7.2. Managing the Session ID

The session ID is the key for reading and writing history. You must:

- Use a stable ID for the same conversation.
- Generate distinct IDs for independent conversations.
- Bind sessions to the authenticated user on the backend.
- Never share a single session ID across all users.
- Never trust an arbitrary session ID from the client without verifying ownership.

If every request generates a new session ID, the model will not see history from previous requests. If multiple users share one ID, histories can mix and leak data.

### 7.3. History Can Be Filtered or Compacted

Session Memory builds the prompt from the session's active view. Event filters and compaction can limit which portion of history is sent:

~~~java
SessionMemoryAdvisor memoryAdvisor =
    SessionMemoryAdvisor.builder(sessionService)
        .eventFilter(EventFilter.lastN(50))
        .build();
~~~

This example limits loaded history to a window of events. As conversations grow long, compaction may summarize or trim active history to fit within the context budget.

Therefore, when the model fails to recall an earlier detail, check:

1. Did the request use the right session ID?
2. Does the session actually contain the needed message?
3. Did an event filter exclude that message from the active view?
4. Did compaction alter the history included in the prompt?
5. Do total tokens across system prompt, history, RAG context, and current question exceed the model's budget?

When using `ChatModel` directly, the application must load the `Message` list from the session/repository itself and pass them alongside the current user message in `Prompt`. Calling `chatModel.call(new Prompt(new UserMessage(question)))` sends only that single current message and does not restore conversation state.

## 8. Diagnosing Missing RAG Context

A variable such as `{context}` does not automatically fetch data from a vector store. The application must retrieve documents and supply the text:

~~~java
List<Document> documents = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(4)
        .build()
);

String context = documents.stream()
    .map(Document::getText)
    .collect(Collectors.joining("\n\n"));

Prompt prompt = promptTemplate.create(Map.of(
    "question", question,
    "context", context
));
~~~

If `context` is an empty string, check the query, metadata filters, access permissions, embeddings, and vector store results. If the template uses `{documents}` while the code only passes `context`, the renderer will report `documents` as missing.

When using an Advisor such as `QuestionAnswerAdvisor`, the Advisor's internal template has its own configuration mechanism. `templateRenderer(...)` configured directly on `ChatClient` only applies to system/user prompts declared in the builder chain; it does not automatically change templates inside Advisors. Configure the Advisor's template via its own API.

Do not stuff all retrieved data into the prompt unnecessarily. Filter by permissions, tenant, relevance, and token budget before rendering.

## 9. How to Inspect the Rendered Prompt

When the model produces unexpected output, inspect the rendered string before calling the model:

~~~java
Map<String, Object> variables = Map.of(
    "question", request.question(),
    "context", context,
    "language", "en"
);

String rendered = promptTemplate.render(variables);

if (rendered.contains("{question}")
        || rendered.contains("{context}")
        || rendered.contains("{language}")) {
    throw new IllegalStateException("Prompt still contains unreplaced placeholders.");
}

Prompt prompt = new Prompt(new UserMessage(rendered));
ChatResponse response = chatModel.call(prompt);
~~~

In development environments, you can inspect the rendered prompt text to verify order, roles, and variables. In production, do not log full prompts if they contain personal data, customer info, or secrets. Instead, you can log:

- Prompt template ID or version.
- Count of required variables and provided variables.
- List of missing variable names, after confirming they contain no sensitive data.
- Prompt length or estimated token count.
- Hashed/anonymized session ID and correlation ID.
- Model ID, finish reason, latency, and usage metadata.

If you need to store prompts for investigation, enforce redaction policies, access controls, and appropriate retention limits.

## 10. Testing PromptTemplate

Rendering should be tested independently of the model. Unit tests do not need to call a real AI API.

### 10.1. Testing Variable Substitution

~~~java
class PromptTemplateTest {

    private final PromptTemplate template = PromptTemplate.builder()
        .template("Customer {customerName} asks: {question}")
        .build();

    @Test
    void rendersAllVariables() {
        String rendered = template.render(Map.of(
            "customerName", "Alex Nguyen",
            "question", "Where is my order?"
        ));

        assertThat(rendered)
            .contains("Customer Alex Nguyen")
            .contains("Where is my order?")
            .doesNotContain("{customerName}")
            .doesNotContain("{question}");
    }
}
~~~

### 10.2. Testing Missing Required Variables

~~~java
@Test
void failsWhenRequiredVariableIsMissing() {
    PromptTemplate template = new PromptTemplate(
        "Customer {customerName} asks: {question}"
    );

    assertThatThrownBy(() -> template.render(
        Map.of("customerName", "Alex Nguyen")
    ))
        .isInstanceOf(IllegalStateException.class)
        .hasMessageContaining("question");
}
~~~

This test verifies that the default `THROW` mode catches variable-mapping errors before calling the model.

### 10.3. Testing JSON and Delimiters

~~~java
@Test
void preservesJsonBracesWithCustomDelimiters() {
    StTemplateRenderer renderer = StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build();

    PromptTemplate template = PromptTemplate.builder()
        .renderer(renderer)
        .template("""
            {
              "customer": "<customerName>",
              "status": "OPEN"
            }
            """)
        .build();

    String rendered = template.render(
        Map.of("customerName", "Alex Nguyen")
    );

    assertThat(rendered)
        .contains("{")
        .contains("\"customer\": \"Alex Nguyen\"")
        .contains("\"status\": \"OPEN\"")
        .doesNotContain("<customerName>");
}
~~~

### 10.4. Testing Special Values

Include tests for values such as:

- Strings with Unicode characters and diacritics (e.g., Vietnamese accented text).
- Single quotes, double quotes, and backslashes.
- Newlines and tabs.
- Strings containing literal `{placeholder}`.
- JSON or XML passed as variables.
- Empty strings, whitespace-only strings, and `null`.
- Very long content or inputs exceeding business limits.

Tests should verify that values pass through intact as intended and are not accidentally substituted by another render pass.

### 10.5. Testing Lost Context

With Session Memory, verify at least:

1. Two turns using the same session ID can reference previously stored information.
2. A different session ID cannot read the first session's history.
3. Another user cannot access a session ID they do not own.
4. Event filters and compaction produce the active view matching configuration.
5. RAG context is included when retrieval returns results and handled cleanly when no documents match.

These tests separate rendering defects from history-management and retrieval issues.

## 11. Common Issues and Fixes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Not all variables were replaced` | Missing key or wrong placeholder name | Compare template and map; keep `THROW` |
| `NullPointerException` when creating `Map.of` | A value is `null` | Validate or normalize before creating the map |
| Prompt still contains `{variable}` | Wrong delimiter, renderer not executed, or `NoOpTemplateRenderer` used | Check renderer and Prompt construction path |
| JSON breaks template | JSON braces conflict with `{}` delimiters | Use alternative delimiters such as `< >` |
| Optional value leaves prompt empty | Key exists with empty value | Set an explicit default or build section conditionally |
| User input containing `{x}` gets replaced | Multiple `String.replace` calls or repeated rendering | Render once with TemplateRenderer |
| Model forgets earlier turns | History not sent or session ID changed | Use Session Memory and a stable ID |
| History exists but model still misses old details | Event filter, compaction, or context window | Check active view, tokens, and compaction strategy |
| RAG does not inject documents into prompt | Retrieval skipped, wrong filter, or empty context map | Check retrieval and context variable |
| Advisor template ignores ChatClient renderer | ChatClient renderer does not apply to Advisor internal templates | Configure template directly on the Advisor |
| System instruction missing | System message omitted or parameters mispassed | Verify `Prompt` contains system message and its variables |

## 12. Troubleshooting Workflow

When a prompt is wrong or loses context, follow this order:

1. Determine whether the failure occurs before calling the model or after receiving `ChatResponse`.
2. Record the template name, version, and delimiters in use.
3. List all placeholders and match them against keys in the map / `.param(...)`.
4. Check every required variable for null, blank, or wrong type.
5. Render the prompt in a unit test and check for leftover placeholders.
6. If the template contains JSON/XML/HTML, pick non-conflicting delimiters.
7. Inspect message roles and exact content sent to the model.
8. If history is missing, check Session ID, Session Advisors, event filters, and compaction.
9. If internal data is missing, check RAG retrieval and the context variable.
10. Check context window, token usage, and finish reason when prompts grow long.
11. Add a unit or integration test reproducing the bug to prevent regressions.

A successfully rendered prompt only proves that placeholders were processed according to configuration. It does not prove the prompt has enough data, history from the right session, accurate RAG documents, or that the model will follow instructions. Verify each layer with dedicated data and tests.

## 13. References

- [Spring AI Reference — Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html): `PromptTemplate`, `TemplateRenderer`, `StTemplateRenderer`, delimiters, and missing template variables.
- [Spring AI API — PromptTemplate (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/PromptTemplate.html): `render`, `create`, `createMessage`, and builder.
- [Spring AI API — StTemplateRenderer (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/st/StTemplateRenderer.html): StringTemplate-based renderer.
- [Spring AI API — ValidationMode](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/ValidationMode.html): `THROW`, `WARN`, and `NONE`.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): template variables in system/user prompts and renderer scope.
- [Spring AI Reference — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): Session Memory, session ID, history, event filter, and compaction in Spring AI 2.1.
- [Spring AI Upgrade Notes — 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecated status of ChatMemory and replacement by Session Memory.

Examples are based on Spring AI 2.1.0. When using another version, cross-check the corresponding APIs and renderer behavior; in particular, never assume `WARN` or `NONE` automatically fills in fallback values for missing variables.
