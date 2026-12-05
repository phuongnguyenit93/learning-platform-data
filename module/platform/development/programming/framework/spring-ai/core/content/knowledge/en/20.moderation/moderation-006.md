# Handling False Positives, Service Unavailability, and Appeals

A content moderation system can mistakenly flag legitimate content, miss violating content, or temporarily lose access to the moderation service. If an application relies solely on a single `flagged` flag to decide whether to block or allow content, users can be unfairly rejected and the system will struggle to explain its decisions.

In Spring AI, `ModerationModel` provides a standardized API to send a `ModerationPrompt` and receive a `ModerationResponse`. The response contains flags, categories, and per-category scores. These values serve as input signals for the application's policy; workflows for handling false positives, outages, reviews, and appeals still need to be designed at the business layer.

This lesson belongs to the SPRING_AI_CORE module: integrating AI APIs into Spring Boot applications, managing providers, handling errors, security, testing, and observing non-deterministic behavior. API examples reference Spring AI 2.1.0.

## 1. Distinguishing the Three Scenarios

The three scenarios in this lesson have different root causes and handling strategies:

| Scenario | Meaning | Primary handling approach |
|---|---|---|
| False positive | Legitimate content is flagged as problematic | Examine context, route to review, adjust policy after evaluation |
| Service unavailability | Unable to obtain moderation results due to timeout, network, quota, or provider failure | Apply risk-based fail-open/fail-closed policy, bounded retries, or queue for processing |
| Appeal request | User requests reconsideration of a moderation decision | Create a case, preserve evidence, route to an authorized reviewer, and notify the outcome |

Never treat a connection failure as a `not flagged` result. Never treat `flagged = true` as conclusive proof of malicious user intent. Likewise, do not automatically unblock content merely because a user submits an appeal; an appeal is a request for reconsideration following a defined workflow.

## 2. ModerationModel in Spring AI

`ModerationModel` is the common abstraction featuring the `call(ModerationPrompt)` method, which returns a `ModerationResponse`. Spring AI 2.1.0 includes implementations for OpenAI Moderation and Mistral AI Moderation.

The response structure includes:

- `ModerationResponse`: model-level response; the first generation can be retrieved via `getResult()`.
- `Generation`: holds the `Moderation` object via `getOutput()`.
- `Moderation`: holds the ID, model name, and list of `ModerationResult` items.
- `ModerationResult`: holds `isFlagged()`, `getCategories()`, and `getCategoryScores()`.
- `Categories`: per-category flags, such as harassment, hate, self-harm, or violence.
- `CategoryScores`: per-category scores supported by the provider.

```mermaid
flowchart TD
    A[Application] --> B[ModerationPrompt]
    B --> C[ModerationModel]
    C --> D[Provider moderation API]
    D --> E[ModerationResponse]
    E --> F[Generation]
    F --> G[Moderation]
    G --> H[ModerationResult]
    H --> I[flagged]
    H --> J[Categories]
    H --> K[CategoryScores]
    I --> L[Application policy]
    J --> L
    K --> L
    L --> M[ALLOW / BLOCK / REVIEW]
```

Flags and scores are not the final decision. The application must apply policies suited to the content type, users, distribution channel, and impact level.

## 3. Configuring a Moderation Provider

### 3.1. OpenAI Moderation

Add the OpenAI starter and manage versions with the Spring AI BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Configure the moderation model:

```yaml
spring:
  ai:
    model:
      moderation: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      moderation:
        model: omni-moderation-latest
```

`spring.ai.model.moderation` selects moderation auto-configuration. Specific properties live under `spring.ai.openai.moderation`; specific values can override shared OpenAI properties. Never store API keys directly in committed configuration files.

### 3.2. Mistral AI Moderation

Spring AI also provides a Mistral Moderation integration. Its starter and properties differ from OpenAI:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-mistral-ai</artifactId>
</dependency>
```

```yaml
spring:
  ai:
    model:
      moderation: mistral
    mistralai:
      api-key: ${MISTRAL_AI_API_KEY}
      moderation:
        model: mistral-moderation-latest
```

Only select providers and models supported by your account, endpoint, and current Spring AI version. Do not assume Mistral and OpenAI categories are identical. Mistral includes additional categories such as law, financial, and PII; other providers may lack these categories.

`ModerationPrompt` in the Spring AI abstraction represents a moderation message. Even though a provider's native API may support multiple modalities, do not assume your Spring AI integration exposes all of them. Check the exact documentation for your provider and version before sending images, audio, or non-text data.

### 3.3. Using the Common API in a Service

Once auto-configuration creates the bean, the application can inject `ModerationModel`. The following example retrieves the first result and checks for empty responses:

```java
import org.springframework.ai.moderation.Moderation;
import org.springframework.ai.moderation.ModerationModel;
import org.springframework.ai.moderation.ModerationPrompt;
import org.springframework.ai.moderation.ModerationResponse;
import org.springframework.stereotype.Service;

@Service
public class ModerationService {

    private final ModerationModel moderationModel;

    public ModerationService(ModerationModel moderationModel) {
        this.moderationModel = moderationModel;
    }

    public Moderation moderate(String content) {
        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException("Content to moderate must not be blank");
        }

        ModerationResponse response = moderationModel.call(
            new ModerationPrompt(content)
        );

        if (response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new ModerationServiceException(
                "Provider returned no moderation result");
        }

        Moderation moderation = response.getResult().getOutput();
        if (moderation.getResults().isEmpty()) {
            throw new ModerationServiceException(
                "Provider returned a moderation response with no result");
        }

        return moderation;
    }
}
```

`ModerationServiceException` is an application-defined exception. In production code, distinguish provider errors, timeouts, quota errors, and empty responses so the policy layer can handle each appropriately.

## 4. Reading Flags, Categories, and Scores

Example of reading an OpenAI result:

```java
import org.springframework.ai.moderation.Categories;
import org.springframework.ai.moderation.CategoryScores;
import org.springframework.ai.moderation.Moderation;
import org.springframework.ai.moderation.ModerationResult;

Moderation moderation = moderationService.moderate(content);

for (ModerationResult result : moderation.getResults()) {
    boolean flagged = result.isFlagged();
    Categories categories = result.getCategories();
    CategoryScores scores = result.getCategoryScores();

    Boolean violence = categories == null
        ? null : categories.isViolence();
    Double violenceScore = scores == null
        ? null : scores.getViolence();

    log.info(
        "Moderation id={}, model={}, flagged={}, violence={}, violenceScore={}",
        moderation.getId(),
        moderation.getModel(),
        flagged,
        violence,
        violenceScore
    );
}
```

This snippet preserves `null` when categories or scores are not provided. Do not convert missing data into `false` or `0`, as the provider may not support that category. An omitted value is different from concluding that the content is safe.

### 4.1. How `flagged` and Category Scores Differ

| Field | Meaning | Usage |
|---|---|---|
| `isFlagged()` | Provider indicates the content likely violates one or more categories | Use as an initial screening signal |
| `getCategories()` | Boolean flags per category | Identify which content types require review |
| `getCategoryScores()` | Scores per category, typically between 0 and 1 | Analyze signal strength and route for review per calibrated policy |

Scores represent classifier confidence for a category, not a legal conclusion or judgment of user intent. There is no single numeric threshold suitable for every category, language, model, or product.

### 4.2. Provider-Dependent Categories

Spring AI normalizes several category names, yet each provider only populates the categories it supports. For example, Mistral can also return `law`, `financial`, and `pii`; OpenAI has categories such as `sexual`, `hate`, `harassment`, `self-harm`, and `violence` along with detailed variants.

When switching providers, check the support matrix and category mapping. Do not treat `false` on a category unsupported by the provider as proof that the category was evaluated and found clean.

## 5. Identifying False Positives

A false positive occurs when content is flagged even though, under product policy and context, the content is permitted. Examples include:

- A news article quoting a threat to report or refute it.
- Educational content describing violence for historical analysis or prevention.
- A user reporting harassment and having to quote the harassing text itself.
- An article condemning hate speech while repeating a prohibited phrase.
- Slang, regional idioms, sarcasm, or polysemous words being misinterpreted.
- Health-support content mentioning self-harm in a help-seeking context.

A classifier may detect keywords or risk signals in the text without fully understanding the speaker's role, quoting intent, referenced subject, or counter-speech context.

### 5.1. Do Not Treat `flagged` as an Automatic Verdict in Every Case

A practical workflow can divide results into three zones:

| Decision zone | Signals | Suggested action |
|---|---|---|
| Clearly permitted | No relevant categories and no other signals | Allow per policy |
| Needs review | Flag or score falls in an uncertain range; context may change meaning | Hold in review state and require human moderator evaluation |
| High risk, clear | Category and evidence match strict blocking rules | Block or restrict per policy, record audit |

These zones are an application policy design, not a default classification mode in Spring AI. Establish thresholds using real evaluation data, decision impact, and content types.

### 5.2. Include Sufficient Context in the Review Workflow

When investigating a false positive, reviewers need to see the relevant content and necessary context:

- Original content or the minimum excerpt needed to understand the decision.
- Position of the content within the conversation or document.
- Speaker role and declared purpose, if available.
- Flagged category, score, model name, and classification timestamp.
- Policy version used to make the decision.

Do not edit the original content in a way that erases moderation signals. If a context summary is needed, store the summary separately while maintaining an access-controlled reference to the original data.

### 5.3. Calibrating Scores with Data

If the product uses scores for routing, build an evaluation dataset of human-labeled examples per category. Measure:

- **False positive rate:** proportion of legitimate content flagged.
- **False negative rate:** proportion of violating content missed.
- **Precision:** among flagged cases, how many truly require action.
- **Recall:** among cases requiring action, how many were detected.

Choose a balance point based on risk. For a severe-impact category, the system may accept more reviews to reduce false negatives. For categories where false positives heavily harm user participation, design accessible review and appeal paths.

Do not copy a single score threshold across categories or providers. When the moderation model updates, re-run the evaluation set and recalibrate policy if score distributions shift.

Providers may update underlying models without changing an alias such as `omni-moderation-latest`. Therefore, custom policies built on `category_scores` must be re-evaluated periodically; store model IDs, execution timestamps, and policy versions to compare periods.

## 6. Appeal Workflow

An appeal is a business workflow with states, evidence, handlers, and outcomes. It must be independent from the initial automated classification.

```mermaid
flowchart TD
    A[Moderation flags content] --> B[Notify decision and reference code]
    B --> C{User submits appeal?}
    C -- No --> D[Keep decision per policy]
    C -- Yes --> E[Create appeal case]
    E --> F[Gather context and moderation evidence]
    F --> G[Moderator queue]
    G --> H{Review outcome}
    H -->|Keep decision| I[UPHELD]
    H -->|Reverse decision| J[OVERTURNED]
    H -->|More data needed| K[NEEDS_INFORMATION]
    I --> L[Notify and record audit]
    J --> M[Restore content/permissions as appropriate]
    K --> N[Request only necessary additional details]
    M --> L
    N --> G
```

### 6.1. Appeal Statuses

A simple status enum:

```java
public enum AppealStatus {
    SUBMITTED,
    IN_REVIEW,
    NEEDS_INFORMATION,
    UPHELD,
    OVERTURNED,
    CLOSED
}
```

Meanings:

- `SUBMITTED`: request received and reference code created.
- `IN_REVIEW`: currently being evaluated by an authorized person.
- `NEEDS_INFORMATION`: additional relevant details needed before deciding.
- `UPHELD`: original moderation decision maintained.
- `OVERTURNED`: original decision reversed due to misidentification or policy misapplication.
- `CLOSED`: appeal completed and user notified.

The `OVERTURNED` status should trigger corresponding remediation actions, such as restoring a post, lifting account restrictions, or updating violation records. Reverse decisions only within the scope the reviewer is authorized to handle.

### 6.2. Storing Appeal Records

A case should keep the fields needed to reconstruct the decision:

| Field | Purpose |
|---|---|
| `appealId` | Unique identifier of the appeal |
| `contentId` or reference | Link to the moderated content |
| `moderationId` | ID from the moderation response if provided by the provider |
| `model` and `provider` | Identify the classifier that ran |
| `category` and score | Reason the content was flagged |
| `policyVersion` | Version of the rule set applied |
| `submittedAt`, `reviewedAt` | Track turnaround times |
| `reviewerId` and `reviewReason` | Accountability and decision rationale |
| `status` and `resolution` | Final outcome and follow-up action |

Store original content only when necessary for review and with a valid retention basis. You can use a content ID, hash, or masked excerpt to minimize duplicated sensitive data. Enforce access control on cases and log every read/edit.

### 6.3. Fair Review Guidelines

Reviewers need consistent guidelines:

1. Read the context, not just flagged keywords.
2. Check the category against the applied policy version.
3. Distinguish quoted, reporting, counter-speech, and promotional content.
4. Do not speculate about user intent without supporting evidence.
5. Record specific reasons when upholding or overturning a decision.
6. Escalate if content falls into a high-risk group or exceeds reviewer authority.

Do not let the same reviewer automatically bulk-approve appeals for decisions they themselves issued if the product requires separation of duties. High-impact decisions may require a second review or a higher-tier escalation process.

### 6.4. Notifying Users

Notifications should explain:

- Which content or action is being restricted.
- A comprehensible reason group without exposing internal rules that could be gamed.
- How to submit an appeal and what information to provide.
- A reference code for tracking.
- Status and expected turnaround window per product commitments.
- Final outcome and how to request next steps, if applicable.

Avoid wording that accuses the user of malicious intent when the system only has classifier signals. Also avoid asking users to submit additional sensitive data unrelated to the review.

## 7. When the Moderation Service Is Unavailable

The moderation service may fail to return results due to timeouts, DNS/TLS failures, HTTP 429, HTTP 5xx, invalid API keys, exhausted quotas, or provider maintenance. This is an operational state, not a classification result.

The application must distinguish:

| Error | Interpretation | Handling approach |
|---|---|---|
| Timeout / connection loss | Unknown how far the provider processed the request | Bounded retries with backoff; use idempotency or request ID if supported |
| HTTP 429 | Rate limited | Honor `Retry-After`, reduce concurrency, and queue jobs |
| HTTP 5xx | Temporary provider failure | Circuit breaker and bounded retries |
| HTTP 401/403 | Invalid API key or permissions | Report configuration error and alert operations; do not retry indefinitely |
| Quota exhausted | Cannot continue calling under current limits | Wait for reset window or handle per quota policy |
| Empty/invalid response | Response received but lacks usable moderation results | Flag integration error, save trace, and transition to pending state |

### 7.1. Fail-open and Fail-closed

When the moderation service is down, the system must decide whether content may proceed.

- **Fail-closed:** do not publish content until moderation succeeds or a human reviews it. Appropriate for high-risk actions or high-impact public content.
- **Fail-open:** continue processing without moderation results. Consider only for low-risk tasks with bounded scope and compensating controls.
- **Pending/quarantine:** accept content but hold it in an isolated state, neither displaying it publicly nor executing sensitive actions yet. This is often a useful middle ground.

There is no single right option for every product. Define policy based on content type and the consequences if violating content slips through. For example, a private draft can be saved in a pending state; a public post or action affecting others should wait for successful moderation.

Never translate a moderation error into `flagged = false`. When no result is available, explicitly represent `UNAVAILABLE` or `PENDING` so downstream layers do not mistake it for approved.

### 7.2. Domain Statuses When No Result Is Available

You can define dedicated statuses:

```java
public enum ModerationStatus {
    APPROVED,
    REJECTED,
    REVIEW_REQUIRED,
    PENDING,
    UNAVAILABLE
}
```

`UNAVAILABLE` represents a service error; `PENDING` represents content awaiting processing; `REVIEW_REQUIRED` represents a result needing human evaluation. These three statuses have distinct meanings and should not be collapsed into a single boolean flag.

## 8. Retries, Circuit Breakers, and Queues

A fault-tolerant policy should include:

- Timeouts tuned to the moderation provider's latency.
- Bounded retries for transient errors, with exponential backoff and jitter.
- Respecting `Retry-After` headers when returned by the provider.
- Not retrying authentication errors, parameter errors, or policy refusals as if they were network glitches.
- A circuit breaker to stop calling a consistently failing provider and avoid amplifying load.
- Bulkheads or concurrency limits so moderation does not exhaust application threads/connections.
- Queues for pending jobs and bounded reprocessing mechanisms.
- Idempotency or keys by content/version so retries do not create duplicate cases or decisions.

Example background processing flow:

1. API receives content and creates `contentId`/`moderationJobId`.
2. Saves content in `PENDING` state.
3. Worker calls `ModerationModel`.
4. If a result arrives, applies policy and updates to `APPROVED`, `REJECTED`, or `REVIEW_REQUIRED`.
5. If the provider is unavailable, keeps `PENDING`/`UNAVAILABLE` and schedules a retry.
6. If the retry budget is exceeded, routes to an operational review queue or triggers an alert.

Do not hold user HTTP requests open during long retry cycles. For background tasks, return a job ID and provide a status-check endpoint.

## 9. Provider Fallback Is Not a Way to Bypass Refusals

A backup provider may be considered when the primary provider experiences an outage, but two cases must be separated:

- **Primary provider is unavailable:** you may call a pre-evaluated, pre-approved backup provider if data is permitted to be sent to that provider.
- **Primary provider rejected the content:** do not automatically resend the same content to another provider merely to find a less strict model.

Fallback must preserve the same policy goals, verify category coverage, validate quality on your product's languages/data, confirm data processing permissions, and respect retention limits. Record which provider made the decision for auditing.

If two providers return conflicting results, do not simply pick the outcome most favorable to publishing. Route disagreements to `REVIEW_REQUIRED`, especially for high-impact decisions.

## 10. SafeGuardAdvisor Does Not Replace ModerationModel

Spring AI includes `SafeGuardAdvisor`, a simple advisor that blocks a model call if the prompt contains one of the configured sensitive words. It is useful as a fast keyword-list block layer, but it is not a semantic classifier and does not replace a complete moderation workflow.

Example advisor configuration:

```java
import java.util.List;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.SafeGuardAdvisor;

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SafeGuardAdvisor.builder()
        .sensitiveWords(List.of("example-blocked-term"))
        .failureResponse("The request requires review under the content policy.")
        .build())
    .build();
```

Simple word-matching mechanisms can falsely block when the word appears in quotes, educational content, or reports. This checker performs basic string matching and does not fully handle homoglyphs, fullwidth characters, or zero-width characters; it can also miss workarounds and paraphrased content. Use `SafeGuardAdvisor` as a clearly scoped supplementary layer; do not treat it as a replacement for a moderation model, manual review, or business policies.

## 11. Data Protection and Auditing

Content sent to moderation may contain personal information, health data, financial data, or private communications. Before calling a provider:

- Determine which data is permitted to leave the boundary and which providers are authorized to process it.
- Minimize data; send only the portion requiring classification.
- Never send secrets, tokens, authentication credentials, or unrelated data.
- Use TLS and manage API keys through a secret manager or environment variables.
- Restrict access to flagged content and appeal records.
- Set retention periods for content, scores, logs, and evidence.
- Mask or hash identifying information in logs whenever possible.

An audit record should indicate who or which system made the decision, which model/provider was used, which policy version applied, the classification result, the subsequent action, and who reviewed it. You do not need to store full content in every log; use a reference ID pointing to an access-controlled data store.

## 12. Testing False Positives and Outages

Moderation testing must evaluate both classification quality and the correctness of application workflows.

### 12.1. Evaluation Dataset

Create a set of examples labeled by domain specialists, covering:

- Clear violations.
- Legitimate content quoting sensitive terms.
- Educational, journalistic, counter-speech, and crisis-support content.
- Regional language, slang, misspellings, and multiple languages.
- Short context-poor content and long multi-paragraph content.
- Different categories and examples belonging to no category.

Measure false positives/false negatives per category and language group. Do not look only at overall accuracy, because safe samples typically vastly outnumber violating samples.

### 12.2. Unit Tests for Policy

Mock `ModerationModel` to verify:

- `flagged = false` leads to the permitted policy decision.
- Flags in an uncertain zone produce `REVIEW_REQUIRED`.
- High-risk categories apply configured rules accurately.
- Missing categories or scores are not treated as safe.
- Provider errors produce `UNAVAILABLE`/`PENDING`, not `APPROVED`.
- An `OVERTURNED` appeal triggers appropriate restoration actions.
- An `UPHELD` appeal maintains restrictions and sends notification.

### 12.3. Integration and Resilience Tests

In a dedicated test environment, simulate:

- Timeouts and connection resets.
- HTTP 429 with `Retry-After`.
- Sustained HTTP 5xx responses to test the circuit breaker.
- Invalid API keys and exhausted quotas.
- Responses missing generations or category scores.
- Primary provider outage with backup provider active.
- Two providers disagreeing on the same content.
- Multiple retries with the same `moderationJobId` do not create duplicate decisions/cases.

Do not rely on a fixed set of model responses as the sole baseline. Moderation models can be updated; store version/model IDs, policy versions, and evaluation datasets to compare over time.

## 13. Operational Observability

Monitor the following metrics by provider, model, category, language, and policy version:

| Metric | Purpose |
|---|---|
| Flagged rate | Detect shifts in content distribution or classifier behavior |
| Appeal rate | Track how often users contest decisions |
| Appeal overturned rate | Estimate false positives among reviewed cases |
| Appeal turnaround time | Assess review queue health |
| Timeout/429/5xx | Monitor provider availability |
| Retries and circuit breaker opens | Detect incidents or misconfigured load settings |
| Category score distribution | Detect drift and policy recalibration needs |
| Inter-provider disagreement | Identify categories/models with inconsistent outputs |

The overturned appeal rate does not fully represent system-wide false positives, because not every user appeals and appealed cases may not be representative. Combine random sample audits with appeal reviews.

Do not use user content, emails, or high-cardinality IDs as metric labels. Log using controlled reference IDs and avoid putting sensitive data into traces.

## 14. Common Pitfalls

| Symptom | Cause | Remediation |
|---|---|---|
| Quoted content gets blocked | Classifier lacks speaker context and intent | Route case to review, supply context to reviewers, and re-evaluate policy |
| All flagged content gets blocked | Using `isFlagged()` as the final verdict | Build a decision layer with ALLOW/BLOCK/REVIEW by category and risk level |
| Score of 0 treated as safe | Provider does not support that category or omits scores | Distinguish missing values from evaluated results |
| Moderation times out yet content is still published | Service error mapped to `flagged = false` | Use `UNAVAILABLE`/`PENDING` and an explicit fail-open/fail-closed policy |
| Retries create duplicate appeals/jobs | Missing idempotency or keying by content version | Use stable job IDs and conditional status updates |
| Backup provider allows previously rejected content | Fallback used to bypass policy | Fall back only during outages under the same approved policy; never after a refusal |
| Old score thresholds cause many false positives | Model/category distribution drifted | Re-run the evaluation set and recalibrate per category |
| Appeals handled inconsistently | Missing rubric, auditing, or clear permissions | Standardize review reasons, reviewer permissions, and escalation workflows |

## 15. Knowledge Self-Check

1. Distinguish false positives, moderation service outages, and appeals.
2. What roles do `ModerationModel`, `ModerationPrompt`, and `ModerationResponse` play?
3. Why should `isFlagged()` not always be the final blocking decision?
4. How do `Categories` and `CategoryScores` help with review?
5. Why is there no single universal score threshold across all providers and categories?
6. When the moderation service times out, why must the request not be treated as safe?
7. When should you choose fail-closed, fail-open, or pending/quarantine?
8. Which fields should an appeal store so decisions can be audited?
9. Why should rejected content not be resent to another provider merely to seek an allowed result?
10. How does `SafeGuardAdvisor` differ from `ModerationModel`?
11. What are the limitations of using the overturned appeal rate as a false-positive metric?

## Conclusion

A reliable moderation system must separate classification results from business decisions. Spring AI's `ModerationModel` supplies flags, categories, and scores; the application uses those signals to enforce policy, route uncertain cases to human review, and run an audited appeal workflow. When the provider is unavailable, maintain `UNAVAILABLE` or `PENDING` states, apply risk-based fail-open/fail-closed rules, and use bounded retries. Do not treat outages as safe results, do not treat flags as verdicts on intent, and do not use fallback providers to bypass refusals. Evaluate false positives using labeled data, track appeal outcomes, and recalibrate policies when models change.

## References

- [Spring AI 2.1.0 – Moderation Models](https://docs.spring.io/spring-ai/reference/api/moderation.html)
- [Spring AI 2.1.0 – OpenAI Moderation](https://docs.spring.io/spring-ai/reference/api/moderation/openai-moderation.html)
- [Spring AI – Mistral AI Moderation](https://docs.spring.io/spring-ai/reference/api/moderation/mistral-ai-moderation.html)
- [Spring AI 2.1.0 – ModerationModel API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/moderation/ModerationModel.html)
- [Spring AI 2.1.0 – ModerationResponse API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/moderation/ModerationResponse.html)
- [Spring AI 2.1.0 – ModerationResult API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/moderation/ModerationResult.html)
- [Spring AI 2.1.0 – Advisors API / SafeGuardAdvisor](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [OpenAI – Moderation Guide](https://developers.openai.com/api/docs/guides/moderation)
