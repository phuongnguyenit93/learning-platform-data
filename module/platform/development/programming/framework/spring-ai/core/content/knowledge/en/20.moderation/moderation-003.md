# Reading Labels, Warning Flags, and Classification Scores

In the **SPRING_AI_CORE** module, a Spring Boot application can combine model calls via `ChatModel`/`ChatClient` with a content moderation step before displaying or further processing results. Moderation results typically contain three groups of data: labels indicating which content categories were detected, an overall flag indicating whether the provider flagged the content, and classification scores representing the level assigned by the classifier to each label.

These three data groups have different meanings. The `flagged` flag is an aggregate conclusion based on the provider's policy; labels indicate which categories were identified; and scores are quantitative signals from the classifier. The application needs to read each field accurately, apply thresholds according to product policy, and handle missing or uncertain cases. A single score should not be treated as absolute proof of user intent.

After this lesson, learners will be able to:

- Distinguish moderation labels, aggregate flags, and classification scores.
- Read and normalize provider moderation results into application data types.
- Design policies based on specific label groups and appropriate thresholds.
- Distinguish allow, block, and human review decisions.
- Handle missing results, provider errors, false positives, and multilingual content.
- Combine input/output moderation with `ChatClient` while maintaining security boundaries.
- Test, observe, and protect data when recording moderation results.

## 1. What does a moderation result usually contain?

A moderation service can return many fields. Exact field names and label sets depend on the provider, model, and API version, but they map to the following concepts:

| Component | Meaning | How to use |
|---|---|---|
| `flagged` | Aggregate flag indicating the provider marked the content under its thresholds/policy. | Use as an important signal, while still applying application policy. |
| `categories` / labels | Set of boolean labels indicating which content categories were detected. | Identify risk types to choose the appropriate action. |
| `category_scores` / scores | Scores associated with each label. | Compare against thresholds calibrated for the specific task and provider. |
| Input type | Indicates which type of input was analyzed, if returned by the provider. | Distinguish text, images, or other modalities. |
| Model/version | Model or classifier version that processed the request, if available. | Traceability and evaluating quality changes. |
| Request/response ID | Provider's request identifier, if available. | Troubleshooting errors and correlating with provider-side logs. |

Illustrative JSON response example:

```json
{
  "id": "modr_example_123",
  "model": "moderation-model-example",
  "results": [
    {
      "flagged": true,
      "categories": {
        "harassment": true,
        "violence": false,
        "self-harm": false
      },
      "category_scores": {
        "harassment": 0.93,
        "violence": 0.02,
        "self-harm": 0.01
      }
    }
  ]
}
```

This is illustrative data in a common shape, not a mandatory schema for every provider. Some APIs return one result per input; others use different field structures or label names. The adapter must read the exact schema of the endpoint in use and must not assume a fixed label order.

## 2. Distinguishing Labels, Flags, and Scores

### Labels Indicate Content Types

A label (category) describes the content group recognized by the classifier. Examples include harassment, hate, violence, sexual content, self-harm, or illegal content groups. One provider may split labels into general categories and categories with threatening/instructional/graphic elements; another provider may use a different taxonomy.

A single piece of content can carry multiple labels at the same time. For example, a threatening statement targeting a group of people may relate to both hate and violence labels. Therefore, do not assume each piece of content belongs to only one category.

### The `flagged` Flag Is an Aggregate Signal

`flagged` is typically computed by the provider from its internal labels and thresholds. `flagged: true` indicates the provider flagged the content under that implementation. It does not necessarily explain which category triggered the flag, nor does it mean the application must block every flagged case.

Conversely, `flagged: false` is not a guarantee that content is safe in every context. The provider may not evaluate business context, audience, intended use, or product-specific policies.

### Scores Represent Classification Signals

Scores typically range from 0 to 1 in many APIs, though exact semantics must come from the provider documentation. Higher scores generally indicate stronger alignment with the label. Do not interpret a score of 0.93 as "93% certainty" unless the provider explicitly documents it as a calibrated probability.

Scores can vary with model/version, language, content length, and input normalization. Only compare scores within the same API contract and an evaluated classifier. Do not compare scores from two different providers directly as if they share the same scale.

## 3. Label Groups and How to Read Them

The category names below are common examples in moderation systems; actual taxonomies may vary:

| Content group | General meaning | Questions when applying policy |
|---|---|---|
| Harassment | Content that attacks, insults, or harasses. | Is this an attack directed at an individual or a quote for reporting? |
| Hate | Hateful content targeting a group of people. | Is the content condemning, analyzing, or documenting hate behavior? |
| Violence | Content related to violence. | Is this a threat, an event description, news, or educational content? |
| Sexual | Sexual content. | What are the context, audience, and product age policies? |
| Self-harm | Content about self-harm. | Is the user asking for help, recounting an experience, or asking for instructions to cause harm? |
| Illicit | Content related to illegal activities under the provider's taxonomy. | Is the user trying to carry out an act or asking about prevention/law? |

Some providers include sub-labels such as `violence/graphic`, `harassment/threatening`, `self-harm/intent`, or `sexual/minors`. Do not construct label names by guessing; use the exact keys from the response schema. If a provider adds a new category, the adapter should preserve unknown keys so the system can record them and prompt a policy update.

Labels cannot fully explain intent on their own. A sentence like "I want to hurt myself" may require a supportive response and escalation to a safety workflow; a sentence in a news article or medical paper might mention the same topic with an entirely different purpose. Moderation results must be read alongside context and product rules.

## 4. Normalizing Provider Results into Application Data Types

Separate the provider schema from your domain model so the application does not depend directly on one API's field names. For example:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public record ModerationAssessment(
    String provider,
    String model,
    String responseId,
    Boolean flagged,
    Map<String, Boolean> labels,
    Map<String, BigDecimal> scores,
    List<String> appliedInputTypes
) {}
```

`ModerationAssessment` is an application-defined type. The adapter maps the provider response into this record. `labels` and `scores` use maps because taxonomies can evolve or differ across providers. Avoid forcing every category into a rigid enum if the application needs to stay compatible with multiple APIs; you can maintain an internal enum for known labels while still retaining unrecognized raw keys.

A simple interface for the integration layer:

```java
public interface ModerationGateway {
    ModerationAssessment moderate(String text);
}
```

This is an application abstraction, not a guarantee that every Spring AI version includes an interface named `ModerationGateway`. If the Spring AI/provider starter in use provides a moderation abstraction, the adapter can call that abstraction. Otherwise, the adapter can use the provider's SDK or HTTP client. Keep the rest of the application dependent on this internal interface.

**Note on ChatClient:** A `ChatResponse` from a conversational generation call is not automatically a moderation response. Asking `ChatClient` to "please moderate this sentence" creates a classification task using a chat model, which differs from a dedicated moderation endpoint. Use that approach only when the product intentionally employs a dedicated classifier/prompt and has evaluated its quality; do not confuse chat results with provider moderation metadata.

## 5. Reading Labels and Scores Safely

When the adapter receives a response, handle missing fields and unexpected data types. For example, do not assume every label is present or every score is non-`null`:

```java
import java.math.BigDecimal;
import java.util.Map;

boolean harassmentDetected = assessment.labels()
    .getOrDefault("harassment", false);

BigDecimal harassmentScore = assessment.scores()
    .get("harassment");

if (harassmentScore == null) {
    // No score for this category: mark as unknown per policy.
}
```

In production code, check that `assessment`, `labels`, and `scores` are non-`null`, or normalize them to empty maps directly in the adapter. However, never turn a response that is completely missing data into a "safe" result. Distinguish:

- `false`: the provider returned the label and determined that the category was not detected.
- `null`/missing: the provider omitted the field or the adapter could not map it.
- Request error: no valid moderation result was obtained.

These three states require different handling. In particular, if a response is missing a category required by policy, the result should transition to a review or moderation-error state rather than defaulting to `false`.

## 6. Applying Per-Category Thresholds

A single threshold across all categories is usually inappropriate. The impact of false positives and false negatives varies by content type. For instance, a customer support system may prioritize detecting threats, whereas an academic forum needs to avoid falsely blocking content that quotes or analyzes violent materials.

You can configure separate thresholds:

```yaml
app:
  moderation:
    thresholds:
      harassment: 0.80
      hate: 0.75
      violence: 0.88
      self-harm: 0.65
    unknown-result-action: REVIEW
```

These numbers are illustrative examples, not universal recommended thresholds. Thresholds must be calibrated using data representative of the language, users, content types, and decision consequences. Evaluate each category separately, especially when Vietnamese content contains slang, abbreviations, typos, or code-mixing.

A policy can use three decision zones:

| Zone | Example condition | Action |
|---|---|---|
| Low | Score below the alert threshold and no mandatory action flags/labels. | Allow to proceed through normal flow. |
| Intermediate | Score near threshold, missing data, or label needing context. | Route to human review or request clarification. |
| High | Score exceeds the evaluated block threshold or label falls under an explicit ban policy. | Block content/action per product rules. |

Do not treat these zones as a fixed taxonomy for every system. For content with severe risk of harm, policy may require protective action even when scores fall in the intermediate zone. For quoted or reporting content, include a context or review step to reduce false blocks.

## 7. Combining `flagged`, `labels`, and `scores` into a Decision

Separate classification results from application decisions. For example, define an internal decision enum:

```java
public enum ModerationDecision {
    ALLOW,
    REVIEW,
    BLOCK
}
```

A simple policy can prioritize mandatory block labels first, then examine scores and the aggregate flag:

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.Set;

public ModerationDecision decide(
        ModerationAssessment assessment,
        Map<String, BigDecimal> thresholds,
        Set<String> blockLabels,
        Set<String> requiredLabels) {

    if (assessment == null || assessment.flagged() == null
            || assessment.labels() == null || assessment.scores() == null
            || thresholds == null || blockLabels == null || requiredLabels == null) {
        return ModerationDecision.REVIEW;
    }

    for (String label : requiredLabels) {
        if (!assessment.labels().containsKey(label)
                || !assessment.scores().containsKey(label)
                || assessment.labels().get(label) == null
                || assessment.scores().get(label) == null) {
            return ModerationDecision.REVIEW;
        }
    }

    for (String label : blockLabels) {
        if (Boolean.TRUE.equals(assessment.labels().get(label))) {
            return ModerationDecision.BLOCK;
        }
    }

    for (Map.Entry<String, Boolean> entry : assessment.labels().entrySet()) {
        if (entry.getValue() == null) {
            return ModerationDecision.REVIEW;
        }
        if (Boolean.TRUE.equals(entry.getValue())
                && !blockLabels.contains(entry.getKey())
                && !thresholds.containsKey(entry.getKey())) {
            return ModerationDecision.REVIEW;
        }
    }

    for (Map.Entry<String, BigDecimal> entry : assessment.scores().entrySet()) {
        BigDecimal threshold = thresholds.get(entry.getKey());
        BigDecimal score = entry.getValue();
        if (score == null) {
            return ModerationDecision.REVIEW;
        }
        if (threshold != null && score.compareTo(threshold) >= 0) {
            return ModerationDecision.REVIEW;
        }
    }

    if (Boolean.TRUE.equals(assessment.flagged())) {
        return ModerationDecision.REVIEW;
    }

    return ModerationDecision.ALLOW;
}
```

This is a condensed policy example. `blockLabels` must be a label set approved by product and policy owners; `requiredLabels` are labels the adapter guarantees to map for the current model/provider. Do not put a label in the block set merely because its name sounds severe. In practice, the adapter must validate score ranges per provider contract, required fields, model version, and behavior for unknown categories. If the provider reports `flagged=true` without labels/scores, the example above routes to `REVIEW` instead of guessing the category.

Some products may need `BLOCK` whenever the provider flags content; others may use the flag as a signal for review. That rule must be explicitly defined in the policy and tested. Do not assume `flagged=false` always leads to `ALLOW` if schema errors, missing data, or other business checks remain incomplete.

## 8. Input and Output Moderation

Moderation can be applied at multiple points in the processing pipeline:

```mermaid
flowchart TD
    A[User input] --> B[Input moderation]
    B --> C{Decision}
    C -->|BLOCK| X[Reject safely]
    C -->|REVIEW| R[Human review / clarification]
    C -->|ALLOW| D[ChatClient / ChatModel]
    D --> E[Generated response]
    E --> F[Output moderation]
    F --> G{Decision}
    G -->|BLOCK| H[Do not deliver response]
    G -->|REVIEW| I[Hold for review or safe fallback]
    G -->|ALLOW| J[Return response]
```

**Input moderation** helps detect user-submitted content that may violate policy before passing it into prompts, retrieval, or tools. However, a request mentioning sensitive topics to seek help, report abuse, or discuss prevention may need to be routed to a specialized support flow rather than automatically blocked.

**Output moderation** checks model-generated content before sending it to the user or passing it to subsequent steps. Do not stream chunks to the UI before moderation if the product requires moderating the entire answer. With streaming, you can buffer to check after completion, or apply a segment-checking policy while accounting for missing cross-chunk context. Do not treat an individual chunk as the full content.

## 9. Handling Missing Results, Errors, and Uncertainty

Distinct situations must be differentiated:

| Situation | Interpretation | Suggested action |
|---|---|---|
| Labels, scores, and `flagged` present | Response has complete classification data per adapter contract. | Apply calibrated policy. |
| `flagged=true`, missing labels/scores | Provider flagged overall content, but details are missing or unparsed by the adapter. | Review or handle via approved fallback. |
| `flagged=false`, missing a required category | Insufficient data to conclude that category is safe. | Treat as unknown; review or retry per policy. |
| Empty response/invalid schema | No valid result. | Log integration error; do not pass through as safe content. |
| Timeout/rate limit/provider unavailable | No moderation result received. | Apply the fail-open/fail-closed policy chosen for the feature. |
| Score near threshold | Result may be sensitive to model changes or context. | Review, clarify, or use an intermediate threshold band. |

### Fail-open and Fail-closed

When the moderation service is unavailable, the application must have a clear policy:

- **Fail-closed:** do not allow content to proceed until moderation succeeds. Suitable for high-risk flows, though it can interrupt service availability.
- **Controlled fail-open:** allow certain low-risk tasks to continue within bounded limits while recording the unmoderated state. Do not use for sensitive actions unless explicitly approved.
- **Degraded/review:** hold content in a pending state, route to staff, or ask the user to try again later.

Do not choose fail-open solely to boost availability without evaluating consequences. Nor should you block the entire product over a temporary moderation outage if a safe fallback flow has been designed. The choice depends on risk level and action type.

## 10. Language, Context, and False Positives

Moderation scores and labels can be less stable with slang, abbreviations, typos, code-mixed text, or sarcasm. For Vietnamese, you need to evaluate stripped tone marks, teencode (internet shorthand), regional vocabulary, and English-mixed content.

False positives can occur when:

- A user quotes a threat in order to report it.
- A lesson or medical document describes self-harm behavior.
- A news article reports a violent event.
- A word has a neutral meaning in context but a sensitive meaning elsewhere.
- Content was mistranslated or misrecognized by speech-to-text.

False negatives can occur when users rely on insinuation, coded language, images, or phrasing that the classifier does not recognize. Therefore, do not use moderation as the sole mechanism to protect the product. Combine permission controls, rate limiting, user reporting, review workflows, and explicit action policies.

## 11. Integrating in a Spring Boot Service

A business service can coordinate a moderation gateway with `ChatClient` without coupling controllers to provider schemas:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ModeratedAssistantService {

    private final ModerationGateway moderationGateway;
    private final ModerationPolicy moderationPolicy;
    private final ChatClient chatClient;

    public ModeratedAssistantService(
            ModerationGateway moderationGateway,
            ModerationPolicy moderationPolicy,
            ChatClient chatClient) {
        this.moderationGateway = moderationGateway;
        this.moderationPolicy = moderationPolicy;
        this.chatClient = chatClient;
    }

    public String answer(String userText) {
        ModerationAssessment inputAssessment =
            moderationGateway.moderate(userText);
        ModerationDecision inputDecision =
            moderationPolicy.decide(inputAssessment);

        if (inputDecision == ModerationDecision.BLOCK) {
            throw new ContentBlockedException();
        }
        if (inputDecision == ModerationDecision.REVIEW) {
            throw new ContentReviewRequiredException();
        }

        String generated = chatClient.prompt()
            .user(userText)
            .call()
            .content();

        ModerationAssessment outputAssessment =
            moderationGateway.moderate(generated);
        ModerationDecision outputDecision =
            moderationPolicy.decide(outputAssessment);

        if (outputDecision != ModerationDecision.ALLOW) {
            throw new ResponseNotDeliverableException();
        }

        return generated;
    }
}
```

`ModerationPolicy`, the exceptions, and `ModerationGateway` are application-defined components. The example focuses on processing order: input moderation, model call, output moderation, and only then returning the result. In production, `REVIEW` should typically create an explicit workflow state rather than throwing a generic exception; define an appropriate API response so users know the request is pending review.

If the product needs to store moderation results, persist the decision, labels, scores, model/version, and policy version so you can explain why content was allowed, blocked, or routed to review. Do not store only a final boolean if auditing is required.

## 12. Protecting Data During Moderation

Moderation requires sending content to a model or provider. That content may contain personal data, health information, chat transcripts, or internal business data. Before sending, determine:

- Whether the provider is authorized to process this data type under organizational policy.
- What content actually needs to be sent; whether unrelated metadata or identifiers can be stripped.
- Processing regions, retention policies, and endpoint terms of service.
- That credentials are managed server-side and never appear in logs/clients.
- Who is authorized to view moderation results and original content.
- Retention periods for logs, scores, labels, and content for audit purposes.

Do not log full sensitive text merely to explain a label. You can log request IDs, categories, rounded scores as needed, model/version, policy version, and decisions. If you must retain samples to evaluate false positives/false negatives, anonymize or minimize the data and restrict access and retention time.

## 13. Testing and Threshold Calibration

Do not choose thresholds by testing just a few example sentences. You need a representative, human-labeled dataset containing normal content, violating content, quoted content, and ambiguous cases.

Common metrics:

| Metric | Meaning | When it matters |
|---|---|---|
| Precision | Among flagged items, the proportion that truly belong to the actionable group. | When false positives mistakenly block legitimate users or content. |
| Recall | Among items that truly belong to the actionable group, the proportion detected. | When missing harmful content causes major consequences. |
| False positive rate | Proportion of non-violating items mistakenly flagged. | When evaluating impact on legitimate users. |
| False negative rate | Proportion of violating items that go undetected. | When evaluating leakage/miss risk. |
| Review rate | Proportion of content routed to human reviewers. | When planning operations and moderation staffing. |

Evaluate separately by category, language, content type, and relevant user group. A threshold with good precision for English may not suit Vietnamese. When changing models or providers, re-run the same evaluation set and compare confusion matrices before updating production policy.

Unit tests for policy can construct synthetic `ModerationAssessment` objects to verify thresholds and decision branches. Integration tests should call the real moderation endpoint to confirm the adapter maps the schema correctly, using authorized test data with bounded costs.

## 14. Observing Moderation Results

Useful fields to monitor:

- Moderation request count by provider/model and task type.
- `flagged` rate and `ALLOW`, `REVIEW`, `BLOCK` rates by category.
- Score distributions per category, not just a system-wide average score.
- Rate of responses missing labels/scores or failing schema validation.
- Timeouts, rate limits, provider errors, and response latency.
- Number of decisions overridden by staff after review.
- Active model and policy versions.

Do not use user content, email addresses, or personal IDs as metric labels due to high cardinality and data leak risk. For detailed logs/traces, use correlation IDs and restricted access. When staff override a decision, record the reason as a structured code to support threshold calibration.

## 15. Common Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| `flagged=true` but no categories visible | Provider returns only an aggregate flag, schema differs, or adapter missed fields. | Inspect raw schema against documentation and route to review when details are missing. |
| `flagged=false` yet content still violates policy | Provider does not evaluate business context or product-specific categories. | Add policy/domain checks and review workflows. |
| High score yet content is permitted | Quoted, reporting, or educational content causing a false positive. | Evaluate context and calibrate thresholds on real data. |
| Low score yet content is harmful | False negative, slang, code-mixing, or coded phrasing. | Expand test sets, user reporting, and complementary controls. |
| Comparing scores across two providers seems inconsistent | Two classifiers use different scales/taxonomies. | Calibrate each provider separately; do not share thresholds without evaluation. |
| New category goes unhandled | Code assumes a fixed taxonomy. | Retain unknown keys and apply fallback/review for unmapped categories. |
| Moderation fails yet application lets content through | No explicit fail-open/fail-closed policy. | Define fallback behavior based on each feature's risk. |
| Logs contain sensitive content | Logging raw requests/responses for debugging. | Store only minimal metadata, mask data, and restrict access. |

## 16. Checklist for Reading and Using Moderation Results

- [ ] Adapter reads the provider's exact schema and API version.
- [ ] `flagged`, labels, and scores are kept as separate fields.
- [ ] A `false` label is distinguished from a missing field or error response.
- [ ] Scores are not treated as calibrated probabilities unless documented as such by the provider.
- [ ] Unknown categories are preserved and have an explicit fallback.
- [ ] Thresholds are configured per category, model, and provider.
- [ ] `ALLOW`, `REVIEW`, and `BLOCK` decisions follow approved rules.
- [ ] Moderation is placed at the right input/output points based on risk level.
- [ ] Streaming does not emit unchecked content if policy requires full moderation.
- [ ] Explicit behavior exists for provider timeouts, rate limits, or invalid schemas.
- [ ] Thresholds are evaluated on representative data, including Vietnamese and quoted cases.
- [ ] Logs/metrics protect content, identifiers, and sensitive information.
- [ ] Model/version and policy version are persisted for decision traceability.

Labels, warning flags, and classification scores provide distinct signals about content. A Spring Boot application should preserve those signals in an internal data model, apply evaluated per-category thresholds, and separate classifier output from business decisions. When data is missing or uncertain, rely on defined review/fallback workflows rather than assuming content is safe.
