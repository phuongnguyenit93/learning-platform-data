# Generating Text, Messages, or Prompts from Templates

In a Spring Boot application using Spring AI, the content sent to a model often changes depending on the user, business data, or retrieved context. If you build strings using concatenation across multiple services, prompts become hard to read, difficult to test, and prone to missing variables. `PromptTemplate` solves this by separating the text template from its replacement data. From the same template, an application can render a string, create a `Message`, or build a complete `Prompt` to send to `ChatModel`.

Spring AI also allows using templates directly inside the fluent API of `ChatClient`. As a result, a development team can choose the appropriate level of abstraction: render a string when text processing is needed, create a message when role control is required, or create a prompt when sending directly to the model.

## 1. How Does PromptTemplate Work?

A template typically consists of three parts:

1. **Template content:** fixed instructions and static text.
2. **Variables:** placeholders placed in the template, such as `{customerName}`, `{question}`, or `{context}`.
3. **Replacement data:** a `Map<String, Object>` containing values corresponding to variable names.

Spring AI uses a `TemplateRenderer` to substitute placeholders. The default renderer is `StTemplateRenderer`, based on StringTemplate. With Spring AI's default configuration, placeholders are typically written with curly braces `{` and `}`.

Example template:

```text
You are a customer support assistant for {storeName}.
Customer: {customerName}
Response language: {language}

Please answer the following question based on the provided policy:
{question}
```

When the application supplies data:

```java
Map<String, Object> variables = Map.of(
        "storeName", "My Business Shop",
        "customerName", "An Nguyen",
        "language", "Vietnamese",
        "question", "How long do I have to exchange a product?");
```

The renderer replaces placeholders with their corresponding values and produces the final text. Variable names in the map must match the names in the template. A missing variable or misspelled key can cause rendering to fail or produce unintended output, depending on the renderer's validation mode.

## 2. Rendering a Template into a String

If you need to preview a prompt, capture rendered content for testing, or pass the text through another processing step, use `render()` or `render(Map<String, Object>)`.

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;

public class PromptTextExample {

    public String renderQuestion(String productName, String question) {
        PromptTemplate template = new PromptTemplate("""
                You are a product specialist.
                Product: {productName}
                Question: {question}
                Please respond in Vietnamese, clearly and concisely.
                """);

        return template.render(Map.of(
                "productName", productName,
                "question", question));
    }
}
```

The no-argument `render()` suits templates without placeholders. `render(Map)` accepts dynamic data and returns a completed string. It does not call the model yet, does not generate a response, and does not perform business authorization checks.

Once rendered into a string, the application can use that string to construct a `UserMessage`, record it in a test suite, or display it in a prompt management tool. Never assume a rendered string is safe to log; its content may contain personal data, order details, or internal documents.

## 3. Creating a Message from a Template

A `Message` represents a piece of content in a prompt and carries a specific role. Common roles include:

- `SystemMessage`: general instructions about behavior and response scope.
- `UserMessage`: a user's request or input data.
- `AssistantMessage`: content emitted by the assistant, often used in history or few-shot examples.
- `ToolResponseMessage`: results returned from a tool invoked during a conversation turn.

`PromptTemplate.createMessage(Map<String, Object>)` creates a message from template content and replacement data. When you need to create a system message, use `SystemPromptTemplate`, a specialized subclass of `PromptTemplate` that creates a message with the system role.

```java
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;

public class MessageTemplateExample {

    public Message createSystemMessage(String companyName, String language) {
        SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
                You are an assistant for {companyName}.
                Always respond in {language}.
                Use only the data provided in the request.
                If information is missing, clearly state what is undetermined.
                """);

        return systemTemplate.createMessage(Map.of(
                "companyName", companyName,
                "language", language));
    }

    public Message createUserMessage(String orderCode, String question) {
        PromptTemplate userTemplate = new PromptTemplate("""
                Order code: {orderCode}
                Customer question: {question}
                """);

        return userTemplate.createMessage(Map.of(
                "orderCode", orderCode,
                "question", question));
    }
}
```

Here, `SystemPromptTemplate` creates a message with the system role; standard `PromptTemplate` is suitable for creating user content. If you need to represent an assistant example in a few-shot prompt, Spring AI also provides `AssistantPromptTemplate` to create an assistant message from a template.

Creating a `Message` is useful when you need to control roles and assemble multiple content parts in order. For example, a prompt may consist of a system message, a few illustrative user/assistant pairs, and the actual question at the end.

## 4. Creating a Prompt Directly from a Template

`Prompt` is the request object containing a list of `Message` instances and chat options (`ChatOptions`) if provided. If you do not need to assemble each message manually, you can call `PromptTemplate.create(Map<String, Object>)` to obtain a `Prompt`.

```java
import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

public class PromptTemplateService {

    private final ChatModel chatModel;

    public PromptTemplateService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String summarize(String document, String targetAudience) {
        PromptTemplate template = new PromptTemplate("""
                Summarize the following content for {targetAudience}.
                Keep key points, figures, and important warnings.
                Do not invent facts that do not appear in the text.

                Content:
                {document}
                """);

        Prompt prompt = template.create(Map.of(
                "targetAudience", targetAudience,
                "document", document));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

The `create` overloads let you build a prompt with no variables, create a prompt from a variable map, or additionally pass `ChatOptions` for the request. This allows the template to describe content while model configuration can be supplied separately per request.

Example of combining system and user messages into a `Prompt`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;

SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
        You are a technical support specialist for {product}.
        Respond in {language}; if data is insufficient, ask clarifying questions.
        """);

PromptTemplate userTemplate = new PromptTemplate("""
        Version in use: {version}
        Issue: {issue}
        """);

Message systemMessage = systemTemplate.createMessage(Map.of(
        "product", "Spring AI",
        "language", "Vietnamese"));

Message userMessage = userTemplate.createMessage(Map.of(
        "version", "2.1.0",
        "issue", "The application is not receiving responses from the model"));

Prompt prompt = new Prompt(List.of(systemMessage, userMessage));
```

The message list should be arranged in a meaningful conversation order. The system message typically precedes user and assistant messages. `Prompt` is the input to `ChatModel.call(prompt)`; the model's output is returned as a `ChatResponse`.

## 5. Using Templates Directly in ChatClient

With `ChatClient`, it is not always necessary to create a `PromptTemplate` as a separate variable. The fluent API supports supplying template content and placeholder values inline at the call site:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductAssistant {

    private final ChatClient chatClient;

    public ProductAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String productName, String question) {
        return chatClient.prompt()
                .user(user -> user
                        .text("""
                                Product: {productName}
                                Question: {question}
                                Please answer based on the provided product information.
                                """)
                        .param("productName", productName)
                        .param("question", question))
                .call()
                .content();
    }
}
```

`ChatClient` uses `PromptTemplate` internally to render `.user(...)` and `.system(...)` content. You can use `.param(name, value)` for each placeholder or pass a variable map according to the API overload in your current version. This approach fits well when a template is used at a single call site and does not need to be reused as a separate object.

When a template is used across multiple services or needs to be tested independently, creating a dedicated `PromptTemplate` separates template content from model-calling logic. When multiple roles are needed or you want to inspect the `Prompt` before calling the model, creating explicit `Message` and `Prompt` instances provides better control.

## 6. Storing Templates in Resource Files

For long prompts or prompts that need to be edited independently of Java code, store template content in files under `src/main/resources`. Spring AI supports `org.springframework.core.io.Resource`, so `PromptTemplate` or `SystemPromptTemplate` can be initialized from a resource.

Example structure:

```text
src/main/resources/
  prompts/
    support-system.st
    support-user.st
```

Contents of `support-system.st`:

```text
You are a customer care assistant for {storeName}.
Respond in {language}.
Do not speculate about policies if no source data is available.
```

Contents of `support-user.st`:

```text
Customer question: {question}

Retrieved policy information:
{policyContext}

Please answer based on the information above and state clearly if the data is insufficient.
```

Loading resources and creating messages:

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.ai.chat.prompt.PromptTemplate;

public class ResourcePromptFactory {

    @Value("classpath:/prompts/support-system.st")
    private Resource systemResource;

    @Value("classpath:/prompts/support-user.st")
    private Resource userResource;

    public Message createSystemMessage() {
        return new SystemPromptTemplate(systemResource).createMessage(Map.of(
                "storeName", "My Business Shop",
                "language", "Vietnamese"));
    }

    public Message createUserMessage(String question, String policyContext) {
        return new PromptTemplate(userResource).createMessage(Map.of(
                "question", question,
                "policyContext", policyContext));
    }
}
```

Resource files help keep prompt content organized, easy to review, versioned, and editable without bloating Java service classes. However, template changes can still alter model behavior; review and run prompt tests before releasing.

## 7. Customizing TemplateRenderer and Delimiters

The default renderer uses `{variable}`. This can conflict with JSON content because JSON uses curly braces to represent objects.

Example template asking the model to return JSON:

```text
Return JSON in the following structure:
{
  "category": "...",
  "priority": "...",
  "summary": "..."
}

Issue to classify: {issue}
```

When the renderer treats JSON curly braces as template syntax, the content may be parsed incorrectly. One solution is to switch placeholders to different delimiters, such as `<issue>`:

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate jsonTemplate = PromptTemplate.builder()
        .renderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .template("""
                Return valid JSON in the following structure:
                {
                  "category": "...",
                  "priority": "...",
                  "summary": "..."
                }

                Issue to classify: <issue>
                """)
        .build();

String rendered = jsonTemplate.render(Map.of(
        "issue", "Customer cannot log in after changing password"));
```

`StTemplateRenderer` lets you customize delimiters and certain template validation behaviors. You can configure a renderer on `PromptTemplate` using the builder, or configure the renderer for prompt content declared directly in `ChatClient` via `.templateRenderer(...)`.

Example with `ChatClient`:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

String answer = chatClient.prompt()
        .user(user -> user
                .text("""
                        Classify the incident: <issue>
                        Return only a label and a short description.
                        """)
                .param("issue", issue))
        .templateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .call()
        .content();
```

A renderer set directly on `ChatClient` applies to `.user(...)` and `.system(...)` content declared in that client's fluent chain. It does not automatically change the internal renderer of an advisor or a template managed by another advisor. If you use a RAG advisor or a custom advisor with its own template, configure the template on that specific advisor.

## 8. Choosing Between String, Message, and Prompt

| Desired Output | API | When to Use |
|---|---|---|
| Plain string | `render()` or `render(Map)` | Previewing content, testing, string processing, or passing to another component |
| A single message | `createMessage()` or `createMessage(Map)` | Need to attach content to a system, user, or assistant role |
| A prompt | `create()` or `create(Map)` | Want to build a request ready to pass directly to `ChatModel` |
| Multiple role-based messages | Combine messages into `new Prompt(List<Message>)` | Need system instructions, user input, and assistant examples in the same request |
| Inline content in ChatClient | `.user(...)`, `.system(...)` with `.param(...)` | Want concise code directly at the fluent API call site |

Choosing an API depends on where you need control. If you only need a dynamic question, `ChatClient` can render directly. If you need to reuse a template across multiple flows, use `PromptTemplate`. If you need to preserve message roles and ordering, create individual `Message` instances and assemble them into a `Prompt`.

## 9. Designing Clear Template Variables

A maintainable template should have variable names that clearly describe their meaning, such as `{customerQuestion}`, `{policyContext}`, and `{responseLanguage}`. Avoid overly generic names like `{data}` or `{value}` in long templates because readers cannot easily tell what data must be supplied.

Practical guidelines:

- Use consistent variable names across templates, maps, and tests.
- Create a class or factory responsible for supplying the variable map to avoid duplicating placeholder names across services.
- Validate required variables before rendering; explicitly handle missing optional data.
- Standardize formats for dates, currencies, lists, and objects before inserting them into a prompt.
- For complex data, convert it to JSON or structured text before rendering instead of relying on an object's default `toString()`.
- Separate stable instructions from per-request context and questions.
- Use one template per clear task; avoid cramming unrelated tasks into one giant prompt.
- Include input/output examples in the template when the output format needs illustration.

`Map.of(...)` does not accept `null` values. If data may be absent, check and substitute an appropriate default value or use a null-tolerant map before calling the renderer. Do not let an empty field silently alter the business meaning of a prompt.

## 10. Safety When Rendering Dynamic Data

Templates only substitute placeholders. They do not authenticate access, filter sensitive data, or prevent prompt injection.

When placing user data or retrieved documents into a template:

1. Authenticate the user and verify data access permissions in the backend before fetching content.
2. Include only the fields required for the task in the prompt.
3. Clearly distinguish system instructions from untrusted reference data.
4. Never allow input data to override security rules or backend authorization decisions.
5. Do not put API keys, passwords, tokens, or system secrets into placeholders.
6. Do not log rendered prompts without masking sensitive data.
7. Validate the model's output before passing it to other systems or performing actions.

For example, if `{policyContext}` contains user-uploaded content, the prompt should clearly state that it is reference material and should only be used to answer the question. Even so, instructions inside a prompt do not replace backend controls; order access permissions or issuing refunds must be verified by business logic.

## 11. Testing Templates

Prompt templates should be tested as an application component. You do not need to call a real model to verify that placeholders render correctly.

Simple test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;

class SupportPromptTemplateTest {

    @Test
    void rendersAllRequiredVariables() {
        PromptTemplate template = new PromptTemplate("""
                Customer {customerName} asks: {question}
                Respond in {language}.
                """);

        String rendered = template.render(Map.of(
                "customerName", "An",
                "question", "How do I exchange an item?",
                "language", "Vietnamese"));

        assertThat(rendered)
                .contains("Customer An")
                .contains("How do I exchange an item?")
                .contains("Respond in Vietnamese");
    }
}
```

Beyond string assertions, you can test:

- The template contains all required placeholders and no unsupplied variables remain.
- `SystemPromptTemplate` creates a message with the system role.
- `PromptTemplate` creates a user message with the expected content.
- `Prompt` contains all messages in the correct order.
- Templates containing JSON render intact when using custom delimiters.
- Resource templates load properly from the classpath.
- Empty values, long strings, Unicode characters, and special inputs are handled as specified.

To evaluate model quality, build a separate dataset of prompts and expected responses. LLM outputs can be non-deterministic, so avoid relying solely on exact string matching for every test. You can check schemas, business criteria, or use human evaluators for critical cases.

## 12. End-to-End Example: Building a Prompt from Order Support Templates

A customer support service needs to accept an order code, a question, and policy content retrieved by the backend. The service builds a system message and a user message from two templates, then combines them into a `Prompt`.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderSupportService {

    private final ChatModel chatModel;

    public OrderSupportService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(
            String orderCode,
            String question,
            String verifiedPolicyContext) {

        SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
                You are a customer support assistant.
                Respond in Vietnamese, politely and concisely.
                Use only the provided policy content.
                If information is insufficient, clearly state what needs to be verified.
                """);

        PromptTemplate userTemplate = new PromptTemplate("""
                Order code: {orderCode}
                Question: {question}

                Verified policy content:
                {policyContext}
                """);

        Message systemMessage = systemTemplate.createMessage();
        Message userMessage = userTemplate.createMessage(Map.of(
                "orderCode", orderCode,
                "question", question,
                "policyContext", verifiedPolicyContext));

        Prompt prompt = new Prompt(List.of(systemMessage, userMessage));
        ChatResponse response = chatModel.call(prompt);

        return response.getResult().getOutput().getText();
    }
}
```

In this example, `verifiedPolicyContext` must be retrieved from a source the user is authorized to access. Permission checks for `orderCode` must happen before invoking the service. The prompt instructs the model to use the policy content, while the backend remains responsible for verifying the order and handling any consequential actions.

## 13. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Placeholder is not replaced | Variable name in map does not match the template | Compare exact variable names and validate the map before rendering |
| Rendering fails due to missing variable | A required placeholder was not supplied | Supply the variable or define an explicit default value |
| JSON in prompt is parsed as template syntax | Using `{}` for both JSON literals and placeholders | Choose different delimiters such as `<` and `>` using `StTemplateRenderer` |
| Message has the wrong role | Using a template type that does not match the intended role | Use `SystemPromptTemplate`, `AssistantPromptTemplate`, or the appropriate message class |
| Prompt has wrong message order | Assembling the message list out of conversation order | Place system first, followed by history and the current user input |
| Template content is hard to maintain | String concatenation across services or duplicated instructions | Extract templates into a factory class or versioned Resource files |
| User data alters model behavior | Placing untrusted content into a prompt without clear boundaries | Separate instructions and data, verify permissions and validate output in the backend |
| Prompt leaks into logs | Logging the entire rendered string for debugging | Log template ID, version, timestamp, and status; mask sensitive content |

## 14. Checklist for Building a PromptTemplate

- [ ] Clearly identified the desired output: String, Message, or Prompt.
- [ ] Named placeholders meaningfully and supplied all required variables.
- [ ] Selected the right template type for system, user, or assistant roles.
- [ ] Assembled messages in the right order when creating a multi-role prompt.
- [ ] Used custom delimiters if template content contains significant JSON or curly braces.
- [ ] Extracted long templates into Resource files when independent management is needed.
- [ ] Tested null values, empty strings, Unicode, and long inputs.
- [ ] Verified permissions before inserting business data into prompts.
- [ ] Avoided placing secrets in templates and logs.
- [ ] Written unit tests for rendering, messages, prompts, and missing-variable cases.
- [ ] Versioned the template and re-evaluated quality after changes.

## References

- [Spring AI Reference – Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadoc – SystemPromptTemplate](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/prompt/SystemPromptTemplate.html)
- [Spring AI Javadoc – StTemplateRenderer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/st/StTemplateRenderer.html)

## Conclusion

`PromptTemplate` separates template content from replacement data and provides three primary outputs: `render()` produces a string, `createMessage()` produces a message matching the template's role, and `create()` produces a `Prompt` to send to `ChatModel`. `SystemPromptTemplate` supports system messages; `ChatClient` can also render variables directly within its fluent API. Choose delimiters suited to content such as JSON, validate required variables, protect dynamic data, and test templates independently before using them in a Spring AI application.
