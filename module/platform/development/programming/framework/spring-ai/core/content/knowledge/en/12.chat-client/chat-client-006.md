# Overriding Default Values Per Call

## Learning Objectives

After this lesson, you will be able to:

- Distinguish defaults configured on `ChatClient.Builder` from per-request configuration.
- Set default system instructions, advisors, and generation options for a `ChatClient`.
- Override options such as model or temperature on individual calls using the request-level API.
- Understand what happens when both client defaults and request-level values are present.
- Restrict which values may be overridden to protect costs, data, and application policies.
- Write tests to verify that requests use the expected values.

## 1. Why Have Defaults and Per-Request Overrides?

An application often has multiple tasks sharing a single `ChatClient`, yet each task may need different generation settings. For example, a customer support assistant needs short answers, while a report summarization feature requires more detail. Repeating the full configuration in every service leads to duplicate code that is hard to maintain.

Spring AI's `ChatClient.Builder` lets you configure default values so every request created from the client shares a baseline configuration. When a task requires different behavior, the request can supply its own values at call time.

You can think of this as two layers:

- **Client-level defaults:** shared policies set when building `ChatClient`, such as default system instructions, default model or temperature, and default advisors.
- **Request-level overrides:** values applied only to a single call, such as a different model, a different temperature, custom system/user content, or additional advisors.

Overriding allows reusing the client while staying flexible per task. The application must clearly define which values may change and who is permitted to decide them.

## 2. Setting Defaults When Building ChatClient

Example configuring a shared client for a support assistant:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("""
                        You are a customer support assistant.
                        Reply in English, politely and clearly.
                        Do not guess facts or make commitments outside policy.
                        """)
                .defaultOptions(OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.2)
                        .build())
                .build();
    }
}
```

In this example, `defaultSystem(...)` sets the default system instruction and `defaultOptions(...)` sets the default generation options for the client. Model names are only examples; the application must select a model supported by the actual provider and account.

`OpenAiChatOptions` is the options type specific to the OpenAI integration. If you use a different provider, use that provider's options type or generic `ChatOptions` when appropriate. Package names and builder methods may vary across Spring AI versions, so check the API of the dependency in use.

Do not place per-user data, order details, or sensitive content into defaults of a singleton `ChatClient`. Defaults should represent stable policies; request-specific data must be passed through that request's prompt.

## 3. Overriding Generation Options Per Request

A request can pass `ChatOptions` via `.options(...)`. For example, if a client defaults to temperature `0.2`, a creative writing task might increase diversity:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.stereotype.Service;

@Service
public class ContentService {

    private final ChatClient chatClient;

    public ContentService(ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String writeDraft(String topic) {
        return chatClient.prompt()
                .user("Write a short draft on the topic: " + topic)
                .options(OpenAiChatOptions.builder()
                        .temperature(0.7)
                        .build())
                .call()
                .content();
    }
}
```

On this call, the temperature specified at the request level is used for the request according to Spring AI/provider option-merging behavior. Unspecified fields may continue using default values, depending on merge rules and the adapter version. When you need certainty about an important field such as model, set that field explicitly or test the final request against the active provider.

In another example, a request can select a specific model:

```java
String answer = chatClient.prompt()
        .user("Summarize the following paragraph: " + text)
        .options(OpenAiChatOptions.builder()
                .model("gpt-4o")
                .temperature(0.1)
                .build())
        .call()
        .content();
```

Allow model switching only when the application maintains an approved model list. Never forward arbitrary model IDs sent by external clients directly to the provider if doing so could bypass cost limits, access permissions, or data policies.

## 4. Distinguishing Defaults from Request-Specific Prompt Content

Default options and prompt content are two separate concepts. `defaultOptions(...)` configures model invocation parameters; `.user(...)` and `.system(...)` supply message content for a single request.

For example, the client has a default system instruction about support tone, while each request carries a different question:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Customer asks: {question}\nOrder ID: {orderId}")
                .param("question", question)
                .param("orderId", orderId))
        .call()
        .content();
```

`.user(...)` content exists only for the current request. It does not alter the default system instruction configured on the builder.

If a task needs a different system instruction, you can pass `.system(...)` at the request level. However, do not assume a request-level system message automatically deletes or completely replaces `defaultSystem(...)`; depending on the API/version, both may be placed into the prompt as coexisting system messages. Verify the actual message ordering. If two instructions conflict, design separate clients for each policy or configure only one explicit system instruction for that request.

## 5. Example Using Defaults and Overrides by Business Mode

A service can determine the response mode from business rules and choose options accordingly. Never let API callers pass arbitrary temperature or model values directly without validation.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.stereotype.Service;

@Service
public class SummaryService {

    private final ChatClient chatClient;

    public SummaryService(ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String summarize(String document, boolean detailed) {
        double temperature = detailed ? 0.2 : 0.0;

        return chatClient.prompt()
                .user(user -> user
                        .text("Summarize the following document. {style}\n\n{document}")
                        .param("style", detailed
                                ? "Include background, key points, and conclusion."
                                : "State only the key points very concisely.")
                        .param("document", document))
                .options(OpenAiChatOptions.builder()
                        .temperature(temperature)
                        .build())
                .call()
                .content();
    }
}
```

In this example, the service determines `temperature` and guidance from a business parameter `detailed`. This keeps control on the server. A value of `0.0` does not guarantee identical or always-accurate results; it simply reduces sampling variance under supported conditions.

## 6. Overriding Advisors and Tools

Besides generation options, `ChatClient.Builder` also supports configuring defaults such as advisors and tools depending on the Spring AI version. Advisors can add capabilities like conversation history management, request observability, or prompt transformation.

A client can have default advisors configured on its builder, while a request passes per-request advisor parameters or selects task-appropriate configuration. Example passing advisor parameters per request:

```java
String answer = chatClient.prompt()
        .user("Answer the question: " + question)
        .advisors(advisorSpec -> advisorSpec
                .param("conversationId", conversationId))
        .call()
        .content();
```

This snippet illustrates passing parameters to an advisor at the request level; the advisor must be registered and support that parameter. Exact APIs and how default advisors merge with per-request advisors depend on the version. Check the documentation for the advisor in use.

For tools, provide only the tools needed for the task and enforce execution permissions on the server side. Do not treat the ability to attach tools per request as a reason to let external clients pick arbitrary functions in the application.

## 7. Precedence Rules and Avoiding Conflicts

When a property appears at both the client level and the request level, the request-level override is used for that call according to `ChatClient` and provider rules. However, exact merging semantics can differ across option types and versions.

Practical guidelines:

- Put only stable, shared values in defaults.
- Override only the fields that the task genuinely needs to change.
- Use the same provider options type for both defaults and requests whenever possible.
- Do not assume omitted fields in a request always clear or preserve defaults identically across all adapters; verify merge behavior.
- Avoid configuring the same value across multiple layers without a clear reason.
- Create separate `ChatClient` beans when two task groups have substantially different system policies, providers, or access permissions.

For example, if default options set model `gpt-4o-mini` and a request overrides only temperature, the default model is usually preserved. If the request also sets a model, the request-level model is used for that call, provided the provider supports it and the account has access.

## 8. Do Not Mutate Shared State Per Request

`ChatClient` is commonly shared as a singleton bean. Therefore, do not mutate builder configuration or shared per-user variables while the application processes concurrent requests.

Avoid doing the following:

```java
// Do not use: illustrates mutating a builder per request.
sharedBuilder.defaultOptions(
        OpenAiChatOptions.builder().temperature(userTemperature).build());
```

If concurrent requests modify defaults on the same builder or shared configuration, requests interfere with one another and behavior becomes unpredictable.

Create local options for each call instead:

```java
OpenAiChatOptions requestOptions = OpenAiChatOptions.builder()
        .temperature(0.4)
        .build();

return chatClient.prompt()
        .user(question)
        .options(requestOptions)
        .call()
        .content();
```

Do not store user data or conversation IDs in fields of a singleton service. Pass them via request parameters or appropriate context.

## 9. Controlling Overrides from External Clients

If your application's API allows clients to select a generation mode, translate free-form values into bounded business choices. For example, a client can send `style=concise` or `style=detailed`; the server maps those values to approved options.

Do not expose the following fields directly without strict control policies:

- Base URL or provider endpoint.
- API key or authentication headers.
- Arbitrary model IDs.
- Unbounded temperature, top-p, token limits, or retry counts.
- Arbitrary tool names or tool callbacks.

These values can inflate costs, cause denial of service, or expand access beyond intended bounds. Validate enums, enforce numeric bounds, check model allowlists, and apply per-user/tenant quotas.

## 10. Testing Override Behavior

Tests should verify that requests actually use the intended options. At minimum, include these cases:

| Case | What to Verify |
| --- | --- |
| No override passed | Request uses client defaults. |
| Single field overridden | Specified field changes per request while remaining fields follow defined merge rules. |
| Model override | Only models on the allowlist are accepted. |
| Invalid values | Request is rejected before calling the provider. |
| Two concurrent requests | Options from request A do not affect request B. |
| System instruction | Actual system message content and order match design. |
| Advisor/tool | Only authorized advisors and tools are applied. |

You can use a mock `ChatModel` or integration-layer test double to capture the `Prompt` and `ChatOptions` received. For real provider tests, use a test environment, dedicated credentials, and models confirmed to support the required options.

Do not assert the entire generated response against a fixed string if the goal is to verify override configuration. Check request structure, selected options, call counts, and more stable output criteria instead.

## 11. Diagnosing When Overrides Have No Effect

If a request-level change does not produce the expected behavior, check in order:

1. Verify the service uses the intended `ChatClient` bean and builder configuration.
2. Verify `.options(...)` is called on the right prompt before `.call()` or `.stream()`.
3. Check whether the options type is compatible with the active provider/model.
4. Check whether the provider supports the overridden field; some fields may be ignored or rejected.
5. Check whether default and request-level values conflict.
6. Inspect the final request using redacted logs (sensitive data masked) or a test double.
7. Verify model ID, access permissions, token limits, and Spring AI version.

If overriding system instructions has no effect, check whether the client has a default system message and whether the request is adding a second system message. When clearly distinct policies are needed, use separate clients with system instructions defined up front.

## 12. Key Takeaways

`ChatClient.Builder` lets you configure default system instructions, generation options, and supporting components for a shared client. Each request can pass its own content and override the options it needs via request-level APIs like `.options(...)`.

Keep defaults stable, build local overrides per request, validate client-supplied values, and verify the merge semantics of your provider and version. Never mutate builder or singleton configuration state while serving concurrent requests. For significantly different policies or system instructions, use separate `ChatClient` beans and test explicitly.

## Self-Check Questions

1. How do `defaultOptions(...)` and `.options(...)` differ in scope?
2. Why should you create local options instead of mutating a shared builder per request?
3. If only temperature is overridden, what must you verify regarding the remaining default fields?
4. Why shouldn't request-level `.system(...)` be assumed by default to remove `defaultSystem(...)`?
5. Which values need allowlisting or bounds when external clients can choose model invocation modes?
6. Which test cases help detect request overrides bleeding into one another?
