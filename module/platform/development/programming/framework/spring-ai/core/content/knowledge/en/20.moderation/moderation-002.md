# Sending Content for Moderation Checks

In a Spring AI application, a chat model can generate helpful text, but it can also receive or generate content that violates product policies. A moderation layer helps the application evaluate content before passing it to a model or displaying results to users. Spring AI provides the `ModerationModel` abstraction to send content to a provider's moderation service and receive results via `ModerationResponse`.

Moderation is a signal that supports application decisions. Flagged status, categories, or scores do not by themselves replace business rules, permission checks, manual moderation, or other safety mechanisms. The application needs to clearly define which content is allowed, which needs review, and which must be rejected, while also handling cases where the provider fails or returns no result.

This lesson focuses on how to send content through Spring AI's Moderation integration, read responses, integrate results into content processing flows, and operate moderation safely.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `ModerationModel` in Spring AI.
- Create a `ModerationPrompt` and send content to the model for checking.
- Read `ModerationResponse`, `ModerationResult`, and flagged status.
- Understand the meaning and limitations of categories and scores returned by providers.
- Place moderation at input, output, and other appropriate integration points.
- Map moderation results to controlled business decisions.
- Handle errors, timeouts, rate limits, and missing moderation results.
- Protect data sent to providers and test moderation flows.

## 1. Moderation in the Spring AI Architecture

`ModerationModel` is the abstraction for evaluating content against policy categories supported by a provider. The application sends a `ModerationPrompt`, receives a `ModerationResponse`, and reads the moderation results. The provider adapter is responsible for converting requests and responses according to the specific moderation service API.

Basic flow:

```mermaid
flowchart TD
    A[Content to check] --> B[ModerationPrompt]
    B --> C[ModerationModel]
    C --> D[Provider adapter]
    D --> E[Moderation API]
    E --> F[ModerationResponse]
    F --> G[ModerationResult]
    G --> H[Read flagged / category / score]
    H --> I[Application policy]
    I --> J[Allow / Reject / Route to review]
```

Common components:

- **`ModerationModel`**: interface for calling the moderation service.
- **`ModerationPrompt`**: request containing the content to evaluate and options if supported.
- **`ModerationResponse`**: overall response from the moderation model.
- **`ModerationResult`**: result of the evaluation.
- **Moderation output**: data such as flagged status and category/score details provided by the adapter/provider.

Exact API details and returned metrics depend on the Spring AI version, provider starter, and moderation endpoint. Not every provider has the same category list or the same scoring method.

### How does Moderation differ from ChatModel?

| Component | Purpose | Example |
|---|---|---|
| `ChatModel` | Generate responses or conversational content | Answer user questions |
| `ModerationModel` | Evaluate content against moderation policies | Check whether text falls into flagged content categories |
| Application policy logic | Translate model results into business actions | Allow, reject, or route to staff for review |

Do not use an ordinary chat prompt to replace a moderation endpoint when the application needs a dedicated moderation signal. Likewise, do not treat a moderation model as an access control validator or a detector for every kind of malicious content.

## 2. Configuring and Injecting `ModerationModel`

If the provider starter in use supports moderation and is validly configured, Spring AI can provide a `ModerationModel` bean. The application injects the bean via constructor injection:

```java
@Service
public class ContentModerationService {
    private final ModerationModel moderationModel;

    public ContentModerationService(ModerationModel moderationModel) {
        this.moderationModel = moderationModel;
    }
}
```

This is a service structure example. Specific dependencies and configuration depend on the provider. API keys, endpoints, project/organization IDs, and moderation models must be configured according to the starter's documentation, typically via application properties, environment variables, or a secret manager.

Do not hardcode API keys in source code, prompts, or logs. If the application has multiple moderation providers/models, use `@Qualifier` or explicit bean configuration to select the right adapter. Do not rely on bean initialization order.

### Checking Provider Capabilities

Before choosing a provider, verify:

- Whether a dedicated moderation endpoint exists.
- Supported input types: text, images, or multimodal content.
- Category list and the meaning of each category.
- Whether an overall flagged status is returned or only categories/scores.
- Whether detailed scores are returned and what scale they use.
- Input size limits, batching, rate limits, and timeouts.
- Data processing regions, retention, and data usage policies.

Do not assume every provider's `ModerationModel` supports the same content types. For example, text moderation does not mean the endpoint accepts images or video. If the provider does not support media through the abstraction in use, choose an appropriate adapter/API or a separate specialized moderation service.

## 3. Creating `ModerationPrompt` and Sending Content

For text cases, you can create a `ModerationPrompt` from the content to check and call `ModerationModel`:

```java
ModerationPrompt prompt = new ModerationPrompt(
    "Content to check against the application's policy."
);

ModerationResponse response = moderationModel.call(prompt);
```

This is the basic Spring AI moderation API flow. Constructors, options, and content types may vary by version; verify against the installed dependency and adapter. Outbound content should be size-limited and stripped of unnecessary data before calling.

### Wrapping the Call in a Service

A service can expose a simple application contract:

```java
public enum ModerationDecision {
    ALLOW,
    BLOCK,
    REVIEW
}

public record ModerationCheckResult(
    ModerationDecision decision,
    boolean flagged
) {}
```

Then call the model and map the result:

```java
@Service
public class ContentModerationService {
    private final ModerationModel moderationModel;

    public ContentModerationService(ModerationModel moderationModel) {
        this.moderationModel = moderationModel;
    }

    public ModerationCheckResult checkText(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text must not be blank");
        }

        ModerationPrompt prompt = new ModerationPrompt(text);
        ModerationResponse response = moderationModel.call(prompt);

        if (response == null || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new ModerationUnavailableException(
                "Moderation provider returned no result");
        }

        boolean flagged = response.getResult().getOutput().isFlagged();
        return new ModerationCheckResult(
            flagged ? ModerationDecision.REVIEW : ModerationDecision.ALLOW,
            flagged
        );
    }
}
```

This example illustrates the common `ModerationModel.call(ModerationPrompt)` API and the `isFlagged()` status on moderation output. The exception name and `ModerationCheckResult` type are application-defined. Check for nulls according to the response structure of your Spring AI version; do not assume every adapter always populates every field.

In this example, flagged is mapped to `REVIEW` to illustrate a cautious policy. A real product may use `BLOCK` for certain defined categories or thresholds, and may allow some unflagged content. Decisions must come from a reviewed policy, not just a single statement in a prompt.

## 4. Reading Moderation Results

### Flagged Status

A moderation result can indicate whether the content was flagged. `isFlagged()` is a useful high-level signal to start processing:

- `false`: the provider did not flag the content under the active criteria and model.
- `true`: at least one content category was flagged under the provider's criteria.

`false` does not prove content is safe in every context. Content may violate product-specific rules, contain personal data, phishing, or prompt injection that the moderation endpoint does not evaluate. `true` also does not automatically determine the final action; the application may need to inspect categories, scores, context, and policy.

### Categories and Category Scores

Providers may return a list of categories or per-category scores. Category names typically relate to groups such as harassment, hate, violence, sexual content, or self-harm, though the actual list depends on the provider and version.

Categories indicate the types of content the provider detected. Category scores are quantitative signals defined by the provider; do not assume scores are calibrated probabilities or directly comparable across providers/models.

When reading categories/scores:

- Inspect the schema and category names returned by the adapter.
- Preserve score semantics as documented by the provider.
- Do not apply the same threshold to every category unless the provider/policy specifies doing so.
- Do not sum or average scores across different categories to produce a meaningless composite score.
- Record model/policy versions when analyzing changes over time.

### Using Categories to Decide

An application can map results to action levels:

| Evaluated result | Possible action |
|---|---|
| Not flagged and no violation of custom policy | Allow to proceed |
| Flagged in a strictly prohibited category | Reject or block display |
| Flagged but context requires further evaluation | Route to manual moderation |
| Missing categories/scores or incomplete response | Handle according to error policy and risk level |

Do not turn a score into a legal judgment or a conclusion about an individual. Moderation only evaluates the submitted content within the service's capabilities.

## 5. Placing Moderation at Input and Output

Moderation can be invoked at multiple points in the content lifecycle.

### Checking Input Content

Before sending user content to `ChatModel`, the application can check it:

```mermaid
flowchart TD
    A[User request] --> B[Authenticate user and permissions]
    B --> C[Check size and format]
    C --> D[ModerationModel]
    D --> E{Policy decision}
    E -->|ALLOW| F[ChatModel / RAG / Tool flow]
    E -->|BLOCK| G[Reject request]
    E -->|REVIEW| H[Moderation queue]
```

This flow helps prevent inappropriate content from reaching expensive downstream steps such as RAG or generation. However, authentication and authorization must happen independently. Moderation does not replace checking whether a user has permission to access data.

### Checking Output Content

After `ChatModel` generates a response, the application can send that content through moderation before displaying or storing it:

```mermaid
flowchart TD
    A[Accepted prompt] --> B[ChatModel]
    B --> C[Assistant response]
    C --> D[ModerationModel]
    D --> E{Policy decision}
    E -->|ALLOW| F[Display / save result]
    E -->|BLOCK| G[Do not distribute content]
    E -->|REVIEW| H[Route for review]
```

Output checks are useful when a product needs an evaluation layer before distribution. They increase latency and cost, so weigh them against risk level and product requirements. With streaming, decide clearly whether to buffer the entire content for moderation before emitting or check by chunk; checking individual chunks in isolation can miss cross-chunk context.

### Checking Content from RAG and Tools

Retrieval or tool results can contain externally supplied text. Moderation can serve as an additional evaluation layer before feeding that content to a model or displaying it. However, moderation does not replace:

- Document access permission checks.
- Data source and trustworthiness checks.
- Prompt injection defenses.
- Validation of tool arguments and tool outputs.
- Business data correctness checks.

## 6. Designing Decision Policies

The moderation provider returns signals; the application decides how to use them. Avoid scattering category interpretation across controllers or applying different thresholds per endpoint.

You can create a dedicated policy service:

```java
public interface ModerationPolicy {
    ModerationDecision decide(ModerationCheckResult result);
}
```

The policy should define:

- Which categories are prohibited in the product.
- Which categories require manual review.
- Whether score thresholds are used and how they are calibrated.
- Behavior when scores are missing or the provider does not support a category.
- Differences between user-submitted content and model-generated content.
- How to respond to users without exposing sensitive internal details.
- How audit records are stored and data retention periods.

### Avoiding Policies Based Only on `flagged`

`flagged` works for a coarse decision but may be too blunt for a product. An application might need to block one set of categories, review another, and permit content in educational or support contexts per policy. Do not infer exceptions from the model; exceptions must be explicitly specified and tested.

### Avoiding Arbitrary Score Thresholds

Score thresholds should be grounded in the provider's documentation, an evaluation dataset, and risk levels. A threshold set too low may block legitimate content; too high may miss content needing review. If you change models or providers, re-evaluate thresholds because scores may not be equivalent.

## 7. Handling Moderation Errors

A moderation call can fail due to:

- Missing or invalid API key.
- Unauthorized model/endpoint.
- Rate limits or quotas.
- Timeouts or network errors.
- Content exceeding size limits.
- Provider not supporting the input type/options.
- Empty response or incomplete metadata.

Do not treat a moderation error as an `ALLOW` result. Without a response, the application does not know whether the content complies with policy.

### Fail-open and Fail-closed

Two common strategies:

| Strategy | When moderation fails | Appropriate when |
|---|---|---|
| Fail-open | Allow the flow to continue | Low-risk tasks with other controls where availability is prioritized |
| Fail-closed | Block or pause the flow | High-risk tasks or mandatory policy requirements |
| Defer/review | Put into a pending check state | A queue or manual review workflow exists |

There is no single choice for every product. Decide based on task, content type, and the impact of skipping moderation. If failing open, clearly record that moderation was unavailable and apply compensating controls. If failing closed, provide an appropriate message and a retry/review mechanism so users are not stuck indefinitely.

### Bounded Retries

Only retry transient errors such as certain network failures or rate limits according to provider guidance. Use exponential backoff, jitter, and a maximum attempt limit. Do not repeatedly retry authentication errors, nonexistent models, or invalid input.

Assign retry responsibility to a single layer so the HTTP client, wrapper, and use case do not all retry and multiply requests. Moderation may be called multiple times when the application retries, so track request IDs and costs.

## 8. Protecting Data Sent to Moderation

Moderated content is often user text or model-generated text, which may contain personal data, secrets, or sensitive information. Before sending to a provider:

- Send only the content that needs checking.
- Strip unrelated metadata.
- Never send API keys, access tokens, or system secrets.
- Apply data minimization/masking rules if the task does not require identifiers.
- Check the provider's data handling policy and storage regions.
- Do not log verbatim moderated content in default logs.
- Enforce input size limits and access controls on audit records.

If the application handles long conversations, define clearly whether to check individual messages or the entire conversation. Checking message-by-message limits payload size, but some content can only be understood accurately in context. Checking the full conversation increases data shared and cost. Choose based on product requirements and provider limits.

## 9. Moderation with Streaming

Streaming produces content incrementally. If the application immediately pushes every chunk to the client, emitted content cannot be retracted if a later chunk causes the overall response to be flagged.

Two common patterns:

1. **Moderate before emitting**: collect the complete content, send it to moderation, and only then distribute it. This reduces the risk of emitting unchecked content, at the cost of losing immediate display and requiring full output buffering.
2. **Moderate incrementally**: check chunks or a sliding content window before emitting. This reduces latency in some designs but can miss cross-chunk context; it requires bounded buffering and a policy for handling the final chunk.

Do not claim streaming is fully moderated if you only check independent chunks without evaluating accumulated context. For high-risk content, consider not streaming directly until moderation completes.

## 10. Testing Moderation Integration

### Unit Tests for the Service

Mock `ModerationModel` to verify:

- Blank content is rejected before calling the provider.
- The prompt contains the properly normalized content.
- Flagged responses are mapped accurately.
- Unflagged responses are handled according to policy.
- Null responses or missing results are not treated as allow.
- Provider exceptions are translated into application errors.
- Retries apply only to transient errors and are bounded.

### Policy Testing

Use sample responses to test each category/score and its corresponding decision. Include cases that are flagged yet require review, unknown categories, missing scores, and model/provider version changes.

### Integration Tests with the Provider

Use test credentials, synthetic inputs, and an approved content set. Confirm that beans are configured, requests are sent, and responses are mapped properly. Do not send sensitive production data in tests. Moderation results can change across models/versions; assert response structure and overall behavior rather than relying on an immutable exact score.

### Error and Operational Testing

- Missing or invalid API key.
- Timeouts, rate limits, and quotas.
- Oversized inputs or unsupported media types.
- Provider responses missing fields.
- Fail-open, fail-closed, and defer/review per policy.
- Logs do not contain raw content or secrets.
- Metrics distinguish `ALLOWED`, `FLAGGED`, `REVIEW`, and `UNAVAILABLE`.

## 11. Observability and Auditing

Useful operational signals to track:

- Moderation request count by provider/model and task type.
- Flagged rate and category distribution where storage is permitted.
- Error, timeout, rate limit, and missing-response rates.
- p50/p95/p99 latency.
- Allow/block/review/unavailable decision rates.
- Retry counts and requests routed to manual review.
- Policy and moderation model versions.

Do not use raw content, user IDs, or request IDs as high-cardinality metric labels. Specific identifiers can be recorded in controlled logs/traces. When auditing is needed, store minimal results such as decision, required categories, policy version, timestamp, and an access-controlled reference to the content. Do not retain verbatim content indefinitely without a business basis.

## 12. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating `flagged=false` as guaranteed safe content | Ignores custom policies and out-of-scope risks | Combine with application policy and other controls |
| Treating a moderation error as `ALLOW` | Unchecked content proceeds anyway | Handle unavailable states using the chosen fail-open/closed/review strategy |
| Using one threshold across all providers | Scores do not share the same scale or semantics | Calibrate per provider/model and evaluation dataset |
| Using moderation instead of authentication/authorization | Users can still access unauthorized data | Enforce permission checks in the backend |
| Sending full conversation history unnecessarily | Increases data exposure, latency, and cost | Select the minimum required content scope |
| Streaming before moderation finishes while claiming it is moderated | Content may reach the client before being flagged | Choose a moderation strategy suited to the risk level |
| Retrying every error | Increases load and cost | Retry only transient errors with bounded limits |
| Logging raw content for audit | Risk of leaking sensitive data | Store decision, category, and controlled references |

## 13. Workflow for Sending Content Through Moderation

When integrating moderation into a Spring AI feature, you can follow this order:

1. Identify the content types to check and where checks occur in the flow.
2. Choose a provider with moderation capabilities matching the text/media to process.
3. Configure the starter, credentials, and `ModerationModel` bean.
4. Authenticate the user, check permissions, and validate input limits before sending.
5. Create a `ModerationPrompt` and call `ModerationModel`.
6. Check that `ModerationResponse` and its result are non-null.
7. Read flagged status, categories, and scores according to the actual provider schema.
8. Apply policy to allow, reject, or route to review.
9. Define fail-open/closed/defer behavior when the provider fails.
10. Record minimal audit/metrics without storing unnecessary raw content.
11. Test normal, flagged, missing-metadata, timeout, and rate-limit responses.

## Conclusion

In Spring AI, `ModerationModel` enables sending content through a moderation abstraction and receiving results via `ModerationResponse`. The application creates a `ModerationPrompt`, calls the model, reads `ModerationResult`, and uses the flagged status along with provider-supported categories/scores to make decisions.

Place moderation at the right points in input/output flows, distinguish model signals from product policies, handle provider unavailability explicitly, and protect outbound content. `ModerationModel` is a useful check layer; final decisions, access control, manual moderation, and user protection responsibilities still belong to the application.
