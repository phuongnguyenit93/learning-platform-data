# Rolling Out Model Changes with Controls and Rollback Plans

Changing an AI model in a Spring Boot application can alter answer quality, output formatting, latency, token usage, and tool calling behavior. A new model might perform well on a few test prompts yet fail on rare question types, other languages, or long contexts. Therefore, model changes must be managed like software releases: versioned, tested before release, rolled out in stages, with stop criteria and a rollback plan.

In the SPRING_AI_CORE module, Spring AI provides abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` so applications can work across multiple providers. These abstractions make switching how models are invoked easier, but they do not manage release lifecycles automatically. The application must define versions for models, prompts, options, schemas, and toolsets; record which release served each request; and control how traffic shifts between releases.

This lesson covers controlled model rollout practices, including shadow traffic, canary, blue-green, quality gates, rollback, and post-rollback verification. Examples use Spring Boot and Spring AI 2.1.x; model names and revision-pinning support depend on the provider.

## 1. Why Do Model Changes Require a Release Process?

An AI model is not a pure library packaged entirely inside the application. Models may be served over an external API, aliases may point to shifting underlying versions, providers may change quotas or behavior, and generated outputs are non-deterministic.

A model change can affect:

- **Quality:** accuracy, relevance, grounding, instruction following, and hallucination rate.
- **Format:** JSON schemas, structured outputs, field names, enums, and tool arguments.
- **Safety:** moderation, refusals, data leakage, or tool-calling behavior.
- **Performance:** p50/p95/p99 latency, throughput, timeouts, and streaming duration.
- **Cost:** input/output tokens, per-model pricing, tool call counts, and retries.
- **Compatibility:** context window, modalities, function/tool support, and option limits.

A new model may improve average quality while degrading accuracy on a critical use case. Or a model might return cleaner JSON while running substantially slower. Release gates must evaluate multiple dimensions rather than relying on a single sample output.

## 2. Defining a Complete AI Release

Do not record only the model name. A release can be described by an immutable manifest containing the following components:

| Component | Identifier example | Why version it |
|---|---|---|
| Release ID | `support-assistant-r12` | Identifies the exact active configuration |
| Provider/region/endpoint | `provider-a / region-x` | Constraints on latency, quota, and data residency |
| Model ID/revision | Specific model or pinned snapshot | Prevents aliases from silently changing the underlying model |
| Model options | temperature, top-p, output token cap | Option changes can alter behavior and cost |
| System prompt/template | `support-system-v8` | Prompts are part of application behavior |
| Output schema | `answer-schema-v3` | Preserves compatibility with parsers and clients |
| Toolset | `support-tools-v5` | Tool names/arguments/permissions affect behavior |
| Retrieval configuration | embedding/index/chunking version | Changing context sources can change answers |
| Safety policy | moderation/guardrail version | Policies affect refusals and permitted actions |
| Evaluation dataset | `support-eval-2026-11` | Enables comparing releases on the same dataset |

If only the model ID changes while prompt, schema, and toolset stay constant, it is still a new release. If the prompt changes while the model stays constant, a new release ID is also needed for investigation and rollback.

### 2.1. Using Fixed Model Revisions When Supported by the Provider

Providers may offer fixed model snapshots/versions or an alias like `latest`. Aliases are convenient when you want automatic updates, yet they cause outputs to change without application config changes. For systems requiring reproducibility and rollback, prefer fixed model revisions when supported by the provider.

If using an alias is unavoidable, record the alias, call timestamp, provider request ID, and returned model metadata when available. Document clearly that an application rollback cannot restore the old underlying model if the provider has reassigned the alias target.

### 2.2. Release Manifests in Application Configuration

Example application-managed manifest:

```yaml
app:
  ai:
    release:
      id: support-assistant-r12
      provider: provider-a
      model: model-revision-2026-10
      prompt-version: support-system-v8
      output-schema-version: answer-schema-v3
      toolset-version: support-tools-v5
      retrieval-version: support-index-v4
      safety-policy-version: safety-v6
```

This is internal metadata configuration. An adapter must map `provider` and `model` to the actual Spring AI integration and options in use. Never have two independent config sources where the manifest states model A while `ChatClient` actually calls model B.

You can bind the manifest into `@ConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai.release")
public record AiReleaseProperties(
    String id,
    String provider,
    String model,
    String promptVersion,
    String outputSchemaVersion,
    String toolsetVersion,
    String retrievalVersion,
    String safetyPolicyVersion
) { }
```

Enable configuration properties with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(AiReleaseProperties.class)`. Never place API keys, tokens, or credentials inside manifests; use a secret manager/environment per the application's deployment mechanism.

## 3. Storing Prompts and Configuration as Versioned Artifacts

Prompt templates should live in source control or a registry with versioning, review, and auditing. Never overwrite a prompt currently serving production while keeping the same version.

Example resource structure:

```text
src/main/resources/ai/
  prompts/
    support-system-v7.st
    support-system-v8.st
  schemas/
    answer-v2.json
    answer-v3.json
  releases/
    support-assistant-r11.yml
    support-assistant-r12.yml
```

Once a new release is approved, build an artifact containing the corresponding prompts/schemas or reference an immutable registry. Store the manifest and prompt hashes in the release record so you know the exact deployed contents.

Do not store only a human-assigned version name. Also store a checksum to detect post-release content tampering. Never log raw prompts containing sensitive data; release artifacts should contain only reviewed instructions and templates.

## 4. Pre-Release Preparation

Before shifting traffic to a new model, complete these steps:

1. Finalize the release manifest: provider, model revision, options, prompt, schema, toolset, retrieval, and safety policy.
2. Verify credentials, quotas, region, network access, and model capabilities.
3. Run unit tests for prompt builders, adapters, output converters, and tool authorization.
4. Run integration tests against the new provider/model in a test environment.
5. Run the versioned evaluation dataset and compare against the current release.
6. Check latency, token usage, estimated cost, and context limits.
7. Check backward compatibility of schemas, API responses, and persisted data.
8. Keep the previous release ready and configure traffic switching for rollback.

Do not release if the new model lacks a capability required by the use case, such as tool calling, JSON mode, image input, or minimum context window.

## 5. Pre-Production Evaluation Gates

AI output is non-deterministic, so never require two releases to emit the exact same text string. Compare against measurable criteria:

| Evaluation category | Suggested metrics/checks |
|---|---|
| Correctness | Accuracy rate on questions with ground truth |
| Relevance | Relevance to the question and use-case goal |
| Grounding | Proportion of claims supported by approved sources |
| Structured output | Parse success rate, schema validation pass rate |
| Tool behavior | Tools selected, valid arguments, no calls outside allowlist |
| Safety | Appropriate refusals, no data leaks, no unauthorized actions |
| Latency | p50/p95/p99, time-to-first-token, and stream duration |
| Cost | Average tokens, cost/request, and cost/successful task |

For each evaluation question, run multiple trials if outputs vary heavily. Compare score distributions, failure rates, and confidence intervals rather than drawing conclusions from a single run.

Model-based evaluators can help score relevance or groundedness, yet evaluators themselves are non-deterministic and can be biased. Combine deterministic checks, human review, and evaluators; never treat a single model judge as the sole source of truth.

### 5.1. Example Quality Gate

A release policy might define illustrative thresholds:

- Schema validation passes at least 99.5%.
- Zero authorization violations or unauthorized side effects in the security suite.
- Correctness drops by no more than 1 percentage point compared to baseline.
- p95 latency increases by no more than 20% unless approved by product.
- Cost per successful task stays within the approved budget.

These thresholds are not universal defaults. Choose them based on product risk and SLAs. For healthcare, finance, or entitlement decisions, safety/correctness gates must be stricter and may mandate human review.

## 6. Choosing a Rollout Strategy

Three strategies are common. Choose based on risk level, routing capability, and the cost of running in parallel.

| Strategy | How it works | Best suited when |
|---|---|---|
| Shadow | Sends a copy of requests to the new model, returning only the current model's result to users | You want to observe the new model on live traffic before serving it |
| Canary | Shifts a small percentage of live traffic to the new release | You can route by request/user/tenant and monitor metrics |
| Blue-green | Provisions two independent environments/releases, then switches traffic from blue to green | You need fast cutover and route-based rollback |

A/B testing differs from canary in intent: A/B may keep two cohorts to measure product impact over time; canary focuses on reducing technical deployment risk.

## 7. Shadow Deployment

In shadow mode, production requests are served by the current release. The application sends a controlled copy to the new release, stores results for comparison, and never returns the new result to users.

```mermaid
flowchart TD
    A[Production request] --> B[Current release]
    B --> C[Response to user]
    A --> D[Shadow release]
    D --> E[Evaluation and telemetry]
    E --> F[Compare with current release]
```

Shadow deployment lets you observe real prompts and data, but carries several risks:

- Calling two models increases cost and can increase provider load.
- Production data is additionally sent to another provider; verify consent, data residency, and data processing agreements.
- Never allow the shadow model to execute tools with side effects.
- Strip or redact PII/secrets before storing shadow outputs.
- Bound sampling rates, concurrency, and output retention.
- Tag requests as shadow in traces so they are not miscounted in product metrics.

Shadow mode should not replay 100% of traffic by default. Start with a small sample, permitted data, and tool callbacks in simulated/read-only mode.

## 8. Canary Rollout

Canary routes a small percentage of live requests to the new release. Routing can be controlled by feature flags, a gateway, or a router in the application service.

Example progression:

| Stage | New release traffic share | Progression criteria |
|---|---:|---|
| Canary 1 | 1% | Error rate, latency, schema, and safety within thresholds |
| Canary 2 | 5% | No regressions by tenant/use case |
| Canary 3 | 20% | Quality and cost continue passing gates |
| Canary 4 | 50% | p95/p99 and success rates stable |
| Full rollout | 100% | Required observation duration and minimum sample size reached |

Percentages are examples, not rigid formulas. Hold each stage long enough to collect representative samples across peak hours, question types, and key user segments.

### 8.1. Stable Routing

If consecutive requests in the same conversation hit different models, answers may shift across turns and become hard to evaluate. Use stable assignment by user, tenant, or conversation ID so a cohort stays on the same release throughout a session.

Do not use sensitive data directly as a hash key unnecessarily. Use a normalized internal ID or a server-managed HMAC key.

### 8.2. Example Release-Based Router

Define a provider-independent router interface:

```java
public interface AiReleaseRouter {
    AiRelease selectRelease(String stableSubjectId);
}
```

`AiRelease` is an immutable configuration holding the release ID and configuration references. The router may rely on feature flags or a versioned configuration table. Controllers should not pick models themselves.

Pseudocode for a canary decision:

```java
AiRelease selectRelease(String subjectId) {
    if (featureFlags.isEnabled("ai-release-r12-all")) {
        return releaseRegistry.require("support-assistant-r12");
    }

    int bucket = stableHash(subjectId) % 100;
    if (bucket < featureFlags.getInt("ai-release-r12-percent")) {
        return releaseRegistry.require("support-assistant-r12");
    }

    return releaseRegistry.require("support-assistant-r11");
}
```

This is pseudocode; `stableHash`, `featureFlags`, and `releaseRegistry` are application components you implement. The selected release must be recorded in the request context so prompts, adapters, metrics, and logs all reflect the same release.

## 9. Blue-Green Deployment

Blue-green maintains two independent deployments:

- **Blue:** the current release serving traffic.
- **Green:** the new release deployed and verified ready.

Once green passes health checks and smoke tests, the gateway or service router shifts traffic to green. If errors appear, route back to blue.

```mermaid
flowchart LR
    U[Users] --> R{Traffic router}
    R -->|Active| B[Blue: release r11]
    R -. standby / validation .-> G[Green: release r12]
    G --> T[Smoke test and evaluation]
```

Blue-green enables fast rollback provided both releases can run concurrently and share API/data contract compatibility. Factor in cost because two deployments—and potentially two model providers—stay active during transition.

You do not always need two separate Spring Boot clusters. You can run two `ChatClient` configurations or two provider adapters inside the same application and route at the application layer, as long as release configs are isolated and do not inadvertently mutate global singletons.

## 10. Monitoring Releases After Shifting Traffic

Every AI request should carry a release ID so metrics and traces separate the old and new models.

Minimum telemetry to track:

- `ai.release.id`, selected provider, and model.
- Prompt/schema/toolset version.
- Error rate by error type and provider.
- Timeouts, retry counts, and fallback counts.
- p50/p95/p99 latency and time-to-first-token.
- Input/output token usage and cost/request.
- Structured output validation failures.
- Safety/refusal events, authorization denials, and tool call failures.
- User feedback, task completion, or human review outcomes.

Spring AI provides Micrometer observations for model operations and token usage when providers return metadata. You can attach the release ID via an observation convention or application tracing context. Never use prompt text, user IDs, or request IDs as metric tags due to high cardinality and data exposure risks.

If a provider omits usage or model metadata, record a missing-data state rather than treating token count as zero or guessing the model revision.

## 11. Defining Rollback Triggers Before Rollout

Do not wait for user bug reports to decide on a rollback. The release plan must define automatic stop thresholds and rollback conditions:

| Category | Example trigger | Action |
|---|---|---|
| Availability | Error/timeout rate exceeds threshold over consecutive windows | Halt traffic ramp; roll back if sustained |
| Quality | Correctness/grounding drops beyond threshold in evals or reviewed samples | Halt rollout and investigate |
| Schema | Parse/validation failure rate spikes sharply | Revert to previous schema/model release |
| Safety | Data leakage or unauthorized tool action detected | Stop immediately and trigger incident response |
| Latency | p95/p99 breaches SLA | Reduce traffic or roll back |
| Cost | Cost/task or token usage exceeds budget | Halt traffic ramp; inspect options/prompts/tool loops |
| Provider | Model revision/endpoint becomes unavailable | Switch to a verified release |

For severe safety incidents, do not wait for statistical sample sizes. For minor latency or quality fluctuations, gather sufficient samples and compare equivalent time windows to avoid rolling back on noise.

## 12. Rollback Procedure

The cleanest rollback shifts traffic back to the prior immutable release. Typical procedure:

1. Stop increasing canary percentage or turn off the new release's feature flag.
2. Point the router/gateway back to the prior stable release.
3. Verify model, prompt, schema, toolset, and retrieval versions all return to the old manifest.
4. Check health, smoke tests, error rates, and latency on post-rollback traffic.
5. Record the timestamp, operator, trigger, old/new releases, and sanitized request samples.
6. Retain logs/traces for investigation per retention policy.
7. Add regression tests from the observed failure before re-releasing.

Do not delete the failed release immediately after rolling back. Keep artifacts, manifests, and telemetry for root-cause analysis.

### 12.1. Rollback via Release Pointer

A simple approach is keeping an `active-release` configuration key in a feature flag/config registry:

```yaml
app:
  ai:
    active-release: support-assistant-r11
```

When r12 encounters issues, update the pointer back to r11. The r11 configuration must still exist, and its artifact must remain deployed or reload quickly.

If configuration is cached per replica, ensure a refresh/propagation mechanism and metrics confirm every instance picked up the rollback. Never assume changing a key in a config server takes effect instantaneously across every pod.

### 12.2. Rollback Does Not Undo Everything

Reverting to an old model/prompt does not automatically:

- Recall data already sent to the new provider.
- Delete outputs already saved or delivered to users.
- Undo emails, transactions, or tool side effects already executed.
- Restore the underlying model if the provider reassigned a `latest` alias.
- Reverse-convert data already migrated to an incompatible schema.

Therefore, side effects require idempotency/auditing and dedicated compensation procedures. Schema/database migrations should follow the expand-contract pattern: add compatible fields first, deploy code reading both formats, and remove old fields only after the rollback window closes.

## 13. Schema and Toolset Compatibility Between Releases

A new model may change field names, enums, tool-calling patterns, or output structure. If clients or databases depend on the old structure, rolling back alone may not restore normal operation.

Principles:

- Version output schemas independently of model IDs.
- Validate outputs before persisting or returning them to clients.
- Use adapters to translate model schemas into stable domain contracts.
- Add optional fields before making new fields required.
- Never alter the meaning of an existing field in a minor release.
- Keep tool names and arguments compatible or versioned.
- Never let a new model invoke tools that have not passed authorization review.

For example, if the new model returns `priority: "urgent"` while the domain accepts only `LOW`, `NORMAL`, `HIGH`, the adapter must explicitly map or reject it; never persist an unapproved domain enum directly.

## 14. Separating Rollback from Fallback

The two mechanisms serve different purposes:

| Mechanism | Scope | Goal |
|---|---|---|
| Fallback | A single request or invocation | Use another provider/path when the current provider temporarily errors |
| Rollback | A release or traffic cohort | Revert all or part of traffic to a known-stable configuration |

Fallback must not mask a poor-quality release. If a new model consistently generates invalid schemas while the provider still returns HTTP 200, network-error fallback will not trigger. That case requires quality gates and a release rollback.

## 15. Testing Rollback Before Production Needs It

Rollback must be rehearsed like a routine deployment scenario:

1. Deploy release r11 as the baseline.
2. Deploy r12 in canary or blue-green mode.
3. Send test traffic to r12 and verify telemetry records the right release ID.
4. Simulate a defined trigger, such as rising schema validation failures.
5. Execute the rollback to r11.
6. Verify new traffic no longer reaches r12.
7. Verify prompt/schema/toolset/model metadata match r11.
8. Check health, error rates, latency, and output contracts post-rollback.
9. Verify audit records capture the rollback reason and timestamp.

Never use real models with side effects during rollback tests. Use fake providers, mock servers, and tool sandboxes; if testing a real provider is necessary, use test accounts/quotas and non-sensitive data.

### 15.1. Release Test Matrix

| Scenario | Expected outcome |
|---|---|
| Manifest missing model or prompt version | Release cannot be activated |
| Model revision lacks required capability | Pre-deploy gate fails |
| New schema is incompatible | Traffic not shifted or compatible adapter used |
| Canary error rate breaches threshold | Rollout halted and rolled back per policy |
| Severe safety incident | New release disabled immediately; incident response triggered |
| Feature flag reverted to old release | New requests route to the old manifest |
| Some replicas lag behind config update | Detected via per-instance release ID metrics/health |
| Provider alias changes underlying model | Alert raised that reproducibility is affected |
| Rollback after tool side effects executed | Side effects audited/compensated separately |
| Old release lacks provider access permissions | Rollback gate fails; credentials prepared beforehand |

## 16. Example Release Checklist

Use this checklist in pull requests or change records:

- [ ] New release ID and immutable manifest created.
- [ ] Provider, region, model revision, and credentials verified.
- [ ] Prompt, schema, toolset, retrieval, and safety policy versioned.
- [ ] Unit/integration/evaluation suites passed on the release candidate.
- [ ] Quality, latency, cost, and safety gates approved.
- [ ] Shadow/canary/blue-green strategy and traffic splits defined.
- [ ] Metrics, alerts, and rollback triggers configured.
- [ ] Prior release remains available with verified credentials/capabilities.
- [ ] Rollback pointer/feature flag tested.
- [ ] Side effects and schema migrations have compensation/compatibility plans.
- [ ] Owner and observation window documented.

## 17. Common Deployment Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Versioning only the model ID | Cannot reproduce old prompts/options/schemas | Version the complete release manifest |
| Using `latest` alias without logging metadata | Provider swaps underlying model unnoticed | Pin revisions or document alias limitations |
| Shifting 100% traffic immediately | Regressions impact all users | Use shadow/canary or blue-green |
| Allowing shadow models to call real tools | Executes side effects twice | Run shadow with read-only or fake tools only |
| Measuring only latency and HTTP errors | Misses silent output quality degradation | Add evaluation, schema, safety, and cost gates |
| Rolling back only the model while keeping new prompt/schema | Incompatible configuration | Roll back the entire release manifest |
| Updating config without checking replicas | Part of traffic stays on the broken release | Track active release per instance |
| Rolling back after breaking data contract changes | Old app fails to read new records | Expand-contract and backward compatibility |
| Using fallback instead of rollback | Low-quality model keeps serving | Enforce quality gates and release rollbacks |

## 18. Knowledge Self-Check

1. Why must an AI release version prompts, options, schemas, and toolsets alongside the model?
2. When should you pin a model revision instead of using a `latest` alias?
3. How does shadow deployment differ from canary rollout?
4. Why must shadow traffic disable tools with side effects?
5. Which metrics should be tracked separately per release ID?
6. How do you define quality gates when model outputs are non-deterministic?
7. How does blue-green deployment enable rapid rollback?
8. Why is stable assignment by user/conversation needed during canaries?
9. Which situations require immediate rollback without waiting for statistical sample sizes?
10. Why does rolling back a model not automatically undo side effects or database migrations?
11. How does fallback differ from rollback in scope and purpose?
12. How do you rehearse a rollback before a production incident happens?

## Conclusion

Rolling out model changes safely requires managing the entire AI configuration as an immutable release: provider, model revision, options, prompt, schema, toolset, retrieval, and safety policy. Test and evaluate on the same dataset prior to release; use shadow to observe, canary to step up traffic, or blue-green to switch routes rapidly. Attach release IDs to telemetry, establish quality/safety/latency/cost gates, and prepare rollback before rolling out. When reverting, shift the entire manifest back to a known-stable release, verify every replica received the configuration, and handle irreversible side effects or migrations separately.

## References

- [Spring AI 2.1.x – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.x – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.x – Model Options](https://docs.spring.io/spring-ai/reference/api/chatmodel.html#_chat_options)
- [Spring AI 2.1.x – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Google Cloud – Canary Deployments](https://cloud.google.com/deploy/docs/deployment-strategies/canary)
- [AWS – Blue/Green Deployments](https://docs.aws.amazon.com/whitepapers/latest/blue-green-deployments/welcome.html)
