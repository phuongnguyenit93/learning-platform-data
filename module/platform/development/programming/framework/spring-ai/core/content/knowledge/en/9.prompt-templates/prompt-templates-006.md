# Using Templates via ChatClient's System and User Configuration Methods

When building prompts with `ChatClient`, an application typically needs two parts of content: instructions guiding how the assistant works and the user's specific request. Spring AI provides `.system(...)` and `.user(...)` methods to create these two messages. When content includes variables that change per request, you can use the overloads accepting a `Consumer` to declare the template along with its replacement parameters.

This approach separates fixed wording from business data, preserves the proper role of each message, and enables template reuse across many calls. This lesson focuses on the fluent API of `ChatClient` in Spring AI.

## 1. System and User Have Different Responsibilities

A chat prompt typically contains multiple messages with distinct roles:

- **System message** holds application-controlled instructions: the assistant's role, task scope, tone, response rules, and constraints to obey.
- **User message** holds the current request and data passed by the application from the user or business system.

For example, a technical support assistant might receive the system message "You are a Java assistant. Explain clearly, give short examples, and state limitations when facts are missing", while the user message is "Explain dependency injection in Spring".

Separating both roles lets the application control baseline instructions while varying the question per call. However, roles are not an absolute security boundary: content in the user message can still contain prompt injection. Data access permissions and action authorization must be verified at the application layer.

## 2. Using a Direct String When There Are No Variables

If a message needs no replacement parameters, pass a string directly to the corresponding method:

```java
String answer = chatClient.prompt()
        .system("You are a Java assistant. Respond in Vietnamese and include examples when appropriate.")
        .user("What is a Spring Bean?")
        .call()
        .content();
```

`system(String)` adds a system message for the current call; `user(String)` adds a user message. This is a simple choice for fixed content. When you need to insert data such as product name, language, reader level, or question, use the lambda-accepting overloads to declare the template and parameters.

## 3. Using Consumer Specs to Declare Templates

The `.system(...)` and `.user(...)` methods have overloads that accept a `Consumer` for `SystemSpec` and `UserSpec` respectively. Inside the lambda, call `.text(...)` to declare the template content, then use `.param(...)` or `.params(...)` to provide values for placeholders.

Example with a user message:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Explain {concept} for a learner at the {level} level.")
                .param("concept", "dependency injection")
                .param("level", "beginner"))
        .call()
        .content();
```

The template has two placeholders: `{concept}` and `{level}`. The `.param(...)` calls provide the corresponding values. At render time, Spring AI builds the complete user message content before sending the prompt to the model.

You can pass multiple parameters as a map:

```java
import java.util.Map;

Map<String, Object> values = Map.of(
        "concept", "Spring Bean",
        "level", "intermediate"
);

String answer = chatClient.prompt()
        .user(user -> user
                .text("Present {concept} at the {level} level, accompanied by a Java example.")
                .params(values))
        .call()
        .content();
```

`param(name, value)` is convenient when there are few variables; `params(map)` fits when data is already in a map. Placeholder names must match the supplied keys. Make sure all required variables have values before calling the model.

## 4. Using Templates for the System Message

The system message can also contain variables. This is useful when baseline instructions vary by tenant, language, domain, or application-determined policy:

```java
String answer = chatClient.prompt()
        .system(system -> system
                .text("You are an assistant for the {department} department. Respond in {language}; the target audience is {audience}.")
                .param("department", "technical support")
                .param("language", "Vietnamese")
                .param("audience", "junior developers"))
        .user(user -> user
                .text("Please explain {topic} and give one practical example.")
                .param("topic", "Spring Boot auto-configuration"))
        .call()
        .content();
```

Here, the system template describes how the assistant must answer; the user template holds the topic to explain. The two groups of variables are declared inside each message's own spec. Using the same variable name in both specs does not automatically share the value; pass parameters to each spec that contains the placeholder.

Do not put arbitrary user-submitted content into a system template. System message variables should come from configuration or application-verified data, such as supported languages or a department name the user is authorized to access.

## 5. Combining System and User Templates in a Service

A service can encapsulate the call so controllers do not need to know prompt construction details:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class DocumentationAssistant {

    private final ChatClient chatClient;

    DocumentationAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    String explain(String audience, String topic, String language) {
        return chatClient.prompt()
                .system(system -> system
                        .text("You are a technical documentation assistant. Write for {audience}, use {language}, and do not invent APIs.")
                        .param("audience", audience)
                        .param("language", language))
                .user(user -> user
                        .text("Explain the topic {topic}. Cover the concept, an example, and common pitfalls.")
                        .param("topic", topic))
                .call()
                .content();
    }
}
```

The service receives values already validated by the controller or business layer. This example shows how two templates can be created within the same request while keeping their roles intact. In a real application, restrict `audience` and `language` to supported values, and validate the length and content of `topic`.

## 6. How Placeholders Work

Spring AI uses a template renderer to replace placeholders with supplied parameters. Default syntax typically uses curly braces, such as `{name}`. For each template:

1. Declare the template string via `.text(...)`.
2. Identify placeholders to replace.
3. Provide individual values with `.param(...)` or a map with `.params(...)`.
4. `ChatClient` renders the message content and includes the message in the outgoing prompt.

For example:

```java
.user(user -> user
        .text("Order {orderId} has status {status}.")
        .params(Map.of(
                "orderId", order.getId(),
                "status", order.getStatus()
        )))
```

Templates only substitute values; they do not query or validate data on their own. `order` must be loaded after the application verifies that the user is allowed to view that order. Convert values into clear, consistent string representations, especially for dates/times, currencies, units of measurement, and enums.

If a template contains literal curly braces, such as JSON examples or source code snippets, those braces may be interpreted as placeholders by the renderer. Choose a representation or configure a template renderer appropriate for your Spring AI version; do not assume every `{...}` in a template is preserved literally as text.

## 7. Using Template Resources and Organizing Reusable Templates

For long prompts or content that needs to be edited independently of Java code, you can store templates in application resources and load them through the `Resource`-supporting APIs of `SystemSpec`/`UserSpec` in the corresponding Spring AI version. This allows prompts to be managed as versioned resources, making changes easy to review and content easy to test.

Example resource structure:

```text
src/main/resources/prompts/
  support-system.st
  support-user.st
```

A user template might contain:

```text
Customer asks: {question}
Verified order data: {orderData}
Please explain the status and next steps.
```

When using resources, ensure the file exists on the classpath, uses the proper encoding, and receives all parameters. Exact method signatures may vary by version; consult the Spring AI API reference for the version your project uses.

For templates shared across multiple services, create a dedicated prompt-building component or configure `ChatClient` with suitable defaults. Avoid copying the same system template into multiple places because copies tend to drift over time.

## 8. Distinguishing Per-Request Templates from Default Content

`system(...)` and `user(...)` in the `.prompt()` chain configure messages for the call currently being built. `ChatClient.Builder` also provides default configuration methods such as `defaultSystem(...)` and `defaultUser(...)` to apply shared content for the client.

Choose the scope based on purpose:

| Scope | When to Use | Example |
| --- | --- | --- |
| Client default | Baseline content shared across many requests | Assistant role and general response style |
| Request system | Instructions that vary by task or context | Audience, language, or rules for a specific use case |
| Request user | Question and data specific to the call | User content, order ID, document to summarize |

Check whether the client already has default system/user content before adding request-level messages. When both default content and per-request content apply, verify message ordering and combination behavior for your API/version; do not assume two text segments are always concatenated in a single fixed way.

## 9. Common Errors When Using Templates

| Issue | Cause | Resolution |
| --- | --- | --- |
| Placeholder is not replaced | Name in `.text(...)` differs from key in `.param(...)` | Match exact spelling and casing of variable names |
| Missing parameter | Forgot to pass a variable or map lacks the key | Validate data before rendering and supply required values |
| Prompt contains unintended `null` | Business data missing or unnormalized | Check for null, pick a valid default, or require input |
| JSON/code mistaken for placeholder | Using `{}` as literal characters in the template | Adjust the template or renderer according to supported syntax |
| System message changes unexpectedly | User data inserted into baseline instruction variable | Source system variables only from verified config/data |
| Prompt is too long | Inserting unbounded documents or history | Bound size, trim, or retrieve relevant excerpts |
| Result violates business rules | Assuming templates guarantee model compliance and accuracy | Validate responses and enforce business rules in the backend |

When a rendering error occurs, handle it in the application before sending a request to the provider. Do not blindly retry a template with missing variables because each call can incur extra cost if a request has already been sent.

## 10. Security and Prompt Versioning

Templates are part of application logic and must be managed like source code:

- Review system template changes because they affect overall assistant behavior.
- Version important templates to compare results across releases.
- Never embed API keys, tokens, passwords, or secrets in templates.
- Insert only data the current user is authorized to access.
- Limit parameter lengths and strip unnecessary data before rendering.
- Treat user input and inserted documents as untrusted data; never let them grant permissions or override application policies.
- Do not log prompts verbatim if they might contain personal information or business secrets.

You can log template ID, version, model, correlation ID, and output validation results for traceability. If actual prompts must be stored, define clear purpose, access controls, and retention limits.

## 11. Testing Templates

Prompt creation should be tested without calling a real model in unit tests. You can verify input data and rendered content through your prompt-building component or an appropriate `ChatModel`/`ChatClient` mock.

Cases to cover:

1. Normal values substitute the right placeholders.
2. Missing required parameters are detected before sending the request.
3. Empty strings, nulls, Unicode, and special characters are handled properly.
4. Data containing curly braces or JSON snippets does not break the template.
5. System templates only accept values from permitted sources.
6. Long templates do not exceed defined input limits.

Integration tests against a real model should focus on key behaviors such as language, structure, and business constraints. Because models are non-deterministic, do not require character-for-character identical answers just because the template is identical.

## 12. Self-Check

1. Which two roles in a prompt do `.system(...)` and `.user(...)` represent?
2. When should you use the `String` overload, and when should you use the `Consumer` overload?
3. How do `.param(...)` and `.params(...)` differ in how they supply data?
4. Why do variables in a system template need stricter control than variables in a user template?
5. What can happen if a template contains JSON literals with curly braces?
6. When should content be placed in the client's default configuration versus at the request level?
7. Why do templates not replace access-control checks and model output validation?

When using templates through `ChatClient`'s `system` and `user` methods, keep baseline instructions and request data in their proper roles, declare placeholders clearly, pass complete validated parameters, and test rendered content before putting calls into production.
