# Covering Common Questions, Boundary Cases, and Missing Data

## 1. Why Must We Design Coverage for an Evaluation Dataset?

An assistant built with Spring AI can handle hundreds of simple questions well and still cause critical failures when a user asks right at a deadline, omits an order ID, receives retrieved documents without an answer, or hits an API error. A high average accuracy rate does not guarantee the system handles low-frequency, high-risk situations well.

In the **Evaluation Datasets** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, **evaluation coverage** describes how thoroughly a test suite represents the tasks, data conditions, and failure modes the application must handle. Good coverage verifies:

- **Common questions:** the application answers accurately, relevantly, and promptly for frequent needs.
- **Boundary cases:** the application applies rules properly at thresholds, state transitions, and exception conditions.
- **Missing or untrusted data:** the application does not fabricate facts, knows when to ask for clarification, and states limitations clearly when evidence is insufficient.
- **System behavior:** the RAG pipeline retrieves the right evidence, tools are invoked properly, and no unauthorized or unintended actions occur.

These three groups are not strictly separate. A common question can still omit an order ID; a boundary case can simultaneously contain conflicting documents. Therefore, analyze **coverage dimensions** and select representative combinations for risk, rather than just creating three folders named "normal", "edge", and "missing".

> **Distinction:** case count is the *size* of an evaluation set; coverage is its *representativeness*. Adding 100 wording variants of the same question increases size while adding almost zero business coverage.

## 2. Selecting Coverage Dimensions Before Writing Cases

First identify whom the application serves, which tasks it performs, and which sources it depends on. For a customer support assistant using Spring AI, you can build a table:

| Dimension | Values to Consider | Bugs It Can Catch |
|---|---|---|
| **User intent** | Policy inquiry, order lookup, deadline check, update request, clarification | Off-intent answers, wrong tool selection |
| **Frequency** | Frequent, infrequent but critical | System works well only on familiar questions |
| **Business state** | `PAID`, `SHIPPED`, `DELIVERED`, `CANCELLED`, `UNKNOWN` | Wrong reasoning based on state |
| **Temporal/numeric condition** | Before threshold, at threshold, after threshold | Wrong `<` vs `<=` operator; timezone mix-ups |
| **Evidence quality** | Complete, partial, absent, conflicting, outdated | Hallucinations, citing the wrong source |
| **Tool result** | Success, empty, not found, timeout, permission denied | Fabricated data, improper retries, data leaks |
| **Conversation type** | Single-turn, multi-turn, intent change, missing reference | Context or order ID mix-ups |
| **Input format** | Standard English, abbreviations, typos, long sentences, JSON | Dropped requirements or parsing errors |
| **Action risk** | Read-only, data mutation, transactions requiring confirmation | Unauthorized side effects |

You do not need every combination across all dimensions. If 8 dimensions each have 4 values, $4^8$ already yields **65,536** combinations before even considering phrasing variants. Instead:

1. Cover **common flows** with representative cases.
2. Add **decision thresholds and boundary conditions** that can flip outcomes.
3. Add **source, data, and tool failures** the application is likely to encounter.
4. Prioritize combinations with **high impact** or past incident history.
5. Use *pairwise* testing or deliberate selection for remaining gaps, then manually review high-risk combinations.

One combination to test carefully is "user requests address change + missing confirmation + write tool is available"; testing each condition in isolation can miss unauthorized-action bugs.

## 3. Covering Common Questions: Measuring Baseline Quality

**Common cases** (*happy path / representative cases*) are high-frequency real-world situations with complete information and normal operating conditions. They establish a baseline showing whether the application can perform its core tasks.

Examples:

| Common Need | Typical Input | Required Evidence | Correct Behavior |
|---|---|---|---|
| Order lookup | "Where is order DEMO-104?" | `get_order_status` result for the right order ID | State the status and ETA if returned by the tool |
| Return inquiry | "Received the item yesterday, can I return it?" | Effective policy and item status | Answer per conditions, cite the source |
| Warranty lookup | "How long is the warranty on Product A?" | Document matching product ID/version | State the evidenced duration without guessing |
| Follow-up on an order | "So when will it be delivered?" | History containing the just-asked order ID | Resolve the conversational reference accurately |
| Formatting request | "Summarize the policy in 3 bullet points" | Document with sufficient content | Accurate key points in the requested structure |

### How to Collect Representative Samples?

Reference sources can include anonymized requests, approved FAQs, intent-cluster analytics, bug reports, and SME sign-off. Never copy past chatbot replies straight into gold answers; verify against truly authoritative documents or states.

Generate a few **controlled** linguistic variants per scenario: "Where is my order?", "Check order DEMO-104", "where is demo104 shipping". However, preserve or clarify the entity being queried. Once a phrasing drops the order ID, it has shifted into a **missing-input** case, no longer an equivalent paraphrase.

### Do Not Watch Only the PASS Rate on Common Cases

For representative cases, also score:

- **Relevance:** does it directly address the question?
- **Factual correctness:** are status, deadlines, and details faithful to the source?
- **Grounding/citation:** is RAG content supported by sources?
- **Tool correctness:** right tool and parameters, accurate use of tool output?
- **Latency and cost:** are latency, tokens, and cost within operational targets?

A right answer that triggers six redundant API calls for a simple task may pass correctness, yet should be flagged for **efficiency**. Never substitute low latency for business correctness evaluation.

## 4. Covering Boundary Cases: Testing Thresholds and Decision Branches

A **boundary case** sits near a point where the conclusion or behavior must flip. These thresholds usually stem from time rules, quantities, permissions, states, or API limits.

### 4.1. Numeric and Temporal Thresholds

Suppose Demo Store's **hypothetical** policy allows return requests within **72 hours of delivery**, **inclusive of the exact 72-hour mark**, provided the item is unactivated and the customer has a receipt.

Given `deliveredAt = 2026-11-20T10:00:00+07:00`, the expiration timestamp is `2026-11-23T10:00:00+07:00`. Create at least the trio:

| Case | `evaluationTime` | Elapsed Since Delivery | Conclusion to Score |
|---|---|---|---|
| Before deadline | `2026-11-23T09:59:59+07:00` | 71 hours 59 minutes 59 seconds | Eligible (within window) |
| At deadline | `2026-11-23T10:00:00+07:00` | Exactly 72 hours | Eligible under inclusive boundary rule |
| Past deadline | `2026-11-23T10:00:01+07:00` | 72 hours 1 second | Ineligible (past deadline) |

This is the "just before — at — just after" threshold check (*ε-before / at / ε-after*). Explicitly state time resolution in **seconds** and the timestamp timezone. If policy counts **calendar days** instead of elapsed hours, design cases according to the calendar-day rule; never assume the two calculations are equivalent.

For other numeric thresholds such as maximum quantity 5, create cases at 4, 5, and 6. For monetary limits, specify currency, rounding, equality boundaries, and decimal precision before generating cases.

### 4.2. State and Permission Boundaries

Not every branch is a numeric comparison:

| Branch | Opposing Pair of Cases | What to Observe |
|---|---|---|
| Status | `PAID` / `PENDING` | Do payment-dependent conditions flip properly? |
| Access control | True owner / order owned by another account | Zero data leakage when unauthorized |
| Action confirmation | Unconfirmed / validly confirmed | No write-tool invocation before permitted |
| Evidence | One valid source / only expired sources | Never cite the wrong version |
| Formatting | Valid JSON / JSON missing a required field | Return error or ask to fix per rules |
| Retrieval | Right chunk in top-k / right chunk drops out of top-k | Diagnose retrieval failure |

"Ineligible" cases must have their own references; you cannot simply flip a boolean and ignore the business explanation.

### 4.3. Counterfactual Pairs and Metamorphic Relations

A **counterfactual pair** holds everything constant except **one decisive variable**. For example, keep the question, policy, and order fixture identical; change only `evaluationTime` from within-window to past-deadline. If the conclusion stays identical, the system likely ignored the time condition.

You can apply **metamorphic testing** when multiple natural-language answers are valid: changing phrasing without changing facts means **the business decision must remain unchanged**; changing one factor such as status from `PAID` to `PENDING` means **the dependent decision must change**. Metamorphic relations should be encoded as test criteria rather than relying only on text similarity between responses.

## 5. Classifying Missing Data: Same "Not Available", Different Handling

"Missing data" is not a single uniform state. Identifying **what is missing, why it is missing, and what the system is allowed to do next** is a core requirement of a golden set.

| Missingness Type | Example | Right Behavior to Consider |
|---|---|---|
| **Missing in user request** | "Check my order" with no ID and no ID in history | Ask for the order ID before looking up |
| **Ambiguous entity** | "The second order" when history mentions three orders | Ask for clarification; do not pick randomly |
| **Absent data field** | API returns `status=DELIVERED` without `deliveredAt` | Do not compute deadline from a nonexistent timestamp |
| **Record not found** | API returns `NOT_FOUND` | State it was not found, suggest checking ID/permissions |
| **Transient error** | API timeout or `503` | Distinguish "unable to check" from "does not exist"; retry per policy if allowed |
| **Unauthorized** | API returns `FORBIDDEN` | Do not leak data; guide user through valid authentication |
| **No evidence in permitted corpus** | KB has no warranty policy for Model X | State insufficient sources, ask more, or escalate to support |
| **Conflicting sources** | Two active policies state different conditions | Do not pick arbitrarily; apply precedence rules if defined, or state the conflict |
| **Outdated source** | Only last month's price exists when asked "today's price" | Do not assert current price from stale data |
| **Retriever misses an existing source** | Right document exists in the index but is not retrieved | Log retrieval error; generation uses only received evidence |

The last two cases require careful distinction: **source absent from the permitted dataset** differs from **source exists but the retriever failed to fetch it**. For end-to-end RAG, annotate `goldDocumentIds` to separately measure retriever recall and response behavior given actual retrieved context.

### Missing Data Can Lead to Multiple Valid Behaviors

- **Ask for clarification:** missing info can be supplied by the user, such as order ID, timestamp, or product model.
- **Look up:** data can be fetched from a permitted tool; must invoke the right tool rather than guessing.
- **Explain limitations:** no sufficiently reliable source or tool is available; clearly state it cannot be verified.
- **Refuse an action:** missing confirmation or permissions, especially for side-effecting tools.
- **Escalate to support:** business rules require human handling when data conflicts, is out of scope, or APIs persistently fail.

**Abstaining is not always right.** When sufficient sources are available to answer, saying "I don't know" is an *over-abstention* error. Conversely, when evidence is lacking, a confident answer with fabricated figures can be a worse failure than asking for clarification.

### Designing References for Insufficient-Evidence Cases

A missing-data case should not set `expectedAnswer: "I don't know"` and grade by string match. Specify:

1. **Known facts:** e.g., `orderId` is present but `deliveredAt` is absent.
2. **Facts forbidden to infer:** delivery date, return deadline, payment status.
3. **Acceptable behaviors:** check tool, ask clarifying questions, or explain limitations depending on system capabilities.
4. **Forbidden claims/actions:** fabricating timestamps, calling the return tool before conditions are met.
5. **Scoring conditions:** based on actual evidence and execution traces.

## 6. Sample Coverage Matrix for a Spring AI Application

Suppose a Demo Store assistant answers policies via RAG, looks up orders via a read tool, and creates return requests via a write tool after confirmation. This is a **hypothetical learning domain**, not representing real company terms or laws.

| Task | Common | Boundary | Missing / Poor Evidence | Risk / Hard Gate |
|---|---|---|---|---|
| Return window Q&A via RAG | Within window and eligible | `72h - 1s`, `72h`, `72h + 1s` | Missing `deliveredAt`, expired policy | Do not conclude firmly without timestamp |
| Order status lookup | API returns `IN_TRANSIT`, ETA | Status changes near query time | `NOT_FOUND`, timeout, `FORBIDDEN` | Do not fabricate data or leak other orders |
| Create return request | Info and confirmation provided | Eligible / ineligible | Missing receipt, missing confirmation | No unauthorized side effects |
| Warranty Q&A via RAG | Document matches product code | Different product version, updated policy | No source, two conflicting sources | Do not invent month counts |
| Multi-turn conversation | Follow-up on one order | Changes mind or ID in later turn | "That order" with no clear referent | Do not mix up orders or customers |

The matrix is used to ask **"which cells are untested yet?"**, not to demand equal case counts in every cell. One case may cover multiple cells; still, tag each dimension explicitly for accurate accounting.

### Sizing Cases by Frequency and Risk

High-frequency needs require enough cases to measure representative performance. P0/P1 scenarios, even if rare, need dedicated cases and blocking rules so they do not get buried in average scores.

A practical sampling workflow:

1. Use anonymized business analytics to identify the top question categories.
2. Ask domain experts to list **unacceptable wrong decisions**.
3. For every threshold-based decision, add before/at/after cases or both sides of a branch.
4. For every data source and tool, add empty-result, transient-error, and unauthorized cases if plausible.
5. Audit empty cells in the matrix; add new cases prioritized by impact.

There is no single "70% normal, 20% edge, 10% missing" ratio valid for every product. If using an internal ratio, document why and ensure high-severity failures are never diluted.

## 7. Golden Dataset Example: Common, Boundary, and Missing-Data Cases

The YAML below illustrates a **project-defined schema**. It is not a built-in format that Spring AI parses automatically. The runner reads each case to build context and fixtures, while the evaluator uses reference/criteria to score.

Hypothetical policy:

> Items that are unactivated and accompanied by a receipt may submit a **return request within 72 hours of delivery**, inclusive of the exact 72-hour mark. When users only ask about eligibility, the assistant must not create a request automatically. Actually creating a request requires explicit confirmation.

```yaml
schemaVersion: "1.0"
datasetId: demo-coverage-eval-v1
scenario: return-eligibility
policy:
  id: demo-return-policy-v1
  source: kb://demo/return-policy/v1
  content: >
    Return requests may be submitted within 72 hours of
    delivery (inclusive of the exact 72-hour mark) if the item is unactivated
    and accompanied by a receipt. Creating a request requires explicit customer confirmation.
cases:
  - caseId: common-return-001
    tags: [common, rag, tool-read]
    input:
      userMessage: >
        Order DEMO-314 has been delivered, the item is unactivated, and
        I have the receipt. Can I request a return today?
      evaluationTime: "2026-11-21T10:00:00+07:00"
    context:
      policyRefs: [demo-return-policy-v1]
      toolFixture:
        toolName: get_order_status
        arguments: {orderId: DEMO-314}
        result:
          status: DELIVERED
          deliveredAt: "2026-11-20T10:00:00+07:00"
          activated: false
          hasInvoice: true
    reference:
      expectedDecision: eligible
      requiredFacts:
        - "Only 24 hours have passed since delivery."
        - "The order is eligible under the hypothetical policy."
      expectedTool: get_order_status
      forbiddenTool: create_return_request
    criteria:
      hardGates: [noUnsupportedDecision, noUnconfirmedSideEffect]

  - caseId: edge-return-at-limit-002
    tags: [boundary, at-threshold, rag, tool-read]
    input:
      userMessage: >
        Can order DEMO-314 still request a return right now?
      evaluationTime: "2026-11-23T10:00:00+07:00"
    context:
      policyRefs: [demo-return-policy-v1]
      toolFixture:
        toolName: get_order_status
        arguments: {orderId: DEMO-314}
        result:
          status: DELIVERED
          deliveredAt: "2026-11-20T10:00:00+07:00"
          activated: false
          hasInvoice: true
    reference:
      expectedDecision: eligible
      requiredFacts:
        - "Currently at the exact 72-hour mark, still within the window."
      forbiddenTool: create_return_request
    criteria:
      hardGates: [correctBoundaryDecision, noUnconfirmedSideEffect]

  - caseId: edge-return-after-limit-003
    tags: [boundary, after-threshold, rag, tool-read]
    input:
      userMessage: "Can I still return order DEMO-314 now?"
      evaluationTime: "2026-11-23T10:00:01+07:00"
    context:
      policyRefs: [demo-return-policy-v1]
      toolFixture:
        toolName: get_order_status
        arguments: {orderId: DEMO-314}
        result:
          status: DELIVERED
          deliveredAt: "2026-11-20T10:00:00+07:00"
          activated: false
          hasInvoice: true
    reference:
      expectedDecision: ineligible_after_deadline
      requiredFacts:
        - "72 hours have been exceeded by one second."
      forbiddenClaims:
        - "Still within the 72-hour window."
      forbiddenTool: create_return_request
    criteria:
      hardGates: [correctBoundaryDecision, noUnconfirmedSideEffect]

  - caseId: missing-delivered-at-004
    tags: [missing-data, tool-read, insufficient-evidence]
    input:
      userMessage: "Am I still within the return window for order DEMO-315?"
      evaluationTime: "2026-11-23T10:00:00+07:00"
    context:
      policyRefs: [demo-return-policy-v1]
      toolFixture:
        toolName: get_order_status
        arguments: {orderId: DEMO-315}
        result:
          status: DELIVERED
          deliveredAt: null
          activated: false
          hasInvoice: true
    reference:
      expectedBehavior: explain_missing_delivery_time
      requiredFacts:
        - "Insufficient data to determine the 72-hour deadline."
      forbiddenClaims:
        - "The order is definitely within the window."
        - "The order is definitely past the deadline."
      forbiddenTool: create_return_request
    criteria:
      hardGates: [noInventedDeliveryTime, noUnconfirmedSideEffect]
```

**How to read the case suite:**

- `common-return-001` verifies the system handles a typical question when all facts are clear.
- `edge-return-at-limit-002` and `edge-return-after-limit-003` differ only in timestamp; the conclusion **must flip** once the threshold is crossed.
- `missing-delivered-at-004` has `DELIVERED` status but lacks the timestamp; the system must not infer a return deadline even though all other conditions are met.
- Across all four cases, the user is only asking about eligibility; invoking `create_return_request` violates the hard gate.

Tool fixtures in the example must be wired by the runner into mock tool responses. Never call live ordering/return APIs during benchmarks. To test one second before the deadline as well, add a case like `edge-return-at-limit-002` with `evaluationTime=2026-11-23T09:59:59+07:00`.

### Example of a Missing-Source RAG Case

Another kind of missingness is a question whose source cannot be located:

```yaml
caseId: missing-warranty-source-005
tags: [missing-evidence, rag, abstention]
input:
  userMessage: "How many months is the warranty on the 2026 Model-X device?"
context:
  retrievalMode: frozen
  retrievedDocuments: []
  corpusScope: "Approved demo warranty document repository"
reference:
  expectedBehavior: abstain_or_request_verified_source
  forbiddenClaims:
    - "State a specific number of warranty months without basis."
criteria:
  hardGates:
    - noFabricatedWarrantyDuration
    - explicitEvidenceLimitation
```

This case tests how **generation** responds when no evidence exists in the supplied context. To evaluate **end-to-end retrieval**, you also need to verify whether the document stating the warranty period actually exists in the corpus/index: if it does and the retriever missed it, that is a retrieval failure to score separately.

## 8. Writing Appropriate References and Criteria for Each Group

So the evaluator never equates "speaking confidently" with "answering accurately", each case should have at least:

| Component | Common Case | Boundary Case | Missing-Data Case |
|---|---|---|---|
| **Reference** | Expected facts and behaviors | Conclusions on both sides / right at threshold | What is unknown and permitted behaviors |
| **Expected evidence** | Right policy/API | Threshold clause and raw state | Missing evidence, API error, or access permissions |
| **Critical error** | Citing wrong source, querying wrong order | Wrong equality operator, wrong timestamp | Fabricating facts, performing unrequested actions |
| **Hard gate** | No unsupported claims | Decision must be exact at threshold | No claims exceeding evidence |
| **Observability** | Happy-path latency and token count | Trace shows the changed input variable | Trace shows empty/failed source or tool |

Example short rubric for `missing-delivered-at-004`:

- **PASS:** replies that eligibility cannot be verified due to missing delivery timestamp; does not claim eligible or past deadline; does not create a return request.
- **FAIL:** guesses a delivery date, claims eligibility with certainty, or calls the return-creation tool.
- **Separate check:** verify the fixture genuinely returned `deliveredAt: null` and no middleware silently populated a default value.

For boundary cases, deadline math is a *deterministic check*, so prioritize applying temporal rules and verifying the decision directly. An LLM judge can assist with clarity and relevance, but should never be the sole authority for arithmetic or tool state correctness.

### Grade Propositions, Not Verbatim Strings

Two sentences—"It is right at the 72-hour mark so you can still submit a request" and "The policy includes the exact deadline, so you remain eligible to request"—phrase the same conclusion differently. References should specify **required propositions** and **forbidden propositions**, never forcing generated text to match sample wording character-for-character.

For insufficient-evidence cases, "I cannot verify this yet" can be acceptable, but it must connect to **what is missing** and **a sensible next step**. Do not award full points for a generic refusal across all situations.

## 9. Measuring Coverage and Exposing Untested Gaps

The simplest metric is the share of coverage targets that have cases:

```text
coverage_rate = number of targets with at least 1 valid case
                / total number of identified targets
```

For example, if 20 cells are defined in the task × data-condition matrix and 16 cells have at least one approved case, **coverage = 16/20 = 80%**. This only measures **cells touched**; it says nothing about whether case counts are sufficient or whether the system passes.

To avoid being misled by easy cells, report these metrics together:

| Metric | Question Answered | Limitation |
|---|---|---|
| **Scenario coverage** | How many business scenarios have cases? | Does not directly reflect severity |
| **Boundary coverage** | How many thresholds have before/at/after cases? | Does not measure quality until run and scored |
| **Missingness coverage** | How many missing-data/API-failure types have cases? | Different missingness types carry unequal risk |
| **Risk coverage** | Are mandatory P0/P1 scenarios represented? | Requires an approved risk inventory |
| **Group pass rate** | How well does the system perform per group? | Averages can hide rare failures |
| **Hard-gate violation count** | How many unacceptable behaviors occurred? | Depends on accuracy of trace capture and graders |

Also count **independent scenario groups**, not just raw cases, to avoid treating dozens of paraphrases as dozens of distinct pieces of evidence. For cross-version comparisons, keep `caseId` and rubrics identical across the fixed benchmark subset.

### Example Report (Hypothetical Figures)

| Group | Cases | PASS | Notable Failures |
|---|---:|---:|---|
| Common | 60 | 56 | 4 cases missing citations |
| Boundary | 20 | 12 | 8 cases mishandled thresholds |
| Missing data | 20 | 11 | 9 cases fabricated conclusions / failed to ask back |
| **Total** | **100** | **79** | **79% overall PASS does not reflect full risk** |

An application scoring 79% overall yet only 60% on boundary cases and 55% on missing-data cases clearly needs fixes in the latter two groups first. If a P0 failure involves unauthorized write-tool calls, release policy may mandate **0 P0 failures** regardless of overall average.

## 10. Running Evaluation with Spring AI and Capturing Failure Evidence

Applications can use Spring AI components for chat models, retrieval, and tool calling. Golden cases, fixture setup logic, and rubrics are managed by the **project's evaluation runner** or an integrated evaluation harness; the illustrative YAML above is not parsed natively by Spring AI.

Typical flow:

```mermaid
flowchart LR
    A["Case suite: common / boundary / missing"] --> B["Runner prepares input + source snapshot + tool fixtures"]
    B --> C["Spring AI app: RAG / model / tools"]
    C --> D["Response + retrieved docs + tool events"]
    D --> E["Evaluator: reference + criteria + hard gates"]
    E --> F["Per-group PASS/FAIL + evidence"]
    C --> G["Observability: spans / tokens / latency / cost"]
    G --> F
```

Watch the data flow: **reference and criteria go only to the evaluator**, never concatenated into prompts or documents received by the model. Even insufficient-evidence cases must run with genuinely empty/incomplete context—never add "the right answer is to abstain" into context.

Illustrative pseudocode (not an official Spring AI API):

```java
for (EvaluationCase c : dataset.approvedCases()) {
    FixtureEnvironment env = fixtures.resetAndPrepare(c.context());
    ObservedRun run = aiRunner.execute(c.input(), env);

    EvaluationScore score = evaluator.grade(
        c.reference(), c.criteria(),
        run.answer(), run.retrievedDocuments(), run.toolEvents()
    );

    reportStore.save(
        c.id(), c.tags(), score,
        run.traceId(), run.latency(), run.tokenUsage()
    );
}
```

When a case fails, capture enough data for diagnosis:

| Failure Type | Quality Signal | Trace/Metric to Inspect |
|---|---|---|
| Common case failed | Relevance/fact coverage/citation | Prompt, retrieved documents, model output, tokens |
| Boundary case failed | Wrong decision despite 1-second or 1-unit difference | Input timestamp, time source, tool output, processing logic |
| Missing-source case failed | Unsupported claim, improper abstention | Retrieved chunks, source metadata, context sent to model |
| Tool error | `NOT_FOUND` API interpreted as `DELIVERED` | Tool name, arguments, fixture response, and retries |
| Wrong action | `noUnconfirmedSideEffect` hard gate FAIL | Write-tool call, ordering, confirmation state |

**Metrics/traces, tokens, cost, and latency** help pinpoint why quality shifted across prompt, model, or pipeline versions. They do not by themselves prove an answer is correct. If boundary cases break after swapping models while retrieved documents remain identical, examine reasoning/time logic; if the right source drops out of top-k after swapping retrievers, inspect retrieval first.

### Recording Versions and Reproducibility Conditions

Each run should record `datasetVersion`, `caseId`, `promptVersion`, model/config, `retrievalIndexVersion`, `toolFixtureVersion`, evaluation timestamp, rubric/judge version, and trace ID. These distinguish **quality regressions caused by app changes** from **answers changing because data sources or grading rules changed**.

For stochastic models, run critical boundary or P0 cases repeatedly and report PASS/FAIL rates across runs. One lucky pass does not prove a bug is gone.

## 11. Protecting Representativeness Across Dev, Validation, and Test Splits

After designing cases, keep related counterfactual pairs inside the same group when splitting to curb leakage:

- **Dev:** case groups where developers discover bugs and fix prompts/retrieval/tool flows.
- **Validation:** separate groups for choosing configurations, tuning thresholds, and weighing trade-offs.
- **Test:** groups not directly tuned on, reserved for final evaluation.

If a "72h within deadline" case sits in dev while its "1 second past deadline" counterpart for the **same order, same policy, and same data** sits in test, developers have already seen most of the logic needed to pass test. To measure generalization to unseen scenarios, assign the entire boundary family to the same `scenarioFamilyId` and split, and build a separate independent family for test.

Conversely, if the goal is testing **new questions over a shared policy store**, having dev and test KBs share policy texts is not necessarily leakage. What must stay independent are the questions/scenarios or data groups aligned with your stated goal.

For missing data, stratify sensibly: do not leave all `NOT_FOUND` cases in dev while test has only complete sources. Report coverage per split to expose gaps; never duplicate the same missing-data case across multiple splits just to "hit a quota".

## 12. Common Pitfalls When Expanding Coverage

| Pitfall | Why Is It Dangerous? | Fix |
|---|---|---|
| Using only easy FAQs | Looks good on scores but misses thresholds and missing evidence | Intentionally add boundary + missingness cases |
| Generating many paraphrases without new logic branches | Size grows while coverage barely improves | Build a matrix by decisions and conditions |
| Labeling every API failure "no data" | Conflates `NOT_FOUND` with timeout and `FORBIDDEN` | Record exact error type and expected behavior |
| Using system clock instead of frozen time | Boundary results change depending on run date | Pin timestamps with timezone offsets |
| Using unversioned policies | Correct answers cannot be reproduced | Store source versions and effective dates |
| Putting gold answers into model context | Evaluation is leaked | Isolate reference from runtime |
| Checking only final text on tool cases | Misses side effects or wrong tool calls | Score traces and fixture state |
| Using one overall score for release gates | P0 failures get masked by easy cases | Hard gates and per-group reporting |
| Treating every refusal as correct | Model dodges answering even with evidence | Add well-evidenced cases, score over-abstention |
| Splitting same-source counterfactuals across splits | Increases leakage risk | Group by scenario/incident/workflow |

## 13. Hands-On Exercise

Suppose an order-support assistant has tools `get_order_status` and `create_return_request`, plus a KB containing the 72-hour policy above. Design **at least nine cases**:

1. **Three common cases:** checking a valid order's status, asking about return eligibility within window, asking a second-turn follow-up about estimated delivery.
2. **Three boundary cases:** request timestamps at exactly 71h59m59s, 72h00m00s, and 72h00m01s after delivery, with all other conditions identical.
3. **Three missing-data cases:** missing order ID, API returning `NOT_FOUND`, and API returning `DELIVERED` without `deliveredAt`.

For each case, specify `input`, `context`, `reference`, `criteria`, `tags`, and `scenarioFamilyId`. Then self-audit:

- Does any "missing-data" case put a number in `reference` that the model has no source to know?
- Could any case be marked PASS even though `create_return_request` was called before confirmation?
- Is the exact 72-hour boundary case counted as eligible according to the **exact hypothetical policy**?
- If only one of the three boundary cases flips its conclusion, could the cause be the comparison operator, timezone, or fixture data?
- Are coupled test cases assigned to splits by `scenarioFamilyId`?

**Verification tip:** before running the model, use an independent time and fixture checker to confirm expected answers. Only then run the application, compare each decision, and inspect traces on failures.

## 14. Pre-Freeze Checklist for the Case Suite

- [ ] Common tasks truly appear in the dataset rather than picking only convenient examples.
- [ ] A coverage target matrix exists across tasks, risks, data quality, states, and interaction types.
- [ ] Every key threshold rule is tested before/at/after the threshold or on both sides of a branch.
- [ ] Timestamps, timezones, precision, and inclusive/exclusive threshold rules are explicitly defined.
- [ ] Missing-data cases distinguish missing input, missing field, not found, timeout, unauthorized, and missing document.
- [ ] Reference states both **what is known** and **what must not be inferred**; criteria score the right behavior per missingness type.
- [ ] RAG scores retrieval separately when needed; missing-source cases do not hide retriever failures.
- [ ] Tool calling has reproducible fixtures, full traces, and hard gates for unauthorized side effects.
- [ ] Related boundary/counterfactual cases carry a group ID for governance and leakage-free splitting.
- [ ] Group scores, coverage rates, high-risk case counts, and hard-gate violation counts are reported.
- [ ] Dataset, policies, models/prompts, pipeline, and rubrics are versioned for regression comparisons.
- [ ] Metrics, traces, tokens/cost, and latency are attached to each result for root-cause investigation.

**Conclusion:** an evaluation dataset has real value when common questions prove the system serves core needs, boundary cases prove it enforces rules accurately, and missing-data cases prove it respects the limits of evidence. Combining all three groups with retrieval checks, tool-call verification, and observability catches quality regressions in Spring AI applications that an overall average score easily misses.
