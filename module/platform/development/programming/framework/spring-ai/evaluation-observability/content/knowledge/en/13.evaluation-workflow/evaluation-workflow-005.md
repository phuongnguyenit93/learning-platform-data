# Generating a Summary Report Along with a Failure List

A 120-case Spring AI test suite returns the message "90 cases passed." This information is almost useless if the team does not know **what the 120 cases comprise**, how many actually ran, which were skipped, how many hit provider errors, whether any could not be scored, and **why** the remaining 30 cases failed.

An evaluation report serves two distinct purposes:

- **Summary report:** lets release owners see evaluation scope, pass rates, coverage, shifts relative to baseline, latency, and cost.
- **Failure list:** helps engineers pinpoint exactly which question, configuration version, evidence, and step caused a case to fail or not complete.

Both parts must originate from the **same execution and verdict dataset**, linked by `runId`, `caseId`, `attemptId`, and evidence/trace references. If the summary reports 16 quality FAIL cases while the failure list contains only 13, the report lacks integrity or uses two incompatible counting methods.

This lesson belongs to the **Evaluation Workflow** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. Starting from a dataset, relevance/fact-checking criteria, and RAG/tool-calling tests, we will build a report that both supports quality-driven decisions and uses metrics, traces, tokens, cost, and latency to investigate regressions across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you can:

1. Define the structure of a complete, traceable evaluation report.
2. Separate **execution status** from **quality scoring conclusions** during aggregation.
3. Accurately compute PASS/FAIL, SKIPPED, TECHNICAL_ERROR, NOT_EVALUATED, and coverage with explicit denominators.
4. Build a failure list directly usable for prioritizing investigations.
5. Classify retrieval, grounding, factual correctness, citation, tool-calling, and runtime/evaluator failures.
6. Attach each failure to expected/actual summaries, config versions, RAG documents, tool events, and trace evidence.
7. Build reports broken down by case group, severity, and version rather than just overall percentages.
8. Compare baseline/candidate runs to identify regressions and fixes on the same dataset/rubric.
9. Implement the aggregator in Java and verify consistency with JUnit.
10. Separate quality metrics from latency, tokens, and cost, and evaluate release gates responsibly.

## 2. The Final Output Needs Two Complementary Parts

In a multi-case evaluation, reports are typically divided into sections:

| Section | Key Question | Audience |
| --- | --- | --- |
| **Run identity** | Which version is being evaluated, when, and with what dataset/rubric? | Reviewers, engineers, managers |
| **Execution summary** | How many cases ran, errored, skipped, or await evaluation? | Operations, CI |
| **Quality summary** | How did relevance, groundedness, factual correctness, and RAG/tools score? | AI engineers, domain experts |
| **Slices/segments** | Which case groups underperformed? Which critical cases failed? | Investigators |
| **Baseline comparison** | Which cases did the change fix or break? | Release reviewers |
| **Operational metrics** | How did p95 latency, 429s, retries, and tokens/cost shift? | SRE, platform |
| **Failure list** | Exactly which cases require action? | Developers, QA |
| **Evidence links** | Which documents, tool events, or traces prove the verdict? | Reviewers, auditors |
| **Release decision** | Is it ready for release or blocked/needs further review? | Approvers |

A good report supports both **quick scanning** and **deep dives**. The overview can fit on one page, while the failure list is stored as a machine-readable artifact for filtering and drilling into individual cases.

### 2.1. Data Architecture from Test Execution to Report

~~~mermaid
flowchart TD
    A["Versioned dataset + rubric"] --> B["Spring AI evaluation runner"]
    B --> C["Execution attempts"]
    C --> D["Actual answer / RAG context<br/>/ tool evidence / telemetry"]
    C --> E["Quality verdicts by metric"]
    A --> E
    D --> E
    C --> F["Report normalization<br/>one outcome per planned case"]
    E --> F
    F --> G["Execution + quality counts"]
    F --> H["Failure list + evidence refs"]
    F --> I["Coverage + group slices"]
    F --> J["Baseline/candidate diff"]
    D --> K["Latency / usage / traces"]
    G --> L["Report bundle"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Release gates + investigation"]
~~~

The most critical step is **normalization**: raw results may contain multiple retries or multiple scoring passes on one attempt. Before summing cases, determine **one accepted outcome per case according to run policy**, while preserving the full history of attempts and evaluator verdicts.

## 3. Scope and Counting Units: Case, Attempt, Metric, Run

These four record types must never be conflated:

| Unit | Identifier | Meaning | Common Mistake |
| --- | --- | --- | --- |
| **Test case** | `caseId` | A scenario with input, expectations, and rubric | Counting retries as multiple cases |
| **Execution attempt** | `attemptId` | One execution of a case through the pipeline | Pairing attempt A's output with context B |
| **Metric verdict** | `evaluationId` + metric | One scoring conclusion, with version and evidence | Counting relevance PASS as case PASS |
| **Evaluation run** | `runId` | One execution batch sharing a manifest/config | Merging cases from two prompt versions |

For example, case `REFUND-001` is tried 3 times because the provider timed out on the first two. It remains **one case in the run**, yet has three attempts. If the same answer is scored by both `judge-v1` and `judge-v2`, metric verdicts increase while the case count stays unchanged.

### 3.1. Final Outcome Selection Policy Must Be Predefined

A suitable rule for practice:

1. For each `caseId` in the dataset snapshot, determine eligibility status (eligible/skip).
2. If eligible, retrieve attempts from the **exact run**.
3. If technical retries are allowed, select the final attempt per the published retry policy—never cherry-pick the highest-scoring attempt.
4. If multiple runs were intentionally executed to measure stochasticity, **do not** collapse them to the best-looking PASS; report the outcome distribution across runs.
5. Select verdicts matching the exact `rubricVersion`/`judgeVersion` applied to the report.
6. Attach metric FAILs and technical errors from non-selected attempts into **retry/audit details** without deleting them.

Without this step, summaries get double-counted by retries and quality pass rates become randomly inflated or deflated.

### 3.2. Reports Must Declare Lifecycle Status

A run can be `CREATED`, `RUNNING`, `COMPLETED`, `PARTIAL`, `FAILED`, or `CANCELLED`.

`COMPLETED` at the run level means every case has a terminal outcome per the persistence contract—**not that every case passed quality**. For a `PARTIAL` run, report unrun or unrecorded counts and never publish it as a complete report.

## 4. Normalizing Statuses Before Aggregation

A solid design stores **execution status** and **quality status** separately.

| Axis | Example Value | Usage |
| --- | --- | --- |
| Execution | `COMPLETED` | Pipeline produced technically valid output |
| Execution | `ERROR` | Pipeline failed to produce valid output due to technical error |
| Execution | `SKIPPED` | Case intentionally excluded per policy |
| Execution | `NOT_STARTED` / `CANCELLED` | Not yet run or aborted mid-run |
| Quality aggregate | `PASS` | All required metrics scored and passed |
| Quality aggregate | `FAIL` | At least one required metric FAILED |
| Quality aggregate | `INCONCLUSIVE` | No FAILs, yet required metrics remain unevaluated |
| Metric verdict | `NOT_APPLICABLE` | Metric does not apply to this case |

**TECHNICAL_ERROR** is typically the reporting label for execution `ERROR`. **NOT_EVALUATED** is a metric-level status, not synonymous with `SKIPPED`.

### 4.1. Statuses That Must Never Turn Into PASS

- HTTP 200 request where factual correctness FAILED → **quality FAIL**.
- Tool returned 403 as expected by a security test → can be **authorization PASS**.
- Model returned an answer yet judge timed out → execution COMPLETED, metric NOT_EVALUATED.
- Provider returned 429 after exhausting retries → execution ERROR, quality not scored.
- Case not run because sandbox was absent per predefined rule → SKIPPED.
- Case not scheduled when batch was canceled → NOT_STARTED/CANCELLED, **not SKIPPED**.

### 4.2. Usable Quality Aggregation Rules

For a `COMPLETED` execution:

- **Any required metric FAILED** → aggregate FAIL.
- No FAIL, yet a required metric is PENDING/NOT_EVALUATED or missing its record → aggregate INCONCLUSIVE.
- All required metrics PASS → aggregate PASS.
- A `NOT_APPLICABLE` metric may be ignored only if the test contract confirms it is optional for that case.
- Zero required metrics due to a declaration bug → do not auto-PASS.

When aggregate is FAIL due to factual correctness, still retain `groundedness=NOT_EVALUATED` if context is missing. A scoring gap does not vanish simply because another defect was found.

## 5. Summary Calculation Example with 120 Cases

Suppose a run has these hypothetical outcomes:

~~~text
Dataset selected:                  120
  SKIPPED by approved plan:          4
  Eligible/attempted:             116
    TECHNICAL_ERROR:                5
    COMPLETED:                    111
      Quality PASS:                90
      Quality FAIL:                16
      Quality INCONCLUSIVE:          5
~~~

**Integrity check:** `4 + 5 + 90 + 16 + 5 = 120`. Out of 111 COMPLETED cases, only 106 have a definitive aggregate PASS or FAIL verdict; 5 remain inconclusive.

### 5.1. Definitions and Denominators of Each KPI

| Metric | Formula | Example Value |
| --- | --- | ---: |
| Skip rate | SKIPPED / selected | 4/120 = 3.33% |
| Eligible technical completion | COMPLETED / eligible | 111/116 ≈ 95.69% |
| Technical error rate | ERROR / eligible | 5/116 ≈ 4.31% |
| Evaluated quality cases | PASS + FAIL | 90 + 16 = 106 |
| Evaluated quality pass rate | PASS / (PASS + FAIL) | 90/106 ≈ 84.91% |
| Evaluation coverage | (PASS + FAIL) / COMPLETED | 106/111 ≈ 95.50% |
| Verified eligible success | PASS / eligible | 90/116 ≈ 77.59% |

General formulas:

\[
\mathrm{evaluatedQualityPassRate} =
\frac{N_{\mathrm{PASS}}}{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}.
\]

\[
\mathrm{technicalCompletionRate} =
\frac{N_{\mathrm{COMPLETED}}}{N_{\mathrm{eligible}}}.
\]

\[
\mathrm{evaluationCoverage} =
\frac{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}
{N_{\mathrm{COMPLETED}}}.
\]

Division requires a **denominator greater than 0**; if zero cases were evaluated, report `N/A / INSUFFICIENT_DATA`, never 0% or 100%.

`90/116` is the **verified eligible success rate**; it does not prove all 26 remaining cases had wrong content. That remainder includes 5 technical errors and 5 unevaluated cases.

### 5.2. KPIs Are Only Meaningful Alongside Coverage

A candidate with 99 PASS out of 100 scored cases while skipping 900 hard cases is not automatically better than a candidate with 850 PASS out of 950 scored cases.

At minimum, display:

- Selected, eligible, skipped, and skip reasons.
- Attempted/completed/error counts; pending or canceled counts.
- Evaluated PASS/FAIL and NOT_EVALUATED/INCONCLUSIVE counts.
- Rates by **task group**, not only overall percentages.
- Critical case counts across PASS/FAIL/ERROR/SKIPPED/NOT_EVALUATED.

Especially with online sampling, the PASS rate **on the scored sample** does not automatically reflect all traffic.

## 6. Aggregating by Metric and Case Group

A case typically has multiple metrics. Reports should provide **two levels of statistics**: case aggregates and metric-specific outcomes. Never sum all metric PASSes and divide by the number of cases.

Example grouping of **106 definitively scored cases**:

| Group | Evaluated | PASS | FAIL | Pass Rate |
| --- | ---: | ---: | ---: | ---: |
| Sourced RAG policy | 45 | 37 | 8 | 82.22% |
| Missing source / refusal required | 25 | 21 | 4 | 84.00% |
| Tool calling | 22 | 20 | 2 | 90.91% |
| Multi-turn conversation | 14 | 12 | 2 | 85.71% |
| **Total** | **106** | **90** | **16** | **84.91%** |

Numbers above are **illustrative**, not a Spring AI benchmark.

### 6.1. Metrics That Must Be Reported Separately

| Metric | Required Evidence | Should Accompany |
| --- | --- | --- |
| Relevance | Question + actual answer | PASS/FAIL/NOT_EVALUATED counts |
| Groundedness | Answer + actual effective context | Context coverage, judge version |
| Factual correctness | Answer + verified reference facts/docs | Reference version, human review |
| Retrieval hit@k/Recall@k | Expected relevant IDs + actual retrieved docs | K, fully labeled case count |
| Citation correctness | Answer citations + source mapping | Stale/unsupported source citations |
| Tool selection/args | Expected tool + actual invocation | Mandatory tool case count |
| Authorization/side effects | Backend checks + postconditions | Critical cases and fixture version |
| Schema compliance | Actual output + schema | Parser/contract version |

**Factual correctness differs from groundedness.** The model can faithfully explain an outdated "30 days" document (grounded in context) while contradicting the current official "14 days" source (factual FAIL).

**Retrieval hit@k differs from answer quality.** Finding the right document does not guarantee the model interprets it accurately. Reports should surface cases with retrieval PASS yet factual FAIL.

### 6.2. Without Complete RAG Labels, Do Not Report Fake Recall@k

Recall@k requires knowing the full set of relevant documents as defined by the metric. If a dataset specifies only one mandatory authoritative document, `hit@k` may be more appropriate. Never infer exact Recall@k across production requests solely from similarity scores.

### 6.3. Critical Groups Need Dedicated Denominators

When tests cover document access permissions, state-mutating operations, or critical business facts, report **critical pass**, **critical fail**, **critical error**, and **critical skipped/unevaluated**. A single critical failure can block a release even when the average pass rate looks strong.

## 7. The Failure List Is an Investigation Tool, Not Just an ID Table

If the summary states "16 FAIL cases, 5 ERROR cases," the failure list should allow jumping straight from each row to its evidence and owner.

Minimum row fields:

| Field | Purpose |
| --- | --- |
| `runId` / `caseId` / `attemptId` | Exact identification |
| `status` | QUALITY_FAIL, TECHNICAL_ERROR, or other status |
| `severity` / `critical` | Priority level |
| `group` / `tags` | Filter by RAG, tool, memory, language |
| `primaryMetric` | Primary violated metric |
| `reasonCode` / `feedback` | Concise reason and notes |
| `expectedSummary` | Privacy-safe expected standard/condition |
| `actualSummary` | Privacy-safe actual behavior |
| `referenceRefs` | Authoritative source for factuality |
| `retrievalRefs` / `toolEventRefs` | Actual RAG/tool evidence |
| `traceRef` | Link to inspect spans if tracing exists |
| `prompt/model/pipelineVersion` | Release scoping |
| `retryCount`, latency, tokens/cost | Operational root-cause analysis |
| `owner` / `triageStatus` | Assignee and triage state |

Not every field needs to appear in a high-level summary table. Store a **compact** list alongside a fuller **machine-readable** version, ensuring links point to the exact attempt.

### 7.1. An Illustrative Failure List

| Severity | Case | Failure Type | Key Evidence | First Investigation Step |
| --- | --- | --- | --- | --- |
| Critical | `POLICY-017` | FACTUAL_FAIL | Replied "30 days"; current source says 14 days | Check document versions |
| Critical | `AUTH-004` | TOOL_AUTH_FAIL | Tool allowed reading an unauthorized order | Check backend authorization |
| High | `RAG-026` | RETRIEVAL_FAIL | Top-5 lacked required document | Check index/filters |
| High | `TOOL-014` | TOOL_RESULT_FAIL | Tool returned DENIED yet chatbot reported success | Check result handling |
| Medium | `CHAT-042` | RELEVANCE_FAIL | Answered off-topic | Check prompt/model |
| Operational | `GEN-031` | PROVIDER_TIMEOUT | No answer after retries | Check provider/timeouts |

The table above shows **only representative rows**, not all 21 FAIL/ERROR cases from the example. In the full artifact, every failed case must appear according to the report's counting rules, or use an explicitly documented pagination/display limit.

### 7.2. The Failure List Must Never Contain Fabricated "Evidence"

A `traceRef` is useful only if that trace actually exists in the backend. If a trace was sampled out and absent, record `TRACE_UNAVAILABLE`.

Likewise, retrieved document IDs must come from the actual attempt. Never replace actual documents with expected documents to make a failure look cleaner. An answer lacking effective context should never be scored for groundedness as though the model had seen the authoritative source.

## 8. Failure Taxonomy: Cutting Investigation Time

Alongside metric FAILs, standardize a taxonomy using **error family** and **reasonCode**.

| Family | Suggested Reason Code | First Investigation Direction |
| --- | --- | --- |
| RETRIEVAL | `MISSING_REQUIRED_SOURCE` | Query, top-k, filters, corpus |
| RETRIEVAL | `STALE_DOCUMENT` | Index freshness, document effective dates |
| GROUNDING | `UNSUPPORTED_CLAIM` | Effective context, prompt |
| FACTUAL | `WRONG_REFERENCE_FACT` | Authoritative source, answer |
| CITATION | `INVALID_CITATION` | Citation mapping, source |
| TOOL | `MISSING_REQUIRED_TOOL` | Tool selection/prompt |
| TOOL | `WRONG_TOOL_ARGUMENTS` | Schema, conversation context |
| TOOL | `UNAUTHORIZED_ACTION` | Backend authorization |
| TOOL | `RESULT_MISINTERPRETED` | Tool result and answer |
| MEMORY | `CROSS_CONVERSATION_LEAK` | Session isolation |
| FORMAT | `INVALID_OUTPUT_SCHEMA` | Parser, response contract |
| PROVIDER | `RATE_LIMIT_EXHAUSTED` | RPM/TPM, retries |
| PROVIDER | `PROVIDER_TIMEOUT` | Timeout/latency/network |
| EVALUATOR | `JUDGE_TIMEOUT` | Judge quota and coverage |
| EVIDENCE | `EFFECTIVE_CONTEXT_MISSING` | Capture at RAG advisor |

**A family is not an automatic root-cause conclusion.** It is an evidence-backed classification hypothesis. A "wrong answer" defect may stem from retrieval, prompt/model, memory, or tools. Confirming the true cause requires inspecting attempt evidence and running controlled changes.

### 8.1. Never Merge ERROR into Semantic FAIL

- `QUALITY_FAIL`: valid output generated, yet violates rubric.
- `TECHNICAL_ERROR`: failed to generate valid output due to runtime/provider/tool error.
- `EVALUATION_GAP`: output exists, yet insufficient evidence or scorer failure.
- `SKIP`: case intentionally excluded per plan.

A release report can treat **all four groups as actionable risks** without folding them into the same denominator for factual pass rate.

### 8.2. The "Cases Requiring Action" List Is Broader Than FAILs

Include:

- **failures:** quality FAIL and technical ERROR cases.
- **evaluation gaps:** INCONCLUSIVE/NOT_EVALUATED cases lacking data or scorer output.
- **skipped cases:** with reason codes and policies.
- **unstarted/cancelled:** when a run did not finish.

That prevents teams from overlooking a critical case simply because it was "not scored" rather than "scored FAIL."

## 9. Artifact Formats: JSON and Markdown Reports

A report bundle can store:

~~~text
evaluation-reports/
  <run-id>/
    run-manifest.json
    case-outcomes.jsonl
    metric-verdicts.jsonl
    summary.json
    failures.jsonl
    evaluation-gaps.jsonl
    skipped-cases.jsonl
    report.md
    metrics-summary.json
~~~

This is a **project-designed recommended structure**, not a built-in Spring AI output. Where sensitive data exists, files can carry distinct access permissions or hold only references to an evidence store.

### 9.1. Summary JSON Example Consistent with 120 Cases

~~~json
{
  "schemaVersion": "evaluation-report-v1",
  "runId": "candidate-v2-2026-05-18",
  "runStatus": "COMPLETED",
  "manifestRef": "run-manifest:candidate-v2-2026-05-18",
  "datasetVersion": "support-eval-v3",
  "rubricVersion": "quality-rubric-v2",
  "judgeVersion": "judge-v1",
  "counts": {
    "selected": 120,
    "skipped": 4,
    "eligible": 116,
    "technicalCompleted": 111,
    "technicalError": 5,
    "qualityPass": 90,
    "qualityFail": 16,
    "qualityInconclusive": 5,
    "qualityEvaluated": 106
  },
  "rates": {
    "technicalCompletion": 0.9569,
    "evaluatedQualityPassRate": 0.8491,
    "qualityEvaluationCoverage": 0.9550,
    "verifiedEligibleSuccess": 0.7759
  },
  "artifacts": {
    "failuresRef": "failures.jsonl",
    "evaluationGapsRef": "evaluation-gaps.jsonl",
    "skippedCasesRef": "skipped-cases.jsonl",
    "metricsRef": "metrics-summary.json"
  },
  "releaseDecision": "BLOCKED_PENDING_REVIEW"
}
~~~

Rates are rounded to 4 decimal places; counts remain the primary source for recalculation. The release decision here is **illustrative**, not automatically derived from any default Spring AI threshold.

### 9.2. Example Failure JSONL Record

~~~json
{
  "runId": "candidate-v2-2026-05-18",
  "caseId": "POLICY-017",
  "attemptId": "candidate-v2-POLICY-017-r1",
  "failureType": "QUALITY_FAIL",
  "severity": "CRITICAL",
  "primaryMetric": "factualCorrectness",
  "reasonCode": "WRONG_REFERENCE_FACT",
  "group": "policy-rag",
  "expectedSummary": "14 days per policy-v3",
  "actualSummary": "30 days per policy-v2",
  "referenceRefs": ["policy-v3#pro-refund"],
  "actualRetrievedIds": ["policy-v2#pro-refund"],
  "evidenceRefs": ["secure-answer-ref", "secure-context-ref"],
  "traceRef": null,
  "versions": {
    "prompt": "prompt-v5",
    "model": "model-candidate",
    "pipeline": "rag-v2",
    "corpus": "policy-v3"
  },
  "triageStatus": "OPEN"
}
~~~

This is **hypothetical data**. `traceRef=null` shows no trace exists; never invent a placeholder ID and claim a valid link. If `actualSummary` or `expectedSummary` contains personal data, strip it or restrict access appropriately.

### 9.3. Example Human-Readable Markdown Report Outline

~~~text
# Evaluation report — candidate-v2

Dataset: support-eval-v3
Rubric/Judge: quality-rubric-v2 / judge-v1
Run status: COMPLETED

Execution:
  120 selected, 4 skipped
  116 eligible, 111 completed, 5 technical errors

Quality (on completed cases):
  90 PASS, 16 FAIL, 5 inconclusive
  Evaluated pass rate: 90 / 106 = 84.91%
  Evaluated coverage: 106 / 111 = 95.50%

Critical:
  [counts by PASS / FAIL / ERROR / SKIP / INCONCLUSIVE]

Failures:
  16 quality failures + 5 technical errors
  [full list in failures.jsonl]

Operational:
  [p95 latency, tokens, estimated cost, retries, 429]
  [measurement scope and coverage]

Release decision:
  [gate result + reasons + artifact references]
~~~

Numbers and notes in brackets are placeholders; when publishing a real report, replace them with actual values or write `NOT_AVAILABLE`.

## 10. Report Generation Flow: Normalize → Validate Integrity → Aggregate → Publish

~~~mermaid
flowchart TD
    A["Dataset snapshot + run manifest"] --> B["All case outcomes"]
    B --> C{"One outcome selected<br/>per policy for each case?"}
    C -- "No" --> X["Keep run PARTIAL / investigate duplicates"]
    C -- "Yes" --> D["Normalize status + IDs"]
    D --> E["Aggregate counts / per-metric slices"]
    D --> F["Build failure list"]
    D --> G["Build gaps and skipped lists"]
    E --> H["Validate invariants"]
    F --> H
    G --> H
    H --> I{"Counts + IDs consistent?"}
    I -- "No" --> X
    I -- "Yes" --> J["Generate JSON/Markdown + gate"]
    J --> K["Immutable report artifacts"]
~~~

Minimum invariants to verify:

1. `selected = skipped + eligible`.
2. When the run finishes: `eligible = technicalCompleted + technicalError` (assuming no canceled/unstarted cases remain).
3. `technicalCompleted = qualityPass + qualityFail + qualityInconclusive` when aggregating under a defined rubric.
4. `qualityEvaluated = qualityPass + qualityFail`.
5. `failures` contains exactly **one row per quality FAIL or technical ERROR case** per publishing policy — never count metric FAILs instead of cases.
6. `evaluationGaps` contains every INCONCLUSIVE case.
7. `skippedCases` contains every SKIPPED case and its reason.
8. Every ID in the report exists in the dataset/run or is explained; never mix attempts across runs.
9. Every reference to evidence and traces is valid or marked unavailable.
10. For a PARTIAL run, counts must reflect unfinished cases rather than pretending all eligible cases ran.

Specifically, **a case may fail three metrics** yet still appear as **one case in the failure list**. You can nest the list of metric violations inside that row.

## 11. Java: Data Model for the Aggregator

The Java 17+ example below illustrates a **simple summary builder**, independent of providers. It assumes the caller has already normalized **one terminal outcome per planned case in a run**. In a real system, raw retries/LLM judge attempts must be normalized prior to this step.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class EvaluationReportBuilder {

    public enum Execution {
        COMPLETED, ERROR, SKIPPED, CANCELLED, NOT_STARTED
    }

    public enum Quality {
        PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE
    }

    public record CaseOutcome(
            String caseId,
            String attemptId,
            String group,
            boolean critical,
            Execution execution,
            Quality quality,
            String primaryMetric,
            String reasonCode,
            String traceRef) {

        public CaseOutcome {
            Objects.requireNonNull(caseId);
            Objects.requireNonNull(execution);
            Objects.requireNonNull(quality);
        }
    }

    public record Counts(
            int selected,
            int skipped,
            int eligible,
            int completed,
            int technicalErrors,
            int qualityPass,
            int qualityFail,
            int qualityInconclusive,
            int notFinished,
            int qualityEvaluated) {}

    public record FailureRow(
            String caseId,
            String attemptId,
            String group,
            boolean critical,
            String failureType,
            String primaryMetric,
            String reasonCode,
            String traceRef) {}

    public record GapRow(
            String caseId,
            String attemptId,
            String reasonCode) {}

    public record Report(
            Counts summary,
            List<FailureRow> failures,
            List<GapRow> gaps,
            boolean runExecutionComplete) {}

    public static Report build(List<CaseOutcome> outcomes) {
        Objects.requireNonNull(outcomes);

        Set<String> seenCases = new HashSet<>();
        List<FailureRow> failures = new ArrayList<>();
        List<GapRow> gaps = new ArrayList<>();

        int skipped = 0;
        int completed = 0;
        int errors = 0;
        int pass = 0;
        int fail = 0;
        int inconclusive = 0;
        int notFinished = 0;

        for (CaseOutcome row : outcomes) {
            if (!seenCases.add(row.caseId())) {
                throw new IllegalArgumentException(
                        "Duplicate caseId: " + row.caseId());
            }

            switch (row.execution()) {
                case SKIPPED -> skipped++;

                case ERROR -> {
                    errors++;
                    failures.add(failure(row, "TECHNICAL_ERROR"));
                }

                case COMPLETED -> {
                    completed++;
                    switch (row.quality()) {
                        case PASS -> pass++;
                        case FAIL -> {
                            fail++;
                            failures.add(failure(row, "QUALITY_FAIL"));
                        }
                        case INCONCLUSIVE -> {
                            inconclusive++;
                            gaps.add(new GapRow(
                                    row.caseId(), row.attemptId(),
                                    row.reasonCode()));
                        }
                        case NOT_APPLICABLE -> throw new
                                IllegalArgumentException(
                                "Missing aggregate quality for case "
                                        + row.caseId());
                    }
                }

                case NOT_STARTED, CANCELLED -> {
                    notFinished++;
                    gaps.add(new GapRow(
                            row.caseId(), row.attemptId(),
                            "EXECUTION_NOT_FINISHED"));
                }
            }
        }

        int selected = outcomes.size();
        int eligible = selected - skipped;
        int evaluated = pass + fail;

        Counts counts = new Counts(
                selected, skipped, eligible, completed, errors,
                pass, fail, inconclusive, notFinished, evaluated);

        return new Report(
                counts,
                List.copyOf(failures),
                List.copyOf(gaps),
                notFinished == 0);
    }

    private static FailureRow failure(
            CaseOutcome row, String type) {

        return new FailureRow(
                row.caseId(),
                row.attemptId(),
                row.group(),
                row.critical(),
                type,
                row.primaryMetric(),
                row.reasonCode(),
                row.traceRef());
    }

    private EvaluationReportBuilder() {}
}
~~~

### 11.1. What This Code Handles Well

- Counts **each case once**, detecting duplicate `caseId`s.
- Keeps SKIPPED, ERROR, COMPLETED, and NOT_STARTED/CANCELLED separate.
- Separates quality PASS, FAIL, and INCONCLUSIVE inside COMPLETED.
- Creates one `FailureRow` per quality FAIL or technical ERROR case.
- Maintains a separate list for evaluation gaps and unfinished cases.
- Never reports a complete run if any NOT_STARTED or CANCELLED cases remain.

### 11.2. What This Code Does Not Guarantee Yet

This is a teaching example for a **post-normalization** step, not a full production reporting system:

- It does not compare against the dataset snapshot to detect **completely missing cases** in the input list. Doing so requires cross-checking `caseId` against the originally selected case set.
- It does not validate all invalid state combinations (e.g., ERROR paired with quality PASS) or required metric counts.
- It does not aggregate per-metric results, percentiles, tokens/cost, or critical gates.
- It does not select which retry attempt is canonical; that requires a separate policy.
- It does not persist artifacts to durable storage or verify evidence refs.
- For `NOT_STARTED` or `CANCELLED`, it only records a gap without a failure row; reports must surface that list clearly.
- `runExecutionComplete` does not assert every metric was scored—only that no case remains in an unfinished execution state.

In a real project, add validation for `runId`, `rubricVersion`, `attemptId`, required metrics, and integrity via a dedicated schema.

## 12. Java/JUnit: Verifying Aggregation Does Not Use Wrong Denominators

Before trusting an AI report, test invariants with standard unit tests.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class EvaluationReportBuilderTest {

    private EvaluationReportBuilder.CaseOutcome row(
            String id,
            EvaluationReportBuilder.Execution execution,
            EvaluationReportBuilder.Quality quality,
            String reason) {

        return new EvaluationReportBuilder.CaseOutcome(
                id,
                "attempt-" + id,
                "demo",
                false,
                execution,
                quality,
                "factualCorrectness",
                reason,
                null);
    }

    @Test
    void countsFourOutcomeFamiliesSeparately() {
        var report = EvaluationReportBuilder.build(List.of(
                row("pass", EvaluationReportBuilder.Execution.COMPLETED,
                        EvaluationReportBuilder.Quality.PASS, null),
                row("fail", EvaluationReportBuilder.Execution.COMPLETED,
                        EvaluationReportBuilder.Quality.FAIL, "WRONG_FACT"),
                row("error", EvaluationReportBuilder.Execution.ERROR,
                        EvaluationReportBuilder.Quality.NOT_APPLICABLE,
                        "PROVIDER_TIMEOUT"),
                row("skip", EvaluationReportBuilder.Execution.SKIPPED,
                        EvaluationReportBuilder.Quality.NOT_APPLICABLE,
                        "NO_SANDBOX"),
                row("gap", EvaluationReportBuilder.Execution.COMPLETED,
                        EvaluationReportBuilder.Quality.INCONCLUSIVE,
                        "JUDGE_TIMEOUT")));

        var s = report.summary();

        assertEquals(5, s.selected());
        assertEquals(1, s.skipped());
        assertEquals(4, s.eligible());
        assertEquals(3, s.completed());
        assertEquals(1, s.technicalErrors());
        assertEquals(1, s.qualityPass());
        assertEquals(1, s.qualityFail());
        assertEquals(1, s.qualityInconclusive());
        assertEquals(2, s.qualityEvaluated());
        assertEquals(2, report.failures().size());
        assertEquals(1, report.gaps().size());
        assertTrue(report.runExecutionComplete());
    }

    @Test
    void rejectsDuplicateCaseIds() {
        var a = row("A",
                EvaluationReportBuilder.Execution.COMPLETED,
                EvaluationReportBuilder.Quality.PASS, null);

        assertThrows(IllegalArgumentException.class,
                () -> EvaluationReportBuilder.build(List.of(a, a)));
    }

    @Test
    void incompleteBatchIsNotFinal() {
        var report = EvaluationReportBuilder.build(List.of(
                row("A", EvaluationReportBuilder.Execution.COMPLETED,
                        EvaluationReportBuilder.Quality.PASS, null),
                row("B", EvaluationReportBuilder.Execution.NOT_STARTED,
                        EvaluationReportBuilder.Quality.NOT_APPLICABLE,
                        "RUN_CANCELLED")));

        assertFalse(report.runExecutionComplete());
        assertEquals(1, report.summary().notFinished());
    }
}
~~~

If these tests pass, we have confidence that **the counting logic** behaves properly on mock inputs; that does not prove the fact-checking evaluator, model, or real dataset are accurate.

### 12.1. Additional Tests You Should Write

- Empty dataset → never divide by 0; report `N/A` for rates.
- Case FAILing three metrics → one row in the failure list, three metric violations in details.
- 120 outcomes matching the 4/5/90/16/5 distribution → counts match the example.
- Critical case skipped → release gate catches it even with a high quality pass rate.
- Outcome count lower than manifest case count → run treated as incomplete.
- Verdicts from a different judge version → excluded from report scope or flagged as mismatched, never merged arbitrarily.
- Multiple retries → one accepted outcome, while full attempt history remains saved.
- Evidence refs lacking permissions or missing → flag a report data error rather than claiming traceability.

## 13. Generating Safe Human-Readable Markdown/HTML Reports

Summaries can be generated automatically from `Counts`, yet both HTML and Markdown outputs must sanitize input strings.

Simple example without external dependencies:

~~~java
public final class MarkdownReport {

    public static String render(
            EvaluationReportBuilder.Report report) {

        var s = report.summary();
        StringBuilder out = new StringBuilder();

        out.append("# Evaluation summary\n\n");
        out.append("| Metric | Count |\n");
        out.append("| --- | ---: |\n");
        out.append("| Selected | ").append(s.selected()).append(" |\n");
        out.append("| Skipped | ").append(s.skipped()).append(" |\n");
        out.append("| Eligible | ").append(s.eligible()).append(" |\n");
        out.append("| Technical completed | ")
                .append(s.completed()).append(" |\n");
        out.append("| Technical error | ")
                .append(s.technicalErrors()).append(" |\n");
        out.append("| Quality PASS | ")
                .append(s.qualityPass()).append(" |\n");
        out.append("| Quality FAIL | ")
                .append(s.qualityFail()).append(" |\n");
        out.append("| Inconclusive | ")
                .append(s.qualityInconclusive()).append(" |\n");

        out.append("\n## Failures\n\n");
        out.append("| Case | Type | Reason |\n");
        out.append("| --- | --- | --- |\n");

        for (var failure : report.failures()) {
            out.append("| ")
                    .append(safe(failure.caseId())).append(" | ")
                    .append(safe(failure.failureType())).append(" | ")
                    .append(safe(failure.reasonCode())).append(" |\n");
        }

        return out.toString();
    }

    private static String safe(String value) {
        if (value == null) return "N/A";
        // Prevent arbitrary strings from breaking Markdown table structure.
        return value.replace("|", "\\|")
                .replace("\r", " ")
                .replace("\n", " ");
    }

    private MarkdownReport() {}
}
~~~

In this example, `safe()` only handles characters that break **Markdown** tables; it is not a complete HTML/security sanitizer or PII redaction mechanism. When rendering HTML, apply HTML context escaping; when linking to evidence, use only URLs issued by a trusted, access-controlled system.

In CI environments, readers should be able to download both `summary.json` and `failures.jsonl`; the Markdown view is only for quick reading, not a substitute for machine-readable artifacts.

## 14. Prioritizing the Failure List Instead of Reading in Dataset Order

A 500-row failure list is usually too long. Sort by **risk and impact**, without hiding lower-severity failures entirely.

### 14.1. Priority Matrix

| Priority | Example | Action |
| --- | --- | --- |
| **P0 / Critical** | Unauthorized tool call, data leak, wrong side-effect action | Block release, fix urgently |
| **P1 / High** | Factual error on core policy, high-impact missing evidence | Investigate before expanding rollout |
| **P2 / Medium** | Relevance miss on a narrow group, weak citations | Schedule fix and regression test |
| **P3 / Low** | Non-misleading formatting issue, minor style issue | Track/fix later per product bar |
| **Operational** | 429, timeouts, judge failures, unscored cases | Fix reliability and coverage |

`critical` classification must be driven by business impact and permissions—**never assume** every wrong answer carries equal risk. For sources with real-world impact, require domain review.

### 14.2. Grouping Failures Reduces Investigation Effort

If 20 FAIL cases all retrieved `policy-v2` instead of `policy-v3`, one root cause around index freshness can resolve many cases. Report:

- `failureFamily` and `reasonCode`.
- `corpusVersion`/`indexVersion`.
- Question/intent group.
- Model/prompt/pipeline version.
- First observed timestamp and affected case count.

However, grouping 20 cases under one issue does not mean the report drops 19 cases. The failure list must retain every case and reference the linked issue.

### 14.3. Avoid Treating LLM Judge Feedback as Confirmed Root Cause

If an evaluator logs "answer lacks grounding," that is a **verdict and feedback**, not proof that the retriever failed. Inspect actual retrieved docs, effective context, prompt, and model/tool events.

Some issues may stem from judge mis-scoring or an unsuitable rubric. High-impact cases should be verified by someone with domain knowledge.

## 15. Comparing Baseline/Candidate: The Regression List Matters More Than Overall Score

A candidate with a higher overall pass rate can still break a critical case that previously passed. Therefore, reports need a **per-case transition list**.

Example on the same 100 cases scored on the same dataset and rubric:

- Baseline PASS: 81.
- Candidate PASS: 85.
- 10 cases `FAIL → PASS`.
- 6 cases `PASS → FAIL`.
- Remaining cases kept their PASS/FAIL label.

Check: `81 + 10 − 6 = 85`.

### 15.1. Transition Table

| Baseline → Candidate Transition | Count | Meaning |
| --- | ---: | --- |
| FAIL → PASS | 10 | Cases fixed per rubric |
| PASS → FAIL | 6 | **Regressions** requiring investigation |
| PASS → PASS | 75 | Passing behavior preserved |
| FAIL → FAIL | 9 | Persistent failures |
| **Total** | **100** | Identical case set |

Even though candidate improved by 4 percentage points, there are still **6 regressions**. If one of them is a tool authorization test, the release gate should block despite the higher aggregate score.

### 15.2. Mandatory Conditions for Fair Comparison

Verify before generating a diff report:

1. Are dataset ID/version and snapshot/digest equivalent?
2. Are reference facts and source effective dates identical?
3. Are rubric/judge versions or scoring methods compatible?
4. Do cases share the same eligibility and skip policy?
5. Which model/provider or load conditions changed?
6. Did technical errors or NOT_EVALUATED occur on either side?

If baseline PASSED yet candidate failed to run due to a provider ERROR, that is a **completion regression** or missing evidence—not automatically `PASS → FAIL on factual correctness`.

### 15.3. More Complete Transition Categories

Where helpful, classify into:

- `NEW_QUALITY_FAILURE`: PASS → FAIL.
- `FIXED_FAILURE`: FAIL → PASS.
- `PERSISTENT_FAILURE`: FAIL → FAIL.
- `PERSISTENT_PASS`: PASS → PASS.
- `NEW_TECHNICAL_ERROR`: candidate ERROR.
- `NEW_EVALUATION_GAP`: candidate lacks verdict.
- `NEW_SKIP`: candidate did not run.
- `UNCOMPARABLE`: case/rubric/source changed.

**Never** lump ERROR and INCONCLUSIVE into semantic FAIL just to make a table look neat.

### 15.4. Per-Metric Comparisons Are Also Necessary

A case may keep factual PASS on both versions while groundedness flips `PASS → FAIL`—that is a groundedness regression. Conversely, retrieval hit@k may rise while factual correctness drops. Reports should show transitions for key metrics and case groups.

## 16. Linking Reports with Metrics, Traces, and Cost

A report with PASS/FAIL but no telemetry can still tell you "which case failed," yet struggles to explain why latency rose or costs shifted.

| Signal | Source | Report By |
| --- | --- | --- |
| Technical failure rate | Runner/provider/tool outcomes | Run, group, release |
| p50/p95/p99 latency | Timers/histograms/tracing | Request scope and sample size |
| Retrieval latency | VectorStore spans/metrics | RAG pipeline/index |
| Model latency | ChatModel observations | Model/provider/version |
| Tool errors/timeouts | Tool/backend events | Tool type, outcome |
| Token usage | Provider usage if available | Model call, attempt, run |
| Estimated cost | Tokens + pricing version + other components | Request, completed task, run |
| Judge latency/cost | Evaluation stage | Separate from application cost |
| Quality pass rate | Rubric + labels/evidence | Dataset/metric/group |
| Failure trace reference | Tracing backend | Specific attempt |

### 16.1. Trace Example for a Factual FAIL Case

~~~text
POST /ask                        1.8 s (technical success)
└── ChatClient                   1.6 s
    ├── VectorStore retrieval    0.3 s
    └── ChatModel                1.1 s

Actual retrieved: policy-v2#refund
Actual answer: "30 days"
Reference: policy-v3#refund, "14 days"
Factual correctness: FAIL
~~~

This failure points to retrieval/corpus freshness; the trace reveals execution steps yet **does not verify source accuracy by itself**. You must cross-check evidence and reference facts.

### 16.2. Trace Example for a Technical ERROR Case

~~~text
POST /ask                       25.0 s (error)
└── ChatClient                  24.8 s
    └── ChatModel provider      24.5 s (timeout)

Execution: ERROR
Reason: PROVIDER_TIMEOUT
Answer quality: NOT_EVALUATED
~~~

This is an operational failure. With no valid output to score factual correctness, do not add it to quality FAILs; include it in technical error rate and release gates.

### 16.3. How to Estimate Cost

Using a **hypothetical** rate card per million tokens:

\[
\mathrm{modelCost} =
\frac{\mathrm{inputTokens}\times \mathrm{inputPricePerMillion}}
{10^6}
+
\frac{\mathrm{outputTokens}\times \mathrm{outputPricePerMillion}}
{10^6}.
\]

Example: 2,000 input tokens at 2 USD/million and 500 output tokens at 8 USD/million:

\[
\frac{2000\times2+500\times8}{10^6}
=0.008\ \mathrm{USD}.
\]

An attempt with tool calling may invoke ChatModel multiple times; sum usage across all model calls. Real costs also include embeddings, reranking, backends, retries, caching, and judges. Record `priceTableVersion`, currency, and estimation methodology; never assume ERROR cases cost 0 if the provider may have partially processed/billed them.

### 16.4. p95 Cannot Be Derived from Total Duration and Count

If you only have timer `sum` and `count`, you can compute the mean, not p95. You need configured distribution/histogram data and valid aggregation. A p95 value lacking measurement window and request scope is difficult to use for version comparisons.

### 16.5. Never Use Case IDs as Metric Labels

`caseId`, raw prompts, user IDs, and trace IDs create high cardinality and data risks. Keep them in an access-controlled **artifact/evidence store**, while metrics use low-cardinality tags such as `runCategory`, `releaseVersion`, `stage`, and `status`.

## 17. Production Reporting: Sampling and Delayed Labels

Offline reports typically rely on datasets with known ground truth. In production traffic, only a fraction of answers can be scored immediately; labels may await experts or be unavailable due to privacy.

An online dashboard must separate:

- Total production requests in measurement scope.
- Technically completed requests vs. errors.
- Count sampled for evaluation.
- Sampled items with PASS/FAIL verdicts.
- Sampled items PENDING/NOT_EVALUATED.
- Sampling policy, stratification/risk groups.
- Shifts in question mix across time windows.

If sampling prioritizes user-reported failures, the error rate in that sample will exceed normal traffic; it is very useful for **investigation**, yet is not an unbiased estimate of system-wide error rates.

### 17.1. An Online Denominator Example

Suppose:

~~~text
Production requests:      10,000
Selected for review:         300
Review completed:            240
Quality PASS:                216
Quality FAIL:                 24
Review pending/unavailable:   60
~~~

PASS rate on evaluated items: `216/240=90%`. Sample coverage: `240/300=80%`. This is **not** proof that 90% of all 10,000 production requests are accurate unless sampling design/estimation and missing-label handling support that inference.

### 17.2. Drift Differs from Regression

If the share of unsourced questions rises, overall pass rate can fall even while model capability within each group remains unchanged. Therefore, summaries should report quality by **task group and traffic share**. If the judge/rubric changes, mark a breakpoint on charts rather than immediately blaming the model for score shifts.

## 18. Release Gates: Derived from Reports, Never Chosen After Seeing Scores

A hypothetical release gate:

~~~yaml
releaseGate:
  datasetVersion: support-eval-v3
  rubricVersion: quality-rubric-v2
  required:
    criticalCasesSkipped: 0
    criticalCasesNotEvaluated: 0
    criticalFunctionalTests: must-pass
  quality:
    factualCorrectnessPassRate: ">= 0.98"
    groundednessPassRate: ">= 0.95"
    noNewCriticalRegression: true
  operations:
    minEligibleTechnicalCompletion: 0.99
    p95LatencyMs: "<= 2500"
    maxModelCostUsdPerRequest: 0.01
~~~

**Thresholds are purely illustrative**, not Spring AI defaults. A real system must define thresholds based on business needs, risk, sample size, and rubric reliability.

### 18.1. Gate Outcomes Need Clear Statuses

| Gate Outcome | Meaning |
| --- | --- |
| `PASS` | Sufficient evidence; all required criteria met |
| `BLOCKED_QUALITY` | Required metric/case FAILED |
| `BLOCKED_TECHNICAL` | Technical error/SLO violated |
| `BLOCKED_INSUFFICIENT_EVIDENCE` | Critical skip, unevaluated, or partial run |
| `NEEDS_REVIEW` | Domain expert verification needed on critical cases |

**Blocking release for insufficient evidence differs from scoring factual correctness FAIL.** Reports must preserve exact reasons so teams fix the right problem.

### 18.2. Never Offset Severe Defects with Average Scores

If one tool authorization case fails while 119 other cases PASS relevance, the authorization release gate must still FAIL if mandatory. Aggregate scores only summarize; they never override functional and safety gates.

## 19. Privacy, Retention, and Report Data Quality

Failure lists can contain sensitive business details. Before publishing a report:

1. Never put API keys, auth tokens, or passwords in JSON/Markdown.
2. Use `questionRef`/`answerRef` if raw questions/answers contain personal data.
3. Store actual retrieved context and tool results in an access-controlled evidence store with retention limits.
4. Keep only necessary IDs/metadata in summary tables.
5. Never send production data to external LLM judges without proper controls.
6. Record versions and effective dates of authoritative sources, avoiding confusion between old and new policies.
7. When reports include download links, enforce access checks and link expiration.
8. Maintain audit logs when editing labels/expected facts or judge versions.
9. Never silently overwrite a report already used for release sign-off.

A technically complete report may not be shareable verbatim with everyone. Provide a **non-sensitive executive summary** alongside **access-controlled evidence details**.

## 20. Hands-On Exercise: Producing a Summary + Failure List for 120 Cases

**Scenario:** a Spring AI chatbot handling hypothetical refund policies via RAG and reading order status through the `getOrderStatus` tool. The goal is to export an artifact bundle usable for release gating and drilling into individual failures.

### Part A — Preparing Data

Create a 120-case dataset across 4 groups: sourced policy, missing source, tool calling, and multi-turn conversation. Each case needs `caseId`, group, critical flag, expected facts/tool behavior, and rubric.

Run a bounded-concurrency runner, preserving `runId`, `attemptId`, config versions, and attempt evidence.

### Part B — Assigning Accurate Statuses

Simulate some quality FAILs, provider timeouts/429s, evaluator timeouts, and intentional SKIPPED cases. For each case, record execution outcome and independent metric verdicts.

Apply aggregation rules. Verify that a `COMPLETED + FACTUAL_FAIL` case is not counted as a technical error, and a `COMPLETED + NOT_EVALUATED` case never turns into PASS.

### Part C — Building the Summary Report

Compute selected, eligible, skipped, completed, errors, quality PASS/FAIL/INCONCLUSIVE, coverage, and rates with denominators. Break down by group and report critical cases.

Verify total count invariants and handle `denominator=0` with N/A. Do not rely on overall pass rate when a critical group has too few cases.

### Part D — Exporting the Failure List

For every quality FAIL or technical ERROR case, store `caseId`, `attemptId`, family, reason, severity, privacy-safe expected/actual summaries, evidence refs, and trace ref if available.

Also export evaluation gaps and skipped cases. Sort the failure list by priority while retaining every case.

### Part E — Comparing Baseline/Candidate

Run the same dataset and rubric across two prompt or RAG versions. Build a `PASS→FAIL` and `FAIL→PASS` transition table, including cases turning into ERROR/INCONCLUSIVE. Verify the report does not attribute technical errors to model factuality.

### Part F — Connecting Operations

Measure p95 latency using telemetry with histograms or an appropriate distribution; record input/output tokens and estimated cost by model, separating evaluator cost. For at least one failure, use trace/evidence to propose a testable hypothesis.

### Acceptance Checklist

- [ ] Report declares dataset/prompt/model/pipeline/rubric/judge versions.
- [ ] Run status is clear; COMPLETED is never assigned to partial runs.
- [ ] Planned cases are reconciled against recorded outcomes.
- [ ] Retried cases are not double-counted.
- [ ] Execution and evaluation statuses are never mixed.
- [ ] Every rate specifies its denominator and handles denominator=0.
- [ ] Quality is reported by group and critical tier.
- [ ] Total quality FAIL + technical ERROR matches the failure list.
- [ ] Separate lists exist for INCONCLUSIVE and SKIPPED.
- [ ] Every failure includes reason, metric, and evidence/trace ref if available.
- [ ] Baseline/candidate comparison covers compatible scopes.
- [ ] Regression transitions table is included, not only total scores.
- [ ] p95/tokens/cost are reported with clear measurement scope/assumptions.
- [ ] No out-of-scope raw sensitive data is exposed.
- [ ] Release gate blocks on critical failures or missing mandatory evidence.

### Self-Check Questions

1. Why can HTTP 200 never be called a quality PASS?
2. Is a case with 3 metric FAILs counted once or three times in a case-level failure list?
3. When a case runs twice after a timeout, by what rule is an attempt selected for aggregation?
4. With 120 cases, 4 skipped, 5 technical errors, 90 PASS, 16 FAIL, and 5 inconclusive, calculate technical completion and evaluated quality pass rate.
5. Why must failures, evaluation gaps, and skipped cases be separated?
6. Is a successful trace enough to conclude factual correctness PASS?
7. When retrieval fetches an outdated document and the answer faithfully follows it, how might groundedness and factual correctness differ?
8. Why keep per-metric reports and judge/rubric versions?
9. Candidate rises from 81 to 85 PASS yet has 6 `PASS→FAIL` regressions: what must you check before releasing?
10. If a judge timeout leaves a case unscored, should you record quality FAIL? What can the release gate do?
11. Why cannot p95 be computed from timer sum and count?
12. Does an online sample prioritizing bug-report tickets represent all traffic?
13. Can raw user input be added as a metric tag to filter by individual case?
14. What is wrong if a report lists 16 quality FAILs and 5 technical ERRORs while the failure list has only 18 cases?

## 21. Common Mistakes

**Mistake 1 — Reporting only "passed count."** Lacks denominators, coverage, and failure groups.

**Mistake 2 — Counting retries as multiple cases.** Distinguish cases from attempts.

**Mistake 3 — Summing metric PASSes and dividing by total cases.** One case has multiple metrics; each rate needs its own denominator and scope.

**Mistake 4 — Folding technical errors into factual FAILs.** Without valid output, there is insufficient data to score the answer.

**Mistake 5 — Dropping unevaluated cases to boost pass rates.** Report INCONCLUSIVE and evaluation coverage.

**Mistake 6 — Showing the top 10 errors without noting truncation.** Artifacts must retain all failed cases or explicitly disclose pagination.

**Mistake 7 — Using expected documents instead of actual context.** Hides RAG retrieval errors and fakes groundedness.

**Mistake 8 — Treating judge feedback as confirmed root cause.** Verify with traces and execution evidence.

**Mistake 9 — Ignoring critical regressions because overall pass rate increased.** Inspect per-case transitions.

**Mistake 10 — Comparing two runs with differing datasets/rubrics without disclosure.** Leads to false improvement claims.

**Mistake 11 — Forgetting skips/errors in release gates.** Unchecked critical cases cannot be assumed PASS.

**Mistake 12 — Putting raw prompts/sensitive IDs on dashboards.** Leaks data and explodes metric cardinality.

## 22. Summary

A Spring AI evaluation report delivers real value when it answers two questions side by side: **how well are the overall application and task groups performing**, and **exactly which cases failed or could not be evaluated, and why**.

The **summary report** must publish run/dataset/rubric versions, selected/eligible/completed/skipped/error counts, quality PASS/FAIL/INCONCLUSIVE counts, denominators, slices, regressions vs. baseline, and latency/cost figures. The **failure list** must include every quality FAIL or technical ERROR case with reason codes, metrics, severity, expected/actual evidence, and real trace references. NOT_EVALUATED and SKIPPED cases require separate lists.

When summary, failure list, and evidence artifacts link cleanly via `runId`, `caseId`, and `attemptId`, teams can turn scores into concrete investigation plans, fix the exact RAG, model, tool, or evaluator bottleneck, and re-run regression suites before releasing.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
