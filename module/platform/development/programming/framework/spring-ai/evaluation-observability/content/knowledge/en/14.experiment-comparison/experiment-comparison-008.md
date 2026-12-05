# Defining Acceptance Criteria and Rationale for Baseline Upgrades

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and RAG or tool-calling tests; simultaneously measure metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.
>
> **Technology context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Thresholds and figures in this lesson are illustrative examples. Implementation teams must substitute approved business requirements, risk appetite, and SLOs.

## 1. A better candidate does not automatically qualify to replace the baseline

Suppose baseline A achieves a 90% fact-check pass rate and candidate B achieves 93%. B looks 3 percentage points better. Yet before replacing the baseline, ask:

- Did both results use identical datasets, eligibility, judge, and scoring policy?
- Does the candidate clear the quality floor without causing critical regressions?
- Is the difference large enough to deliver practical value, and does uncertainty support the conclusion?
- Are latency, error rates, cost, and operational readiness within limits?
- Is the candidate's model/prompt/corpus/tool configuration uniquely identified and reproducible?
- Is there a clear business rationale to change the current reference?
- If deployment runs into trouble, can we roll back cleanly to the exact prior baseline?

**Acceptance** is the decision that a candidate meets the pre-registered evaluation contract. **Baseline upgrade** is the governance decision that the candidate becomes the new reference for subsequent experiments. **Production rollout** is a separate deployment decision requiring operational readiness and a rollout plan.

These three decisions are related yet distinct. A candidate can pass evaluation without becoming the baseline; a new baseline can be accepted while production rollout still requires a canary.

### Learning outcomes

After this lesson, you can:

1. Write an acceptance contract before running experiments.
2. Distinguish superiority, non-inferiority, and equivalence.
3. Define quality floors, minimum meaningful improvements, and guardrails.
4. Assess evidence using estimates, confidence intervals, coverage, and critical reviews.
5. Distinguish candidate accepted, baseline promoted, and production released.
6. Ground baseline upgrade rationale in evidence and business needs.
7. Manage champion/challenger workflows and baseline lineage.
8. Design approval, canary, rollback, and post-release review processes.
9. Build a report yielding PROMOTE, REJECT, HOLD, or INCONCLUSIVE decisions.
10. Model an acceptance policy in Java 21 and JUnit 5.

## 2. Precisely defining what the baseline represents

A baseline is the reference version against which candidates are compared. It is not merely a model name.

A Spring AI baseline should identify at minimum:

| Component | Example identifiers |
|---|---|
| Application | service version, git commit |
| Prompt | prompt ID, revision, content hash |
| Model | provider, model ID, resolved model revision if available |
| Model options | temperature, max tokens, top-p, response format |
| Spring AI | dependency version and provider starter |
| Retrieval | embedding model, vector store, top-k, filters, reranker |
| Corpus | document snapshot, index revision, metadata filters |
| Tools | tool schema, implementation revision, fixture/API version |
| Evaluator | judge model, prompt, rubric, parser revision |
| Dataset | dataset revision, digest, case IDs |
| Policy | eligibility, thresholds, severity, aggregation weights |
| Runtime | Java/JVM, Spring Boot, deployment configuration |

If a provider only exposes a dynamic alias, record the alias and whatever resolved metadata the provider returns. Never claim a pinned model revision if the API does not offer that capability.

### Baseline manifest

~~~yaml
baseline:
  baseline_id: "support-rag-2026-11-01"
  application:
    git_commit: "7d31a4c"
    service_version: "1.8.0"
    java_version: "21"
    spring_boot: "4.2.x"
    spring_ai: "2.1.x"
  generation:
    provider: "provider-x"
    model_id: "model-family"
    resolved_revision: "revision-if-provider-exposes-it"
    prompt_id: "support-answer"
    prompt_revision: "v12"
    options_revision: "chat-options-v3"
  retrieval:
    corpus_revision: "policy-corpus-v8"
    index_revision: "vector-index-v8"
    retriever_revision: "retriever-v4"
  evaluation:
    dataset_revision: "support-eval-v6"
    evaluator_revision: "fact-check-judge-v3"
    rubric_revision: "fact-check-v4"
    policy_revision: "acceptance-v2"
~~~

This is a project-defined schema. Production manifests should be serialized, hashed, and stored alongside run results.

## 3. Writing the acceptance contract before viewing results

An acceptance contract is the set of conditions determining whether a candidate is accepted. Create the contract before running the candidate to avoid moving goalposts after seeing results.

A contract should state:

1. **Scope:** service, workflow, domain, language, and traffic population.
2. **Comparison:** baseline ID, candidate ID, paired/unpaired design.
3. **Primary metric:** the main metric driving the conclusion.
4. **Decision hypothesis:** superiority, non-inferiority, or equivalence.
5. **Practical margin:** minimum improvement or regression of business significance.
6. **Guardrails:** critical failures, per-slice floors, latency, cost, coverage.
7. **Measurement validity:** dataset, judge, telemetry, and completeness.
8. **Sample/stopping plan:** N, run blocks, alpha/power when testing hypotheses.
9. **Decision owner:** person/group authorized to approve.
10. **Rollback condition:** criteria to halt rollout or revert to baseline.

### Example contract

~~~yaml
acceptance_contract:
  contract_id: "support-assistant-acceptance-v3"
  scope:
    service: "support-assistant"
    language: "vi"
    workflows: ["policy_rag", "order_lookup"]
  comparison:
    baseline_id: "support-rag-2026-11-01"
    candidate_id: "support-rag-candidate-042"
    design: "paired_case_ids"
  primary_metric:
    id: "fact_check_pass_rate"
    hypothesis: "superiority"
    minimum_meaningful_improvement_pp: 1.0
    confidence_level: 0.95
    confidence_convention: "two_sided_95_ci_for_superiority"
  absolute_requirements:
    minimum_pass_rate: 0.92
    minimum_evaluation_coverage: 0.98
  guardrails:
    maximum_critical_cases: 0
    maximum_slice_regression_pp: 2.0
    maximum_p95_latency_ms: 2000
    maximum_cost_per_eligible_case_usd: 0.025
  stopping:
    mode: "fixed_sample"
    planned_paired_cases: 1200
  approval:
    owner: "ai-quality-owner"
    required_reviewers: ["domain-owner", "service-owner"]
~~~

The numbers above merely illustrate contract structure. N must derive from pilot data, effect size, sampling design, and power; do not copy 1,200 blindly to every experiment.

## 4. Separating three acceptance layers

Evaluate a candidate across three layers:

| Layer | Purpose | Example conditions |
|---|---|---|
| Measurement validity | Ensure the comparison is trustworthy | Same dataset IDs, complete manifest, coverage met |
| Product quality | Ensure outputs meet business requirements | Quality floor, primary metric, slice guardrails |
| Operational readiness | Ensure the system can operate reliably | Latency SLO, error budget, cost budget, rollback |

If measurement validity fails, do not interpret quality deltas as release evidence. If product quality fails, operational efficiency cannot rescue the candidate. If operational readiness fails, the candidate may have strong quality yet not be ready for deployment.

### Decision states

- **PROMOTE:** candidate satisfies the acceptance contract and is proposed as the new baseline.
- **REJECT:** evidence shows a mandatory constraint violation or unacceptable regression.
- **HOLD:** promising results, yet a specific issue must be resolved before re-running.
- **INCONCLUSIVE:** insufficient data to establish superiority or non-inferiority.
- **BLOCKED:** invalid measurement or missing critical data.

Do not use HOLD or INCONCLUSIVE to dodge decisions. Reports must specify the exact condition required to transition out of those states.

## 5. Choosing the right hypothesis: superiority, non-inferiority, or equivalence

Not every upgrade needs the candidate to beat the baseline on every metric.

### Superiority

Used when the goal is proving the candidate improves the primary metric.

Example:
- baseline fact-check pass rate: 90%;
- candidate: 93%;
- delta: +3 pp;
- contract requires at least 1 pp meaningful improvement.

If the 95% CI of the delta is [+1.2, +4.8] pp, its lower bound exceeds 1 pp, so the data supports an improvement exceeding the illustrative MDE.

### Non-inferiority

Used when the candidate delivers another benefit (lower cost, lower latency, provider migration) and the team accepts a small pre-defined quality drop at worst.

Suppose:
- delta = candidate − baseline;
- non-inferiority margin = −1 pp;
- one-sided 95% lower confidence bound of delta is −0.4 pp.

Since the lower bound −0.4 pp exceeds the −1 pp margin, non-inferiority holds under the registered hypothesis and assumptions. This does not prove superiority because the lower bound remains below 0. Using a two-sided 95% CI instead of a one-sided 95% bound makes the check more conservative; the contract must state the convention explicitly.

### Equivalence

Used when proving the difference lies within a two-sided equivalence band, e.g., [−1 pp, +1 pp]. The CI must lie wholly inside that margin under an appropriate equivalence method (typically two one-sided tests / TOST). For TOST at alpha 5%, a two-sided 90% CI is commonly presented; document the registered confidence level and sidedness accurately.

You cannot conclude equivalence merely because a difference test returned p-value > 0.05.

### Hypothesis selection table

| Upgrade goal | Appropriate hypothesis |
|---|---|
| Improve factuality/relevance | Superiority |
| Cut cost without losing too much quality | Non-inferiority |
| Switch to a comparable model provider | Equivalence or non-inferiority depending on goal |
| Cut latency while keeping quality within margin | Non-inferiority |
| Prove candidate outperforms baseline | Superiority |
| Insufficient N or overly wide interval | INCONCLUSIVE |

Margins must be chosen from business consequences, never after viewing the CI.

## 6. Distinguishing statistical significance from practical significance

A tiny difference can be statistically significant with huge N yet fail to justify migration effort. Conversely, a large improvement in a critical group can matter greatly even if intervals remain wide and need further data.

Before running, specify:

- **MDE:** smallest improvement worth investing in.
- **Quality floor:** lowest acceptable absolute quality level.
- **Non-inferiority margin:** maximum acceptable drop when trading for other gains.
- **Operational budget:** latency/cost/error bounds.
- **Risk tolerance:** which failure classes are unacceptable.

Examples:
- +0.2 pp improvement with a very narrow CI, yet +40% cost: likely not worth upgrading;
- +2 pp improvement on hard policy cases with +3% cost within budget: potentially high value;
- average quality rises yet a critical failure appears: reject if policy enforces a veto.

A strong acceptance contract specifies both absolute thresholds and relative deltas. Never let a positive delta mask a baseline or candidate sitting below the quality floor.

## 7. Comparison validity conditions

Before reading metrics, verify:

- baseline and candidate match their registered identities/manifests;
- dataset revision and expected case IDs match;
- duplicate IDs, missing rows, and retries are handled properly;
- metric eligibility and denominators remained unchanged;
- scoring rubric/judge were locked;
- case labels and slice taxonomy match;
- frozen context vs. live retrieval matches the goal;
- usage/latency telemetry meets completeness requirements;
- run timestamps, provider metadata, and runtime settings are preserved.

### When is a comparison invalid?

| Issue | Impact | Action |
|---|---|---|
| Unplanned dataset revision change | Composition confounding | Re-run on common frame or report separately |
| Judge changed between A and B | Measurement drift | Re-score snapshots with the same judge |
| Candidate lacks verdicts on many hard cases | Complete-case bias | BLOCKED, investigate missingness |
| Differing retry policies | Skewed cost/latency/quality | Standardize policy or analyze separately |
| Corpus changed when testing prompts | Confounding | Freeze corpus/context |
| Model alias swapped backend | Identity uncertainty | Log resolved metadata; disclose limitation if unknown |
| Tool fixture/API changed | Altered workflows | Lock fixtures or version tools |

Never "patch" data after viewing results without logging a deviation. If the contract must change, issue a new contract revision and document why.

## 8. Quality gates: mandatory checks before considering promotion

An acceptance policy can include:

### Absolute quality floor

The candidate must meet minimum thresholds on the primary metric and required metrics—for example, fact-check pass rate ≥ 92%.

### Relative comparison

The candidate must:
- beat baseline by at least MDE for superiority;
- or be no worse than the margin for non-inferiority;
- or fall inside equivalence bounds for equivalence.

### Critical veto

Verified critical failures must trigger a dedicated policy. Never let aggregate scores offset:
- unauthorized tool execution;
- data leakage;
- prompt injection causing data disclosure;
- asserting transaction status contradicting tool results;
- high-impact hallucinations.

### Slice guardrails

Key domain/risk slices must satisfy registered floors and regression tolerances. If sample size is too small, return INCONCLUSIVE or require human review per policy.

### Measurement coverage

Coverage, error rates, missing usage, and trace completeness must meet requirements. A candidate with a high pass rate on a small fraction of cases does not pass.

## 9. Operational gates: passing quality does not equal production readiness

A candidate passing quality acceptance must still meet operational conditions:

| Category | Checks required |
|---|---|
| Latency | p95/p99 and TTFT against SLO |
| Reliability | timeouts, 429s, 5xx, tool failures, retry rate |
| Cost | serving cost/request, cost per successful case |
| Capacity | throughput, concurrency, queue depth |
| Security | secrets, tenant scope, tool authorization |
| Observability | trace coverage, correlation IDs, alerts |
| Resilience | timeouts, fallbacks, circuit breakers, degraded mode |
| Rollback | prior baseline artifacts/configs remain usable |
| Data | retention, redaction, privacy controls |
| Compatibility | schemas, API contracts, deployment constraints |

Never treat a low-concurrency test batch as performance acceptance. If production serves concurrent load, test with a matching load profile.

## 10. Why must baseline upgrade rationale be recorded?

The baseline is the reference for future experiments. Changing it arbitrarily causes:
- deltas across old and new reports to lose a common anchor;
- regressions to get "erased" simply by shifting the baseline;
- other teams to lose visibility into why a model/prompt was chosen;
- inability to reproduce decisions;
- painful rollbacks and audits.

Every baseline upgrade requires a **promotion rationale** covering:
1. Business reason.
2. Comparison evidence against the current baseline.
3. Acceptance contract revision.
4. Passing/failing metrics and uncertainty.
5. Critical/slice review.
6. Operational readiness.
7. Rollout scope.
8. Approving owner.
9. Predecessor baseline and effective timestamp.
10. Rollback plan.

### Valid upgrade reasons

- Proven, meaningful quality improvement.
- Current model/provider deprecation or end of support.
- Mandatory security/privacy/compliance fix.
- Significant latency/cost reduction within the non-inferiority margin.
- Improved tool reliability or RAG grounding.
- Updated corpus/retriever reflecting approved business data sources.
- Fixing a confirmed production regression.
- Standardizing runtime/dependencies for supportability.

### Insufficient reasons

- "Newer model."
- "New prompt sounds better."
- A handful of impressive demo answers.
- Higher overall pass rate on a different dataset or eligibility filter.
- Lower cost achieved because the candidate skipped hard cases.
- A small p-value lacking practical value.
- Swapping the baseline so future reports look rosier.

## 11. A baseline upgrade is not a benchmark reset

When upgrading a baseline, preserve lineage:

~~~text
baseline-001 (model A, prompt v4)
        |
        | promotion record PR-042
        v
baseline-002 (model B, prompt v7)
        |
        | promotion record PR-061
        v
baseline-003 (model B, prompt v8, retriever v5)
~~~

Old baselines must be archived read-only, never deleted. Each promotion creates a new baseline ID pointing to its predecessor. Experiment results always retain the baseline ID active at execution time.

### Three change types to keep separate

1. **Implementation upgrade:** model/prompt/retriever/tool pipeline changes; requires candidate comparison.
2. **Dataset revision:** population/cases/labels change; requires dataset migration or benchmark refresh.
3. **Policy revision:** thresholds/rubric/eligibility/weights change; requires policy versioning and potentially re-scoring.

Never lump these three into a single "baseline update." When the dataset changes, retain the old benchmark revision for historical continuity and start a mapped new series where needed.

## 12. Champion–challenger and the baseline's role

- **Champion:** currently accepted baseline serving as primary reference.
- **Challenger:** candidate currently under evaluation.
- **Shadow:** candidate receiving mirrored workload for observation without affecting production responses.
- **Canary:** candidate serving a small, controlled fraction of live traffic.
- **Promoted baseline:** challenger that cleared acceptance and was registered as the new champion.

A challenger must never become baseline automatically just because its last run scored well. It must pass the contract, review, and promotion record.

### When to maintain multiple champions

A service may maintain separate baselines by:
- locale;
- business workflow;
- risk tier;
- deployment region;
- model capability class.

Split baselines only for genuine business/technical differences with separate contracts. Never create extra baselines to hide an overall regression.

## 13. Choosing promotion scope

You do not always have to promote the entire pipeline at once.

Suppose a candidate simultaneously changes:
- model;
- prompt;
- retriever;
- index;
- tool schema.

If the candidate improves, you do not know which component drove the gain. For deployment, you may accept the bundle if thoroughly tested. For learning/attribution, run ablations or staged experiments to isolate changes.

### Promotion scope

| Scope | Condition |
|---|---|
| Prompt-only | Model/corpus/retriever/judge held fixed |
| Model-only | Prompt/options held fixed; resolved model identity recorded |
| Retrieval-only | Generator/judge held fixed; corpus/index snapshot controlled |
| Tool-only | Tool schema/fixtures and side-effect assertions versioned |
| Bundle | Accept entire bundle; state explicitly that attribution is unseparated |

The promotion record must state the exact scope. Never claim the prompt caused an improvement if model and retriever changed too.

## 14. From acceptance to rollout

A rollout workflow may include:

1. **Offline evaluation:** run benchmarks and the acceptance contract.
2. **Shadow:** run candidate on mirrored traffic or safe replay; execute zero real side effects.
3. **Canary:** open a small traffic percentage with guardrails and an on-call owner.
4. **Progressive rollout:** ramp traffic as health metrics stay stable.
5. **Full release:** only after rollout gates pass.
6. **Post-release review:** compare production metrics against acceptance assumptions.

For side-effecting tools, shadow mode must mock/sandbox tools or observe tool-call decisions only; never mutate production just to evaluate.

### Canary gate

~~~yaml
canary:
  candidate_id: "support-rag-candidate-042"
  stages:
    - traffic_percent: 1
      minimum_requests: 200
      observation_window_minutes: 30
    - traffic_percent: 5
      minimum_requests: 1000
      observation_window_minutes: 60
    - traffic_percent: 25
      minimum_requests: 5000
      observation_window_minutes: 120
  abort_if:
    critical_incidents: 1
    p95_latency_ms_above: 2000
    error_rate_above: 0.02
  require_owner_acknowledgement: true
~~~

This is an illustrative configuration. Minimum requests and observation windows must derive from traffic, event rates, and risk levels. A 30-minute incident-free window does not prove zero risk.

## 15. Defining rollback before deploying

Rollbacks require measurable triggers and an explicit target artifact.

### Possible triggers

- critical safety/security incident;
- production quality signal breaching regression tolerance;
- p95/p99 or timeout rate exceeding SLO;
- provider errors/429s rising above threshold;
- tool failure or side-effect mismatch;
- cost/request exceeding budget;
- lost trace/usage telemetry destroying observability;
- business owner requesting a halt per incident policy.

### Rollback record

- candidate baseline ID;
- previous champion baseline ID;
- deployment revision;
- config/model/prompt references to restore;
- trigger and timestamp;
- approver/incident owner;
- data to preserve for postmortem;
- confirmation that rollback completed.

Test rollback before major rollouts. If a provider has deprecated the old model, prepare an alternative fallback rather than assuming the prior baseline can always be restored.

## 16. Promotion record: documenting the decision

Sample record:

~~~yaml
promotion:
  promotion_id: "PR-042"
  decision: "PROMOTE"
  effective_at: "2026-11-27T10:00:00Z"
  predecessor_baseline_id: "support-rag-2026-11-01"
  promoted_baseline_id: "support-rag-2026-11-27"
  candidate_id: "support-rag-candidate-042"
  acceptance_contract: "support-assistant-acceptance-v3"
  rationale:
    - "Fact-check improvement exceeded the pre-registered practical threshold"
    - "No verified critical regression"
    - "Latency and serving cost remained within approved budgets"
  evidence:
    experiment_report: "experiment-042-report"
    dataset_revision: "support-eval-v6"
    manifest_digest: "sha256:..."
    judge_revision: "fact-check-judge-v3"
  review:
    quality_owner: "approved"
    domain_owner: "approved"
    service_owner: "approved"
  rollout:
    plan: "canary-v2"
    rollback_target: "support-rag-2026-11-01"
~~~

Avoid recording real personal names unless required. Production systems can use team/role IDs and approval event IDs.

## 17. Reports must explain why the candidate was accepted

A promotion report should contain:

| Section | Content |
|---|---|
| Decision | PROMOTE/REJECT/HOLD/INCONCLUSIVE/BLOCKED |
| Baseline | Baseline ID and manifest |
| Candidate | Candidate ID and manifest |
| Rationale | Business problem being addressed |
| Contract | Primary hypothesis, MDE/margin, thresholds |
| Evidence | Estimate, CI, N, coverage, run blocks |
| Guardrails | Criticals, slices, quality floor |
| Operations | Latency, reliability, cost, capacity |
| Limitations | Missing metadata, small slices, provider drift |
| Approval | Roles, timestamps, evidence references |
| Rollback | Target baseline and triggers |

### Example of a strong conclusion

> Candidate B is PROMOTED as the new baseline for the policy RAG workflow. On paired dataset revision v6, the fact-check pass-rate delta reached +2.4 pp; 95% CI [1.3, 3.5] pp, exceeding the pre-registered +1 pp MDE. Evaluation coverage reached 99.5% with zero verified critical failures. Policy, orders, and hard-case guardrails all passed. p95 latency was 1.7 seconds and serving cost was 0.022 USD/eligible case, within budget. Promotion applies to the policy RAG workflow; the orders tool workflow retains its current baseline. Rollout starts at 1% canary with rollback target baseline A.

This is a simulated example. Real conclusions must point to archived reports/manifests rather than copying illustrative numbers.

### Example of an INCONCLUSIVE conclusion

> Candidate C shows a pass-rate estimate 1.5 pp higher than baseline, yet the 95% CI is [−0.3, +3.2] pp. The interval neither establishes superiority nor narrows enough to confirm the −1 pp non-inferiority margin. Coverage reached 99% with zero observed critical events. The decision is INCONCLUSIVE; increase paired cases per the pre-defined plan while retaining the current baseline in the meantime.

Never interpret "no evidence of regression" as "proven safe."

## 18. When should you upgrade even if a candidate didn't win a benchmark?

There are mandatory or strategic reasons:
- current model/provider is nearing end-of-life;
- urgent security vulnerability or policy breach requiring immediate remediation;
- runtime/dependency is no longer supported;
- regulatory or data-source change requiring a new pipeline;
- old model has a verified severe flaw not covered by the current benchmark.

In these cases, the decision path can be a **forced migration**:
1. document the mandatory reason;
2. assess risks and deadlines;
3. add targeted tests for known failure modes;
4. compare candidate against baseline on available benchmarks;
5. state explicitly if benchmarks do not prove superiority due to insufficient evidence;
6. use constrained rollout, heightened monitoring, and rollback/fallback;
7. open a follow-up item to expand the dataset post-migration.

Never fabricate a superiority result to justify a mandatory migration. Upgrade rationale and quality evidence are separate fields.

## 19. When should you NOT upgrade the baseline?

Keep the current baseline when:
- candidate misses the absolute quality floor;
- verified critical failure triggers a policy veto;
- primary metric fails the superiority/non-inferiority contract;
- intervals are too wide or sample size is insufficient;
- coverage/eligibility/manifests are invalid;
- a critical slice regresses;
- cost/latency/reliability breach budgets;
- candidate identity cannot be pinned down;
- no rollback/fallback exists for a high-risk change;
- only demos or anecdotal feedback exist without representative evidence.

The candidate may be kept as an experiment artifact for further iteration. Never delete runs or swap baselines to hide failing results.

## 20. Managing multiple attempts and avoiding cherry-picking

If a team runs 10 candidates, tweaks prompts repeatedly, and promotes only the highest-scoring candidate, selection bias creeps in.

You must:
- pre-register the primary hypothesis and acceptance contract;
- archive every candidate/run, including failed ones;
- log attempt counts and any interim peeks;
- maintain a holdout set or confirmation run when needed;
- control multiple comparisons;
- avoid reusing a holdout until it loses independence;
- version prompts/models/datasets on every change.

### Confirmation run

When a candidate looks promising on the development evaluation set:
1. freeze the candidate artifact;
2. run an untouched confirmation set never used for tuning;
3. apply the same judge/rubric or calibrated evaluation;
4. evaluate the primary metric and guardrails;
5. only then consider promotion.

A holdout is not magic: once inspected repeatedly and used to guide tuning, it becomes development data.

## 21. Java 21: modeling the acceptance decision

The example below illustrates a decision policy for a candidate. It separates:
- measurement validity;
- absolute quality floor;
- superiority/non-inferiority/equivalence;
- critical veto;
- operational budgets.

Inputs are estimates/CIs already computed by the statistical pipeline. This class does not compute confidence intervals or p-values itself.

### File `AcceptanceDecision.java`

~~~java
package com.example.aiquality.acceptance;

import java.util.ArrayList;
import java.util.List;

public final class AcceptanceDecision {
    private AcceptanceDecision() {}

    public enum Hypothesis {
        SUPERIORITY,
        NON_INFERIORITY,
        EQUIVALENCE
    }

    public enum Decision {
        PROMOTE,
        REJECT,
        HOLD,
        INCONCLUSIVE,
        BLOCKED
    }

    public record Evidence(
            boolean manifestsMatchContract,
            boolean datasetAndEligibilityValid,
            boolean judgeCalibrationValid,
            double evaluationCoverage,
            int eligibleCases,
            int evaluatedCases,
            double baselinePassRate,
            double candidatePassRate,
            double deltaCiLower,
            double deltaCiUpper,
            int criticalCases,
            double candidateP95LatencyMs,
            double candidateCostPerEligibleUsd,
            double timeoutRate) {

        public Evidence {
            if (!unit(evaluationCoverage)
                    || eligibleCases <= 0
                    || evaluatedCases < 0 || evaluatedCases > eligibleCases
                    || !unit(baselinePassRate)
                    || !unit(candidatePassRate)
                    || !Double.isFinite(deltaCiLower)
                    || !Double.isFinite(deltaCiUpper)
                    || deltaCiLower < -1.0 || deltaCiUpper > 1.0
                    || deltaCiLower > deltaCiUpper
                    || criticalCases < 0 || criticalCases > evaluatedCases
                    || !nonNegative(candidateP95LatencyMs)
                    || !nonNegative(candidateCostPerEligibleUsd)
                    || !unit(timeoutRate)) {
                throw new IllegalArgumentException("Invalid Evidence");
            }
        }
    }

    public record Policy(
            Hypothesis hypothesis,
            double minimumPassRate,
            double minimumCoverage,
            int minimumEvaluatedCases,
            double minimumMeaningfulImprovement,
            double nonInferiorityMargin,
            double equivalenceMargin,
            double maximumP95LatencyMs,
            double maximumCostPerEligibleUsd,
            double maximumTimeoutRate,
            boolean vetoCriticalCases) {

        public Policy {
            if (hypothesis == null
                    || !unit(minimumPassRate)
                    || !unit(minimumCoverage)
                    || minimumEvaluatedCases < 1
                    || !unit(minimumMeaningfulImprovement)
                    || !unit(nonInferiorityMargin)
                    || nonInferiorityMargin == 0.0
                    || !unit(equivalenceMargin)
                    || equivalenceMargin == 0.0
                    || !nonNegative(maximumP95LatencyMs)
                    || !nonNegative(maximumCostPerEligibleUsd)
                    || !unit(maximumTimeoutRate)) {
                throw new IllegalArgumentException("Invalid Policy");
            }
        }
    }

    public record Result(
            Decision decision,
            List<String> reasons) {}

    public static Result evaluate(Evidence e, Policy p) {
        List<String> reasons = new ArrayList<>();

        if (e == null || p == null) {
            return result(Decision.BLOCKED, "Missing evidence or policy");
        }

        if (!e.manifestsMatchContract()
                || !e.datasetAndEligibilityValid()
                || !e.judgeCalibrationValid()) {
            return result(Decision.BLOCKED,
                    "Measurement identity, dataset or judge validation failed");
        }

        if (p.vetoCriticalCases() && e.criticalCases() > 0) {
            return result(Decision.REJECT,
                    "Verified critical cases trigger the safety veto");
        }

        if (e.evaluationCoverage() < p.minimumCoverage()
                || e.evaluatedCases() < p.minimumEvaluatedCases()) {
            return result(Decision.INCONCLUSIVE,
                    "Coverage or evaluated sample is below the registered minimum");
        }

        if (e.candidatePassRate() < p.minimumPassRate()) {
            reasons.add("Candidate is below the absolute quality floor");
        }

        if (e.candidateP95LatencyMs() > p.maximumP95LatencyMs()) {
            reasons.add("Candidate exceeds the p95 latency budget");
        }

        if (e.candidateCostPerEligibleUsd()
                > p.maximumCostPerEligibleUsd()) {
            reasons.add("Candidate exceeds the cost budget");
        }

        if (e.timeoutRate() > p.maximumTimeoutRate()) {
            reasons.add("Candidate exceeds the timeout-rate budget");
        }

        switch (p.hypothesis()) {
            case SUPERIORITY -> {
                if (e.deltaCiLower() <= p.minimumMeaningfulImprovement()) {
                    reasons.add("CI lower bound does not exceed the practical improvement threshold");
                }
            }
            case NON_INFERIORITY -> {
                if (e.deltaCiLower() <= -p.nonInferiorityMargin()) {
                    reasons.add("CI does not establish non-inferiority");
                }
            }
            case EQUIVALENCE -> {
                if (e.deltaCiLower() <= -p.equivalenceMargin()
                        || e.deltaCiUpper() >= p.equivalenceMargin()) {
                    reasons.add("CI is not fully inside the equivalence bounds");
                }
            }
        }

        if (!reasons.isEmpty()) {
            boolean uncertaintyOnly = reasons.size() == 1
                    && (reasons.getFirst().contains("CI")
                        || reasons.getFirst().contains("non-inferiority")
                        || reasons.getFirst().contains("equivalence"));
            return new Result(
                    uncertaintyOnly ? Decision.INCONCLUSIVE : Decision.REJECT,
                    List.copyOf(reasons));
        }

        return result(Decision.PROMOTE,
                "All registered acceptance conditions passed");
    }

    private static boolean unit(double value) {
        return Double.isFinite(value) && value >= 0.0 && value <= 1.0;
    }

    private static boolean nonNegative(double value) {
        return Double.isFinite(value) && value >= 0.0;
    }

    private static Result result(Decision decision, String reason) {
        return new Result(decision, List.of(reason));
    }
}
~~~

Notes on this code example:
- Java 21 supports records, switch expressions, and sequenced collections such as `getFirst()`.
- `deltaCiLower` and `deltaCiUpper` must bound the exact pre-defined paired/unpaired estimand and confidence convention; never subtract two independent CIs to substitute for a paired CI.
- Rates/margins in Java use the proportion scale: `0.01` equals 1 percentage point; latency is in milliseconds and cost is in USD.
- The code uses CI bounds as a simple illustrative rule. Production policies must define alpha, sidedness, method, and multiple-testing adjustments.
- `baselinePassRate` is kept to compute the delta point estimate; superiority acceptance relies on the CI lower bound computed by the pipeline.
- Per-slice and critical-workflow guardrails must be evaluated before feeding final results into the decision engine; this example takes only total critical count.
- Both records validate basic value ranges; production code still needs to check policy completeness, hypothesis-specific margins, alpha/method metadata, and compatibility between contract and estimand.
- HOLD is a workflow state awaiting remediation or approval; this statistical helper returns only PROMOTE, REJECT, INCONCLUSIVE, or BLOCKED.

## 22. JUnit 5: testing acceptance states

### File `AcceptanceDecisionTest.java`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

import com.example.aiquality.acceptance.AcceptanceDecision;
import com.example.aiquality.acceptance.AcceptanceDecision.*;

class AcceptanceDecisionTest {

    private static Policy superiorityPolicy() {
        return new Policy(
            Hypothesis.SUPERIORITY,
            0.92, 0.98, 100,
            0.01, 0.01, 0.01,
            2000, 0.025, 0.01, true);
    }

    private static Evidence goodEvidence() {
        return new Evidence(
            true, true, true,
            0.995, 1200, 1194,
            0.90, 0.93,
            0.012, 0.048,
            0,
            1700, 0.022, 0.005);
    }

    @Test
    void promotesCandidateWhenEveryGatePasses() {
        var result = AcceptanceDecision.evaluate(
            goodEvidence(), superiorityPolicy());

        assertEquals(Decision.PROMOTE, result.decision());
    }

    @Test
    void blocksInvalidMeasurementManifest() {
        var e = goodEvidence();
        var invalid = new Evidence(
            false, e.datasetAndEligibilityValid(),
            e.judgeCalibrationValid(), e.evaluationCoverage(),
            e.eligibleCases(), e.evaluatedCases(),
            e.baselinePassRate(), e.candidatePassRate(),
            e.deltaCiLower(), e.deltaCiUpper(),
            e.criticalCases(), e.candidateP95LatencyMs(),
            e.candidateCostPerEligibleUsd(), e.timeoutRate());

        assertEquals(Decision.BLOCKED,
            AcceptanceDecision.evaluate(invalid, superiorityPolicy()).decision());
    }

    @Test
    void returnsInconclusiveWhenCoverageIsTooLow() {
        var lowCoverage = new Evidence(
            true, true, true, 0.80,
            1200, 960, 0.90, 0.93,
            0.012, 0.048, 0,
            1700, 0.022, 0.005);

        assertEquals(Decision.INCONCLUSIVE,
            AcceptanceDecision.evaluate(lowCoverage, superiorityPolicy()).decision());
    }

    @Test
    void criticalFailureOverridesGoodAggregateMetrics() {
        var e = goodEvidence();
        var critical = new Evidence(
            true, true, true, 0.80,
            e.eligibleCases(), 960,
            e.baselinePassRate(), e.candidatePassRate(),
            e.deltaCiLower(), e.deltaCiUpper(),
            1, e.candidateP95LatencyMs(),
            e.candidateCostPerEligibleUsd(), e.timeoutRate());

        assertEquals(Decision.REJECT,
            AcceptanceDecision.evaluate(critical, superiorityPolicy()).decision());
    }

    @Test
    void nonInferiorityCanAcceptAnEfficiencyUpgrade() {
        var policy = new Policy(
            Hypothesis.NON_INFERIORITY,
            0.90, 0.98, 100,
            0.01, 0.01, 0.01,
            1500, 0.015, 0.01, true);

        var e = new Evidence(
            true, true, true, 0.995,
            1200, 1194, 0.92, 0.925,
            -0.004, 0.018, 0,
            1200, 0.012, 0.003);

        assertEquals(Decision.PROMOTE,
            AcceptanceDecision.evaluate(e, policy).decision());
    }

    @Test
    void equivalenceRequiresTheWholeIntervalInsideBothMargins() {
        var policy = new Policy(
            Hypothesis.EQUIVALENCE,
            0.90, 0.98, 100,
            0.01, 0.01, 0.01,
            2000, 0.025, 0.01, true);

        var e = new Evidence(
            true, true, true, 0.995,
            1200, 1194, 0.92, 0.921,
            -0.005, 0.008, 0,
            1500, 0.020, 0.004);

        assertEquals(Decision.PROMOTE,
            AcceptanceDecision.evaluate(e, policy).decision());
    }

    @Test
    void rejectsCandidateThatMissesLatencyBudget() {
        var e = goodEvidence();
        var slow = new Evidence(
            true, true, true, e.evaluationCoverage(),
            e.eligibleCases(), e.evaluatedCases(),
            e.baselinePassRate(), e.candidatePassRate(),
            e.deltaCiLower(), e.deltaCiUpper(), 0,
            2500, e.candidateCostPerEligibleUsd(), e.timeoutRate());

        assertEquals(Decision.REJECT,
            AcceptanceDecision.evaluate(slow, superiorityPolicy()).decision());
    }
}
~~~

This is instructional code, not compiled or run within the scope of writing this lesson. Set the proper package, add JUnit 5, and re-verify policy semantics before using in CI. This decision engine example is intentionally minimal; real systems must add per-slice guardrails, cost completeness, latency sample counts, CI metadata, approval state, and rollback readiness.

## 23. Promotion workflow from candidate to new baseline

~~~mermaid
flowchart TD
  A["Register candidate and acceptance contract"] --> B["Freeze manifest, dataset, judge and policy"]
  B --> C["Run paired evaluation and operational tests"]
  C --> D["Validate measurement coverage and identity"]
  D --> E{"Measurement valid?"}
  E -- "No" --> F["BLOCKED"]
  E -- "Yes" --> G["Evaluate quality hypothesis and guardrails"]
  G --> H{"Critical veto or hard gate failure?"}
  H -- "Yes" --> I["REJECT"]
  H -- "No" --> J{"Evidence sufficient?"}
  J -- "No" --> K["INCONCLUSIVE / HOLD"]
  J -- "Yes" --> L["Review rationale and approvals"]
  L --> M{"Owners approve?"}
  M -- "No" --> N["HOLD / REJECT"]
  M -- "Yes" --> O["Create immutable promotion record"]
  O --> P["Register new baseline ID"]
  P --> Q["Shadow / canary rollout"]
  Q --> R{"Production gates pass?"}
  R -- "No" --> S["Rollback to predecessor"]
  R -- "Yes" --> T["Complete rollout and post-release review"]
~~~

### Auditable sequence

1. Create candidate ID and contract revision.
2. Freeze manifest and dataset.
3. Run the experiment, archiving raw outcomes and telemetry.
4. Validate measurement validity.
5. Evaluate primary hypothesis, absolute floors, and guardrails.
6. Generate a report containing decision and reasons.
7. Obtain approvals from quality/domain/service owners.
8. Create an immutable promotion record and new baseline ID.
9. Execute shadow/canary per rollout plan.
10. Verify production gates and close out the promotion.

## 24. Sample decision report and promotion checklist

### Concise report

~~~yaml
decision_report:
  experiment_id: "support-rag-042"
  baseline_id: "support-rag-2026-11-01"
  candidate_id: "support-rag-candidate-042"
  contract_revision: "support-assistant-acceptance-v3"
  decision: "PROMOTE"
  primary_metric:
    id: "fact_check_pass_rate"
    baseline: 0.90
    candidate: 0.93
    delta_pp: 3.0
    ci_95_pp: [1.2, 4.8]
    hypothesis: "SUPERIORITY"
    minimum_meaningful_improvement_pp: 1.0
  measurement:
    eligible_cases: 1200
    evaluated_cases: 1194
    coverage: 0.995
    manifest_valid: true
    judge_calibrated: true
  guardrails:
    critical_cases: 0
    maximum_slice_regression_pp: 0.8
    p95_latency_ms: 1700
    cost_per_eligible_case_usd: 0.022
  rationale:
    - "Primary metric exceeded the registered improvement threshold"
    - "Absolute quality and operational budgets passed"
    - "No critical or slice guardrail regression"
  approvals:
    quality_owner: "APPROVED"
    domain_owner: "APPROVED"
    service_owner: "APPROVED"
  predecessor_baseline_id: "support-rag-2026-11-01"
  promoted_baseline_id: "support-rag-2026-11-27"
  rollback_target: "support-rag-2026-11-01"
~~~

This example uses simulated data. In real reports, CIs must come from the registered paired/unpaired design and per-slice rows must be attached.

### Checklist before upgrading the baseline

- [ ] Concrete business rationale exists for the promotion.
- [ ] Baseline and candidate have unambiguous manifests/identities.
- [ ] Acceptance contract was pre-registered.
- [ ] Dataset, eligibility, judge, and rubric are versioned.
- [ ] Primary hypothesis and practical margin are chosen appropriately.
- [ ] Absolute quality floor is met.
- [ ] Superiority/non-inferiority/equivalence is concluded with the right method.
- [ ] CI, N, coverage, and run blocks are reported.
- [ ] Critical failures were reviewed and veto policy applied.
- [ ] Per-slice guardrails pass or have an explicit disposition.
- [ ] Latency, reliability, cost, and capacity meet operational budgets.
- [ ] Serving cost is separated from offline evaluation cost.
- [ ] Multiple testing and interim peeking are documented.
- [ ] Candidate is reproducible from its manifest.
- [ ] Predecessor baseline is preserved.
- [ ] Promotion rationale and approvals are archived.
- [ ] Rollback target and triggers are defined.
- [ ] Canary/shadow plan is prepared.
- [ ] Post-release review owner and review timing are set.

## 25. Principles to uphold when upgrading baselines

1. A baseline is a versioned artifact with a manifest and lineage—not a bare model name.
2. The acceptance contract must exist before viewing results.
3. Superiority, non-inferiority, and equivalence are three distinct questions.
4. Statistical significance does not automatically establish practical value.
5. Critical failures cannot be offset by average scores, low latency, or low cost.
6. Passing evaluation does not automatically mean baseline promotion or production release.
7. Dataset revisions and policy revisions must be managed separately from implementation revisions.
8. Every attempt must be archived, including rejected candidates.
9. Forced migrations must state explicit rationale and risk mitigation rather than masquerading as superiority.
10. Promotions must preserve predecessor, approvals, evidence, and rollback path.

## References

1. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): hypothesis testing, confidence intervals, and experimental design.
2. [FDA — Non-Inferiority Clinical Trials](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/non-inferiority-clinical-trials): margin principles and non-inferiority interpretation; examples are clinical, referenced solely for statistical concepts.
3. [ICH E9(R1) Estimands and Sensitivity Analysis](https://www.ich.org/page/efficacy-guidelines): defining estimands and sensitivity analysis.
4. [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): SLOs, error budgets, and rollout decisions.
5. [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): canary deployments and candidate comparisons.
6. [Spring AI — Evaluation](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluators and evaluation requests.
7. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): Observation, traces, and token usage.
8. [OpenTelemetry — Semantic Conventions for GenAI](https://opentelemetry.io/docs/specs/semconv/gen-ai/): model call and token usage conventions.
9. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in logs and telemetry.

> **Takeaway:** Upgrading a baseline is an evidence-backed, owner-accountable decision. Define the acceptance contract upfront, verify measurement validity, choose the right hypothesis, check quality and operational gates, and record the promotion rationale alongside the predecessor and rollback path. A candidate becomes the new baseline only when the team can clearly explain why it was chosen and reproduce the evidence supporting that decision.
