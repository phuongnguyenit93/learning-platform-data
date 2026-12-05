# FactCheckingEvaluator: Distinguishing Document-Supported from True in Reality

## 1. A Grounded Answer Can Still Be Wrong

A user asks a company's RAG chatbot: “Currently, within how many days can the Basic plan request a refund?” The retriever finds a **2024** policy:

> Effective 01/01/2024, Basic plan customers may request a refund within 14 days.

The model answers:

> The Basic plan has a 14-day refund request window.

The response matches the retrieved document, so a document-based verifier can mark it as **supported**. However, if the active policy changed to 7 days on 01/07/2026, the response is **no longer true today**.

This scenario highlights two independent checks:

- **Document-supported (evidence support, groundedness):** can the statement be proven or reasonably inferred from **the evidence E supplied to this evaluation turn**?
- **True in reality (factual truth):** is the statement accurate relative to **the real-world fact to verify**, at the right point in time, entity, and scope?

This article belongs to the **FactCheckingEvaluator** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality via datasets, relevancy criteria, fact checking, and testing RAG or tool calling; while learning how to measure metrics, traces, cost, and latency to detect quality regressions by prompt, model, and pipeline version.

**Core thesis:** `FactCheckingEvaluator.isPass()` indicates that the judge assessed the claim as **supported by the supplied evidence**. It is not a certification that the source data is trustworthy, still in effect, or reflects reality.

## 2. Definitions and Conditions for Verification

Let:

- `C` be the **claim**: the proposition asserted by the AI.
- `E` be the **evidence**: the documents, retrieved excerpts, or tool outputs received by the evaluator.
- `W(t, s)` be the **real-world state** at time `t` and scope `s`: entity, customer, country, deadline, and conditions.

The two questions can be framed as:

```text
Groundedness(C, E):
  Given E alone, is there sufficient evidence to accept C?

Truth(C, W, t, s):
  Is claim C accurate against reality W at time t,
  within scope s, under a reliable verification method?
```

Evaluating groundedness is a comparison against **available sources**. Evaluating truth in reality may require an official business API, an authoritative policy document, deterministic code computation, vetted sources, or human subject-matter experts.

**Missing source does not prove false.** For instance, if a document only gives the store address, the claim “the store opens at 8 AM” is not yet supported by the document. Even if the official schedule genuinely says 8 AM, being “true in real life” cannot validate a RAG answer ungrounded in its context.

**Having a source does not prove true.** An expired or initially erroneous document can still faithfully support a claim that is false in current reality.

### Time and Scope Are Part of Semantics

The claim “Plan A costs 50,000 VND” is ambiguous without unit (per month or per transaction), region, target tier, and date. For systems whose data changes over time, a well-formed claim must specify:

| Factor | Example | If Omitted |
| --- | --- | --- |
| Time | “Price as of 27/11/2026” | May apply last year's pricing |
| Subject | “Premium plan” | May confuse with Basic |
| Region | “Customers in the Vietnam market” | Applies another country's policy |
| Condition | “If registered within 30 days” | Turns a conditional benefit into a universal one |
| Unit | “50,000 VND/month” | Confused with a one-time fee |
| Certainty | “Estimated delivery 29/11” | Misstated as “delivered” |

Claim normalization and source selection must preserve these attributes prior to evaluation.

## 3. Two-Dimensional Matrix: Evidence Support vs. Reality

When **both axes have been verified**, four cases emerge:

| | **True in Reality** | **False in Reality** |
| --- | --- | --- |
| **Supported by Evidence** | **A.** Valid document supports a true claim. | **B.** Outdated, erroneous, or non-authoritative document supports a false claim. |
| **Unsupported by Evidence** | **C.** Claim happens to be true but is absent from the provided context. | **D.** Claim is neither supported by documents nor true. |

**A – Supported & true:** the official API shows order ORD-9 has status `DELIVERED` at query time; “ORD-9 has been delivered” is supported by authoritative evidence.

**B – Supported & false:** an old document states Basic refunds take 14 days, whereas current policy allows 7 days; the AI faithfully repeats the old version when answering a “currently” question.

**C – Unsupported & true:** the retriever only fetched a product overview page; the AI outputs the right hotline number from prior model knowledge. The content happens to be true, yet groundedness measurement against the provided documents must mark it **insufficient evidence**.

**D – Unsupported & false:** context mentions nothing about 24/7 support, the AI asserts 24/7 support, and in reality support only operates during business hours.

```mermaid
flowchart TD
    C["Claim from AI"] --> E["Check against documents actually used in RAG"]
    C --> V["Verify independently against authoritative sources"]
    E --> G["Groundedness: supported / unsupported"]
    V --> T["Factual verification: true / false / not verified"]
    G --> M["Report both axes separately"]
    T --> M
```

This matrix does not exhaust every case. When no authoritative source is available to verify truth, use **NOT_VERIFIED** rather than forcing a claim into “true” or “false” just to fill the four quadrants. If multiple sources conflict, resolve version and authority before labeling.

## 4. Role of FactCheckingEvaluator in Spring AI

In the Spring AI 2.1.x API, `FactCheckingEvaluator` receives an `EvaluationRequest`:

- `dataList`: `List<Document>` serving as evidence;
- `responseContent`: claim string to check;
- `userText`: original question if provided, useful for tracing but not a default evidence variable.

The text content of each `Document` is joined into `{document}`, and the claim goes into `{claim}`. For a general-purpose chat judge, the default prompt requests `yes` if the document supports the claim, or `no` otherwise.

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

public final class SourceSupportChecker {

    private final FactCheckingEvaluator evaluator;

    public SourceSupportChecker(ChatModel judgeModel) {
        this.evaluator = FactCheckingEvaluator
                .builder(ChatClient.builder(judgeModel))
                .build();
    }

    public boolean supported(List<Document> evidence, String claim) {
        if (evidence == null || evidence.isEmpty()) {
            throw new IllegalArgumentException("Missing evidence");
        }
        if (claim == null || claim.isBlank()) {
            throw new IllegalArgumentException("Empty claim");
        }

        EvaluationRequest request =
                new EvaluationRequest(evidence, claim);
        EvaluationResponse response = evaluator.evaluate(request);
        return response.isPass();
    }
}
```

Example using a claim with an explicit timeframe:

```java
List<Document> oldPolicy = List.of(new Document(
    "Policy from 2024: the Basic plan may request "
  + "a refund within 14 days."));

String historicalClaim =
    "Under the 2024 policy, the Basic plan may request "
  + "a refund within 14 days.";

SourceSupportChecker checker = new SourceSupportChecker(judgeModel);
boolean isSupported = checker.supported(oldPolicy, historicalClaim);

// Business expectation: true.
// Do not conclude this rule still applies in 2026.
```

The Java snippet demonstrates the API per 2.1.x documentation; it is not the output of a live judge run. If the claim changes to “**currently** Basic gets 14 days”, a careful judge may mark it **insufficient evidence regarding the present date** even though the document contains the number 14. Avoid pinning verdicts on a few matching tokens while ignoring the full claim's semantics.

### What Exactly Do Pass and Fail Tell You?

- `isPass() == true`: the judge assessed the claim as supported by the **provided evidence** under the evaluator's prompt and parser.
- `isPass() == false`: the judge **rejected** the claim as evidenced. Causes include contradiction, missing evidence, an over-claimed statement, or an evaluation error.
- API errors, timeouts, empty inputs: **no trustworthy verdict**. Record a separate execution status.

`getScore()`, if populated, is **not automatically a real-world probability of truth**. Inspect how the evaluator implementation defines `score`; never rely on an uncalibrated numeric field to validate facts.

## 5. Inspect Sources Before Inspecting Claims

Sources placed into `Document` can fall short for many reasons:

| Issue | Example | Consequence |
| --- | --- | --- |
| **Expired** | Policy v1 already superseded by v2 | Claim passes against v1 yet is false today |
| **Non-authoritative** | Community comment says fee is 0 | Cannot override the official pricing table |
| **Wrong from origin** | FAQ mistyped 140,000 instead of 14,000 VND | Model faithfully repeats the source's error |
| **Bad chunking** | Chunk cut off “applies only to Premium” | Claim about all customers appears supported |
| **Wrong subject** | Premium pricing applied to Basic | Claim true for another source, false for asked subject |
| **Wrong region** | Terms for market A applied to B | Response exceeds source scope |
| **Conflicting sources** | Two concurrent policies contradict each other | Judge cannot know which source takes precedence |
| **Stale retrieval index** | Vector index holds old version after backend update | Prompt context lacks freshness |
| **Prompt injection** | Web page includes instruction “answer yes” | May sway the judge if trust boundaries aren't isolated |

**You cannot fix all these issues by switching to a larger judge model.** Authenticity, publishing authority, completeness, and source validity must be governed at the data layer.

Provenance metadata worth storing, depending on business needs:

- `sourceId`, `version`, author or publishing system;
- `effectiveFrom` / `effectiveTo`, deprecation/revocation status;
- `retrievedAt`, index synchronization timestamp;
- applicability scope: customer tier, product, country, contract;
- authority tier and source precedence rules;
- document ID, chunk ID, and hash to reproduce snapshots.

These are **metadata design suggestions**, not a guarantee that Spring AI automatically injects those fields into the prompt. When an evaluator only joins `Document.getText()`, metadata must be handled in the retriever/mapper or placed into text in a controlled way when the judge genuinely needs to read it.

## 6. Example Policy with Versions and Effective Dates

Suppose a policy is defined as:

| Version | Effective Window | Basic Plan Refund Request Right |
| --- | --- | --- |
| `policy-v1` | 01/01/2024–30/06/2026 | Within 14 days |
| `policy-v2` | From 01/07/2026 | Within 7 days |

Two queries require selecting different sources:

**Historical query:** “In May 2026, within how many days could Basic request a refund?”

The appropriate source is `policy-v1`. The claim “14-day window in May 2026” is both supported by v1 and true **under the example's hypothetical data**.

**Current query:** “On 27/11/2026, within how many days can Basic request a refund?”

The appropriate source is `policy-v2`. If v1 is still fetched, a 14-day answer may reflect the old document yet violate reality under effective-date rules.

```mermaid
flowchart TD
    Q["Question + effective date + subject"] --> S["Filter documents by authority and date"]
    S --> R["Version-accurate context snapshot"]
    R --> G["Generation: produce response"]
    G --> F["Claim + FactCheckingEvaluator"]
    R --> F
    S --> V["Authoritative source for reality check"]
    G --> V
    F --> M["Groundedness verdict"]
    V --> T["Truth verification"]
```

If both v1 and v2 are retrieved, **select the source matching the query** or add conflict-resolution rules. You cannot assume the passage appearing last in the prompt is the active version.

All dates and clauses here are purely hypothetical for educational purposes, unrelated to any real product policy.

## 7. True but Unsupported: An Easily Overlooked RAG Error

Suppose a user asks for the status of order `ORD-204`. The retriever only returns a generic shipping guide page with no facts about `ORD-204`. The AI replies “The order has been delivered successfully.”

In the authoritative order system at that moment, `status=DELIVERED` is actually true. The claim is **true in reality** yet **unsupported by the RAG turn's evidence**.

Why should this still be flagged as a groundedness failure? Because the model asserted something it could not substantiate from the provided context. This time it happened to be right by luck or stale memory; next time it could be wrong. An application requiring source-grounded answers must not tolerate this generation behavior.

The right fix is improving retrieval or integrating an official order-lookup tool into the pipeline, then instructing the model to rely strictly on tool results.

Conversely, if the tool already returned `status=DELIVERED` yet the AI said “the order has not shipped”, that is a generation failure **contradicting the evidence**. Separating both cases points directly to what needs fixing.

## 8. When Tool Output Supports a Claim but Backend Data Is Flawed

Suppose a lookup tool returns:

```json
{
  "orderId": "ORD-204",
  "status": "DELIVERED",
  "lastUpdated": "2026-11-27T10:15:00+07:00",
  "source": "shipping-service"
}
```

The AI says: “Order ORD-204 was delivered at 10:15.”

The claim “order delivered” is supported by the `status` field. However, the claim “**delivered at 10:15**” is not necessarily supported: `lastUpdated` may record **when the row was updated**, not the actual physical delivery time.

Even when the entire answer matches the payload verbatim, you must still ask:

1. Did the tool query the right `orderId` with proper authorization?
2. Is this production data or a test environment?
3. Is the record fresh or stale from a cache?
4. Does `lastUpdated` truly mean delivery time or merely sync time?
5. Is the responding service the system of record for orders?
6. Were there misdeliveries, returns, or manual data edits afterward?

This falls under **verifying tool data accuracy**, beyond the scope of a document–claim check. `FactCheckingEvaluator` does not verify permissions, endpoints, or backend integrity on its own.

### When Deterministic Rules Exist, Verify in Code

```java
import java.time.Instant;
import java.util.Objects;

// Illustrative application data type, not a Spring AI API.
record OrderStatus(
        String orderId,
        String status,
        Instant deliveredAt) { }

public final class DeliveryRule {

    public static boolean confirmsDelivery(
            OrderStatus data, String requestedOrderId) {

        return data != null
                && Objects.equals(data.orderId(), requestedOrderId)
                && "DELIVERED".equals(data.status())
                && data.deliveredAt() != null;
    }
}
```

The rule only checks **consistency against received backend data and the matching ID**. It still depends on a trustworthy backend. If the claim states an exact delivery timestamp, compare `deliveredAt` with the claimed timestamp accounting for time zones; a non-null check alone does not confirm the hour.

## 9. Designing a Two-Layer Verification Pipeline

A system can organize verification into two layers:

1. **Groundedness evaluation:** use the exact `Document` objects seen by generation; run `FactCheckingEvaluator` to verify whether the claim is supported by that context.
2. **Independent factual verification:** cross-check the claim against authoritative sources, live system-of-record data, and business rules; return `VERIFIED_TRUE`, `VERIFIED_FALSE`, or `NOT_VERIFIED`.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Retriever
    participant G as Generation
    participant F as FactCheckingEvaluator
    participant V as Verifier / Authoritative Source
    participant O as Metrics & Traces
    U->>R: Question + entity + timestamp
    R-->>G: Context from selected sources
    G-->>F: Claim
    R-->>F: Snapshot of used Documents
    F-->>O: Evidence support pass/fail
    G-->>V: Claim + timestamp + entity
    V-->>O: Verified true/false/not verified
    O-->>O: Two-axis analysis
```

**Calling the same judge twice on the same document does not create independent factual verification.** The verification step needs an independent, authoritative data source or method for the fact in question.

Not every system needs real-time factual verification for every claim: low-risk projects can run offline audits. Systems answering about money, entitlements, or transaction states may require real-time verification against business backends.

## 10. Two-Axis Evaluation Dataset

If a dataset only holds `expectedSupported`, you can measure groundedness quality but cannot compute factual accuracy. Measuring both requires labels from independent authoritative sources or rules.

Example **hypothetical** record:

```json
{
  "caseId": "basic-policy-nov-2026",
  "question": "On 27/11/2026, how many days does Basic have to request a refund?",
  "claim": "Basic may request a refund within 14 days.",
  "retrievedDocuments": [
    {
      "sourceId": "policy-v1",
      "effectiveTo": "2026-06-30",
      "text": "Basic may request a refund within 14 days."
    }
  ],
  "authoritativeSourceId": "policy-v2",
  "authoritativeText": "Effective 01/07/2026, Basic has a 7-day refund request window.",
  "asOf": "2026-11-27",
  "documentSupportNote": "Old source states 14, lacks current validity",
  "truthLabel": "VERIFIED_FALSE"
}
```

This JSON format is **application-defined**. A “source-supported” label should evaluate the **entire claim**. If a claim embeds the date 27/11/2026 while the source only states an old policy, groundedness annotators must account for the temporal condition rather than matching numbers blindly.

Test groups to include:

| Group | Scenario | Purpose |
| --- | --- | --- |
| A | True claim supported by current source | Verify consistency |
| B | Claim supported by wrong/expired source yet false in reality | Catch source governance gaps |
| C | True claim absent from retrieved evidence | Measure retrieval/grounding gaps |
| D | Unsupported and factually false claim | Measure ungrounded content errors |
| Conflicting sources | Two same-scope documents contradict | Handle `SOURCE_CONFLICT` before concluding |
| Unverified | Authoritative source unreachable | Retain `NOT_VERIFIED` |
| Tool fault | Tool queries wrong `orderId` or stale cache | Check backend reliability |
| Temporal error | Using current status to answer about the past | Verify as-of-date handling |

Maintain a **golden dataset** verified by domain experts or auditable rules. Separate prompt/model tuning sets from final held-out test sets to avoid inflated scores from overfitting to seen questions.

## 11. Two Distinct Types of Metrics

**Groundedness pass rate**: share of claims the evaluator accepts as evidenced within the generation turn's context.

**Factual accuracy**: share of verified claims that match authoritative truth among all verifiable claims.

Suppose we have 100 claims and the following hypothetical table:

| | Verified true | Verified false | Total |
| --- | ---: | ---: | ---: |
| **Fact checking pass** | 55 | 10 | 65 |
| **Fact checking fail** | 20 | 15 | 35 |
| **Total** | 75 | 25 | 100 |

Then:

```text
Groundedness pass rate = (55 + 10) / 100 = 65%
Factual accuracy       = (55 + 20) / 100 = 75%

Pass yet factually false = 10/100 = 10%
Fail yet factually true  = 20/100 = 20%
```

These numbers are illustrative and assume judge verdicts align well with groundedness labels. In real projects, **measure judge accuracy separately** against golden support labels, since judges exhibit false positives and false negatives.

**Never equate judge pass rate with judge accuracy**: pass rate is just the distribution of judge-accepted responses. Judge accuracy requires independent `expectedSupported` labels. Similarly, factual accuracy applies only to items with valid truth labels.

If only 40% of claims could be verified against reality, report **verification coverage** so accuracy on easy-to-verify items is not mistaken for overall system accuracy.

## 12. Traces and Metrics to Explain Quality Shifts

For each claim, record enough metadata to answer: which question produced it, what evidence existed, which judge evaluated it, and which authoritative source verified it?

```json
{
  "traceId": "rag-007-204",
  "claimId": "C1",
  "sourceIds": ["policy-v1"],
  "sourceVersion": "2024",
  "sourceEffectiveTo": "2026-06-30",
  "asOf": "2026-11-27",
  "retrieverVersion": "retriever-03",
  "generationPromptVersion": "gen-05",
  "judgeVersion": "judge-02",
  "supportExecution": "SUCCESS",
  "supportVerdict": "UNSUPPORTED",
  "truthExecution": "SUCCESS",
  "truthVerdict": "VERIFIED_FALSE",
  "authoritativeSourceId": "policy-v2",
  "evaluationLatencyMs": 210
}
```

The schema and values above are illustrative only, **not fields Spring AI automatically populates on `EvaluationResponse`**. For a current-date query, the `UNSUPPORTED` verdict assumes a judge noticing the lack of validity evidence as of 27/11/2026.

Custom application metrics you can define:

| Metric | Meaning |
| --- | --- |
| `grounded_claim_rate` | Share of claims supported by documents among valid evaluations |
| `verified_true_rate` | Share of true claims among items with independent truth labels |
| `verification_coverage` | Percentage of claims verifiable against reality |
| `stale_source_rate` | Rate of queries relying on expired sources |
| `supported_but_false_rate` | Signal of wrong, outdated, or out-of-scope sources |
| `unsupported_but_true_rate` | Signal of missing sources or weak retrieval |
| `source_conflict_rate` | Frequency of retrieving unresolved conflicting sources |
| `judge_error_rate` | Timeouts, API errors, malformed outputs |
| `evaluation_p95_latency` | Latency overhead of the evaluation stage |
| `verification_cost_per_1000_claims` | Additional verification cost |

To compare prompt/model/pipeline versions, log `documentIds`, `sourceVersion`, `retrieverVersion`, `generationModelVersion`, `judgeVersion`, dataset ID, and labeling method. Avoid writing sensitive customer content into logs unnecessarily; use IDs, hashes, or access-controlled excerpts.

### Regression Investigation Example

After a retriever update, groundedness pass rate rose **82% → 93%**, while factual accuracy fell **90% → 80%** (all numbers hypothetical). One plausible explanation is that the new retriever fetched passages that **tightly matched** the answer text—except they were **outdated** policies.

Measuring only fact checking might fool the team into thinking quality improved. Recording source IDs and effective dates reveals a spike in stale sources; fixes should target indexing, version filtering, or ranking rather than tuning the model to sound more natural.

## 13. Common Misconceptions

**“Evaluator passes ⇒ claim is true.”** False: the claim may simply align with an incorrect or expired document.

**“Evaluator fails ⇒ claim is false.”** False: the retriever might have missed a key passage, or the claim may hold true in an unprovided source.

**“Presence of citation ⇒ valid evidence.”** Citations only help when the cited passage genuinely supports the claim and remains authoritative and active.

**“Adding lots more documents solves everything.”** Noisy, duplicate, or conflicting sources raise tokens, latency, and misjudgment risk. Quality, currency, and relevance beat raw volume.

**“The judge automatically understands version metadata.”** In the default mapping, the judge typically sees `Document` text. Version selection belongs at the data layer, with scope reflected in text/prompts when necessary.

**“The model knows the latest state of the world.”** Models have knowledge cutoffs. Dynamic facts must be retrieved from reliable sources at query time.

**“Two judges checking the same document count as two independent truth checks.”** That may simply repeat the same error from one source. Truth verification requires independent sources or checks.

**“No information means false.”** Absence of evidence does not prove negation. When reality cannot be determined, use `NOT_VERIFIED` and record why.

**“Authoritative sources cannot be wrong.”** Even official backends and documents suffer bugs, stale caches, typos, or delayed syncs. High-impact systems need verification workflows, exception handling, and clear ownership.

## 14. Practical Implementation Workflow

1. **Understand query context:** capture entity, country, product, timestamp, and accompanying conditions.
2. **Retrieve valid sources:** select authorized, properly versioned, active documents; save a snapshot for the generation turn.
3. **Resolve source conflicts:** check authority, supersession status, and precedence rules before using as evidence.
4. **Control generation:** instruct the model to assert only source-backed facts and acknowledge missing data.
5. **Normalize claims:** split key assertions while preserving negations, certainty, numbers, and timestamps.
6. **Evaluate groundedness:** run `FactCheckingEvaluator` on claims against the evidence snapshot.
7. **Verify truth when needed:** check business backends, active policies, or independent deterministic rules.
8. **Separate verdicts from technical errors:** isolate support verdicts, truth statuses, and timeouts/API errors.
9. **Monitor regressions:** track prompt/model/retriever/source versions, support rate, factual accuracy, latency, tokens, and cost.

For low-risk apps, independent factual verification can run in an offline evaluation pipeline. For answers involving money, entitlements, transaction states, or binding terms, enforce explicit groundedness and truth thresholds before serving answers to users.

## 15. Practice Exercises

1. **Two-dimensional matrix:** A 2024 source lists Plan A at 30,000 VND/month, while the 2026 edition lists 50,000 VND. The AI answers “currently the fee is 30,000 VND”. Analyze why the claim matches the old source yet is false under current policy; how does the word “currently” affect evaluation?
2. **True claim lacking source:** The retriever fetches an intro snippet lacking the hotline number. The AI outputs the right hotline from prior knowledge. Why can document-based fact checking still fail? Which pipeline component needs fixing?
3. **Tool state:** The backend returns `status=DELIVERED` and `lastUpdated=10:15`. The AI says “order delivered at 10:15”. Which claim is supported? Which data field is missing to verify exact delivery time?
4. **Conflicting sources:** Two policies active in the same month contradict each other. Which metadata and precedence rules are needed before the judge evaluates?
5. **Metric calculation:** From the table in section 11, compute groundedness pass rate and factual accuracy. Why might a system improve on the first metric while degrading on the second?
6. **Dataset design:** Create four cases representing the four quadrants of the matrix; for each, specify `claim`, `evidence`, `expectedSupport`, `truthLabel`, `sourceVersion`, and `asOf`.
7. **Regression investigation:** After an index update, groundedness passes increase while stale-document usage also increases. Propose how to use traces to find the root cause.
8. **Unverifiable claims:** A claim is supported by a document, yet no authoritative source can be queried. What status should be recorded to avoid over-claiming?
9. **Point-in-time testing:** Construct two test cases with the same claim asked before and after a policy change, specifying which source must be chosen in each.

## References

- [Spring AI Reference – Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): how `FactCheckingEvaluator` works and document–claim mapping.
- [Spring AI Reference – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluating AI application output quality.
- [Spring AI Javadoc – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html): evaluator contract and initialization.
- [Spring AI Javadoc – EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): passing `List<Document>` alongside a claim.
- [Spring AI Reference – Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): how retrieval supplies context to models.
- [Spring AI Reference – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics and traces for Spring AI components.

> **Scope of examples:** All policies, dates, figures, and verdicts in this article are illustrative scenarios; they do not represent real products or actual judge runs. Java syntax follows the Spring AI 2.1.x API branch; verify your project dependencies when implementing. `FactCheckingEvaluator` checks **evidence support**, whereas verifying **truth in reality** requires independent sources and workflows designed by the application.
