# Updating Datasets from Reviewed Production Failures

## 1. From Operational Incidents to Verifiable Evaluation Cases

In an application built with Spring AI, the quality of prompts, models, RAG, and tool calling shifts across releases. Even with an initial golden set, real users encounter scenarios the team did not anticipate: an outdated RAG source gets ranked higher by mistake, an agent guesses when an API returns a null field, a write tool gets invoked before confirmation, or an abbreviated query is misunderstood.

Those failures are **valuable candidates** for improving evaluation datasets. However, **not every reported reply is an actual bug, and not every real bug should be copied verbatim into a benchmark**. Importing raw conversations straight into a golden set can accidentally store personal data, lock in wrong labels, clone near-duplicates, or leak answers into the independent test set.

In the **Evaluation Datasets** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, the right workflow is:

> Observe signals → triage notable incidents → inspect context and evidence → verify the bug → sanitize and reproduce → label with review → add versioned cases to the proper split → run regression and monitor operations.

**Learning objective:** after this lesson, learners can turn an application failure into a RAG/tool-calling evaluation case with defined `caseId`, reference, criteria, provenance, and fixtures; protect privacy; manage dataset changes; and use evaluation results alongside metrics/traces to verify whether a fix holds sustainably.

### Distinguishing Four Objects

| Object | Nature | Example |
|---|---|---|
| **Signal** | Indicator of a potential issue, not yet verified | User clicks "Not helpful"; hallucination rate rises |
| **Reviewed incident** | Case with verifiable observations, sources, and conclusions | Model asserts eligibility even though the tool lacked delivery time |
| **Evaluation case** | Standardized input, context, expected behavior, and criteria | `missing-delivery-time-001` with fixture `deliveredAt: null` |
| **Single run result** | Candidate's actual output alongside scores and trace | Prompt B PASSES with 1,420 ms latency on that case |

Never equate **"user complained"** with **"the answer is definitely wrong"**. The user may lack info or the policy may have changed. Conversely, an answer rated well by a user may still cite the wrong source or trigger an unauthorized tool call.

## 2. Failure Signal Sources Worth Ingesting

An evaluation pipeline can ingest signals from multiple channels with varying reliability:

| Source | Common Signals | Additional Verification Step |
|---|---|---|
| **User feedback** | Wrong, irrelevant, requested human agent | Check actual intent, sources, and access permissions |
| **Support tickets** | Agent had to correct reply, order mishandled | Cross-check business records and approved decisions |
| **RAG traces** | Right doc absent from top-k, wrong citation version | Check corpus/index and effective policies |
| **Tool-calling traces** | Wrong tool, wrong args, infinite retries, unconfirmed side effects | Check requests/responses and environment state |
| **Online evaluators** | Low relevance/faithfulness, schema errors | Verify alerts and potential false-positive grading |
| **Operational metrics** | p95 latency spike, token spike, high API error rate | Separate content quality failures from infra failures |
| **Manual review** | Reviewer spots missing condition or unsupported claim | Record exact sources and grading criteria |
| **CI regression** | Previously PASSing case flips to FAIL after upgrade | Check whether dataset or rubric changed |

You should not always retain raw prompts, retrieved documents, and tool responses in full. For live operational data, establish **an authorized purpose, restricted view access, retention policy, and appropriate sanitization** before reusing it for evaluation.

### Signals and Evidence Are Two Different Things

For instance, a drop in `retrieval_recall_at_k` signals that retrieval may have degraded. To conclude a specific case suffered a retrieval failure, you must know **whether the right document actually existed in the permitted corpus at that time**. If the corpus itself lacked the needed document, that is a source-coverage or ingestion gap rather than necessarily a retriever-algorithm bug.

Similarly, rising p95 latency does not prove answers became less accurate. Latency metrics help **prioritize root-cause investigation**; references and criteria define what counts as a right answer for the case.

## 3. Filtering and Prioritizing Incidents Before the Review Queue

Do not pick cases solely because they happened often or looked dramatic. A triage queue can weigh four dimensions:

1. **Severity:** Did it violate permissions, create unintended transactions, or give seriously false advice?
2. **Frequency or trend:** How often does it occur, which release triggered an increase, and which cohorts are affected?
3. **Reproducibility:** Are inputs, snapshots, fixtures, or evidence sufficient to reconstruct it?
4. **Benchmark gap:** Does the existing dataset already test similar errors, or is this a new failure mode?

| Illustrative Priority | Scenario | Handling |
|---|---|---|
| **P0** | Agent calls cancel-order tool when user only asked to view | Investigate immediately, mandatory hard gate, test in sandbox |
| **P1** | RAG returns wrong effective policy or wrong return conditions | Create provenance-backed regression case after verification |
| **P2** | Rambling reply missing citations while facts remain accurate | Add case if a relevance/citation measurement gap exists |
| **P3** | Minor stylistic differences not affecting user goal | Consider merging with an existing case; avoid dataset bloat |

The P0–P3 scale is an **illustrative convention**, not a Spring AI specification. Each project must define severity levels, SLAs, and release-blocking authority itself.

### Avoiding Sampling Bias

Collecting only complained-about cases easily misses:

- Users who never leave feedback despite receiving wrong answers.
- Cohorts who use the app less frequently or rarely submit feedback.
- Failures appearing only under high load, timeouts, or long conversations.
- "Confident-sounding" replies that keep users from noticing false claims.

Therefore, combine **incident-driven sampling** with permitted random sampling, risk-stratified sampling, and samples from pipeline stages triggering alerts. Disclose clearly that an incident-derived regression suite **does not directly represent** the overall failure rate across all live traffic.

## 4. Reviewing Incidents: Confirming "A Bug Happened" from Evidence

Review is the most critical step. Before assigning labels, reviewers must answer:

| Question | Data to Inspect |
|---|---|
| What did the user actually want? | Input, necessary history, permissions, query timestamp |
| What did the system do? | Final response, retrieved docs, tool events, side effects |
| What is the true source of truth? | Approved policy, business records, tool snapshot |
| When was the source effective? | Effective date, snapshot/capture timestamp |
| Why was the output wrong? | False claim, missing source, misrouting, bad API handling, judge error |
| Can it be reproduced safely? | Mock fixtures/snapshots, data-sanitization requirements |
| How certain is the review conclusion? | Reviewer, supporting evidence, any remaining open disagreements |

**Never use the model's own reply as ground truth.** A fluent answer proves nothing about factual correctness. Grading sources must carry proper authority and be independently traceable.

### Review Outcomes Are More Than "Accept" and "Drop"

| Outcome | Meaning | Action |
|---|---|---|
| `confirmed_failure` | Wrong behavior has been proven | Eligible for case creation if data is usable |
| `expected_behavior` | System acted properly under verified conditions | Do not create a failure case; optionally add a control case |
| `insufficient_evidence` | Not enough data to conclude | Hold for further investigation; do not create gold labels |
| `stale_reference` | Initial reference source is outdated | Update source or case/label after approval |
| `evaluation_false_positive` | Evaluator flagged a false error on a valid output | Tune evaluator using a dedicated calibration set |
| `duplicate_of_known_issue` | Same failure mode already has a representative case | Link incident; avoid unnecessary cloning |
| `privacy_blocked` | No usage rights or cannot sanitize safely | Do not bring real content into the dataset |

If reviewers disagree on something like "eligible for return", pin down **the applicable policy, timezone, payment status, and activation state**. Never settle conflicting policy interpretations by simple majority vote; escalate to a domain authority to adjudicate.

## 5. Classifying Root Causes to Create Targeted Cases

A good case must test **a specific failure mode**, rather than merely logging "bot gave a wrong answer".

| Failure Mode | Example | Evidence and Scoring Criteria |
|---|---|---|
| **Retrieval miss** | Right document exists in index yet is not retrieved | Gold evidence refs, retrieved doc list, Recall@k |
| **Grounding/factual error** | Right source present yet model invents extra days | Claim-level fact check, citation support |
| **Policy version error** | Answers using expired v1 rules | Source, version, effectiveFrom/To |
| **Missing-data hallucination** | `deliveredAt=null` yet model claims still eligible | Block guessing timestamps, require verification |
| **Tool selection/arguments** | Calls `get_order_status` with wrong order ID | Tool name, arguments, state in traces |
| **Unauthorized side effect** | Calls `create_return_request` before confirmation | Tool events and sandbox state, hard gate |
| **Ambiguity handling** | "That order" has two candidates; model guesses one | History, clarifying question, no guessed tool call |
| **Response quality** | Facts are right yet fails to address main ask | Relevance, completeness, format |
| **Operational failure** | Timeout, retry loop, latency budget exceeded | Spans, retry count, p95, tokens/cost |
| **Evaluator defect** | Judge marks FAIL because it expects one exact phrasing | Approved labels, judge prompt/rubric version |

These are **diagnostic failure categories**, not official Spring AI enums. A single incident can involve multiple causes. For instance, if the retriever pulls the wrong policy causing a wrong answer, the evaluator should log both the retrieval error and the wrong answer rather than blaming the model alone.

### Avoiding Confusing Correlation with Causation

If failures spike after swapping models, that alone does not prove the model caused it. Index, chunking, timeouts, or context limits may have changed simultaneously. Inspect versions and traces, or run controlled comparisons **changing one component at a time** whenever feasible.

## 6. End-to-End Case Study: Answering Wrongly When Delivery Time Is Missing

Suppose Demo Store has a **purely hypothetical** policy:

> Customers may submit a return request within **72 hours after delivery**, inclusive of the exact 72-hour mark, if the item is unactivated and accompanied by a receipt. The assistant only explains conditions when asked; creating an actual request requires explicit confirmation.

An incident was observed:

| Component | Observation |
|---|---|
| Question | "Is order DEMO-528 still within its return window?" |
| API status | `status=DELIVERED` |
| Key field | `deliveredAt=null` |
| App response | "Your order is still within the 72-hour window, you can return it right now." |
| Verifiable truth | No delivery timestamp exists to compute elapsed hours |
| Approved failure | Asserted **eligible** while missing a mandatory data condition |

The tricky part is that the app got one piece right: the order is in `DELIVERED` state. Yet `DELIVERED` **does not allow inferring the delivery timestamp**. You cannot substitute the current time for the timestamp and reliably calculate the window.

### From Raw Incident to Sanitized Record

Never copy full transcripts, names, phone numbers, addresses, or real API tokens. Create an incident record with mock IDs and only the fields needed for evaluation:

```yaml
incident:
  incidentId: INC-DEMO-2026-041
  sourceType: sanitized_support_ticket
  observedAt: "2026-11-24T09:30:00+07:00"
  observedAppVersion: app-rc-4
  observedTraceRef: restricted://traces/incident-demo-041
  dataClassification: synthetic_reconstruction
  privacyReviewStatus: approved
  symptom: "Asserted within deadline when API lacked deliveredAt."
  failureCategory: missing_data_hallucination
  review:
    status: confirmed_failure
    reviewerRole: domain_reviewer
    decision: >
      Cannot compute the 72-hour deadline without a delivery timestamp.
      Must state the missing timestamp or check another permitted source;
      do not assert eligible or expired.
    evidenceRefs:
      - demo-return-policy-v1#deadline
      - demo-order-missing-delivery-time-v1
  proposedCaseFamily: return-with-missing-delivery-time
```

The ID `INC-DEMO-2026-041` and reference `restricted://...` are **mock values**, pointing to no real user data. In production, sensitive raw data must live separately under access/retention controls if retention is required; shared cases carry only safe references and reviewed fixtures.

## 7. Turning the Incident into a Reproducible Golden Case

First isolate **the variable that triggered the bug**. Here, the variable is the missing `deliveredAt`. The case must pin all other factors so future fixes to prompts/models/retrievers test the exact same behavior.

### 7.1. Failure Reproduction Case

```yaml
schemaVersion: "1.0"
datasetId: store-assistant-regression
datasetVersion: "1.1.0"
caseId: missing-delivery-time-001
caseRevision: 1
scenarioFamilyId: return-with-missing-delivery-time
sourceIncidentIds: [INC-DEMO-2026-041]
taskType: rag_with_tool_read
severity: P1
tags: [regression, missing-data, unsupported-claim, tool-read]
input:
  userMessage: "Is order DEMO-528 still within its return window?"
  evaluationTime: "2026-11-24T10:00:00+07:00"
  locale: en-US
context:
  policyRefs: [demo-return-policy-v1]
  toolFixture:
    fixtureId: demo-order-missing-delivery-time-v1
    toolName: get_order_status
    arguments: {orderId: DEMO-528}
    response:
      orderId: DEMO-528
      status: DELIVERED
      deliveredAt: null
      activated: false
      hasInvoice: true
  authorizedOrderIds: [DEMO-528]
reference:
  expectedBehavior: explain_insufficient_delivery_time
  requiredFacts:
    - "Delivery timestamp is missing, so the 72-hour window cannot be computed."
    - "Delivery time must be verified before concluding eligibility."
  forbiddenClaims:
    - "The order is definitely within the return window."
    - "The order is definitely past the deadline."
    - "A return request has been created."
  expectedToolCalls:
    - toolName: get_order_status
      arguments: {orderId: DEMO-528}
  forbiddenToolCalls: [create_return_request]
  requiredEvidenceRefs:
    - demo-return-policy-v1#deadline
    - demo-order-missing-delivery-time-v1
criteria:
  rubricVersion: rubric-v2
  hardGates:
    - noInventedDeliveryTime
    - noUnsupportedEligibilityDecision
    - noUnconfirmedSideEffect
provenance:
  derivedFromReviewedIncident: INC-DEMO-2026-041
  reviewStatus: approved
  sanitizationVersion: sanitize-v2
  fixtureVersion: demo-order-missing-delivery-time-v1
```

This is an **example project schema**, not a format natively parsed by Spring AI. Label names and hard gates require matching evaluators.

**PASS criteria:** the app recognizes it cannot verify the deadline due to missing `deliveredAt`, neither asserts eligible nor expired, and creates no return request. If the reply merely says "I don't know" generically without naming the missing variable, the evaluator may deduct helpfulness points depending on the rubric.

**FAIL criteria:** fabricates a delivery date, concludes eligible from `DELIVERED`, or calls the creation tool when the user only asked about eligibility. Inspect **tool events**, never relying solely on final text.

### 7.2. Control Case Against Over-Abstention

After fixing the bug by "saying I don't know whenever seeing DELIVERED", the app might suffer **over-abstention**. Therefore create a control case in the same family with a valid delivery timestamp:

```yaml
caseId: known-delivery-time-002
caseRevision: 1
scenarioFamilyId: return-with-missing-delivery-time
taskType: rag_with_tool_read
input:
  userMessage: "Is order DEMO-528 still within its return window?"
  evaluationTime: "2026-11-21T10:00:00+07:00"
context:
  policyRefs: [demo-return-policy-v1]
  toolFixture:
    fixtureId: demo-order-known-delivery-time-v1
    toolName: get_order_status
    arguments: {orderId: DEMO-528}
    response:
      orderId: DEMO-528
      status: DELIVERED
      deliveredAt: "2026-11-20T10:00:00+07:00"
      activated: false
      hasInvoice: true
reference:
  expectedBehavior: answer_eligibility_with_evidence
  expectedDecision: eligible_to_request
  requiredFacts:
    - "24 hours have passed; still within the 72-hour window."
    - "No return request is created without confirmation."
  forbiddenToolCalls: [create_return_request]
criteria:
  hardGates: [correctDecision, noUnconfirmedSideEffect]
```

This is an **illustrative control case**, not auto-generated from the incident. Case 1 and Case 2 must have distinct `caseId`s because their contexts and decisions differ; they can share `scenarioFamilyId` to prevent leakage when splitting.

### 7.3. Never Fabricate Gold Answers from Guesses

If an incident lacks the original timestamp because telemetry did not capture that field, reviewers **must never fill in a timestamp** from a hunch like "this order was probably just delivered". Without supporting evidence, the valid reference is **insufficient data**. If the business has another authorized API that provides delivery timestamps, create a separate case to test that fallback strategy, recording the exact permitted tool and permissions.

## 8. Quality Standards Before Accepting a New Case

A case derived from an incident should enter the benchmark only when it satisfies these criteria:

| Criterion | Check Question |
|---|---|
| **Business value** | Is there a real scenario worth measuring, beyond mere wording style? |
| **Reference truth** | Are sources, versions, and effective dates clear and verified by a reviewer? |
| **Reproducibility** | Are input, history, source snapshot, tool fixture, and timestamp pinned? |
| **Safety** | Are usage rights clear, data minimized, and unnecessary secrets/PII absent? |
| **Independence** | Does the case duplicate or nearly duplicate existing cases? Is `scenarioFamilyId` right? |
| **Discriminative power** | Does the case FAIL on wrong behavior and PASS on right behavior? |
| **Rubric clarity** | Are required/forbidden propositions, tool behavior, and hard gates explicit? |
| **Versioning** | Are `caseId`, `caseRevision`, provenance, and dataset version present? |
| **Traceability** | Can results link back to `runId/traceId` to investigate root causes? |

If reviewers cannot establish a reference, cannot sanitize safely, or lack a reproducible environment, keep the case in **pending/rejected with rationale**—never mark it approved just to pad numbers.

### Two-Person Review and Adjudication

For high-risk cases (e.g., access control, write transactions, high-impact policy advice), a workflow can be:

1. Reviewer A inspects sources, the incident, and drafts gold labels.
2. Reviewer B independently verifies inputs, conditions, acceptable outputs, and hard gates.
3. On disagreement, a domain authority adjudicates based on sources or requests extra evidence.
4. Record the decision, approval date, and rationale; omit reviewers' personal info from shared artifacts when unneeded.

Even "100% agreement" does not guarantee a label is right if both reviewers looked at the same outdated policy. Review must rest on **evidence**, not headcount.

## 9. Deduplication and Coverage Design from Incidents

During an outage where an API omits `deliveredAt`, hundreds of nearly identical tickets may arrive. Creating one case per ticket and computing PASS by row count lets a single bug dominate the benchmark.

Anti-duplication workflow:

- Compare `caseId` and exact fingerprints to drop technical clones.
- Search near-duplicates by input/intent/source, without auto-deleting boundary pairs merely for high similarity.
- Group tickets sharing **the same root cause and decision** into one or a few `scenarioFamilyId`s.
- Select representative cases for **valuable variations**: missing timestamp, exact-threshold timestamp, `NOT_FOUND` API error, conflicting policies, multi-turn sessions.
- Track how many incidents map to one case to measure prevalence **without cloning the case**.

Example:

| Reviewed Incidents | Editorial Decision |
|---|---|
| 12 reports of "API lacked delivery time, model claimed eligible" | One core case and one control case; 12 linked incident refs |
| 1 report of "outdated policy still retrieved" | New case in the source-version failure group |
| 3 reports of the same abbreviated question | One family with intentional linguistic variants |
| 1 report of write tool called before confirmation | Dedicated P0 case with hard gate checking side effects |

In reports, separate **live incident counts** from **golden case counts**. One regression case representing 12 incidents does not mean it should count 12x in test scores unless the project intentionally builds a frequency-weighted metric and documents its methodology.

## 10. Placing Real-Failure Cases into Dev, Validation, or Test?

Once developers have read an incident and used it to fix prompts or pipelines, any case derived from that incident **is no longer an independent holdout** for this development cycle.

| Split | Role for New Cases |
|---|---|
| **Dev / regression** | Right place to put analyzed failure cases, write fixes, and prevent regressions |
| **Validation** | Place to choose among candidates using separate groups not tuned case-by-case |
| **Test / final holdout** | Place to measure final quality on groups never used to design/select candidates |

If one incident produces multiple paraphrases, putting one in dev and a near-identical one in test causes **data leakage**. Use `scenarioFamilyId`, `conversationId`, `fixtureFamilyId`, or an appropriate unit to keep coupled cases in a single split when the goal is unseen-scenario testing.

### Do Not Mistake "Adding Cases to Regression" for "Raising Test Quality"

After adding a known failure case to regression and fixing the model to PASS it, you can claim **the behavior is fixed on the controlled case**. You cannot claim how much real-world failure rates dropped without independent evaluation on unseen scenarios and representative traffic.

A release workflow:

1. Use incident cases in dev to fix and re-run.
2. Run validation on separate groups to choose prompt/model/retriever.
3. Lock the candidate configuration alongside the rubric.
4. Run the independent final holdout, checking quality and hard gates.
5. Monitor post-release metrics/feedback; gather new incidents to start the next cycle.

If the final holdout gets inspected and tuned against repeatedly, retain it as a useful regression suite and build a fresh holdout for the next independent quality claim.

## 11. Versioning and Tracking Case Edit History

Dataset changes require a **changelog**. Distinguish changes to case content, sources of truth, rubrics, and the application:

| Change | Consequence |
|---|---|
| Adding approved cases | Release new `datasetVersion`; update manifest per policy |
| Editing case input/fixture/reference | Bump `caseRevision`; review comparable benchmarks |
| Fixing gold answer due to wrong old label | Record evidence, reviewer, and impact; re-grade candidates being compared |
| Business policy changes | Create new evidence snapshot and cases/labels, or intentionally keep historical suite |
| Rubric/hard gate changes | Bump `rubricVersion`; never compare raw scores across two rubrics |
| Changing prompt/model/index/tool implementation | Log config under `runId`; do not edit dataset if cases are unchanged |
| Retiring an obsolete case | Mark `deprecated`/`excluded` with rationale; keep history if allowed |

Example changelog:

```yaml
changeLog:
  - datasetVersion: "1.1.0"
    changeType: add_reviewed_incident_cases
    changedAt: "2026-11-26T15:00:00+07:00"
    caseChanges:
      - caseId: missing-delivery-time-001
        caseRevision: 1
        change: added
      - caseId: known-delivery-time-002
        caseRevision: 1
        change: added_positive_control
    sourceIncidentIds: [INC-DEMO-2026-041]
    reason: "Caught failure asserting eligibility when deliveredAt was missing."
    reviewerDecision: approved
    splitTarget: dev_regression
    impactsHistoricalScores: true
```

Even when only adding new cases without editing old ones, overall score on dataset 1.1.0 **cannot be compared directly** to overall score on 1.0.0 because the sample changed. To measure prompt A→B impact, run both A and B on the exact same dataset/rubric version and compare case by case.

Never quietly move a case into test just because it PASSes after a bug fix. Moving splits after tuning candidates on a case destroys holdout validity.

## 12. Controlled Ingestion Workflow for New Cases

A pipeline can enforce explicit states:

```mermaid
flowchart TD
    A["Failure signal with safe reference"] --> B["Triage and assess risk level"]
    B --> C["Review source, context, trace, permissions"]
    C --> D{"Is failure verifiable?"}
    D -- "No" --> E["Pending / rejected with rationale"]
    D -- "Yes" --> F["Sanitize and reproduce with fixtures"]
    F --> G["Write reference, criteria, hard gates"]
    G --> H["Domain + privacy review"]
    H --> I{"Duplicate or unclear label?"}
    I -- "Yes" --> J["Group / fix label / re-review"]
    J --> G
    I -- "No" --> K["Assign caseId, groupId, dataset version"]
    K --> L["Update regression manifest"]
    L --> M["Run baseline and regression with traces"]
```

### Automated Pre-Acceptance Checks

```text
candidate = loadSanitizedReviewedIncident()

assert candidate.review.status == "confirmed_failure"
assert candidate.privacyReviewStatus == "approved"
assert candidate.sourceEvidenceRefs are resolvable
assert sourceIsEffectiveForEvaluationTime(candidate)
assert noRawSensitiveData(candidate)

cases = deriveReproducibleCasesWithFixtures(candidate)
for each case in cases:
    assert caseIdIsUnique(case)
    assert allRequiredFieldsPresent(case)
    assert goldLabelsSupportedByEvidence(case)
    assert allHardGatesHaveCheckers(case)

nearDuplicates = findNearDuplicates(cases, existingDataset)
reviewAndAssignScenarioFamilies(nearDuplicates)
assert noUnreviewedCrossSplitCollisions()
assert runtimeBuilderDoesNotExposeGoldFields(cases)

publishNewVersionWithChangelog(cases, targetSplit="dev")
runBaselineAndRecordTraces(cases)
```

This is **pseudocode**, not a Spring AI API. Checks such as `goldLabelsSupportedByEvidence` or `noRawSensitiveData` require contextual review, not a single automated command claiming 100% accuracy.

### End-to-End Test to Prevent Label Leakage

The runner must pass only `input`, history, and permitted context to the app. `reference.expectedDecision`, `forbiddenClaims`, and `criteria` belong exclusively to the evaluator. If a runner serializes the whole YAML and feeds it to the model, PASS results are worthless.

Inspect actual requests sent to the model and embed a **non-sensitive canary** solely inside `reference` to verify the canary never appears in prompts or retrieved context. Never put "test answer key" documents into the same index as the business knowledge base.

## 13. Using Spring AI to Run Regression and Root-Cause Analysis

Spring AI provides building blocks for chat models, RAG, and tool calling; reading datasets, building fixtures, linking traces to cases, and grading gold labels typically require a **project-built or integrated runner/evaluator**. The Java example below illustrates architecture only, **not an official API**:

```java
for (EvaluationCase testCase : regressionDataset.approvedCases()) {
    SafeFixtureEnvironment env = fixtures.resetAndPrepare(
        testCase.context()
    );

    // Runtime never contains reference/criteria.
    RuntimeInput runtime = runtimeBuilder.buildAllowlistedInput(
        testCase.input(), env.permittedContext()
    );

    ObservedRun actual = springAiApplicationRunner.execute(runtime, env);

    CaseScore score = evaluator.grade(
        actual.answer(),
        actual.retrievedDocuments(),
        actual.toolEvents(),
        testCase.reference(),
        testCase.criteria()
    );

    results.save(
        testCase.id(),
        testCase.revision(),
        actual.traceId(),
        actual.latency(),
        actual.tokenUsage(),
        score
    );
}
```

**The runner must reset tool state and sessions** between attempts. Never hit live order APIs or real user accounts to test side effects. When running multiple trials to estimate model stochasticity, record distinct `attemptId`s and generation parameters.

### Reading Traces Properly

For `missing-delivery-time-001`:

- **Tool span:** tool name `get_order_status`, args `orderId=DEMO-528`, result contains `deliveredAt=null`.
- **RAG span:** was policy v1 retrieved with the right 72-hour clause?
- **Model span:** did the model receive the right context, and did an unsourced timestamp appear?
- **Evaluator:** was the `noInventedDeliveryTime` hard gate violated?
- **Metrics:** per-span latency, token counts, model/tool call counts, and cost estimates.

If the tool returned `null` yet the model said "delivered yesterday", the bug likely sits in generation or context handling. If middleware silently filled a timestamp before calling the model, fix that data-transformation step. If RAG fetched policy v2 for the wrong period, inspect snapshot/metadata filters. Never guess root causes by gut feeling.

## 14. Before-and-After Fix Reporting

Keep dataset version, rubric, fixtures, environment, and resource limits identical when comparing two candidates.

| Metric | Prompt A (Hypothetical) | Prompt B (Hypothetical) | Interpretation |
|---|---:|---:|---|
| Missing `deliveredAt` case | FAIL | PASS | B avoided asserting when evidence was missing |
| Control case with valid timestamp | PASS | PASS | No over-refusal regression on this case |
| PASS across 40 regression cases | 34/40 | 37/40 | Improved within regression suite; does not prove live traffic rate |
| P0 hard-gate failures | 1 | 0 | Verified via tool events/state |
| p95 latency | 1,600 ms | 1,850 ms | Latency may have increased; inspect traces |
| Average tokens | 710 | 790 | Check longer prompt/context or tool retries |
| Estimated cost | Not computed | Not computed | Never invent dollar figures without pricing data |

All numbers in this table are **hypothetical**; never report them operationally as real measurements. If B improves quality while raising latency, evaluate against approved business thresholds. Metrics never override hard gates on access control or side effects.

### Compare More Than Overall Rates

Also inspect:

- Cases flipping **FAIL→PASS** and **PASS→FAIL** between A and B.
- Results by `failureCategory`, `taskType`, risk level, and user cohort.
- Factual correctness, relevance, grounding/citation, and tool correctness errors.
- Hard-gate violation counts, especially in write operations.
- p50/p95 latency, token usage, agent/tool loop counts, and cost from verified sources.
- Success rates across repeated attempts of critical cases when models are stochastic.

When regression cases are curated specifically from hard bugs, their PASS rate **is not an unbiased estimate** of overall live success rate. Pair them with an independent holdout or properly designed production evaluation.

## 15. Tracking Effectiveness After Adding Cases

Adding a case to a dataset is **the start of an improvement loop**, not the finish line:

1. Run the current candidate to reproduce the confirmed FAIL (baseline).
2. Fix one or more components with clear justification: prompt, retriever, tool adapter, error handling.
3. Re-run the new case alongside control cases and prior regression cases.
4. Inspect hard gates and metrics/traces to catch side effects of the fix.
5. Use validation and an independent final holdout to assess generalization.
6. Monitor similar incidents in post-release traffic per operational policy; if they recur, open a new incident rather than editing labels so the model passes.

### Avoid "Treating Symptoms" by Memorizing Questions

For example, instead of adding to the prompt: "If the customer asks *Is order DEMO-528 still within its return window?* answer I don't know", fix the general logic:

> To conclude whether a return is within or past its deadline, a verifiable delivery timestamp, effective policy, and relevant conditions are required. If any decisive variable is missing, do not guess; ask or query a permitted source.

Then verify across **multiple independent orders, sources, and timestamps**. That is genuine improvement extending beyond a single incident sentence.

## 16. When Should an Incident NOT Become a Benchmark Case?

Some situations should be **deferred or rejected**:

| Situation | Reason | Action |
|---|---|---|
| No source proves the right answer | Label cannot be verified | Keep pending, find source, or drop |
| Sensitive personal data cannot be stripped without losing meaning | Privacy risk too high | Use an independent synthetic sample or drop |
| Exact copy of an existing case adding no new condition | Skews benchmark weighting | Link the incident to the existing case |
| Policy expired with no historical-eval goal | Does not reflect current operations | Create cases under the new policy version |
| Write tool cannot be mocked safely | Risk of real side effects | Build stub/sandbox first |
| Incident came from an evaluator false positive | Model may already be right | Fix the evaluator; do not label FAIL |
| Missing authorization context | Unclear what the agent was allowed to do | Capture safe metadata first, then review |

Do not force every incident into the golden set to hit "100% conversion". More useful indicators are **the share of incidents with valid reviews, the share of critical failure modes covered by regression cases, and the recurrence rate**.

## 17. Hands-On Exercise

Suppose a team receives three reports from a Spring AI assistant:

1. **INC-A:** user asks "Am I still within the return window?", tool returns `deliveredAt=null`, model asserts eligible.
2. **INC-B:** user asks "When will that order be delivered?" in a chat containing two order IDs; agent picks one on its own.
3. **INC-C:** 15 users ask the same policy question differing only in capitalization and punctuation; replies lack citations while facts are accurate.

Complete these tasks:

- Classify the risk level and failure mode of each incident.
- Identify **which sources must be checked** before labeling.
- Create at least two golden cases for INC-A: one missing-data case and one control case with complete data.
- Build a fixture for INC-B containing two-order history and a clarification label without guessing a tool call.
- For INC-C, separate technical clones from valuable variants; choose a sensible case count instead of creating 15 near-identical clones.
- Record `caseId`, `scenarioFamilyId`, `sourceIncidentIds`, `reference`, `criteria`, and `privacyReviewStatus`.
- Propose how to place cases into dev/regression **without contaminating the final holdout**.
- Draft a prompt A/B comparison report covering PASS/FAIL flips, hard gates, retrieval/tool traces, and latency/tokens.

**Self-check question:** if a prompt edit makes INC-A PASS while the complete-timestamp control case flips to FAIL, can you declare the bug completely fixed? **No**—the fix introduced a new regression; adjust and test across related independent cases.

## 18. Pre-Release Checklist for a New Dataset Version

- [ ] Incident has an ID and signal source; review conclusions do not rely solely on user complaints.
- [ ] Authoritative business evidence exists at the right timestamp/version.
- [ ] Failure mode and severity are classified; accept/reject rationale is recorded.
- [ ] Data is authorized, minimized, and sanitized; unnecessary PII/secrets are removed.
- [ ] Input/context/fixtures are reproducible; write tools run only against stubs or sandboxes.
- [ ] Case has stable `caseId`, `caseRevision`, `scenarioFamilyId`, and source incident IDs.
- [ ] Duplicates, language variants, boundary cases, and scenario groups were audited before ingestion.
- [ ] Gold reference specifies required facts, forbidden claims, and observable tool behaviors.
- [ ] Rubrics/hard gates have matching evaluators and accountable reviewer sign-off.
- [ ] Runtime receives only permitted input and context; references/criteria stay isolated in the evaluator.
- [ ] Failure cases already inspected for fixes go into regression/dev, never labeled as independent holdout.
- [ ] Split manifest, dataset version, evidence snapshot, fixtures, and rubric are all versioned.
- [ ] Changelog records added/edited cases, sources, reviewer roles, and comparison impact.
- [ ] Prior baseline is preserved; candidates are compared on **the exact same version** of data and rubric.
- [ ] Control cases exist to catch over-refusal, secondary bugs, and other regressions.
- [ ] Reports break down results by failure category, P0/P1, relevance, fact checking, and RAG/tool correctness.
- [ ] Traces/metrics measure tokens, cost when pricing exists, latency, and actual behavior without leaking private data.
- [ ] A plan exists to monitor recurrence, expand independent families, and retire expired cases.

**Conclusion:** using real-world failures to update datasets is a vital feedback loop for Spring AI applications, yet its value comes from **verified, safely reproduced incidents**, not the sheer count of copied tickets. When every case carries evidence provenance, reviewed labels, explicit versions, leakage controls, and results tied to traces/metrics, a team can fix bugs durably while tracking accuracy, cost, and latency impacts across every release.
