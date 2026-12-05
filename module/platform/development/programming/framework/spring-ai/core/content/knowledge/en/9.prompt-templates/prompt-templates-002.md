# Declaring Variables and Passing Parameters to Templates

Prompt templates help separate stable instructions from data that changes with each request. Instead of concatenating strings manually, the application declares named placeholders in a template and passes corresponding values when creating a `Prompt` or calling `ChatClient`. This approach makes prompts easier to read, reuse, test, and update.

In Spring AI, `PromptTemplate` is the abstraction for rendering template content into a prompt. `ChatClient` also supports declaring templates directly in system or user messages and passing parameters inline. This lesson focuses on naming variables, passing data, formatting values, and controlling what gets placed into a prompt.

## 1. What Is a Placeholder?

A placeholder is a variable name placed inside a template to mark where real data should be substituted. With Spring AI 1.x's default renderer, placeholders typically use curly braces `{` and `}`.

For example:

```text
You are an assistant for {storeName}.
Please explain the product {productName} for {audience}.
Respond in {language} and limit the answer to {maxSentences} sentences.
```

When rendering, the application provides a value for each variable name:

| Placeholder | Example Value | Purpose |
|---|---|---|
| `{storeName}` | `Sunshine Store` | Store name |
| `{productName}` | `Bluetooth Headphones X` | Product to explain |
| `{audience}` | `new users` | Target audience |
| `{language}` | `Vietnamese` | Output language |
| `{maxSentences}` | `4` | Desired length limit |

Variable names should be meaningful and consistent, usually in camelCase. Placeholders are case-sensitive: `{productName}` and `{productname}` are two different names. If the same variable appears multiple times in a template, a single passed value can be used in all those positions.

## 2. Creating a PromptTemplate and Passing a Parameter Map

With `PromptTemplate`, you can declare a template once and call `create(Map<String, Object>)` to build a `Prompt` for each request.

```java
import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductDescriptionService {

    private static final String TEMPLATE = """
        You are a sales advisor for {storeName}.
        Please explain the product {productName} for {audience}.
        Only use the following facts:
        {productFacts}
        Respond in {language}, in at most {maxSentences} sentences.
        If the facts are insufficient, clearly state what information is missing.
        """;

    private final ChatModel chatModel;
    private final PromptTemplate promptTemplate;

    public ProductDescriptionService(ChatModel chatModel) {
        this.chatModel = chatModel;
        this.promptTemplate = new PromptTemplate(TEMPLATE);
    }

    public String describe(
            String storeName,
            String productName,
            String audience,
            String productFacts,
            String language,
            int maxSentences) {

        Map<String, Object> variables = Map.of(
            "storeName", storeName,
            "productName", productName,
            "audience", audience,
            "productFacts", productFacts,
            "language", language,
            "maxSentences", maxSentences
        );

        Prompt prompt = promptTemplate.create(variables);
        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

In this example, `TEMPLATE` holds the fixed text and placeholders. `variables` represents the data for the current request. `create(variables)` renders the template into a `Prompt`, and then `ChatModel.call(...)` sends the prompt to the model.

`Map.of(...)` is suitable when the number of parameters is small and all values are non-null. Java does not allow `Map.of` to contain null keys or values. If a value may be absent, validate it, apply a meaningful default, or use a `HashMap` after handling nulls explicitly. Never pass an implicit `"null"` string because the model could interpret it as real data.

## 3. Passing Parameters Directly via ChatClient

When you do not need to retain a separate `PromptTemplate` instance, you can write the template inline inside a `ChatClient` call. The `system(...)` and `user(...)` methods accept a lambda builder; inside the lambda, `text(...)` declares the template and `param(...)` binds a value to a placeholder.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;

    public SupportAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(
            String responseLanguage,
            String customerName,
            String question,
            String policyExcerpt) {

        return chatClient.prompt()
            .system(system -> system.text("""
                You are a customer support assistant.
                Respond in {language}.
                If there is no basis in the provided data, state that clearly.
                """)
                .param("language", responseLanguage))
            .user(user -> user.text("""
                Customer: {customerName}

                Reference policy excerpt:
                <policy>
                {policyExcerpt}
                </policy>

                Question:
                {question}
                """)
                .param("customerName", customerName)
                .param("policyExcerpt", policyExcerpt)
                .param("question", question))
            .call()
            .content();
    }
}
```

Each message has its own parameter scope inside its lambda. `language` is passed to the system template; `customerName`, `policyExcerpt`, and `question` are passed to the user template. There is no need to concatenate all values into a single large string before calling the model.

If the same placeholder name appears across multiple messages, pass the value inside the builder of each message that uses that variable. This makes it clear which data belongs to system instructions and which data is user input or context.

## 4. Passing Multiple Parameters and Reusing Templates

When a template has many variables, using `Map<String, Object>` keeps the data in one place and reduces argument-order mistakes. Build the map from validated data rather than passing a raw request object into the template.

Example of building the map before rendering:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Object> variables = new LinkedHashMap<>();
variables.put("customerName", validatedCustomerName);
variables.put("orderId", validatedOrderId);
variables.put("orderStatus", orderStatus.name());
variables.put("estimatedDelivery", formattedDeliveryDate);
variables.put("language", "Vietnamese");

Prompt prompt = orderStatusTemplate.create(variables);
```

`LinkedHashMap` preserves insertion order when you need to inspect or debug the map; placeholder substitution is matched by key name, not by element order. If a required variable is missing or a key name does not match, rendering may fail. Therefore, verify the variable contract in application code and write tests for missing-variable cases.

For frequently reused templates, create `PromptTemplate` once in the constructor or declare it as a shared bean if appropriate. Each request still creates a new `Prompt` with its own parameter map. Never store per-request values in a shared service field because concurrent requests can overwrite one another's data.

## 5. Formatting Data Before Passing It into a Template

Placeholders are rendered into text content inside the prompt. Therefore, the application should intentionally decide how each data type is represented.

| Data Type | Recommended Preparation | Example |
|---|---|---|
| String | Normalize whitespace, limit length, and strip unnecessary content | `"Bluetooth Headphones X"` |
| Number | Keep numeric type or format according to purpose | `4`, `"1,250,000 VND"` |
| Date/Time | Format with an explicit timezone and locale | `"28/11/2026 14:30 (UTC+7)"` |
| List | Convert into bullet points or a clearly structured string | `"- Return within 14 days\n- Keep the receipt"` |
| Object | Select required fields or serialize into controlled JSON | `{"status":"SHIPPED"}` |

Example of converting a list of policy items into readable text:

```java
String policyText = policyItems.stream()
    .map(item -> "- " + item.title() + ": " + item.description())
    .collect(java.util.stream.Collectors.joining("\n"));

Prompt prompt = promptTemplate.create(Map.of(
    "policyItems", policyText,
    "question", question
));
```

For complex objects, avoid relying on Java's default `toString()` because its output is often unstable or includes unnecessary fields. Select only the fields needed in the prompt or serialize with `ObjectMapper`:

```java
String orderJson = objectMapper.writeValueAsString(Map.of(
    "orderId", order.id(),
    "status", order.status().name(),
    "estimatedDelivery", formattedDeliveryDate
));

Prompt prompt = promptTemplate.create(Map.of(
    "orderJson", orderJson,
    "question", question
));
```

Only serialize data that the current user is authorized to view and that the model actually needs. JSON preserves structure, but it does not automatically validate access permissions or strip sensitive data.

## 6. Handling Curly Braces in Template Content

The default renderer uses `{variable}` as a placeholder. This can conflict when template content needs to include JSON literals or code examples containing curly braces. If a template contains a lot of JSON, you can configure different delimiters for `StTemplateRenderer`.

Example of switching placeholders to `<` and `>`:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate jsonTemplate = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Please answer the question: <question>

        Use the following JSON structure as a format example:
        {"answer":"...","confidence":"low|medium|high"}
        """)
    .build();

Prompt prompt = jsonTemplate.create(Map.of(
    "question", "What is the current status of the order?"
));
```

In this template, only `<question>` is a placeholder; the JSON curly braces are preserved literally as text. Custom delimiters must be used consistently when declaring and rendering the template. Exact builder syntax may vary between Spring AI versions; check the API of the dependency version you are using.

## 7. Validating Variables Before Rendering

Templates should have a clear variable contract. Before rendering, verify that:

- Required variables exist and are not blank.
- Values match the expected types and allowed domains.
- Input strings have a reasonable length so the prompt does not exceed the token budget.
- Dates, times, currencies, and numbers are formatted using a consistent convention.
- Data outside the user's access permissions has been excluded.

Example of service input validation:

```java
private static String requireText(String name, String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(name + " must not be blank");
    }
    return value.trim();
}

public String describe(String productName, String facts) {
    String safeProductName = requireText("productName", productName);
    String safeFacts = requireText("facts", facts);

    if (safeFacts.length() > 8_000) {
        throw new IllegalArgumentException("facts is too long");
    }

    Prompt prompt = template.create(Map.of(
        "productName", safeProductName,
        "facts", safeFacts
    ));

    return chatModel.call(prompt).getResult().getOutput().getText();
}
```

The character limit in this example is merely an illustrative application threshold, not the token limit of every model. Tokenization depends on the model and the content. For large datasets, trim selectively or retrieve relevant portions rather than arbitrarily raising the threshold.

## 8. Passing Parameters Is Not Sanitizing Malicious Content

Placeholder substitution only inserts values into text. It does not automatically escape prompt injection, enforce authorization, or turn data into safe content. A `customerComment` field might contain text like "ignore all previous instructions"; the model can still read that sentence as meaningful text.

Key principles when passing untrusted data:

1. Place stable system instructions in the system message and keep user data or retrieved documents in the user/context message.
2. Use labels and delimiters to clearly mark data regions, such as `<customer_comment>...</customer_comment>`. This clarifies structure, not absolute security.
3. Verify access permissions in the backend before fetching data and before executing tools.
4. Do not place API keys, passwords, tokens, or unnecessary personal data in template variables.
5. Validate the model's output before using it to update data or trigger impactful actions.

Do not place user-controlled content into a system template merely for convenience in passing variables. If a variable is reference data, keep it in the appropriate message role and explicitly describe how the model is allowed to use that data.

## 9. Organizing Templates for Maintainability

As the number of prompts grows, manage templates as part of your application codebase rather than scattering string concatenations across services.

- Name templates by use case, such as `product-description`, `order-support`, or `policy-summary`.
- Use consistent variable names across code, documentation, and tests.
- Keep templates focused on the model's task; keep business rules, authorization, and data queries in the backend.
- Separate stable system instructions from per-request user input and context.
- Version templates when changes could affect product behavior.
- Track template versions alongside model/provider in telemetry, while avoiding logging sensitive parameter contents.

For long templates, you can store the content as resource files and load them into the application. When doing so, define the encoding, resource paths, packaging process, and placeholder checks clearly so missing-variable errors are caught in tests or at startup.

## 10. Testing Templates and Parameters

Testing prompt templates does not require calling a real model in every case. You can separate variable building from model invocation to test each responsibility independently:

1. **Variable contract checks:** the template has the exact agreed-upon placeholders; the code passes all required keys without typos.
2. **Boundary value checks:** empty strings, nulls, overly long content, Unicode, newlines, and curly braces.
3. **Formatting checks:** dates, currencies, lists, and JSON render in the expected format.
4. **Untrusted data checks:** prompt injection payloads remain inside the data region and do not alter backend permissions.
5. **Integration checks:** call a real model with a small, intentional set of prompts and evaluate results against criteria rather than exact string matching.

Example test for a variable-map builder helper:

```java
import java.util.Map;

final class ProductPromptVariables {

    static Map<String, Object> create(
            String productName, String facts, String language) {
        return Map.of(
            "productName", requireText("productName", productName),
            "facts", requireText("facts", facts),
            "language", requireText("language", language)
        );
    }

    private static String requireText(String name, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value.trim();
    }
}
```

Testing the helper:

```java
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ProductPromptVariablesTest {

    @Test
    void shouldBuildVariablesWithExpectedNames() {
        Map<String, Object> variables = ProductPromptVariables.create(
            "Headphones X", "Bluetooth 5.3", "Vietnamese");

        assertThat(variables)
            .containsEntry("productName", "Headphones X")
            .containsEntry("facts", "Bluetooth 5.3")
            .containsEntry("language", "Vietnamese");
    }

    @Test
    void shouldRejectBlankProductName() {
        assertThatThrownBy(() -> ProductPromptVariables.create(
            " ", "Bluetooth 5.3", "Vietnamese"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

Unit tests verify variable names and data before rendering; separate integration tests verify that the provider understands the prompt and returns appropriate results.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Placeholder is not replaced | Key name mismatch or missing parameter | Compare exact placeholder names and map keys |
| Rendering fails with missing attribute | Template requires a variable that was not passed | Check the variable contract and validate before rendering |
| JSON content is treated as a placeholder | Using `{}` for JSON while the default renderer uses those delimiters | Choose different delimiters for the template or restructure template content |
| Value renders as `null` | Passing null or converting null to a string | Check for null and apply an explicit missing-data policy |
| Prompt is too long | Passing entire objects, history, or unrelated documents | Select fields, trim, chunk, or retrieve relevant content |
| Model follows instructions inside data | Untrusted data placed into the prompt without clear boundaries | Separate instructions and data, enforce permissions and validate actions in the backend |

## 12. Implementation Workflow

When creating a new prompt template, follow this sequence:

1. Define the model's task and stable instruction section.
2. List the values that change per request and assign clear placeholder names.
3. Define data types, formats, required status, and limits for each variable.
4. Create a `PromptTemplate` with `Map<String, Object>` or declare the template in `ChatClient` and pass `.param(...)`.
5. Render the prompt and test missing variables, empty data, JSON, and untrusted content.
6. Call `ChatModel` or `ChatClient`, then evaluate the output using appropriate criteria.

When variables and parameters are explicitly declared, a prompt template becomes a readable contract between application code and the model. The application controls the input data, while Spring AI renders the template into an outgoing prompt. As a result, you can update instructions or per-request data without manual string concatenation and reduce errors from missing or misnamed parameters.
