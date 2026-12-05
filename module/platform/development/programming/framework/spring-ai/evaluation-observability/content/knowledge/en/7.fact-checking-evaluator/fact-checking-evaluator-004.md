# FactCheckingEvaluator: Preparing Single Claims and Multi-Claim Responses

## 1. Context: From Natural Answers to Verifiable Units

In Q&A systems built with Spring AI, users often receive **a response containing multiple assertions**. For example:

> Premium customers may request a refund within 7 days. The Standard plan is also eligible to request a refund. The refund amount will arrive in your account within 24 hours.

Suppose the retrieved source only states:

> Premium customers are entitled to request a refund within 7 days from payment. This policy does not apply to Standard.

Based on that source, only the first sentence is supported; the second sentence is **contradicted**, and the third lacks **sufficient evidence**. If you pass the entire paragraph into a single `FactCheckingEvaluator` call, one `isPass()` value will not reveal which part caused the failure or how to fix the content.

Therefore, before running fact checking, two problems must be solved:

1. **Atomic claim (single claim):** isolate a specific, self-contained statement that can be compared against documents.
2. **Multi-claim response:** decompose the answer into an appropriate set of claims, verify each claim individually, and then aggregate results without losing original context.

This article belongs to the **FactCheckingEvaluator** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality through datasets and criteria such as relevancy, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.

**Key takeaway:** `FactCheckingEvaluator` checks a single claim string against the provided `Document` instances. Identifying, splitting, rewriting, and linking sources for multiple claims is data preparation designed by the application or test harness.

## 2. What Is a Single Claim?

A **claim** is a proposition for which we can ask: “Does the reference document provide sufficient grounds to support this assertion?” A single claim is small enough that its evaluation result reflects **one coherent unit of information**, while preserving the full meaning to verify.

Examples from the refund policy:

| Sentence | Good Single Claim? | Remarks |
| --- | --- | --- |
| “Premium may request a refund within 7 days.” | Yes | One entitlement, one subject, one time condition. |
| “Premium can get a refund within 7 days and receives 24/7 support.” | Should be split | Two distinct entitlements that may receive different evaluation verdicts. |
| “Can I get a refund?” | No | A question, not an assertion. |
| “This service is awesome!” | Usually no | Subjective opinion with no clear factual criterion to check against documents. |
| “I think a refund is probably possible.” | Needs analysis | Contains hedging/uncertainty; must not be rewritten as an absolute assertion. |
| “Order ORD-204 has been delivered successfully.” | Yes | A concrete status verifiable against order lookup tool output. |
| “Standard is not eligible for the refund policy.” | Yes | A negative proposition whose “not” must be preserved. |

Do not treat “the shorter, the better” as the sole rule. The claim “Refunded after 7 days” is short but lacks subject, starting point, and condition. The claim “Premium plan customers may **request** a refund within 7 days **from payment**” is longer yet far easier to verify accurately.

### Three Traits of a Well-Formed Claim

- **Clear unit of verification:** can be matched against one or a small group of relevant evidence passages, making pass/fail reasons explainable.
- **Self-contained context:** states the subject, object, value, unit, and conditions whenever they determine the proposition's truth.
- **Faithful to the source response:** retains bounds, negations, and certainty nuances; never introduces new facts during normalization.

A claim does not have to consist of a single grammatical clause. For example, “If an order is canceled before packing, the shipping fee is refunded” is a conditional assertion; stripping the “if” clause breaks what needs to be checked.

## 3. Classifying Information Before Splitting Claims

An AI response may contain facts, recommendations, speculation, transitions, and polite remarks. Not every string in an answer is a suitable claim for `FactCheckingEvaluator`.

| Information Type | Example | How to Prepare |
| --- | --- | --- |
| Concrete fact | “Product A has a 24-month warranty.” | Create a claim to verify against sources. |
| Conditional rule | “Premium can return items if requested within 7 days.” | Keep the entire condition when verifying. |
| Derived calculation | “12 months at 50,000 VND/month equals 600,000 VND.” | Verify source inputs and calculation; code checks can handle arithmetic. |
| Forecast | “The order will arrive before 18:00 tomorrow.” | Only verify whether current sources support the **forecast**; do not equate a forecast with an occurred event. |
| Opinion | “This plan is the best choice.” | Identify comparison criteria/sources or exclude from factual verification. |
| Recommendation | “You should contact support.” | If grounded in a specific policy, extract the corresponding rule claim; advice generally needs different evaluation criteria. |
| Pleasantry | “Thank you for your question.” | No fact-checking claim needed. |
| Source citation | “According to the FAQ page, returns take 7 days.” | Verify **both content and citation accuracy**, not merely link presence. |

If an answer contains no factual claims, the system should record **no claims to verify**. Do not pass a greeting into evaluation, fail it, and count it as a hallucination.

## 4. Elements That Must Be Preserved During Normalization

Splitting claims often involves rephrasing so each statement stands on its own. This is also where distortions most easily happen.

| Element | Original Sentence | Normalization Error | How to Preserve Correctly |
| --- | --- | --- | --- |
| Subject | “The Premium plan gets a 10% discount.” | “Customers get a 10% discount.” | Explicitly state **the Premium plan**. |
| Verb/modality | “May request a refund.” | “Gets a refund.” | Keep “**may request**”. |
| Effective date | “Applies from 01/07/2026.” | “Always applies.” | Keep the effective date. |
| Bound | “Up to 7 days.” | “Exactly 7 days.” | Keep “**up to**”. |
| Negation | “Does not apply to Standard.” | “Applies to Standard.” | Keep “**not**”. |
| Condition | “Free if order exceeds 500,000 VND.” | “Free shipping.” | Keep the order threshold condition. |
| Metric/unit | “Fee of 50,000 VND/month.” | “Fee of 50,000 VND.” | Keep the **/month** unit. |
| Certainty level | “Estimated delivery on 28/11.” | “Delivered on 28/11.” | Keep the word “**estimated**”. |
| Coreference | “It carries a 24-month warranty.” | “All products carry a 24-month warranty.” | Resolve “it” to the exact entity in context. |

**Special care with negations:** “No document confirms X” differs from “The document confirms X is false”. If the source says nothing about refund turnaround time, the claim “Refunds in 24 hours” has **insufficient evidence**, rather than necessarily being “explicitly refuted by the source”.

For expressions like “today”, “next month”, “already”, “soon”, or “latest”, record the **original timestamp** of the turn and avoid resolving relative dates against the current clock during evaluation replays. For pronouns like “it”, “they”, or “this service”, resolve entities from the original context before splitting.

### When Should You Avoid Splitting Further?

Consider “Premium may request a refund within 7 days **if the service has not been used**”. You must not produce two claims—“Premium may request a refund within 7 days” and “The service has not been used”—and verify them independently: the second turns into an asserted fact, while the first loses its condition. Keeping one conditional proposition intact is much more accurate.

Similarly, “Both conditions A and B must hold to waive the fee” is a **conjunctive** policy that should not be split into two independent entitlements.

## 5. Workflow for Preparing Multi-Claim Responses

A workflow applicable to RAG, tool calling, and evaluation datasets:

```mermaid
flowchart TD
    A["Original response"] --> B["Locate verifiable assertive segments"]
    B --> C["Decompose clauses while keeping conditions and negations"]
    C --> D["Resolve pronouns, time bounds, and units"]
    D --> E["Normalize into self-contained claims"]
    E --> F["Is claim faithful to original response?"]
    F -->|"No"| C
    F -->|"Yes"| G["Assign claimId, original span, and evidence source"]
    G --> H["FactCheckingEvaluator per claim"]
    H --> I["Store verdicts and aggregate at response level"]
```

**Step 1 — Preserve the original.** Store the verbatim generated response along with request ID, prompt/model version, and the exact documents supplied to the model. Never normalize by overwriting the original.

**Step 2 — Identify informative spans.** Mark sentences or clauses containing verifiable propositions. Greetings and formatting labels are not claims. Advice may require separate evaluation criteria.

**Step 3 — Split by evidence independence.** If two clauses can be independently true or false, split them: “A includes a 12-month warranty **and** free shipping” is typically two claims. If the second clause qualifies the first as a condition, keep them together.

**Step 4 — Restore context.** Replace pronouns with explicit subjects and carry over time/unit qualifiers from the original sentence when needed, while never inventing conditions.

**Step 5 — Verify the split.** Use human review or automated checks to ensure all material assertions were retained and no new claims were introduced during rewriting.

**Step 6 — Attach evidence.** Select the appropriate `List<Document>` for each claim; verify access permissions and source versions. In a RAG turn, prioritize the exact sources used to generate the answer.

**Step 7 — Evaluate and aggregate.** Run `FactCheckingEvaluator` sequentially or concurrently per resource policy; store each claim's verdict, error state, latency, and evidence references.

## 6. Step-by-Step Example with a Refund Response

**Policy document:**

```text
Source: refund-policy-v3, effective from 01/07/2026.
Premium plan customers may request a refund within 7 days
from the time of payment.
This policy does not apply to the Standard plan.
```

**AI response:**

> With Premium, you can request a refund within 7 days after payment. Standard can also request a refund. The money will arrive in your account within 24 hours. Thank you for reaching out.

Decomposed into:

| Claim ID | Self-Contained Claim | Expected Business Label |
| --- | --- | --- |
| C1 | “Premium customers may request a refund within 7 days after payment.” | **Supported** |
| C2 | “Standard customers may request a refund under this policy.” | **Contradicted** |
| C3 | “The refund will arrive in the account within 24 hours.” | **Insufficient evidence** |
| — | “Thank you for reaching out.” | Not a claim requiring fact checking |

Applying a policy that **only permits statements supported by documents**, C1 expects `yes`, while C2 and C3 expect `no`. These are **author-defined ground-truth labels**, not actual outputs from executing a judge.

Notice how C1 is not rewritten as “Premium receives a refund in 7 days”: the document only permits a **request**, without guaranteeing payout completion. C3 lacks evidence regarding transfer speed, even if a reader finds “24 hours” plausible.

### Recording Relationships Between Claims and the Original Response

For auditing and debugging, each record should contain at least:

```json
{
  "claimId": "C2",
  "answerId": "answer-204",
  "originalSpan": "Standard can also request a refund.",
  "normalizedClaim": "Standard customers may request a refund under this policy.",
  "documentIds": ["refund-policy-v3"],
  "expectedLabel": "CONTRADICTED",
  "evaluated": false
}
```

This is an **illustrative application-defined data schema**, not a JSON structure mandated by Spring AI. `originalSpan` preserves the raw excerpt so reviewers can audit normalization; `normalizedClaim` is the string sent to the evaluator. `documentIds` points to the evidence snapshot used for that evaluation run. If you store character offsets instead of substrings, standardize encoding, start/end indexing, and Unicode handling.

## 7. Passing Individual Claims to `FactCheckingEvaluator` in Java

Under Spring AI 2.1.x usage, `EvaluationRequest` accepts a `List<Document>` as evidence and a `String` as the content to evaluate. Developers can iterate over prepared claims and invoke the evaluator for each one.

The following example **uses a manually decomposed claim list** to focus on mapping and aggregation. It does not assume `FactCheckingEvaluator` provides an API to automatically split answers:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

// Java 17+; application records, not classes provided by Spring AI.
record ClaimSpec(String id, String originalSpan, String text) { }

record ClaimResult(String id, Boolean supported, String error) {
    boolean completed() {
        return error == null && supported != null;
    }
}

public final class MultiClaimFactChecking {

    private final FactCheckingEvaluator evaluator;

    public MultiClaimFactChecking(ChatModel judgeModel) {
        this.evaluator = FactCheckingEvaluator
                .builder(ChatClient.builder(judgeModel))
                .build();
    }

    public List<ClaimResult> evaluate(
            List<Document> evidence,
            List<ClaimSpec> claims) {

        if (evidence == null || evidence.isEmpty()) {
            throw new IllegalArgumentException("Missing evidence documents");
        }
        if (claims == null || claims.isEmpty()) {
            return List.of(); // No claims to evaluate.
        }

        List<ClaimResult> results = new ArrayList<>();

        for (ClaimSpec claim : claims) {
            if (claim.text() == null || claim.text().isBlank()) {
                results.add(new ClaimResult(
                        claim.id(), null, "EMPTY_CLAIM"));
                continue;
            }

            try {
                EvaluationRequest request =
                        new EvaluationRequest(evidence, claim.text());
                EvaluationResponse response = evaluator.evaluate(request);
                results.add(new ClaimResult(
                        claim.id(), response.isPass(), null));
            }
            catch (RuntimeException ex) {
                // In production systems, record the error category to traces securely.
                results.add(new ClaimResult(
                        claim.id(), null, "EVALUATION_ERROR"));
            }
        }

        return results;
    }
}
```

Applying it to the policy example:

```java
List<Document> evidence = List.of(
    new Document(
        "Premium may request a refund within 7 days after payment. "
      + "This policy does not apply to Standard."));

List<ClaimSpec> claims = List.of(
    new ClaimSpec(
        "C1",
        "With Premium, you can request a refund within 7 days after payment.",
        "Premium customers may request a refund "
      + "within 7 days after payment."),
    new ClaimSpec(
        "C2",
        "Standard can also request a refund.",
        "Standard customers may request a refund "
      + "under this policy."),
    new ClaimSpec(
        "C3",
        "The money will arrive in your account within 24 hours.",
        "The refund will arrive in the account within 24 hours.")
);

MultiClaimFactChecking checker = new MultiClaimFactChecking(judgeModel);
List<ClaimResult> reviews = checker.evaluate(evidence, claims);

boolean allChecked = reviews.size() == claims.size()
    && reviews.stream().allMatch(ClaimResult::completed);

boolean allSupported = allChecked
    && reviews.stream().allMatch(r -> Boolean.TRUE.equals(r.supported()));
```

**How to interpret the results:**

- Each `ClaimResult` maps back to `claimId` and cleanly separates **completed evaluations** from **technical errors**.
- `supported = true` means the judge assessed the claim as supported by the sources.
- `supported = false` merely means the judge rejected the claim under the active prompt and parser; the boolean itself does not distinguish contradiction from insufficient evidence.
- `supported = null` with an `error` indicates an input or judge invocation error and must never be counted as a `no` verdict against the generative model.
- `allSupported` is an **application-defined aggregation rule**: true only when every claim was successfully evaluated and passed. It is not a built-in Spring AI verdict aggregation method.

In production code, add blank-text filtering on `Document` entries, concurrency caps, retries with backoff, quota management, tracing, and source metadata. Avoid printing full sensitive documents or exceptions containing prompts into logs.

### Distinguishing Two Ways of Passing Inputs

```java
// Single claim; suitable once statements have been split.
EvaluationRequest oneClaim =
        new EvaluationRequest(evidence, claims.get(0).text());

// Entire original response; gives one overall verdict,
// but makes it hard to tell which span caused a failure.
EvaluationRequest wholeAnswer = new EvaluationRequest(
        "Is the Standard plan eligible for a refund?",
        evidence,
        "Premium may request a refund within 7 days. "
      + "Standard is also eligible for a refund.");
```

`FactCheckingEvaluator` maps `responseContent` to claim and `dataList` to document. `userText` holds the question, not the evidence source in the default mapping. Use the proper constructor for your library version. These two evaluation granularities serve different purposes, so explicitly state the unit of measurement when comparing metrics.

## 8. When Using a Model to Automatically Split Claims

For long responses, manual splitting does not scale. You can introduce a dedicated processing step (linguistic rules, structured model output, or a hybrid) to **propose** a list of claims.

A design-level specification for a claim extractor:

```text
Task: Decompose the following response into factual statements
that can be verified independently.

Requirements:
- Do not add facts not present in the response.
- Preserve subjects, negations, conditions, certainty levels,
  numbers, units, and timestamps.
- Replace pronouns with entity names only when context is clear;
  if context is ambiguous, mark as ambiguous.
- Ignore greetings, questions, and pure opinions.
- Return a list of {id, originalSpan, normalizedClaim, flag}.
- Do not decide supported/unsupported during the splitting step.
```

**Claim splitting and fact checking are two separate problems.** The claim splitter produces what needs to be checked; the judge determines whether each claim is supported by evidence. Never use the same model's output to auto-generate ground-truth labels and then use them to measure that same model's accuracy.

Example record proposed by a splitter:

```json
{
  "id": "C7",
  "originalSpan": "This plan gets support anytime.",
  "normalizedClaim": "The Premium plan receives support 24 hours a day.",
  "flag": "NEEDS_REVIEW"
}
```

In this example, if context does not confirm “this plan” is Premium or that “anytime” equates to a 24/7 SLA, flag it as `NEEDS_REVIEW`; do not accept the rewrite as an indisputable fact. The `flag` field is an application convention.

### Checks Needed After Automated Splitting

1. **Coverage:** every notable factual assertion in the original response is represented by a claim; no tricky points are dropped.
2. **Faithfulness:** claims do not invent subjects, conditions, numbers, or certainty levels.
3. **Atomicity:** a single claim does not bundle multiple independent statements that might yield conflicting verdicts.
4. **Context completeness:** normalized claims preserve resolved pronouns, timestamps, and conditions.
5. **Deduplication:** equivalent repeated points can be grouped when aggregating metrics, while retaining original span locations if edits are needed.
6. **Source alignment:** each claim points to the specific documents or tool outputs capable of verifying it.

These checks are not performed automatically by `FactCheckingEvaluator`. They belong to the pipeline's data preparation and QA layer.

## 9. Attaching Evidence to Each Claim in RAG

Two common strategies exist:

**(A) Shared evidence set:** use all `Document` instances received by the generative model to evaluate every claim. This closely mirrors “did the response stick to the provided context?” and easily reproduces the original RAG turn.

**(B) Per-claim evidence set:** select relevant passages per claim to reduce noise and token cost. This sharpens judge focus but introduces risk: filtering could **drop critical evidence** or exception clauses. Always log the selected source subset and evaluate source-matching quality separately.

```mermaid
flowchart LR
    Q["User question"] --> R["Retriever"]
    R --> Docs["Documents used for generation"]
    Docs --> Gen["Generation"]
    Gen --> Ans["Multi-claim response"]
    Ans --> Split["Claim preparation"]
    Split --> C1["Claim C1"]
    Split --> C2["Claim C2"]
    Split --> C3["Claim C3"]
    Docs --> Match["Select matching evidence"]
    Match --> E1["Evidence C1"]
    Match --> E2["Evidence C2"]
    Match --> E3["Evidence C3"]
    C1 --> J1["Fact check C1"]
    E1 --> J1
    C2 --> J2["Fact check C2"]
    E2 --> J2
    C3 --> J3["Fact check C3"]
    E3 --> J3
```

Suppose the retriever returns:

- `policy-v2`: 2025 policy allowing Standard refunds.
- `policy-v3`: policy effective from 2026, not applicable to Standard.
- `shipping-faq`: unrelated shipping terms.

Passing all three into the prompt without effective dates or source priority may cause the judge to misread the claim–evidence relationship. The pipeline must identify authoritative versions and avoid mixing expired data. **The documents the judge sees are only as good as upstream retrieval and source selection.**

### Claims About a Source Differ from Claims About Reality

“The FAQ page says Standard gets a refund” is a claim about **the content of an FAQ page**. “Standard gets a refund” is a claim about **actual entitlement**. The two sentences can yield different conclusions, especially when an FAQ page is outdated. During normalization, never strip “The FAQ page says” if that attribution is part of what is being asserted.

## 10. Tool-Calling Scenarios: From Machine Output to Claims

In tool-calling flows, the evidence source may be an API response:

```json
{
  "orderId": "ORD-204",
  "status": "SHIPPED",
  "estimatedDelivery": "2026-11-29",
  "shippingFee": 0
}
```

Suppose the model writes:

> Order ORD-204 has been delivered successfully. The shipping fee is 0 VND. Estimated delivery is 29/11/2026.

Claims to verify:

| Claim | Relation to Tool Output | Expectation |
| --- | --- | --- |
| “ORD-204 has been delivered successfully.” | `SHIPPED` means dispatched/in transit, not `DELIVERED`. | **Unsupported** |
| “Shipping fee for ORD-204 is 0 VND.” | `shippingFee=0` directly supports this, assuming VND units and trusted payload. | **Supported** |
| “Estimated delivery time for ORD-204 is 29/11/2026.” | `estimatedDelivery` supports the **estimated** nature. | **Supported** |
| “ORD-204 is guaranteed to be delivered on 29/11/2026.” | Not proven by an estimated ETA. | **Unsupported** |

The application must convert tool outputs into a `Document` whose text clearly states source, ID, units, and timestamps. Never let a formatter silently translate `SHIPPED` into “delivered”. For nested JSON fields, preserve object relationships; a monetary amount from order A must never be attributed to order B.

Crucial limitation: `FactCheckingEvaluator` can check **whether a statement aligns with the provided tool output**, but it does not prove the tool called the right endpoint, held proper permissions, ran at the right time, or received accurate backend data.

## 11. Aggregating Multi-Claim Results

An answer might contain three claims: two supported, one unsupported. Choose an aggregation rule aligned with your goals, while always preserving per-claim results for root-cause tracing.

| Policy | Calculation | When Useful |
| --- | --- | --- |
| **All claims supported** | Overall pass only when **every verifiable claim** passes with no evaluation errors. | Policy content or answers requiring strict source adherence. |
| **Supported claim ratio** | Passed claims / validly evaluated claims. | Tracking quality trends or dashboards. |
| **Weighted claim score** | Score weighted by predefined risk level of each claim. | Monetary figures and legal terms outweigh generic descriptions. |
| **Critical claim gate** | If any critical claim is unsupported, flag the response for review. | High-impact workflows such as entitlement conditions or mandatory deadlines. |
| **Human review** | Escalate conflicting sources, missing data, or unstable judge verdicts to human reviewers. | Decisions requiring explainability and accountability. |

Example with 4 claims returning `true, true, false, true`:

```text
validClaims = 4
supportedClaims = 3
supportedRatio = 3 / 4 = 75%
allClaimsSupported = false
```

If the fourth claim timed out, mark the response **partially evaluated** and report the valid subset (e.g., 2/3) rather than counting a timeout as an `unsupported` claim.

One statistical nuance to watch: longer answers with more claims create more opportunities to fail. Consequently, **per-claim pass rate** and **per-answer full-pass rate** measure different aspects; do not compare them directly if answer lengths or splitting strategies change.

Furthermore, if a claim splitter misses three false assertions, the pass rate on the remaining claims will appear artificially high. Always monitor **extraction coverage** alongside fact-checking accuracy.

## 12. Designing Test Data for Single and Multi-Claim Verification

A thorough test suite should cover:

| Group | Test Case | Pass Condition |
| --- | --- | --- |
| Single valid claim | Paraphrasing a given policy | Claim recognized and passes judge. |
| Single negative claim | “Does not apply to Standard” | Negation sign preserved during normalization. |
| Two independent claims | 12-month warranty and free shipping | Split into two claims since verdicts may differ. |
| Tightly bound condition | “Free if order exceeds 500,000 VND” | Condition kept inside the same claim. |
| Pronoun chain | “Product A has a warranty. It lasts 24 months.” | “It” resolves cleanly to Product A's warranty duration. |
| Relative time | “Delivered tomorrow” in a saved chat session | Uses original session timestamp or flags ambiguity. |
| Long multi-point sentence | One false claim mixed among true claims | Partial truth must not let the whole sentence pass. |
| Pleasantry | “Thank you” | Does not generate a fact-checking claim. |
| Missing source | No relevant documents | Marked insufficient evidence, no invented facts. |
| Conflicting sources | Two policies with different effective dates | Selects active version or requires conflict handling. |
| Tool output | `status=SHIPPED` and `estimatedDelivery` | Distinguishes delivered from estimated delivery. |

Datasets should store **original response, human-verified golden claim list, claim spans in original text, evidence, Supported/Contradicted/Insufficient evidence labels, and source versions**. This enables evaluating **two separate layers**:

1. *Claim extraction* quality: coverage, faithfulness, and atomicity.
2. *Fact checking* quality: ability to distinguish document-supported from unsupported claims.

To track judges or prompts over time, freeze both the golden claim set and the evidence. Changing the claim splitter and judge simultaneously makes it hard to attribute metric shifts.

### Key Metrics to Track

- **Claim extraction recall:** among human-annotated factual propositions, how many were retained by the splitter?
- **Unsupported detection recall:** among truly unsupported claims, how many did the judge mark `no`?
- **False alarm rate:** among truly supported claims, how many did the judge mark `no`?
- **Per-answer all-supported rate:** proportion of answers where all evaluated claims pass, counted only over completely evaluated turns.
- **Claims per answer:** number of claims per response; clarifies how answer length drives failure frequency.
- **Evaluation latency and cost:** total time, tokens, and monetary cost as claim counts grow.

Always report denominators explicitly. For example, “90% of claims pass” differs from “90% of answers fully pass”, and both depend on both judge quality and claim splitting quality.

## 13. Tracing, Metrics, and Operational Risks

In a RAG system, each claim should link back to the request that produced it and the evidence documents used. A suggested record:

```json
{
  "traceId": "rag-204",
  "answerId": "a-204",
  "claimId": "C2",
  "originalSpan": "Standard can also request a refund.",
  "normalizedClaim": "Standard customers may request a refund under this policy.",
  "documentIds": ["refund-policy-v3"],
  "generationModelVersion": "gen-v5",
  "extractorVersion": "claim-extractor-v2",
  "judgeModelVersion": "judge-v3",
  "factCheckPromptVersion": "factcheck-yesno-v1",
  "result": "NOT_SUPPORTED",
  "evaluationLatencyMs": 230
}
```

This is **illustrative application-designed data**, not a default Spring AI payload or live measurement. In deployment, enforce access controls and avoid storing verbatim sensitive documents or confidential text unnecessarily. Store source IDs, evidence hashes, and sanitized excerpts instead.

Watch out for a common failure mode: after updating a generation prompt, **average claims per answer increase**. Even if per-claim accuracy stays flat, the per-answer full-pass rate can drop simply because responses contain more propositions. Viewing only the aggregate pass-rate dashboard might mislead operations into thinking “retrieval degraded”. Traces capturing claim counts, individual claim contents, sources, and extractor versions distinguish:

- **Retrieval changed:** input evidence differs or drops a critical passage.
- **Generation changed:** number of claims or phrasing changed.
- **Claim extraction changed:** a sentence was split differently or lost a condition.
- **Judge/prompt changed:** identical document–claim pair yields a different verdict.
- **Runtime failure:** timeouts, token limits, quota exhaustion, or oversized documents.

Do not run synchronous fact checking on every claim of every real-time request if it exceeds your latency budget. Check critical claims in real time, verify everything in an offline pipeline, or sample traffic for monitoring. Bound concurrent judge calls to respect quotas, and implement explicit timeouts and error logging.

## 14. Mistakes to Avoid

**Splitting mechanically on periods.** A single sentence may contain multiple claims joined by “and”, or one claim may span dependent sentences. Punctuation-based splitting often strips subjects or conditions.

**Altering commitment strength when splitting.** “May”, “estimated”, “at least”, “no more than”, and “unless” are core parts of a claim, not filler words to trim for readability.

**Discarding the original sentence.** When a rewritten claim fails, lacking `originalSpan` makes it nearly impossible to tell whether the error originated in the generative model or the claim splitter.

**Passing the user's question as the document.** A question does not prove a policy. In the standard `FactCheckingEvaluator` mapping, evidence goes into `dataList` and the claim goes into `responseContent`.

**Lumping unsupported claims with technical errors.** If the judge times out or returns malformed text, log the error explicitly for inspection and retry; never interpret it as negative evidence.

**Assuming all multi-claim inputs aggregate the same way.** A sentence with three independent claims and a policy with three tightly coupled conditions behave differently. Decomposition must follow semantic structure and verification goals.

**Evaluating against newly re-retrieved sources after generation.** A fresh retrieval set can differ from the generation snapshot, causing metrics to misrepresent the original turn. Persist the exact documents seen at generation time.

## 15. Self-Practice Exercises

1. Given the document: “Plan A includes a 24-month warranty if registered within 30 days of purchase.” The AI replies: “Plan A has a 24-month warranty and customers can register anytime.” Produce self-contained claims, then identify which part is supported and which is missing/contradicted.
2. A response states: “Order shipped yesterday, estimated delivery tomorrow, and guaranteed free shipping.” The tool returned `status=SHIPPED`, `estimatedDelivery=2026-11-29`, `shippingFee=null`. Identify the three claims and what data is missing to evaluate them.
3. Explain why splitting “Shipping is free only if the order exceeds 500,000 VND” into “Shipping is free” and “The order exceeds 500,000 VND” is semantically invalid.
4. A system evaluates 100 responses, each containing 3 claims. 270 claims are supported and 30 are unsupported, with 20 unsupported claims spread across 20 different responses. Compute the supported claim ratio and per-answer full-pass rate, assuming zero judge errors and complete extraction.
5. Design a `ClaimSpec` record capable of tracing the original span, evidence sources, effective date, and extractor version. Specify which fields should be masked when writing production logs.

## References

- [Spring AI Reference – Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): supplying documents, claims, requests, and configuring `FactCheckingEvaluator`.
- [Spring AI Javadoc – EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructors accepting `List<Document>` and response text to evaluate.
- [Spring AI Javadoc – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): evaluation interface and factory/builder in the corresponding version.
- [Spring AI Reference – Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): concepts for evaluating AI responses against quality and source-grounding criteria.

> **Note:** Java examples illustrate evaluation design based on the Spring AI 2.1.x API; initialization patterns and packages may vary across versions. This document presents design guidance and illustrations, not test results from running a specific judge. Claim splitting, normalization, and verdict aggregation must be verified independently on your application's actual data.
