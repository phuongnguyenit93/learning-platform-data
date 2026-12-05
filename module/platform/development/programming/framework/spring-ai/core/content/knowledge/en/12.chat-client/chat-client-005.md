# Configuring defaultSystem, defaultUser, and defaultOptions

`ChatClient` lets you configure default values right when building the client. The three settings `defaultSystem`, `defaultUser`, and `defaultOptions` help applications reuse shared instructions, a default task, and generation parameters across multiple invocations. As a result, business code does not have to repeat the same system message or model configuration on every request.

In Spring AI, defaults are configured on `ChatClient.Builder` and then packaged into a `ChatClient`. When calling the client, the application can rely on those defaults or supply request-specific content and options. Understanding this boundary prevents leaking request data into shared configuration or accidentally applying wrong model options.

The examples below follow common Spring AI 1.x APIs. Package names, builder signatures, and specific options may vary depending on the Spring AI version and provider.

## 1. Why Configure Defaults?

An application often handles many conversation requests that share a common set of rules:

- The assistant always plays a technical support or customer support role.
- Answers default to English with a clear and polite tone.
- The model uses a low temperature to reduce variance in classification tasks.
- Output tokens are capped to fit the UI.

Repeating these values in every call easily leads to inconsistent code. `ChatClient.Builder` lets you define one set of defaults and create a reusable client across the application.

| Setting | Purpose | Example |
|---|---|---|
| `defaultSystem(...)` | Default system instruction for the client | Role, language, rules, and general boundaries |
| `defaultUser(...)` | Default user content when a request provides no user message | A fixed task for a specialized client |
| `defaultOptions(...)` | Default model options | Model ID, temperature, token limit if supported by provider |

Defaults suit stable behavior for a use case. Data that varies by user, order, or request still needs to be passed on each call.

## 2. Configuring defaultSystem

A system message describes the role, goal, and general rules the model should follow. You can configure it when building `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                You are a customer support assistant for the store.
                Reply in English, clearly and politely.
                Use only the provided data or tool results.
                If evidence is missing, clearly state what information is missing.
                Do not invent policies, deadlines, or commitments.
                """)
            .build();
    }
}
```

Once the client is built, requests that do not declare their own system message will use the default instruction:

```java
String answer = supportChatClient.prompt()
    .user("I would like to know the product return and exchange conditions.")
    .call()
    .content();
```

`defaultSystem` is the right place for a client's stable rules. Do not put customer-specific or request-specific data here because the client is typically shared across concurrent requests. When dynamic data is needed, pass it through the user message or per-call prepared context.

If a request specifies its own system message, the request-level content is used according to that API version's behavior instead of the corresponding default. Therefore, avoid letting calling code arbitrarily override foundational security or access-control rules. Those rules must still be enforced on the backend rather than relying solely on prompts.

## 3. Configuring defaultUser

`defaultUser(...)` defines default user content when a request does not supply its own user message. It is useful for a `ChatClient` dedicated to a single fixed task, such as a client specialized in explaining concepts or generating a summary for a standard prompt.

Example:

```java
@Bean
ChatClient glossaryChatClient(ChatClient.Builder builder) {
    return builder
        .defaultSystem("You are an assistant that explains technical terms in English.")
        .defaultUser("Explain the concept of dependency injection in Spring with a short example.")
        .build();
}
```

You can invoke the client without providing a user message in the request:

```java
String explanation = glossaryChatClient.prompt()
    .call()
    .content();
```

If the request provides its own user message, the default user content is not used as a replacement or automatically concatenated to that message. For example:

```java
String explanation = glossaryChatClient.prompt()
    .user("Explain inversion of control in Spring.")
    .call()
    .content();
```

In the second call, the request's user message is the question sent. `defaultUser` is not a system instruction; do not use it to store security rules or mandatory application policies. For typical interactive clients, requests almost always have their own question, so `defaultUser` is usually unnecessary. It is better suited to specialized clients with a clear default task.

## 4. Configuring defaultOptions

`defaultOptions(...)` accepts a `ChatOptions` object to configure default generation parameters. Common properties include model, temperature, and output token limit, depending on the abstraction and provider support.

Example using generic options:

```java
import org.springframework.ai.chat.prompt.ChatOptions;

@Bean
ChatClient conciseChatClient(ChatClient.Builder builder) {
    ChatOptions defaults = ChatOptions.builder()
        .temperature(0.2)
        .maxTokens(400)
        .build();

    return builder
        .defaultSystem("Reply concisely and accurately in English.")
        .defaultOptions(defaults)
        .build();
}
```

`temperature` adjusts randomness in sampling on providers that support it. Lower values generally fit tasks needing more consistent responses, though they do not guarantee identical or always-correct output. `maxTokens` caps output tokens per the API/provider; setting the limit too low can truncate responses.

If provider-specific options are needed, you can pass the corresponding `ChatOptions` implementation, such as `OpenAiChatOptions` for OpenAI integration. Doing so couples the client to that provider's options type and makes switching providers harder. Only use provider-specific properties when the use case truly requires them.

## 5. Combining All Three Settings in One ChatClient

The following example creates a dedicated customer support client with a stable system message, a default user message for a general task, and default options:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportAiConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        ChatOptions options = ChatOptions.builder()
            .temperature(0.2)
            .maxTokens(500)
            .build();

        return builder
            .defaultSystem("""
                You are a customer support assistant.
                Always reply in English using a polite tone.
                Do not invent facts, policies, or order statuses.
                If data is missing, state so clearly.
                """)
            .defaultUser("Please answer the following customer support question.")
            .defaultOptions(options)
            .build();
    }
}
```

For a specific question, the request can supply its own user message:

```java
String answer = supportChatClient.prompt()
    .user(user -> user.text("""
        Customer question: {question}
        Authorized order data:
        <order_context>{orderContext}</order_context>
        """)
        .param("question", question)
        .param("orderContext", orderContext))
    .call()
    .content();
```

Here, the default system message and default options still apply; the request's user message supplies dynamic content for the request. `orderContext` must be retrieved by the backend after authorization checks, not taken from model-generated instructions.

## 6. Overriding Defaults Per Request

Default values do not prevent a request from changing content or options when there is a clear reason. For instance, a classification task needs a low temperature, whereas creative writing can use a higher value.

```java
import org.springframework.ai.chat.prompt.ChatOptions;

String creativeAnswer = supportChatClient.prompt()
    .system("Provide several creative phrasings, without adding new facts.")
    .user("Write three short introductory sentences for the new product.")
    .options(ChatOptions.builder()
        .temperature(0.7)
        .maxTokens(250)
        .build())
    .call()
    .content();
```

In this example, the system message and options specified on the request replace or override the corresponding defaults according to `ChatClient` and provider merging behavior. Option fields not specified by the request may continue using default values. Merge details and support levels depend on the Spring AI/provider version, so check the specific API and test when switching providers.

Override defaults only when the use case demands it. If every request replaces the entire system prompt or all options, the defaults may be scoped improperly or a single client is being stretched across too many disparate purposes.

## 7. Creating Multiple ChatClient Beans with Distinct Defaults

An application may serve multiple distinct AI use cases. For example, a customer support assistant needs policy system instructions; a ticket classifier needs deterministic output and a small token limit; a content generator needs a more flexible style.

You can declare separate beans from the builder:

```java
@Configuration
public class AiUseCaseConfiguration {

    @Bean("supportClient")
    ChatClient supportClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are a customer support assistant. Reply in English.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.2)
                .maxTokens(500)
                .build())
            .build();
    }

    @Bean("classificationClient")
    ChatClient classificationClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Classify the request according to the provided schema. Do not explain beyond the result.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.0)
                .maxTokens(180)
                .build())
            .build();
    }
}
```

Inject the intended client with a qualifier:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class TicketClassifier {

    private final ChatClient chatClient;

    public TicketClassifier(@Qualifier("classificationClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }
}
```

The beans in this example share the builder provided by Spring AI. If the application has multiple providers or multiple `ChatModel` beans, explicitly wire the corresponding builder/model using conditional configuration, `@Qualifier`, or appropriate profiles. Do not rely on bean creation order to select a provider implicitly.

Splitting clients by use case gives each request group consistent system prompts and options. It also makes testing, model observability, and updating individual policies easier.

## 8. Managing Configuration Scope and Lifecycle

`ChatClient` is typically created once at Spring startup and injected into shared services. Therefore:

- Only put stable values in defaults, never request-specific information.
- Do not mutate a shared builder while handling requests.
- Do not store user messages, order data, or session details in fields of a singleton client.
- Create fresh prompts and parameters for each request.
- If configurations differ significantly, create separate clients instead of constantly overriding defaults.

A default system message is not an authorization boundary. The backend must verify identity, access rights, and data before building the prompt. User input or retrieved documents may contain prompt injection; wrapping them in labeled data sections only helps the model understand structure and does not replace security checks in code.

## 9. Testing Default Values

You can test client configuration without calling a real model by testing the builder/configuration and mocking the model at the right integration boundary. Scenarios to cover include:

1. A request without a system message receives the configured default instruction.
2. A request with its own system message applies content according to the request contract.
3. A request without a user message uses `defaultUser` if the client declares one.
4. A request with its own user message uses the request content.
5. Default options are sent properly to the model; per-request options override the required fields.
6. Two use-case-specific clients do not accidentally inherit each other's system prompt or options.
7. No request data or secrets are retained on the shared client.

In unit tests, mock `ChatModel` to inspect the actual `Prompt` passed down to the model and assert messages/options. In integration tests, invoke the real provider in a dedicated environment to verify the model supports the chosen options. Do not assert free-form generated answers against an exact constant string since outputs can be non-deterministic.

## 10. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| System instruction is duplicated | Default system set and similar instructions appended again per request | Decide which rules belong in defaults and which apply per request |
| Request does not use intended user message | Client falls back to `defaultUser` because request omitted `.user(...)` | Pass an explicit user message for every interactive request |
| Options have no effect | Provider does not support that field or request overrides the default | Inspect outgoing options and provider documentation |
| Client uses the wrong model | Multiple builder/model beans exist with ambiguous injection | Use profiles, qualifiers, or dedicated bean definitions |
| One user's data appears in another request | Dynamic context stored in shared configuration or fields | Keep only stable values in defaults; build a new prompt per request |
| Output is truncated | Default `maxTokens` is too low | Measure actual lengths and raise the limit to fit the model/provider |

## 11. Workflow for Setting Up Defaults

1. Group requests by use case and identify which rules are stable.
2. Put role, language, and general constraints into `defaultSystem`.
3. Use `defaultUser` only when a client has a genuine default task.
4. Put shared model and generation parameters into `defaultOptions`.
5. Create separate `ChatClient` beans for use cases requiring different policies.
6. Pass user messages and dynamic data on each request.
7. Override system/options per request only for a clear business reason.
8. Test the final prompt/options and verify the provider supports the configured options.

`defaultSystem`, `defaultUser`, and `defaultOptions` standardize how a `ChatClient` behaves across requests. Use them for stable values, create distinct clients for different use cases, and keep dynamic data scoped to individual requests. That makes application code cleaner, behavior more consistent, and model configuration straightforward to test and observe.
