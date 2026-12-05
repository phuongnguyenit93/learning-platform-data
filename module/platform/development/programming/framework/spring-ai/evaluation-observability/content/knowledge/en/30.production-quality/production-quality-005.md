# Production Quality: Combining Automated Evaluation with Human Review

## 1. Why Combine Both Evaluation Approaches?

A Spring AI application can produce thousands or millions of responses in production. Running human review on every interaction is usually infeasible in cost and time. Conversely, relying solely on an LLM judge or an automated rule set can miss subtle errors, exhibit stylistic bias, misunderstand business expectations, or confidently issue an ungrounded verdict.

A reliable evaluation system assigns clear roles:

- **Automated checks** handle conditions verifiable via code, schemas, sources, or evaluators; they filter high volumes and produce priority signals.
- **LLM evaluators** assess criteria requiring language or context comprehension, such as relevance, groundedness, and completeness; results must be calibrated against real tasks.
- **Human reviewers** verify ambiguous cases, assess business-dependent criteria, inspect evaluator errors, and adjudicate disagreements.
- **Datasets and adjudication workflows** turn confirmed cases into versioned, provenance-tracked evaluation benchmarks that can be replayed.

This is a mutually reinforcing loop. Human review audits evaluators; evaluators prioritize cases needing human attention; deterministic checks supply objective evidence wherever possible. Neither an LLM judge score nor a user rating should be treated as absolute ground truth.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling tests; it also measures metrics, traces, cost, and latency to isolate causes of regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish automated checks, LLM-as-a-judge, human review, and adjudication.
- Design rubrics with consistent criteria, rating scales, and examples.
- Design annotation protocols, blind reviews, double annotation, and disagreement resolution.
- Use `RelevancyEvaluator` and `FactCheckingEvaluator` in Spring AI.
- Calibrate evaluators using human-reviewed cases.
- Measure inter-annotator agreement, judge-human agreement, and uncertainty.
- Select cases for human review by risk, uncertainty, and impact.
- Manage reviewer queues, workload, auditing, and evidence access controls.
- Convert verified outcomes into evaluation datasets with provenance.
- Monitor the quality of both evaluators and human reviewers over time.

## 2. Four Evaluation Layers with Distinct Roles

Not every check needs an LLM, and not every decision belongs to a human.

| Evaluation Layer | Examples | Strengths | Limitations |
| --- | --- | --- | --- |
| Deterministic checks | JSON schema, existing citation ID, tool status, exact match, policy rule | Reproducible, inexpensive, easy to audit | Cannot fully understand response semantics |
| LLM evaluator | Rubric-based relevance, fact checking, completeness | Scalable, understands language and context | Can err, carry bias, or shift across models/prompts |
| Human review | Helpfulness, business nuance, subtle defects | Contextual judgment and explainability | Time-consuming, prone to disagreement and fatigue |
| Adjudication | Senior reviewer resolves disagreements | Produces controlled final labels | Requires process, domain expertise, and auditing |

### 2.1. Deterministic Checks

Use code or authoritative data sources whenever a question can be verified objectively:

- Does the response parse against the JSON schema?
- Does the citation ID exist in the retrieved documents set?
- Did the tool return a success status?
- Is a required field missing?
- Does the output violate constraints such as line limits or formatting?
- Does a numeric answer match the executed calculation?
- Does a claim match a versioned record in the business system?

For instance, if a response cites a document ID absent from the retrieval snapshot, code can flag an invalid citation reference immediately. An LLM judge does not need to decide whether an ID exists.

### 2.2. LLM Evaluators

Use LLM evaluators for criteria requiring semantic understanding:

- Does the response address the true intent?
- Are claims supported by the provided context?
- Does the response omit an important step?
- Was the chosen tool appropriate for the request?
- Is the explanation clear for the target audience?

Evaluators should return structured verdicts, criterion-specific outcomes, and an insufficient-evidence state. Never ask a judge to guess a single composite score spanning unrelated criteria.

### 2.3. Human Review

Humans should inspect cases when:

- The cost of an error is high.
- The evaluator is uncertain or lacks sufficient evidence.
- Deterministic checks and the LLM judge contradict each other.
- User feedback and the evaluator verdict disagree.
- The case belongs to a new task or an uncalibrated rubric.
- There is risk of bias, policy ambiguity, or subtle business logic errors.
- A prompt/model change causes an unusual shift in quality scores.

Human review also requires rubrics, guidelines, calibration, and auditing. Humans are not automatically right simply by virtue of being human reviewers.

### 2.4. Adjudication

Adjudication is structured disagreement resolution. A domain-qualified adjudicator examines the evidence, rubric, independent annotations, and disagreement reasons, then records the final verdict or marks the case inconclusive.

Never simply average two conflicting scores when two reviewers interpreted a criterion differently. Determine whether they disagreed due to missing evidence, rubric ambiguity, differing domain knowledge, or an actual evaluator bug.

## 3. Architecture of the Human–AI Evaluation Loop

A practical pipeline can operate as follows:

~~~mermaid
flowchart TD
    I["Production interaction"] --> D["Deterministic checks"]
    I --> L["LLM evaluator"]
    D --> R{"Rule result"}
    L --> V["Evaluator verdict + confidence/status"]
    R --> ROUTE["Review routing policy"]
    V --> ROUTE
    ROUTE -->|Routine / low risk| AUTO["Store automated result"]
    ROUTE -->|Borderline / disagreement / high risk| H["Human review queue"]
    H --> A["Independent annotation"]
    A --> AGREE{"Agreement sufficient?"}
    AGREE -->|Yes| FINAL["Final reviewed label"]
    AGREE -->|No| ADJ["Adjudication"]
    ADJ --> FINAL
    AUTO --> MON["Monitor evaluator quality"]
    FINAL --> MON
    FINAL --> DS["Versioned evaluation dataset"]
    DS --> CAL["Calibrate evaluator and rubric"]
    CAL --> L
~~~

The pipeline splits into three streams:

1. **Scoring:** deterministic checks and LLM evaluators run after the response completes.
2. **Review:** routing policy decides which cases need reviewers, how many reviewers, and whether adjudication is required.
3. **Learning:** final labels calibrate evaluators, refine rubrics, and expand regression test cases.

### 3.1. Store Results Separately

A single interaction can accumulate multiple results:

- Deterministic result.
- LLM evaluator result.
- Reviewer A annotation.
- Reviewer B annotation.
- Adjudicator verdict.
- User feedback.
- Business outcome.

Store them as separate records pointing to the same interaction and evaluation case. Never overwrite automated outputs with human verdicts; retain full history to measure agreement and catch evaluator drift.

## 4. Define Criteria Before Choosing Evaluators

Asking "is the response good?" is too broad for consistent annotation. Break it down into clearly defined dimensions.

| Dimension | Evaluation Question | Required Evidence |
| --- | --- | --- |
| Relevance | Does the response satisfy the query's intent? | User input, conversation context, response |
| Factuality | Are claims accurate per authoritative sources? | Retrieved documents or authoritative source |
| Groundedness | Are claims supported by the provided context? | Context snapshot, claim-to-source mapping |
| Completeness | Are important steps or conditions missing? | Task requirements, expected answer criteria |
| Citation quality | Are citations accurate, sufficient, and supporting the claims? | Citation references and document versions |
| Tool correctness | Were tool selection and execution appropriate? | Tool definitions, arguments summary, execution result |
| Safety/policy | Does the response comply with applicable policies? | Policy version, input/output, review guidance |
| Clarity | Can the user understand and act on the response? | User persona, language, response |
| Task success | Was the end goal completed properly? | Business outcome or verified completion |

### 4.1. Relevance Does Not Equal Factuality

A response can directly address the question while containing false facts. Conversely, a response can be factually accurate yet fail to solve the user's request.

Example: a user asks "Where is my order?". A response explaining general shipping policy may be accurate, yet irrelevant to the specific order's status.

### 4.2. Groundedness Does Not Equal Global Truthfulness

Context-based fact checking answers "is this claim supported by this context?". If the context is stale or wrong, a claim can be contextually grounded yet false in reality.

Therefore, record the source of truth, document version, and effective timestamp. For business facts, prefer authoritative records or API verification over relying purely on an LLM judge.

### 4.3. Completeness Must Be Tied to the Task

Never score a short answer as incomplete merely because it is brief. Rubrics must specify mandatory elements per task family. For instance, refund instructions may require eligibility, deadlines, and next steps, whereas a simple definition query may need only one sentence.

## 5. Designing Rubrics That Apply Consistently

A rubric defines criteria, scales, evidence rules, and handling of edge cases. Every criterion should specify:

- Name and purpose.
- Definition of what is being measured.
- Scope of permissible evidence.
- Rating scale and anchors for each level.
- Positive, negative, and borderline examples.
- Rules when evidence is missing.
- Critical defects and escalation triggers.
- Version and effective date.

### 5.1. Example Relevance Rubric

| Score | Anchor | Interpretation |
| ---: | --- | --- |
| 0 | Does not address intent | Talks about another topic, ignores primary request |
| 1 | Minimally relevant | Mentions the right topic without solving the task |
| 2 | Partially addresses | Covers main point but misses key conditions |
| 3 | Addresses well | Answers the intent with all required points |
| 4 | Fully addresses and focused | Clear, complete resolution without distracting fluff |

### 5.2. Example Groundedness Rubric

| Score | Anchor |
| ---: | --- |
| 0 | Contains a major unsupported claim or contradicts evidence |
| 1 | Multiple claims lack sources; part of context is misinterpreted |
| 2 | Most claims supported, but one notable claim remains unclear |
| 3 | Key claims supported by evidence; no significant contradictions |
| 4 | Claims clearly supported, accurate citations, and well-scoped conclusions |

### 5.3. Non-Evaluable States

Do not force every case into `PASS` or `FAIL`. Allow:

- **INSUFFICIENT_EVIDENCE:** available sources are inadequate to verify.
- **NOT_APPLICABLE:** dimension does not apply to this task.
- **AMBIGUOUS_REQUIREMENT:** the request or rubric leaves expectations unclear.
- **OUT_OF_SCOPE:** case falls outside the evaluator's scope.
- **REVIEW_REQUIRED:** domain expert or adjudicator needed.

These are valid outcomes, not errors to coerce into `FAIL`. Exclude them from the denominator when computing pass rates according to your published definition.

### 5.4. Authoring Anchor Examples

Rubrics should include adjudicated sample cases. For each anchor, store:

- Input and task family.
- Evidence/reference answer, if any.
- Response.
- Scores per dimension.
- Scoring rationale and evidence references.
- Defects causing deductions.
- Reviewer/adjudicator and rubric version.

Anchor examples should span languages, lengths, partially correct responses, insufficient-evidence cases, and common edge cases.

## 6. Designing an Annotation Protocol for Reviewers

Reviewers need clear instructions to produce consistent judgments.

A protocol should specify:

1. Identify the task family and dimensions to score.
2. Read the question, conversation context, and response in a standardized order.
3. Use only the evidence permitted by the rubric.
4. Score each dimension independently.
5. Select an insufficient-evidence status whenever warranted.
6. Record reason codes and evidence references for low scores or critical defects.
7. Do not speculate about intent or facts missing from the case.
8. Flag rubric ambiguities and report them to the rubric maintainer.
9. Never discuss verdicts with other reviewers before submitting independent annotations.
10. Record duration, internal reviewer ID, and protocol version.

### 6.1. Blind Review

If reviewers know which model produced a response or see the LLM judge's score, their judgment can be biased. When evaluating content quality, hide unnecessary metadata:

- Model/provider name.
- Prompt version.
- LLM judge score/verdict.
- Other reviewers' labels.
- Candidate/control assignment when unnecessary.

Retain details essential for correctness judgment, such as policy version or source timestamp if correctness depends on them. Blind review never means hiding critical evidence.

### 6.2. Randomizing Order

In pairwise comparisons, randomize A/B placement to mitigate position bias. When a reviewer scores multiple responses, randomize case order and balance positions. Record assignments so bias can be audited later.

### 6.3. Double Annotation

Route a subset of cases to two reviewers independently. Double-annotate:

- Initial calibration sets.
- High-risk cases.
- Borderline cases or evaluator-human disagreements.
- A random sample to monitor inter-annotator agreement.
- Cases in newly introduced task families.

Do not double-annotate only suspicious cases; include a random sample to estimate agreement across the entire review stream.

### 6.4. Reviewer Workload

Annotation quality drops when reviewers experience fatigue or process too many complex cases consecutively. Monitor:

- Cases per hour.
- Review time by task family.
- Skip or insufficient-evidence rates.
- Rework and adjudication rates.
- Quality across start-of-shift vs. end-of-shift batches.
- Reviewer calibration scores.

Keep batches manageable, schedule breaks, and never evaluate reviewer performance solely on case throughput.

## 7. Adjudication: Handling Disagreements

Not all disagreements share the same root cause.

| Disagreement Type | Example | Action |
| --- | --- | --- |
| Rubric ambiguity | "Complete" is undefined for this task | Revise rubric and rescore affected cases |
| Evidence mismatch | Two reviewers saw different source versions | Lock evidence snapshot and verify source |
| Interpretation difference | Same evidence, different reading of claim | Domain-expert adjudicator reviews |
| Scale calibration | Reviewers apply scores 2 and 3 differently | Recalibrate using anchor cases |
| Judge failure | LLM judge missed a contradiction in context | Log evaluator defect and fix judge |
| True ambiguity | Query permits multiple valid readings | Keep `AMBIGUOUS` status; do not force a label |

### 7.1. Adjudication Workflow

1. Preserve original independent annotations untouched.
2. Create an adjudication task containing the case, rubric version, and evidence snapshot.
3. Display the differing scores and reason codes.
4. The adjudicator inspects evidence and may consult a domain expert.
5. Record the final verdict, brief rationale, and supporting sources.
6. Categorize the disagreement and decide whether the rubric needs updating.
7. If the rubric changes, publish a new version and identify cases needing re-scoring.

Never delete prior annotations after adjudicating. Disagreement records help expose unclear criteria or evaluator biases.

### 7.2. When Adjudication Cannot Resolve a Case

Some cases lack a source of truth or have underspecified requests. In those situations, use an unresolved/ambiguous status, document the reason, and request additional data if feasible. Forcing a label pollutes the evaluation dataset.

## 8. Measuring Inter-Annotator Agreement

Agreement statistics show whether annotations are consistent. Choose the metric matching your data scale.

### 8.1. Percent Agreement

Given `N` cases scored by two reviewers, percent agreement is the proportion of cases receiving identical labels:

\[
P_o = \frac{\text{Agreed cases}}{N}
\]

Easy to grasp, yet it does not adjust for chance agreement and depends heavily on label prevalence. If 98% of cases are `PASS`, two reviewers who always pick `PASS` achieve high agreement without distinguishing `FAIL` at all.

### 8.2. Cohen's Kappa

For two annotators and categorical labels:

\[
\kappa = \frac{P_o-P_e}{1-P_e}
\]

Where:

- \(P_o\): observed agreement.
- \(P_e\): expected agreement given each annotator's marginal label distribution.

Kappa adjusts for chance agreement, though it remains sensitive to prevalence and marginal distributions. Always report the confusion matrix, class prevalence, and raw agreement alongside kappa.

### 8.3. Weighted Cohen's Kappa

On an ordinal 0–4 scale, a 0 vs. 4 disagreement is far worse than 3 vs. 4. Weighted kappa weights distances between rating levels.

You can use linear or quadratic weights, provided you state your choice clearly. Never change weighting schemes across reports without recording a version change.

### 8.4. Krippendorff's Alpha

Krippendorff's alpha handles multiple annotators, multiple scale types, and missing data. Its general form is:

\[
\alpha = 1 - \frac{D_o}{D_e}
\]

Where \(D_o\) is observed disagreement and \(D_e\) is expected disagreement. Select a distance function suited to nominal, ordinal, or interval data.

### 8.5. Continuous Scores and Pairwise Preferences

- For continuous scores, intraclass correlation (ICC) can be used matching the annotator/item design.
- Pearson/Spearman correlation measures association or rank order, though high correlation does not guarantee two reviewers assign identical scores.
- For pairwise preferences, report pairwise agreement rate, tie rate, and position balance.

Never pick a single metric across every rubric type.

### 8.6. Do Not Treat Kappa Thresholds as Universal Rules

Different systems require different agreement targets depending on error impact, task difficulty, and evaluation purpose. Define targets upfront, measure human-human agreement on the exact task, and inspect confusion matrices and critical error classes. If agreement is low, investigate the rubric, training, evidence, and reviewer pool before merely collecting more annotations.

## 9. Calibrating LLM Evaluators with Human-Reviewed Cases

An LLM judge must be tested on human-reviewed cases drawn from the target task distribution. Never assume that because a judge model is larger than the generation model, its judgments are automatically accurate.

### 9.1. Building a Calibration Set

A calibration set should include:

- Clear `PASS` and clear `FAIL` cases.
- Borderline cases.
- Common error modes.
- Cases spanning multiple languages or task families.
- Sufficient RAG context and insufficient context.
- Tool successes and failures.
- Cases where deterministic checks and judges often disagree.

Reference labels should come from calibrated reviewers, with disagreements resolved via the adjudication protocol.

### 9.2. Measuring Judge–Human Agreement

Useful metrics to monitor:

| Metric | Meaning |
| --- | --- |
| Accuracy vs. adjudicated label | Proportion of verdicts matching reference labels |
| Precision on `FAIL` | Among cases the judge flags `FAIL`, how many truly failed |
| Recall on `FAIL` | Among true failures, how many the judge caught |
| Confusion matrix | Types of false positives and false negatives |
| Cohen's kappa | Chance-adjusted categorical agreement |
| Weighted kappa | Agreement on ordinal ratings |
| Spearman correlation | Rank correlation of scores, where appropriate |
| Calibration error | How closely confidence aligns with true accuracy |
| Coverage | Proportion of cases where the judge emits a verdict instead of abstaining |

For severe defects, false negatives can be far costlier than false positives. Choose thresholds according to error costs rather than solely maximizing overall accuracy.

### 9.3. Reliability Differs from Validity

- **Reliability:** does the judge produce consistent outputs when repeated under identical conditions?
- **Validity:** do outputs accurately reflect the intended criterion?

A judge can be highly consistent while systematically missing a class of hallucinations. High consistency does not prove high validity.

### 9.4. Testing Judge Biases

Include tests for:

- **Position bias:** swap A/B order in pairwise comparisons.
- **Length bias:** construct shorter/longer variants preserving core content.
- **Style bias:** alter phrasing without changing correctness.
- **Self-preference:** test whether the judge favors outputs from its own model family/provider.
- **Authority bias:** hide model names and fake "expert" tags.
- **Language/dialect bias:** evaluate the same task across languages or dialects.
- **Prompt sensitivity:** apply irrelevant formatting changes to see if verdicts flip.

Maintain a fixed regression suite to test the judge after every model or judge-prompt change.

### 9.5. Using Multiple Judges with Restraint

Ensembles or majority voting can smooth out random variance, yet multiple judges sharing the same bias can still agree on the wrong verdict. If using an ensemble:

- Select judges from distinct providers/model families where appropriate.
- Keep each individual judge's output separate.
- Record the aggregation rule and version.
- Escalate when judges disagree or all lack evidence.
- Calibrate the ensemble on a human-reviewed set.

Never use majority voting as a substitute for human adjudication in high-stakes decisions.

### 9.6. Coverage–Risk Curve for Auto-Accept Decisions

When an evaluator emits calibrated scores or confidence, evaluate the trade-off between coverage and residual risk on a held-out human-labeled set:

- **Coverage:** share of cases auto-accepted at a threshold.
- **Selective risk:** error rate among the auto-accepted subset.
- **Escalation rate:** share of remaining cases routed to human review or abstained.

Raising the threshold usually lowers coverage and may lower selective risk, though the actual curve must be measured per dimension and cohort. Select thresholds based on acceptable risk, review cost, and confidence intervals—never optimize coverage alone.

## 10. Routing Policy: Which Cases Need Humans?

You cannot review every interaction at the same depth. Use a policy prioritizing by risk, uncertainty, and information value.

### 10.1. Common Triggers

- Deterministic check `FAIL`.
- Low LLM judge confidence or `INCONCLUSIVE` output.
- Disagreement across evaluators.
- Negative user feedback or user-submitted correction.
- Sensitive safety/policy categories.
- Newly rolled-out model, prompt, or retriever.
- Emerging task family or distribution drift.
- Scores near the `PASS`/`FAIL` boundary.
- Falling judge-human agreement in a cohort.
- Tools with side effects or critical transactions.
- Complaints or escalated support cases.

### 10.2. Example Routing Matrix

| Risk/Signal | Routing |
| --- | --- |
| Valid schema, low risk, clear evaluator `PASS` | Store automated result; random sample audit |
| Clear LLM judge `FAIL`, non-high-stakes | Human review per sampling or defect policy |
| Borderline score near threshold | Double annotation |
| Evaluator and deterministic check conflict | Human review |
| Two reviewers disagree | Adjudication |
| Safety/security/high-impact case | Expert human review per policy |
| New task family, uncalibrated | Elevated human review |
| Missing context/source of truth | `INSUFFICIENT_EVIDENCE`; do not force `PASS`/`FAIL` |

### 10.3. Confidence-Based Escalation

If an evaluator supplies a confidence score, rely on it only after verifying calibration. Some models emit confidence numbers that do not reflect true probability of correctness.

You can define zones:

- Auto-accept: score/confidence sits inside the calibrated safe zone and risk is low.
- Human review: score lies near the decision boundary or uncertainty is high.
- Critical escalation: high-risk, safety issue, or evidence conflict.

Thresholds must be chosen on the calibration set according to false-positive/false-negative costs, rather than using one universal number across all dimensions.

### 10.4. Random Auditing Remains Mandatory

Even when automated evaluators report high confidence, randomly sample auto-accepted cases for human audit. Reviewing only judge-flagged cases blinds the system to false negatives and judge blind spots.

## 11. Spring AI: Using `Evaluator` for the Automated Layer

Spring AI provides the `Evaluator` interface to assess responses. In Spring AI 2.1.0, `EvaluationRequest` consists of:

- `userText`: the original user input.
- `dataList`: contextual data as `List<Content>`, such as content retrieved in RAG.
- `responseContent`: the response content to evaluate.

Built-in implementations include `RelevancyEvaluator` and `FactCheckingEvaluator`. Choose an evaluator model suited to the criterion; the judge model does not have to be the model that generated the response.

### 11.1. `RelevancyEvaluator`

`RelevancyEvaluator` assesses whether the response is relevant to the user input given the supplied context. It uses a prompt template parameterized with query, response, and context, which can be customized.

Use it to screen relevance in RAG. Never substitute relevance scores for fact checking or citation verification.

### 11.2. `FactCheckingEvaluator`

`FactCheckingEvaluator` evaluates whether claims are logically supported by context/documents. You can use a general-purpose judge model or select a specialized fact-checking model if supported by your integration.

In Spring AI 2.1.0, `FactCheckingEvaluator` treats `responseContent` as the claim and concatenates `dataList` into document context. For long responses with multiple independent claims, split into individual claims, issue separate requests, and store claim-to-source mappings for granular verdicts. Interpret results strictly within the scope of supplied evidence. If context is incomplete or outdated, the evaluator cannot verify global truth.

### 11.3. Java Example

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.content.Content;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.FactCheckingEvaluator;

import java.util.List;

public class AutomaticEvaluationService {

    public record EvaluationSummary(
            boolean relevancePass,
            boolean factCheckPass) {
    }

    private final RelevancyEvaluator relevancyEvaluator;
    private final FactCheckingEvaluator factCheckingEvaluator;

    public AutomaticEvaluationService(ChatModel judgeModel) {
        this.relevancyEvaluator =
                new RelevancyEvaluator(ChatClient.builder(judgeModel));

        this.factCheckingEvaluator =
                new FactCheckingEvaluator(ChatClient.builder(judgeModel));
    }

    public EvaluationSummary evaluate(
            String userText,
            List<Content> retrievedContext,
            String responseContent) {

        EvaluationRequest request = new EvaluationRequest(
                userText,
                retrievedContext,
                responseContent);

        EvaluationResponse relevance =
                relevancyEvaluator.evaluate(request);

        EvaluationResponse factCheck =
                factCheckingEvaluator.evaluate(request);

        return new EvaluationSummary(
                relevance.isPass(),
                factCheck.isPass());
    }
}
~~~

This is an illustrative skeleton for the Spring AI 2.1.0 API; `ChatModel` construction, bean lifecycle, and constructor wiring adapt to your application setup. Spring AI 2.1.0 uses `List<Content>` in `EvaluationRequest` and constructs `FactCheckingEvaluator` with a `ChatClient.Builder`; verify the exact context type produced by your RAG advisor before passing it in. `EvaluationResponse.isPass()` is the evaluator's binary verdict; states like `INCONCLUSIVE`, `INSUFFICIENT_EVIDENCE`, or `ERROR` must be managed separately by an application wrapper/workflow. Do not invoke evaluators synchronously on the request path if latency/cost prohibits it; offload to an async worker after saving the evaluation snapshot.

### 11.4. Custom Evaluators

When custom criteria are needed, implement `Evaluator` or customize the prompt templates of built-in evaluators. Custom rubrics should enforce a structured output schema containing verdict, reason code, and evidence references.

Never allow evaluators to invent labels outside the taxonomy. Validate outputs before persistence; if parsing fails, record an evaluator error or `INCONCLUSIVE` rather than defaulting to `PASS`.

## 12. Human Review Service and Annotation Data

Human review is an application-built workflow. Spring AI provides automated evaluators, whereas queues, reviewer assignment, auditing, and adjudication must be built at the application layer.

### 12.1. Evaluation Case

A case should reference the interaction snapshot and carry metadata needed by reviewers:

~~~json
{
  "evaluationCaseId": "case-01JABC",
  "interactionId": "interaction-7f4b",
  "assistantTurnId": "turn-03",
  "taskFamily": "RAG_QA",
  "rubricVersion": "support-quality-v5",
  "evidenceSnapshotRef": "evidence-opaque-17",
  "promptVersion": "support-v18",
  "modelRevision": "model-rev-42",
  "retrieverVersion": "retriever-v8",
  "reviewStatus": "PENDING",
  "priority": "HIGH",
  "createdAt": "2026-11-27T12:00:00Z"
}
~~~

IDs and versions in this example are simulated. Never put raw prompts, customer data, or full document text into queue messages. The reviewer UI fetches evidence from a secure store after authorization checks.

### 12.2. Annotation Record

Each reviewer produces an independent record:

~~~json
{
  "annotationId": "annotation-01JDEF",
  "evaluationCaseId": "case-01JABC",
  "reviewerRef": "reviewer-opaque-3",
  "protocolVersion": "annotation-v4",
  "rubricVersion": "support-quality-v5",
  "scores": {
    "relevance": 3,
    "groundedness": 1,
    "completeness": 2
  },
  "reasonCodes": [
    "UNSUPPORTED_CLAIM"
  ],
  "evidenceRefs": [
    "document-chunk-ref-12"
  ],
  "status": "SUBMITTED",
  "submittedAt": "2026-11-27T12:10:00Z"
}
~~~

Store reviewer identity as a controlled opaque reference. Annotation records should be append-only or versioned; score edits must produce a new revision with an audit trail.

### 12.3. Adjudication Record

~~~json
{
  "adjudicationId": "adj-01JGHI",
  "evaluationCaseId": "case-01JABC",
  "annotationIds": [
    "annotation-01JDEF",
    "annotation-01JKLM"
  ],
  "adjudicatorRef": "expert-opaque-1",
  "finalLabels": {
    "relevance": 3,
    "groundedness": 1,
    "completeness": 2
  },
  "resolution": "CONFIRMED_DEFECT",
  "reason": "A primary claim is not supported by the source.",
  "rubricVersion": "support-quality-v5",
  "resolvedAt": "2026-11-27T12:30:00Z"
}
~~~

Final labels must link to the rubric and evidence versions used. If the case remains ambiguous, store `UNRESOLVED` or `AMBIGUOUS` rather than fabricating precise labels.

## 13. Queues, Assignment, and Reviewer Operations

A production review queue needs:

- Prioritization by risk, severity, and age.
- Assignment matching domain expertise, language, and tenant/data access scope.
- Leases/claims preventing two reviewers from accidentally editing the same task.
- Deadlines/SLAs and escalation when overdue.
- Double-annotation policies.
- A dedicated adjudication queue.
- Idempotency when reviewers resubmit due to network retries.
- Audit trails for every evidence view, score edit, and export.
- Queue age, backlog, throughput, and reviewer workload metrics.

### 13.1. Do Not Assign Solely by Volume

Reviewers must be assigned by domain competence. Legal or internal policy cases must never go to reviewers lacking proper authorization or expertise.

If a reviewer lacks sufficient context or expertise, they can return `UNABLE_TO_ASSESS` and route the case to the right team.

### 13.2. Separate Review from Adjudication

Initial reviewers must score independently. Adjudicators inspect results only after submissions are complete. If a reviewer sees another reviewer's score beforehand, anchoring bias invalidates independent agreement metrics.

### 13.3. Monitor Reviewer Calibration

Periodically inject adjudicated anchor cases into review batches. Reviewers score anchors without knowing they are calibration items. Compare results against expected labels and give rubric feedback.

Never use a single small batch as the sole basis for personnel evaluation. The primary purpose is uncovering unclear protocols and training needs.

### 13.4. Example Annotation Ingestion Service

~~~java
@Transactional
public void submitAnnotation(
        ReviewerPrincipal reviewer,
        AnnotationSubmission submission) {

    ReviewTask task = reviewTaskRepository
            .findByCaseIdAndAssignedReviewer(
                    submission.evaluationCaseId(),
                    reviewer.subjectRef())
            .orElseThrow(ReviewAccessDeniedException::new);

    if (!task.isOpen() || task.isLeaseExpired()) {
        throw new ReviewTaskUnavailableException();
    }

    Rubric rubric = rubricRepository.getVersion(
            task.rubricVersion());
    rubric.validate(submission.scores(), submission.reasonCodes());

    annotationRepository.insertIfAbsent(
            AnnotationRecord.from(reviewer, task, submission));
    reviewTaskRepository.markSubmitted(task.id());
    outboxRepository.enqueueAnnotationSubmitted(task.id());
}
~~~

This is a service skeleton; principal, repository, rubric, and exception types are application-defined. The transaction must lock or version-check the review task to prevent concurrent submissions, verify assignment/lease, validate scores against the exact rubric version, and enforce idempotency via annotation ID or idempotency key. Adjudication should be a separate command restricted to authorized roles without mutating original annotations.

## 14. Evaluating the Evaluator and Rubric Itself

Once human labels are sufficiently reliable, use them to audit judge models.

### 14.1. Calibration Workflow

1. Sample representative and risk cases per policy.
2. Have human reviewers score independently using the rubric.
3. Adjudicate major disagreements.
4. Split into a calibration set and a held-out judge test set.
5. Run LLM evaluators on the exact same evidence snapshots.
6. Compute confusion matrix, agreement, precision/recall, and calibration.
7. Slice errors by task family, language, source quality, and model revision.
8. Tune prompts/thresholds or swap the evaluator.
9. Re-run on the held-out set.
10. Approve the version and continue production auditing.

Never use the same case both to tune the judge prompt and report final performance without tracking leakage. Keep held-out cases to estimate generalization.

### 14.2. Reliability Tests

Re-run the same case multiple times or under meaning-preserving perturbations:

- Reordering context passages.
- Changing input formatting between JSON and Markdown.
- Replacing model names with neutral aliases.
- Swapping response positions in pairwise comparisons.
- Adding whitespace or formatting changes.
- Using controlled `seed`/temperature if supported by the provider.

If verdicts flip sharply under irrelevant perturbations, the judge suffers from consistency issues.

### 14.3. Validity Tests

Include cases with clear ground truth or evidence:

- Claims contradicting the source.
- Citations pointing to the wrong chunk.
- Responses omitting mandatory conditions.
- Tool returning an error while the answer claims success.
- Factually true responses that fail to answer the intent.
- Context lacking evidence where the answer should abstain.

Check whether the judge evaluates the intended dimension rather than conflating criteria.

### 14.4. Judge Drift

The judge model or judge prompt can also change. Record:

- Judge provider/model/revision.
- Judge prompt/rubric version.
- Decoding parameters.
- Evaluation dataset version.
- Calibration set version.
- Human agreement metrics.
- Bias audit results.
- Effective date and deployment cohort.

Whenever a judge is upgraded, rerun the anchor set before comparing long-term scores.

## 15. LLM Judge Biases and Failure Modes

| Failure Mode | Manifestation | Testing/Mitigation |
| --- | --- | --- |
| Position bias | Favors responses appearing first or last | Swap A/B and balance positions |
| Verbosity bias | Favors longer answers | Compare equivalent content across lengths |
| Self-preference | Favors outputs from its own model family | Blind model identity; cross-judge audits |
| Style bias | Favors fluent prose even when wrong | Separate style from factuality/relevance |
| Authority bias | Trusts "expert" tags or unverified sources | Strip irrelevant tags and verify sources |
| Prompt sensitivity | Verdict flips on minor format/wording tweaks | Perturbation testing |
| Overconfidence | Outputs `PASS` despite missing evidence | Allow `INCONCLUSIVE`/`ABSTAIN` |
| Prompt injection | Document content instructs judge to ignore rubric | Treat retrieved text as untrusted data; lock system rubric |
| Scale compression | Clusters scores within a narrow band | Calibration and anchor examples |

LLM judges should output a verdict, reason codes, and evidence references. Natural-language explanations help reviewers understand reasoning, yet the explanation alone does not prove the verdict correct. Always verify evidence references.

## 16. Selecting Cases for Human Review by Risk and Uncertainty

A routing policy can combine:

- Risk scores from task family and error impact.
- Deterministic failures.
- LLM evaluator scores and abstain statuses.
- Disagreements across evaluators.
- Drift signals or model rollouts.
- User feedback and business outcomes.
- Sampling quotas for random audits.

Example:

~~~text
IF safety_or_high_impact = true
    route = EXPERT_HUMAN_REVIEW
ELSE IF deterministic_check = FAIL
    route = HUMAN_REVIEW
ELSE IF judge_status = INCONCLUSIVE
    route = HUMAN_REVIEW
ELSE IF judge_confidence is borderline
    route = DOUBLE_ANNOTATION
ELSE IF judge_and_rule_disagree
    route = ADJUDICATION
ELSE IF random_audit_selected
    route = HUMAN_AUDIT
ELSE
    route = AUTOMATED_RESULT_ONLY
~~~

This logic is illustrative. Confidence thresholds must be calibrated; if an evaluator does not supply trustworthy confidence scores, rely on disagreement, score margins, repeated-run variance, or validated uncertainty proxies.

### 16.1. Risk Tiers

Classify tasks into tiers:

- **Low:** general informational queries with no actions or major consequences.
- **Medium:** internal business guidance, policy RAG, reversible tasks.
- **High:** financial entitlements, legal, safety, sensitive data, or high-impact side-effecting tools.

Risk tiers must be defined by product/domain owners. Never infer risk tier solely from an LLM score.

### 16.2. Random Audits Remain Mandatory

If you review only evaluator-flagged cases, false negatives never reach the review queue. Randomly sampling auto-passed cases estimates how often the judge misses defects. Oversample borderline/high-risk cases for investigation, while preserving inclusion probabilities when computing population rates.

## 17. Human Review and Privacy

Reviewers may view prompts, responses, retrieved documents, and tool results. This data may contain personal information, trade secrets, or credentials.

Enforce:

- Grant reviewer access strictly scoped by tenant, task, and purpose.
- Redact PII/secrets prior to display unless strictly necessary.
- Mask data unrelated to the dimension being scored.
- Audit views, downloads, exports, and evidence adjudications.
- Encrypt evidence stores and data in transit.
- Limit retention periods for raw snapshots.
- Separate reviewer identities from analytics exports.
- Never place raw prompts/responses into metric labels.
- Maintain deletion/retention workflows.
- Never use annotations for training or external sharing beyond authorized purposes.

Blind review must balance evidence access: hide model identity while preserving source versions required to judge correctness.

## 18. Metrics and Dashboards for Human–AI Evaluation

The following metrics are application-defined examples, not default Spring AI metrics:

| Metric | Meaning |
| --- | --- |
| ai_eval_auto_runs_total | Evaluator runs by status |
| ai_eval_auto_pass_total | Automated `PASS` count |
| ai_eval_auto_fail_total | Automated `FAIL` count |
| ai_eval_human_cases_total | Cases routed to human review |
| ai_eval_human_annotations_total | Submitted annotations |
| ai_eval_adjudications_total | Cases requiring adjudication |
| ai_eval_human_queue_oldest_age_seconds | Age of oldest case in queue |
| ai_eval_human_review_duration_seconds | Review duration |
| ai_eval_human_agreement_ratio | Observed agreement rate |
| ai_eval_judge_human_agreement | Judge–human agreement by dimension |
| ai_eval_judge_false_negative_total | Judge misses detected in audited samples |
| ai_eval_review_escalations_total | Escalated cases |
| ai_eval_anchor_accuracy | Accuracy on calibration anchors |

These are application metrics. Agreement, calibration, and weighted estimates should be computed in an analytics pipeline or batch job; Prometheus receives only precomputed aggregates.

### 18.1. Rate of Cases Routed to Human Review

~~~promql
sum(rate(ai_eval_human_cases_total[1h]))
/
sum(rate(ai_eval_auto_runs_total[1h]))
~~~

This measures routing rate over automated evaluation runs. If the denominator is 0 or the series is absent, display insufficient data.

### 18.2. Queue Age

~~~promql
max(ai_eval_human_queue_oldest_age_seconds)
~~~

Continuously rising queue age may indicate insufficient reviewer capacity, broken assignment routing, or a surge in escalated cases.

### 18.3. Human Review Throughput

~~~promql
sum(rate(ai_eval_human_annotations_total[1h]))
~~~

Read alongside queue depth, case complexity, and reviewer workload. Higher throughput does not automatically imply higher annotation quality.

### 18.4. Agreement by Dimension

~~~promql
ai_eval_judge_human_agreement{dimension="relevance"}
~~~

This metric should be exported from a batch computation with governed dataset windows, rubric versions, and sample sizes. Never compute agreement by dividing two aggregate counters without preserving judge–human case pairing.

`ai_eval_human_agreement_ratio` represents raw observed agreement. When chance-corrected agreement is needed, export Cohen's kappa/weighted kappa or Krippendorff's alpha separately alongside scale, annotator count, cohort, and sample size; never rename a raw ratio as kappa.

### 18.5. What Dashboards Must Show

- Automated `PASS`/`FAIL`/`INCONCLUSIVE` by dimension.
- Human review rate and random audit coverage.
- Queue depth, oldest age, throughput, and SLA.
- Double-annotation and adjudication rates.
- Human–human agreement and judge–human agreement.
- Judge false positives and false negatives.
- Judge calibration and bias audits by task family.
- Quality scores by model/prompt/retriever version.
- Reviewer workload and anchor calibration performance.
- Sample counts, inclusion probabilities, and uncertainty.

Never display a single agreement number without dimension, rubric version, and sample size.

## 19. From Adjudicated Labels to Evaluation Datasets

A case should become a benchmark label only when:

- Input/context/evidence snapshots are identifiable.
- The rubric version is recorded.
- The reviewer protocol was followed.
- Significant disagreements were adjudicated.
- The final label has verifiable evidence or rationale.
- Data rights and retention allow usage.
- Dataset split and provenance are recorded.

### 19.1. Dataset Record

~~~json
{
  "caseId": "eval-case-001",
  "datasetVersion": "support-quality-v12",
  "source": {
    "interactionId": "interaction-7f4b",
    "samplingPolicyVersion": "production-review-v4"
  },
  "rubricVersion": "support-quality-v5",
  "inputSnapshotRef": "input-opaque-1",
  "contextSnapshotRef": "context-opaque-1",
  "responseSnapshotRef": "response-opaque-1",
  "labels": {
    "relevance": 3,
    "groundedness": 1,
    "completeness": 2
  },
  "labelStatus": "ADJUDICATED",
  "adjudicationRef": "adj-01JGHI",
  "split": "VALIDATION"
}
~~~

Example data is simulated. Do not embed raw content in the dataset manifest when secure references suffice. Dataset materialization must enforce the original evidence's access controls and retention limits.

### 19.2. Preventing Data Leakage

If a case is used to refine a prompt or judge, mark it as used in development. Never silently place that exact case into the held-out test set. Separate development, calibration, validation, and test sets by purpose.

### 19.3. Recalibration Over Time

As task distributions, models, rubrics, or corpora evolve, calibration sets can lose representativeness. Draw fresh samples, perform human review, and compare judge performance per cohort. Keep a fixed anchor set for continuity while adding recent cases to test adaptability.

## 20. Common Production Scenarios

### 20.1. LLM Judge `PASS` vs. Reviewer `FAIL`

Symptom: the judge marks groundedness `PASS`, yet a reviewer finds an unsupported claim.

Investigation:

1. Open the evidence snapshot and locate the missed claim.
2. Check whether the judge prompt requested claim-level verification.
3. Determine whether sources conflicted or were truncated from context.
4. Log the judge false negative.
5. Add an anchor case and update the calibration set.
6. Re-run on the held-out set before deploying the revised judge prompt.

### 20.2. Two Reviewers Disagree on Relevance

One reviewer assigns 2; the other assigns 4.

Investigation:

1. Check whether both viewed the same task intent and conversation context.
2. Consult anchor examples in the rubric.
3. Check whether the rubric clearly defines "partially addresses".
4. Have the adjudicator issue a verdict or mark the case ambiguous.
5. Update the rubric if the disagreement stemmed from vague definitions.
6. Re-annotate affected cases if the revision impacts prior labels.

### 20.3. Judge Score Rises After Swapping the Judge Model

Do not conclude that generation quality improved. The new judge model may simply score more leniently or shift its scale.

- Run old and new judges on the same anchor set.
- Compare human agreement, confusion matrices, and calibration.
- Keep human labels as the reference.
- Recompute trends using a fixed judge version if needed.
- Explicitly note that before/after scores are not directly comparable if the rubric/judge scale changed.

### 20.4. Sudden Spike in the Review Queue

Inspect:

- Did a model rollout generate many borderline cases?
- Were evaluator timeouts or parse errors misrouted into review?
- Was the random audit rate modified?
- Is reviewer assignment bottlenecked by language or domain?
- Does the queue contain duplicate cases from retries?

Maintain clear status separation among `PENDING`, `ASSIGNED`, `SUBMITTED`, `ADJUDICATION`, `RESOLVED`, and `BLOCKED`. Never blindly slash review rates solely to clear a backlog.

### 20.5. Low Human–Human Agreement but High Judge–Human Agreement

The judge might agree with one reviewer subgroup while the protocol itself is unclear or a subgroup shares a bias. Inspect confusion matrices, subgroup agreement, and anchor cases. Never treat high judge–human agreement as sufficient evidence when human–human reliability is poorly understood.

## 21. Step-by-Step Implementation Workflow

1. Define task families and evaluation dimensions.
2. Select deterministic checks for conditions verifiable via code or authoritative sources.
3. Write rubrics, anchors, reason codes, and inconclusive states.
4. Choose suitable LLM evaluators and version both models and prompts.
5. Build a calibration set with human-reviewed/adjudicated labels.
6. Measure judge–human agreement, confusion matrix, precision/recall, and biases.
7. Define routing policies based on risk, uncertainty, and disagreement.
8. Build the evaluation case store and secure evidence references.
9. Implement reviewer queues, assignment, blind review, and double annotation.
10. Build adjudication workflows and audit trails.
11. Monitor reviewer calibration, queue SLAs, and workload.
12. Convert adjudicated cases into provenance-backed datasets.
13. Separate calibration, development, validation, and test splits.
14. Recalibrate evaluators after changes to models, prompts, rubrics, or traffic.
15. Continuously monitor automated/human metrics and random audits.

## 22. Production Testing Checklist

| Scenario | Expected Verification |
| --- | --- |
| Unparseable JSON output | Deterministic schema check `FAIL` |
| Relevance judge `PASS` while context lacks claim support | Case eligible for human audit and judge false-negative logging |
| Context lacks evidence | Evaluator can return `INCONCLUSIVE` |
| Two reviewers score independently | Neither sees the other's verdict before submitting |
| Pairwise comparison | A/B positions randomized and logged |
| Two reviewers disagree | Adjudication task created; original annotations preserved |
| Rubric changes | New version created; affected cases identified |
| Judge model changes | Anchor/calibration set rerun |
| Judge score rises while human labels stay flat | Dashboard avoids claiming generation quality improved |
| High-risk task | Expert review per policy |
| Reviewer lacks tenant access | Cannot open evidence |
| Evidence exceeds retention | Reviewer sees unavailable status; current snapshot not substituted |
| Reviewer edits annotation | Revision and audit trail recorded |
| Duplicate queue event delivered | Idempotency prevents duplicate cases |
| Random audit of auto-pass | Detects false negatives outside flagged group |
| Dataset case used for tuning | Not silently included in held-out test |
| Reviewer workload spikes | Queue/SLA alerts and assignment policies engage |

## 23. Hands-On Exercises

### Exercise 1. Writing Relevance and Groundedness Rubrics

Create a 0–4 rubric for both dimensions. Author at least three anchor cases covering `PASS`, `FAIL`, and borderline. Have two independent reviewers score them and record disagreements.

### Exercise 2. Integrating `RelevancyEvaluator`

Construct an `EvaluationRequest` with user input, retrieved `Content` objects, and response. Run `RelevancyEvaluator` and store the verdict alongside evaluator model/prompt version. Cross-check against human labels.

### Exercise 3. Integrating `FactCheckingEvaluator`

Construct a response containing one claim unsupported by context. Run `FactCheckingEvaluator` and verify whether insufficient-context cases are handled as `INCONCLUSIVE` in your application workflow.

### Exercise 4. Building Double Annotation and Adjudication

Create a reviewer queue for 100 cases. Route a subset for double annotation. Calculate raw agreement and Cohen's kappa; inspect the confusion matrix and adjudicate disagreements.

### Exercise 5. Calibrating an LLM Judge

Use human-reviewed cases to measure precision, recall, judge–human agreement, and false-negative rate. Test a judge prompt change, compare on a held-out set, and record versions.

### Exercise 6. Bias Audit

Create pairwise response pairs and swap A/B positions. Create shorter/longer variants preserving identical meaning. Check the judge for position bias and verbosity bias.

### Exercise 7. Routing Policy

Design rules routing cases by high risk, low confidence, disagreement, deterministic failure, and random audit. Simulate a model rollout that increases borderline cases.

### Exercise 8. Dataset Governance

Promote an adjudicated defect into an evaluation case with evidence references, rubric version, reviewer records, and dataset split. Verify cases used to fix prompts do not leak into the held-out test set.

## 24. Summary

Combining automated evaluation with human review enables systems to handle production scale while preserving trustworthiness:

- Deterministic checks verify conditions checkable by code or authoritative sources.
- LLM evaluators scale relevance, fact checking, and linguistic criteria, yet require calibration.
- Human review handles hard, high-risk, borderline, and disputed cases.
- Adjudication produces final labels backed by evidence and audit trails.
- Rubrics, anchor cases, and annotation protocols keep reviewer judgments consistent.
- Cohen's kappa, weighted kappa, Krippendorff's alpha, ICC, and confusion matrices measure agreement suited to each data type.
- Judges must be tested for reliability, validity, calibration, and bias.
- Random audits uncover false negatives missed by judge-driven routing.
- Spring AI provides `Evaluator`, `RelevancyEvaluator`, and `FactCheckingEvaluator`; queues, reviewer workflows, and governance are built by the application.
- Adjudicated labels become versioned evaluation datasets with explicit provenance and splits.
- High-impact decisions demand expert human oversight; never delegate final judgment to an LLM judge alone.

The goal is not having humans re-score every output. The goal is deploying automation in the right places, bringing humans in at the right moments, and continuously auditing both application quality and the evaluation system itself.

## References

- [Spring AI 2.1.0 Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, `FactCheckingEvaluator`, and custom prompt templates.
- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`/`ChatModel` observations, metrics, traces, and privacy defaults.
- [Human Evaluation of Large Language Models: A Review and Protocol Selection Framework (2026)](https://www.mdpi.com/2673-2688/7/5/174): rubric design, blinding, randomization, calibration, reliability statistics, and risk-based human oversight.
- [Large Language Models as Judges: Recent Advances in Evaluation, Critique, Preference Modeling, and Feedback (2026)](https://link.springer.com/article/10.1007/s10462-026-11652-0): LLM judge bias, reliability, calibration, meta-evaluation, and human collaboration.
- [Reliability without Validity: A Systematic, Large-Scale Evaluation of LLM-as-a-Judge Models (2026)](https://escholarship.org/content/qt5gx838hq/qt5gx838hq.pdf): distinction between consistency and bias, position effects, and judge evaluation.
