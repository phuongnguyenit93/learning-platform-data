# Unsupported or Incompatible Parameters

## Learning Objectives

After this lesson, you will be able to:

- Distinguish common Spring AI options from provider- or model-specific options.
- Identify cases where parameters are rejected, ignored, or mapped differently than expected.
- Analyze incompatible option combinations based on model and endpoint capabilities.
- Build a policy to validate options before sending requests.
- Choose the appropriate handling strategy: reject, adjust safely, or fall back.
- Test and observe option configuration errors in Spring Boot applications.

## 1. Why Might a Parameter Not Be Supported?

Spring AI provides abstractions so applications can work with multiple model vendors. However, models and endpoints do not share identical capabilities. A parameter may exist in the common API or in a provider's options class while the target model does not understand or accept that parameter.

For example, an application may want to set `temperature`, `topP`, output token limits, stop sequences, seed, response format, or tool choice. Actual support depends on:

- Provider and API version.
- Specific model or deployment.
- Endpoint being invoked, such as chat completion versus another generation API.
- Adapter and Spring AI version used to translate the request.
- Gateway or proxy sitting between the application and the model.

Therefore, the presence of a method on an options builder does not guarantee every model supports that parameter. The Java API may allow expressing a value, while the final endpoint can still reject or ignore it.

## 2. Distinguishing Three Common Situations

When a parameter does not work, identify which case applies:

| Situation | Symptom | Meaning |
| --- | --- | --- |
| Not supported by adapter | No API exists or the parameter cannot be mapped to the provider request. | Application must use another API, another version, or omit that parameter. |
| Rejected by provider/model | Request returns a validation error, typically HTTP 4xx or equivalent. | Combination or value is invalid for the target endpoint/model. |
| Ignored or interpreted differently by provider/model | Request succeeds but behavior does not change as expected. | Parameter may be ignored, replaced by a default, or carry different semantics. |

These three cases require different handling. If the endpoint rejects a parameter, fix the request or pick a compatible model. If the endpoint silently ignores it, verify actual capability via documentation, response metadata, and controlled tests. Never treat HTTP 200 as proof that all options were applied.

## 3. Common Options and Provider-Specific Options

Spring AI includes abstract types such as `ChatOptions` to represent common generation parameters. Each provider integration can also supply its own options class with more specialized fields.

| Group | Examples | Notes |
| --- | --- | --- |
| Common parameters | Temperature, top-p, output token limit. | Names and ranges may differ across APIs. |
| Specialized parameters | Top-k, seed, penalties, log probabilities, or custom metadata. | Not every provider has an equivalent concept. |
| Response control | JSON mode, JSON schema, stop sequences. | May depend on model, endpoint, and generation mode. |
| Interaction control | Streaming, tool calling, tool choice. | May have restrictions when combined with response format or modalities. |
| Multimodal | Image, audio, or other content parts. | Depends on model and endpoint; do not infer from text-chat support. |

When writing provider-portable services, prefer common abstractions for parameters that truly need to be shared. When a specialized feature is required, isolate its configuration in a provider adapter or policy rather than assuming every model understands the same field.

For example, `OpenAiChatOptions` belongs to the OpenAI integration. Another provider may have its own options type and not support the same field set. Package names, builder methods, and mapping behavior can change across Spring AI versions.

## 4. Examples of Unsupported Parameters

### Temperature or Top-p

Some models allow tuning temperature and top-p; some specialized models may fix or restrict one of those parameters. Certain endpoints accept only a specific set of values. When the application sends an out-of-range value, the provider may return an error; in other cases, an adapter or gateway may ignore it.

Do not assume `temperature: 0` is valid for every model or that every model supports top-p. Check limits in the target model's documentation.

### Output Token Limits

The name and meaning of token limits can differ across APIs or versions. Some endpoints use a dedicated output token limit field; older endpoints use another name. Sending an unsupported field may cause the provider to reject or ignore it.

Furthermore, output limits depend on context window, quota, and model-specific caps. A type-valid value can still exceed service limits.

### Seed, Penalties, and Log Probabilities

These parameters are not universal features. A model may support seed or log probabilities on one endpoint, while another model from the same provider does not. Having a field in an options class does not guarantee the corresponding endpoint uses it.

### JSON Mode and JSON Schema

Structured output can be implemented via prompts, JSON mode, or JSON schema. These mechanisms vary in strictness. A model or endpoint may support only one form, or support schemas only within a specific subset. If the application requests a schema that the endpoint does not understand, the request may be rejected or the output may fail to meet the expected structure.

### Streaming

A model may support synchronous text generation while not supporting streaming on the endpoint in use. A gateway may also buffer responses, preventing clients from receiving chunks even when the backend supports SSE. Verify the model, endpoint, and network path.

## 5. Incompatible Parameter Combinations

Some options are valid individually but invalid when used together. These rules depend on the provider and model, so there is no universal blocklist across all Spring AI integrations.

Examples to check:

| Combination | Why It May Conflict | What to Verify |
| --- | --- | --- |
| Two output token limit fields from different API generations | Endpoint may accept only one limit field or treat them as conflicting. | Exact field name per API/model and adapter version. |
| JSON schema and tool calling | Some models/endpoints restrict requesting a schema simultaneously with tool calls. | Whether the endpoint supports both in the same request. |
| Streaming and structured output | Some streaming modes do not emit or enforce schema-bound responses the same way as synchronous mode. | Chunk schema, stream termination, and post-assembly validation. |
| Required tool choice with no tools declared | Request asks to invoke a tool that is absent from the tool list. | Consistency between tool name and transmitted tool list. |
| Modality incompatible with model | Prompt contains images or audio while the model only accepts text. | Model ID, content type, and multimodal endpoint. |
| Constrained sampling parameters together | Model may fix temperature or disallow combining certain parameters. | Specific model rules, without generalizing from another model. |

These are illustrative scenarios, not claims that every provider forbids these combinations. Before adopting one, verify target model documentation and test actual requests.

## 6. Describing Capabilities Per Model

An application supporting multiple models should maintain capability metadata for each approved model. Do not store only model names and endpoints and leave every service to guess supported features.

A capability profile can describe:

- Model ID and provider.
- Endpoint/API version.
- Supported parameters and valid value ranges.
- Streaming, tools, structured output, and modality support.
- Disallowed combinations or ones requiring extra conditions.
- Input/output token limits and request size caps.
- Verification date and documentation source used for confirmation.

Example application-defined metadata:

```yaml
modelProfiles:
  support-text:
    provider: example-provider
    model: example-chat-model
    capabilities:
      temperature: true
      topP: false
      streaming: true
      tools: true
      jsonSchema: false
      imageInput: false
    limits:
      maxOutputTokens: 4096
    incompatibleCombinations:
      - streaming+toolChoiceRequired
```

This is only an illustrative application-designed schema, not a standard Spring AI configuration. Capability profiles must be updated when a provider updates models, endpoints, or API versions. If a capability has not been verified, mark it as unknown and handle conservatively rather than assuming support.

## 7. Validating Options Before Sending Requests

Validate options at the business layer before building a Spring AI request. Checks can include:

1. Does the target model support the requested parameter?
2. Is the value within the model's permitted range?
3. Can the submitted parameters appear together?
4. Does the request use modalities, streaming, or tools compatible with the model?
5. Are total tokens and request size within limits?
6. Do the values violate cost, data, or access control policies?

Example of a provider-independent validator:

```java
import java.util.ArrayList;
import java.util.List;

enum OutputMode {
    TEXT,
    JSON_SCHEMA
}

record GenerationRequest(
        Double temperature,
        Double topP,
        Integer maxOutputTokens,
        boolean streaming,
        boolean toolsEnabled,
        boolean requiredToolChoice,
        OutputMode outputMode) {}

record ModelCapabilities(
        boolean supportsTemperature,
        boolean supportsTopP,
        boolean supportsStreaming,
        boolean supportsTools,
        boolean supportsJsonSchema,
        boolean supportsStreamingWithJsonSchema,
        boolean supportsToolsWithJsonSchema,
        int maxOutputTokens) {}

class GenerationRequestValidator {

    List<String> validate(
            GenerationRequest request,
            ModelCapabilities capabilities) {
        List<String> errors = new ArrayList<>();

        if (request.temperature() != null) {
            if (!capabilities.supportsTemperature()) {
                errors.add("Model does not support temperature");
            }
            if (request.temperature() < 0 || request.temperature() > 2) {
                errors.add("Temperature is outside application policy range");
            }
        }

        if (request.topP() != null && !capabilities.supportsTopP()) {
            errors.add("Model does not support topP");
        }

        if (request.maxOutputTokens() != null
                && (request.maxOutputTokens() < 1
                || request.maxOutputTokens() > capabilities.maxOutputTokens())) {
            errors.add("Output token limit exceeds model policy");
        }

        if (request.streaming() && !capabilities.supportsStreaming()) {
            errors.add("Model does not support streaming");
        }

        if (request.toolsEnabled() && !capabilities.supportsTools()) {
            errors.add("Model does not support tool calling");
        }

        if (request.requiredToolChoice() && !request.toolsEnabled()) {
            errors.add("Tool choice is required but no tools are enabled");
        }

        if (request.outputMode() == OutputMode.JSON_SCHEMA
                && !capabilities.supportsJsonSchema()) {
            errors.add("Model does not support JSON schema output");
        }

        if (request.outputMode() == OutputMode.JSON_SCHEMA
                && request.streaming()
                && !capabilities.supportsStreamingWithJsonSchema()) {
            errors.add("Model does not support combining streaming with JSON schema");
        }

        if (request.outputMode() == OutputMode.JSON_SCHEMA
                && request.toolsEnabled()
                && !capabilities.supportsToolsWithJsonSchema()) {
            errors.add("Model does not support combining tools with JSON schema");
        }

        return errors;
    }
}
```

This is an example of an application-owned policy validator. Ranges like temperature 0 to 2 are illustrative only; replace them with actual model limits and internal policies. You can extend the validator to check modalities, stop sequences, tool counts, or context window limits.

If the validator returns errors, the application should reject the request before calling the provider and return an actionable message. Do not send a combination already known to be invalid and expect the provider to handle it.

## 8. Mapping Options After Validation

Only after the policy validator accepts the request should the adapter layer translate approved values into provider options. The example below illustrates part of mapping to the OpenAI integration:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions.Builder options = OpenAiChatOptions.builder();

if (request.temperature() != null) {
    options.temperature(request.temperature());
}

OpenAiChatOptions chatOptions = options.build();

String answer = chatClient.prompt()
        .user(question)
        .options(chatOptions)
        .call()
        .content();
```

This snippet illustrates mapping only parameters that have values and passed validation. Nested builder types, packages, and methods may vary by Spring AI version. When using another provider, swap in the corresponding options class and avoid sending fields unsupported by that provider.

Do not create a shared options instance and mutate it across requests. Create immutable or call-local options for each invocation so concurrent requests do not interfere with each other.

## 9. Choosing How to Handle: Reject, Ignore, or Fall Back

No single strategy fits every parameter. Base your decision on how critical the parameter is to business requirements.

| Handling Strategy | When to Use | Example |
| --- | --- | --- |
| Reject request | Parameter is mandatory or omitting it changes semantics/outcomes. | Requiring JSON schema for machine-readable integration when the model lacks support. |
| Drop optional parameter | Parameter only improves quality and omitting it preserves the contract. | Dropping seed when the model lacks support, if exact reproducibility is not required. |
| Switch to another profile/model | Feature is mandatory and another approved model supports it. | Selecting a vision-capable model when the request includes images. |
| Controlled fallback | Can switch to a narrower mode while still preserving the contract. | If structured output is unavailable, switch to a model confirmed to support JSON schema. |

Never silently ignore a parameter affecting security, access control, or data integrity. For example, if the application requires schema-valid output for automated downstream parsing, returning free-form text is not a safe fallback.

When falling back to another model, verify data access permissions, data processing location, cost, latency, and quality. Never automatically route to an external provider if the request's data policy forbids it.

## 10. Handling Errors from the Provider

When a provider rejects options, the response usually contains a status or error code alongside a descriptive message. The Spring AI adapter may translate HTTP errors into exceptions appropriate to the version and integration. Avoid depending on a single exception class name if the application supports multiple providers.

Handling workflow:

1. Record provider, model ID, endpoint/API version, and request type.
2. Classify the failure: input error, authentication error, capability error, rate limit, or transient error.
3. Identify which parameter or combination caused the error from the error code and sanitized response info.
4. Return a validation error to the caller if the request is invalid.
5. Retry only appropriate transient errors under a bounded policy.
6. If fallback is used, log which model/profile actually handled the request.

Do not repeatedly retry validation errors or unsupported-parameter errors; identical requests will generally keep failing. Never write raw error responses containing sensitive data to logs or expose them to external clients.

## 11. Testing Capabilities and Option Combinations

A test suite should verify both valid and invalid cases:

| Test Group | Case | Expected Result |
| --- | --- | --- |
| Supported parameter | Model supports temperature and value is within range. | Validator accepts, adapter maps properly. |
| Unsupported parameter | Request enables top-p but profile lacks support. | Rejected or falls back per policy. |
| Out-of-range value | Temperature or max output tokens exceeds limit. | Blocked before calling provider. |
| Conflicting combination | Streaming + JSON schema on unsupported profile. | Validator reports clear error. |
| Invalid tool choice | Required tool choice while tool list is empty. | Rejected before calling model. |
| Unknown capability | Profile has not verified feature support. | Feature is not enabled by default. |
| Provider rejection | Mock provider returns validation error. | Application classifies error, does not retry endlessly. |
| Fallback | Primary model lacks required feature. | Switches model only when policy and data rules permit. |

Unit tests for the validator do not need to call a real model. Integration tests should verify the final request sent to the test adapter/provider. Against live endpoints, use dedicated credentials and run only necessary cases to avoid unwanted cost.

## 12. Monitoring and Updating Capability Profiles

Capability profiles are trustworthy only when kept current with verified sources. Store:

- Model ID, provider, endpoint, and API version.
- Spring AI adapter version.
- List of tested options and outcomes.
- Tested option combinations and outcomes.
- Verification date, environment, and documentation source.
- Known limits or bugs.

At runtime, track provider validation error rates, fallback counts, selected models, latency, and usage when available. Never log API keys, authorization headers, or sensitive prompt content. Whenever a provider updates a model or gateway, re-run capability tests before updating the profile.

If a capability has not been verified, represent it as `UNKNOWN` rather than `SUPPORTED`. For mandatory features, permit requests only when the profile confirms support.

## 13. Takeaways

Spring AI options are not a universal contract across all models. Parameters may go unmapped by an adapter, be rejected by a provider, or be silently ignored by an endpoint. Combinations such as streaming with structured output, tools with response format, or sampling parameters may carry model- and API-specific restrictions.

Applications should manage per-model capability profiles, validate values and combinations before sending requests, and only then map to provider options. Reject requests when dropping a parameter breaks the contract; fall back only when the alternative still meets functional requirements and data policies. Test capabilities periodically and log the model that actually processed each request.

## Self-Check Questions

1. Why might a parameter present in an options builder still be unsupported by a model?
2. Distinguish between a provider rejecting a parameter and a provider silently ignoring a parameter.
3. Why is there no single blocklist of option combinations applicable to every provider?
4. What information should a capability profile store to support pre-request validation?
5. When should a request be rejected rather than silently dropping a parameter?
6. Why must falling back to another model check both data permissions and cost?
