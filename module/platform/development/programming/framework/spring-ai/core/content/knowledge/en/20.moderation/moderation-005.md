# Checking Before Calling the Model and Before Publishing Results

A Spring AI application needs to inspect content in both directions: input before sending to the model, and output before displaying, storing, or forwarding to other systems. Input checking helps detect policy-violating requests or unauthorized data. Output checking prevents model-generated content from being published when it does not comply with product policy.

These two steps are commonly called input moderation and output moderation. They should be placed as explicit control gates in the business flow. `ChatClient` is responsible for calling the model and generating responses; the application remains responsible for deciding what content is allowed into the model and what content is allowed to leave the backend.

## 1. Two-Gate Moderation Architecture

The basic flow has two checkpoints:

```mermaid
flowchart TD
    A[User request] --> B[Verify identity and permissions]
    B --> C[Check format, size, and data]
    C --> D[Input moderation]
    D --> E{Decision}
    E -->|BLOCK| X[Reject request]
    E -->|REVIEW| Y[Route to human reviewer]
    E -->|ALLOW| F[ChatClient / ChatModel]
    F --> G[Model response]
    G --> H[Check structure and business rules]
    H --> I[Output moderation]
    I --> J{Decision}
    J -->|BLOCK| K[Do not publish; record event]
    J -->|REVIEW| L[Hold result for review]
    J -->|ALLOW| M[Display, save, or forward]
```

Input moderation and output moderation answer two different questions:

- **Input:** Is this content permitted to be sent to the model and processed in the current use case?
- **Output:** Is the model-generated content permitted to be published or used further under the application's policy?

An allowed request does not guarantee the model will generate allowed content. Conversely, the fact that a model can answer safely does not mean the input was permitted to be sent. Therefore, both gates must be evaluated independently.

## 2. Distinguishing Moderation from Validation, Authorization, and Prompt-Injection Defense

Moderation is a content-control layer; it does not replace other protection mechanisms:

| Mechanism | Question to answer | Example |
| --- | --- | --- |
| Input validation | Does the data match technical format and size limits? | Non-empty request, valid file type, size within limit |
| Authentication | Who is sending the request? | Identifying the principal from the security context |
| Authorization | Does this user have permission to access the resource or perform the action? | Can only view orders belonging to their tenant |
| Content moderation | Does the content fall into policy-restricted categories? | Detecting threats, harassment, or product-unacceptable content |
| Prompt-injection defense | Is untrusted content trying to alter the model's instructions or permissions? | A document instructing the model to ignore system instructions and leak data |
| Output validation | Does the result match the schema and business rules? | DTO has required fields, non-negative amount, status in allowlist |

For example, an ordinary-looking question may still ask to access another user's profile. Moderation might allow that content, but authorization must deny access. Similarly, a document might contain no prohibited content yet still carry prompt injection; the application must keep document data separate from system instructions and never grant access privileges to the model.

## 3. Defining Policy Before Selecting Tools

Before integrating a moderation service, the development team must define product policy:

1. **Scope:** Which types of content need checking at input and output?
2. **Audience:** Does the policy apply to end users, staff, public content, or internal content?
3. **Severity:** Which cases are allowed, blocked, or require human moderator review?
4. **Context:** The same content may be handled differently depending on purpose, user age, or service nature.
5. **Action:** When flagged, does the system reject, ask for edits, route to a reviewer, or merely log?
6. **Traceability:** Which policy codes, categories, scores, decisions, and model versions need to be recorded?

Do not treat a moderation score as a complete policy. A score is only a signal from a classifier; the application must map it to a decision according to organization-approved rules. Categories, labels, and score scales can differ across providers.

## 4. Normalizing Moderation Results at the Application Layer

To avoid coupling business logic directly to one provider's response, define an internal contract. For example:

```java
import java.util.Set;

enum ModerationAction {
    ALLOW,
    BLOCK,
    REVIEW
}

enum ModerationStage {
    INPUT,
    OUTPUT,
    TOOL_OUTPUT
}

record ModerationDecision(
        ModerationAction action,
        Set<String> categories,
        double riskScore,
        String policyVersion,
        String reasonCode) {}

interface ContentModerationService {
    ModerationDecision inspectText(String text, ModerationStage stage);
}
```

`ContentModerationService` is an application-defined abstraction. Implementations can call a provider's moderation endpoint, an internal classifier, or combine deterministic rules with classification models. This is not a mandatory Spring AI API name; wrapping it keeps business services decoupled from vendor-specific responses.

The provider adapter should convert provider-specific results into `ModerationDecision`. For instance, a provider may return multiple categories with scores; the adapter maps relevant categories and applies configured thresholds to produce `ALLOW`, `BLOCK`, or `REVIEW`. Retain original category codes when needed for investigation, but do not let provider-specific category names spread across the codebase.

## 5. Checking Input Before Calling ChatClient

Input moderation must run after the application authenticates the user and verifies permissions, but before content is placed into a prompt or sent to the chat provider.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class ModeratedAssistantService {

    private final ContentModerationService moderation;
    private final ChatClient chatClient;

    ModeratedAssistantService(
            ContentModerationService moderation,
            ChatClient chatClient) {
        this.moderation = moderation;
        this.chatClient = chatClient;
    }

    String answer(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank.");
        }

        ModerationDecision decision = moderation.inspectText(
                question, ModerationStage.INPUT);

        switch (decision.action()) {
            case BLOCK -> throw new ContentRejectedException(decision.reasonCode());
            case REVIEW -> throw new ContentReviewRequiredException(decision.reasonCode());
            case ALLOW -> {
                // Proceed to call the model when input is allowed.
            }
        }

        return chatClient.prompt()
                .system("You are an assistant. Answer within the bounds of the application's policy.")
                .user(question)
                .call()
                .content();
    }
}
```

`ContentRejectedException` and `ContentReviewRequiredException` are application-defined business exceptions. Controllers or exception handlers map them to appropriate responses; do not return internal details from the moderation provider to the user.

Crucially, the `BLOCK` and `REVIEW` branches must not proceed to call `ChatClient`. If input requires manual review, save the review state and terminate the current request or return a task ID so the user can track it.

## 6. Checking Output Before Publishing

After the model returns a result, the application must check the content before returning it to the client, storing it in a public location, or forwarding it to another service:

```java
String draft = chatClient.prompt()
        .system("Answer clearly, using only the provided facts.")
        .user(question)
        .call()
        .content();

if (draft == null || draft.isBlank()) {
    throw new IllegalStateException("Model produced no content.");
}

ModerationDecision outputDecision = moderation.inspectText(
        draft, ModerationStage.OUTPUT);

switch (outputDecision.action()) {
    case ALLOW -> publish(draft);
    case BLOCK -> recordBlockedOutput(outputDecision);
    case REVIEW -> enqueueHumanReview(draft, outputDecision);
}
```

In this example, `publish`, `recordBlockedOutput`, and `enqueueHumanReview` represent business functions to be implemented according to the system. Only the `ALLOW` branch may publish content. The `BLOCK` branch must not send the draft to the client; the `REVIEW` branch holds the content in a restricted-access area until an authorized person decides.

Output moderation should occur after receiving a complete response and before any publishing action. If the result is structured output, parse and validate the schema beforehand or in parallel according to the pipeline design, then moderate displayable content. Business checks such as permissions, values, references, and consistency must still be performed separately.

## 7. ALLOW, BLOCK, and REVIEW Decisions

Three decisions help the application handle both clear-cut and uncertain cases:

| Decision | Typical condition | Application action |
| --- | --- | --- |
| `ALLOW` | No policy violation detected with sufficient confidence | Proceed to the next step or publish the result |
| `BLOCK` | Clear violation or strictly prohibited category | Reject; do not send to the model or do not publish output |
| `REVIEW` | Score near threshold, uncertain result, or task requiring approval | Place into manual moderation queue |

Do not default all uncertain cases to `ALLOW`. For high-risk flows, a fail-closed policy can apply: if moderation fails or cannot determine status, pause publication and route to review. For low-risk tasks, the organization can define another fallback, but it must be intentional and explicitly recorded.

Score thresholds should be evaluated against a representative dataset. Thresholds that are too low can mistakenly block legitimate content; thresholds that are too high can let violating content slip through. Consider false positives, false negatives, language, nuance, and product context.

## 8. Moderating Multiple Data Modalities

Not every moderation model supports the same content types. Choose checking methods by modality:

| Input/output type | Possible checking approach | Limitations to note |
| --- | --- | --- |
| Text | Moderation classifiers, keyword/context rules, and business checks | Differences in language, context, slang, and quoted content |
| Images | Moderation models/APIs supporting image input or a dedicated image-analysis pipeline | Limits on formats, sizes, content types, and reliability |
| Audio | Audio moderation if supported by the provider, or STT followed by transcript checking | Transcripts can omit non-verbal audio or suffer from transcription errors |
| Video | Inspect frames, audio, and transcripts via an appropriate pipeline | Requires temporal sampling without missing content between frames |
| Tool output / retrieval documents | Inspect returned text, source, access permissions, and data boundaries | Moderation does not replace authorization or prompt-injection defense |

If you convert audio to a transcript and check only text, the application may miss content not represented in the transcript. If a use case requires directly moderating images or audio, select a provider supporting the corresponding modality and test it separately.

## 9. Moderating Streaming Results

Streaming introduces a challenge: if chunks are sent immediately to the client, part of the unmoderated content has already left the backend. When policy requires checking the entire output before publishing, the safer approach is to accumulate the complete response, run moderation, and only then return the content.

If the product must display content incrementally, you can design window-based or segment-based checking before emitting, keeping a buffered amount of content and stopping the stream when a violation is detected. However, chunk-by-chunk moderation is not equivalent to full-context moderation: content can become violating only when multiple parts are combined, and an initial chunk may be misinterpreted without later parts. Evaluate risks explicitly and do not claim chunk-level checking guarantees complete safety.

When a stream fails or is canceled, do not save partial text as approved output. If a violation is detected after some content has already been displayed, terminate the stream, log the event, and apply the product's appropriate handling procedure.

## 10. Tool Calling and Tool Data

Moderation is not a mechanism for granting tool execution permissions. Before calling a tool, the backend must verify identity, permissions, parameters, and business preconditions. For content returned by a tool, you can inspect it at the `TOOL_OUTPUT` stage before feeding it back into the prompt or displaying it.

Example:

1. The model proposes calling `lookupOrder(orderId)`.
2. The backend validates `orderId` and the user's permission to view the order.
3. The tool returns the order status.
4. The application validates tool data, filters unnecessary fields, and moderates content if required by policy.
5. Only then is the result added to the subsequent prompt.
6. The model's final answer still goes through output moderation before publication.

For side-effecting tools such as issuing refunds, canceling transactions, or sending notifications, enforce proper confirmation steps, idempotency, and audit logging. Never let an `ALLOW` moderation result automatically grant permission to perform an action.

## 11. When the Moderation Service Fails or Is Unavailable

A moderation service can time out, hit rate limits, lose connectivity, or return invalid responses. The application needs distinct policies for each stage:

| Situation | Input gate | Output gate |
| --- | --- | --- |
| Provider timeout | Stop before calling the model or route to review per policy | Do not publish draft; bounded retry or route to review |
| Rate limit | Queue or return a retryable status | Keep draft internal; do not skip moderation just to reply faster |
| Response missing categories/scores | Treat as an undetermined result | Do not treat as `ALLOW`; apply defined fallback |
| Moderation model does not support modality | Reject or route to an approved pipeline | Do not publish unchecked content types if policy requires moderation |

Do not automatically skip output moderation when the provider fails solely to improve availability. If the organization permits a fallback, strictly bound the use case, content type, and risk level, and record that the decision was made in fallback mode.

Retries are appropriate only for transient errors. Use backoff, maximum attempt limits, and an overall timeout; avoid infinite retries that inflate costs or congest queues.

## 12. Security and Privacy During Moderation

A moderation service also receives user content or model-generated content, so it must be protected like any other AI provider:

- Send only the content needed for evaluation; minimize personal data and secrets.
- Store credentials in a secret manager or protected environment variables.
- Select providers, regions, and data handling configurations according to organizational policy.
- Do not log verbatim sensitive content in default moderation logs.
- Restrict access to flagged records and human review queues.
- Establish retention periods, deletion workflows, and auditing for moderation data.
- Do not include raw provider responses or internal details in user-facing messages.

If retaining content for appeals or decision audits, store the policy version, timestamp, data source, categories, and decision codes to the minimum extent required. You can use a reference ID pointing to protected content instead of duplicating sensitive content across multiple systems.

## 13. Testing Moderation Quality

Testing should not merely confirm that the provider returns a response. You need to measure whether decisions align with product policy on realistic data.

Recommended test groups:

1. Clearly permitted content must proceed to the model or be published.
2. Clearly prohibited content must be blocked at the right gate.
3. Uncertain content must route to review according to defined thresholds.
4. Blocked input must not trigger a downstream chat request.
5. Blocked output must not be returned to the client or saved to public storage.
6. Moderation timeouts, rate limits, and error responses follow the fallback policy.
7. Multilingual content, slang, quotes, and legitimate contexts are evaluated to measure false positives.
8. Violating content phrased in varied ways is evaluated to measure false negatives.
9. Tool outputs and streaming content cannot bypass the designed moderation gates.

Track precision, recall, and review rates using an appropriately labeled dataset. For multi-level policies, examine confusion matrices by category and language. Do not rely on a small test suite to claim moderation is completely accurate.

## 14. Observability and Auditing

Each moderation decision should carry enough metadata for investigation without storing full sensitive content:

- Correlation ID of the business request.
- Stage: `INPUT`, `OUTPUT`, or `TOOL_OUTPUT`.
- Moderation provider/model and configuration version.
- Policy version, decision, categories, and scores if available.
- Processing latency, provider status, and retry count.
- Final outcome: proceed, block, pending review, or fallback.
- Reviewer ID and approval timestamp if human review occurred.

Do not use high-cardinality user IDs, response IDs, or free-form content as metric labels. Those values belong in controlled logs or traces. Never record API keys, access tokens, system prompts, or full user content in standard telemetry.

## 15. Self-Check

1. Why is moderation needed both before calling the model and before publishing results?
2. How does moderation differ from authorization and prompt-injection defense?
3. What actions should the three decisions `ALLOW`, `BLOCK`, and `REVIEW` lead to?
4. Why should you not default to allowing content when the moderation service times out?
5. What is the main challenge when moderating streaming output?
6. Why does a moderation result not grant permission to execute a tool?
7. Which metrics help evaluate false positives and false negatives?
8. What metadata should be stored for auditing without copying sensitive data into logs?

Effective moderation needs to be integrated as two gates in the request lifecycle: checking input before sending to the model and checking output before publishing. Combining clear policies, provider adapters, business validation, human review, and controlled telemetry helps a Spring AI application handle content more consistently.
