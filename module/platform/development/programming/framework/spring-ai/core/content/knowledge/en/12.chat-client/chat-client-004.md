# Combining Text, Resources, and Parameters in a Request

In a Spring Boot application integrating AI models, content sent to the model typically consists of stable instructions, per-request questions, and business data loaded from the system. Spring AI's `ChatClient` lets you assemble these parts in a single call using direct text, `Resource`, and template parameters. This allows long content to be managed in separate files while dynamic data is passed from services at runtime.

`ChatClient` constructs a `Prompt` from system and user messages and sends it to `ChatModel`. The fluent API supports both string content and content read from `org.springframework.core.io.Resource`. When placeholders in text or a `Resource` need to be substituted, use the `PromptSystemSpec` or `PromptUserSpec` consumer along with `.param(...)` or `.params(...)`.

## 1. Components of a ChatClient Request

A request typically contains the following components:

| Component | Role | Example |
|---|---|---|
| System text | Stable instructions about role, scope, and how to respond | "You are an order support assistant, reply in English" |
| User text | The specific question or task for the current turn | "Check the exchange eligibility for this order" |
| Resource | Template content packaged with or supplied via a Spring `Resource` | `classpath:/prompts/order-user.st` |
| Template parameters | Values replacing placeholders in system/user templates | `orderCode`, `question`, `policyContext` |
| Message metadata | Metadata attached to messages for downstream advisors or processors | `requestId`, `tenantId`, `source` |
| Chat options | Model-controlling parameters such as model ID, temperature, or output limits | `ChatOptions` or provider-specific options |

These components serve distinct purposes. `.param(...)` substitutes variables in template content; `.metadata(...)` attaches metadata to a message; `.options(...)` configures the model call. Do not use metadata to pass a variable that a template needs to render.

## 2. Creating ChatClient and Sending Direct Text

Spring Boot auto-configuration provides `ChatClient.Builder` once the application includes an appropriate model starter. You can inject the builder and build a `ChatClient` in a service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SimpleAssistant {

    private final ChatClient chatClient;

    public SimpleAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        return chatClient.prompt()
                .system("You are a Spring AI technical assistant. Reply in English.")
                .user(question)
                .call()
                .content();
    }
}
```

`prompt()` starts a new request. `.system(String)` sets the system content, and `.user(String)` sets the user content. `.call()` selects synchronous invocation; `.content()` executes the call and returns the text as a `String`.

If you already have a complete question, you can use `chatClient.prompt(question).call().content()` as shorthand. When you need placeholder substitution or message metadata, use the consumer form for more detailed configuration.

## 3. Passing Parameters to Templates with param and params

When content contains placeholders, declare the text inside the consumer and pass the corresponding values:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Product: {productName}
                        Question: {question}
                        Please answer concisely in English.
                        """)
                .param("productName", "500 ml Insulated Bottle")
                .param("question", "How long does the product keep drinks hot?"))
        .call()
        .content();
```

`.param(name, value)` adds a single variable. If you already have multiple variables in a `Map<String, Object>`, use `.params(map)`:

```java
import java.util.Map;

Map<String, Object> parameters = Map.of(
        "productName", "500 ml Insulated Bottle",
        "question", "How long does the product keep drinks hot?",
        "language", "English");

String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Product: {productName}
                        Question: {question}
                        Response language: {language}
                        """)
                .params(parameters))
        .call()
        .content();
```

You can use parameters in system templates the same way:

```java
String answer = chatClient.prompt()
        .system(system -> system
                .text("You are an assistant for {shopName}. Please reply in {language}.")
                .param("shopName", "My Business Shop")
                .param("language", "English"))
        .user("I would like to ask about my order.")
        .call()
        .content();
```

Spring AI uses a template renderer to replace placeholders when building the prompt. The default renderer recognizes variables using `{name}` syntax. Placeholder names must match the keys passed to `.param(...)` or `.params(...)`.

### 3.1. Parameters Are Data, Not a Security Mechanism

Placeholder substitution separates template structure from data, but it does not validate data, enforce access control, or prevent prompt injection on its own. If a variable contains user-uploaded content, the model can still interpret that content as part of the prompt.

Before inserting data into a template, the backend must:

- Authenticate the user and verify authorization to access the record or document.
- Select only the fields needed for the task.
- Normalize dates, currencies, lists, and objects into clear formats.
- Separate trusted instructions from untrusted reference content.
- Never pass API keys, passwords, access tokens, or system secrets into templates.

Java's `Map.of(...)` does not allow `null` keys or values. If a variable might be absent, define a default value or remove the optional placeholder from the template before rendering. Do not turn missing data into the literal string `"null"` unintentionally.

## 4. Putting Template Content in a Resource

When a system prompt or user prompt is long, changes frequently, or needs to be reviewed independently from Java code, store the content as a file under `src/main/resources`.

Example structure:

```text
src/main/resources/
  prompts/
    order-system.st
    order-user.st
```

Contents of `order-system.st`:

```text
You are a customer care assistant for {shopName}.
Reply in {language}, politely and clearly.
Only state facts grounded in the provided policy.
If data is missing, clearly explain what needs verification.
```

Contents of `order-user.st`:

```text
Order code: {orderCode}
Customer question: {question}

Policy retrieved by the system:
{policyContext}

Please answer based on the policy content above.
```

`Resource` is Spring Framework's abstraction for content originating from the classpath, filesystem, or other resource sources. For templates packaged with the application, `classpath:` is usually the easiest option to deploy and version.

## 5. Combining a Resource and Parameters in the Same Request

To render placeholders in a `Resource`, use a consumer and call `.text(resource)` or `.text(resource, charset)`, then supply variables with `.param(...)` or `.params(...)`.

Example of injecting a `Resource` and building a request:

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistant {

    private final ChatClient chatClient;
    private final Resource systemTemplate;
    private final Resource userTemplate;

    public OrderAssistant(
            ChatClient.Builder builder,
            @Value("classpath:/prompts/order-system.st") Resource systemTemplate,
            @Value("classpath:/prompts/order-user.st") Resource userTemplate) {
        this.chatClient = builder.build();
        this.systemTemplate = systemTemplate;
        this.userTemplate = userTemplate;
    }

    public String answer(
            String orderCode,
            String question,
            String verifiedPolicyContext) {

        return chatClient.prompt()
                .system(system -> system
                        .text(systemTemplate, StandardCharsets.UTF_8)
                        .params(Map.of(
                                "shopName", "My Business Shop",
                                "language", "English")))
                .user(user -> user
                        .text(userTemplate, StandardCharsets.UTF_8)
                        .params(Map.of(
                                "orderCode", orderCode,
                                "question", question,
                                "policyContext", verifiedPolicyContext)))
                .call()
                .content();
    }
}
```

In this example, both system and user load their content from a `Resource`. The values `shopName`, `language`, `orderCode`, `question`, and `policyContext` are substituted when the request is constructed. Use the overload taking `StandardCharsets.UTF_8` to explicitly specify template encoding, especially when the content includes non-ASCII characters.

`verifiedPolicyContext` must be retrieved by the backend from sources the user is authorized to view. Placing data inside a placeholder does not make that data trustworthy; the model can still encounter malicious instructions inside documents. Order access permissions and any consequential actions must be verified on the backend.

### 5.1. Using a Resource Without Placeholders

If the file contains only static text, you can pass the `Resource` directly:

Assuming `systemResource` and `userResource` have been injected or loaded from valid `Resource` sources:

```java
String answer = chatClient.prompt()
        .system(systemResource)
        .user(userResource)
        .call()
        .content();
```

The `system(Resource)` and `user(Resource)` overloads fit complete static content. When the file contains placeholders to replace, use the consumer form `.system(spec -> spec.text(resource).param(...))` or `.user(spec -> spec.text(resource).params(...))` to supply data to the renderer.

## 6. Mixing Direct Text with a Resource

A prompt can use direct system text and a user template from a `Resource`, or vice versa. Each part retains its own role in the prompt:

The following snippet assumes `chatClient`, `questionTemplate`, `productName`, `version`, and `question` are provided in the service:

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;

String answer = chatClient.prompt()
        .system("""
                You are a technical assistant.
                Do not disclose internal information or configuration secrets.
                If the question is unclear, ask for clarification.
                """)
        .user(user -> user
                .text(questionTemplate, StandardCharsets.UTF_8)
                .params(Map.of(
                        "product", productName,
                        "version", version,
                        "question", question)))
        .call()
        .content();
```

Here, the system instruction is a short Java string while the user content lives in a `Resource` and receives dynamic values. You can reverse this organization if the system prompt is long and user input is just a prepared string.

Do not think of calling `.system(...)` followed by `.user(...)` as concatenating two strings into a single message. They create separate messages with distinct roles in the `Prompt`. If you need a single user message containing both fixed text and dynamic data, put all necessary content into one user template or assemble a complete string before calling.

## 7. Setting Default System or User Templates on the Builder

If multiple requests share the same system instruction, you can configure it as a default when creating `ChatClient`. The builder supports `defaultSystem(...)` and `defaultUser(...)` with a `String`, `Resource`, or consumer spec.

Example configuring a system `Resource` as the default:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;

@Configuration
public class AssistantClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            @Value("classpath:/prompts/assistant-system.st") Resource systemTemplate) {

        return builder.defaultSystem(system -> system
                        .text(systemTemplate, StandardCharsets.UTF_8)
                        .param("shopName", "My Business Shop"))
                .build();
    }
}
```

If the default template still has a per-request variable, you can supply additional parameters at call time:

```java
String answer = assistantChatClient.prompt()
        .system(system -> system.param("language", "English"))
        .user(question)
        .call()
        .content();
```

In this example, the default system template contains `{shopName}` and `{language}`. The builder sets the default value for `shopName`; the request supplies `language` without repeating the entire system text.

When runtime provides new system or user text, that text replaces the corresponding default text. Parameters and metadata provided at runtime are merged with default parameters and metadata according to `ChatClient`'s rules. Clearly define which values are defaults and which must vary per request so you do not accidentally overwrite shared instructions.

## 8. Distinguishing param, metadata, and options

These API groups serve different purposes:

| API | Effect | Replaces Placeholders? |
|---|---|---|
| `.param("name", value)` | Supplies one value for a message template variable | Yes |
| `.params(map)` | Supplies multiple template values at once | Yes |
| `.metadata("key", value)` | Attaches metadata to a message for downstream processors | No |
| `.options(builder)` | Configures the model and generation behavior for the request | No |
| `.toolContext(map)` | Passes context for tool execution | No |

Example attaching metadata alongside parameters:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Question about order {orderCode}: {question}")
                .param("orderCode", orderCode)
                .param("question", question)
                .metadata("requestId", requestId)
                .metadata("source", "order-support"))
        .call()
        .content();
```

`orderCode` and `question` are inserted into the message content. `requestId` and `source` are metadata attached to the message, not interpolated into the template string. Metadata is useful for advisors, tracing, or application-side processing; do not assume every provider sends this metadata to the model or stores it the same way.

## 9. When to Use String, Resource, or Pre-Built Prompt?

| Supply Mechanism | Use When | Things to Watch For |
|---|---|---|
| `.user(String)` or `.system(String)` | Content is short, complete, and used in one place | Inconvenient when many placeholders exist or independent versioning is needed |
| Consumer `.text(String).param(...)` | Short template with dynamic data | Variable names must stay consistent; validate data before rendering |
| `.user(Resource)` or `.system(Resource)` | Fixed content stored in a file | File must exist on the runtime classpath or valid `Resource` source |
| Consumer `.text(Resource).params(...)` | Long template needing versioning and multiple variables | Specify charset explicitly; verify all placeholders and variables |
| `.prompt(Prompt)` | Application already builds prompts and messages in another layer | Must manage message order, roles, and `ChatOptions` manually |

Not every sentence needs to be moved into a `Resource`. Short, single-use text can stay in Java code. Long instructions, shared templates, or prompts reviewed independently by domain teams usually belong in a `Resource`.

## 10. Handling Braces in JSON and Special Content

The default renderer uses `{variable}` to identify placeholders. If a template contains a JSON literal, the JSON curly braces can conflict with variable syntax.

Example template:

```text
Return JSON matching this structure:
{
  "status": "...",
  "reason": "..."
}

Request to process: {question}
```

You can change the delimiters for the request using `StTemplateRenderer`:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Return JSON with the structure:
                        {
                          "status": "...",
                          "reason": "..."
                        }
                        Request: <question>
                        """)
                .param("question", question))
        .templateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .call()
        .content();
```

A renderer configured directly on the request applies to system/user content defined in `ChatClient`'s fluent chain. It does not automatically change the internal renderer inside an advisor such as `QuestionAnswerAdvisor`; if an advisor has its own template, configure the renderer on that advisor directly.

## 11. Notes on Resource and Multimodal Content

`text(Resource)` reads a `Resource` as text for a message. If you want to send images or other media, the API uses `.media(MimeType, Resource)` with an appropriate MIME type, and the model/provider must support that modality. These two purposes are distinct:

- `text(Resource)`: reads a text/template file to create message text.
- `media(mimeType, resource)`: attaches media data to a user message.

Do not pass an image via `text(Resource)` expecting the model to interpret binary bytes. For media, verify size limits, supported formats, how the provider bills usage, and file access permissions before sending.

## 12. Testing Combining Text, Resources, and Parameters

Prompt templates should be tested independently before calling a real provider. You can write tests for `Resource` files, verify placeholders, and confirm that the request is built with the right message roles.

Example verifying that a `Resource` exists and renders properly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.core.io.ClassPathResource;

class OrderPromptResourceTest {

    @Test
    void rendersOrderTemplateFromClasspathResource() {
        var resource = new ClassPathResource("prompts/order-user.st");
        var template = new PromptTemplate(resource);

        String rendered = template.render(Map.of(
                "orderCode", "ORD-1001",
                "question", "What are the exchange conditions?",
                "policyContext", "The product must still have its original tags intact."));

        assertThat(rendered)
                .contains("ORD-1001")
                .contains("What are the exchange conditions?")
                .contains("The product must still have its original tags intact.");
    }
}
```

This example tests the `Resource` and renderer at the template level. For `ChatClient` integration tests, use a mock `ChatModel` or test double to verify the `Prompt` content sent, avoiding real provider calls in unit tests.

Your test suite should cover:

- The `Resource` is present on the packaged artifact's classpath.
- UTF-8 localized files are read with the correct UTF-8 encoding.
- All required placeholders have values.
- Empty strings, `null`, long strings, and special characters are handled per convention.
- System and user messages are assigned the right roles.
- Runtime parameters hold expected values and do not leak another tenant's data.
- JSON literals do not collide with placeholders when custom delimiters are used.
- Changes to `Resource` files are retested before release.

## 13. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Resource` not found | Wrong classpath path or file was not packaged | Check `src/main/resources`, filenames, and JAR contents |
| Corrupted diacritics / encoding issues | `Resource` read using the wrong charset | Use the `text(resource, StandardCharsets.UTF_8)` overload |
| Placeholders are not substituted | Used `.user(Resource)` directly when variables are needed, or missing `.param/.params` | Use the consumer `.user(spec -> spec.text(resource).params(...))` |
| Missing template variable | Placeholder name does not match a key in the map | Check variable names and validate the map before calling |
| JSON treated as template syntax | `{}` braces in JSON collide with the default delimiters | Choose different delimiters using `StTemplateRenderer` |
| Default system content disappears | Request provides new system text and replaces the default text | Pass only parameters if keeping defaults; if replacing, explicitly re-include shared instructions |
| `null` variable causes an error | `Map.of` disallows `null` or template fails on missing fields | Determine default/optional values before rendering |
| Prompt contains unauthorized user data | Backend inserted `Resource`/context without checking permissions | Authenticate permissions and filter data before building the request |
| Unusually long prompt | `Resource` or context contains duplicate/excessive content | Trim templates, bound context, and monitor token usage |

## 14. Pre-Production Checklist for ChatClient

- [ ] Identified which parts are system text, user text, and dynamic data.
- [ ] Selected `String` or `Resource` based on length and template management needs.
- [ ] Used `.param(...)` or `.params(...)` for all placeholders requiring substitution.
- [ ] Explicitly specified UTF-8 for `Resource` files containing localized or non-ASCII text.
- [ ] Distinguished template parameters, message metadata, and `ChatOptions`.
- [ ] Understood how request-specific system/user content interacts with Builder defaults.
- [ ] Resolved JSON brace conflicts using appropriate delimiters.
- [ ] Verified access permissions before placing business data into prompts.
- [ ] Kept secrets out of `Resource` files, template parameters, and logs.
- [ ] Tested `Resource` loading in the packaged classpath and verified prompts with a mock model.
- [ ] Re-evaluated output quality whenever template content changes.

## References

- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – ChatClient.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.Builder.html)
- [Spring AI Reference – Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI Javadoc – ChatClient.PromptUserSpec](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.PromptUserSpec.html)
- [Spring AI Javadoc – ChatClient.PromptSystemSpec](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.PromptSystemSpec.html)

## Conclusion

`ChatClient` allows combining system text, user text, content from a `Resource`, and template parameters in a single request. Use `String` for short, self-contained text; use `Resource` for long or independently managed templates; and use `.param(...)` and `.params(...)` to bind dynamic data into the right placeholders. During implementation, distinguish parameters from metadata and options, understand how requests override defaults, read `Resource` files with explicit encoding, and validate data before sending it to the model.
