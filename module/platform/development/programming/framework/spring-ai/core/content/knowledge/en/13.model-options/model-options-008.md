# Default Configuration, Unset Values, and Order of Precedence

When calling a model through Spring AI, an application can set options at the provider configuration level, on `ChatModel`, on `ChatClient`, or directly on each request. When an option is left unset, the final value is typically applied by the provider or model using its own default. Understanding where each value originates and how configuration layers take precedence prevents cases where requests run without errors yet behave differently from expectations.

Common options include model ID, temperature, top-p, output token limits, stop sequences, and response format. Some options belong to Spring AI's common contract; others exist only on a specific provider or model. This lesson focuses on organizing defaults, understanding unset fields, handling overrides, and verifying effective configuration before releasing a feature.

## 1. Model Option Configuration Layers

An application can receive option values from multiple sources. The following conceptual model helps identify which source controls behavior:

```mermaid
flowchart TD
    A[Provider/model defaults] --> B[Provider starter configuration]
    B --> C[ChatModel defaults]
    C --> D[ChatClient Builder defaults]
    D --> E[Request-level options]
    E --> F[Request sent to model]
```

This diagram illustrates the configuration layers that can participate; it is not a guarantee that every starter implements every layer or shares an identical merge algorithm. In a specific project, verify which layers are configured, which are passed down, and how the implementation handles overlapping fields.

| Layer | Scope | Examples |
|---|---|---|
| Provider/model defaults | When the request supplies no value for a field | Default temperature or model limits |
| Provider starter/configuration | Defaults declared via starter properties | Model ID, default options for the provider |
| `ChatModel` | Requests routed through that model bean | Model's default `ChatOptions` or adapter configuration |
| `ChatClient.Builder` | Requests sent through clients built from that builder | `defaultOptions(...)` |
| Request | A specific call | `.options(...)` for the current task |

Not every project needs all layers. A small application may configure just the provider and use a single `ChatClient`; a multi-task system may set per-client defaults and override selected fields per request.

## 2. Distinguishing Default, Unset, and Explicit Values

These three states must be understood separately:

- **Explicit value:** the application passes a concrete value, such as temperature `0.2`.
- **Unset (undeclared):** the application supplies no value for that field; a lower layer may apply its default.
- **Default value:** a configuration layer or provider has set a fallback value used when no higher-precedence value is present.

For example, omitting temperature on a request does not mean temperature equals `0`. It means the request specifies no value at that layer; the model/provider may use its own default. Similarly, omitting an output limit does not mean "unlimited"; the provider or model still enforces a maximum limit.

Do not use a sentinel value like `0`, an empty string, or a negative number to represent "unset" unless the API explicitly defines that meaning. Some values carry valid semantics: a temperature of `0` can be an explicit setting, whereas `null` or not calling the setter usually denotes an unset field. Exact distinction rules depend on the options type and library version.

## 3. Provider and Model Defaults

Providers and individual models can have different defaults. The same request without temperature, output limits, or stop sequences may behave differently when switching models.

Things to record:

- Exact model ID, not merely the vendor's marketing name.
- Model defaults for key options if published by the provider.
- Context and output limits.
- Which options are supported, ignored, or rejected.
- Differences across endpoints, API versions, regions, or deployments.

Do not guess a provider's default from a value observed on another model. If documentation does not publish a default, document it as "determined by provider/model" or "unverified" instead of assuming a number.

## 4. Default Configuration in the Provider Starter

Provider starters typically allow configuring the model and certain options via `application.yml` or `application.properties`. The example below illustrates configuration for the OpenAI starter; prefixes and property names must match the Spring AI version in use:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
          # Set other options only when supported by the starter/version.
```

In this example, model ID and temperature act as default values for calls using this provider configuration, unless overridden by a higher layer. The API key comes from an environment variable; never write real secrets into committed files.

Other providers have their own prefixes and options. Do not copy the `spring.ai.openai` structure verbatim to another provider. Inspect the property metadata or starter documentation for that provider to identify supported fields and binding rules.

### 4.1. Separating Configuration by Environment

You can use profiles to switch models or options by environment:

```yaml
# application.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
```

```yaml
# application-test.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_TEST_MODEL:gpt-4o-mini}
          temperature: 0.0
```

The test value here is only an example of explicit configuration; low temperature does not guarantee identical responses. Integration tests still need criteria-based output evaluation, and default unit tests should not call a live provider.

## 5. Setting Default Options on ChatClient.Builder

`ChatClient.Builder` can be configured with default options so requests flowing through that client share a baseline. In standard Spring AI versions, the builder provides `defaultOptions(...)` to configure the default option set.

Illustrative example:

```java
@Configuration
class AiClientConfiguration {
    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ChatOptions supportDefaults) {
        return builder
                .defaultSystem("You are a technical support assistant; answer clearly and do not speculate.")
                .defaultOptions(supportDefaults)
                .build();
    }
}
```

`supportDefaults` is an application-configured `ChatOptions` bean; how it is constructed depends on whether you use the common API or provider-specific options. Separating the bean clarifies that defaults belong to a client with a specific business purpose.

`defaultSystem(...)` and `defaultOptions(...)` serve different roles. Default system messages are instructional text prepended to the prompt; default options are parameters controlling the model call. Never use a system prompt to try setting technical parameters such as temperature or token limits.

### 5.1. Creating Multiple Clients with Different Baselines

If an application has both classification and explanation tasks, you can create two separate clients with different defaults. This gives each flow a clear policy and avoids resetting every option on every request.

```java
@Bean
@Qualifier("classificationClient")
ChatClient classificationClient(ChatClient.Builder builder,
                                ChatOptions classificationDefaults) {
    return builder.defaultOptions(classificationDefaults).build();
}

@Bean
@Qualifier("explanationClient")
ChatClient explanationClient(ChatClient.Builder builder,
                             ChatOptions explanationDefaults) {
    return builder.defaultOptions(explanationDefaults).build();
}
```

This is a structural example. If the builder is shared or holds mutable state in your version, create separate builders per client using the mechanism provided by Spring AI and avoid mutating a shared builder after creating a client. When multiple models/providers exist, select the `ChatModel` explicitly before building the client and use qualifiers when injecting.

## 6. Overriding Options Per Request

A specific task may need to adjust certain options relative to the baseline. `ChatClient` allows supplying request options via `.options(...)` according to the corresponding version's API.

Conceptual example:

```java
String answer = chatClient.prompt()
        .user("Summarize the following content in at most 5 sentences: " + documentText)
        .options(requestOptions)
        .call()
        .content();
```

`requestOptions` is an options object built for this call. Exact fields and merging rules with defaults depend on the implementation/version. When a request-level field is set, it is normally used to customize the current call; omitted fields may continue inheriting defaults from lower layers if the API's merge mechanism supports it.

Do not assume `.options(...)` always replaces the entire default object or always merges field-by-field identically across versions. Check documentation and run real tests for critical fields, especially when mixing generic `ChatOptions` with provider-specific options.

### 6.1. Override Only the Fields Truly Needed

If a task only needs a different output limit, avoid constructing request options with dummy values assigned to other fields. Dummy values can accidentally overwrite the model, temperature, or response format configured on the client.

When an options API requires a complete object, derive the object from the established defaults and update only the needed fields using supported copy/builder mechanisms. If there is no clear merge mechanism, configure all fields explicitly and write tests for that behavior.

## 7. Order of Precedence and Application Rules

You can use the following design principle to organize configuration:

1. **Provider/model defaults:** baseline values when a request supplies no option.
2. **Starter/model configuration:** values configured by the application for the model bean and provider.
3. **Client defaults:** baseline for the group of requests going through a `ChatClient`.
4. **Request-level options:** per-call customizations.

In this design, a more specific request-scope value generally takes precedence for the field it sets. However, this is an organizational principle and an expectation to verify—not a substitute for the actual merge contract of your Spring AI/provider version. A provider-specific option may be handled differently from a common option; an unsupported field may be ignored or cause an error.

Create a mapping table for critical options:

| Option | Provider Default | Starter/Model | Client Default | Request Override | Outcome to Verify |
|---|---|---|---|---|---|
| Model ID | Endpoint default model if any | Application-selected model | Usually avoid changing on client if client is bound to one model | Change only if API/architecture allows | Actual model invoked |
| Temperature | Per model/provider | Environment baseline | Task baseline | Adjust per request if valid | Value applied by provider |
| Output limit | Model/provider limit | Default budget | Task-specific limit | Lower/raise within allowed range | Finish reason and length |
| Response format | Default format | May be set by starter | Task-specific schema/format | Change only if task allows | Parsing and validation |

If a value appears across multiple layers, verify which layer wins via unit/context tests or controlled integration tests. Do not infer precedence solely from line ordering in YAML or builder call order unless API documentation states so explicitly.

## 8. Meaning of Unset Fields

An unset field can result in different behaviors:

- Provider/model uses its own default.
- Starter omits that field from the request payload.
- Adapter applies an internal default.
- API rejects the request if the field is required in a particular configuration.
- A lower default layer supplies the value if the merge mechanism permits.

Thus, "unset" has no universal meaning across all options. Check provider documentation and inspect payloads/behavior when needed.

### 8.1. Unset Differs from Setting Zero

A temperature of `0` is an explicitly specified value if allowed by the API. Omitting temperature leaves the field unspecified. The two states can produce different behavior because the provider/model has its own default.

Similarly, `maxTokens = 0` may be an invalid value or carry special meaning in an API; do not use it to represent "unlimited" unless defined by the documentation. Omit the field or use the value prescribed by the API.

### 8.2. Unset Differs from Application Defaults

If the application explicitly assigns `temperature = 0.2` in shared configuration, that is an application-owned default. If the application omits the field, the provider decides the default. Document this source clearly in operational runbooks to avoid surprises when switching models.

## 9. Generic ChatOptions vs. Provider-Specific Options

Spring AI provides a common options abstraction to represent broadly applicable parameters. Provider integrations may add specialized options for specific services or models.

| Type | Benefit | Limitation |
|---|---|---|
| Generic `ChatOptions` | Easier to switch application code between providers | Covers only common fields and does not guarantee equal support across providers |
| Provider-specific options | Accesses features unique to a provider/model | Increases implementation coupling and requires re-testing when switching providers |

If an application uses only common options, switching providers is typically easier. If provider-specific options are used, isolate them inside configuration/adapters or dedicated services. Do not force a provider-specific option into a custom-named generic field and expect another provider to understand it.

When mixing both types, define clearly how conversion, merging, and override precedence work. Do not use two different configuration sources to set the same field without clear rules.

## 10. Defaults for Common Option Groups

### 10.1. Model ID

The Model ID determines which model is called. If unset on the request, it may come from the starter or endpoint. For a client designed for a single model, fix the model in client/model configuration and do not let user input freely change the model.

### 10.2. Temperature and Sampling

Temperature, top-p, and sampling parameters affect how a model selects tokens. Default values depend on the model/provider. Do not assume the same number produces identical effects on two different models. Record the actual options used when evaluating quality.

### 10.3. Output Limits

If no output limit is declared, the provider/model still enforces its own limit. Applications should set a limit fitting the task and context budget. Check finish reason to detect truncated content when that field is provided.

### 10.4. Stop Sequences and Response Format

If no stop sequence is set, the model stops according to its default completion condition. If no response format is set, the provider may return free-form text. When JSON/schema output is required, configure a supported structured mechanism and still validate the result after mapping.

### 10.5. Multimodal or Tool Calling Options

Some options only apply when the model supports media or tool calling. Omitting an option does not automatically enable a capability. Verify model/endpoint support and enable features only when the application has appropriate validation, authorization, and limits.

## 11. Avoiding Surprising Default Configurations

Several common configuration mistakes:

- **Setting defaults in too many places:** setting temperature in YAML, `ChatModel`, and `ChatClient` without knowing which wins.
- **Using a full options object on requests:** accidentally overwriting the model or other fields with unintended values.
- **Sharing one client across unrelated purposes:** one task's defaults affect another task.
- **Assuming provider defaults never change:** changing model or API version alters behavior without code changes.
- **Treating missing fields as zero:** metrics or business logic misinterpret absent values.
- **Mixing provider-specific and common options:** switching providers causes old options to be ignored or fail.
- **Letting users freely override sensitive options:** user input can drive up cost, pick models outside the allowlist, or unlock unapproved features.

Maintain a single authoritative configuration source per field. If client requests are allowed to customize options, enforce an allowlist and value bounds on the backend.

## 12. Verifying Effective Configuration

Do not merely read YAML to conclude which values a request will use. Verify configuration after Spring binding, inspect which beans are injected, and observe the actual requests produced.

A verification workflow:

1. Identify active profiles and property sources.
2. Check the provider starter and Spring AI version.
3. Confirm `ChatModel` is created with the expected model ID.
4. Confirm `ChatClient` receives the expected model and `defaultOptions`.
5. Build requests with and without overrides.
6. Compare behavior of key fields via tests or sanitized metadata/logs.
7. Test unsupported fields, null fields, and unset fields.

If the provider does not echo back applied options, use request capture/stubs in integration tests or evaluate output behavior against criteria. Never log credentials or sensitive payloads while debugging.

## 13. Testing Precedence and Unset Fields

Write tests covering at least the following scenarios:

| Scenario | Test Objective |
|---|---|
| No options configured in any application layer | Confirm provider/model default or known default behavior |
| Only starter/model configured | Confirm bean receives configured baseline |
| Only client default configured | Confirm requests via client receive baseline |
| Client default and request override set the same field | Confirm precedence rules for the version in use |
| Request sets only one field | Confirm remaining fields merge or drop per API contract |
| Field set to 0 | Distinguish explicit value from unset |
| Field null or unset | Confirm how the API handles it |
| Unsupported provider-specific option | Confirm observable error or ignored behavior |

Unit tests can verify configuration and option construction using objects/fakes. Context tests verify beans and profiles. Integration tests against real providers verify actual behavior but require quota, secrets, and cost limits. Real providers do not need to be called on every build.

With non-deterministic outputs, do not assert a single fixed response to infer temperature or precedence. Use request capture where possible, provider-supplied metadata, and multi-run evaluations to observe trends.

## 14. Security and Override Controls

Do not allow users to pass full `ChatOptions` or arbitrary model names directly through public APIs. If the product permits customizing certain options, the backend must:

- Permit only approved fields.
- Validate value ranges and output caps.
- Enforce a model ID allowlist.
- Never allow clients to alter credentials, endpoints, or regions.
- Rate-limit requests, tokens, and cost per user/task.
- Log overrides for auditing without logging secrets.

Default options are also part of operational policy. An overly large default output limit or an expensive model can inflate cost across all requests. Set baselines from real usage needs and monitor consumption.

## 15. Practice Exercise: Verifying Option Precedence

Create a Spring Boot application with one `ChatModel` and one `ChatClient` serving a ticket summarization task.

1. Configure model ID and temperature in the provider starter.
2. Create a `ChatClient` with dedicated default options for summarization.
3. Make a request without setting options and observe behavior.
4. Make a second request overriding one field, such as output limit, via request-level options.
5. Make a third request setting temperature to `0` to distinguish an explicit value from an unset field.
6. Check the option-merging API of your Spring AI version and write tests for overlapping fields.
7. Inspect model ID, usage, finish reason, or request capture if supported by the provider.
8. Try another model in a test environment and document differences in defaults/capabilities.
9. Add an allowlist and bounds if the API lets users choose any options.

The exercise is complete when you can explain the source of every option, identify which value applies in each request, distinguish unset from zero, and prove precedence rules with tests or provider evidence.

## 16. Self-Assessment Checklist

- [ ] I can distinguish provider/model defaults from application-configured defaults.
- [ ] I understand that an unset field does not mean zero or unlimited.
- [ ] I know how to configure baselines in the provider starter and `ChatClient.Builder`.
- [ ] I can distinguish `defaultSystem` from `defaultOptions`.
- [ ] I know how request-level `.options(...)` can alter a single call's behavior.
- [ ] I have verified merging/precedence rules for the Spring AI version in use.
- [ ] I can distinguish generic `ChatOptions` from provider-specific options.
- [ ] I avoid creating full options objects with dummy values that cause unintended overrides.
- [ ] I have tests for unset, zero, null, client defaults, and request overrides.
- [ ] I constrain user-supplied overrides and safely observe effective configuration.

Upon completing this checklist, you can organize defaults consistently, understand the impact of unset fields, and verify option precedence before rolling out model or provider changes.
