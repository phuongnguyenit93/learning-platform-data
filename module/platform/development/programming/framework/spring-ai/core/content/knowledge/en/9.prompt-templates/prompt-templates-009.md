# PromptTemplate

## Detecting Missing Variables, Empty Data, and Invalid Inputs

Prompt templates help separate instruction structure from data that changes with each request. However, a template only works properly when the application supplies all variables and those values are valid. An omitted variable, a `null` value, an empty string, a whitespace-only string, and malformed data are distinct situations; if they are not distinguished, the prompt may lack context, contain meaningless text, or cause the model to produce wrong answers.

In Spring AI, you can build prompts with `PromptTemplate` or use templates directly in `ChatClient`. Template rendering should occur after request validation and data normalization. Do not rely on whether the template engine automatically throws an error on missing variables, because exact behavior depends on the renderer and version. The application must proactively validate required variables before rendering.

```mermaid
flowchart TD
    A[HTTP request] --> B[Bind DTO]
    B --> C[Validate syntax and data types]
    C --> D{Valid input?}
    D -->|No| E[Return 400 error with field details]
    D -->|Yes| F[Normalize values]
    F --> G[Classify required and optional variables]
    G --> H[Check all template variables are present]
    H --> I{Any variable missing or null?}
    I -->|Yes| J[Stop and report config/application error]
    I -->|No| K[Render PromptTemplate]
    K --> L[Verify prompt size and content]
    L --> M[ChatClient / ChatModel]
    M --> N[Validate output]
```

### 1. Distinguishing Variable States

Suppose a template requires `customerName`, `question`, and `orderContext`. The following states are not equivalent:

| State | Example | Meaning and Handling |
| --- | --- | --- |
| Missing variable | Map lacks key `question` | Data assembly bug or missing source; must stop if required |
| Null value | `question` key exists with value `null` | Value absent; treat as missing for required variables |
| Empty string | `question = ""` | Key exists with no content; reject if required |
| Whitespace only | `question = "   "` | No meaningful content; check `isBlank()` then normalize with `strip()` |
| Valid value | `question = "Check my order"` | Can be placed in prompt after length and business rule checks |
| Invalid format | `orderId = "123-ABC"` when `ORD-123456` is expected | Reject or ask user to fix; never guess-fix |
| Semantically invalid | End date earlier than start date | Needs business rule checks even when each field format is valid |

A renderer might replace a missing variable with an empty string or throw an error during rendering; never treat that behavior as validation. If `question` is missing and the template still renders, the model may receive a prompt saying "Question:" with nothing after it and then guess the intent.

### 2. Defining Required vs. Optional Variables

Before writing a template, list all variables and the rules for each one. For example:

| Variable | Required? | Rules |
| --- | --- | --- |
| `customerName` | Yes | Non-null/non-blank; max 120 characters; strip leading/trailing whitespace |
| `question` | Yes | Not blank; max 2,000 characters; check content against business rules |
| `orderContext` | No | If missing or blank, omit the context section or substitute a defined default sentence |
| `locale` | No | If omitted, use the application's default locale |
| `sourceIds` | No | Empty list if no sources exist; do not invent IDs |

Required variables must have values before rendering. Optional variables need an explicit policy: use a default value, omit a template section entirely, or explicitly state that data is absent. Never let the renderer decide on its own how to represent an absent value.

For example, if `orderContext` is unavailable, the application can choose one of two options:

- Omit the "Order information" section from the prompt.
- Include an explicit sentence such as "No order data was provided."

Do not pass an empty string into a template that instructs "Based on the following order information", as the model might interpret it as omitted data or hallucinate details.

### 3. Validating Requests with Bean Validation

For Spring Boot APIs, validate input right at the HTTP boundary using Bean Validation. For example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record SupportRequest(
    @NotBlank(message = "question must not be blank")
    @Size(max = 2000, message = "question must be at most 2000 characters")
    String question,

    @NotBlank(message = "customerName must not be blank")
    @Size(max = 120, message = "customerName must be at most 120 characters")
    String customerName,

    @Size(max = 4000, message = "orderContext must be at most 4000 characters")
    String orderContext
) {}
```

`@NotBlank` rejects `null`, empty strings, and whitespace-only strings. `@Size` checks length limits when the value is non-null; for optional fields, decide explicitly whether blank strings are accepted, normalized to absent, or rejected.

The controller triggers validation via `@Valid`:

```java
@RestController
@RequestMapping("/api/support")
public class SupportController {

    private final SupportService supportService;

    public SupportController(SupportService supportService) {
        this.supportService = supportService;
    }

    @PostMapping("/answer")
    public SupportReply answer(@Valid @RequestBody SupportRequest request) {
        return supportService.answer(request);
    }
}
```

For Bean Validation to work, the project needs the validation dependency matching your Spring Boot version, typically `spring-boot-starter-validation`. Validation errors should be mapped to HTTP 400 with helpful field names and messages. Never return stack traces or internal template engine details to the client.

### 4. Normalizing Data Before Creating Template Variables

Validation checks whether data is acceptable; normalization converts data into a consistent form. Keep these two steps distinct:

- `strip()` removes leading and trailing whitespace from a string.
- `isBlank()` cannot be called on `null`; check for null first. For non-null strings, it detects empty or whitespace-only strings.
- Uppercase identifiers only when business rules specify case-insensitivity.
- Parse dates, numbers, or enums into appropriate data types rather than keeping unvalidated strings.
- Do not truncate or rewrite question text in ways that alter its meaning.

Example helpers for required and optional fields:

```java
private static String requireText(String field, String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(field + " must not be blank");
    }
    return value.strip();
}

private static String optionalText(String value, String fallback) {
    if (value == null || value.isBlank()) {
        return fallback;
    }
    return value.strip();
}
```

`requireText` works well for required fields at the service layer. `optionalText` should only be used when the product defines a concrete default value. If you need to distinguish "not sent" from "sent as blank", keep explicit presence metadata in the DTO or use a presence-aware type instead of collapsing both into one string.

### 5. Checking All Variables Before Rendering PromptTemplate

A simple approach is to construct the map after validating each field:

```java
String customerName = requireText("customerName", request.customerName());
String question = requireText("question", request.question());
String orderContext = optionalText(
    request.orderContext(),
    "No order data was provided."
);

Map<String, Object> variables = Map.of(
    "customerName", customerName,
    "question", question,
    "orderContext", orderContext
);

PromptTemplate template = new PromptTemplate("""
    You are a customer support assistant.
    Customer: {customerName}
    Question: {question}
    Order information: {orderContext}

    If data is insufficient, clearly state the limitations.
    """);

Prompt prompt = template.create(variables);
```

`Map.of(...)` does not accept `null` keys or values, so the example builds the map only after normalizing and validating. This acts as an extra safeguard, though it does not replace checking which variables are required by the template contract.

If you want to validate the variable contract explicitly, you can declare the set of required variables:

```java
private static final Set<String> REQUIRED_VARIABLES =
    Set.of("customerName", "question", "orderContext");

private static void requireTemplateVariables(Map<String, ?> variables) {
    Set<String> missing = new HashSet<>(REQUIRED_VARIABLES);
    missing.removeAll(variables.keySet());

    if (!missing.isEmpty()) {
        throw new IllegalStateException(
            "Missing prompt template variables: " + String.join(", ", missing)
        );
    }

    for (String name : REQUIRED_VARIABLES) {
        if (variables.get(name) == null) {
            throw new IllegalStateException("Null prompt variable: " + name);
        }
    }
}
```

The variable set should be maintained alongside the template to avoid updating a template while forgetting to update its validation. For complex or widely reused templates, encapsulate the template and its variable list inside a single component/factory instead of letting each controller build maps on its own.

### 6. Handling Optional Variables and Conditional Template Sections

Not every optional variable suits a fallback string. For instance, if `orderContext` does not exist, the "Order information" section might be better omitted from the prompt. You can build conditional sections before rendering:

```java
String orderSection = request.orderContext() == null
        || request.orderContext().isBlank()
    ? ""
    : "Order information:\n" + request.orderContext().strip();

Map<String, Object> variables = Map.of(
    "customerName", requireText("customerName", request.customerName()),
    "question", requireText("question", request.question()),
    "orderSection", orderSection.isEmpty()
        ? "No order context provided."
        : orderSection
);
```

If the renderer supports conditionals or template fragments, you can use that feature; however, do not assume every template renderer supports the same syntax. A more controllable approach is deciding in Java which sections enter the prompt and passing a completed variable.

Avoid defaults that fabricate facts. For example, never default `orderStatus` to `DELIVERED` simply because an API omitted the status. A default value should describe missing data, or the application should omit the field and instruct the model not to infer status.

### 7. Using Variables in ChatClient

`ChatClient` supports declaring templates and passing parameters via `.param(...)`. For example:

```java
String answer = chatClient.prompt()
    .system("You are a customer support assistant. Do not guess order data.")
    .user(user -> user.text("""
        Customer: {customerName}
        Question: {question}
        Order information: {orderContext}
        """)
        .param("customerName", customerName)
        .param("question", question)
        .param("orderContext", orderContext))
    .call()
    .content();
```

Before executing this snippet, ensure all three variables have been validated. Never pass an unvalidated DTO straight into a template, and never assume `.param(...)` automatically checks `@NotBlank`, length, or business rules.

When using a separate `PromptTemplate`, you can render the prompt first and then send the constructed prompt via `ChatModel.call(prompt)`. When using `ChatClient`, templates typically live inside the user message. Choose whichever fits your prompt-control needs; validation rules should be shared in the application service layer.

### 8. Detecting Malformed and Semantically Invalid Data

A non-blank value can still be invalid. For instance, `orderId = "hello"` has text but does not match an order ID format. A date like `2026-13-40` is not a valid date. A quantity of `-5` is formatted as a number but makes no sense in order workflows.

Check by data type:

| Data Type | Syntax Validation | Semantic Validation |
| --- | --- | --- |
| Identifier | Regex or parser matching format | Does the record exist and does the user have permission to view it? |
| Date/Time | Parse into `LocalDate`, `Instant`, or `OffsetDateTime` | Is the timestamp within the allowed range? Which timezone applies? |
| Quantity/Value | Parse number, bound precision | Is it negative? Does it exceed business limits? |
| Enum/Status | Accept only values in an allowed list | Is the transition valid from the current status? |
| URL | Parse URI and validate scheme/host | Is accessing that host permitted? Is there an SSRF risk? |
| Text content | Not blank, length and encoding limits | Does it contain sensitive data or out-of-scope content? |

Syntax validation can use Bean Validation annotations such as `@Pattern`, `@Min`, `@Max`, `@Past`, or custom validators. Semantic validation usually requires the application service to query data and check permissions. Only after those checks succeed should data enter the template.

### 9. Do Not Confuse Input Errors with Template Errors or Provider Errors

Categorizing errors helps the API respond properly and helps operations pinpoint the right layer:

| Error Category | Example | Appropriate Response/Handling |
| --- | --- | --- |
| Invalid request | Missing `question`, too long, malformed order ID | HTTP 400; specify which field needs correction |
| Missing business data | Order ID does not exist or user lacks view rights | HTTP 404 or 403 per API policy |
| Missing variable due to code bug | Template requires `customerName` but factory omitted it | Internal error; log template ID and variable name, do not send incomplete prompt to model |
| Renderer/template error | Invalid template syntax or parse error | Internal config error; inspect template and renderer version |
| Provider error | Timeout, quota, credentials, or model unavailable | Map to appropriate service error, include correlation ID and bounded retries when suitable |
| Invalid output | JSON violates schema or misses fields | Handle parsing/validation; optionally run a bounded repair or route for review |

Never return internal errors such as class names, template source, or stack traces to users. Logs can record template ID, missing variable names, and correlation ID; avoid logging variable values if they contain personal data or sensitive business information.

### 10. Controlling Size and Content Before Calling the Model

Even when every variable has a value, the total prompt can still be too large. Both individual field lengths and total context must be bounded:

- Limit character counts of the question and each text field.
- Limit the number of retrieved passages and total context size.
- Exclude fields irrelevant to the task.
- Normalize structured data before serializing.
- Avoid appending the full conversation history to every prompt unless needed.
- Verify the selected model's context window and input token limits.

Character limits do not equal token limits; text in different languages can produce different token counts. For critical tasks, use a tokenizer matching the model/provider or conservative limits in the application layer. If limits are exceeded, return an input error or trim data under an explainable policy; never truncate arbitrarily in the middle of critical data.

Variable content can also contain prompt injection. Putting values into placeholders instead of concatenating them into template instructions preserves fixed structure, but does not eliminate the risk of injected content influencing the model. Label data as reference material, enforce source permissions, and validate outputs before use.

### 11. Testing Missing and Invalid Scenarios

Test each variable state independently, not only a happy-path request:

| Case | Expected Result |
| --- | --- |
| Required variable omitted | Validation rejects the request before rendering |
| Required variable is `null` | Rejected with the corresponding field error |
| Required variable is `""` | Rejected |
| Required variable is whitespace only | Rejected after `isBlank()` check |
| Valid variable with leading/trailing spaces | Normalized per defined rules before rendering |
| Optional variable absent | Uses fallback or omits section according to policy |
| Optional variable malformed | Rejected if supplied with an invalid value |
| Template has placeholder omitted by factory | Test detects missing variable contract before calling model |
| Total prompt exceeds limit | Rejected or trimmed according to policy |
| Model returns invalid schema | Parsing/validation catches and handles it cleanly |

Example helper test:

```java
class PromptInputValidationTests {

    @Test
    void rejectsBlankRequiredQuestion() {
        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> requireText("question", "   ")
        );

        assertEquals("question must not be blank", error.getMessage());
    }

    @Test
    void trimsValidRequiredText() {
        assertEquals("Please check my order",
            requireText("question", "  Please check my order  "));
    }
}
```

Application service tests should mock `ChatModel` or `ChatClient` to verify that when a request is invalid, the model is never called. For valid cases, inspect the constructed prompt to ensure it contains the normalized variables. There is no need to call a real provider to test `null`, blank values, or template errors.

### 12. Pre-Render Prompt Checklist

- [ ] Listed all template variables and identified which ones are required.
- [ ] Validated the DTO before invoking the application service.
- [ ] Verified required variables are non-null, non-blank, and within limits.
- [ ] Defined explicit fallback or section-omission rules for optional variables.
- [ ] Normalized data without altering its meaning.
- [ ] Parsed and semantically validated structured data.
- [ ] Verified every required placeholder is present in the parameter map.
- [ ] Confirmed no secrets or unauthorized data appear in the prompt.
- [ ] Checked total prompt size fits the model's context window.
- [ ] Added tests proving invalid inputs do not invoke the provider.

### Summary

Templates do not replace validation. Before rendering, an application must distinguish missing variables, `null`, empty strings, whitespace, and syntactically or semantically invalid data. Use Bean Validation at the HTTP boundary, normalize in the application service, verify the variable contract, and define clear handling for optional fields. Only build a `Prompt` and call `ChatClient` or `ChatModel` once data is valid; this returns input errors early, keeps prompt context intact, and keeps model invocation costs under control.
