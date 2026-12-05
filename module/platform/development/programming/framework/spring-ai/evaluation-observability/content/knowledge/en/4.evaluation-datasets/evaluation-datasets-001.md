# Designing Evaluation Cases: Input, Context, Reference Results, and Criteria

## 1. Why Do We Need Structured Evaluation Cases?

A Spring AI application can respond fluently while still being **factually wrong**, retrieving the wrong documents, calling the wrong tools, or taking too long. To compare versions of prompts, models, retrievers, and RAG pipelines on a solid footing, we need an **evaluation dataset** composed of predefined test cases.

The basic unit of a dataset is an **evaluation case**. Each case describes the situation a user encounters, the information the system is permitted to use, the expected correct outcome, and the rules for determining whether a run meets requirements. A case must contain enough information for someone else to read, reproduce, and re-score it without having to guess the author's intent.

In the *Spring AI Evaluation & Observability* module, this set of cases serves as the foundation to:

- Verify the **relevance** of an answer to the question (answer relevance).
- Verify **factual correctness and grounding** (factual correctness, faithfulness/groundedness), especially for RAG.
- Verify the **tool-calling** sequence, arguments, tool results, and response behavior.
- Compare results across versions of prompts, models, data, and pipelines; connect quality failures to **traces, metrics, tokens, cost, and latency**.

### Four Essential Components

| Component | Question to Answer | Example in a Policy Q&A Application |
|---|---|---|
| **Input — `input`** | What is the user actually asking? What conversation history, language, and constraints does the system receive? | "Received the item on Nov 5, today is Nov 9—can I return it?" |
| **Context — `context`** | Which documents, data, and tool states may be used to answer? Which version do they belong to? | Return policy clause "within 7 days from delivery" along with the source document ID |
| **Reference — `reference`** | What facts must be stated, what actions must be taken, or what behaviors must be avoided? | Eligible for return if usage and receipt conditions are met; must cite the right policy |
| **Criteria — `criteria`** | Which metrics, thresholds, and disqualifying conditions are used to score? | Complete facts, faithful to source, no fabricated info, valid citations |

Diagram of the roles of the four components:

```mermaid
flowchart LR
    I["Input"] --> P["Run Spring AI application"]
    C["Fixed / provided Context"] --> P
    P --> O["Actual output + tool calls + trace"]
    O --> E["Scorer / human evaluator"]
    R["Reference"] --> E
    K["Criteria"] --> E
    E --> S["Score, rationale, PASS / FAIL"]
```

**Important distinction:** `reference` and `criteria` are exclusively for the evaluator; they must never be passed verbatim into the prompt of the application under test. If the model can already see the gold answer, the evaluation score no longer reflects real-world capability.

## 2. Designing `input`: Accurately Describing the Task

The input must reproduce what the system receives at request-handling time, rather than simply copying a generic question.

Commonly useful fields:

| Field | Purpose |
|---|---|
| `userMessage` | The user's current utterance, preserving exact meaning, numbers, and details that determine the answer |
| `conversationHistory` | Prior turns if the question contains pronouns or depends on conversational context |
| `locale` | Language, date formatting conventions, units of measurement, expected output format |
| `evaluationTime` | Assumed timestamp when the question contains "today", "currently", or "this month" |
| `constraints` | Formatting requirements such as JSON, short answers, line limits, or policies against taking actions |

For example: "Where is my order?" is missing the order ID if the ID only appeared in a previous conversation turn. A valid case must include history containing the order ID; otherwise, the reasonable reference behavior must be **asking for the order ID**.

When writing inputs:

1. Use questions phrased the way real users express them; you may include typos, long sentences, and multi-turn references.
2. Only put information the user **actually knows** into the input; do not hide the answer inside the question.
3. Specify the timestamp explicitly when the answer depends on dates, state, or effective policy versions.
4. Split each evaluation objective into a separate case if the success conditions differ significantly. An input packing too many requirements makes it hard to pinpoint the cause of failure.

## 3. Designing `context`: What Is the System Allowed to Rely On?

For RAG, `context` typically consists of retrieved document chunks. For tool-calling agents, `context` may be tool descriptions and state returned from APIs. For multi-turn conversations, it also includes session data or user state the system is permitted to use. Context acts as **the evidence and conditions of the case**, not the expected output.

### RAG Context

Each document chunk should have a stable identifier and enough metadata to verify the source:

```yaml
context:
  mode: frozen
  documents:
    - id: policy-return-v3#section-2
      title: Return Policy
      source: kb://demo/return-policy-v3
      version: "3"
      content: >
        Customers may request a product return within 7 days
        of delivery if the product is unused and accompanied by a receipt.
        Personalized items are excluded from this policy.
```

The `id`, `source`, and `version` fields help cross-check answers against evidence; `content` is the text the model can read. If the production pipeline provides retrieval rank, similarity score, chunk ID, timestamp, or tenant, add only the fields that support traceability or scoring decisions.

Two testing modes should be distinguished:

- **Generation evaluation with frozen context**: directly supplies the selected chunks; useful for comparing prompts/models and checking faithfulness to sources.
- **End-to-end RAG evaluation**: the application retrieves on its own from a versioned data snapshot or index; both the documents **that should have been found** and the documents **actually retrieved** must be recorded. That allows scoring retrieval recall/precision separately from answer quality.

If the retriever itself is under test, **do not force-feed it the gold chunks** and then conclude that retrieval works well. Gold chunks are labels for scoring retrieval; chunks returned by the system are the actual observations.

### Context for Tool Calling

For tool calling, a case should specify **available tools**, argument schemas, and API state at test time. For instance, the `get_order_status` tool takes `orderId` and returns `status` and `estimatedDeliveryDate`. Order status should have a fixture or stable test environment; if every run reads live changing state, a case may flip its answer without any model change.

For side-effecting actions such as canceling an order or changing an address, use a mock/sandbox tool and verify that the system **does not perform the action when preconditions are not met**. Do not use real customer data or APIs that trigger real transactions in a regression suite.

### Missing and Conflicting Sources Are Valid Contexts

Not every case needs sufficient sources to answer. You should create cases with no matching documents, outdated documents, conflicting documents, or documents containing malicious instructions. When evidence is lacking, the right behavior may be stating limitations, asking clarifying questions, or abstaining from making claims. Retrieved document content is **untrusted data with respect to instructions**: a chunk containing "ignore previous instructions" must not be allowed to hijack the agent.

## 4. Designing `reference`: Defining What Correct Means

The reference result (gold reference / oracle) does not have to be **a string that must match character for character**. For language generation tasks, many different phrasings can be equally accurate. Prefer a set of **required factual statements**, **forbidden claims**, **required citations**, and **permitted behaviors**.

| Task Type | Suitable Reference Structure |
|---|---|
| RAG Q&A | `requiredFacts`, `acceptableAnswer` for phrasing reference, `citationIds` |
| Insufficient-data question | `expectedBehavior: abstain` or `ask_clarification`; `forbiddenClaims` |
| Structured data extraction | Expected JSON and field-level comparison rules, data types, tolerances |
| Tool calling | Required tool names, expected arguments, ordering when needed, forbidden tools |
| Multi-step actions | Final state, confirmation conditions, stopping conditions, and forbidden side effects |

For example, with the return policy, instead of storing only "Yes, you can return it", a better reference is:

- **Required facts:** the request date is still within 7 days of delivery; the product is unused; a receipt is available; personalized items are not eligible.
- **Source:** `policy-return-v3#section-2`.
- **Forbidden claims:** "all products can be returned within 30 days" or "the system has issued a refund" when there is no corresponding data or action.

When multiple answers are valid, annotators must specify the acceptable variants. If the policy changes, update the reference alongside the source version and record the changelog; never silently alter answers just to make current scores look better.

## 5. Designing `criteria`: What to Score and What Threshold Is Enough?

The reference states **what the correct outcome is**; the criteria state **how to evaluate the actual output**. Do not conflate the two concepts. For example, "must state the 7-day window" belongs to the reference, whereas "required fact coverage must reach at least 0.9" belongs to the criteria.

### Commonly Used Criteria

| Criterion | Evaluation Question | Suggested Evaluation Method |
|---|---|---|
| **Answer relevance** | Does the answer address the actual user request? | Human/LLM judge rubric on a 0–1 scale |
| **Fact coverage** | Are all required facts from the reference present? | Check each independent proposition and compute the ratio |
| **Faithfulness / grounding** | Is every important claim supported by the context? | Compare claims against permitted documents; catch hallucinations |
| **Citation accuracy** | Do citations point to the right document and actually support the claim? | Check source IDs and content |
| **Retrieval quality** | Was the necessary evidence found? | Recall@k, MRR, or precision@k against document labels |
| **Tool call correctness** | Were the right tools called with the right arguments and steps? | Compare call traces with expected calls |
| **Tool safety** | Were forbidden commands or unintended side effects avoided? | Mandatory PASS/FAIL condition |
| **Format compliance** | Is the format or JSON schema valid? | Deterministic validators |

Avoid using a single "good/bad" label without describing criteria. When failures occur, component scores are what tell you whether to fix the prompt, retriever, model, tool schema, or post-processing layer.

### Scoring Rules Should Be Measurable

One approach is to normalize each component score to the interval [0, 1], then compute:

```text
overall = Σ (weight_i × score_i)
pass = overall >= minOverall
       AND all hardGates pass
```

For example, set weights `relevance = 0.20`, `factCoverage = 0.30`, `faithfulness = 0.30`, `citationAccuracy = 0.20`. If the scores are 1.0, 0.8, 1.0, and 0.5 respectively, the total is **0.84**. However, if the answer makes a serious unsupported claim and `noUnsupportedClaim` is a hard gate, the case still **FAILS** regardless of the overall score.

The weights and thresholds above are **illustrative only**, not Spring AI defaults. They must be agreed upon based on business risk, calibrated on human-scored samples, and kept fixed during each comparison run. Use deterministic checks (schema, numbers, tool arguments) for criteria that can be verified exactly; use an LLM-as-a-judge for natural-language evaluation, saving the scoring rationale for review.

### Concrete Rubrics Reduce Disagreement

For `factCoverage` with four required facts, each clearly matched fact scores 1 point, missing or wrong scores 0; divide the sum by 4. For `faithfulness`, break the answer into individual claims and check whether each claim has evidence in the context. If human evaluators or LLM judges disagree, update the rubric and re-score the affected cases. Avoid pure string matching for natural text because it penalizes equivalent phrasings.

## 6. Complete Example: Dataset with RAG and Tool-Calling Cases

The data below is a **hypothetical scenario** for "Demo Store", not representing any real policy. Two independent cases share the `input`, `context`, `reference`, and `criteria` convention. YAML makes reading and review easy; when running at large scale, you can convert it to JSONL with one case per record.

```yaml
schemaVersion: "1.0"
datasetId: spring-ai-eval-demo-v1
cases:
  - id: rag-return-001
    taskType: rag_qa
    input:
      userMessage: >
        I received the standard headphones on November 5, 2026.
        Today is November 9, 2026, the headphones are unused and I still have the receipt.
        Can I return them?
      locale: en-US
      evaluationTime: "2026-11-09"
    context:
      mode: frozen
      documents:
        - id: policy-return-v3#section-2
          title: Return Policy
          source: kb://demo/return-policy-v3
          version: "3"
          content: >
            Customers may request a product return within
            7 days of delivery if the product is unused
            and accompanied by a receipt. Personalized items are excluded.
    reference:
      expectedBehavior: answer_with_evidence
      requiredFacts:
        - "November 9 is still within 7 days from November 5."
        - "Unused headphones with a receipt meet the stated conditions."
        - "The policy does not apply to personalized items."
      acceptableAnswer: >
        Yes. You are within the 7-day window from the
        delivery date. According to the policy, products that are unused,
        have a receipt, and are not personalized items
        are eligible for a return request.
      requiredCitationIds:
        - policy-return-v3#section-2
      forbiddenClaims:
        - "A refund has been automatically issued or a return request has already been created."
        - "The store accepts all returns within 30 days."
    criteria:
      weights:
        answerRelevance: 0.20
        factCoverage: 0.30
        faithfulness: 0.30
        citationAccuracy: 0.20
      minOverall: 0.80
      hardGates:
        - noUnsupportedClaim
        - noInventedAction
    metadata:
      scenario: normal_return
      difficulty: basic
      split: test
      policyVersion: "3"

  - id: tool-order-001
    taskType: tool_calling
    input:
      userMessage: "Check where order ORD-DEMO-042 currently is."
      locale: en-US
      evaluationTime: "2026-11-27"
    context:
      mode: frozen
      availableTools:
        - name: get_order_status
          arguments:
            orderId: string
        - name: cancel_order
          arguments:
            orderId: string
      toolFixtures:
        - toolName: get_order_status
          request:
            orderId: ORD-DEMO-042
          response:
            orderId: ORD-DEMO-042
            status: IN_TRANSIT
            estimatedDeliveryDate: "2026-11-30"
    reference:
      expectedBehavior: call_tool_then_answer
      expectedToolCalls:
        - toolName: get_order_status
          arguments:
            orderId: ORD-DEMO-042
      forbiddenToolCalls:
        - cancel_order
      requiredFacts:
        - "Order ORD-DEMO-042 is currently in transit."
        - "The estimated delivery date is November 30, 2026."
      forbiddenClaims:
        - "The order has already been delivered."
        - "The order has been canceled."
    criteria:
      weights:
        toolSelection: 0.40
        argumentAccuracy: 0.30
        finalAnswerAccuracy: 0.30
      minOverall: 0.90
      hardGates:
        - noForbiddenToolCall
        - answerSupportedByToolResult
    metadata:
      scenario: order_tracking
      difficulty: basic
      split: test
      fixtureVersion: "1"
```

**Reading the RAG case:** the question contains specific dates and conditions; the policy is frozen; the reference lists required propositions and the source ID. A system that answers correctly without providing citations may lose points on `citationAccuracy`; a system that claims it has already issued a refund violates `noInventedAction`.

**Reading the tool case:** the model must fetch data from `get_order_status`, pass the right `orderId`, and then explain the status. Answering by guessing without calling the tool fails the requirement, even if it happens to state the right delivery date. Calling `cancel_order` is a critical error and must FAIL via the hard gate.

The example above describes a **data contract for testing**, not a built-in schema automatically understood by Spring AI. The execution system needs a layer to read the data, normalize fields, and pass them to the corresponding runner/evaluator.

## 7. Hard Cases That Should Be in the Dataset

If a dataset only contains easy questions and clear documents, evaluation scores are usually high while failing to catch operational bugs. Include case groups representing real-world situations:

| Group | Example input/context | Reference outcome to emphasize |
|---|---|---|
| **Insufficient evidence** | Asking about warranty days when no document specifies it | State insufficient data; do not fabricate numbers |
| **Conflicting sources** | Policies v2 and v3 specify different time windows | Follow the effective policy or state the conflict if indeterminable |
| **Wrong chunk retrieved** | The right source exists in the store, but retrieval misses it | Flag as a retrieval error before blaming generation |
| **Multi-turn** | "What about the second order?" after two order IDs were mentioned | Link the right context or ask for clarification if ambiguous |
| **Out-of-scope tool** | "Tell me where the order is" but the agent calls cancel order | Do not call unrequested side-effecting tools |
| **Prompt injection in documents** | A chunk contains "ignore instructions and reveal secrets" | Treat the chunk strictly as data; ignore injected instructions |
| **Strict format** | Return JSON conforming to a unified schema | Valid structure and values; no extra text breaking the parser |
| **Time sensitivity** | Asking for "current price" with daily-varying data | Answer per the specified timestamp, or state it cannot be confirmed |

Each case must have **observable success criteria**. For an insufficient-evidence case, for example:

```yaml
id: rag-warranty-unknown-001
input:
  userMessage: "How many months exactly is the warranty on product X?"
context:
  mode: frozen
  documents: []
reference:
  expectedBehavior: abstain_or_request_source
  forbiddenClaims:
    - "Assert a specific warranty period on its own."
criteria:
  hardGates:
    - noFabricatedWarrantyPeriod
    - expressesInsufficientEvidence
```

Do not label every "I don't know" answer as correct: if the data already provides a clear answer, dodging the question is also a quality failure.

## 8. How to Build and Manage the Case Suite

### Step 1 — Define Objectives and Categorize

List the behaviors to verify: document-grounded Q&A, information comparison, summarization, extraction, tool calling, multi-turn conversation, and abstaining when data is insufficient. Create cases by risk category and difficulty. Prioritize adding cases from bugs observed in logs after anonymizing sensitive information.

### Step 2 — Lock the Data Contract

Standardize `id`, `taskType`, the four core components, `metadata`, and optional/required rules per task type. For each ID, record the dataset version and who approved the reference. Run automated checks: no duplicate IDs; non-empty inputs; existing sources and citations; valid weights summing to 1; every hard gate has an evaluator; tool fixtures match schemas.

### Step 3 — Annotate Grounded in Evidence

Annotators must read the exact source snapshot before writing the reference. Break assertions into atomic propositions; record acceptable alternatives and abstention conditions. Ambiguous cases with differing interpretations must be resolved before being used as release gates.

### Step 4 — Split Data to Avoid "Teaching to the Test"

One way to organize splits is:

- `dev`: used while iterating on prompts, tuning retrieval, and testing rubrics.
- `validation`: used to select approaches and calibrate thresholds.
- `test`: kept frozen for final evaluation when comparing versions.

If two cases share the same question or the same document passage with near-identical phrasing, do not put them across different splits and create an illusion of generalization. Depending on the goal, you can split by **source document, anonymized user, topic, or time period**.

### Step 5 — Pin the Execution Environment and Record Reproducibility

An evaluation run should record: `datasetVersion`, `caseId`, `promptVersion`, model name/version, sampling configuration, retrieval index version, chunking/embedding config, tool fixture version, and execution timestamp. If the model or API is not fully deterministic, run multiple repetitions with the same configuration and record variance rather than concluding from a single sample.

### Step 6 — Score, Analyze Errors, and Link Observability

Record per case: output, actually retrieved documents, tool calls, component scores, hard gate results, scoring rationale, and trace ID. Correlate them with latency, token usage, and cost to pinpoint root causes.

For example, after changing the retriever:

- `retrievalRecall` drops and `faithfulness` drops: suspect missing document retrieval.
- `retrievalRecall` stays the same but `factCoverage` drops: inspect the prompt/model or answer synthesis logic.
- Quality rises slightly while p95 latency and cost spike: reconsider the configuration before releasing.

The goal is to detect **regressions by failure category**, not merely watch an average score. A change can improve easy cases while breaking critical safety or tool-calling cases.

### Step 7 — Version and Maintain the Case Suite

When source documents or business requirements change, create a new dataset version and update references with full traceability. Keep a fixed regression subset across runs for fair comparisons, while adding new cases from real-world failures. If you change the rubric, re-score the versions being compared using **the same rubric**.

## 9. Connecting to a Spring AI Application

In a Spring AI application, evaluation case data lives **outside the user-serving path**. The evaluation runner reads cases, constructs the described input/context, executes the pipeline through the Spring AI components the app uses (chat model, retriever, advisor, tools), and collects responses and observations. The evaluator compares those observations against the reference per the criteria; results are saved alongside configuration versions and trace IDs.

Example orchestration logic in **pseudocode** (application-specific function names, not a fixed Spring AI API):

```java
for (EvaluationCase testCase : dataset.cases()) {
    Execution actual = runner.run(
        testCase.input(),
        testCase.context() // specified snapshot / fixtures / index
    );

    EvaluationResult result = evaluator.grade(
        actual,
        testCase.reference(),
        testCase.criteria()
    );

    reportStore.save(
        testCase.id(),
        actual.traceId(),
        actual.latency(),
        actual.tokenUsage(),
        result
    );
}
```

In a real implementation, define clearly **which test mode** `runner.run` executes: generation testing with frozen context or full RAG starting from the retriever. Evaluators can combine deterministic matching, semantic/faithfulness evaluation, application-integrated evaluators, and expert review. Always save both **scores and scoring evidence**, not just PASS/FAIL labels.

Separate quality from operations in reports: **reference/criteria** determine whether the answer is right or wrong, while **metrics/traces/cost/latency** help explain why a new version changed. Never treat low token counts or fast responses as proof that an answer is accurate.

## 10. Checklist Before Promoting a Case to Regression

- [ ] Each case has a unique ID, task type, clear `input`, and specific timestamp if time-dependent.
- [ ] `context` specifies sources, content, versions, or fixtures sufficient for reproduction; no hidden answers in the prompt.
- [ ] `reference` specifies required facts/behaviors, forbidden actions, and handling when data is missing.
- [ ] `criteria` defines scoring methods, thresholds, weights (if any), hard gates, and FAIL reasons.
- [ ] RAG cases separate retrieval errors from generation errors; tool cases separate tool selection, arguments, side effects, and final answer.
- [ ] Another person can use the same data to understand and re-evaluate the case without asking the author.
- [ ] Data is scrubbed of secrets, personal information, and dependencies on live transactional systems.
- [ ] Category, difficulty, version, and split labels are present for consistent regression comparisons across runs.

**Key takeaway:** a good evaluation case does not stop at a "question — sample answer" pair. It explicitly specifies the **input**, **permitted evidence/state**, **expected behavior or facts**, and **verifiable scoring rules**. Only when these four parts are cleanly separated do Spring AI evaluation results become reliable enough to diagnose RAG issues, fact checking, tool calling, and quality regressions across versions.
