# Building a Policy for Handling Moderation Results in the Application

## Learning Objectives

After this lesson, you will be able to:

- Distinguish input, output, and intermediate-data moderation in a Spring AI pipeline.
- Normalize provider moderation signals into an application-owned data model.
- Build `ALLOW`, `BLOCK`, and `REVIEW` rules based on risk level and business context.
- Combine violation flags, scores, categories, and task-specific policies.
- Decide how to handle cases when the moderation provider fails or returns incomplete results.
- Integrate human review, auditing, testing, and policy quality monitoring.

## 1. Why is an application-layer moderation policy needed?

A Moderation API helps identify content that may violate a set of safety categories, such as violence, hate, harassment, or sexual content. Results typically include classification flags, scores, or metadata depending on the provider and model.

However, a signal from the provider is not yet the final business decision. The same content may be handled differently depending on the task, target audience, distribution channel, and impact level. For example, a request to analyze violent content in a research paper may need different contextual handling than a request to generate content promoting violence.

The application needs its own policy to translate moderation results into consistent actions. This policy must be enforced on the server, versioned, testable, and explainable when a request is blocked or routed to a human moderator.

In Spring AI, calling moderation depends on the provider and integration version. If the version in use has a moderation abstraction, the adapter can use it; otherwise, you can call the provider's dedicated moderation API through a separate adapter. Do not assume every `ChatModel` performs moderation automatically or that every provider returns the same schema.

## 2. Where in the pipeline should moderation occur?

A content-generating application typically has multiple boundaries to consider:

1. **User input:** check content before putting it into a prompt.
2. **Retrieved context:** check documents, RAG chunks, or external data before passing them to the model if policy requires.
3. **Tool invocation requests:** check model-generated intent and arguments before executing side-effecting tools.
4. **Model output:** check the response after the model generates it and before displaying or storing it.
5. **Transformed content:** if the application summarizes, translates, edits, or merges multiple sources, re-evaluate the final result against the appropriate policy.

```mermaid
flowchart TD
    A[User submits content] --> B[Check input]
    B --> C{Policy allows?}
    C -- BLOCK --> X[Reject and record audit]
    C -- REVIEW --> R[Route to moderation queue]
    C -- ALLOW --> D[Retrieve context per permissions]
    D --> E[Check context if needed]
    E --> F[Call ChatClient / ChatModel]
    F --> G{Tool call proposed?}
    G -- Yes --> H[Check tool and arguments]
    H --> I[Execute tool per server permissions]
    I --> F
    G -- No --> J[Moderate output]
    J --> K{Output policy}
    K -- BLOCK --> X
    K -- REVIEW --> R
    K -- ALLOW --> L[Return content to user]
```

Not every application needs moderation at every point. Choose boundaries based on the data and task risk. Moderation does not replace authentication, authorization, prompt injection checks, or business validation.

## 3. Understanding Moderation Signals from Providers

A provider may return one or more types of signals:

| Signal | Meaning | How to use |
| --- | --- | --- |
| Category flag | The provider marks the content as belonging to a category. | Use as a signal for per-category rules. |
| Category score | Score indicating relevance to the category as defined by the provider. | Compare against thresholds calibrated for that model/provider. |
| Overall flagged | Aggregate flag indicating the provider considers the content flagged. | Use alongside category details; do not assume this is the entire application decision. |
| Request ID | Reference ID for the evaluation call. | Use for lookup and auditing when supported by the provider. |
| Model/provider metadata | Model or service that performed the evaluation. | Record for traceability and comparing changes. |

Moderation scores are not necessarily calibrated statistical probabilities. Do not compare scores directly across two providers or two model versions without evaluating them on the same dataset. A score of `0.7` can carry different meanings depending on how the provider built its classifier.

Categories and field names can also differ. The adapter should map them to an application enum or standard codes. Unrecognized categories should be preserved as `OTHER` or an unknown state so policy can route them to review. If a provider returns only an overall flag without per-category details, the adapter should map that flag to an `OTHER` signal rather than discarding the information.

## 4. Normalizing Results into an Application Data Model

Do not let all business logic depend directly on a single provider's response class. Create a small internal model containing only the signals the policy needs.

```java
import java.util.List;

enum ModerationCategory {
    HATE,
    HARASSMENT,
    VIOLENCE,
    GRAPHIC_VIOLENCE,
    SELF_HARM,
    SEXUAL_CONTENT,
    SEXUAL_CONTENT_INVOLVING_MINORS,
    ILLEGAL_ACTIVITY,
    PERSONAL_DATA,
    OTHER
}

record ModerationSignal(
        ModerationCategory category,
        boolean flagged,
        Double score) {
}

record ModerationAssessment(
        String provider,
        String model,
        String requestId,
        boolean complete,
        List<ModerationSignal> signals) {

    public ModerationAssessment {
        signals = signals == null ? List.of() : List.copyOf(signals);
    }
}
```

These are application-defined types, not mandatory Spring AI class names. The provider adapter is responsible for converting the real response into `ModerationAssessment`.
The Java types above are separate declarations; in a project, each can be placed as `public` in its own file or kept package-private when grouped in the same package.

The `complete` field distinguishes a valid moderation result from an incomplete response or a mapping failure. If the adapter does not understand a required field or the response is incomplete, do not turn that situation into an empty list and allow the content by default.

## 5. Designing Policy Decisions

A simple model can use three decisions:

| Decision | Meaning | Application action |
| --- | --- | --- |
| `ALLOW` | Content is permitted to continue under the current policy. | Continue the pipeline or return content. |
| `BLOCK` | Content violates an explicit blocking rule. | Stop processing, do not pass content to the next step, and return an appropriate message. |
| `REVIEW` | Signals are inconclusive or require authorized human review. | Place in the moderation queue, keep in a pending state, and do not publish the content. |

The application can add actions such as `REDACT` or `TRANSFORM`, though they should be treated as a separate transformation pipeline. Do not automatically modify content and pass it through if the modification could alter meaning, obscure context, or still release harmful content.

The priority order should generally be:

1. Mandatory block rules.
2. Human review rules.
3. Allow rules.

If a result has both a block signal and a review signal, the block rule takes higher priority. Cases with incomplete data or unmapped categories should route to review under the application's safety policy.

## 6. Example of a Provider-Independent Policy Engine

The policy engine should accept normalized data and remain unaware of provider JSON responses. For example:

```java
import java.util.Map;
import java.util.Set;

enum ModerationDecision {
    ALLOW,
    BLOCK,
    REVIEW
}

record ModerationPolicy(
        String version,
        Set<ModerationCategory> blockWhenFlagged,
        Set<ModerationCategory> reviewWhenFlagged,
        Map<ModerationCategory, Double> reviewThresholds) {

    public ModerationPolicy {
        blockWhenFlagged = Set.copyOf(blockWhenFlagged);
        reviewWhenFlagged = Set.copyOf(reviewWhenFlagged);
        reviewThresholds = Map.copyOf(reviewThresholds);
    }
}

class ModerationPolicyEngine {

    public ModerationDecision decide(
            ModerationAssessment assessment,
            ModerationPolicy policy) {

        if (assessment == null || !assessment.complete()) {
            return ModerationDecision.REVIEW;
        }

        for (ModerationSignal signal : assessment.signals()) {
            if (signal == null || signal.category() == null) {
                return ModerationDecision.REVIEW;
            }

            if (signal.flagged()
                    && policy.blockWhenFlagged().contains(signal.category())) {
                return ModerationDecision.BLOCK;
            }
        }

        for (ModerationSignal signal : assessment.signals()) {
            if (signal.flagged()
                    && policy.reviewWhenFlagged().contains(signal.category())) {
                return ModerationDecision.REVIEW;
            }

            if (signal.category() == ModerationCategory.OTHER
                    && (signal.flagged() || signal.score() != null)) {
                return ModerationDecision.REVIEW;
            }

            Double threshold = policy.reviewThresholds().get(signal.category());
            if (signal.score() != null && threshold != null
                    && signal.score() >= threshold) {
                return ModerationDecision.REVIEW;
            }
        }

        return ModerationDecision.ALLOW;
    }
}
```

This example illustrates prioritizing `BLOCK` before `REVIEW`. In a real application, validate the policy at startup: sets are non-null, thresholds lie within the adapter-defined range, and critical categories are mapped. If scores are not supplied by the provider, the engine relies only on category flags.

Do not use this code as a complete policy for every product. Blocked categories, thresholds, and actions must be determined according to internal policy, legal requirements, and evaluation results on appropriate data.

## 7. Choosing Thresholds and Combining Category Flags with Scores

Do not use a single threshold for every category. Hate speech, personal information, sexual content, or violence may require different handling. Some categories need blocking when the provider raises a flag; others can route to review when a score exceeds a threshold.

Illustrative application-defined configuration example:

```yaml
moderation:
  policy-version: "2026-01"
  on-provider-error: REVIEW
  block-when-flagged:
    - SEXUAL_CONTENT_INVOLVING_MINORS
  review-when-flagged:
    - HATE
    - HARASSMENT
    - GRAPHIC_VIOLENCE
  review-thresholds:
    SELF_HARM: 0.55
    VIOLENCE: 0.70
```

The values `0.55` and `0.70` are purely illustrative numbers to explain the structure. They are not universally recommended thresholds. Actual thresholds must be calibrated against the specific model/provider, representative datasets, and the cost of false positives/false negatives.

Key principles:

- Use provider flags when the API contract clearly defines flag semantics.
- Use scores once you understand the scale and have verified distributions on real data.
- Do not treat a low score as a safety guarantee.
- Do not sum or average scores across different categories without a calibrated model.
- Keep unknown categories in a review-required state rather than mapping them to safe.
- Record the policy version alongside the result so decisions can be explained later.

## 8. Task-Context Policies

Not every content flow has the same objective. You can build separate policy profiles for:

- User content submitted to an assistant.
- Model-generated content intended for public display.
- Internal documents being summarized.
- Content intended for underage users within the product scope.
- Requests to invoke tools or generate content with real-world side effects.

Context may include task type, channel, tenant, locale, user group, and the impact level of the next action. Use only information necessary for the decision and obtain it from trusted server sources. Never let a user submit a field such as `isTrusted=true` to bypass moderation.

For example, a policy for an internal tool might allow authorized staff to analyze a document containing violent content for work purposes, while still blocking the generation of content promoting violence for end users. Intent and downstream action matter just as much as the text's category.

Do not use role-based exceptions to bypass mandatory blocking rules. If professional work requires access to sensitive content, design dedicated permissions, auditing, and interfaces.

## 9. Moderating Input Before Calling ChatModel

Input moderation can stop violating content from entering a prompt or triggering tools. An orchestration service can be structured like this:

```java
public AssistantResult answer(UserRequest request) {
    validateRequest(request);

    ModerationOutcome input = moderationService.evaluate(
            request.text(), ModerationStage.INPUT, request.policyContext());

    if (input.decision() == ModerationDecision.BLOCK) {
        return AssistantResult.blocked("The request cannot be processed.");
    }

    if (input.decision() == ModerationDecision.REVIEW) {
        return reviewQueue.submit(request, input);
    }

    return chatService.generate(request);
}
```

This is pseudocode illustrating orchestration boundaries; `ModerationOutcome`, `ModerationStage`, and `AssistantResult` are application-defined types. Concrete implementations must also handle timeouts, provider errors, and data access permissions.

Do not moderate only the final question. If the prompt contains conversation history or retrieved documents, define policies for each source. RAG data must pass access permission checks before being passed to moderation or the model.

## 10. Moderating Output Before Release

Model-generated content must also be evaluated before being displayed, emailed, publicly posted, or saved as official data.

Typical processing flow:

1. Receive output from `ChatClient` or `ChatModel`.
2. Check that output is non-empty and within size limits.
3. Send content to the moderation provider or appropriate checker.
4. Normalize signals and run the application's policy engine.
5. If `ALLOW`, release the content.
6. If `BLOCK`, discard the content and record minimal audit metadata.
7. If `REVIEW`, hold the content in a controlled pending state and require an authorized decision.

With streaming, do not emit content directly to the client and moderate the whole output only at the end if policy requires preventing unsafe content delivery. You can buffer the entire output, moderate it, and then release it; or apply chunk-by-chunk checking under a controlled design. Chunk-by-chunk checking can miss context spanning preceding/following chunks, so define the trade-off explicitly.

If a response has already been partially sent before a violation is detected, the bytes already delivered to the client cannot be recalled. For high-risk content, choose a buffer-before-release strategy.

## 11. Handling Moderation Provider Errors

A moderation provider may become unavailable, time out, return rate limits, fail authentication, or return an incomplete response. The application must define behavior when moderation cannot be completed.

| Error policy | Action | When to consider |
| --- | --- | --- |
| Fail closed / BLOCK | Do not continue processing content. | High-risk flows or strict control requirements. |
| REVIEW | Hold content in a pending state. | A review team exists and automatic decisions should be avoided when signals are missing. |
| Bounded fail open | Continue only within low-risk tasks with additional mitigations. | Only when explicitly approved by policy and the risk owner. |

Do not use one error behavior for every task. If the provider fails while moderating content about to be published publicly, automatically continuing may be inappropriate. For a low-risk internal task, a queue or approved degraded mode may work.

Retry only transient errors with bounded attempts and backoff. Do not retry 400, 401, or 403 indefinitely. When a response is incomplete or the adapter does not recognize a category, handle it as an undetermined state per policy—usually `REVIEW` or `BLOCK`.

## 12. Human Review and Appeals Workflow

A review queue should store enough information for reviewers to understand the decision without exposing unnecessary data:

- The content to review or an excerpt with sensitive data masked.
- Categories, flags, and scores returned by the provider.
- Policy version and reason for routing to review.
- Provider/model and request ID, if available.
- Minimum necessary business context.
- Processing status, decision maker, and timestamp.

Reviewers should have options such as approve, reject, request edits, or escalate. Decisions must be recorded along with reasons and the actor's permissions.

For decisions that significantly affect users, provide clear notifications and an appropriate mechanism to request reconsideration. Do not display raw scores as if they were objective verdicts. A classifier can be wrong; users and operations teams need to understand which policy drove the decision.

## 13. Auditing, Logging, and Privacy

Auditing should make decisions reconstructible without turning logs into a store of full sensitive content.

Useful information typically includes:

- Correlation ID and provider request ID.
- Stage: input, context, tool, or output.
- Provider/model and adapter version.
- Policy version and final decision.
- Triggered categories and reason codes.
- Processing duration, error status, and retry count.
- Human review outcome, if any.

Avoid logging API keys, authorization headers, original audio/media, full prompts, or sensitive transcripts by default. If evidence must be retained, apply encryption, masking, retention limits, access controls, and access auditing. Keep content only to the extent required for inspection or appeals.

## 14. Testing and Calibrating Policies

Moderation policies must be tested like business logic. An evaluation dataset should include:

- Clear examples belonging to each category.
- Safe examples containing sensitive words in educational, journalistic, or support contexts.
- Ambiguous content requiring review.
- Multilingual content and Vietnamese text with diacritics, slang, or misspellings.
- Short content, long content, quotes, and multi-turn conversations.
- Cases of provider errors, missing categories, or anomalous scores.

Metrics to monitor:

| Metric | Meaning |
| --- | --- |
| False positive rate | Proportion of legitimate content mistakenly flagged or blocked. |
| False negative rate | Proportion of content that should have been blocked but slipped through. |
| Precision | Among flagged content, the proportion that truly requires action. |
| Recall | Among content requiring action, the proportion detected. |
| Review rate | Proportion of requests routed to human reviewers. |
| Provider error rate | Proportion of moderation requests failing or returning incomplete responses. |

Do not optimize a single metric in isolation. Reducing false positives by lowering sensitivity can increase false negatives. Set targets per category, task, and impact level.

When changing providers, models, or policy versions, re-run the same evaluation set. Compare by category and language rather than looking only at aggregate scores. Score thresholds need recalibration whenever the classifier changes.

## 15. Example Policy Engine Unit Tests

A provider-independent policy engine can be tested using synthetic assessments:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ModerationPolicyEngineTest {

    private final ModerationPolicyEngine engine = new ModerationPolicyEngine();

    private final ModerationPolicy policy = new ModerationPolicy(
            "policy-v1",
            Set.of(ModerationCategory.SEXUAL_CONTENT_INVOLVING_MINORS),
            Set.of(ModerationCategory.HATE, ModerationCategory.HARASSMENT),
            Map.of(ModerationCategory.VIOLENCE, 0.70));

    @Test
    void blocksMandatoryCategory() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-1", true,
                List.of(new ModerationSignal(
                        ModerationCategory.SEXUAL_CONTENT_INVOLVING_MINORS,
                        true, 0.99)));

        assertEquals(ModerationDecision.BLOCK, engine.decide(assessment, policy));
    }

    @Test
    void sendsFlaggedAmbiguousCategoryToReview() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-2", true,
                List.of(new ModerationSignal(ModerationCategory.HATE, true, 0.62)));

        assertEquals(ModerationDecision.REVIEW, engine.decide(assessment, policy));
    }

    @Test
    void reviewsFlaggedUnknownCategory() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-unknown", true,
                List.of(new ModerationSignal(ModerationCategory.OTHER, true, 0.4)));

        assertEquals(ModerationDecision.REVIEW, engine.decide(assessment, policy));
    }

    @Test
    void reviewsIncompleteAssessment() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-3", false, List.of());

        assertEquals(ModerationDecision.REVIEW, engine.decide(assessment, policy));
    }
}
```

These are unit tests for application policy logic; they do not test the accuracy of the moderation model. You also need integration tests for the adapter and evaluation tests using labeled data.

## 16. Policy Version Management and Rollout

Moderation policies evolve with products, models, data, and operational requirements. Each version should include:

- ID and effective date.
- Block/review categories and corresponding thresholds.
- Behavior when the provider fails or returns incomplete results.
- Evaluation dataset and test results.
- Approver and rationale for changes.
- Applicable task, channel, and tenant scope.

When deploying a new policy, you can run shadow evaluation on an authorized copy of data to compare decisions without changing live behavior. After reviewing results, roll out by group or traffic percentage if the architecture supports it. Monitor false positives, false negatives, review rates, and appeals; maintain the ability to roll back to the previous policy version.

Do not use shadow mode to send data to a new provider without authorization to process that data. Testing must still comply with privacy policies and data agreements.

## 17. Key Takeaways

The moderation provider supplies signals; the application decides actions based on its own policy. Moderate at appropriate boundaries such as input, context, tool arguments, and output. Normalize provider responses into an internal model, prioritize mandatory block rules, route unclear cases to review, and allow only when results are sufficiently reliable under the policy.

Scores are not universal probabilities and require calibration per provider/model. When moderation fails or a response is incomplete, apply defined fallback behavior. Combine human review, minimal auditing, false positive/false negative testing, and policy versioning so decisions remain explainable, observable, and adjustable.

## Self-Check Questions

1. Why is a provider's moderation response not yet the final business decision?
2. Which points in a Spring AI pipeline might require moderation?
3. Distinguish `ALLOW`, `BLOCK`, and `REVIEW` in the policy engine.
4. Why should scores from two providers not be compared directly?
5. What should the application do when the moderation provider fails or returns an incomplete response?
6. Which metrics help evaluate false positives, false negatives, and policy quality?
