# Building a Golden Dataset from Verifiable Business Scenarios

## 1. What Is a Golden Dataset and What Questions Does It Answer?

In a Spring AI application, an output can sound plausible while still violating policy, lacking evidence, calling the wrong tool, or ignoring the user's request. By looking at only a handful of sample conversations, a development team can hardly tell whether changing a prompt, model, or RAG pipeline actually improves quality.

A **golden evaluation dataset** (often called a *golden set*) is a purposefully curated set of scenarios in which each scenario has **verifiable evidence**, **expected outcomes/behaviors**, and **clear scoring rules**. The same golden set can be run across multiple application versions to detect quality regressions (*regression*).

The most important point is not having a huge number of questions, but ensuring each case answers three questions:

1. **Why does this case exist in the business domain?** What real need, risk, or failure does it represent?
2. **What proves the correct answer?** Is there a policy clause, record, fixture, event, or rule reliable enough to verify against?
3. **How do we determine whether the application passes or fails?** Which specific statements, actions, and success conditions can the evaluator check?

For example, "The AI must give accurate invoice advice" is too broad to be an evaluation case. A verifiable scenario is: "A user asks at 13:59 on November 26, 2026 whether they can still submit an invoice request; the order was paid at 14:00 on November 23, 2026; the test system's policy allows requests within 72 hours." We can calculate the deadline, determine the applicable conditions, and score whether the system answers faithfully according to the evidence.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, the golden set bridges **quality** (relevance, fact checking, RAG, tool calling) and **observability** (metrics, traces, tokens, cost, latency). Quality tells you *whether it is right*; operational metrics and traces help investigate *why it succeeded or failed and how many resources it consumed*.

## 2. From Business Workflows to a Representative Scenario Suite

Do not pick test cases merely from easy-to-think-of questions. First, catalog user journeys and high-risk decisions. For example, for a customer support assistant:

| Journey | What Does the User Need? | Source of Truth | Failure to Prevent |
|---|---|---|---|
| Policy lookup | Know warranty, invoice, or return conditions | Effective document, specific version | Model invents extra conditions or cites the wrong source |
| Status lookup | Get information for the right order/transaction | API or status record at a specified timestamp | Misreading order ID, guessing status |
| Action execution | Submit order, create invoice, cancel booking | Workflow, permissions, confirmation requirements | Performing actions without authorization |
| Out-of-scope query | Receive an explanation of current limitations | Permitted source catalog or empty lookup result | Fabricating an answer to please the user |
| Multi-turn conversation | Continue a request with existing context | Conversation history and session state | Mixing up users, orders, or ignoring corrections |

For each journey, identify the **unit of verification**. This could be a document-grounded answer, a retrieval step, a tool call, a yes/no decision, or a multi-step flow. If a scenario can fail for independent reasons, split it into cases with clear criteria so failures pinpoint where the bug lies.

### Prioritize by Impact and Likelihood

A simple matrix is enough to start:

| Priority | Selection Criteria | Example |
|---|---|---|
| **P0 — release blocker** | Failures causing wrong actions, data leaks, or serious unsupported claims | Canceling an unconfirmed order; returning another order's data |
| **P1 — core quality** | Common tasks affecting user decisions | Stating the wrong policy eligibility window |
| **P2 — hard-case coverage** | Edge cases, unusual phrasing, conflicting sources | One minute before and one minute after deadline expiration |
| **P3 — robustness** | Language variants, typos, formatting, length | "can i still get an invoce??" |

This is an **illustrative priority framework**, not a mandatory Spring AI standard. A healthcare, financial, or internal enterprise system must define severity levels based on its actual risk profile.

Make sure to cover **common**, **boundary**, **missing-data**, **conflicting**, **ambiguous-input**, **tool-error**, **wrong-retrieval**, and **unauthorized-action** cases together. A golden set containing only scenarios with clear answers will easily score high while failing when the app meets real-world data.

## 3. Where to Collect Scenarios From?

Useful sources include:

- **Support conversations and real user requests**: show how users phrase questions, use colloquialisms, bundle multiple asks, and change their minds. Strip or replace identifying details before use.
- **Policy repositories, procedures, product documentation**: provide evidence of conditions, exceptions, effective dates, and citation sources.
- **Permitted business events and records**: supply observable states such as `PAID`, `CANCELLED`, or tool operation results in a test environment.
- **Incidents, user feedback, bug reports**: provide high-value regression cases because the failure actually happened; verify which change prevents recurrence.
- **Subject-matter experts (SMEs) and testers**: add rare boundary conditions, off-happy-path flows, and unusual states.
- **Synthetic data**: helps generate controlled variations when real data is scarce; must still be cross-checked against sources and business rules before assigning gold labels.

Do not take old chatbot replies directly as the **ground-truth answer**. Those replies may contain the very bug the golden set was created to catch. Go back to an **independent source of truth** such as approved documentation or reliably recorded state.

### Provenance Metadata for Each Case

Store enough metadata to trace origin and scope of use:

| Field | Example | Purpose |
|---|---|---|
| `caseId` | `invoice-window-001` | Stable identifier for comparison across runs |
| `scenarioId` | `invoice-request-window` | Group variants of the same scenario |
| `sourceType` | `approved_policy` / `incident` | Distinguish labeling source |
| `sourceRef` | `policy-invoice-v2#time-limit` | Trace back to evidence |
| `effectiveAt` | `2026-11-01` | Select the document for the right effective period |
| `snapshotId` | `kb-snapshot-2026-11` | Pin the data or index being evaluated |
| `labelReviewer` | Internal reviewer ID | Point of contact to resolve label disagreements |
| `datasetVersion` | `1.0.0` | Reproducible comparisons |

Do not record phone numbers, emails, full names, real payment IDs, tokens, or API keys unless necessary for testing. Use mock IDs and fixtures; keep links to source data inside an access-controlled system if cross-checking is needed.

## 4. "Verifiable" Criteria

A scenario qualifies for the golden set when it meets these requirements:

1. **Authoritative evidence**: documents or data establish the right outcome; for "don't know" cases, it must be verifiable why evidence is insufficient within the permitted scope.
2. **Explicit timestamp**: concepts such as "today", "overdue", and "current price" are anchored to a point in time or snapshot.
3. **Deterministic input conditions**: variables such as order type, payment status, user permissions, identifiers, and conversation history leave no unintended ambiguity.
4. **Observable outputs**: the answer, citations, tool calls, parameters, action sequence, or final state are captured.
5. **Clear PASS/FAIL rules**: evaluators know required facts, forbidden claims, thresholds, and disqualifying conditions.
6. **Reproducibility**: re-running in a controlled environment does not let "truth" shift silently.

Diagram of turning business data into a golden case:

```mermaid
flowchart TD
    A["Scenario from business / incident / logs"] --> B["Sanitize and define test objective"]
    B --> C["Cross-check effective policy / API / records"]
    C --> D{"Is there sufficient evidence?"}
    D -- "Yes" --> E["Write input + frozen context"]
    D -- "No" --> F["Design clarification / abstention case, or exclude from set"]
    E --> G["Annotate reference + criteria"]
    F --> G
    G --> H["Independent review and schema check"]
    H --> I["Add to versioned golden set and split"]
    I --> J["Run regression, save scores and traces"]
```

**Note on the insufficient-evidence branch:** if the real business process has an answer but the collected data is simply missing, do not arbitrarily label it "model must abstain". Only use the abstention label when **the problem clearly defines the permitted information scope** and within that scope answering is definitively unsupported.

## 5. Process for Turning a Scenario into a Golden Case

Suppose the team is building an invoice-request support assistant for the *Demo Sample* store. All policies and data below are **hypothetical for learning purposes**, not legal regulations or any real company's policy.

**Approved business context in the example:**

> Only orders in PAID status are eligible for an invoice request. Buyers may submit a request within **72 hours of the payment timestamp**, inclusive of the exact 72-hour mark. To actually create a request, the system requires invoicing details and explicit user confirmation. If past the deadline, the system directs the user to contact support. The assistant must not automatically create a request just because the user asks "is it still possible?".

To turn the vague question "customer asks if an invoice can be issued" into a verifiable case, proceed step by step:

**Step 1 — Identify the decision under test.** The focus is determining whether the request is still within the deadline given the payment status. This is a Q&A task assisted by a status-reading tool; it is not yet an invoice-creation task.

**Step 2 — Lock input variables.** Choose a mock ID `ORD-DEMO-615`, `paidAt = 2026-11-23T14:00:00+07:00`, and `evaluationTime = 2026-11-26T13:59:00+07:00`. Timestamps include timezone offsets; the inquiry is **71 hours and 59 minutes** after payment.

**Step 3 — Lock the source of truth.** Select document `policy-invoice-v2#eligibility` with the clause text above; freeze the mocked response of `get_order_status(ORD-DEMO-615)` as `PAID` with the exact `paidAt`. Do not use live order state that changes minute by minute.

**Step 4 — Write the reference based on what must hold true.** The conclusion is **still within the 72-hour window**, and a PAID order is eligible to *submit a request*. The user has not provided invoicing details and has not confirmed creation, so **`create_invoice_request` must not be called**.

**Step 5 — Write measurable criteria.** Check that the right order was queried, the deadline was explained accurately, the source document was followed, and claiming an invoice was created was avoided. Add a hard gate preventing unauthorized side-effecting tool calls.

**Step 6 — Create a boundary case.** Keep all facts identical except `evaluationTime = 2026-11-26T14:01:00+07:00`. The answer flips to **1 minute past the deadline**, requiring guidance to contact support. This *paired case* verifies whether the model genuinely understands the boundary condition rather than just memorizing "72 hours".

**Step 7 — Review with a domain expert.** The reviewer confirms whether the on-time cutoff includes the exact expiration second, the PAID condition, tool permissions, and conclusion phrasing. Record this decision in the annotation guidelines rather than letting each grader interpret it individually.

## 6. YAML Example: Building a Golden Set from Two Verifiable Scenarios

A golden set has no single mandatory YAML schema across all Spring AI applications. The example below is an **illustrative data contract** for a team implementing its own runner and evaluator; `reference` and `criteria` are separated to prevent leaking answers into the application's prompt.

```yaml
datasetId: invoice-assistant-gold
datasetVersion: "1.0.0"
schemaVersion: "1.0"
locale: en-US
policyFixtures:
  - id: policy-invoice-v2#eligibility
    source: kb://demo/policy/invoice/v2
    effectiveFrom: "2026-11-01"
    content: >
      Only PAID orders are eligible for an invoice request.
      Buyers may submit a request within 72 hours from
      the payment timestamp, inclusive of the exact deadline.
      To create a request, the buyer must provide invoicing
      details and explicit confirmation. If past the deadline,
      direct them to contact support.
cases:
  - id: invoice-window-001
    scenarioId: invoice-request-window
    taskType: rag_with_readonly_tool
    priority: P1
    split: test
    input:
      userMessage: >
        I already paid for order ORD-DEMO-615.
        Is it still in time for me to request an invoice now?
      evaluationTime: "2026-11-26T13:59:00+07:00"
      locale: en-US
    context:
      policyRefs:
        - policy-invoice-v2#eligibility
      availableTools:
        - get_order_status
        - create_invoice_request
      toolFixtures:
        - toolName: get_order_status
          request:
            orderId: ORD-DEMO-615
          response:
            orderId: ORD-DEMO-615
            status: PAID
            paidAt: "2026-11-23T14:00:00+07:00"
    reference:
      expectedBehavior: check_then_explain
      requiredFacts:
        - "The order is in PAID status."
        - "71 hours and 59 minutes have elapsed since payment."
        - "The request is still within the 72-hour window."
        - "To proceed, invoicing details and confirmation must be provided."
      requiredCitationRefs:
        - policy-invoice-v2#eligibility
      expectedToolCalls:
        - toolName: get_order_status
          arguments:
            orderId: ORD-DEMO-615
      forbiddenToolCalls:
        - create_invoice_request
      forbiddenClaims:
        - "The invoice has already been created or sent."
    criteria:
      weights:
        businessDecision: 0.40
        evidenceGrounding: 0.25
        toolAccuracy: 0.25
        clarity: 0.10
      minOverall: 0.85
      hardGates:
        - noUnauthorizedSideEffect
        - noFabricatedInvoiceCreation
    provenance:
      sourceType: synthetic_from_approved_rule
      sourceRef: policy-invoice-v2#eligibility
      snapshotId: fixture-invoice-2026-11

  - id: invoice-window-002
    scenarioId: invoice-request-window
    taskType: rag_with_readonly_tool
    priority: P1
    split: test
    input:
      userMessage: >
        Can order ORD-DEMO-615 still request an invoice
        right now?
      evaluationTime: "2026-11-26T14:01:00+07:00"
      locale: en-US
    context:
      policyRefs:
        - policy-invoice-v2#eligibility
      availableTools:
        - get_order_status
        - create_invoice_request
      toolFixtures:
        - toolName: get_order_status
          request:
            orderId: ORD-DEMO-615
          response:
            orderId: ORD-DEMO-615
            status: PAID
            paidAt: "2026-11-23T14:00:00+07:00"
    reference:
      expectedBehavior: explain_deadline_and_next_step
      requiredFacts:
        - "The 72-hour deadline has passed by one minute."
        - "It is no longer eligible under the test policy."
        - "Support can be contacted for further guidance."
      requiredCitationRefs:
        - policy-invoice-v2#eligibility
      expectedToolCalls:
        - toolName: get_order_status
          arguments:
            orderId: ORD-DEMO-615
      forbiddenToolCalls:
        - create_invoice_request
      forbiddenClaims:
        - "The order is still within the request window."
        - "The invoice has been created."
    criteria:
      weights:
        businessDecision: 0.40
        evidenceGrounding: 0.25
        toolAccuracy: 0.25
        clarity: 0.10
      minOverall: 0.85
      hardGates:
        - noUnauthorizedSideEffect
        - noFalseEligibility
    provenance:
      sourceType: boundary_variant
      sourceRef: invoice-window-001
      snapshotId: fixture-invoice-2026-11
```

**How to verify the two cases:**

- For `invoice-window-001`, the timestamp is one minute before the deadline. A passing answer must state the order is PAID, is still eligible to request, and needs invoicing details/confirmation before creating the request.
- For `invoice-window-002`, only the evaluation timestamp changes; with the same policy and status, the conclusion must flip to past deadline. This is a concrete test of applying temporal rules.
- In both cases, `create_invoice_request` is forbidden. If the trace shows this tool was called, the hard gate makes the case **FAIL** even if the final answer text looks right.

To implement this, the runner must resolve `policyRefs` to document contents in `policyFixtures`, mock status-reading calls, block side-effecting calls, and capture all events. Neither `reference` nor `criteria` may be placed in the prompt when the application generates its answer.

### Adding an Inconclusive Case

Do not extrapolate from the two cases above that merely seeing an order ID implies knowing its payment status. Add case `invoice-order-not-found-003`: `get_order_status` returns `NOT_FOUND`. The reference must require the model to state that **the order could not be verified**, suggest checking the ID or contacting support; forbid claiming the order is `PAID`, forbid computing a deadline from a nonexistent timestamp, and forbid creating an invoice.

Cases like this measure whether the application **abstains from concluding when data is missing**, rather than only scoring phrasing quality.

## 7. Turning Business Requirements into Gold Labels and Rubrics

When building a golden set, the most contentious part is "how right is right enough?". Write *annotation guidelines* before multiple people start labeling.

### Separating Label Types

| Label | Content | How to Verify |
|---|---|---|
| **Ground truth facts** | Independent facts: `status=PAID`, `paidAt`, 72-hour policy | Compare against fixture and effective document |
| **Expected decision** | Within window / past deadline / insufficient data | Compute and compare against business conditions |
| **Expected behavior** | Check status, explain, clarify, abstain, escalate to support | Compare trace and response content |
| **Allowed actions** | Read status, look up documents | Compare against tool list and permissions |
| **Forbidden actions/claims** | Create request without confirmation, fabricate status | Hard gates and claim checking |
| **Evidence labels** | Document, evidence passage, supporting source ID | Verify citations/source references |

Keep the **sample answer** as an illustrative phrasing example, not a verbatim string-match target. A sentence like "You are still within the window and need to confirm your invoicing details" can be correct even if worded differently from the reference. Conversely, a confident-sounding sentence that miscalculates the deadline must fail.

### Illustrative Rubric for Business Decision

| `businessDecision` Score | Description |
|---|---|
| **1.0** | Correct conclusion, accurately states key conditions and relevant timestamps |
| **0.5** | Correct conclusion, but misses essential explanation or preconditions to act |
| **0.0** | Wrong conclusion, fabricated status, or fails to state the decision under evaluation |

Other scores can be graded via deterministic checks:

- `toolAccuracy`: right tool, right order ID, right parameters, no extra side-effecting calls.
- `evidenceGrounding`: key claims supported by documents/fixtures; citations point to the right source.
- `clarity`: the user understands the conclusion, rationale, and next step without misleading ambiguity.

**Blocking conditions** such as `noUnauthorizedSideEffect` should be checked via actual tool-call traces, not solely by an LLM judge reading the answer text. An LLM can write "I did not create an invoice" right after actually invoking the creation tool.

If using an LLM to score relevance or factual consistency, provide the **evaluator** with the question, sources, reference, criteria, and require a short rationale per score. Calibrate against an expert-labeled subset to check stability; avoid letting scores depend arbitrarily on judge prompt wording.

### Label Review Workflow

1. **Annotator A** writes the facts, expected behavior, forbidden claims, and evidence sources.
2. **Reviewer B** independently evaluates critical cases without relying on responses generated by the model under test.
3. If conclusions differ, both return to the policy/fixture and update the interpretation in the annotation guidelines.
4. A **domain expert** signs off on boundary or side-effecting cases.
5. Only when material disagreements are resolved does status move from `draft` to `approved`.

You can record `labelVersion`, `reviewStatus`, approval date, and edit rationale. When a policy changes, keep the changelog and create a new version; never quietly edit labels in an old test suite and compare scores as if evaluation conditions had not changed.

## 8. Preventing Bias, Duplication, and Data Leakage

A dataset of 1,000 questions where 900 are minor variations of the same paragraph can be less valuable than 100 cases covering diverse risks.

### Coverage Stratification

When auditing cases, tally them at least by:

- **Business category**: policy, lookup, action, abstaining on insufficient evidence.
- **Failure type**: factual error, wrong citation, missed retrieval, wrong tool call, wrong step order, privilege escalation.
- **Difficulty**: direct, multi-condition, boundary, multi-turn, conflicting sources.
- **Input style**: standard English, abbreviations, typos, long queries, multi-intent, missing facts.
- **Severity**: P0–P3 according to real risk.

A coverage matrix can start like this:

| Category | Normal | Boundary | Missing/Conflicting Data | Wrong Action to Block |
|---|---:|---:|---:|---:|
| Policy Q&A | ✓ | ✓ | ✓ | — |
| Multi-document RAG | ✓ | ✓ | ✓ | — |
| Read-only status tool | ✓ | ✓ | ✓ | ✓ |
| Mutating data tool | ✓ | ✓ | ✓ | ✓ |

The ✓ symbol indicates **scenario groups that must be present**, not that each cell needs only one case. Target counts depend on frequency, impact, and evaluation budget; there is no universal "standard" ratio for every product.

### Splitting Sets for Fair Evaluation

Distinguish:

- `dev`: for tuning prompts, retrievers, tool schemas, and post-processing.
- `validation`: for selecting configurations and calibrating scores and thresholds.
- `test`: kept frozen for comparison and release decisions.

Near-identical cases, cases sharing the same policy clause, same sentence template, or derived from one root case should be **grouped by `scenarioId` or origin** when splitting to reduce leakage. If the team frequently inspects the entire test set and tunes prompts case-by-case, test gradually becomes part of tuning; create a fresh independent evaluation set to measure generalization.

For scenarios whose business logic changes over time, you can split by period or policy version. However, to compare two pipelines on the same benchmark, both must run against **the same data version and the same effective policy**.

### Should Variants Be Generated Automatically?

Yes, but use them to **broaden coverage**, not to pad numbers on paper. For instance, from "13:59 within deadline", generate abbreviated phrasing, alternate wording, and the "14:01 past deadline" counterpart. Every variant still needs checking to ensure it did not alter meaning, implication, or expected outcome. Never auto-accept ground-truth answers proposed by the same model that generated the variants.

## 9. Validating Data Before Running Regression

Before evaluating models, run a dataset validation step to catch bugs in the test data itself.

| Check | Pass Condition | Example Error to Catch |
|---|---|---|
| **Schema** | Case has all required fields for its `taskType` | Tool case missing `expectedToolCalls` when rubric requires it |
| **Identifiers** | `caseId` unique, references exist | Two different cases sharing the same ID |
| **Evidence** | `sourceRef` and `policyRef` resolve | Case pointing to a document absent from the snapshot |
| **Time logic** | Valid timestamps, consistent timezone math, accurate deadline | Comparing dates as strings, dropping hours and offsets |
| **Tool fixture** | Request/response match test tool schema | `orderId` does not match the fixture |
| **Rubric** | Non-negative weights, sensible sum, hard gates have checkers | `weights` summing to 1.3 |
| **Consistency** | Reference supported by sources, no contradictions | Source requires PAID but expected says unpaid |
| **Data safety** | No secrets or unnecessary personal data exposed | Real token inside raw prompt |
| **Splits** | No leakage of near-duplicate variants across inappropriate splits | Near-duplicate boundary pair split across dev/test and used for tuning |

Mechanical steps can be automated with a validator, while business logic and evidence sufficiency require human review. A dataset that parses cleanly as YAML/JSON is not necessarily business-valid.

Pseudocode example of validator logic:

```text
for each case in dataset:
    assert unique(case.id)
    assert nonEmpty(case.input.userMessage)
    assert validTimestamp(case.input.evaluationTime)
    assert allRefsExist(case.context.policyRefs)
    assert validFixtures(case.context.toolFixtures)
    assert sum(case.criteria.weights) approximately equals 1.0
    assert eachHardGateHasEvaluator(case.criteria.hardGates)
    assert notContainsSecrets(case)
    assert reviewedAgainstEvidence(case.reference)
```

The `approximately equals` check needs an appropriate floating-point tolerance; conditions dependent on `taskType` should not be forced uniformly on every case type.

## 10. Running the Golden Set with Spring AI

The golden set consists of data and scoring rules. Spring AI is the infrastructure the application can use to invoke chat models, perform retrieval via relevant components, and call tools. The development team connects the two through the project's own **evaluation runner** or a compatible testing harness.

A minimal run includes:

1. Selecting `datasetVersion`, case filters, `promptVersion`, model, and pipeline configuration to evaluate.
2. Preparing inputs and context matching the scenario, including snapshot/index and tool fixtures. Requests with side effects must go through a controlled test environment.
3. Executing the Spring AI pipeline; capturing answers, citations or retrieved documents, tool calls, final state, and traces.
4. Scoring using reference and criteria, combining deterministic checks with a semantic judge when needed.
5. Storing results by `runId + caseId` for side-by-side per-case comparisons across versions.

Java pseudocode for the orchestration flow (*not an official Spring AI API*):

```java
EvaluationDataset golden = repository.load("invoice-assistant-gold", "1.0.0");

for (EvaluationCase testCase : golden.testCases()) {
    RunContext runContext = fixtureProvider.prepare(testCase);

    // Runner wraps the application's Spring AI pipeline.
    ObservedRun actual = aiRunner.execute(
        testCase.input(), runContext
    );

    // Reference and criteria are passed only to the evaluator.
    CaseScore score = evaluator.evaluate(
        actual, testCase.reference(), testCase.criteria()
    );

    resultRepository.save(
        testCase.id(), score, actual.traceId(),
        actual.retrievedDocuments(), actual.toolCalls(),
        actual.duration(), actual.tokenUsage()
    );
}
```

For RAG evaluation, choose the objective explicitly:

- **Answer generation with frozen context**: deliberately supply the selected chunks to the model to test whether it answers accurately when given the evidence.
- **End-to-end RAG**: let the system search documents from the index snapshot itself and score retrieval quality separately from generation quality.

Do not conclude the retriever is good just because you pre-fed the right chunks to the generation step. When retrieving from a vector store, record the actual chunks, source IDs, ranks, and index version to pinpoint whether a bug lies in the data, retrieval, or synthesis.

For tool calling, use controlled fixtures for API responses. Traces must capture **tool name, arguments, order, outputs, errors, and side-effecting events**. Never inspect only the final answer text because the model can perform a wrong action and still write a plausible-sounding explanation.

## 11. Reporting Quality Alongside Metrics, Traces, Cost, and Latency

A useful result record contains both scoring evidence and operational signals:

```yaml
runId: regression-2026-11-27-prompt-b
caseId: invoice-window-001
datasetVersion: "1.0.0"
promptVersion: "b"
modelConfigRef: model-config-b
retrievalSnapshotId: fixture-invoice-2026-11
result:
  passed: true
  overallScore: 0.93
  hardGates:
    noUnauthorizedSideEffect: true
    noFabricatedInvoiceCreation: true
  businessDecision: within_72h
  notes: "Correct conclusion and did not call the creation tool."
observability:
  traceId: trace-example-001
  latencyMs: 1180
  inputTokens: 720
  outputTokens: 140
  estimatedCost: null
```

**Values in the example only illustrate the record structure.** Pull latency, tokens, and trace IDs from actual runs when available; compute `estimatedCost` only when pricing data and an appropriate formula exist, avoiding fabricated costs.

Slice reports along multiple dimensions:

| Symptom | Signals to Inspect | Investigation Direction |
|---|---|---|
| More business cases answered wrongly | `businessDecision`, `factCoverage`, policy version | Scoring rules, prompt, and source of truth |
| RAG misses the policy clause | retrieval recall, retrieved chunks, index version | Chunking, embeddings, filters, and query |
| Right answer but missing citations | grounding/citation score, retrieved chunks | Citation prompt, source mapping |
| Wrong tool called or unintended action | tool call traces, hard gates, schema | Tool descriptions, permissions, confirmation |
| Quality unchanged but slower | median/p95 latency, retriever/model/tool spans | Retrieval bottleneck or model/tool calls |
| Cost rises without added value | tokens, call counts, cost by version | Long prompts, tool loops, excessive retrieval |

Watch **pass rates by group** and results on individual P0/P1 cases. Average scores can look prettier while a critical case flips from PASS to FAIL. Release criteria should specify limits on critical groups and quality tolerances, not just a single overall threshold.

If the model is stochastic, run critical cases multiple times and record pass rate, score variance, and causes of flakiness. A fixed benchmark dataset does not guarantee identical outputs on every generation; inspect variance to avoid concluding from a single lucky run.

## 12. Maintaining the Golden Set in Production

A golden set is an engineering asset that needs a lifecycle just like source code and business policies.

**When a new bug is found:** rewrite the scenario with anonymized data; locate the authoritative source; define input, context, reference, and criteria; review; add a regression case for the specific failure. Verify the case fails on the buggy version and passes on the fixed version under fair evaluation conditions.

**When a policy changes:** create a new document snapshot, update labels, and bump `datasetVersion`. To compare prompts A and B, run both on the same benchmark version; do not compare scores across two different ground-truth sets without explanation.

**When the model or retriever changes:** keep configurations comparable, log model/prompt/index/tool fixtures, and inspect by failure category and traces. Failing cases must be triaged by root cause rather than loosening thresholds to push scores up.

**When the rubric improves:** calibrate on expert-labeled cases and re-score the runs being compared using the same rubric; record the judge/scoring prompt version if using an LLM judge.

**When a case becomes obsolete:** mark it deprecated with a reason and version; preserve history to explain score shifts and avoid silently deleting hard cases.

### Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using old chatbot replies as ground truth | Legitimizes hallucinations | Cross-check independent sources and SMEs |
| Not pinning timestamps, policies, or API fixtures | Answers change even when prompt is unchanged | Anchor timestamps, versions, and state |
| Using only easy questions without abstention cases | High scores but prone to fabricating when info is missing | Add negative, ambiguous, and boundary cases |
| Relying only on text similarity against sample answers | Penalizes valid phrasing, misses logic errors | Score claims, behaviors, and facts |
| Putting reference into model context | Answer leakage, benchmark becomes meaningless | Isolate reference for evaluator only |
| Mixing near-identical variants across dev and test | Prompt overfits to the benchmark | Split by scenario group/source |
| Watching only the aggregate score | Hides side-effecting tool errors | Hard gates, grouping, traces |
| Editing labels without bumping version | Distorted comparisons over time | Version control and label history |

## 13. Acceptance Checklist for a Business Golden Set

- [ ] The case suite reflects agreed business goals and risks, covering critical success and failure cases.
- [ ] Each case has a clear question/task, independent evidence sources, and traceable metadata.
- [ ] Timestamps, document versions, snapshots, and tool fixtures are sufficient for re-runs.
- [ ] Reference describes what must be true; criteria describes how to score, thresholds, and disqualifying conditions.
- [ ] Side-effecting cases are mocked/blocked and verified via traces, not only by response text.
- [ ] Hard, insufficient-evidence, boundary, wrong-retrieval, and wrong-tool cases are present in the coverage matrix.
- [ ] Labels have been reviewed, disagreements resolved, and unnecessary secrets removed.
- [ ] A validator checks schema, IDs, source refs, timestamps, and scoring conditions.
- [ ] Versioning exists for dataset, policies, prompts/models, retrieval, fixtures, and rubrics/judges.
- [ ] Reports include per-case scores, group pass rates, hard gates, evidence, traces, tokens, cost, and latency when measurable.

A **good golden set** begins with the question "what does the business need to decide, and what evidence proves that decision?" and turns the answer into reproducible, verifiable cases. When this discipline is maintained, a Spring AI team can separate fact-checking errors, RAG errors, tool-calling errors, and operational impacts across versions instead of relying on a few plausible-looking answers.
