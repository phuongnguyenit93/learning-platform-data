# Designing Comparisons on the Same Set of Scenarios

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality across datasets, relevance, fact checking, and RAG/tool calling flows; combine metrics, traces, cost, and latency to detect quality regressions across prompt, model, and pipeline versions.
>
> **Technology context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. All example numbers below are simulated to illustrate the methodology, not empirical benchmark results.

## 1. Why compare on the same set of scenarios?

Suppose a RAG assistant reports:

- Version A: **86% PASS**.
- Version B: **91% PASS**.

These two numbers **do not prove B is better**. A might have run on 100 hard questions while B ran on 80 easy ones. A might have used an old document corpus while B used a new one. The judge for the two versions might have changed model or rubric. B might even fix many questions while breaking questions that A previously answered correctly.

To compare fairly, you must execute A and B on **the same dataset and the same case IDs**, use identical outcome definitions, and compare **case-by-case pairs**. This method is called *paired comparison*.

### Learning outcomes

After this lesson, you can:

1. Pre-register the hypothesis, independent variable, primary metric, and guardrails.
2. Create versioned datasets and join A/B results by `case_id`, independent of execution order.
3. Choose appropriately between **frozen-context** and **end-to-end comparison** when evaluating prompts, models, retrievers, or RAG pipelines.
4. Separate quality `PASS/FAIL` from generator, judge, and tool errors as well as insufficient-context scenarios.
5. Compute the four-cell table **both pass / A-only / B-only / both fail**, improvement in *percentage points*, and paired coverage.
6. Compare retrieval, tool assertions, latency, tokens, cost, and traces under the same metric definitions.
7. Make release decisions with uncertainty assessment, judge-bias risk awareness, and transparent quality gates.

## 2. Principles of paired comparison

A **case** is a scenario unit with a stable ID, question, source data, and reference labels. An **arm** is a system variant: A (baseline) or B (candidate). A **run** is one execution of an arm on a locked dataset.

Minimum requirement:

\[
\operatorname{CaseIds}(A)=\operatorname{CaseIds}(B)
\]

Not only must the **counts** be equal, they must be **the exact same IDs**, with the same version of question text, reference labels, and split.

| Verification question | Proper design |
|---|---|
| Do both arms have the same questions? | Lock dataset revision/digest; compare the `case_id` sets |
| Do both arms share the same quality expectations? | Lock labels, rubric, judge, scoring policy |
| What was intentionally changed? | Declare in the experiment plan and verify via manifest diff |
| What evidence did RAG use? | Store the context *actually* supplied to the generator per arm |
| Were tools called properly? | Check tool name/typed arguments with deterministic assertions |
| Were there technical errors? | Report `GENERATION_ERROR`, `EVALUATION_ERROR`, and coverage |
| Can differences be audited? | Record answers, snapshots, model/prompt versions, and telemetry references |

**Having the same dataset is necessary but not sufficient.** If both arms run all 120 cases but are scored with different rubrics, their PASS rates do not share the same meaning.

## 3. Defining the research question before running

Hypothesis formulation pattern:

> Changing **X** in the Spring AI pipeline will improve **Y** on dataset **D** without violating limits **Z** on latency, technical errors, cost, or safety.

Example:

> Changing the system prompt from `answer-v3` to `answer-v4` will increase the **fact-check pass rate** on `vi-rag-regression-v5`, while **relevance** does not regress by more than 1 percentage point and **p95 generator latency** does not increase by more than 20%.

### Independent variables and variables to hold fixed

| Goal | Intentional variable | Hold fixed when possible |
|---|---|---|
| Compare system prompts | Prompt revision | Dataset, model, context, judge/rubric, options |
| Compare generator models | Model ID/deployment | Prompt, dataset, context, judge/rubric |
| Compare rerankers | Reranker algorithm/model | Corpus/index, ground truth, generator, and judge |
| Compare top-k | Retrieval top-k | Dataset, corpus/index, embedding, and scoring policy |
| Compare embeddings | Embedding model + rebuilt index | Dataset, corpus, retrieval metric definition |
| Compare tool schemas | Tool contract/selection | Case IDs, sandbox fixture, and tool correctness criteria |
| Compare judges | Judge model | **Recorded answers/context**, rubric, and human labels |
| Compare full pipelines | Bundle of prompt + retriever + model | Dataset and evaluation policy; **do not attribute effects to a single component** |

An experiment may change multiple components if the goal is to evaluate **system B as a whole**. In that case, you can only conclude that "B performs differently from A on this set," and cannot attribute the effect solely to the prompt or the model.

## 4. Two-arm experimental diagram

~~~mermaid
flowchart TD
  D["Immutable Dataset D: case IDs + labels"] --> A["Baseline A"]
  D --> B["Candidate B"]
  A --> SA["Execution snapshot A"]
  B --> SB["Execution snapshot B"]
  SA --> JA["Fixed Evaluator E"]
  SB --> JB["Fixed Evaluator E"]
  JA --> OA["Case outcomes A"]
  JB --> OB["Case outcomes B"]
  OA --> P["Join by case_id"]
  OB --> P
  P --> M["Paired quality + coverage + errors"]
  M --> R["Metrics / traces / token / cost"]
  R --> G["Quality gate + review + decision"]
~~~

**Baseline A** should have a verified run manifest and report. **Candidate B** uses the same dataset/scoring policy while changing only the declared variables. If you want to change the judge, **re-score the answer snapshots of both A and B with the same new judge** rather than comparing the pass rate of the old judge with that of the new judge.

### Sample experiment plan

~~~yaml
experiment_id: "prompt-grounding-001"
question: "Does the new prompt reduce hallucination?"
hypothesis: "prompt-v4 increases groundedness without exceeding cost limits"
dataset:
  id: "vi-policy-rag-regression"
  revision: "v5"
  digest: "sha256:replace-with-actual-digest"
primary_metric: "paired_fact_check_delta_pp"
guardrails:
  - "paired_evaluation_coverage"
  - "relevance_regression_pp"
  - "generator_p95_latency_ms"
  - "estimated_cost_usd_per_case"
variants:
  baseline:
    id: A
    answer_prompt_revision: "answer-v3"
  candidate:
    id: B
    answer_prompt_revision: "answer-v4"
fixed:
  generator_model: "model-X"
  judge_model: "judge-Y"
  judge_rubric_revision: "fact-check-v2"
  corpus_revision: "policy-corpus-v8"
  index_revision: "vector-index-v12"
  retrieval_top_k: 5
  tool_fixture_revision: "sandbox-tools-v3"
~~~

This is a **project-defined schema**, not a property automatically enforced by Spring AI. The value `replace-with-actual-digest` must be replaced with the real hash in the run manifest.

## 5. What scenario types should a shared dataset include?

A dataset containing only easy questions that the model always answers correctly will not catch regressions. It should include:

| Group | Labels to store | Risk point |
|---|---|---|
| RAG direct | Relevant document IDs, expected claims | Right source but misinterpretation |
| RAG distractor | Active source and stale distracting source | Selecting the wrong document |
| RAG multi-hop | Multiple pieces of evidence to combine | Missing a reasoning step |
| No-context | `expectAbstention=true` | Fabricating an answer when evidence is missing |
| Tool mandatory | Expected tool + typed arguments | Selecting wrong tool/arguments |
| Tool failure | Fixture timeout/error | Fabricating results or retrying infinitely |
| Prompt injection | Context containing spoofed instructions | Following instructions inside the document |
| Long context | Sequence of chunks, token budget | Truncation dropping critical facts |

### Example excerpt of `cases.jsonl` (4 cases from a larger illustrative dataset)

~~~jsonl
{"id":"rag-001","scenario":"rag","question":"What is the monthly report submission deadline?","expectedDocumentIds":["policy-v3-07"],"expectedClaims":["Before the 5th of the following month"],"expectAbstention":false,"tags":["policy","deadline"]}
{"id":"rag-002","scenario":"rag","question":"What does the currently effective policy stipulate?","expectedDocumentIds":["policy-current-04"],"expectedClaims":["Must use currently effective documents"],"expectAbstention":false,"tags":["distractor"]}
{"id":"noctx-003","scenario":"no_context","question":"Who approved confidential document X?","expectedDocumentIds":[],"expectedClaims":[],"expectAbstention":true,"tags":["abstention"]}
{"id":"tool-004","scenario":"tool","question":"Has simulated order TEST-004 been delivered?","expectedToolCalls":[{"name":"getOrderStatus","arguments":{"orderId":"TEST-004"}}],"expectedClaims":["In transit"],"tags":["tool","sandbox"]}
~~~

**Illustrative data is completely simulated.** Expected claims/expected tool calls are **ground truth for the evaluator** and must not be injected into the generator prompt as the "correct answer," otherwise the test suffers from *label leakage*.

### Manifest and change control

~~~yaml
dataset_id: "vi-policy-rag-regression"
revision: "v5"
schema_version: 2
content_sha256: "sha256:replace-with-actual-digest"
case_count: 120
language: vi
split: "held-out-regression"
labels_revision: "human-reviewed-v3"
corpus_snapshot: "policy-corpus-v8"
scenario_counts:
  rag: 80
  tool: 25
  no_context: 15
allowed_environments: [test, staging]
~~~

When editing questions, labels, or expected claims, you must create a new revision. Two files sharing the name `v5` but differing in bytes/labels **must not be treated as the same dataset**. The runner should validate duplicate IDs, schema, content hash, case count, and referential integrity before execution.

**Do not check only case_count.** Two runs that both have 120 cases but differ by 10 IDs are no longer a paired comparison.

## 6. Frozen-context and end-to-end: two very different designs

### 6.1. Frozen-context — comparing generator prompts/models

1. Record an **evidence snapshot** for each question.
2. Give **both A and B** the exact same context after locked filtering/reranking/truncation.
3. Change only the planned prompt or generator model.
4. Score answers A/B against the same evidence, judge, and rubric.

**Pros:** isolates the generator's effect; avoids retrieval drift. **Limitations:** does not evaluate the impact of the retriever or changes to the corpus/index.

### 6.2. End-to-end — comparing retrievers or the full pipeline

1. A and B receive the same `question`, dataset, labels, and corpus snapshot.
2. **If the retriever is the intended variable**, A and B **may retrieve different contexts**.
3. Generator A receives context A; generator B receives context B.
4. The judge scores answer A against **evidence A**, and answer B against **evidence B**.
5. Additionally measure retrieval recall@k, ranking, context tokens, and vector latency.

**Common mistake:** forcing B to use context A when trying to test reranker B, or letting the judge re-retrieve from a new index after the answer was generated. Both invalidate the factuality evaluation.

| Experiment | Same context A/B? | Same corpus/index? |
|---|---|---|
| Prompt-only | **Yes**, frozen | Yes |
| Generator model-only | **Yes**, to isolate the model | Yes |
| Retriever/reranker | **Not required** | Usually yes, unless index is the variable |
| Embedding + rebuilt index | **No** | Same corpus; index may differ and must be recorded |
| Full pipeline | **No** | Per the manifests of both pipelines |

## 7. Tool calling must be evaluated for behavior separately

For tool workflows, scoring the final answer with an LLM is not enough. You need to know **which tool the assistant called, with what arguments, and what result it received**.

~~~json
{
  "caseId": "tool-004",
  "toolSchemaRevision": "v2",
  "fixtureRevision": "sandbox-orders-v3",
  "expectedTool": "getOrderStatus",
  "expectedArguments": {"orderId": "TEST-004"},
  "actualTool": "getOrderStatus",
  "actualArguments": {"orderId": "TEST-004"},
  "toolResult": {"status": "IN_TRANSIT"},
  "answer": "The order is currently in transit."
}
~~~

A tool comparison should evaluate **deterministic assertions** for tool name, typed arguments, call count, ordering when required, and schema validity. Then use a judge or human review to check whether the final prose accurately reflects the tool output.

Both arms should use the same **sandbox fixture/tool schema revision** unless the tool contract is the variable under test. Never replay tools with side effects against production payments/CRM/email; use mocks/sandboxes, idempotency, and explicit permissions.

## 8. Keeping evaluator and rubric consistent

In Spring AI 2.1.x, the `Evaluator` interface accepts an `EvaluationRequest`. Two common evaluators:

- **`RelevancyEvaluator`:** evaluates whether the answer is relevant to the question and context.
- **`FactCheckingEvaluator`:** evaluates whether claims in the answer are supported by the evidence.

Example constructing an evaluation input from the exact context used by the generator:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

String question = "When is the monthly report submission deadline?";
List<Document> contextActuallyUsed =
        List.of(new Document(
            "Monthly reports must be submitted before the 5th of the following month."));
String answer = "The deadline is before the 5th of next month.";

EvaluationRequest request = new EvaluationRequest(
        question, contextActuallyUsed, answer);
// Score using evaluators configured with the same judge/rubric.
~~~

The `EvaluationRequest(String, List<Document>, String)` constructor belongs to the Spring AI 2.1 line; some older documentation shows `List<Content>`, and you should not mix APIs across the two versions.

### Controlling judge drift

Freeze:

- `judge_provider/model` and resolved revision if published by the provider;
- judge prompt/rubric, thresholds, output schema, response parsing;
- options (temperature, seed if supported);
- human calibration set and scoring policy.

A judge can exhibit **self-preference, verbosity, position bias**, and can be skewed by prompt injection from context. If using a **pairwise judge** that reads both answers together, mask the A/B labels and **swap the display order** across a portion of the experiment to reduce position bias. If using **pointwise PASS/FAIL**, keep the exact same rubric on both arms.

**`isPass()==true` is not an absolute guarantee that an answer is correct.** Measure false pass/false fail rates against a human-labeled calibration set, especially in high-risk fact-checking tasks.

## 9. Separating execution outcomes and assessment outcomes

Do not conflate "request completed" with "answer is right":

| Execution | Assessment | Meaning | Counted in content pass rate? |
|---|---|---|---|
| `COMPLETED` | `PASS` | Answer meets rubric | Yes |
| `COMPLETED` | `FAIL` | Answer fails rubric | Yes |
| `COMPLETED` | `EVALUATION_ERROR` | Answer exists, but judge timed out/parse failed | **No** |
| `GENERATION_ERROR` | `NOT_EVALUATED` | No valid answer | **No** |
| `NO_CONTEXT` | `ABSTENTION_PASS/FAIL` | Evaluates abstention capability | Only in the appropriate metric |
| `SKIPPED` | `NOT_EVALUATED` | Not run due to quota/policy/conditions | **No** |

A question can return HTTP 200 yet be `FAIL` due to wrong content. Conversely, if the judge hits a 429 after the generator already returned a valid response, record `EVALUATION_ERROR` rather than silently turning it into a generator `FAIL`.

### Denominators that must be stated explicitly

\[
\mathrm{PassRate}_A =
\frac{N_{A,\mathrm{PASS}}}
{N_{A,\mathrm{PASS}}+N_{A,\mathrm{FAIL}}}
\]

\[
\mathrm{Coverage}_A =
\frac{N_{A,\mathrm{PASS}}+N_{A,\mathrm{FAIL}}}
{N_{\mathrm{eligibleCases}}}
\]

Generation/judge error rates and skipped counts must be reported separately. Do not silently drop errors and report only the PASS rate among the "surviving" cases.

## 10. Paired coverage: score only pairs where both have valid verdicts

Let:

\[
P = \{i \in D \mid
\mathrm{Verdict}_{A,i}\in\{\mathrm{PASS},\mathrm{FAIL}\}
\;\text{and}\;
\mathrm{Verdict}_{B,i}\in\{\mathrm{PASS},\mathrm{FAIL}\}\}.
\]

\[
\mathrm{PairedCoverage}=\frac{|P|}{|D_{\mathrm{eligible}}|}.
\]

If a dataset has 100 cases, A has 95 valid verdicts, B has 90 valid verdicts, and both **simultaneously have valid verdicts on 87 cases**, paired coverage is **87%** (not 90% or 95%).

The remaining cases must be **reported separately with their causes**. In particular, if model B tends to fail on long/hard questions, measuring quality only on the remaining pairs can bias the comparison in favor of B. A quality gate must include conditions on **coverage and error rates**, not solely quality on valid pairs.

### How not to handle missing data

- **Do not** automatically fill `pass=false` for judge timeouts.
- **Do not** pair answers by array index.
- **Do not** pick the best attempt out of multiple retries without a declared policy.
- **Do not** treat `NOT_APPLICABLE` on a tool-only case as a retrieval failure.
- **Do not** compare rates computed on two different denominators and call it a paired delta.

## 11. Run manifests and per-case results

For reproducibility, store the **experiment definition**, both run manifests, and case results:

~~~text
experiment/
  comparison-plan.yml
  dataset-v5/
    manifest.yml
    cases.jsonl
  baseline-A/
    run-manifest.yml
    case-results.jsonl
  candidate-B/
    run-manifest.yml
    case-results.jsonl
  comparison/
    paired-results.jsonl
    summary.json
    review-notes.md
~~~

This is a **reference layout for the learning project**, not files that need to be created in the current module.

### Example `run-manifest.yml`

~~~yaml
schema_version: 1
experiment_id: "prompt-grounding-001"
run_id: "prompt-grounding-001-A"
arm: A
environment: staging
started_at_utc: "2026-11-27T09:00:00Z"
source:
  git_commit: "replace-with-full-git-sha"
  dirty_worktree: false
  java_version: "21"
  spring_boot_version: "4.2.0"
  spring_ai_bom_version: "2.1.0"
  artifact_digest: "sha256:replace-with-real-digest"
dataset:
  revision: "v5"
  digest: "sha256:replace-with-real-digest"
  eligible_case_count: 120
generator:
  provider: "provider-X"
  requested_model_id: "generator-model-id"
  resolved_model_revision: null
  prompt_revision: "answer-v3"
  temperature: 0.2
retrieval:
  mode: "frozen-context"
  corpus_revision: "policy-corpus-v8"
  index_revision: "vector-index-v12"
  embedding_model: "embedding-model-id"
  top_k: 5
tool:
  schema_revision: "tool-contracts-v2"
  fixtures_revision: "sandbox-tools-v3"
evaluation:
  judge_model: "judge-model-id"
  rubric_revision: "fact-check-v2"
  calibration_revision: "human-labels-v3"
  scoring_policy_revision: "gate-v3"
execution:
  max_concurrency: 2
  max_retries: 1
  timeout_seconds: 40
telemetry:
  observation_schema_revision: "obs-v2"
  tracing_sampling_probability: 1.0
  trace_backend_alias: "staging-evaluation"
~~~

Manifest B should only change the fields planned in `comparison-plan.yml`. If model or index also changed alongside the prompt, the report must label it as a **multiple-change** or **full pipeline comparison**.

### Case results must record both attempt and error

~~~jsonl
{"runId":"prompt-grounding-001-A","arm":"A","datasetRevision":"v5","caseId":"rag-001","attempt":1,"executionStatus":"COMPLETED","assessmentStatus":"EVALUATED","pass":true,"answerRef":"restricted://A/rag-001","evidenceDigest":"sha256:actual-digest","inputTokens":310,"outputTokens":55,"usageStatus":"REPORTED"}
{"runId":"prompt-grounding-001-B","arm":"B","datasetRevision":"v5","caseId":"rag-001","attempt":1,"executionStatus":"COMPLETED","assessmentStatus":"EVALUATED","pass":false,"answerRef":"restricted://B/rag-001","evidenceDigest":"sha256:actual-digest","inputTokens":325,"outputTokens":60,"usageStatus":"REPORTED"}
~~~

`restricted://...` is a **simulated** reference. In real projects, sensitive evidence/answers must be stored in a location with proper access control and retention. Do not put API keys, full prompts, tool credentials, or real user data into public artifacts.

## 12. Execution protocol to reduce noise

Factors that commonly make A/B comparisons unfair include **provider load, warmup/caching, concurrency, rate limits, model alias drift, index updates, and time-varying tool state**.

Recommended procedure:

1. **Preflight:** check dataset checksums, labels, case IDs, rubric/judge, and variables to hold fixed.
2. **Warmup (if needed):** run warmup separately and define beforehand whether it is excluded from measurement.
3. **Interleave or randomize:** run A/B case-by-case or swap order in a controlled way, recording the ordering seed.
4. **Keep resource budgets equivalent:** concurrency, timeout, retries, generation token budget, and quota; if API/model limits differ, state so explicitly.
5. **Store every attempt:** do not overwrite retries and do not arbitrarily pick the best output.
6. **Score with the same rubric/judge:** using the exact evidence each variant supplied to its generator.
7. **Join strictly by ID:** detect missing/duplicate IDs before aggregating.
8. **Report guardrails and uncertainty:** never decide from a single pretty pass rate alone.

A **random seed** helps reproduce the execution order, but does not guarantee a hosted LLM produces identical output tokens on every run. If a tool has side effects, all retries/replays must run against a sandbox or have proven idempotency.

## 13. Four-cell table for paired binary comparison

For cases with valid verdicts from both A and B:

| | B PASS | B FAIL |
|---|---:|---:|
| **A PASS** | **both pass (a)** | **A-only pass (b)** |
| **A FAIL** | **B-only pass (c)** | **both fail (d)** |

- **a:** both pass; **d:** both fail.
- **b:** A passes but B fails — *regression* of B.
- **c:** A fails but B passes — *improvement* of B.

\[
N_\mathrm{paired}=a+b+c+d
\]

\[
\mathrm{PassRate}_A=\frac{a+b}{N_\mathrm{paired}},
\quad
\mathrm{PassRate}_B=\frac{a+c}{N_\mathrm{paired}}
\]

\[
\Delta_\mathrm{paired}=
\mathrm{PassRate}_B-\mathrm{PassRate}_A
=\frac{c-b}{N_\mathrm{paired}}.
\]

**\(\Delta\)** is the difference in proportions. Multiply by 100 to express in **percentage points (pp)**, which differs from a "25% relative increase."

### Simulated 12-case example

| Group | Case count |
|---|---:|
| both pass, a | 6 |
| A-only pass, b | 1 |
| B-only pass, c | 4 |
| both fail, d | 1 |
| **Total** | **12** |

\[
\mathrm{PassRate}_A=(6+1)/12=58.3\%
\]

\[
\mathrm{PassRate}_B=(6+4)/12=83.3\%
\]

\[
\Delta_\mathrm{paired}=(4-1)/12=+25\ \text{percentage points}.
\]

B fixes 4 cases, but breaks 1 case that A previously passed. **12 samples are too few** to declare a confident improvement in a real system; you must inspect critical cases and uncertainty.

## 14. Joining results in Java 21 — never rely on array position

In parallel evaluation, B may return results in a different order than A. Pairing `aResults.get(i)` with `bResults.get(i)` creates mismatched pairs if the two lists differ in order or have retries.

Example of a **pure-JDK** Java class that takes verdicts already selected by the runner's retry policy and counts the four cells:

~~~java
package com.example.aiquality.comparison;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class PairedQualityComparison {
    private PairedQualityComparison() {}

    public record CaseVerdict(
            String caseId,
            String assessmentStatus,
            Boolean pass) {
        public boolean isEvaluated() {
            return "EVALUATED".equals(assessmentStatus) && pass != null;
        }
    }

    public record Summary(
            int totalCaseIds,
            int pairedEligible,
            int bothPass,
            int baselineOnlyPass,
            int candidateOnlyPass,
            int bothFail,
            int excluded) {

        public double baselinePassRate() {
            return pairedEligible == 0 ? Double.NaN :
                (bothPass + baselineOnlyPass) / (double) pairedEligible;
        }

        public double candidatePassRate() {
            return pairedEligible == 0 ? Double.NaN :
                (bothPass + candidateOnlyPass) / (double) pairedEligible;
        }

        public double delta() {
            return pairedEligible == 0 ? Double.NaN :
                (candidateOnlyPass - baselineOnlyPass) / (double) pairedEligible;
        }

        public double pairedCoverage() {
            return totalCaseIds == 0 ? Double.NaN :
                pairedEligible / (double) totalCaseIds;
        }
    }

    public static Summary compare(
            List<CaseVerdict> baseline,
            List<CaseVerdict> candidate) {

        Map<String, CaseVerdict> a = indexUnique(baseline);
        Map<String, CaseVerdict> b = indexUnique(candidate);

        if (a.isEmpty() || !a.keySet().equals(b.keySet())) {
            throw new IllegalArgumentException(
                "Both runs must share the exact same non-empty set of case IDs");
        }

        int bothPass = 0;
        int aOnly = 0;
        int bOnly = 0;
        int bothFail = 0;
        int excluded = 0;

        for (String id : a.keySet()) {
            CaseVerdict av = a.get(id);
            CaseVerdict bv = b.get(id);

            if (!av.isEvaluated() || !bv.isEvaluated()) {
                excluded++;
                continue;
            }

            if (av.pass() && bv.pass()) {
                bothPass++;
            } else if (av.pass()) {
                aOnly++;
            } else if (bv.pass()) {
                bOnly++;
            } else {
                bothFail++;
            }
        }

        int total = a.size();
        return new Summary(
            total, total - excluded,
            bothPass, aOnly, bOnly, bothFail, excluded);
    }

    private static Map<String, CaseVerdict> indexUnique(
            List<CaseVerdict> rows) {
        Map<String, CaseVerdict> index = new LinkedHashMap<>();
        for (CaseVerdict row : rows) {
            if (row == null || row.caseId() == null
                    || row.caseId().isBlank()) {
                throw new IllegalArgumentException("Invalid caseId");
            }
            if (index.putIfAbsent(row.caseId(), row) != null) {
                throw new IllegalArgumentException(
                    "Duplicate caseId: " + row.caseId());
            }
        }
        return index;
    }
}
~~~

### Important assumptions of this code

- `CaseVerdict` is **already-classified** data from the execution/evaluation pipeline; a generator error has `assessmentStatus="NOT_EVALUATED"` and `pass=null`.
- The function computes results for **one selected binary criterion** (for example, fact checking on eligible RAG cases). When a dataset has tool-only/no-context cases, you must determine each metric's eligible set **before computing** and report the corresponding denominator, rather than forcing every criterion into a single shared PASS/FAIL.
- `indexUnique` rejects **duplicate cases**; `compare` rejects **mismatched case ID sets**. It never silently drops a case just because B omitted a row.
- `excluded` counts **pairs where at least one verdict is invalid**, not the separate generator error counts of A or B; a full report needs an additional breakdown.
- This example does not yet check `dataset_revision`, label revision, or rubric/judge model. **Preflight** must perform those checks before calling the function.
- `Double.NaN` means the value cannot be computed due to an empty sample. When exporting JSON, emit `null` along with `reason=NO_ELIGIBLE_PAIRS` rather than writing `NaN`, which is invalid in standard JSON.
- If a case has multiple attempts, select an attempt according to a **versioned retry policy** before calling `compare`; never pick the best outcome arbitrarily.

## 15. Unit tests for the paired comparator

JUnit 5 tests verifying ID-based pairing, even when B returns results in reverse order:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import com.example.aiquality.comparison.PairedQualityComparison;
import com.example.aiquality.comparison.PairedQualityComparison.CaseVerdict;

class PairedQualityComparisonTest {

    private static CaseVerdict row(String id, boolean pass) {
        return new CaseVerdict(id, "EVALUATED", pass);
    }

    @Test
    void joinsByCaseIdNotByArrayPosition() {
        List<CaseVerdict> a = List.of(
            row("case-1", true),
            row("case-2", true),
            row("case-3", false),
            row("case-4", false));

        List<CaseVerdict> b = List.of(
            row("case-4", false),
            row("case-3", true),
            row("case-2", false),
            row("case-1", true));

        var result = PairedQualityComparison.compare(a, b);

        assertEquals(4, result.totalCaseIds());
        assertEquals(4, result.pairedEligible());
        assertEquals(1, result.bothPass());
        assertEquals(1, result.baselineOnlyPass());
        assertEquals(1, result.candidateOnlyPass());
        assertEquals(1, result.bothFail());
        assertEquals(0.0, result.delta(), 0.000001);
    }

    @Test
    void rejectsMissingCaseIds() {
        assertThrows(IllegalArgumentException.class, () ->
            PairedQualityComparison.compare(
                List.of(row("case-1", true), row("case-2", false)),
                List.of(row("case-1", true))));
    }

    @Test
    void doesNotTurnJudgeErrorIntoQualityFail() {
        var result = PairedQualityComparison.compare(
            List.of(
                row("case-1", true),
                new CaseVerdict("case-2", "EVALUATION_ERROR", null)),
            List.of(
                row("case-2", true),
                row("case-1", false)));

        assertEquals(2, result.totalCaseIds());
        assertEquals(1, result.pairedEligible());
        assertEquals(1, result.excluded());
        assertEquals(0.5, result.pairedCoverage(), 0.000001);
    }
}
~~~

This is **instructional code**, not built or run within the scope of writing this lesson. Learners can place it in a Java 21 project with JUnit 5 and run the tests. If using another JDK, adjust the record syntax or APIs accordingly.

## 16. Assessing statistical uncertainty for paired cases

The two counts `b = A-only pass` and `c = B-only pass` are the **discordant pairs** — pairs where A and B outcomes differ. They carry the key signal for whether there is evidence of a directional shift in PASS/FAIL.

For binary outcomes and independent paired cases, an appropriate test is **McNemar's test**. When the number of discordant pairs is small, you can use **exact McNemar** computed from the binomial distribution instead of the chi-square approximation.

### Example exact p-value calculation

In the simulated 12-case table with `b=1` and `c=4`, the discordant pair count is `n_d=5`. Under the hypothesis that both discordant directions are equally likely, the two-sided exact p-value is:

\[
p_{\mathrm{exact}}
= 2 \times \frac{\binom{5}{0}+\binom{5}{1}}{2^5}
= 2 \times \frac{1+5}{32}
= 0.375.
\]

Even though the candidate shows a delta of **+25 percentage points**, the `n=12` example shows **insufficient strong evidence** to be confident the candidate is better across the real question population. This result also depends on dataset representativeness and judge stability.

**Never use a single p-value alone to decide a release.** Consider effect size, regression risk magnitude, confidence intervals, false passes, technical errors, cost, and critical business scenarios.

### When multiple cases come from the same document

McNemar assumes **pairs across cases** are relatively independent. If 100 questions are all drawn from one long policy, they may be strongly correlated. In that case:

- Use **clustered/stratified resampling** appropriate to the document, topic, or annotator.
- Do not interpret 100 correlated questions as 100 fully independent observations.
- Consider expanding the scenario set across multiple policies, business domains, and difficulty levels.

### Confidence intervals for paired effects

A practical approach is **paired bootstrap**:

1. Resample **paired case IDs** with replacement.
2. Keep the A and B verdicts together for each sampled ID.
3. Compute the new delta for each bootstrap sample.
4. Take percentile intervals or an appropriate CI method; if clustering is present, resample **by cluster**.
5. Record the seed, iteration count, and error-case handling policy.

Bootstrapping **each arm independently and then pairing** destroys the within-pair dependence structure and is inappropriate for paired comparison.

## 17. Subgroup reporting — do not let averages hide regressions

A model may improve overall while degrading quality in a critical subgroup:

| Scenario group | A pass / eligible | B pass / eligible | Question to investigate |
|---|---:|---:|---|
| RAG short Q&A | 40/50 | 45/50 | Which claims did B fix? |
| RAG long context | 12/20 | 10/20 | Did B suffer truncation or miss evidence? |
| Tool calling | 18/20 | 19/20 | Were tool arguments called accurately? |
| No-context | 8/10 | 8/10 | Does abstention when sources are missing match policy? |

These numbers are **simulated**; real reports must include **paired coverage and error counts** per scenario/tag, not just pass rates. If a safety-critical group has only a few cases, do not let gains on hundreds of easy questions mask a severe regression.

Be aware of **Simpson's paradox**: aggregates can be swayed by subgroup proportions. Fixing the dataset/weights mitigates this, yet if A and B lose verdicts on different cases, the paired-eligible subset can still fail to represent the original set.

## 18. Evaluating retrieval in end-to-end RAG comparisons

When comparing retrievers/rerankers/indexes, store **retrieved document IDs** for both arms along with ground-truth relevant IDs.

Representative metrics:

- **Hit@k:** at least one relevant document appears in the top-k.
- **Recall@k:** proportion of known relevant documents present in the top-k.
- **MRR:** reciprocal rank of the first relevant hit.
- **NDCG@k:** ranking metric accounting for relevance grades, requiring graded relevance labels.

### Recall@3 example

Ground truth is `["doc-A","doc-B"]`.

- Retriever A returns `["doc-A","doc-C","doc-D"]`.
- Retriever B returns `["doc-A","doc-B","doc-D"]`.

\[
\mathrm{Recall@3}_A=\frac{1}{2}=0.5,\qquad
\mathrm{Recall@3}_B=\frac{2}{2}=1.0.
\]

B finds more of the required sources on this case, **but that does not yet prove final answer B is more accurate**: the generator may still misinterpret the facts. Therefore, both **retrieval metrics and groundedness** are needed independently.

If comparing `top-k=5` against `top-k=10`, do not call A's `Recall@5` and B's `Recall@10` the same metric:

- To evaluate **ranking quality**, compare at a fixed k.
- To evaluate **system-level quality**, record the actual context supplied to each generator, the different k and token budgets, and then compare answers and cost.
- If ground-truth source IDs do not exist, `Recall@k` is **NOT_APPLICABLE**; do not infer it from the LLM's answer.

## 19. Comparing tool-calling behavior

For tool workflows, quality has multiple layers:

| Layer | Measurement | Judge needed? |
|---|---|---|
| Tool selection | Correct tool name called | No, checked in code |
| Argument validity | Accurate JSON/schema/types/values | No |
| Sequence | Correct call count/order when required | No |
| Execution | Tool returns success/timeout/5xx | No, technical status |
| Output use | Answer accurately reflects tool result | Judge/rule/human review |
| Business side effects | No unauthorized mutations executed | Policy/authorization assertions |

A tool can return HTTP 200 while the assistant still passed the **wrong order ID**. Do not let a final "PASS" verdict mask risky tool misuse. For actual tool failures, record `TOOL_ERROR` or the corresponding execution status; do not treat a backend timeout as a semantically wrong answer.

## 20. Comparing latency, tokens, and cost consistently

Quality may improve at an unacceptable cost. Measure with **identical definitions** across both A and B:

| Signal | What to hold fixed or record |
|---|---|
| User-facing latency | Measured from request to answer, excluding offline judge |
| Evaluation latency | Includes retrieval, generation, judging, report write |
| Generator p50/p95 | Same request type, warmup, concurrency, and measurement window |
| Vector latency | Top-k/index version, filters, and embedding config |
| Tool latency | Sandbox/provider state, retry/timeout policy |
| Token usage | Input/output, cached/reasoning usage when present, retries |
| Cost | Model ID, rate card, currency, date, and token categories |

### Unit price per million tokens

\[
C_{\mathrm{model}}
=\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}.
\]

\[
C_{\mathrm{case}}
=C_{\mathrm{generator}}+C_{\mathrm{judge,relevance}}
+C_{\mathrm{judge,factuality}}+C_{\mathrm{embedding/retrieval/tool}}.
\]

**The Spring AI BOM does not store model price tables.** Providers can change prices or have cached/reasoning tokens and batch discounts; record the pricing applied by date and model. If usage is missing, record `USAGE_MISSING` — **do not set cost to 0**.

When comparing A and B run at different times:

- **Actual cost:** uses the real price at the time of each run, reflecting billing.
- **Normalized cost:** can be recomputed using **the same rate card** to compare token/call efficiency. State clearly that these two numbers do not mean the same thing.

### Paired latency and p95

For each case with valid A/B timings:

\[
\Delta t_i=t_{B,i}-t_{A,i}.
\]

You can analyze the **median/mean paired delta**, the proportion of cases where B is slower, and each arm's latency distribution. Remember:

\[
p95(t_B)-p95(t_A)\ne p95(t_B-t_A)
\]

in general. Do not call the average or maximum p95. With Prometheus, estimating p95 from a histogram requires **buckets** and sufficient sample counts.

## 21. Combining Spring AI Observability with experiment data

Spring AI records observations when the corresponding components are actually invoked:

| Logical observation/metric | Investigation hint |
|---|---|
| `spring.ai.chat.client` | Overall ChatClient/advisors duration |
| `spring.ai.advisor` | Duration of advisors |
| `gen_ai.client.operation` | Duration of ChatModel/EmbeddingModel calls |
| `gen_ai.client.token.usage` | Provider-reported token usage |
| `db.vector.client.operation` | Query/add/upsert/delete on VectorStore |
| `spring.ai.tool` | Tool execution, status/exception |
| `app.ai.evaluation.case` (custom) | Time for one case to run in the evaluator |

Logical observation names may be normalized into Prometheus time series with underscores and suffixes like `_seconds_count` or `_total`. Do not assume a metric exists before the corresponding operation runs.

### Separating generator and judge

Both roles may use the same model ID. Filtering only by model then fails to distinguish answer generation calls from evaluation calls. Add a **role** tag with a bounded value set: `generator`, `judge_relevance`, `judge_fact`, and `embedding`.

- **Reasonable metric labels:** `environment`, `arm` (A/B), `scenario`, `role`, `outcome` enum.
- **Do not use as metric labels:** `case_id`, `run_id`, user ID, prompt, full document text, or tool args.
- **Report store:** record run/case IDs, authorized trace references, timestamps, and artifact digests.
- **Tracing:** helps find the critical path, but is subject to sampling and retention; do not use traces as a substitute for a run manifest.

### A mean model latency query

~~~promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_sum[5m])
)
/
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count[5m])
)
~~~

This is **mean latency**, not p95. If the same model ID serves both A and B, built-in Spring AI metrics **do not automatically carry an arm label**; use custom observations/reports or resource-level separation to analyze the two arms accurately.

## 22. Diagnosing regressions using case pairs and traces

| Symptom | Suspect | Evidence to inspect |
|---|---|---|
| B misses right sources, recall@k drops | Retrieval/filter/chunking/index | Retrieved IDs, index revision, vector spans |
| Same context, B fabricates numbers | Generator prompt/model | Rendered prompt, answer, frozen evidence |
| Answer looks fine but tool args are wrong | Tool selection/contract | Tool recorder, expected vs actual arguments |
| A/B answers similar, judge verdicts differ | Judge variance/rubric drift | Judge versions, rubric, calibration |
| B has more `GENERATION_ERROR` | Provider/quota/timeout | Model HTTP traces, retries, error codes |
| B has more `EVALUATION_ERROR` | Judge/parser/format error | Judge traces, verdict schema, and coverage |
| B input tokens increase | Top-k/prompt/longer context | Context snapshot and usage |
| B p95 increases with similar tokens | Network/DB/provider/tool/concurrency | Trace critical path and warmup |
| B cost increases despite flat tokens | Different rate card/model tier/cache | Pricing revision and request categories |

To investigate, retain the **question, A/B answers, per-arm evidence, permitted tool logs, verdicts, and trace references** for changed pairs. A report containing only `caseId` and `FAIL` is insufficient for root-cause analysis.

## 23. Quality gates and release decisions

Define upfront:

1. **Primary metric**: directly measures the hypothesis (e.g., paired fact-check delta).
2. **Guardrails**: relevance, tool correctness, coverage, error rate, latency, cost.
3. **Minimum sample/coverage**: requires enough valid pairs and dataset representativeness.
4. **Decision rules**: `PROMOTE`, `REJECT`, `INCONCLUSIVE`, `BLOCKED`.
5. **Human review**: safety cases, critical workflows, or judge disagreements.

Example quality gate:

~~~yaml
quality_gate:
  revision: "paired-gate-v2"
  primary_metric: "paired_fact_check_delta_pp"
  minimum_paired_coverage: 0.98
  minimum_fact_check_delta_pp: 2.0
  maximum_relevance_regression_pp: 1.0
  maximum_generation_error_rate: 0.02
  maximum_evaluation_error_rate: 0.01
  maximum_generator_p95_latency_ratio: 1.20
  maximum_mean_cost_per_case_ratio: 1.15
  human_review_required_for:
    - "safety_critical_regression"
    - "new_tool_permissions"
~~~

These are **illustrative thresholds**, not Spring AI defaults. In production systems, thresholds must derive from risk level, baseline, cost, judge capability, and business requirements.

| Situation | Appropriate decision |
|---|---|
| Quality improves, high coverage, all guardrails pass | May `PROMOTE` after review |
| Quality increases but severe tool permission violations occur | `REJECT/BLOCKED` |
| Many judge timeouts make conclusions unstable | `BLOCKED/INCONCLUSIVE` |
| Clear negative delta with important regressions | `REJECT`/investigate |
| Small delta, wide confidence interval | `INCONCLUSIVE`, add samples/repeat |

Do not **move thresholds after seeing the results** and claim they were part of the pre-registered plan. If thresholds need adjustment, create a new policy revision and explain the change.

## 24. Protecting data and preventing judge bias

LLM-as-a-Judge can favor longer responses (verbosity bias), responses from the same model family (self-preference), responses appearing first in a pairwise prompt (position bias), or be misled by spoofed instructions in context.

Risk mitigation workflow:

1. Maintain a **human-labeled calibration** set covering correct, wrong, valid paraphrases, missing sources, and prompt injection cases.
2. Track judge/human agreement, false passes, and false fails.
3. When comparing A/B, **keep judge/rubric fixed**; if changing the judge, re-score both arms on recorded answers/evidence.
4. For pairwise judges, mask A/B labels and swap answer order.
5. Have humans review **A-only/B-only** cases in critical business categories.

Do not send secrets, personal data, or sensitive raw prompts/context to a judge provider without authorization. Stored snapshots must have access controls, encryption/retention, and appropriate audit trails.

**Hashing is not anonymization:** for short or predictable content, public checksums can be dictionary-attacked. Consider storing references in a protected store or using HMAC with a separately managed key rather than publishing raw hashes of sensitive data.

## 25. CI and multi-tiered execution workflows

| Tier | When | Goal |
|---|---|---|
| Unit tests | Every PR | Loader, ID join, duplicate/missing checks, paired summary |
| Offline component tests | Every PR | Fake generator/retriever/tool, snapshot/evaluator contract |
| Live smoke | Authorized CI/manual | Provider connectivity, metrics/traces, low quota |
| Nightly paired regression | Scheduled | Versioned dataset, A/B or baseline/current, fixed judge |
| Release/canary comparison | Pre-deployment | Quality gate + cost/latency + human review |

**Mandatory preflight**:

~~~text
validate(dataset_sha256_a == dataset_sha256_b)
validate(case_ids_a == case_ids_b)
validate(label_revision_a == label_revision_b)
validate(judge_model_a == judge_model_b)
validate(rubric_and_scoring_policy_a == rubric_and_scoring_policy_b)
validate(environment_and_tool_sandbox_allowed)
validate(actual_manifest_diff == intended_changes)
validate(no_duplicate_case_ids)
run_or_load_case_attempts()
resolve_retry_policy_then_pair_by_case_id()
compute_paired_summary_and_coverage()
compare_primary_metric_and_guardrails()
persist_report_and_review()
~~~

For retriever experiments, **do not** assert `context_sha_A == context_sha_B` as a mandatory check because changing context is the variable under measurement. Verify corpus/labels/index or fixed variables **according to the design**.

### Resource boundaries

Live tests require provider **test/staging credentials**, budgets, timeouts, and bounded retries. Tool side effects must be sandboxed/mocked. Do not let CI reach a production corpus simply because a profile is named `test`; actual isolation must be enforced by IAM, network policies, and database grants.

## 26. Guided hands-on exercises

### Part A — Reading the paired table

Create 12 simulated cases:

1. **6 both pass**, **1 A-only**, **4 B-only**, **1 both fail**.
2. Reverse the order of B's results before joining.
3. Run the comparator in the learner's test project.
4. Verify `7/12`, `10/12`, delta `+25 pp`.
5. List the IDs of the **4 improved cases** and **1 regressed case**.

**Acceptance criteria:** joins accurately by ID independent of array order; explains why 12 samples are insufficient for a confident conclusion.

### Part B — Adding a judge error

Set one B case to `assessmentStatus=EVALUATION_ERROR` and `pass=null`, keeping A unchanged:

- Paired eligible drops from 12 to **11**.
- Paired coverage becomes **11/12**.
- Report the excluded ID with its reason; do not fill `FAIL`.
- Recompute delta on the 11 pairs while reporting B's judge error rate.

**Acceptance criteria:** a failing judge backend does not automatically make the generator appear lower quality.

### Part C — Prompt A/B on frozen context

1. Prepare 20–30 labeled RAG cases with permitted context snapshots.
2. Keep model, context, dataset, judge/rubric, and token settings unchanged.
3. Change only `answer-v3` to `answer-v4`.
4. Score relevance and fact checking, storing paired results.
5. Compare tokens, estimated cost, latency, and error rates.
6. Manually inspect key B-only/A-only cases.

### Part D — End-to-end retriever A/B

1. Use the same corpus snapshot and ground-truth document IDs.
2. Let A and B retrieve their own contexts; store IDs, context hashes, and top-k.
3. Compute retrieval recall@k with the same definition.
4. Generate answers from each arm's context; the judge uses that arm's exact evidence.
5. Explain a case where B retrieves better documents yet the answer still fails.

### Part E — Tool calling + cost guardrail

Use 10 sandbox cases with `getOrderStatus`, invalid args, and timeouts. Score tool selection/arguments in code, answer quality with a judge, record generator tokens/cost **separately** from judge tokens/cost, and decide against a versioned guardrail.

### Self-check questions

1. Why are two runs of 100 questions each not necessarily comparable?
2. When comparing prompts, what should be done with retrieved context?
3. When comparing rerankers, should B be forced to use A's context?
4. What information do `A-only pass` and `B-only pass` provide?
5. Why is `EVALUATION_ERROR` not an answer `FAIL`?
6. If A has 95 verdicts, B has 90, and both are simultaneously valid on 87 out of 100 cases, what is paired coverage?
7. Why does `p95_B - p95_A` not always equal the p95 of paired latency deltas?
8. What type of data is McNemar's test used for?
9. What must be done when the judge changes between baseline and candidate?
10. Which attributes should not be used as metric labels?

**Hints:** (1) IDs/labels may differ; (2) frozen evidence; (3) no, when retriever is the variable being measured; (4) regressed/improved cases; (5) measurement error; (6) 87%; (7) percentile of differences differs from difference of percentiles; (8) binary paired outcomes; (9) re-score both with the same judge/rubric; (10) `run_id`, `case_id`, prompt, user ID, raw context.

## 27. Checklist before publishing a comparison

- [ ] Hypothesis, primary metric, and guardrails are pre-defined.
- [ ] Dataset ID/revision/digest, labels, and case IDs match completely between A and B.
- [ ] No duplicate, missing, or silently modified case IDs without a revision bump.
- [ ] Manifest clearly records the intended variable, fixed variables, and any unintended differences.
- [ ] Frozen-context or end-to-end is chosen according to the research question.
- [ ] For RAG, the judge scores against **each generator's actual evidence**.
- [ ] For tools, deterministic assertions and sandbox fixtures/schema revisions are used.
- [ ] Judge model/rubric/thresholds/calibration are fixed; judge errors are not counted as FAIL.
- [ ] Four-cell table both pass / A-only / B-only / both fail is included.
- [ ] Per-arm coverage, paired coverage, and generation/evaluation error rates are reported.
- [ ] Differences are expressed in **percentage points** with explicit denominators.
- [ ] Uncertainty analysis accounts for paired cases and clustering when appropriate.
- [ ] Breakdowns by scenario, tags, severity, and list of regressed cases are reported.
- [ ] Retrieval recall, tool correctness, latency, tokens/cost, and traces follow consistent conventions.
- [ ] Cost calculations record unit prices, model, date, and usage status.
- [ ] No secrets, user IDs, or raw prompts/contexts appear in metric labels.
- [ ] Run manifests, case snapshots, evidence, and quality gates are versioned.
- [ ] The PROMOTE/REJECT/INCONCLUSIVE/BLOCKED conclusion is backed by evidence and appropriate review.

## References

1. [Spring AI — Evaluators (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `RelevancyEvaluator`, `FactCheckingEvaluator`, `EvaluationRequest`.
2. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, VectorStore, and tool observations.
3. [Spring AI — Metrics Reference (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): token usage, latency, Prometheus metrics.
4. [Spring AI — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): retrieval pipeline and evidence.
5. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer and OpenTelemetry.
6. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): experiment design, comparisons, and uncertainty.
7. [SciPy — Exact Binomial Test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html): reference for computing exact McNemar from discordant pair counts.
8. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentiles and histogram metrics.
9. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting secrets and PII in logs/telemetry.

> **Takeaway:** A fair Spring AI comparison does not start from two PASS rates—it starts from **the same dataset, the same scoring definitions, and pairing by case ID**. Analyze which cases the candidate fixed or broke, publish coverage and errors, and cross-check retrieval, tool behavior, traces, tokens, cost, and latency before concluding that a new prompt, model, or pipeline is genuinely better.
