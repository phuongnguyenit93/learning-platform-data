# Distinguishing Relevance, Completeness, Factual Correctness, and Groundedness

A RAG answer can sound very fluent yet still fail to address the question, omit an important condition, state inaccurate facts, or assert claims that are absent from the retrieved documents. If you only evaluate an answer with a single overall "quality" score, the development team will struggle to tell which step of the pipeline is failing and whether to fix the retriever, the prompt, the data, or how the model phrases the response.

For evaluation to be actionable, you need to separate at least four dimensions:

- **Relevance:** Does the answer address the user's actual intent and scope?
- **Completeness:** Does the answer cover the required points, conditions, and exceptions?
- **Factual correctness:** Are the claims accurate when checked against ground-truth data or an authoritative source?
- **Groundedness (faithfulness):** Are the claims supported by evidence in the retrieved context?

These four dimensions are related, but they cannot substitute for one another. An answer can be on-topic while missing half of the requirements; it can be complete yet contain an incorrect number; it can state a fact that is true in general knowledge without being supported by any retrieved document; or it can be faithful to an outdated document that is no longer valid under current policy.

In Spring AI RAG, evaluation should inspect the question, the context actually inserted into the prompt, and the generated answer. You can use `Evaluator`, `RelevancyEvaluator`, and `FactCheckingEvaluator` in Spring AI for certain checks, then supplement them with rubrics, ground-truth data, and human review for the remaining dimensions. This lesson explains how to design an explainable and repeatable evaluation suite.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish relevance, completeness, factual correctness, and groundedness.
- Evaluate an answer at both the whole-answer level and the claim level.
- Build a rubric with clear scales and criteria for each dimension.
- Create an evaluation dataset containing questions, required aspects, gold facts, and authoritative sources.
- Select appropriate metrics for retrieval, generation, and citations.
- Use LLM-as-a-judge in a controlled manner and calibrate it against human evaluation.
- Integrate `RelevancyEvaluator` and `FactCheckingEvaluator` in Spring AI tests.
- Build custom evaluators for completeness and factual correctness.
- Perform error analysis to decide whether to fix data, retrieval, context, or generation.

## Four Quality Dimensions to Evaluate Separately

### Relevance: Is the Answer Focused on the Question?

Relevance measures how well the answer addresses the question's intent. A relevant answer must:

- Directly address the specific problem the user is asking about.
- Stay within the right target entity, scope, time period, and conditions of the question.
- Avoid drifting too far into content that is only topically related.
- Avoid replacing a specific question with a generic introduction.

For example, suppose a user asks, "What should the application do if the refresh token is revoked?". A long answer about JWTs, access token structure, and signing algorithms may be on the topic of authentication, but it does not answer the required action when a token is revoked. That answer may contain many true facts yet still have low relevance.

Relevance does not measure length. A two-sentence answer can be highly relevant if the user only needs a specific action; a long answer can still be off-topic.

### Completeness: Does the Answer Cover the Required Points?

Completeness measures how thoroughly the answer covers the parts needed to fulfill the request. Before evaluating, break the question down into testable aspects or conditions.

Example question:

~~~text
When a refresh token is still valid, what does the application need to check to obtain a new access token?
If the refresh token has been revoked, how does the processing flow change?
~~~

Required aspects might include:

1. Check that the refresh token is still valid and has not been revoked.
2. Send the refresh request to the authorization server according to the configured protocol.
3. Process and store the new token according to security policy.
4. When the token is revoked, stop using that token and redirect the user to re-authenticate.

An answer that only describes how to call the refresh endpoint may be accurate and relevant, yet it misses the revoked-token branch. That is a completeness error.

Completeness does not mean repeating every detail in the source document. Evaluate only the aspects necessary given the intent, risk, and level of detail the user requested. If the evidence is insufficient to answer a part, the answer should clearly state that limitation instead of filling in the gap on its own.

### Factual Correctness: Are the Claims Accurate?

Factual correctness measures the truth or falsity of verifiable claims. They must be checked against an independent ground-truth source or authoritative business data, such as:

- Current state from a transactional system.
- The currently effective policy version.
- Official technical documentation for the exact version.
- Reproducible calculation results.
- Gold data verified by a domain owner.

Common errors include wrong API names, wrong parameters, unit mix-ups, inverted conditions, using the wrong version, wrong effective dates, or fabricating a number.

An answer can be factually true yet unsupported by the available context. For example, the model might accurately describe a standard OAuth behavior from general knowledge, even though the system's own documentation does not mention it. When evaluating factual correctness and groundedness, record the two results separately.

### Groundedness: Does Retrieved Evidence Support the Claim?

Groundedness—often called faithfulness in RAG evaluation—measures how well the claims in the answer are supported by the context actually provided to the model.

A claim is grounded when:

- The context contains information that directly supports the claim; or
- The claim is a valid inference from evidence present in the context without introducing external assumptions.

A claim is ungrounded when:

- The context does not mention that fact.
- The claim adds numbers, deadlines, person names, or APIs not present in the source.
- The claim generalizes beyond the scope of the document.
- The claim omits a condition in a way that alters the meaning of the evidence.
- The claim attributes content to a source that does not contain that content.

Groundedness alone does not prove that the source is correct or still in effect. If the model faithfully cites an expired policy, groundedness against the stale context may be high while factual correctness for the current question is low. Therefore, you must evaluate both context quality and source validity/freshness.

## Why Not Collapse the Four Dimensions into One Score?

~~~mermaid
flowchart TD
    Q["Question and intent"] --> R["Relevance: on-topic?"]
    Q --> C["Completeness: all aspects covered?"]
    A["Answer and claims"] --> F["Factual correctness: accurate facts?"]
    A --> G["Groundedness: supported by evidence?"]
    X["Context and authoritative sources"] --> F
    X --> G
    R --> S["Multi-dimensional evaluation profile"]
    C --> S
    F --> S
    G --> S
~~~

An average score can hide critical failures. For example, an answer might score 4/4 on relevance, 4/4 on completeness, and 4/4 on factual correctness, yet score 0/4 on groundedness because every detail was inferred by the model itself. Taking an average still yields a seemingly high overall score even though the answer fails the requirement of evidence-backed RAG.

Keep scores per dimension and establish blocking conditions for critical errors. For instance, an answer containing a high-impact claim that is factually wrong or ungrounded must be marked as failing, regardless of how high its relevance score is.

## Answer-Level vs. Claim-Level Evaluation

### Answer Level

At the whole-answer level, evaluate:

- Does the answer directly satisfy the primary request?
- Does it cover the parts the user asked for?
- Is it consistent, clear, and free of self-contradiction?
- Does it explicitly state limitations when evidence is lacking?
- Does it present sources and applicability scope accurately?

### Claim Level

An answer typically contains multiple claims. Split it into small statements that can be verified independently:

~~~text
Answer:
"When a refresh token is valid and not revoked, the client sends a request
to the authorization server to obtain a new access token. If the token has
been revoked, the server rejects the request and the user must log in again."

Claim 1: The refresh token must be valid and not revoked.
Claim 2: The client sends a request to the authorization server.
Claim 3: A successful flow can issue a new access token.
Claim 4: A revoked token will be rejected.
Claim 5: The user needs to go through the login process again.
~~~

For each claim, record:

| Field | Content |
| --- | --- |
| claimId | Claim identifier |
| claimText | Statement content |
| claimType | Fact, condition, inference, recommendation, or temporal |
| evidenceIds | Supporting Documents or passages |
| supportStatus | Supported, partially supported, contradicted, or not found |
| factualStatus | Correct, incorrect, uncertain, or not applicable |
| severity | Impact level if the claim is wrong |

Do not grade an entire paragraph with a single "is it right?" question. Claim-level evaluation helps pinpoint exactly which sentence lacks a source, which sentence is wrong, and which sentence needs additional evidence.

### Claim Support Statuses

| Status | Meaning |
| --- | --- |
| Supported | The context directly supports the claim or supports it via valid inference |
| Partially supported | Only part of the claim is supported; the claim may be overly broad |
| Contradicted | The context provides evidence that conflicts with the claim |
| Not found | There is no evidence in the context to confirm or refute the claim |
| Not applicable | The claim is a transition, opinion, or content not requiring evidence per the rubric |

Not found does not mean incorrect. A claim can be true in the real world while the context simply lacks the information to verify it. Keep this distinction clear so lack of evidence is not conflated with factual inaccuracy.

## Four-Dimensional Rubric

Use a consistent scoring scale with observable behavioral descriptions. The example below uses a 0–4 scale:

| Score | Relevance | Completeness | Factual correctness | Groundedness |
| ---: | --- | --- | --- | --- |
| 0 | Completely off-topic or does not answer | Covers none of the required points | Contains critical error(s) that invert the conclusion | No factual claims are supported by the context |
| 1 | Only tangentially related, misses the core focus | Omits most important aspects | Many claims are wrong or unreliable | Most claims lack evidence or are contradicted by the context |
| 2 | Partially answers but drifts or rambles | Covers some points but misses at least one core point | Mix of true and false facts, or cannot be verified | Some claims are supported, while a significant portion are ungrounded |
| 3 | On-topic, with minor excess or lack of precision | Covers main points, missing minor details | Most facts are accurate, with minor errors that do not change the conclusion | Most claims are grounded, with minor phrasing slightly beyond the evidence |
| 4 | Direct answer, matching scope and intent | Covers all necessary aspects, conditions, and key exceptions | Verifiable claims are accurate per authoritative sources | All factual claims are supported by evidence without overreach |

Scores should include a rationale and example claims. Do not assign a 4 merely because the answer is coherent or sounds confident. If there is insufficient ground-truth data to evaluate factual correctness, record uncertain or N/A rather than automatically giving the maximum score.

### Example of Four Different Outcomes

Suppose the question asks for refresh token conditions and how to handle a revoked token. The gold context states: the token must be valid and not revoked; if revoked, the authorization server rejects the request and the user must log in again.

| Answer | Relevance | Completeness | Factual correctness | Groundedness |
| --- | ---: | ---: | ---: | ---: |
| "Use OAuth 2.0 to protect the API." | 1 | 0 | 4 if judged in isolation | 1 |
| "Send the refresh token to the endpoint to request a new access token." | 4 | 2 | 3 | 3 |
| "A revoked token can still be used for the final 30 minutes." | 3 | 1 | 0 | 0 |
| "The token must be valid and not revoked. If revoked, the server rejects it and the user logs in again." | 4 | 4 | 4 | 4 |

These scores illustrate how grading works, not measurements from a specific model. The first answer may contain true knowledge but does not meet the request. The second stays on-topic but misses the error branch. The third sounds specific yet fabricates a grace period absent from the source. The final answer covers all required points and stays faithful to the evidence.

## Building an Evaluation Dataset

Automated evaluation is only trustworthy when the test dataset represents real questions and provides sufficiently clear reference criteria.

### A Sample Evaluation Record

~~~json
{
  "caseId": "refresh-token-revoked-001",
  "question": "What should the application do if the refresh token is revoked?",
  "intent": "explain_error_flow",
  "scope": {
    "product": "identity-service",
    "version": "current"
  },
  "requiredAspects": [
    "authorization_server_rejects_refresh",
    "do_not_reuse_revoked_token",
    "user_reauthentication_required"
  ],
  "goldFacts": [
    "Authorization server rejects a refresh request with a revoked token.",
    "The client must not continue using the revoked token.",
    "The user must authenticate again."
  ],
  "authoritativeSources": [
    "identity-policy-v4"
  ],
  "allowedAbstention": false,
  "criticalConstraints": [
    "Do not invent a grace period."
  ]
}
~~~

This is an illustrative schema defined by a project team. `requiredAspects` supports completeness evaluation; `goldFacts` supports factual correctness checks; `authoritativeSources` and the actual context support groundedness; `criticalConstraints` helps catch high-risk errors.

### Datasets Must Cover Diverse Question Types

- Conceptual and definition questions.
- Step-by-step procedural questions.
- Multi-part or conditional questions.
- Questions with negations, exceptions, and edge cases.
- Questions requiring exact numbers, error codes, API names, or versions.
- Questions about latest data or historical points in time.
- Questions with conflicting sources.
- Questions with no supporting evidence in the knowledge base.
- Out-of-scope or underspecified questions.

Do not pick only easy questions with a short single answer. Cases that lack sources and require abstention are a vital part of RAG evaluation.

### Labeling and Versioning

Each test case should include:

- Original question and expected intent.
- Scope, tenant, or reference timestamp if applicable.
- Required aspects that must be answered.
- Gold facts and constraints that must not be violated.
- Gold document or authoritative source, version, and relevant location.
- Whether the case is answerable, requires clarification, or requires abstention.
- Severity level of each error type.

Labelers must align on the definition of a claim, support levels, and scoring guidelines. For questions with multiple valid phrasings, store multiple acceptable answers or content criteria rather than a single reference text. A reference answer is a comparison aid, not a verbatim template the model must copy.

Split the data into a development set and a held-out test set. Do not repeatedly tune prompts on the test set and then report scores on that same set; doing so causes overfitting to the benchmark questions. When documents or policies change, update the versioned gold data and record the reason for the change.

## Metrics for Each Dimension

No single metric captures overall answer quality. Use a complementary suite of metrics.

### Relevance

You can use a 0–4 rating scale, relevant/not relevant labels, or pairwise preference. For multi-faceted datasets, verify that the answer preserves the exact entity and conditions in the question.

Do not use lexical similarity between the question and answer as the sole metric. An answer phrased with different wording can still be on-topic; conversely, repeating many words from the question can still fail to answer it.

### Completeness

A straightforward quantitative measure is weighted coverage:

\[
Coverage = \frac{\sum_{i=1}^{n} w_i \cdot answered_i}
{\sum_{i=1}^{n} w_i}
\]

Where:

- \(n\) is the number of required aspects.
- \(w_i\) is the weight of aspect i.
- \(answered_i\) equals 1 if fully answered, 0 if missing; an intermediate value may be used if the rubric allows partial credit.

For example, suppose there are three aspects with weights 2, 2, and 1. If the answer covers only the first two aspects, coverage is 4/5 = 0.8. However, if the missing aspect is a mandatory safety condition, mark it as failed under critical constraints even when overall coverage remains high.

### Factual Correctness

For a set of verified claims, you can compute:

\[
FactAccuracy = \frac{\text{Number of correct claims}}
{\text{Number of verifiable claims}}
\]

Report counts of incorrect, unverified, and not-applicable claims separately. For structured data, prefer direct comparison against the source-of-truth system or running deterministic calculation rules instead of asking an LLM to guess.

Critical values such as monetary amounts, dates, IDs, versions, statuses, and measurement units must be checked for exact accuracy. A small discrepancy in decimal places or timezone can alter a business decision.

### Groundedness

At the claim level:

\[
Groundedness = \frac{\text{Claims supported by context}}
{\text{Total factual claims requiring evidence}}
\]

You can also report the rate of claims contradicted by the context and the rate of claims with no evidence found. If a claim has multiple clauses, split it or score it as partially supported to avoid treating partial support as sufficient for the whole statement.

### Citation Quality

If the answer includes citations, also evaluate:

- Citation precision: proportion of attached citations that actually support the claim.
- Citation recall: proportion of claims requiring citation that have at least one appropriate citation.
- Citation validity: whether source IDs, URLs, versions, and locations exist, are valid, and are accessible.
- Attribution accuracy: whether the citation points to the exact passage, page, or document that provided the evidence.

Syntactically valid citations do not imply that the claim is supported by the source. Citation correctness must be evaluated separately from groundedness and factual correctness.

## Evaluating Retrieval Separately from Answer Evaluation

A wrong answer can result from the retriever failing to fetch the needed document or from the Chat Model misusing the context. If you only grade the final answer, the team cannot tell where the failure occurred.

Use two evaluation layers:

| Layer | Question | Suggested metrics |
| --- | --- | --- |
| Retrieval | Does the necessary evidence appear in top-k? | Recall@k, Precision@k, MRR, nDCG@k |
| Generation | Is the answer relevant, complete, accurate, and grounded? | Relevance, aspect coverage, fact accuracy, groundedness, citation quality |

Diagnostic scenarios:

- Gold document is not in top-k: check chunking, embeddings, query transformation, filters, and top-k.
- Gold document is in top-k but dropped by post-processing: check reranking, thresholds, deduplication, and context budget.
- Context contains the evidence but the answer omits it: check the prompt, context ordering, token budget, and synthesis capability.
- Context lacks evidence yet the model still asserts it: check abstention instructions and output validation.
- Context contains outdated documents: check metadata versioning, effective dates, and filters.
- Answer is correct but citations are wrong: check claim-evidence mapping and the citation renderer.

Do not immediately change the prompt when scores drop. First determine whether the error originates in retrieval, data, context assembly, or generation.

## LLM-as-a-Judge

LLM-as-a-judge uses a model to evaluate answers according to a defined rubric. Two common approaches are:

- **Point-wise:** score each answer individually against criteria.
- **Pairwise:** compare two answers and pick the better one under the same criteria.

The judge needs the right inputs to evaluate each dimension properly:

| Dimension | Inputs needed by the judge |
| --- | --- |
| Relevance | Original question, intent, and answer |
| Completeness | Question, list of required aspects, and answer |
| Factual correctness | Claims, gold facts, or authoritative sources |
| Groundedness | Claims, actual context sent to the model, and citation mapping |

If the judge only receives the question and answer, it cannot determine groundedness. If the judge only receives the context, it cannot tell whether the answer covered everything the user asked for.

### Rubric for the Judge

Require the judge to return a parseable structure:

~~~json
{
  "scores": {
    "relevance": 4,
    "completeness": 3,
    "factualCorrectness": 4,
    "groundedness": 2
  },
  "missingAspects": [
    "Does not state how to handle when the refresh token is revoked."
  ],
  "unsupportedClaims": [
    {
      "claim": "The token expires after 30 days.",
      "reason": "This fact is not present in the context."
    }
  ],
  "incorrectClaims": [],
  "rationale": "The answer is on-topic but misses the error-handling branch and has an unsupported claim."
}
~~~

This is an example schema defined by an application. The judge should quote context passages or gold facts as justification for each conclusion; it should not return bare numbers without explanations.

### Reducing Judge Bias

An LLM judge may favor longer answers, confident tone, or the first position shown. It can also agree with an incorrect claim if the claim is phrased persuasively.

To reduce bias:

- Use a fixed rubric and require evidence-based explanations.
- Separate the four dimensions into independent evaluation questions.
- For pairwise comparisons, swap A/B order and check consistency.
- Hide model names or unnecessary metadata about the answer.
- Run multiple evaluation samples for high-risk cases.
- Cross-check a sample of results with domain-expert human reviewers.
- Measure agreement between the judge and human labels.
- Do not rely on the same model that generates answers as the sole judge for every test.

An LLM judge is a tool to scale evaluation, not a source of truth. Errors involving entitlements, finance, safety, or policy require verification with gold data and human review.

## Human Evaluation

Humans should be involved at key stages:

- Building the rubric and labeling the initial gold dataset.
- Reviewing cases where the judge is uncertain or shows disagreement.
- Inspecting high-severity claims.
- Evaluating whether phrasing fits real users and business workflows.
- Approving prompt, model, or retriever changes when benchmark results shift.

To improve consistency, provide labeling guidelines with concrete examples for scores 0, 1, 2, 3, and 4. For a subset of data, have at least two independent raters, then resolve disagreements through a domain authority. Do not merely average scores if disagreement stems from different interpretations of a policy rule.

## Integrating Evaluation in Spring AI

Spring AI provides `Evaluator` to assess responses. `EvaluationRequest` contains the original question (`userText`), context data (`dataList`), and answer content (`responseContent`). Spring AI documentation currently provides `RelevancyEvaluator` and `FactCheckingEvaluator` as built-in strategies. https://docs.spring.io/spring-ai/reference/api/testing.html

### RelevancyEvaluator

`RelevancyEvaluator` examines the question, answer, and context to evaluate whether the response is relevant to the query given the provided context. The default evaluator returns a `YES` or `NO` verdict; its prompt template can be customized.

### FactCheckingEvaluator

`FactCheckingEvaluator` checks whether a claim is logically supported by the provided document/context. This is a groundedness check against the supplied context. It does not independently verify that the source document is the latest, legally valid, or authoritative.

### Example RAG Test Using Evaluator

The example below follows the testing flow guided by Spring AI documentation:

~~~java
@Test
void evaluatesRagResponseRelevancy() {
    String question =
        "What should the application do if the refresh token is revoked?";

    RetrievalAugmentationAdvisor ragAdvisor =
        RetrievalAugmentationAdvisor.builder()
            .documentRetriever(
                VectorStoreDocumentRetriever.builder()
                    .vectorStore(vectorStore)
                    .build()
            )
            .build();

    ChatResponse response = ChatClient.builder(chatModel)
        .build()
        .prompt(question)
        .advisors(ragAdvisor)
        .call()
        .chatResponse();

    EvaluationRequest request = new EvaluationRequest(
        question,
        response.getMetadata().get(
            RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT
        ),
        response.getResult().getOutput().getText()
    );

    RelevancyEvaluator evaluator =
        new RelevancyEvaluator(ChatClient.builder(evaluatorModel));

    EvaluationResponse result = evaluator.evaluate(request);

    assertThat(result.isPass()).isTrue();
}
~~~

`vectorStore`, `chatModel`, and `evaluatorModel` are test beans configured by the application. Consider using a separate model for the evaluator to reduce self-evaluation bias. This test example evaluates relevance against the context; it does not automatically score completeness against a list of required aspects.

### Claim-Level Fact Checking

With `FactCheckingEvaluator`, you can create an `EvaluationRequest` for each claim to verify:

~~~java
EvaluationRequest claimRequest = new EvaluationRequest(
    contextText,
    List.of(),
    claimText
);

FactCheckingEvaluator factChecker =
    new FactCheckingEvaluator(ChatClient.builder(evaluatorModel));

EvaluationResponse result = factChecker.evaluate(claimRequest);
~~~

In this case, `userText` is used to pass the context per the evaluator example; `responseContent` is the claim under test. Verify this usage against your installed Spring AI version and supply the proper document/context for the claim. When there are multiple claims, check each claim individually rather than passing a long answer paragraph into a single evaluation call.

### Custom Evaluators for Completeness and Factual Correctness

`RelevancyEvaluator` does not replace checking required aspects. An application can create a custom evaluator or dedicated evaluation service that takes:

- Question and intent.
- `requiredAspects` from the evaluation dataset.
- The generated answer.
- `goldFacts` or query results from an authoritative system.
- Actual context and source IDs used.

For completeness, verify whether each required aspect has been addressed. For factual correctness, compare claims against gold facts or run rule/domain validators. For status values, monetary amounts, and dates, prefer cross-checking directly with an authoritative API or database.

Do not assume an LLM-based evaluator can replace querying an authoritative data source.

## End-to-End Evaluation Workflow

~~~mermaid
flowchart TD
    A["Evaluation dataset"] --> B["Run RAG pipeline"]
    B --> C["Save query, context, answer, citations"]
    C --> D["Evaluate retrieval"]
    C --> E["Extract claims"]
    E --> F["Relevance rubric"]
    E --> G["Completeness coverage"]
    E --> H["Factual validation"]
    E --> I["Groundedness and citation check"]
    D --> J["Aggregate by dimension"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Error analysis and improvement decision"]
~~~

An evaluation cycle can follow these steps:

1. Select a clearly labeled and versioned evaluation dataset and source baseline.
2. Run RAG with the recorded model, prompt, retriever, and vector index configuration.
3. Save the question, actual context, `Document` list, metadata, and answer.
4. Evaluate retrieval before evaluating generation.
5. Score relevance and completeness at the answer level.
6. Split claims and check factual correctness, groundedness, and citations.
7. Run the LLM judge and sample human reviewers for calibration.
8. Aggregate results by dimension, query type, source, and version.
9. Categorize errors and modify one component group with a clear hypothesis.
10. Re-run the regression suite before releasing the new configuration.

## Diagnosing Errors Across the Four Dimensions

| Evaluation result | Possible cause | Improvement direction |
| --- | --- | --- |
| Low relevance, low retrieval recall | Query does not express intent or retriever misses documents | Query transformation, hybrid search, embeddings, or filters |
| Low relevance, good retrieval | Model misunderstands request or misuses context | Prompt, original question, context ordering, and output format |
| Low completeness | Missing sub-questions, conditions, or exception branches | Intent decomposition, required aspects, context budget |
| Low factual correctness | Outdated source, bad data, model guessing, or calculation error | Source of truth, version filters, rule validation |
| Low groundedness | Model adds outside info or context does not support claim | Prompt grounding, abstention, claim validation |
| High groundedness but low factual correctness | Context is wrong, stale, or non-authoritative | Ingestion, versioning, authority, and freshness |
| Low citation precision | Wrong source attached to claim | Claim-evidence mapping and citation validation |
| Low citation recall | Grounded claim lacks visible citation | Citation generation and renderer |

Do not immediately tweak the prompt when you see low scores. First diagnose whether the fault lies in retrieval, data, context assembly, or generation.

## Monitoring Quality After Deployment

Fixed evaluation datasets help compare versions, while production data reveals real-world shifts. You can monitor:

- Relevance, completeness, factual correctness, and groundedness on evaluation samples.
- Rate of appropriate abstentions when evidence is missing.
- Rate of ungrounded or source-contradicted claims.
- Citation validity, citation support, and citation coverage.
- Rate of empty retrieval results or wrong-version retrieval.
- Latency, token usage, and cost per stage.
- Error distribution by intent, language, tenant, source type, and pipeline version.

Do not log full sensitive content from questions and `Document`s in metric labels. Use request IDs or trace IDs to link to access-controlled logs. When evaluating production traffic, respect privacy and data retention policies.

## Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Scoring only a single total | Cannot tell if the error is missing points, wrong facts, or missing sources | Report all four dimensions separately |
| Equating relevance with completeness | On-topic answers that omit key points still score high | Maintain a list of required aspects |
| Equating factual correctness with groundedness | True but unsourced claims are marked as grounded | Check separately against gold facts and context |
| Treating context as the sole source of truth | Outdated or wrong documents are treated as correct | Identify authoritative sources and versions |
| Evaluating only at the whole-answer level | One wrong claim is masked by many correct sentences | Split and score at the claim level |
| Using BLEU/ROUGE as the only metric | Ignores semantics and truthfulness | Combine rubrics, factual checks, and human review |
| Blindly trusting an LLM judge | Scores can be biased or unstable | Calibrate with human raters and control tests |
| Tuning prompts repeatedly on one test set | Overfitting to the benchmark | Keep a held-out test set and version the dataset |
| Failing to save actual context | Cannot verify whether claims were supported by sources | Log context snapshots and metadata per request |
| Checking only for citation presence | Citations may not actually support the claim | Evaluate citation support and attribution |

## Implementation Checklist

- [ ] Relevance, completeness, factual correctness, and groundedness have separate rubrics.
- [ ] Multi-part questions are decomposed into required aspects.
- [ ] Verifiable claims are extracted separately for evaluation.
- [ ] Gold facts and authoritative sources exist for critical facts.
- [ ] The actual context passed into the prompt is persisted.
- [ ] Supported, partially supported, contradicted, and not found are distinguished.
- [ ] Retrieval evaluation is separated from generation evaluation.
- [ ] Completeness metrics account for weights and critical constraints.
- [ ] Citation validity and citation support are verified separately.
- [ ] The LLM judge receives the exact inputs needed for each dimension.
- [ ] The judge is calibrated against human evaluation.
- [ ] Datasets and reference sources are versioned.
- [ ] Regression tests cover unanswerable and multi-condition questions.
- [ ] Results are broken down by intent, source, and pipeline version.
- [ ] Production evaluation data complies with access controls and privacy policies.

## Key Takeaways

A good RAG answer must simultaneously be on-topic, cover all necessary points, state accurate facts, and be backed by evidence. Relevance asks "did it answer what the user asked?"; completeness asks "did it cover enough?"; factual correctness asks "are the claims true per authoritative sources?"; groundedness asks "does the retrieved context support the claims?". Keeping these four scores separate surfaces failures that a single aggregate score cannot explain.

In Spring AI, you can use `RelevancyEvaluator` and `FactCheckingEvaluator` as part of your evaluation tests. Add custom checks for completeness, gold data, and citations; evaluate at both the claim level and the whole-answer level. Persist the actual context, version your evaluation dataset, and calibrate the LLM judge with human raters so every change in RAG can be compared and verified.

## References

- Spring AI Reference: Evaluation Testing — https://docs.spring.io/spring-ai/reference/api/testing.html
- Spring AI Reference: AI Concepts — https://docs.spring.io/spring-ai/reference/concepts.html
- Spring AI Reference: Retrieval Augmented Generation — https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference: LLM Response Evaluation with LLM-as-a-Judge — https://docs.spring.io/spring-ai/reference/guides/llm-as-judge.html
