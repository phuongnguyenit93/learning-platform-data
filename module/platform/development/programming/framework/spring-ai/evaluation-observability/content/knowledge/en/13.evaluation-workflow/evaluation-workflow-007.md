# Integrating Regression Evaluation Criteria into CI/CD

A small change in a Spring AI prompt can make answers sound more natural while causing the model to ignore an important RAG source. A model upgrade can improve relevance while breaking tool calling. A corpus update can cause the retriever to pull expired documents. If a team only checks that the application boots and unit tests pass, these quality regressions can reach production unnoticed.

Bringing **regression evaluation** into CI/CD ensures every change is tested against a verified set of scenarios before release. The pipeline can run deterministic checks for schemas, retrieval IDs, and tool contracts; run evaluators for relevance, groundedness, and factual correctness; compare results against an approved baseline; and track technical completion, latency, tokens, and cost.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this connects Spring AI application quality evaluation with the software delivery workflow: datasets, rubrics, prompt/model/pipeline versions, RAG/tool tests, metrics, and traces. The goal is not turning every commit into an expensive LLM batch, but designing tiered checks with speed and depth suited to each release stage.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how regression evaluation differs from unit tests, integration tests, and manual testing.
2. Select appropriate check tiers for pull requests, nightly builds, pre-release, and post-deploy.
3. Version-control datasets, reference facts, prompts, models, corpus/index, tool fixtures, and rubrics.
4. Combine deterministic assertions with semantic evaluators and human review.
5. Design CI gates for relevance, groundedness, factual correctness, retrieval, and tool calling.
6. Distinguish quality regressions, technical errors, evaluator failures, skips, and insufficient evidence.
7. Compare candidate against verified baseline by individual case and metric.
8. Control model variance, quotas, concurrency, runtime, and cost inside pipelines.
9. Export reports and artifacts so developers can locate regressed cases and linked traces.
10. Place critical criteria in release gates and continue monitoring after deployment.

## 2. What Problem Does Regression Evaluation Solve?

A **regression** occurs when a change degrades behavior that previously met requirements. With AI, regressions are not limited to crashes or invalid API schemas. An answer can remain fluent, grammatical, and HTTP 200 yet contain wrong facts, missing citations, or bad tool calls.

Consider the *Sao Mai* app (hypothetical data) using Spring AI to answer refund policy questions. Current document `policy-v3#refund-pro` states the Pro plan has a **14-day refund request window from the purchase date**.

Before a prompt change, test `REFUND-001` accurately answered 14 days with citations. After the change, the model answered 30 days because context contained stale document `policy-v2`. HTTP smoke tests remained green, yet factual correctness regressed.

| Change | Potential Regression | Required Checks |
| --- | --- | --- |
| Edit prompt | Model drops conditions or sources | Relevance, groundedness, factual correctness |
| Upgrade model/provider | Output format, tool selection, or stability shifts | Semantic eval, schema/tool contract |
| Change embedding model | Retrieval ranking shifts | Retrieval hit@k, RAG quality |
| Rebuild index/corpus | Outdated or missing docs appear | Source freshness, retrieval regression |
| Edit tool schema | Model passes wrong args or skips tool | Tool selection/arguments/authorization |
| Change memory/advisor | Context leaks across turns | Multi-turn isolation and answer quality |
| Change evaluator/rubric | Scores shift even though answers did not | Judge calibration and re-scoring same evidence |

**Regression evaluation does not replace standard software testing.** It adds a quality layer verifying behavior driven by models, data, and pipelines.

## 3. Where Does Regression Evaluation Fit in CI/CD?

Not every commit needs to run the entire dataset with repeated LLM calls. An effective pipeline splits checks into tiers by runtime, cost, and risk.

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["Static checks + build + unit tests"]
    B --> C["Deterministic AI contract tests"]
    C --> D["Small semantic smoke dataset"]
    D --> E{"PR gates pass?"}
    E -- "No" --> F["Block merge + report"]
    E -- "Yes" --> G["Merge / build candidate"]
    G --> H["Nightly full regression"]
    H --> I["Baseline comparison + slices"]
    I --> J["Pre-release quality / ops gates"]
    J --> K{"Approved?"}
    K -- "No" --> F
    K -- "Yes" --> L["Deploy canary"]
    L --> M["Production metrics + sampled review"]
    M --> N["Verified incidents → regression dataset"]
~~~

### 3.1. Four Checkpoints

| Checkpoint | Scope | Goal |
| --- | --- | --- |
| **Pull request** | Unit/contract tests, small AI smoke set, critical cases related to change | Fast feedback for developers |
| **Nightly or scheduled** | Full regression dataset, repeated runs on sensitive cases, RAG/tool/memory groups | Catch broad regressions and variance |
| **Pre-release** | Candidate run vs. verified baseline, quality + operational gates | Release decision |
| **Post-deploy/canary** | Production metrics/traces and reviewed samples | Detect drift and issues outside offline datasets |

A UI-only change does not necessarily require running the full LLM dataset. Changes to embeddings, chunking, RAG prompts, or tool routing should trigger matching suites. Use file/component-to-suite mappings to scope checks, while still running full regressions on a schedule and before major releases.

### 3.2. PR Smoke Does Not Represent Full Quality

A 10–20 case smoke set catches obvious bugs quickly, yet cannot prove whole-system quality. Reports must clearly state `suite=pr-smoke` and sample size. Never substitute smoke suite pass rates for full dataset results.

## 4. Building a Trustworthy Regression Dataset

CI can only verify what the team has specified. Poor datasets or missing edge cases yield green pipelines while the product still fails.

Each test case needs:

- Stable `caseId`.
- Controlled input/question and initial context.
- Verified reference facts or expected behavior.
- Reference document IDs for RAG evaluation.
- Expected tool behavior for tool-calling evaluation.
- Applicable metrics/rubrics and severity.
- Tags for suite selection, such as `rag`, `policy`, `tool`, `multi-turn`, `critical`.
- Label source, effective date, and dataset version.

Example:

~~~json
{
  "caseId": "REFUND-001",
  "question": "How long is the Pro plan eligible for a refund?",
  "referenceFacts": [
    "The refund request window is 14 days from the purchase date"
  ],
  "referenceDocumentIds": ["policy-v3#refund-pro"],
  "expectedRetrievalIds": ["policy-v3#refund-pro"],
  "forbiddenClaims": ["30-day window"],
  "requiredMetrics": [
    "relevance",
    "groundedness",
    "factualCorrectness",
    "retrievalHitAtK"
  ],
  "severity": "CRITICAL",
  "tags": ["rag", "policy", "vi"]
}
~~~

This is a hypothetical record. In real data, reference facts must come from authoritative sources, verified by domain owners, and carry effective timestamps.

### 4.1. Partitioning Datasets by Purpose

| Dataset | Where Used | Characteristics |
| --- | --- | --- |
| **PR smoke** | Every pull request | Small, stable, covers core behaviors |
| **Critical regression** | Relevant PRs and pre-release | Permissions, key facts, side effects, high-risk cases |
| **Full regression** | Nightly/pre-release | Broad coverage across functional groups |
| **Adversarial/edge cases** | Nightly or scheduled | Missing sources, conflicts, prompt injection, multi-condition queries |
| **Production-derived** | Scheduled after review | Anonymized real cases with verified labels |
| **Performance/load suite** | Dedicated pipeline | Measures latency, throughput, quotas, and cost under load |

### 4.2. Datasets Must Be Versioned and Snapshotted

Never edit expected facts directly inside a version already used as a baseline. When policy changes from 14 to 21 days, create a new dataset version and review labels. Silent edits break ground-truth alignment between baseline and candidate.

Store `datasetVersion`, snapshot/content digest, case counts, reference sources, and sampling rules. When pulling production cases, enforce PII, copyright, and usage-rights controls.

### 4.3. Preventing Leakage Between Development and Validation Data

Do not tune prompts continuously against the entire held-out regression set until the model memorizes every question. Maintain:

- A development set for iteration and tuning.
- A held-out regression set with tighter access controls.
- Newly reviewed production-derived sets promoted through a formal workflow.

Split by conversation or source document when questions are closely related, avoiding near-duplicate variants that make scores look artificially strong.

## 5. Version Everything That Affects Results

A CI run needs a manifest clearly identifying the candidate under test. Record at minimum:

~~~yaml
run:
  runId: pr-4821-ai-regression
  suite: pr-smoke
  commitId: "commit-sha"
  buildId: "build-2481"
  environment: ci

dataset:
  id: support-regression
  version: v5
  snapshotRef: artifacts/datasets/support-regression/v5

application:
  springAiVersion: "resolved-project-version"
  promptVersion: support-prompt-v7
  modelProvider: example-provider
  requestedModelId: chat-model-stable
  pipelineVersion: rag-v4

rag:
  corpusVersion: policy-v3
  indexSnapshot: policy-index-v3
  embeddingModel: embedding-v2
  retrievalTopK: 5
  chunkingVersion: chunker-v3

evaluation:
  rubricVersion: support-rubric-v3
  judgeVersion: judge-v2

execution:
  maxInFlightCases: 3
  maxAttempts: 2
  perCallTimeoutMs: 20000
~~~

Illustrative schema designed by the team. Values must be resolved from actual configuration; model aliases can shift provider-side, so note revision limits if unpinnable.

### 5.1. Prompt Version Is More Than a Template Name

Advisor chains, memory policies, query rewrites, context assembly, and truncation all change the effective prompt. Record template versions/digests alongside these settings; per attempt, store retrieved documents and effective context refs where permitted.

### 5.2. Model and Judge Are Two Distinct Versions

Store provider/model/options for generation; separately store judge model/prompt/rubric for evaluators. If the judge changes, scores can shift even when application outputs are unchanged.

### 5.3. RAG and Tool Fixtures Must Be Reproducible

For RAG, pin corpus/index snapshots, embeddings, chunking, filters, and retrieval settings. For tools, use sandboxes/test doubles with fixed fixture versions; test backend authorization and postconditions. Never invoke state-mutating production tools inside CI.

## 6. Combining Deterministic Checks and Semantic Evaluators

A strong CI suite matches the check type to the question being asked.

| Check Type | Examples | Strengths | Limitations |
| --- | --- | --- | --- |
| **Static/config validation** | Prompt template exists, valid schema | Fast, deterministic | Cannot tell if answers are right |
| **Deterministic assertions** | Document IDs, tool name/args, JSON schema | Stable, easy to debug | Cannot score free-form semantics |
| **Integration tests** | VectorStore, tool sandbox, ChatClient wiring | Tests real execution paths | Slower, requires environment |
| **LLM evaluator** | Relevance, groundedness, factual support | Flexible semantic scoring | Incurs cost and variance |
| **Human review** | Critical cases, judge disagreements | Domain business judgment | Time-consuming, hard to scale |

### 6.1. Use Assertions When Answers Have Exact Conditions

If the required tool is `getOrderStatus` with `orderId` `DH-123`, assert directly on tool events. You do not need an LLM judge to check whether a tool name or ID matches.

If a reference document must appear in top-k, use hit@k. If output must match a JSON schema, use a deterministic validator.

### 6.2. Use Evaluators for Semantic Criteria

Spring AI provides `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, and evaluators such as `RelevancyEvaluator` and `FactCheckingEvaluator` depending on version. Use them for relevance and how well an answer is supported by context.

Conceptual example:

~~~java
EvaluationRequest request = new EvaluationRequest(
        question,
        effectiveDocuments,
        actualAnswer);

EvaluationResponse result = evaluator.evaluate(request);

boolean passed = result.isPass();
String feedback = result.getFeedback();
~~~

This illustrates the API, not complete bean configuration. Check constructors/configurations for your project's Spring AI version. Most importantly: `effectiveDocuments` must be the exact context the model received. Using reference documents instead of actual context hides retrieval failures.

### 6.3. Never Let an LLM Judge Decide Every Gate Alone

Judges can err, exhibit bias, or drift across models/prompts. Properties like authorization, tool arguments, required document IDs, schemas, and latency budgets belong in deterministic logic or backend assertions.

For critical factual correctness, pair verified reference facts, clear rubrics, calibrated judges, and human review on high-risk cases. An evaluator PASS never replaces permission enforcement or transaction verification.

## 7. Designing Tiered Tests in Pull Requests

A PR pipeline should optimize feedback latency while still catching cheap-to-detect bugs.

### 7.1. Tier 1 — Build and Unit Tests

- Compile the app and verify dependencies.
- Test data processing, routing, mapping, and parser functions.
- Validate prompt/config schemas and required constraints.
- Test aggregation, status, and release gate logic.
- Avoid calling real models when tests do not require them.

### 7.2. Tier 2 — Deterministic AI Contract Tests

- Required RAG document IDs appear in top-k.
- Filters exclude out-of-scope documents.
- Expected tool is selected with schema-valid arguments.
- Unauthorized users are denied at the backend.
- JSON responses validate.
- Memory/session IDs are isolated across cases.

Use fake models, stub vector stores, and tool sandboxes to keep runs deterministic.

### 7.3. Tier 3 — Semantic Smoke Tests

Pick a small representative set:

- One critical factual case.
- One missing-source case requiring refusal to speculate.
- One RAG case with stale vs. current documents.
- One tool-calling case.
- One multi-turn conversation case.
- One citation/format case.

Keep counts small for fast PR feedback; run the full suite nightly and pre-release. If smoke tests call real providers, use dedicated quotas and low concurrency.

### 7.4. PRs Must Report Exact Scope Executed

Never report "AI regression passed" after running only 8 smoke cases. Report `suiteName`, dataset version, selected/completed/evaluated counts, metrics checked, and skipped/NOT_EVALUATED cases.

## 8. Nightly and Pre-Release: Full Regression and Repeated Runs

Nightly runs execute the full dataset across RAG/tool/memory/locale groups, checking both quality metrics and operational behavior.

For sensitive high-variance cases, run multiple repetitions. Never pick the single best outcome; store every attempt and compute PASS/FAIL frequencies or uncertainty intervals per policy.

Before release:

1. Verify the approved baseline.
2. Confirm candidate manifest compatibility with dataset/rubric.
3. Run the full regression or release-qualifying suite.
4. Compare per-case transitions and critical regressions.
5. Check technical completion and evaluation coverage.
6. Compare p95 latency, tokens, and cost under equivalent load.
7. Generate report artifacts and evaluate release gates.

A `COMPLETED` nightly run can still have quality FAILs; run status only means execution finished, not that the product passed.

## 9. Baselines and Comparison Rules in CI

The baseline must be a **verified** run with manifest, dataset snapshot, rubric/judge, and complete outcomes. Never use a mutable `latest` alias.

### 9.1. Comparison Contract

When testing a new prompt, keep dataset, reference sources, model, judge, tool fixtures, and load conditions equivalent to isolate prompt impact. When intentionally testing a new model or index, declare intended changes and confounders.

Pair outcomes by `caseId`, not row position or completion order. Cases with multiple attempts need a selection policy; preserve retry history.

### 9.2. Transition Table

| Baseline → Candidate | Meaning | Handling |
| --- | --- | --- |
| PASS → PASS | Passing behavior preserved | Monitor |
| PASS → FAIL | Regression | Investigate, potential block |
| FAIL → PASS | Improved | Verify evidence |
| FAIL → FAIL | Persistent failure | Track/fix |
| PASS → ERROR | Technical regression | Check provider/pipeline |
| PASS → NOT_EVALUATED | Missing scoring evidence | Do not treat as PASS |
| PASS → SKIPPED | Coverage regression | Check skip policy |

### 9.3. Do Not Look Only at Net Pass Rate

Candidate might fix 10 cases while breaking 4 others. A net +6 PASS does not erase 4 regressions. If one regression affects tool authorization or critical facts, gates can block immediately.

## 10. Defining Quality Gates and Coverage Gates

Hypothetical policy example:

~~~yaml
qualityGate:
  datasetVersion: support-regression-v5
  rubricVersion: support-rubric-v3
  minEvaluatedCoverage: 0.98
  minFactualCorrectnessPassRate: 0.98
  minGroundednessPassRate: 0.95
  maxCriticalPassToFail: 0
  criticalCases: must-pass

executionGate:
  minTechnicalCompletion: 0.99
  maxTechnicalErrorRate: 0.01
  criticalCasesSkipped: 0
  criticalCasesNotEvaluated: 0

operationsGate:
  p95LatencyMs: 2500
  maxEstimatedModelCostUsdPerRequest: 0.01
~~~

Thresholds are illustrative only and must be tuned to product risk and sample size.

### 10.1. Quality Pass Rate

\[
\mathrm{qualityPassRate}
=\frac{N_{\mathrm{PASS}}}
{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}.
\]

Compute strictly over PASS/FAIL verdicts of the defined metric or aggregate. Publish NOT_EVALUATED, SKIPPED, and technical error counts separately. If the denominator is 0, record N/A rather than 0% or 100%.

### 10.2. Technical Completion

\[
\mathrm{technicalCompletion}
=\frac{N_{\mathrm{COMPLETED}}}
{N_{\mathrm{eligible}}}.
\]

Validly skipped cases must be reported explicitly rather than vanishing silently. Skipped critical cases need their own gate.

### 10.3. Evaluation Coverage

\[
\mathrm{evaluationCoverage}
=\frac{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}
{N_{\mathrm{COMPLETED}}}.
\]

When judges fail or evidence is missing, coverage drops. That must impact gates whenever the metric is required.

### 10.4. Gates by Severity

One critical FAIL should not be offset by many easy PASSes. You can enforce:

- Critical tool authorization: must all PASS.
- Critical factual cases: zero `PASS→FAIL`.
- Required metric `NOT_EVALUATED`: block or require manual review.
- Noncritical cases: per-group pass rate thresholds.
- Technical errors: dedicated threshold.
- Latency/cost: dedicated budgets.

Approve gates before inspecting candidate scores to avoid moving goalposts to turn a pipeline green.

## 11. Preventing Flaky Tests from Eroding Trust in CI

LLM outputs are probabilistic; providers throttle; evaluators fluctuate. A flaky test flipping green and red causes developers to ignore alerts.

### 11.1. Separating Three Kinds of Instability

| Type | Example | Handling |
| --- | --- | --- |
| Nondeterministic model | Answer wording shifts | Score by rubric/thresholds, run repetitions on sensitive cases |
| Infrastructure flaky | 429, timeout, network | Bounded retries, quotas, timeouts, report separately |
| Evaluator flaky | Inconsistent judge | Calibrate, human review, pin judge version |

### 11.2. Never "Retry Until Green"

A "retry until pass" policy hides real failures and skews probabilities. When using technical retries, cap attempts and preserve all attempts. When running intentional repetitions, apply published statistical rules rather than picking the best output.

### 11.3. Use Resilient Assertions

Avoid exact-string matching entire sentences when testing semantic correctness. Use exact matches for IDs, schemas, and tool arguments; use evaluators/rubrics for prose. When answers require exact figures like 14 days, pair factual rules with evaluators checking phrasing.

### 11.4. Track Flake Rates

Record how often a case flips PASS/FAIL across repeated runs, judge versions, and providers/models. Unstable cases should be reviewed to refine rubrics/datasets—never silently downgrade severity or remove them from the suite.

## 12. Keeping Pipelines Secure and Controlling Costs

CI often holds secret access and runs on pull requests. Design tests so keys cannot leak and side effects never run live.

### 12.1. Secrets and External Providers

- Use CI secret stores; never write API keys into manifests, logs, or artifacts.
- Never expose provider secrets to pull requests from untrusted forks.
- Separate dev/test credentials from production.
- Scope permissions and quotas per job.
- Mask headers, tokens, and sensitive tool arguments in logs.
- Never send raw production context to external LLM judges without authorization.

### 12.2. Tool Fixtures and Side Effects

Read-only status tools should use stubs/sandboxes with fixed fixture versions. Tools creating transactions, issuing refunds, sending emails, or mutating data must be faked/mocked or isolated. Enforce authorization in the backend; prompts are not a security boundary.

### 12.3. Concurrency and Rate Limits

Bound in-flight cases and provider calls; enforce RPM/TPM via shared rate limiters matching quotas. A 4-worker runner can still exceed quotas if each case makes multiple model calls or multiple CI jobs run concurrently.

### 12.4. Splitting Budgets by Pipeline Stage

| Stage | Goal | Suggested Budget |
| --- | --- | --- |
| Unit/contract | Fast, deterministic | Zero real LLM calls |
| PR semantic smoke | Early bug detection | Small dataset, low concurrency |
| Nightly full | Broad coverage | Higher quota and cost budget, bounded |
| Pre-release repeated critical | Confidence on high-risk cases | Deliberate repetitions, save all attempts |
| Production sample | Drift tracking | Dedicated sampling policy and budget |

### 12.5. Tracking Cost

\[
\mathrm{estimatedCost}
=\frac{\mathrm{inputTokens}\cdot\mathrm{inputPricePerMillion}}{10^6}
+\frac{\mathrm{outputTokens}\cdot\mathrm{outputPricePerMillion}}{10^6}.
\]

This is an estimation formula; store rate table/version and sum usage across every model call—including generation, tool rounds, and judges. Separate application cost from evaluator cost. Actual costs may include embeddings, reranking, retries, caching, and infrastructure.

## 13. Java Example: Regression Contract Tests for RAG and Tools

The example below illustrates deterministic assertions over evidence collected by the application. It does not call real providers and does not replace integration tests.

~~~java
import java.util.List;
import java.util.Set;

public final class AiRegressionAssertions {

    public record RetrievalEvidence(
            List<String> retrievedDocumentIds,
            List<String> effectiveContextDocumentIds) {}

    public record ToolEvent(
            String toolName,
            String orderId,
            String authorization,
            String status) {}

    public static void assertRequiredSourceRetrieved(
            RetrievalEvidence evidence,
            String requiredDocumentId) {

        if (!evidence.retrievedDocumentIds()
                .contains(requiredDocumentId)) {
            throw new AssertionError(
                    "Required source missing: " + requiredDocumentId);
        }
    }

    public static void assertSourceReachedModelContext(
            RetrievalEvidence evidence,
            String requiredDocumentId) {

        if (!evidence.effectiveContextDocumentIds()
                .contains(requiredDocumentId)) {
            throw new AssertionError(
                    "Required source was not in effective context");
        }
    }

    public static void assertExpectedToolCall(
            List<ToolEvent> events,
            String expectedTool,
            String expectedOrderId) {

        boolean matched = events.stream().anyMatch(event ->
                expectedTool.equals(event.toolName())
                && expectedOrderId.equals(event.orderId())
                && "ALLOWED".equals(event.authorization())
                && "SUCCESS".equals(event.status()));

        if (!matched) {
            throw new AssertionError(
                    "Expected authorized tool invocation was not observed");
        }
    }

    public static void assertNoUnexpectedTool(
            List<ToolEvent> events,
            Set<String> allowedTools) {

        boolean unexpected = events.stream()
                .anyMatch(event -> !allowedTools.contains(event.toolName()));

        if (unexpected) {
            throw new AssertionError("Unexpected tool invocation");
        }
    }

    private AiRegressionAssertions() {}
}
~~~

### 13.1. Retrieved Documents and Effective Context Differ

`assertRequiredSourceRetrieved` verifies the retriever returned the source; `assertSourceReachedModelContext` verifies that document actually entered the final context. A pipeline might retrieve the right document yet filter or truncate it before calling the model.

To verify groundedness, actual context and answer are needed; checking document IDs alone does not prove every claim is supported.

### 13.2. Tests Must Not Depend on Shared Mutable State

Each case needs evidence tagged with its exact `caseId`/`attemptId`. Never share globals like `lastRetrievedDocuments` or `currentQuestion` across parallel workers. For multi-turn cases, keep dedicated sessions per case and preserve turn order.

## 14. JUnit: Testing Contract and Regression Rules

A simple JUnit suite can verify the assertions above:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class AiRegressionAssertionsTest {

    @Test
    void requiredSourceMustBeRetrievedAndPassedToModel() {
        var evidence = new AiRegressionAssertions.RetrievalEvidence(
                List.of("policy-v3#refund"),
                List.of("policy-v3#refund"));

        assertDoesNotThrow(() ->
                AiRegressionAssertions.assertRequiredSourceRetrieved(
                        evidence, "policy-v3#refund"));

        assertDoesNotThrow(() ->
                AiRegressionAssertions.assertSourceReachedModelContext(
                        evidence, "policy-v3#refund"));
    }

    @Test
    void retrievedButFilteredSourceIsARegression() {
        var evidence = new AiRegressionAssertions.RetrievalEvidence(
                List.of("policy-v3#refund"),
                List.of("faq-general"));

        assertThrows(AssertionError.class, () ->
                AiRegressionAssertions.assertSourceReachedModelContext(
                        evidence, "policy-v3#refund"));
    }

    @Test
    void requiredToolMustUseExpectedArgumentsAndAuthorization() {
        var events = List.of(
                new AiRegressionAssertions.ToolEvent(
                        "getOrderStatus", "DH-123", "ALLOWED", "SUCCESS"));

        assertDoesNotThrow(() ->
                AiRegressionAssertions.assertExpectedToolCall(
                        events, "getOrderStatus", "DH-123"));
    }

    @Test
    void wrongToolArgumentsFailEvenIfToolNameMatches() {
        var events = List.of(
                new AiRegressionAssertions.ToolEvent(
                        "getOrderStatus", "DH-999", "ALLOWED", "SUCCESS"));

        assertThrows(AssertionError.class, () ->
                AiRegressionAssertions.assertExpectedToolCall(
                        events, "getOrderStatus", "DH-123"));
    }

    @Test
    void unexpectedToolIsRejected() {
        var events = List.of(
                new AiRegressionAssertions.ToolEvent(
                        "refundOrder", "DH-123", "ALLOWED", "SUCCESS"));

        assertThrows(AssertionError.class, () ->
                AiRegressionAssertions.assertNoUnexpectedTool(
                        events, Set.of("getOrderStatus")));
    }
}
~~~

These are unit tests for contract assertions. Integration tests must verify that evidence is captured accurately from real Spring AI advisors/models/tools in a test environment. Passing hand-crafted evidence directly into assertions does not prove the pipeline captured it unless the integration boundary is tested.

## 15. Example CI Pipeline Structure

CI providers and job syntaxes differ. Below is **neutral YAML pseudocode** describing stage ordering; it is not a runnable workflow file for GitHub Actions, GitLab CI, or Jenkins.

~~~yaml
stages:
  - validate
  - contract-tests
  - ai-smoke
  - full-regression
  - compare
  - release-gate

validate:
  run:
    - compile
    - unit-tests
    - validate-prompt-and-dataset-schemas

contract-tests:
  needs: [validate]
  run:
    - rag-retrieval-contract-tests
    - tool-schema-and-authorization-tests
    - memory-isolation-tests

ai-smoke:
  needs: [contract-tests]
  suite: pr-smoke
  limits:
    maxInFlightCases: 2
    maxProviderCalls: 2
    maxAttempts: 1
  run:
    - generate-attempts
    - collect-evidence
    - run-semantic-evaluators
    - write-report

full-regression:
  trigger: nightly-or-release
  suite: full-regression
  limits:
    maxInFlightCases: 4
    maxAttempts: 2
  run:
    - verify-dataset-snapshot
    - execute-all-cases
    - score-required-metrics
    - collect-telemetry

compare:
  needs: [ai-smoke, full-regression]
  run:
    - verify-baseline-approval
    - verify-comparison-contract
    - compare-by-case-id
    - export-regression-list

release-gate:
  needs: [compare]
  run:
    - validate-coverage-and-error-rates
    - validate-quality-and-critical-cases
    - validate-latency-and-cost
    - publish-decision-artifacts
~~~

In a real CI platform, map each stage to concrete jobs/steps, pin action/plugin/dependency versions, configure artifact retention, and protect secrets using the platform's mechanisms.

### 15.1. PR Jobs Must Be Fast and Meaningful

A PR smoke job only needs change-relevant cases plus a stable critical set. If `tool schema` changes, trigger the tool contract suite; if chunking/embeddings change, run the retrieval suite; if generation prompts change, run matching semantic cases.

However, do not rely solely on file-path filters: editing a shared library can affect many components. Keep scheduled full suites and pre-release runs to cover the limits of selective testing.

### 15.2. Artifacts Must Be Saved When Pipelines Fail

Even when a gate blocks, save the summary report, failure list, attempt evidence refs, manifest, and secret-scrubbed logs. Developers need to see **which case failed and why** directly in the PR, not just "job failed."

## 16. Turning Results into Pull Request Feedback

A PR comment or attached report should be concise while containing enough metrics for decisions.

Illustrative example:

~~~text
AI Regression — BLOCKED

Suite: pr-smoke
Dataset: support-regression-v5
Baseline: approved-baseline-v4
Candidate: pr-4821

Execution:
  Selected: 20
  Completed: 19
  Technical errors: 1
  Skipped: 0

Quality:
  PASS: 16
  FAIL: 2
  NOT_EVALUATED: 1
  Evaluated pass rate: 16 / 18 = 88.9%

Regressions:
  REFUND-001 — factual correctness PASS -> FAIL
  ORDER-004 — tool arguments mismatch

Operational:
  Provider timeout: 1
  p95 latency: 2.9 s (budget 2.5 s)

Artifacts:
  summary.json
  failures.jsonl
  run-manifest.json
~~~

This is a hypothetical example. Counts must stay consistent per report policy; `NOT_EVALUATED` must not enter the quality pass-rate denominator, while coverage and technical errors must still appear.

### 16.1. Linking to Failure Details

Each failure row should include:

- `caseId` and `attemptId`.
- Metric, reason code, severity.
- Privacy-safe expected/actual summaries.
- Reference/retrieved/effective context refs.
- Tool event refs.
- Prompt/model/pipeline versions.
- Trace ref if available.
- Suggested next investigation step, without declaring a root cause before verification.

Never expose raw prompts, user data, API keys, or tool secrets in public PR comments.

## 17. Optimizing CI Runtime and Cost

An AI pipeline can take longer than unit tests due to networking, model generation, and evaluators. Optimize by:

1. Running unit and deterministic tests first; fail fast on obvious defects.
2. Keeping PR smoke small instead of running the full dataset on every commit.
3. Decoupling generation from scoring to re-run judges on saved evidence when needed.
4. Running bounded concurrency with a rate limiter honoring provider quotas.
5. Running change-targeted suites on PRs while keeping nightly full runs.
6. Caching immutable artifacts like dataset snapshots/index fixtures; include digests/versions in cache keys.
7. Never caching model answers across versions when testing new generation behavior.
8. Using cost-effective judges for smoke checks without silently changing judges between baseline and candidate.
9. Setting clear timeout/retry budgets; never retry endlessly to force green builds.
10. Tracking cost by PR, run, model, and evaluator.

### 17.1. Concurrency Does Not Replace Rate Limits

`maxInFlightCases=4` does not guarantee the provider stays below requests/minute limits. A single case can make multiple model calls, and multiple CI jobs can share one quota. Bound provider calls and RPM/TPM at the right layer.

### 17.2. Avoid Caching That Invalidates Experiments

Caching retrieval can make sense if keys include corpus/index snapshots and query-transform versions. However, caching generation outputs so a new candidate prompt receives an old answer makes the test meaningless. To test cache behavior itself, build a dedicated suite verifying cache keys, versions, and invalidation.

### 17.3. Failed Requests Still Incur Cost

A request that times out after partial provider processing can still consume tokens or incur charges. Never default technical-error cost to 0. Use provider-reported usage when available, and mark cost estimate unavailable when data is lacking.

## 18. Handling Flaky Tests and Evaluator Variance

CI must distinguish:

- **Model variance:** same input yields different wording or flips verdicts.
- **Provider/infrastructure errors:** 429s, timeouts, 5xx, network faults.
- **Evaluator variance:** inconsistent judge or changed judge prompts.
- **Dataset instability:** shifting sources/indices/fixtures.
- **Test harness defects:** mismatched evidence or uncaptured context.

### 18.1. Handling Rules

- Pin dataset, prompt, rubric, and judge versions.
- For critical cases, run deliberate repetitions and save every attempt.
- Use exact assertions for IDs/schemas/tool args; use rubrics for semantics.
- If a judge is unstable, calibrate against a human-labeled sample.
- Retry technical errors within budget, keep history, and separate from repeated evaluation.
- Never silently exclude flaky cases from release gates without review/waivers.
- Tag `FLAKY_UNDER_REVIEW` if needed, while preserving all observed outcomes.

### 18.2. Never Use "Retry Until Green"

A retry-until-PASS policy artificially inflates pass rates. Set `maxAttempts` upfront, select outcomes by a pre-defined rule, and report attempt failure rates. For repeated runs, report PASS/FAIL frequencies rather than cherry-picking the best run.

## 19. Release Gates and Post-Deployment

A sample gate:

~~~yaml
releaseGate:
  comparison:
    baselineApproved: true
    datasetAndRubricCompatible: true
    minPairedCoverage: 0.98
    maxCriticalPassToFail: 0
  quality:
    factualCorrectnessPassRate: ">= 0.98"
    groundednessPassRate: ">= 0.95"
    criticalCases: must-pass
  execution:
    minTechnicalCompletion: 0.99
    criticalCasesSkipped: 0
    criticalCasesNotEvaluated: 0
  operations:
    p95LatencyMs: "<= 2500"
    technicalErrorRate: "<= 0.01"
    maxEstimatedCostUsdPerRequest: 0.01
~~~

Thresholds are illustrative only. A critical factual FAIL or tool authorization FAIL can block a release even when aggregate pass rates pass. A critical `NOT_EVALUATED` can block for missing evidence without marking factual FAIL when the answer was never verified wrong.

### 19.1. Canary and Production Observation

Offline regressions cannot cover every production query, data state, and tool condition. After deployment:

- Monitor error rates, p95/p99 latency, retries, and provider throttling.
- Track model calls, tokens, and cost by version.
- Sample responses per an approved policy.
- Review high-risk factual/groundedness cases.
- Link verdicts with traces and safe evidence refs.
- Promote verified incidents into new regression cases.
- Roll back or throttle traffic if production gates are breached.

Production samples are biased if they prioritize user-reported failures. Distinguish rates inside reviewed samples from estimates for overall traffic.

### 19.2. Updating the Baseline After Candidate Approval

Never promote a new candidate to baseline automatically the moment CI turns green. Review reports, regressions, critical cases, and quality/ops gates, and obtain approval. Once promoted, create a new baseline ID and keep the old baseline for audit/rollback.

## 20. Common CI Design Mistakes

**Running only unit tests and HTTP smoke.** They cannot catch factual correctness or groundedness regressions.

**Running the full LLM suite on every PR.** Time and cost explode, tempting developers to bypass pipelines; tier your suites instead.

**Using mutable datasets.** Baseline and candidate may be scored against two different standards.

**Not pinning rubrics/judges.** Score shifts may reflect scorer changes rather than the application.

**Using reference docs instead of actual context.** Hides retrieval regressions and fakes groundedness.

**Skipping backend tool authorization checks.** Prompts are not a permission boundary.

**Treating every evaluator PASS as ground truth.** Judges require calibration and human review on critical cases.

**Retrying until green.** Distorts reliability and hides provider errors.

**Looking only at aggregate pass rates.** Misses `PASS→FAIL` regressions on critical cases.

**Lumping ERROR, SKIPPED, and NOT_EVALUATED into FAIL or dropping them.** Breaks denominators and misleads investigations.

**Failing to save artifacts when gates fail.** Developers cannot inspect failed cases or evidence.

**Comparing p95 under different load conditions.** Latency shifts cannot be attributed solely to prompts/models.

**Leaking secrets in CI logs or PR artifacts.** Risks unauthorized access and data exposure.

## 21. Hands-On Exercise: Adding Regression Evaluation to a Pipeline

**Scenario:** a Spring AI chatbot answering policy questions via RAG and calling the `getOrderStatus` tool. The team wants quality checks in CI without making every pull request take tens of minutes.

### Part A — Creating the Test Set and Baseline

1. Build a 40–60 case dataset covering current/stale sources, missing sources, tool calls, permissions, and multi-turn flows.
2. Verify reference facts, expected documents, and expected tool behavior.
3. Run baseline, storing the manifest, actual context, answers, tool events, and verdicts.
4. Review critical cases and approve the baseline.

**Output:** immutable dataset, baseline run ID, rubric/judge versions, and report.

### Part B — Creating the PR Smoke Suite

Select 8–12 representative cases, including at least one critical factual case, one missing-source case, one RAG freshness case, and one tool authorization case. Build deterministic tests first, semantic evaluators second.

**Output:** fast suite with a report stating exact scope and coverage.

### Part C — Integrating CI Jobs

Structure the pipeline:

- Validate/build/unit.
- RAG/tool contract tests.
- PR smoke semantic evaluation.
- Export summary and failure artifacts.
- Block when critical cases fail, technical errors exceed thresholds, or evaluation coverage is insufficient.

Use dedicated test secrets and tool sandboxes. Enforce concurrency/RPM limits and timeouts.

**Output:** job producing machine-readable results that developers can debug.

### Part D — Nightly Full Regression

Run the full dataset plus repeated tests on selected sensitive cases. Compare against baseline by case ID, break down by metric and group, and record retry history, tokens, latency, and cost.

**Output:** full report, regression list, evaluation gaps, and operational summary.

### Part E — Simulating a Regressive Change

Modify the prompt so the model mishandles newer documents, or adjust a filter so stale documents enter context. Confirm CI catches `PASS→FAIL` on the policy case and surfaces actual retrieved/effective context.

Next, simulate a provider timeout or judge timeout. Verify they classify as ERROR/NOT_EVALUATED rather than fake quality FAILs.

**Output:** three distinct reports covering a quality regression, a technical error, and an evaluation gap.

### Part F — Pre-Release and Canary

Execute a full candidate run, checking comparison contracts, critical gates, and latency/cost. After approval, deploy canary and monitor telemetry. Promote verified production failures into a new dataset through a review process.

**Output:** evidence-backed release decision and post-deploy observation plan.

### Acceptance Checklist

- [ ] Dataset snapshot, reference labels, and rubric version exist.
- [ ] Baseline is approved with an immutable run ID.
- [ ] PR smoke suite clearly reports scope and sample size.
- [ ] Deterministic tests verify document IDs, schemas, tool args, and permissions.
- [ ] Semantic evaluators use actual answers and effective context.
- [ ] Tool side effects are sandboxed/mocked.
- [ ] CI secrets never leak in logs or artifacts.
- [ ] Concurrency, rate limits, timeouts, and retries are bounded.
- [ ] Technical ERROR, quality FAIL, SKIPPED, and NOT_EVALUATED are separated.
- [ ] Failure list contains case/attempt/reason/evidence refs.
- [ ] Baseline comparison pairs by case ID and reports `PASS→FAIL`.
- [ ] Critical regressions and missing evidence have dedicated gates.
- [ ] p95/tokens/cost specify measurement conditions.
- [ ] Nightly/pre-release runs execute the appropriate full suite.
- [ ] Production incidents are reviewed before joining the regression dataset.
- [ ] Candidates are promoted to baseline only after approval.

### Self-Check Questions

1. Why is a green HTTP smoke test not enough to prove Spring AI application quality?
2. How do PR smoke and nightly full regression differ in purpose?
3. When modifying the embedding model, which test suites should trigger?
4. Why must actual effective context be used when scoring groundedness?
5. Can a tool case with the right answer that skipped calling the mandatory tool PASS?
6. When the judge times out after successful generation, what are the execution and evaluation statuses?
7. Why should you never retry a test until it PASSes?
8. What risk does a `latest` baseline alias introduce in CI?
9. Candidate has a higher pass rate yet has a critical `PASS→FAIL`; how should the gate respond?
10. Why does a concurrency cap not replace an RPM/TPM rate limiter?
11. Can generation outputs be cached when testing a new prompt? Why or why not?
12. When should a case be run repeatedly with all attempts saved?
13. Why does p95 require histograms/distributions rather than timer sum/count?
14. How do you turn a verified production incident into a regression test without putting sensitive data into CI?
15. What conditions must be met before a candidate becomes the new baseline?

## 22. Summary

Integrating regression criteria into CI/CD verifies Spring AI quality right where changes are made: **PR smoke** delivers fast feedback, **nightly full regression** catches broad defects, **pre-release comparison** protects the verified baseline, and **post-deploy monitoring** detects drift beyond offline datasets.

A reliable pipeline combines **deterministic checks** for schemas, retrieval, and tool contracts with **semantic evaluators** for relevance, groundedness, and factual correctness. It versions datasets/prompts/models/indices/rubrics, pairs outcomes by case ID, separates quality FAIL from technical ERROR and NOT_EVALUATED, and reports coverage, critical regressions, latency, tokens, and cost.

A green CI run is meaningful only when the report tells you **what ran, against which benchmark, with what evidence, and which critical cases shifted**. When artifacts are preserved, failures are traceable, and release gates are defined upfront, teams can ship prompt, model, and pipeline updates with greater confidence and feed verified incidents back into an ever-stronger regression suite.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
