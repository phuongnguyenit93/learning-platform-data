# Production Quality: Canary Rollouts and Parallel Comparisons with Controlled Scope

## 1. Why Do You Need Controlled Rollouts?

A change to a prompt, model, retriever, or tool can improve benchmark scores yet still fail against live production traffic. Benchmarks rarely capture the full task mix, long conversations, fresh documents, concurrent load, provider quotas, and real tool behaviors.

Pushing changes to all users immediately maximizes the blast radius if the candidate has defects. Conversely, offline evaluation alone cannot show how the candidate behaves under load—with real latency, cost, provider limits, and live data.

**Canary rollouts** and **parallel comparisons** let you observe a candidate within a bounded scope, guarded by metric guardrails, with the ability to pause or roll back before expanding.

In this lesson, distinguish three techniques:

- **Canary:** the candidate receives a fraction of live traffic and serves responses to assigned users. Its primary goal is rollout safety.
- **Shadow/parallel run:** the candidate receives copied inputs or replayed traffic, but its responses are never returned to users. Its goal is observing behavior and comparing outputs under identical conditions.
- **A/B experiment:** users or interactions are randomly assigned to control vs. treatment to estimate the causal impact on outcomes. Its goal is testing product or quality hypotheses.

These techniques can be combined. A new model may be shadowed first, then canary-rolled to 1–5%, and finally evaluated in a statistically powered A/B experiment once eligible. Exact percentages and stages must reflect your system's traffic, risk, and capacity.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; it also tracks metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish canary rollouts, shadow runs, and randomized A/B experiments.
- Choose the assignment unit: user, conversation, session, or interaction.
- Assign variants deterministically and log assignment, exposure, and fallbacks clearly.
- Route requests across multiple `ChatModel`/`ChatClient` beans in Spring AI.
- Design traffic ramps, pauses, promotions, and rollback guardrails.
- Run shadow evaluations without duplicating tool side effects or polluting session memory.
- Specify hypotheses, primary metrics, guardrails, sample sizes, and experiment durations.
- Detect sample ratio mismatch, contamination, and selection bias.
- Evaluate quality alongside latency, availability, token usage, and cost per arm.
- Link experiment assignments to metrics, traces, evaluation samples, and the release ledger.

## 2. Distinguishing Canary, Shadow, and A/B

All three methods compare control vs. candidate, yet they answer different questions.

| Method | Candidate Receives Traffic? | Candidate Response Sent to User? | Primary Question |
| --- | --- | --- | --- |
| Canary | Yes, a slice of live traffic | Yes | Is the candidate safe enough to expand? |
| Shadow/parallel | Receives input copies or replays | No | How will the candidate behave on equivalent traffic? |
| A/B experiment | Yes, via random assignment | Yes, per assigned variant | Does the candidate improve outcomes over control? |

### 2.1. Canary Controls the Blast Radius

A canary typically starts with a small fraction of traffic. After each step, the system inspects health, latency, error rate, quality signals, and cost. If guardrails pass, increase traffic; otherwise, pause or roll back.

Canaries can be scoped by user, tenant, region, route, or weighted traffic. If you need causal comparison, randomize assignment and record exposure; a rollout by region or time only shows correlation and is easily confounded by cohort differences and seasonality.

### 2.2. Shadow Runs the Candidate Without Changing User Experience

Shadowing sends the same input to both candidate and control, while only control serves the user-facing response. The candidate output goes to an evidence store or evaluator for comparison.

Shadowing is useful when:

- The candidate is not yet trusted enough to serve users.
- You need to measure latency, token usage, or provider behavior on live traffic.
- You want to find task families where the candidate struggles.
- You need to compare outputs on identical inputs and context snapshots.
- You want to vet a candidate before opening a canary.

Shadowing is not automatically an A/B test because users never experience the candidate and generate no behavioral outcomes from it.

### 2.3. A/B Experiments Test Causal Impact

A/B testing randomly assigns experimental units to control or treatment, then compares primary outcomes and guardrails across both groups.

For example: hypothesis that prompt `P2` increases relevance pass rate by at least 2 percentage points without raising p95 latency by more than 10% or cost/request by more than 5%.

An A/B test requires:

- Pre-specified hypothesis and estimand.
- Assignment unit and randomization method.
- A single primary metric or published metric hierarchy.
- Guardrail metrics.
- Minimum detectable effect (MDE).
- Sample size and statistical power.
- Experiment duration and stopping rules.
- Identical rubric/evaluator versions across arms.
- Exposure and fallback logging.

## 3. Deciding Which Approach to Use

~~~mermaid
flowchart TD
    CHANGE["Candidate prompt / model / retriever / tool"] --> OFFLINE["Offline evaluation and regression suite"]
    OFFLINE --> PASS{"Offline guardrails pass?"}
    PASS -->|No| FIX["Fix candidate and rerun"]
    PASS -->|Yes| SHADOW["Shadow / parallel run"]
    SHADOW --> SHADOWOK{"Operational and quality signals acceptable?"}
    SHADOWOK -->|No| FIX
    SHADOWOK -->|Yes| CANARY["Small canary cohort"]
    CANARY --> SAFE{"Canary guardrails pass?"}
    SAFE -->|No| ROLLBACK["Abort / rollback"]
    SAFE -->|Yes| RAMP["Increase traffic in stages"]
    RAMP --> AB["Controlled A/B or full promotion"]
    AB --> DECIDE{"Experiment decision"}
    DECIDE -->|Benefit and guardrails pass| PROMOTE["Promote candidate"]
    DECIDE -->|Regression / inconclusive| HOLD["Hold, extend or revert"]
~~~

Not every change needs every stage. A minor copy tweak may use a simple canary; major model upgrades, prompts with tool instructions, or retriever/index changes require thorough offline, shadow, and canary checks.

| Change Type | Priority Stages | Reason |
| --- | --- | --- |
| Prompt template | Offline replay, shadow, canary | Can alter response style, refusals, and tool selection |
| Model/provider revision | Shadow, canary, A/B | Latency, cost, quality, and serving behavior may differ |
| Retriever/index/corpus | Retrieval replay, shadow, canary | Evidence selection may shift |
| Tool schema/implementation | Contract tests, sandbox, canary | Can affect permissions and side effects |
| Application runtime/dependency | Deployment canary | Can introduce bugs outside the AI layer |
| Feature flag/policy | Cohort rollout and audit | Must verify the exact targeted group |

## 4. Separating Application Rollouts from Model/Prompt Experiments

An application can deploy new code while keeping the old model, or a single build can route across two models. Changing application build, prompt, model, and tool schemas simultaneously makes isolating quality changes very difficult.

Track two independent axes:

1. **Deployment version:** application build, dependencies, container image, infrastructure config.
2. **AI pipeline version:** prompt, model/provider, generation parameters, retriever/index, tool registry, and policy.

| Deployment | AI Pipeline | Meaning |
| --- | --- | --- |
| Build A | Pipeline 1 | Current control |
| Build B | Pipeline 1 | Tests runtime changes |
| Build A | Pipeline 2 | Tests AI config changes |
| Build B | Pipeline 2 | Combined candidate |

When changes must ship together, treat the combination as a single candidate release and evaluate it as one unit. Keep a manifest recording which build and pipeline each interaction used.

## 5. Choosing the Assignment Unit

The assignment unit is the entity assigned to control or candidate. Choosing the wrong unit can cause a user to see fluctuating behavior or make experiment samples dependent on one another.

| Unit | When Appropriate | Risk |
| --- | --- | --- |
| User/account | Experience must stay consistent across conversations | Multiple people sharing one account |
| Conversation/session | Memory and context depend on chat history | One user may see both arms in different sessions |
| Interaction/request | Independent requests with no history dependency | A conversation may flip variants mid-thread |
| Tenant/organization | Policies or business data shared at tenant level | Few tenants yield low statistical power |
| Region/cluster | Testing deployment or infrastructure | Cohorts differ and confound comparisons |

### 5.1. Keeping Assignment Stable

If model or prompt switches between turns inside the same conversation, memory produced by control can be consumed by candidate or vice versa, causing cross-contamination.

For conversational assistants, assign by conversation or account and keep assignment sticky until the conversation ends. If users have multiple conversations requiring a consistent experience, assign by account.

Store assignments in a server-side store or compute them deterministically from a stable pseudonymous unit ID. Never re-roll a fresh random number on every request.

### 5.2. Anonymous Users and Identity Merging

For anonymous traffic, you can use a first-party session identifier with a TTL. When a user logs in and identities merge, define clear rules:

- Keep the active variant for the current session.
- Assign by account for new conversations.
- Record an identity-merge event.
- Never switch assignments mid-conversation.

Never put emails, phone numbers, or raw user IDs into metric labels.

### 5.3. Stratification

If task family or language strongly influences quality, stratify before randomizing. For example, run independent assignments within RAG/direct chat or `vi`/`en` groups so both arms maintain similar cohort mixes.

Do not split into so many strata that groups become tiny. Stratify only on pre-specified dimensions with adequate volume.

## 6. Deterministic Variant Assignment via Hashing

A straightforward technique hashes the experiment ID and a pseudonymous unit ID into a bucket from 0 to 9,999. For a 50/50 split, buckets 0–4,999 map to control and 5,000–9,999 map to candidate.

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;

public final class VariantAssigner {

    public enum Variant {
        CONTROL, CANDIDATE
    }

    public record Assignment(
            String experimentId,
            String assignmentUnitRef,
            int bucket,
            Variant variant,
            String allocationVersion) {
    }

    private final byte[] secretKey;

    public VariantAssigner(byte[] secretKey) {
        this.secretKey = secretKey.clone();
    }

    public Assignment assign(
            String experimentId,
            String pseudonymousUnitId,
            int candidatePercent,
            String allocationVersion) {

        if (candidatePercent < 0 || candidatePercent > 100) {
            throw new IllegalArgumentException("Invalid candidate percentage");
        }

        String key = experimentId + ":" + pseudonymousUnitId;
        int bucket = stableBucket(key);

        Variant variant = bucket < candidatePercent * 100
                ? Variant.CANDIDATE
                : Variant.CONTROL;

        return new Assignment(
                experimentId,
                pseudonymousUnitId,
                bucket,
                variant,
                allocationVersion);
    }

    private int stableBucket(String value) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                    value.getBytes(StandardCharsets.UTF_8));

            return new BigInteger(1, digest)
                    .mod(BigInteger.valueOf(10_000))
                    .intValueExact();
        }
        catch (Exception ex) {
            throw new IllegalStateException(
                    "Cannot compute experiment bucket", ex);
        }
    }
}
~~~

This is an illustrative implementation. The secret key must be managed by a secret manager and versioned; never log the key. `assignmentUnitRef` should be an opaque/pseudonymous reference. If auditing or key rotation is needed, persist assignment records durably rather than recomputing solely from a new key.

### 6.1. Adjusting the Candidate Percentage

In the example above, `candidatePercent = 5` assigns 5% of buckets to candidate. Increasing to 10% adds new buckets while keeping existing assignments stable for the same experiment ID, unit ID, and key version. Changing the key, allocation algorithm, or experiment ID, however, can reshuffle assignments.

Never change `allocationVersion` mid-experiment without creating a new event/version. Once an A/B test starts, do not arbitrarily alter arm ratios because it breaks randomization and statistical interpretation.

### 6.2. Persisting Assignments

An assignment record should include:

~~~json
{
  "experimentId": "prompt-quality-2026-11",
  "assignmentUnitRef": "unit-opaque-72",
  "variant": "CANDIDATE",
  "bucket": 7214,
  "allocationVersion": "allocation-v2",
  "assignedAt": "2026-11-27T12:00:00Z",
  "expiresAt": "2026-12-27T12:00:00Z"
}
~~~

This record is an example. Never store raw account identifiers or PII when an opaque reference suffices. The assignment store needs a unique constraint on `experiment + unit` to prevent races and duplicates.

## 7. Assignment, Exposure, and Effective Treatment

Assigning a variant does not guarantee the candidate actually ran. Requests can be served from cache, rejected before the model call, or fall back to control when the candidate provider times out.

Distinguish:

- **Assigned:** unit was allocated to a variant.
- **Eligible:** interaction meets the experiment's scope criteria.
- **Exposed:** candidate/control actually received the experimental request.
- **Completed:** model operation finished with a response or status.
- **Fallback:** request was rerouted to a different variant than assigned.
- **Evaluated:** interaction received evaluator or human review outcomes.

~~~mermaid
flowchart LR
    A["Assignment"] --> E["Eligible request"]
    E --> X["Exposure event"]
    X --> C{"Model call"}
    C -->|Assigned model| DONE["Completed"]
    C -->|Fallback| FB["Fallback event"]
    DONE --> EV["Evaluation"]
    FB --> EV
~~~

Record events with experiment ID, variant, assignment version, actual provider/model, exposure timestamp, and outcome status.

### 7.1. Intention-to-Treat vs. Actual Exposure

In A/B analysis, primary analysis usually keeps units in their originally assigned arm (intention-to-treat). If the candidate fails and falls back to control, the interaction still belongs to the treatment assignment. Dropping fallback requests from treatment introduces selection bias because fallbacks often happen on harder requests or during instability.

Also report actual exposure and fallback rates to understand treatment compliance. Per-protocol analysis is useful as a secondary check, never as a replacement for ITT.

### 7.2. Do Not Use Assignment Events as the Denominator for Every Metric

For instance, model latency is computed over actually started model calls; user task success may be computed over eligible assigned units; evaluator pass rate is computed over labeled cases. Every metric requires a clearly defined denominator.

## 8. Routing Across Multiple `ChatModel`/`ChatClient` Beans in Spring AI

Spring AI builds `ChatClient` instances from `ChatModel` beans. An application can define multiple `ChatClient` beans bound to different models, then select the client based on assignment.

### 8.1. Declaring Two `ChatClient` Beans

~~~java
@Configuration
public class ChatClientConfiguration {

    @Bean
    @Qualifier("controlChatClient")
    ChatClient controlChatClient(
            @Qualifier("controlChatModel") ChatModel controlModel) {
        return ChatClient.builder(controlModel).build();
    }

    @Bean
    @Qualifier("candidateChatClient")
    ChatClient candidateChatClient(
            @Qualifier("candidateChatModel") ChatModel candidateModel) {
        return ChatClient.builder(candidateModel).build();
    }
}
~~~

Bean names `controlChatModel` and `candidateChatModel` are illustrative; declare matching provider/model configurations in your application. When targeting two deployments on the same provider, configure two separate `ChatModel` beans or a gateway router with versioned routes.

### 8.2. Selecting the Client by Assignment

~~~java
@Service
public class ExperimentChatService {

    private final ChatClient controlClient;
    private final ChatClient candidateClient;
    private final AssignmentService assignments;
    private final ExposureRecorder exposures;

    public ExperimentChatService(
            @Qualifier("controlChatClient") ChatClient controlClient,
            @Qualifier("candidateChatClient") ChatClient candidateClient,
            AssignmentService assignments,
            ExposureRecorder exposures) {
        this.controlClient = controlClient;
        this.candidateClient = candidateClient;
        this.assignments = assignments;
        this.exposures = exposures;
    }

    public String answer(AssistantRequest request) {
        Assignment assignment = assignments.assign(
                request.experimentId(),
                request.assignmentUnitRef());

        ChatClient selected = assignment.variant()
                == Variant.CANDIDATE
                ? candidateClient
                : controlClient;

        exposures.recordStarted(
                request.interactionId(),
                assignment);

        try {
            String answer = selected.prompt()
                    .system(request.systemPrompt())
                    .user(request.userText())
                    .call()
                    .content();

            exposures.recordCompleted(
                    request.interactionId(),
                    assignment);
            return answer;
        }
        catch (RuntimeException ex) {
            exposures.recordFailed(
                    request.interactionId(),
                    assignment,
                    ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
~~~

This is an illustrative skeleton. `AssistantRequest` supplies `experimentId` and `assignmentUnitRef` constructed per unit policy. `AssignmentService` wraps experiment configuration (`candidatePercent`, `allocationVersion`, and secret-key version), invokes `VariantAssigner`, persists assignments under a unique `experiment + unit` key, and verifies eligibility. `ExposureRecorder` should emit events via a transactional outbox or durable store; never let telemetry write failures alter model call results outside defined policy.

### 8.3. Controlled Fallback

If the candidate model errors, falling back to control preserves availability, provided you:

- Record `assignedVariant = CANDIDATE`.
- Record `actualVariant/model = CONTROL`.
- Record `fallbackReason` and retry count.
- Never log the candidate as having served successfully.
- Monitor fallback rate as a guardrail.
- Never rewrite the initial assignment in A/B analysis.

For canaries, a high fallback rate signals candidate instability. For A/B tests, fallbacks reduce treatment compliance and must be reported.

## 9. Designing a Canary Traffic Ramp

Canaries should progress through traffic steps with observation windows. An illustrative schedule:

| Stage | Candidate Traffic | Gate Before Advancing |
| --- | ---: | --- |
| Internal/synthetic | 0% user traffic | Smoke tests and contract checks pass |
| Canary 1 | 1% | Zero critical errors; minimum exposure met |
| Canary 2 | 5% | Availability, latency, cost, and quality within guardrails |
| Canary 3 | 10–25% | No regression across key task families |
| Canary 4 | 50% | System stable across appropriate peak/off-peak windows |
| Full rollout | 100% | Owner sign-off and rollback path ready |

Percentages are illustrative, not defaults. On low traffic, 1% may yield too few samples; for high-risk tools or policies, 1% may still be too broad. You can start with an internal tenant or allowlist.

### 9.1. Pausing Between Steps

Never advance traffic solely because a timer elapsed. Promote only when:

- Sufficient valid exposures have accrued.
- The metric window is complete.
- Zero guardrails are breached.
- Quality labels are sufficiently mature or reliable proxies confirm health.
- No unresolved incidents exist.
- The responsible owner has reviewed results.

On low volume, extend observation windows. Even on high volume, ensure enough elapsed time to cover traffic cycles and relevant delayed outcomes.

### 9.2. Automated Metric Analysis

A progressive delivery controller can query Prometheus or provider metrics and automatically pause/abort via an `AnalysisRun`. Argo Rollouts supports canary steps, weighted traffic, pauses, and analysis; the controller aborts rollouts when analysis fails. That is the infrastructure layer; the Spring AI application must still export appropriate quality metrics and experiment metadata.

## 10. Guardrails: Deciding to Continue, Pause, or Roll Back

Never rely on a single quality score. Guardrails must span both operational health and product quality.

| Dimension | Suggested Metrics | Example Guardrail |
| --- | --- | --- |
| Availability | Model call success, HTTP 5xx, timeouts | Must not exceed error budget |
| Latency | p95/p99, TTFT, stream duration | Must not regress past approved threshold |
| Cost | Cost/request, tokens/request | Must not exceed budget |
| Relevance | Human-calibrated relevance pass | Must not drop beyond non-inferiority margin |
| Factuality | Fact-check defect rate | Must not increase critical unsupported claims |
| RAG | Empty retrieval, recall@K, citation coverage | Must not degrade evidence quality |
| Tools | Tool success, invalid arguments, side-effect errors | Must not increase execution errors |
| Safety | Refusal correctness, policy violations | Zero critical safety regressions |
| User outcome | Task completion, corrections, complaints | No degradation by cohort |

### 10.1. Guardrails Must Be Pre-Defined

Every guardrail must specify:

- Metric name and unit.
- Population/denominator.
- Cohort and dimension.
- Aggregation window.
- Minimum sample count.
- Threshold or non-inferiority margin.
- Owner and breach action.
- Handling of missing or late data.

For example: candidate relevance pass rate is no more than 1 percentage point below control within a defined confidence interval. Thresholds must reflect your baseline and product risk, never copied blindly from generic defaults.

### 10.2. Immediate Stops vs. Statistical Stops

Certain conditions require stopping immediately without waiting for sample size:

- Data leaks or cross-tenant exposure.
- Wrong or unauthorized tool side effects.
- Critical safety/policy violations.
- Candidate leaking confidential data.
- Provider/model outage breaking serving capability.

Softer metrics like relevance pass rate often require sufficient samples and confidence intervals. Do not roll back over a handful of bad cases before understanding variance, unless those cases match a pre-defined critical category.

### 10.3. Non-Inferiority vs. Improvement

A canary may only need to show that the candidate does not degrade quality beyond an acceptable margin. An A/B experiment may test whether the candidate improves a primary metric.

Set margins before running:

- Non-inferiority: candidate is no worse than control by more than margin Δ.
- Superiority: candidate outperforms control in the specified direction.
- Equivalence: difference lies within ±Δ when aiming to prove two variants equivalent.

Never pick margins after inspecting results.

## 11. Safe Shadow/Parallel Runs

Shadow runs are particularly valuable for AI because the same input can yield different outputs across models/prompts. However, a shadow candidate can execute tools or mutate memory if misconfigured.

### 11.1. Never Execute Side Effects Twice

For tools with side effects—creating orders, sending emails, payments, deleting records, or updating profiles:

- Disable tool execution in the shadow candidate; observe only the proposed tool call.
- Or replace the tool with a stub/mock returning fixtures.
- Or run against a sandbox with isolated datasets and credentials.
- Never issue real write commands solely to compare outputs.
- Never let a shadow candidate call write APIs under production user identities.

If the goal is comparing tool selection, evaluate tool names and redacted arguments on the proposal without executing. If testing implementation behavior, use a sandbox or contract tests.

### 11.2. Isolate Session Memory

Never let the shadow candidate write to live user memory. Use a separate session namespace or a read-only memory adapter. If the candidate needs history, pass an immutable snapshot captured at interaction time.

When using Spring AI session advisors, every `ChatClient` call traverses the advisor chain to read/write session state. Configure shadow pipelines explicitly so shadow execution never mutates production sessions.

### 11.3. Data Protection and Cost

Shadowing duplicates model calls, token usage, and evidence records. Enforce:

- Sampling rate and cost budget.
- Dedicated rate limits for the shadow provider.
- Redaction and tenant isolation.
- Retention limits for candidate outputs.
- Async queues so user-path latency stays unaffected.
- Circuit breakers when the shadow service overloads.
- Default suppression of raw prompt/completion export in metrics/traces.

### 11.4. Shadow Comparison

Store control and candidate outputs linked to the same interaction snapshot:

~~~json
{
  "comparisonId": "cmp-01JABC",
  "interactionRef": "interaction-opaque",
  "control": {
    "modelRevision": "model-a",
    "responseRef": "response-control"
  },
  "candidate": {
    "modelRevision": "model-b",
    "responseRef": "response-candidate",
    "executionMode": "SHADOW_NO_TOOLS"
  },
  "evaluatorVersion": "judge-v4",
  "rubricVersion": "quality-v7",
  "comparisonStatus": "READY"
}
~~~

Never compare solely by exact string equality. Evaluate relevance, groundedness, completeness, formatting, tool proposals, latency, tokens, and cost. For response pairs, blind pairwise human review with randomized A/B ordering can be used.

## 12. Designing an A/B Experiment for Prompts/Models

### 12.1. Writing Hypotheses and Estimands

A strong hypothesis names the change, population, outcome, and expected magnitude.

Example:

"Among conversations in the `RAG_QA` task family during the experiment window, candidate model B increases relevance pass rate over model A by at least 2 percentage points while keeping fact-check defect rate non-increasing and p95 latency within guardrail."

The estimand must specify the unit: per assigned conversation, per eligible interaction, or per completed model call. Pick the unit matching your product question.

### 12.2. Choosing a Primary Metric

The primary metric should align with the core objective:

- Relevance pass rate via a human-calibrated evaluator.
- Task completion rate.
- Factuality defect rate.
- Correct tool execution rate.
- User correction rate, if clearly defined.

Avoid selecting multiple primary metrics and reporting only the favorable one. Remaining metrics serve as secondary metrics or guardrails.

### 12.3. Setting Independent Guardrails

An A/B test may raise relevance while increasing latency, cost, or tool errors. Guardrails must be defined upfront and allowed to block promotion even if the primary metric improves.

### 12.4. Randomizing at the Right Unit

- Assign by conversation when memory/state depends on history.
- Assign by user/account when consistency across sessions matters.
- Assign by tenant when configuration or business data is shared tenant-wide.
- Avoid assigning per token or per model call inside a tool loop.

Maintain a single assignment throughout the entire interaction. Never run initial generation on control and tool continuation on candidate.

## 13. Sample Size and Statistical Power

An A/B outcome is meaningless just because the candidate beat control over a few dozen cases. Calculate sample size from baseline rate, MDE, significance level, and statistical power.

For two equal-sized arms with binary outcomes under normal approximation, an approximate formula is:

\[
n_{\text{per arm}} \approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2\bar p(1-\bar p)}
{\delta^2}
\]

Where:

- `α` is the two-sided false-positive rate.
- `1−β` is statistical power.
- \(\bar p\) is the expected mean rate across both arms.
- `δ` is the minimum absolute difference to detect.
- `n` is the number of independent units per arm.

Example: 90% baseline, aiming to detect a lift to 92%, `α = 0.05`, `power = 0.80`. With \(\bar p \approx 0.91\), `δ = 0.02`, and z-values roughly 1.96 and 0.84, roughly 3,200 independent units per arm are needed under this approximation.

This is only an initial estimate. Use power analysis matching your actual outcome distribution, allocation ratio, clustering, and multiple comparisons. For rare defects, use exact methods or track defect counts across larger samples.

### 13.1. Cluster Assignment and Repeated Interactions

If you randomize by user while each user runs multiple conversations, outcomes correlate within the same user. Effective sample size is smaller than the raw interaction count.

An approximate design effect for cluster sampling is:

\[
DE = 1 + (m-1)\rho
\]

Where `m` is average observations per cluster and `ρ` is the intraclass correlation. Increase sample size accordingly or use cluster-robust/hierarchical analysis.

If you randomize by conversation while a user holds conversations in both arms, users may experience cross-arm contamination via learning or behavioral change. Choose the assignment unit matching the mechanism of the treatment.

### 13.2. Waiting for Label Maturity

Evaluator or human reviews can arrive late. Never conclude the candidate wins merely because its cases were scored earlier than control. Compare at matching maturity horizons and display label coverage per arm.

## 14. Sample Ratio Mismatch and Randomization Checks

If an experiment was designed 50/50 yet observes 70/30, investigate before interpreting any quality metrics.

Sample Ratio Mismatch (SRM) can arise from:

- Assignment bugs or unstable hashing.
- One arm failing early before exposure logging.
- Caching or routing bypassing assignment.
- Inconsistent user/session identity.
- Different eligibility filters between arms.
- Variant-specific event ingestion drops.
- Candidate timeouts preventing exposure events from being recorded.

Use a chi-square goodness-of-fit test comparing observed assignment counts against expected allocation. For a 50/50 two-arm split, expected count per arm is `N/2`. Check against the assigned population, not solely completed calls.

If SRM breaches your check threshold, halt analysis and find the cause. Never adjust counts or drop skewed segments to make ratios look balanced.

## 15. Sequential Monitoring and Stopping Rules

Continuously peeking at p-values every few minutes and stopping the moment `p < 0.05` inflates the real false-positive rate well above the nominal level. Plan upfront:

- Fixed horizon: lock sample size and conclude once reached.
- Group sequential: predefine interim analysis checkpoints and alpha spending.
- Bayesian monitoring: specify priors, decision thresholds, and stopping rules.
- Guardrail stop: halt immediately on critical harm, independent of primary significance.

Never stop early just because the candidate looks good unless using a pre-planned sequential method. Never keep a harmful candidate running solely to hit a target sample size.

## 16. Analyzing Results on the Right Population

Reports should include:

- Assigned counts per arm.
- Eligible counts and exposed counts.
- Completed calls and fallback counts.
- Evaluator/human label coverage.
- Primary outcome and confidence interval.
- Guardrail metrics.
- Cohort breakdown by task family, language, and RAG/tool usage.
- Cost, latency, and token usage.
- Missingness, late labels, and SRM status.
- Experiment version and analysis code/version.

### 16.1. Intention-to-Treat as the Primary Analysis

Keep units in their assigned variant even when the candidate falls back. Also report actual model exposure to show compliance. Never strip failed interactions from the treatment arm, as that artificially inflates candidate metrics.

### 16.2. Do Not Pool Different Task Mixes

If the candidate received harder RAG queries, raw overall relevance might appear lower even when the candidate wins within every cohort. Compare within strata and, if needed, standardize against a pre-specified baseline traffic mix.

### 16.3. Multiple Comparisons

Testing many prompt variants, models, and metrics increases the odds of finding a "significant" result purely by chance. Pick a primary metric, limit primary hypotheses, or apply appropriate corrections/experimental designs. Never cherry-pick subgroups post hoc.

### 16.4. Evaluate with the Exact Same Evaluator

When using an LLM judge, the exact same evaluator model, prompt, rubric, and decoding configuration must evaluate both arms. Blind candidate/control identity where appropriate. Maintain random human audits to spot judge bias or evaluator drift.

## 17. Metrics and Telemetry by Variant

The metrics below are application-defined examples, not default Spring AI metrics:

| Metric | Meaning |
| --- | --- |
| ai_experiment_assignments_total | Units assigned per variant |
| ai_experiment_exposures_total | Interactions actually exposed to variant |
| ai_experiment_fallback_total | Interactions that fell back from assigned variant |
| ai_experiment_model_calls_total | Model calls by actual provider/model |
| ai_experiment_quality_evaluated_total | Cases with evaluation results |
| ai_experiment_relevance_pass_total | Relevance pass outcomes |
| ai_experiment_factcheck_fail_total | Fact-check failures |
| ai_experiment_task_success_total | Task success outcomes |
| ai_experiment_latency_seconds | Latency by operation/variant |
| ai_experiment_cost_estimated_total | Estimated cost by variant |
| ai_experiment_tool_failures_total | Tool execution failures |
| ai_experiment_label_coverage | Label maturity/coverage per arm |

Use low-cardinality, controlled labels such as active experiment name, variant, provider, model family, task family, and operation. Never use `interactionId`, `traceId`, user ID, prompts, raw responses, or tool arguments as metric labels. Granular exposure and outcome details belong in the event/analytics store.

### 17.1. Assignment Ratio

~~~promql
sum by (experiment, variant) (
  increase(ai_experiment_assignments_total[1h])
)
~~~

Compare observed counts against expected allocation. This checks assignment flow, though it does not replace an SRM test over the proper population and time window.

### 17.2. Fallback Rate

~~~promql
sum by (experiment, variant) (
  rate(ai_experiment_fallback_total[15m])
)
/
sum by (experiment, variant) (
  rate(ai_experiment_exposures_total[15m])
)
~~~

Keep denominators consistent. If fallback is recorded before exposure, use an eligible/attempted routing denominator instead.

### 17.3. Relevance Pass Rate

~~~promql
sum by (experiment, variant) (
  rate(ai_experiment_relevance_pass_total[1h])
)
/
sum by (experiment, variant) (
  rate(ai_experiment_quality_evaluated_total[1h])
)
~~~

This is a raw evaluated-sample ratio. When sample inclusion probabilities or label maturities differ, compute weighted analysis in the analytics layer rather than treating this query as a population estimate.

### 17.4. Cost per Exposure

~~~promql
sum by (experiment, variant) (
  rate(ai_experiment_cost_estimated_total[1h])
)
/
sum by (experiment, variant) (
  rate(ai_experiment_exposures_total[1h])
)
~~~

Verify that cost estimates accurately cover generation, retries, embeddings, reranking, and shadow calls within scope. When cost metrics emit across multiple operations, avoid double-counting.

## 18. Correlating Experiments with Spring AI Observations and Traces

Spring AI provides `ChatClient`/`ChatModel` observations and supports metrics/traces for related operations. The application layer must enrich them with experiment metadata to slice by variant.

Record:

- Experiment ID and variant.
- Assignment version and exposure status.
- Prompt/model/retriever/tool versions.
- Requested and actual provider/model.
- Fallback reason.
- Task family and language from a bounded taxonomy.
- Latency, usage, and operation outcome.

OpenTelemetry spans capture parent/child relationships, attributes, events, links, and status. Use traces to investigate individual interactions; use aggregate metrics to compare arms. Never put unique IDs or raw prompts into metric labels.

### 18.1. Async Evaluation and Trace Linkage

When evaluation workers run after the response:

- Store the interaction/exposure reference inside the event.
- Propagate trace context if the work continues the same trace.
- Or start a new trace and add a trace link to the originating span/context.
- Record evaluator version and rubric version.
- Never assume worker spans always stay in the same trace if a queue introduces an execution boundary.

### 18.2. Do Not Let Observability Contaminate the Experiment

If the candidate enables heavier logging than control, the candidate may exhibit higher latency/cost purely from telemetry overhead. Keep instrumentation identical across arms. Enable debug payloads only in narrow scopes with appropriate access controls and retention.

## 19. Feature Flags and Experiment Governance

An experiment registry should track:

- Experiment ID, owner, and status.
- Hypothesis and target population.
- Control/candidate configuration references.
- Assignment unit and allocation.
- Start/end timestamps.
- Primary metric and guardrails.
- MDE, power, sample size, and stopping rules.
- Eligibility/exclusion criteria.
- Rubric/evaluator versions.
- Rollback plan and decision log.

Each request should evaluate feature flags once at the proper boundary and persist the assignment for the entire conversation. Never call a flag service mid-tool-loop and switch variants in the middle of an execution.

### 19.1. Do Not Mutate Treatments Mid-Flight

If you need to change a candidate prompt or model while an experiment is running, create a new candidate version or a new experiment. Never overwrite the old variant's configuration; otherwise exposures sharing the same variant label will actually receive different treatments.

### 19.2. Kill Switch

Provide a kill switch to halt the candidate immediately upon critical failure. A kill switch must:

- Route new requests back to stable.
- Preserve existing assignment history untouched.
- Record an abort event and reason.
- Retain candidate logs/evidence needed for investigation per retention policy.
- Handle in-flight requests and session state cleanly.
- Restore stable capacity rapidly.

## 20. Rollback and Promotion

A canary pipeline should maintain explicit states:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Shadow: Offline checks pass
    Shadow --> Canary: Shadow guardrails pass
    Canary --> Paused: Step completed
    Paused --> Canary: Promote traffic step
    Paused --> Aborted: Guardrail violated
    Canary --> Promoted: All steps pass
    Promoted --> [*]
    Aborted --> RolledBack: Stable route restored
    RolledBack --> [*]
~~~

Rollback checks:

- Traffic routes back to stable.
- Stable replicas/model quotas hold sufficient capacity.
- Candidate receives zero new traffic.
- Conversation assignments do not scramble session state.
- Already-initiated tool side effects are handled idempotently.
- Queues and async evaluations preserve provenance.
- Metrics continue distinguishing the aborted candidate.
- Incidents and decision logs are saved.

Never delete candidate artifacts immediately after rollback; keep version references for replay and regression tests.

## 21. Common Implementation Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Randomizing every request | Variant flips within one conversation | Sticky assignment by user/session |
| Logging assignment without exposure | Assumes candidate ran when no model call occurred | Separate assignment, exposure, and completion |
| Unrecorded fallbacks | Candidate failures stay hidden | Log assigned and actual variants separately |
| Analyzing only completed requests | Drops treatment failures | Intention-to-treat on assigned units |
| Shadow running real tools | Duplicate side effects | Disable/mock/sandbox tools |
| Shadow writing live memory | Contaminates user sessions | Isolated memory namespace or read-only snapshot |
| Unequal telemetry between arms | Unfair latency/cost comparison | Identical instrumentation |
| Ignoring SRM | Invalid experiment conclusions | Check assignment counts before outcomes |
| Peeking continuously at p-values | Inflated false positives | Predefine stopping rules |
| Changing evaluator between arms | Quality scores incomparable | Identical evaluator/rubric versions |
| Differing task mixes | Aggregate suffers Simpson's paradox | Stratify and standardize |
| Insufficient label maturity | Time-skewed comparisons | Wait for matching maturity horizons |
| Testing many variants without correction | False discoveries | Pre-register primary hypotheses |
| Lacking stable reserve capacity | Slow rollback | Maintain rollback capacity |

## 22. End-to-End Implementation Workflow

1. Select the candidate change and define its impact scope.
2. Run offline evaluations, regression suites, and tool contract tests.
3. Choose canary, shadow, or A/B based on the question being answered.
4. Pick an assignment unit suited to memory and user experience.
5. Write the hypothesis, primary metric, guardrails, and stopping rules.
6. Compute sample size/MDE and define label maturity.
7. Create an experiment/rollout registry with immutable configuration references.
8. Implement sticky assignment and persist assignment versions.
9. Record eligible, exposure, actual model, fallback, and completion events.
10. Route control/candidate via separate `ChatClient`/`ChatModel` instances.
11. Shadow the candidate in sandbox/read-only mode when needed.
12. Canary in stages, pausing to verify guardrails.
13. Run a randomized A/B experiment when causal estimates are required.
14. Monitor SRM, label coverage, quality, latency, cost, and tool errors.
15. Analyze ITT and pre-registered cohort subgroups.
16. Promote or roll back per policy.
17. Preserve evidence, the release ledger, and decision logs.
18. Add confirmed defects to the evaluation dataset and regression suite.

## 23. Production Testing Checklist

| Scenario | Expected Verification |
| --- | --- |
| Same user/conversation sends multiple requests | Variant stays constant per assignment unit |
| Assignment key rotation | Old assignment records remain preserved and resolvable |
| Candidate traffic ramps from 5% to 10% | Existing cohorts stay unchanged under same allocation scheme |
| Candidate provider times out | Fallback logged with both assigned and actual variants |
| Request served from cache before model call | Assignment recorded without faking exposure |
| Tool loop with multiple model calls | Same variant across the entire interaction |
| Shadow candidate receives copied traffic | Candidate response never returned to user |
| Shadow tool has side effects | Tool disabled/mocked/sandboxed |
| Shadow memory | Production session remains untouched |
| Control/candidate instrumentation | Equal telemetry overhead |
| 50/50 A/B split | Assignment counts show no significant SRM |
| Assignment vs. exposure differ | Dashboard shows them separately |
| Candidate failure falls back | ITT retains treatment assignment |
| Delayed labels | Compared at matching maturity horizons |
| Judge model changed | Never mix evaluator versions inside primary metric |
| Insufficient sample size | Do not promote solely on noisy score fluctuations |
| Critical safety/tool incident | Kill switch halts candidate immediately |
| Rollback | Stable routes and capacity engage cleanly |
| Experiment ends | Assignments, exposures, decisions, and evidence archived |

## 24. Hands-On Exercises

### Exercise 1. Prompt Version Canary

Create a control prompt and a candidate prompt. Route 1% of traffic to candidate while monitoring relevance, latency, cost, and fallbacks. Simulate a candidate failure and verify rollback.

### Exercise 2. Shadow Model Comparison

Send identical input snapshots to two `ChatClient` instances. Prevent candidate responses from reaching users. Compare outputs using identical evaluators/rubrics and save comparison records.

### Exercise 3. Sticky Assignment

Implement `VariantAssigner` using HMAC. Send multiple requests within a conversation and verify variant stability. Rotate keys and verify old assignment records remain unaltered.

### Exercise 4. Tool-Safe Shadowing

Create a side-effecting tool. Run the candidate in shadow mode using tool stubs and fixture results. Verify zero write commands reach production systems.

### Exercise 5. A/B Sample Size

Assume a 90% baseline relevance, 2 percentage-point MDE, `alpha = 0.05`, and 80% power. Calculate approximate sample size per arm, then adjust for user-level assignment with repeated interactions.

### Exercise 6. SRM Investigation

Simulate a 50/50 expected split yielding 60/40 observed counts. Apply a chi-square goodness-of-fit test and investigate assignment, exposure logging, fallbacks, and event drops.

### Exercise 7. ITT and Fallbacks

Simulate a candidate with a 5% timeout rate falling back to control. Compute outcomes by assigned arm vs. actual exposure; explain why dropping fallbacks from treatment introduces bias.

### Exercise 8. Sequential Stopping

Write stopping rules before starting an experiment. Distinguish immediate critical stops, fixed-horizon analysis, and group-sequential interim analyses.

### Exercise 9. Canary Dashboard

Build a dashboard segmented by experiment/variant displaying assignments, exposures, fallbacks, quality, p95 latency, token usage, cost, and tool failures. Show sample counts and label coverage.

## 25. Summary

Canaries and parallel comparisons bring AI changes to production under tight control:

- Canaries limit blast radius and ramp traffic across guardrail-gated stages.
- Shadow/parallel runs observe candidates without serving responses to users, requiring protection against tool side effects and session memory writes.
- A/B experiments randomize units to estimate causal impact, requiring hypotheses, sample sizes, power, and stopping rules.
- Assignment units must match conversation state; assignments must remain sticky.
- Record assignment, exposure, actual model, fallback, and completion separately.
- Intention-to-treat is the primary analysis when treatments experience fallbacks or non-compliance.
- Spring AI supports creating multiple `ChatClient` beans from `ChatModel`; the application layer owns routing and experiment assignment.
- Guardrails must cover availability, latency, cost, relevance, fact checking, RAG, tool correctness, and safety.
- Check SRM, label maturity, task mix, evaluator versions, and multiple comparisons.
- Traces investigate single executions; aggregate metrics drive rollout decisions.
- Rollbacks require stable reserve capacity, kill switches, session consistency, and decision logs.

The goal is turning any prompt, model, or pipeline change into a structured rollout backed by hypotheses, assignments, exposures, guardrails, and clear evidence. When candidates are tested within proper bounds and can be halted safely, teams learn from live traffic while protecting users.

## References

- [Spring AI 2.1.0 Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): building `ChatClient` from `ChatModel`, using multiple chat models, and advisor chains.
- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observations, metrics, and traces for AI operations.
- [Argo Rollouts — Canary Deployment Strategy](https://argo-rollouts.readthedocs.io/en/stable/features/canary/): weighted traffic, rollout steps, pauses, analysis, and abort.
- [Argo Rollouts — Analysis and Progressive Delivery](https://argo-rollouts.readthedocs.io/en/latest/features/analysis/): `AnalysisRuns`, experiments, and controlling promotion/abort.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, parent relationships, attributes, events, links, and status.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context across services and processes.
