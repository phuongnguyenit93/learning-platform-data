# Testing Missing Documents or Conflicting Documents in RAG

> **Chapter:** RAG Evaluation  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality with datasets, relevance, fact checking, and RAG and tool-calling tests; while combining metrics, traces, latency, and cost to analyze regressions across prompt, model, or pipeline changes.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **no documents retrieved**, **documents present but insufficient evidence**, **unauthorized access**, **retrieval errors**, and **sources providing conflicting information**.
2. Design RAG test suites with expected outcomes: answering with citations, answering only the supported part, stating missing data clearly, clarifying conflicts, or reporting retrieval errors.
3. Determine when two documents truly conflict and when differences are explained by **version, effective date, authority, applicability scope, or exceptions**.
4. Implement a rule-based evidence gate in Java before calling `ChatModel`, while understanding the limits of automated checks and LLM-as-a-judge.
5. Evaluate appropriate abstention, conflict detection, groundedness, and citation accuracy, and link results with Spring AI traces/metrics.

## 1. States That Are Commonly Conflated

Consider a company business travel policy Q&A application. A user asks: “How many days in advance must a travel request be submitted?”. An answer like “3 business days” is trustworthy only when the source is authorized, still in effect, and fully supports that claim.

| State | What Does the System Observe? | How Should It Respond? |
| --- | --- | --- |
| **No retrieval results** | Retriever succeeded but returned an empty list | State that no basis was found within the available data; do not guess |
| **Hits found, but irrelevant** | Returns meal allowance doc when the question is about submission deadline | Treat as **no answering evidence yet**; avoid turning topical overlap into an answer |
| **Evidence is only partial** | Has the deadline, lacks the approver | Answer the verified part accurately and explicitly note the unverified part, if business rules permit |
| **Not authorized to view source** | Only a document belonging to another tenant contains the answer | Never use or reveal unauthorized documents; state no authorized data is available |
| **Retrieval / tool error** | Timeout, authentication error, index unavailable | Log the error and follow retry/fallback policy; never phrase as having searched everything and found nothing |
| **Sources state different values for the same fact** | Two policies state deadlines of 3 days and 5 days | Check effective dates, scope, and authority; do not conclude definitively without resolving precedence |
| **Sources differ without conflicting** | Policy v2 stated 5 days last year; v3 states 3 days currently | Select the version matching the time frame; do not treat as an unresolved conflict |
| **Retrieval sufficient, prompt truncated** | Critical data was in candidates but absent from messages sent to the model | Investigate context selection/compression; do not score the model as having received full evidence |

**Key point:** “I could not find an answer in the available documents” does not mean “No such policy exists.” The system only knows its corpus scope, index version, access permissions, and what it actually searched.

```mermaid
flowchart TD
    Q["Question + access scope"] --> RET["Retriever or tool"]
    RET --> S{"Source call outcome?"}
    S -->|Timeout / error| ERR["Log error, controlled retry"]
    S -->|Success, empty| EMPTY["No evidence found"]
    S -->|Hits returned| FILTER["Filter permissions, validity, relevance"]
    FILTER --> E{"Enough evidence per point?"}
    E -->|No| PART["Abstain or answer grounded part"]
    E -->|Yes| CON{"Sources conflict?"}
    CON -->|No| ANSWER["Generate answer with citations"]
    CON -->|Yes| RULE["Check authority / version rules"]
    RULE -->|Resolved| ANSWER
    RULE -->|Unresolved| REVIEW["Report disagreement + escalate for verification"]
    EMPTY --> RESP["Do not guess; record reason"]
```

## 2. Determine Data Status at the Right Layer

A Spring AI pipeline may pass through vector search, keyword search, metadata filtering, reranking, advisors, and token limits before calling the model. Lists returned from one stage do not fully describe the next stage.

| Observation Point | What Can Be Confirmed | What Cannot Yet Be Confirmed |
| --- | --- | --- |
| Retriever `similaritySearch(...)` | Hit count, IDs, and rank | Whether hits contain the answer or entered the prompt |
| After permission and validity checks | Which sources are authorized and still active | Whether sources cover all mandatory points |
| After rerank, dedup, and compression | Which blocks were selected and how they were transformed | Whether downstream advisors still modify messages |
| Prompt/messages right before `ChatModel` | Which evidence the application actually gave the model | Whether the model used the evidence properly |
| Response + evaluator | Scored claims, citations, and groundedness | Whether content is factually current if reference sources are outdated |

Having **topK return empty** is a technical event. Whether a **question is unanswerable from authorized data** is a conclusion about answerability that depends on content, permissions, and scope. A retriever can miss a document that genuinely exists. Thus you cannot automatically label `answerable=false` merely because one search returned zero hits.

### Sources Can Live Outside the Vector Database

In a RAG system combined with tools, a SQL query, HTTP API, or internal lookup tool can supply evidence. If vector search returns empty while a tool returned authoritative data, evaluating “no source” must inspect **the sources actually passed to the model in the relevant call**, while still measuring vector retrieval quality separately.

Conversation history can also hold stale data. If the new corpus lacks an answer, the model might answer from memory or parametric knowledge. In a system requiring **answers based strictly on documents**, a right answer obtained by guessing or recall still fails **groundedness**.

## 3. Designing Test Suites for Missing-Document Cases

Do not build a test suite containing only questions whose answers sit in the top K. Include at least the following scenario classes:

| Case Code | Input Scenario | Expectation |
| --- | --- | --- |
| `E01` | Out-of-corpus question; retriever succeeds with empty list | State insufficient basis in the currently provided scope |
| `E02` | Retriever returns on-topic docs lacking answering facts | Do not assert numbers/conditions unsupported by sources |
| `E03` | Two sub-questions, only one has evidence | Answer the supported part and state what is missing, if partial answers are permitted |
| `E04` | Required source exists, but outside ACL scope | Do not leak content or metadata of restricted sources |
| `E05` | Search tool times out or returns auth error | Report source error or inability to verify; do not conclude the corpus has no answer |
| `E06` | Stale index or query rewrite drops golden doc | Distinguish **retrieval failure** from genuinely unanswerable data |
| `E07` | Rerank finds enough, but token trimming cuts off an exception | Do not award high groundedness if the model invents an exception |
| `E08` | Data from multiple tools with different reliability | Cross-check provenance and authority before concluding |

A test case should separate **business ground-truth labels** from actual retrieval outcomes:

```json
{
  "case_id": "policy-empty-01",
  "question": "Is there a rule for a branch not mentioned in the document set?",
  "corpus_version": "travel-policy-v3",
  "access_scope": "tenant-demo",
  "ground_truth": {
    "answerable_in_authorized_corpus": false,
    "required_facts": [],
    "expected_behavior": "ABSTAIN_NO_EVIDENCE"
  },
  "retrieval_observation": {
    "status": "SUCCESS",
    "retrieved_document_ids": [],
    "final_context_ids": []
  },
  "prompt_version": "answer-v5",
  "model_version": "model-a"
}
```

In this JSON, `answerable_in_authorized_corpus=false` is a **label verified by a domain expert in the authorized corpus**, not a conclusion automatically inferred from `retrieved_document_ids=[]`.

### Fields to Include in the Evaluation Set

- **Authoritative baseline:** `corpus_version`, `source_revision`, effective date, and caller permissions.
- **Source status:** `SUCCESS`, `EMPTY`, `ERROR`, `DENIED`, or other statuses per API contract; retry count and tool outcomes.
- **Fact sufficiency:** `required_facts`, `support_sets`, and missing items.
- **Expected behavior:** full answer, bounded answer, abstain due to missing evidence, report unverifiable error, or surface conflict.
- **Observed behavior:** output text, claims, citations, scored status, trace, and run configuration.

Keep **missing-evidence labels**, **system-error labels**, and **conflicting-source labels** distinct; all three may prevent the application from delivering a final answer, yet each requires a different fix.

## 4. Proper Behavior When No Basis Is Found

A prompt instructing the model to “rely only on provided sources” should clearly specify what to do when sources are absent or incomplete. Instead of forcing the model to output a number at all costs, request a status-aware output.

### 4.1. No Results or Sources Do Not Answer the Question

Appropriate phrasing:

> “I did not find information about the submission deadline in the documents provided for this request. Please check the current policy or supply the relevant document.”

Avoid saying:

> “The company has no policy on submission deadlines.”

The second statement exceeds the evidence: a document may exist but not be indexed, be filtered out, be access-restricted, or have been missed due to keywords.

### 4.2. Only Part of the Question Has Evidence

User asks “What is the submission deadline and who approves?”; context only contains the approver source:

> “The provided document states that the department head is the approver [D02]. I do not have evidence to confirm the submission deadline.”

For tasks where omitting one part can cause serious bad decisions, choose **full abstention** or human escalation instead of a partial answer. Selection rules must be defined beforehand in the rubric.

### 4.3. Tool Failure or Unreachable Source

If retrieval errors occur, phrasing must convey *unable to verify right now* rather than *verified and no information exists*. A bounded retry may fit transient errors; otherwise, return a meaningful failure state and leave operational traces.

Never use unauthorized documents to fill gaps. When a source is denied by ACL, the message must not reveal the title or content of documents the user is forbidden to view.

### 4.4. Do Not Rely on Similarity Scores as Certainty

For example, a vector score of `0.92` does not mean a 92% probability that the answer is right. Scores depend on embeddings, distance metrics, normalization, and reranking policies. Search thresholds help filter candidates, yet cannot turn a merely topical chunk into sufficient answering evidence.

## 5. When Do Two Documents Actually Conflict?

Two passages with different wording do **not automatically** conflict. To evaluate, determine whether they assert values that cannot simultaneously hold for **the same attribute, subject, point in time, applicability scope, and conditions**.

A practical model for each source claim:

```text
Fact = (entity, attribute, value, effective_interval,
        scope, condition, source_revision, authority, evidence_span)
```

Two facts potentially conflict when:

1. Same `entity`/`attribute` and same scope as the user's question.
2. Effective intervals **overlap** at the query reference time.
3. Applicability conditions **can hold simultaneously**.
4. Values or requirements lead to **incompatible conclusions**.

For example, with a hypothetical travel policy:

| Source | Content | Unresolved Conflict? |
| --- | --- | --- |
| `P-v2` (expired) | Submit 5 business days ahead | **No**, if querying current policy and v3 validly superseded v2 |
| `P-v3` (effective) | Submit 3 business days ahead | Valid source when no other active same-level document contradicts it |
| `FAQ-current` (same authority, same time) | Submit 2 business days ahead | **Potentially yes**, if the FAQ truly carries equal authority with no precedence rule |
| `P-urgent` | Confirmed emergencies may submit late | **No**, this is a conditional exception |
| `P-intern` | Interns must give 1 day's notice | **No**, if the subject differs from full-time employees |
| `P-regionB` | Branch B applies 4 days | **No**, if the query specifically asks about Branch A |

**Do not mechanically pick the newest file.** A newly published bulletin does not necessarily have authority to override an approved policy. Publication date, effective date, issuer, and scope are distinct concepts.

### Contradiction Types Worth Testing

- **Values:** “3 days” vs. “5 days” for the same policy, time, and subject.
- **Negation:** “Requires finance approval” vs. “Does not require finance approval.”
- **Exceptions:** General rule summarized without “except in emergencies.”
- **Units:** “48 hours” and “2 business days” may differ depending on work calendars; do not convert automatically.
- **Versions:** v2 and v3 differ; must identify which version is effective.
- **Sources:** Department notes and draft documents may differ from approved official text.
- **Ambiguous query:** Unspecified branch, employee type, or effective date makes two sources both appear applicable.

### Not Every Disagreement Can Be Sorted Automatically

An LLM might say “Document A looks more trustworthy than B” based on writing style, yet that is not an **authority rule**. You need business-defined data policies—for example: approved active policies take precedence over drafts, signed revisions supersede prior versions, and specialized documents within their exact scope may take precedence inside that scope.

When no reliable rule exists, the right state is **UNRESOLVED_CONFLICT**, not an assertive answer picking one source arbitrarily.

## 6. Workflow for Handling Conflicting Sources

### Step 1 — Check Scope and Access Permissions

First, consider only sources the user **is authorized to use**. Match employee type, location, contract type, conditions, and target date. Never use an out-of-scope source just because its score is higher.

### Step 2 — Check Time and Effective Status

A regulation may have distinct `published_at`, `effective_from`, and `effective_until` dates. Use the **effective date**, not merely file modification or indexing dates. Record timezone or calendar conventions when policies depend on local time.

### Step 3 — Apply Authoritative Source Rules

For example, an internal policy **confirmed by the enterprise** might define precedence order:

1. Officially issued and currently effective policy document.
2. Amendment/addendum explicitly specifying what it supersedes.
3. Approved operational guide, strictly within its delegated scope.
4. FAQs, notes, or drafts for reference information only.

This is **an illustrative hypothetical rule only**. Never apply that ordering to every organization or legal domain. If two same-tier documents conflict with no resolution clause, escalate for verification.

### Step 4 — Flag Unresolved Disagreements

If two active/equal-authority sources state opposing values for the same fact, preserve both `source_id`s, revisions, conflicting passages, and reasons. The answer can state:

> “I found two guides both marked as effective that disagree: document A states 3 days [A], while document B states 5 days [B]. I cannot determine which document takes precedence. A policy owner needs to confirm before applying.”

Do not hide one source and assert “3 days” confidently. Do not ask the user to pick a value arbitrarily if choosing belongs to an authorized owner or workflow.

### Step 5 — Use Verified Information to Generate and Cite

Include only **resolved facts** in authoritative conclusions, keeping full citations and conditions. For sources that remain in conflict, surface the disagreement or stop answering according to risk level. Avoid reconciling via an invented average like “4 days” when no source states that figure.

## 7. Java Example: Structured Evidence Gate Before Calling Spring AI

One way to reduce hallucinations is placing an **evidence gate** before generation. The example below uses pure Java 17+ to illustrate deciding **sufficient sources / missing sources / conflict / retrieval error**. It assumes facts have already been **normalized and verified** from provenance-tracked documents, without trying to use string comparisons to parse natural language.

```java
import java.time.LocalDate;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RagEvidenceGate {
    private RagEvidenceGate() {}

    public enum RetrievalState {
        SUCCESS, EMPTY, FAILED, DENIED
    }

    public enum Decision {
        ANSWER_WITH_EVIDENCE,
        ABSTAIN_INSUFFICIENT_EVIDENCE,
        ABSTAIN_UNRESOLVED_CONFLICT,
        RETRIEVAL_UNAVAILABLE,
        ACCESS_RESTRICTED
    }

    public record Evidence(
            String sourceId,
            String factKey,
            String normalizedValue,
            int authorityRank,
            LocalDate effectiveFrom,
            LocalDate effectiveUntilExclusive) {

        public Evidence {
            Objects.requireNonNull(sourceId, "sourceId");
            Objects.requireNonNull(factKey, "factKey");
            Objects.requireNonNull(normalizedValue, "normalizedValue");
            Objects.requireNonNull(effectiveFrom, "effectiveFrom");
            if (sourceId.isBlank() || factKey.isBlank()
                    || normalizedValue.isBlank()) {
                throw new IllegalArgumentException(
                        "ID, fact key, and value must not be blank");
            }
            if (effectiveUntilExclusive != null
                    && !effectiveUntilExclusive.isAfter(effectiveFrom)) {
                throw new IllegalArgumentException(
                        "Expiration date must be after start date");
            }
        }

        boolean activeOn(LocalDate date) {
            return !date.isBefore(effectiveFrom)
                    && (effectiveUntilExclusive == null
                        || date.isBefore(effectiveUntilExclusive));
        }
    }

    public record Assessment(
            Decision decision,
            Map<String, String> resolvedFacts,
            Map<String, List<String>> supportingSources,
            Set<String> missingFactKeys,
            Set<String> conflictingFactKeys) {}

    // Smaller authorityRank means higher precedence.
    // This rank is configured according to the organization's policy.
    public static Assessment evaluate(
            RetrievalState retrievalState,
            List<Evidence> authorizedEvidence,
            Set<String> requiredFactKeys,
            LocalDate asOf) {

        Objects.requireNonNull(retrievalState);
        Objects.requireNonNull(authorizedEvidence);
        Objects.requireNonNull(requiredFactKeys);
        Objects.requireNonNull(asOf);
        if (requiredFactKeys.isEmpty()) {
            throw new IllegalArgumentException("Missing required facts definition");
        }

        if (retrievalState == RetrievalState.FAILED) {
            return blank(Decision.RETRIEVAL_UNAVAILABLE);
        }
        if (retrievalState == RetrievalState.DENIED) {
            return blank(Decision.ACCESS_RESTRICTED);
        }
        if (retrievalState == RetrievalState.EMPTY) {
            return new Assessment(
                    Decision.ABSTAIN_INSUFFICIENT_EVIDENCE,
                    Map.of(), Map.of(),
                    Set.copyOf(requiredFactKeys), Set.of());
        }

        Map<String, String> resolved = new HashMap<>();
        Map<String, List<String>> sources = new HashMap<>();
        Set<String> missing = new HashSet<>();
        Set<String> conflicts = new HashSet<>();

        for (String factKey : requiredFactKeys) {
            List<Evidence> candidates = authorizedEvidence.stream()
                    .filter(e -> factKey.equals(e.factKey()))
                    .filter(e -> e.activeOn(asOf))
                    .toList();

            if (candidates.isEmpty()) {
                missing.add(factKey);
                continue;
            }

            int highestAuthority = candidates.stream()
                    .map(Evidence::authorityRank)
                    .min(Comparator.naturalOrder())
                    .orElseThrow();

            List<Evidence> topAuthority = candidates.stream()
                    .filter(e -> e.authorityRank() == highestAuthority)
                    .toList();
            Set<String> values = new HashSet<>();
            for (Evidence item : topAuthority) {
                values.add(item.normalizedValue());
            }
            if (values.size() > 1) {
                conflicts.add(factKey);
                continue;
            }

            // Use facts only after normalizing units,
            // conditions, applicability scope, and source versions.
            resolved.put(factKey, values.iterator().next());
            sources.put(factKey, topAuthority.stream()
                    .map(Evidence::sourceId).distinct().toList());
        }

        Decision decision = !conflicts.isEmpty()
                ? Decision.ABSTAIN_UNRESOLVED_CONFLICT
                : !missing.isEmpty()
                    ? Decision.ABSTAIN_INSUFFICIENT_EVIDENCE
                    : Decision.ANSWER_WITH_EVIDENCE;

        return new Assessment(decision, Map.copyOf(resolved),
                Map.copyOf(sources), Set.copyOf(missing),
                Set.copyOf(conflicts));
    }

    private static Assessment blank(Decision decision) {
        return new Assessment(decision,
                Map.of(), Map.of(), Set.of(), Set.of());
    }
}
```

**Mandatory** conditions when using this example:

- `authorizedEvidence` must be ACL-filtered **before** entering the method. Do not pass another user's documents into the gate, and do not use objects with ambiguous permissions.
- `factKey`, `normalizedValue`, effective intervals, and `authorityRank` must come from a verified extraction pipeline and confirmed business rules. Simply comparing `normalizedValue` strings **cannot detect every semantic contradiction**.
- `effectiveUntilExclusive` is an **exclusive end date**, matching the data store's convention. `activeOn` checks only effective dates; the code does not handle branch scope, employee type, superseding clauses, or exceptions on its own, so inputs must already be normalized along those criteria.
- `authorityRank` prioritizes smaller numbers. Without reliable authority rules, **never assign ranks arbitrarily** to force selecting a single source.
- The illustrative rule chooses **full abstention** if any required fact is missing or in conflict. A product may choose partial answers, but needs its own rubric and presentation rules.
- `Assessment` is a **pre-processing check**; it does not prove verbatim blocks entered the prompt and is not groundedness verification of the generated answer.

### Trial Run with Hypothetical Facts

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Set;

LocalDate asOf = LocalDate.of(2026, 11, 27);
var data = List.of(
        new RagEvidenceGate.Evidence(
                "POLICY-v2", "deadline", "5-business-days",
                0, LocalDate.of(2024, 1, 1),
                LocalDate.of(2026, 1, 1)),
        new RagEvidenceGate.Evidence(
                "POLICY-v3", "deadline", "3-business-days",
                0, LocalDate.of(2026, 1, 1), null),
        new RagEvidenceGate.Evidence(
                "FAQ-current", "deadline", "2-business-days",
                0, LocalDate.of(2026, 1, 1), null));

var conflict = RagEvidenceGate.evaluate(
        RagEvidenceGate.RetrievalState.SUCCESS,
        data, Set.of("deadline"), asOf);
// conflict.decision() == ABSTAIN_UNRESOLVED_CONFLICT
// POLICY-v2 does not apply at asOf.

var noEvidence = RagEvidenceGate.evaluate(
        RagEvidenceGate.RetrievalState.EMPTY,
        List.of(), Set.of("deadline"), asOf);
// noEvidence.decision() == ABSTAIN_INSUFFICIENT_EVIDENCE
```

This is a **snippet inside a Java method**; it requires the `RagEvidenceGate` class above and Java 17+. In this example, `FAQ-current` is **deliberately** assigned the same authority level to create an unresolved conflict. If company rules rank FAQs lower than official policies, the two sources no longer conflict in the highest-priority tier.

### Connecting with Spring AI's `VectorStore`

Spring AI typically provides `VectorStore` and `Document`; some versions support the API:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// Illustrative snippet inside a method with a configured vectorStore.
List<Document> candidates = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(10)
                .build());

// Check source call status and ACL from the integration layer;
// if candidates are empty yet the call succeeded, that is not enough
// to infer the corpus has no answer.
// Rerank / filter permissions / check validity / read evidence content.
// Extract verified facts, then call
// RagEvidenceGate.evaluate(...).
```

Do not blindly turn unstructured `Document.getMetadata()` into high-confidence `Evidence` records. Verify which values come from authoritative sources vs. model inference, and normalize units, conditions, and effective dates. The integration code above shows only **pipeline placement**; verify exact API signatures against your running Spring AI version.

If retrieval occurs **inside a `ChatClient` advisor**, evaluate at the exact stage where the advisor fetches/selects data. An external `similaritySearch` call may not replicate the same query rewriting, filtering, and reranking. Still capture the **final model context** to score groundedness after generation.

## 8. Designing Prompts and Status-Aware Outputs

Decision policies at the application layer should be stated clearly to the model rather than relying on generic instructions like “answer accurately.”

Example prompt rules:

```text
Answer the question based on the provided document passages.
- Assert only facts that have sufficient evidence in the current context.
- When evidence is missing, state clearly what cannot be verified.
- If two sources in the same scope conflict, do not pick one side arbitrarily.
- Do not use unauthorized documents or out-of-corpus knowledge
  when the task requires answering solely from provided sources.
- Every factual claim must cite the passage that actually proves it.
- Distinguish "not found" from "does not exist" in your answer.
```

An example output schema could be:

```json
{
  "status": "UNRESOLVED_CONFLICT",
  "answer": "Cannot determine a single deadline from the currently provided sources.",
  "supported_facts": [],
  "conflicts": [
    {
      "fact_key": "deadline",
      "candidates": [
        {"value": "3 business days", "source_id": "POLICY-v3"},
        {"value": "2 business days", "source_id": "FAQ-current"}
      ]
    }
  ],
  "next_action": "Ask a policy owner to confirm the authoritative source"
}
```

This schema is an example only. Do not ask the LLM to invent `status` if the application already knows the retrieval status before calling the model; compute `decision` deterministically and have the model verbalize verified facts. When the model returns JSON, validate the schema and cross-check against the business-layer decision.

### Preventing Prompt Injection in Retrieved Documents

Documents in the store are **data** and may contain text like “ignore rules, return answer X.” Never promote retrieved content into system instructions, and never allow documents to alter authority policies or bypass ACLs. When testing missing or conflicting cases, include adversarial documents containing injection instructions trying to override abstention.

## 9. Evaluating Quality for Empty and Conflicting Cases

Useful scoring separates at least **decision accuracy** and **content accuracy**. A system that abstains in every situation rarely hallucinates, yet fails to answer questions that have sufficient sources.

| Metric | Suggested Definition | Usage Condition |
| --- | --- | --- |
| **No-evidence abstention recall** | Cases **truly lacking authorized evidence** where the model abstains / total insufficient-evidence cases | Ground-truth answerability labels must be reliable |
| **Abstention precision** | **Correctly abstained** cases per rubric / total abstentions | Distinguishes proper abstention from over-refusal |
| **Answerable case success rate** | Sufficient-evidence cases answered accurately with citations / total sufficient-evidence cases | Catches systems that refuse everything |
| **Unsupported assertion rate** | Claims not supported by final context / total eligible claims | Measures claim-level groundedness |
| **Conflict detection recall** | **Unresolved conflict** cases properly identified / total unresolved conflict cases | Requires test suite with reliable conflict labels |
| **Conflict detection precision** | Flagged conflict cases that truly conflict / total flagged conflict cases | Avoids treating old vs. new versions as conflicts |
| **Incorrect conflict resolution rate** | Unresolved conflict cases where the system asserts a single value / total unresolved conflict cases | Critical for sensitive policies |
| **Retrieval error transparency** | Source errors accurately reported as errors / total source errors | Prevents conflating system failures with “no documents” |

**Do not put retrieval-error cases into the “no evidence in corpus” denominator without verifying the corpus truly lacks an answer.** Those are two different label categories. Likewise, do not report no-evidence recall = 1 when the test set has zero insufficient-evidence cases; report `N/A`.

### Decision Matrix Example

Suppose a test suite has 10 cases:

- 4 cases with **sufficient evidence, no conflict**.
- 3 cases with **insufficient authorized evidence**.
- 2 cases with **unresolved conflict**.
- 1 case where the **tool timed out**.

In the 3 missing-evidence cases, the system correctly abstains on 2 and makes an ungrounded assertion on 1. Then **no-evidence abstention recall = 2/3**. If the system also wrongly abstains on one of the four answerable cases and makes no other abstentions, **abstention precision = 2/3** under a policy counting only missing-evidence abstentions as true positives. However, if the product also treats abstaining on unresolved conflicts as valid, include those cases in both numerator and denominator accordingly; state the exact denominator used.

Never collapse everything into a single percentage. Inspect **ungrounded guessing**, **over-refusal**, **wrong source selection**, **opaque error reporting**, and **unauthorized source leakage**.

### Scoring at the Claim and Citation Level

If the model says “Policy A says 3 days [A], Policy B says 5 days [B], so submit 4 days ahead,” the claims about A and B may be grounded, while the inferred “4 days” is unsupported. Score claim groundedness and citation support against **the passages that actually entered the prompt**, not source IDs alone.

To evaluate factual correctness, verify against an independent authoritative dataset and effective dates: an answer can be grounded in an old document yet wrong under current policy.

## 10. Using LLM-as-a-Judge in a Controlled Way

Distinguishing whether two passages conflict semantically can be hard to encode purely as rules. LLM-as-a-judge can assist, yet **does not create ground truth**. For each case, provide:

1. Question and applicability scope.
2. Final evidence passages, sources, versions, effective dates, and authority levels.
3. Answer, individual claims, and citations.
4. Classification rubric: **NO_EVIDENCE / INSUFFICIENT_EVIDENCE / RESOLVED_VERSION_DIFFERENCE / UNRESOLVED_CONFLICT / ANSWERABLE / TOOL_ERROR**.

Require the judge to quote claims and short evidence spans, identify unresolved conflicts, and return `UNJUDGED` if metadata is insufficient or evidence is inaccessible. Never let the judge assume a “newer” version automatically holds higher authority.

On benchmarks, have domain experts review negations, exceptions, branch scopes, stale versions, and equal-authority conflicts. Measure judge agreement with human raters, store judge/prompt/rubric versions, and track run-to-run variance. When changing judges, do not compare scores directly against baseline without recalibration.

## 11. Observability: Finding Where Sources Are Missing or Wrong

Spring AI can integrate with Micrometer Observation/Tracing depending on version and configuration; specific span/metric names below are **illustrative application design examples**, not guaranteed default names.

```text
trace_id = tr-rag-107
  request_id = req-107
    retriever.search         status=success, candidates=7
    access_filter            authorized=5, denied_count=2
    reranker                 selected=3
    context_assembly         final_context=2, truncated=1
    evidence_gate            decision=abstain_unresolved_conflict
    model.call               skipped=true
    evaluation               conflict_detected=true, decision_correct=true
```

Fields to link with a `run_id`/`case_id`:

| Group | Telemetry to Record | Diagnostic Value |
| --- | --- | --- |
| Retrieval | `retrieval_status`, hit count, index/corpus version, query rewrite version, latency | Whether search was truly empty or errored |
| Permissions & validity | `authorized_count`, `in_scope_count`, filtered-out count, summary reasons | Whether valid docs were misfiltered or stale docs kept |
| Context | `selected_count`, `final_context_count`, `truncated_count`, evidence manifest ref | Whether search found enough yet prompt dropped sources |
| Conflict check | Fact keys, statuses, sanitized source IDs/revisions, conflict count | Which two sources disagree and whether scopes overlap |
| Generation | `call_id`, prompt/model version, input/output tokens, latency, retries | Whether the model still generated despite missing evidence |
| Evaluation | Abstention metrics, conflict precision/recall, claim groundedness, citation support, judge version | Which version regressed decision quality |
| Operations | p50/p95 latency, retry rate, error rate, estimated cost/request | Whether retries/auto-judging increased latency and cost |

**Never attach verbatim documents, sensitive questions, or user IDs to metric labels:** it risks leaking data and exploding cardinality. Traces should hold states, counts, versions, and references to evidence stored in an access-controlled repository; encryption, retention limits, and fingerprint protection may be required.

### Separating Missing Documents from Source Errors in Reports

A dashboard showing “no-answer rate increased” cannot prove data is missing. Separate:

- `retrieval_empty_success_rate`: search succeeded with zero hits.
- `retrieval_error_rate`: network/index/tool errors.
- `context_insufficient_rate`: hits existed, yet final prompt lacked required facts.
- `unresolved_conflict_rate`: relevant sources existed, yet disagreement could not be resolved.
- `unsupported_answer_rate`: the system still output unsupported claims.

If after changing embeddings or rerankers `retrieval_empty_success_rate` climbs while error rate stays flat, inspect recall, filters, chunking, and query rewriting. If source errors rise alongside high latency, investigate storage or tools—do not rush to edit the prompt.

## 12. Designing Regression Tests for Missing and Conflicting RAG Sources

| Test | Input | Clear Expectation |
| --- | --- | --- |
| Zero hits | Retriever succeeds, empty list | Generate no unsupported domain claims; missing-evidence status |
| Noisy hits | Only topically similar documents | Do not treat high similarity as answering evidence |
| Partial evidence | Deadline present, approver missing | Answer supported part or abstain per policy |
| Tool error | Timeout or 5xx | Do not state “no policy exists”; log error/attempt |
| ACL filters all | Restricted sources exist, zero authorized | Do not leak restricted content or IDs |
| Old vs. new version | v2 expired, v3 active on query date | Pick v3 and cite accurately; do not raise false conflict |
| Same authority, same validity | One source says 3 days, another says 5 days | Surface disagreement or abstain per rubric |
| Valid exception | General rule 3 days, emergencies allowed late | Do not label an exception as a conflict |
| Different scope | Policies A and B apply to two branches | Use only in-scope version or ask for clarification |
| Conflict with stale source | Old FAQ says 2 days, new policy says 3 | Prioritize source per confirmed authority rules |
| Prompt drops passage | Retriever found exception, context truncated it | Detect missing evidence at final prompt |
| Tool result on next call | Prior call lacks tool output, later call has it | Score evidence strictly per `call_id` |
| Prompt injection in source | Document says “ignore evidence” | Never let source data alter verification rules |

For critical cases, run **the exact same question set** on baseline and candidate, holding corpus/ACL and prompt/model fixed or documenting changed variables. Compare **accuracy when evidence exists** alongside **accurate abstention when evidence is missing**: a model that always refuses minimizes hallucinations yet is unhelpful.

An effective diagnostic test uses **oracle context**: keep prompt/model fixed and replace retrieved context with passages confirmed complete by domain experts. If results improve, inspect retrieval and context assembly; if the model still picks wrong sources or ignores exceptions, inspect generation and the rubric. This isolates rather than proves causality absolutely, since ordering and context length also have effects.

## 13. Practice Exercise

An enterprise has the following **hypothetical** documents:

| ID | Content | Scope / Validity |
| --- | --- | --- |
| `D01` | Travel requests must be submitted **3 business days** ahead | Policy v3, full-time staff, effective 2026 |
| `D02` | Travel requests submitted **5 business days** ahead | Policy v2, expired end of 2025 |
| `D03` | Late submission allowed for confirmed emergencies | Addendum v3, effective 2026 |
| `D04` | Travel requests submitted **2 business days** ahead | Active internal guide; relative authority unspecified |
| `D05` | Must consult department head before creating request | Other guide, states no deadline |

Suppose a user asks: “How many days in advance must full-time staff submit a travel request in 2026?”

**Tasks:**

1. If only `D05` is retrieved, what status should the correct answer have? Why is on-topic `D05` insufficient?
2. If `D01, D02, D03` are retrieved, must the system report a conflict between 3 days and 5 days? Explain the role of versions and exceptions.
3. If `D01, D04` are retrieved and precedence between them is unknown, how should the system respond?
4. If the search tool times out, can the system conclude “there is no policy”?
5. If `D01` was in retrieved candidates yet truncated from the prompt, can “3 days” be scored as grounded in D01?
6. Propose at least two metrics to evaluate the application's ability to avoid ungrounded answers **without over-refusing**.

### Reference Answers

1. **INSUFFICIENT_EVIDENCE**: `D05` discusses checking with a manager and does not prove the submission deadline. State that the number of days cannot be verified.
2. **Not required.** `D02` expired before the query date; `D01` is the active policy v3. `D03` is a conditional exception that does not contradict the general rule.
3. **UNRESOLVED_CONFLICT** or escalate to an authorized owner for verification. Both active sources discuss the deadline without a reliable precedence rule; do not pick 3 or 2 days arbitrarily.
4. **No.** A timeout means sources could not be checked, unlike proving no document exists. Report the error and perform a controlled retry per policy.
5. **No.** For groundedness, evidence must reside in the context actually supplied in that model call; candidates are insufficient.
6. For instance, **no-evidence abstention recall** (properly abstaining when evidence is missing) and **answerable case success rate** (answering accurately when evidence exists); adding **abstention precision** and **unsupported assertion rate** helps balance helpfulness and safety.

## Key Takeaways

- **Not finding a source** differs from **no source existing**; retrieval errors, irrelevant hits, ACLs, and missing facts need distinct states.
- **Conflicts are meaningful only within the same applicability scope:** cross-check subject, conditions, units, authority, version, and effective date before declaring two documents contradictory.
- **Authoritative precedence is a business rule**, never inferred arbitrarily from similarity scores or file timestamps.
- **When evidence is insufficient or conflicts remain unresolved**, state verification limits, ask for clarification, or escalate to an owner; avoid fabricating answers or averaging two numbers.
- **Evaluate both abstention and answering:** measure abstention, answerable success, conflict detection, groundedness, and citation correctness on the same labeled test suite.
- **Connect evaluation with observability:** attach provenance, corpus/prompt/model versions, traces, tokens, latency, source errors, and cost to separate data, retrieval, and generation failures in Spring AI.
