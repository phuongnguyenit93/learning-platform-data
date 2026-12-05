# Exceeding the Context Window or Losing Evidence During Token Truncation

A RAG application may retrieve the right documents yet still return an incomplete, wrong, or uncited answer because the final prompt exceeds the context window limit. When that happens, the application, framework, or provider may reject the request, silently truncate part of the input, or leave too few tokens for the response. A subtler bug is when the prompt is accepted yet critical evidence was dropped during context selection or placed in a position the model struggles to use.

In the **SPRING_AI_RAG** module, context window management must be treated as a budget and evidence-preservation problem. The application must count tokens across the entire request, reserve space for output, select context based on how well it supports the question, preserve claim-to-source relationships, and verify the final prompt before calling the model. When missing evidence is detected, the system must determine whether it is a retrieval bug, a context-truncation bug, or a model limit in order to choose the right fix.

This lesson covers symptoms and causes of context overflow, how to diagnose token truncation, context budget design, evidence-aware selection, Spring AI integration, token usage observability, and edge-case testing.

## 1. What Does the Context Window Limit?

The context window is the maximum number of tokens a single model invocation can process under the model's and provider implementation's limits. In many APIs, total input and output share this window's budget. Some providers account separately for messages, tool schemas, images, or multimodal content; verify the contract of the exact model in use.

A RAG request typically comprises multiple parts:

- System instructions and policies.
- The current question.
- Conversation history or summaries.
- Contextualized queries if placed into the prompt.
- Retrieved documents and source metadata.
- Citation instructions or JSON formatting rules.
- Tool definitions or structured output schemas.
- Reserved tokens for the model to generate the answer.

Therefore, the context limit does not equal the maximum tokens available for documents. If a model has a 16,000-token limit, the application cannot naively put 16,000 tokens of documents into the prompt and ask the model to write a long response.

The budget can be modeled as:

\[
T_{request} = T_{input} + T_{reserved\_output}
\]

Where:

\[
T_{input} =
T_{system} + T_{question} + T_{history} +
T_{context} + T_{format} + T_{tools} + T_{overhead}
\]

For safety:

\[
T_{request} \leq T_{model\_limit} - T_{safety\_margin}
\]

Components are not always counted identically across providers. Accordingly, this is an application-level budget model; final numbers must be reconciled against the provider's tokenizer and usage metadata.

## 2. Distinguishing Context Overflow, Truncation, and Evidence Loss

These three phenomena are related yet require separate diagnosis.

| Phenomenon | Symptom | Meaning |
|---|---|---|
| Context overflow | Request is rejected for exceeding limits | Payload exceeds hard limit or configured limit |
| Input truncation | Request succeeds, yet part of the prompt never reaches the model | An intermediary layer or application truncated the input |
| Evidence loss | Prompt lacks enough passages to support the answer | Selector, chunking, ranking, or truncation dropped evidence |
| Output truncation | Answer cuts off mid-sentence or JSON is incomplete | Output reservation or max output is too low |
| Context dilution | Evidence exists in the prompt but is buried in irrelevant text | Context is too broad or poorly ordered |
| Position-related loss | Model misses information sitting in the middle of a long context | Context utilization depends on position and content |

A request that throws no error can still lose evidence. For instance, the application may proactively truncate a string to fit the token limit yet chop off the passage containing an exception. This is a context assembly logic bug, not a model connectivity failure.

You must also distinguish the model failing to use evidence from the evidence never entering the prompt. To tell which occurred, record the selected evidence list and token statistics before calling the model.

## 3. Symptoms in Answers and Logs

Common signs:

- The answer addresses the right topic yet omits a condition or exception.
- The model cites a source without mentioning the clause that limits applicability.
- The answer relies only on documents near the top of the list.
- A citation ID was produced during retrieval yet never appears in the final prompt.
- JSON or a long answer cuts off mid-stream.
- The provider returns a context length, maximum input tokens, or invalid request error.
- Token usage is unusually low compared to expected context size.
- Many documents are retrieved, yet very few enter the prompt.
- The context selector returns empty after applying the budget.
- The same question produces different answers when passage ordering changes.

Do not conclude context overflow solely from a short answer. An answer can be short because the model answered concisely, the prompt requested brevity, or retrieval found only one source. Combine provider errors, token estimates, request metadata, context manifests, and output finish reasons when provided.

## 4. Diagnosing Layer by Layer Through the Pipeline

Trace data from retrieval through the model call:

~~~text
Question
   |
   v
Retriever returns candidate Documents
   |
   v
Filter / dedup / rerank
   |
   v
Context selector per token budget
   |
   v
Prompt composer combines system + history + context
   |
   v
Estimate final prompt tokens
   |
   v
ChatClient / provider
   |
   v
Generation response + usage metadata
~~~

At each checkpoint, record counts and identifiers:

| Checkpoint | Data to Observe |
|---|---|
| After retrieval | Candidate count, document/chunk IDs, scores |
| After ACL filter | Remaining item count, coded exclusion reasons |
| After dedup/rerank | Unique item count, ranks, and sources |
| After context selection | Retained evidence IDs and token estimate |
| After prompt composition | Per-message tokens and total input estimate |
| After provider call | Input/output usage, finish reason, errors |
| After generation | Claim coverage and citation validation |

If the candidate set has the evidence yet context selection drops it, the issue lies in the budget or selection. If the candidate set lacks the evidence, fix retrieval. If the prompt includes the evidence yet the model still ignores it, inspect prompt structure, ordering, length, clarity, and model reasoning capability.

## 5. Common Causes

Context overflow and evidence loss commonly originate from one or more of the following:

- Taking a fixed top K without estimating token length.
- Counting tokens only for documents while ignoring system prompt, history, and tool schemas.
- Using a tokenizer or estimation ratio mismatched to the model.
- Allowing conversation history to grow unbounded.
- Chunks that are too large or overlap that is too high.
- Including multiple duplicate-content chunks in context together.
- Query expansion spawning many retrieval branches with no global cap.
- Global reranker ranking leaving one evidence requirement unaddressed.
- Character-based truncation or slicing off the end of the list.
- Prompt templates adding repeated content across multiple advisors.
- Setting max output too high, shrinking the input budget.
- Dumping unnecessary metadata, debug traces, or raw source fields into the prompt.
- Switching models while keeping the old model's budget.

Identify the root cause before expanding the context window or shrinking top K. Raising limits can make requests more expensive and slower without fixing bad evidence selection.

## 6. Counting Tokens for the Entire Prompt

The budget must be computed once all components sent to the model are known. A practical method is splitting the budget into fixed and elastic parts.

\[
T_{context\_budget} =
T_{model\_limit} - T_{output} -
T_{fixed\_input} - T_{margin}
\]

Here, fixed input covers system instructions, the question, retained history, output formatting, and tool schemas. Context budget is what remains for documents.

Illustrative example:

| Component | Expected Tokens |
|---|---:|
| Model limit | 16,000 |
| Output reservation | 2,000 |
| System and policy | 900 |
| Current question | 150 |
| History | 1,400 |
| Format and tool schemas | 350 |
| Safety margin | 500 |
| Remaining context budget | 10,700 |

These figures only illustrate the calculation. Never hardcode one fixed number for all models or all requests. Prompts vary with language, history, tool count, and output structure.

If the context budget is negative or zero, do not try to force a document passage by clamping a negative budget. Condense history per policy, pick a leaner prompt template, or return a budget-exceeded state.

## 7. Choosing a Tokenizer and Accounting for Estimation Error

Tokenization depends on the model and provider. Counting characters, counting words, or using a fixed heuristic like "4 characters per token" is only a rough estimate and easily errs on Vietnamese text, source code, JSON, URLs, tables, and multimodal content.

Distinguish between:

- **Token estimate:** pre-request token count used for budgeting.
- **Provider usage:** input/output token count reported by the provider after the request.
- **Model limit:** actual model/API limit.
- **Application limit:** a lower cap enforced by the application to control cost and latency.

Prefer the tokenizer matching the model whenever available. If the provider does not offer a suitable tokenizer, create an internal abstraction and calibrate it against real usage data. The safety margin must be large enough to absorb estimation error and overhead.

Do not use usage data from one model to calibrate another directly merely because they share the same nominal context window. Tokenization and overhead accounting may differ.

## 8. Measuring Tokens by Message Rather Than Concatenated Strings

Chat requests typically use structured messages with roles, content, and metadata. Some providers add per-message, tool-definition, or structured-output overhead. Consequently, counting tokens on a flat concatenated string can undercount the actual payload.

An application abstraction might look like:

~~~java
public interface PromptTokenEstimator {
    int estimate(List<Message> messages, PromptOptions options);
}

public record PromptOptions(
    String modelId,
    int reservedOutputTokens,
    int safetyMarginTokens
) {}
~~~

`PromptTokenEstimator` and `PromptOptions` are application-defined contracts. Implementations must understand the target model/provider and message representation. Do not assume text token count equals total wire-format request tokens.

When using tool calling or output schemas, include those definitions in the estimate if the provider counts them toward context. If the estimator does not support a payload type, reserve extra margin or reject uncontrolled payload structures.

## 9. Setting the Budget Before Selecting Context

Do not retrieve a large top K and truncate the string at the very end. Compute the budget before selecting context so the selector can optimize the evidence set from the start.

Workflow:

1. Construct the fixed prompt components.
2. Estimate tokens for system, question, history, and format.
3. Subtract output reservation and safety margin.
4. Obtain the context budget.
5. Select evidence items within that budget.
6. Compose the final prompt and re-estimate.
7. If over budget, adjust selection per policy and retry with a bounded attempt cap.

Re-estimating at step 6 is vital because citation labels, separators, source titles, and formatting add tokens. Never treat the sum of chunk tokens as the exact token count of the final prompt.

## 10. Using Evidence-Aware Selection Instead of Arbitrary Truncation

The selector should optimize answerability within budget rather than simply keeping the highest-similarity passages.

Each question can be decomposed into evidence requirements. For example:

| Requirement | Supporting Content Needed |
|---|---|
| R1 | Applicability conditions |
| R2 | Exceptions |
| R3 | Approver person or role |
| R4 | Processing SLA / deadline |

A candidate `Document` may support one or more requirements. The selector should retain at least minimal evidence for each critical part whenever possible, then spend remaining budget on supplemental passages.

Candidates can be scored across multiple factors:

- Relevance to the question and requirement.
- Source authority and effective date.
- Coverage contributed by the passage.
- Novelty relative to already-selected passages.
- Token cost.
- Citation completeness.
- Dependency on neighboring chunks.

Similarity scores do not prove a passage is authoritative or sufficient to support a claim. For policy documents, check version and applicability scope.

## 11. Example of Selecting Evidence Within Budget

Suppose a question needs three pieces of content: refund conditions, approval role, and SLA. Retrieval returns:

| Chunk | Content | Tokens | Requirement |
|---|---|---:|---|
| C1 | Submission procedure | 500 | Partial R1 |
| C2 | Defective product exception | 350 | R1 |
| C3 | Exception approval role | 280 | R2 |
| C4 | Processing SLA | 300 | R3 |
| C5 | General FAQ repeating procedure | 450 | Adds no coverage |
| C6 | Deprecated old example | 250 | Do not use |

If the context budget is 1,200 tokens, pick C2, C3, C4, and optionally C1 if procedure clarity is needed. Picking C1, C5, and C6 merely because they have high similarity scores loses evidence for R2 or R3.

The selector should log why each candidate was kept or dropped. This helps investigate why a claim lacked support after generation.

## 12. Preserving Chunk Boundaries and Citations

When trimming context, never slice arbitrarily mid-sentence, mid-table, or mid-clause. A paragraph may state the main rule at the beginning and an exception at the end. Slicing off the tail can invert the meaning.

Example:

~~~text
Access requests are approved within 2 business days,
except for production access which requires additional approval
from the Security Owner.
~~~

Keeping only the first sentence makes the answer omit the production condition. Therefore:

- Prefer selecting chunks already aligned to content boundaries.
- Keep neighboring chunks when needed to understand conditions or cross-references.
- Never split tables from their headers and units.
- Keep citation labels paired with source versions.
- If shortening is unavoidable, mark it as an excerpt and preserve source locators.
- Never emit citations for content that was dropped from the prompt.

Citation metadata consumes tokens, yet should not be omitted when the application requires grounding. Compact the citation format rather than dropping essential source identifiers.

## 13. Avoiding Position-Related Evidence Loss in Context

A long prompt may contain the evidence while the model fails to use all positions equally well. Effectiveness can vary with length, structure, and where relevant passages sit.

Ways to mitigate the risk:

- Group evidence by requirement or topic.
- State answer instructions and the question clearly.
- Avoid inserting excessive irrelevant text between supporting passages.
- Keep authoritative sources and key conditions prominent.
- Use short headers for each source.
- Never repeat the exact same chunk verbatim multiple times.
- Test evidence ordering against a standard query suite.

No single ordering rule fits every model. You can test putting critical evidence first or grouping by subquestion, but measure on the actual model. Never assume putting important passages at the end is universally better or worse.

## 14. Condensing History Before Sacrificing Evidence

In conversational RAG, history can consume most of the budget. Before dropping documents that support the current answer, examine which history turns are truly needed.

A reasonable order of operations:

1. Keep the current question intact.
2. Keep the most recent turns directly relevant to it.
3. Keep entities, conditions, and references required to understand the question.
4. Condense older turns into a verified structured summary.
5. Drop irrelevant turns.
6. Only then adjust document context to fit the budget.

Never summarize history by dropping negations, numbers, units, timestamps, or active conditions. If the summary is insufficient to resolve a reference like "the second case", ask the user for clarification.

A summary is derived data and can be wrong. Keep conversation ID, timestamp, and turn provenance; never mix history across users or tenants.

## 15. When Should You Split Documents Smaller or Change Chunking?

If chunks are too large, a single passage carries irrelevant content and wastes tokens. If chunks are too small, conditions, definitions, or exceptions get split apart.

Signs chunking is poorly tuned:

- Context is filled with sentences irrelevant to the question.
- Passages contain pronouns or references without their explanation.
- A key claim is consistently separated from its accompanying conditions.
- Many chunks look nearly identical due to excessive overlap.
- Citations cannot identify the page or section.
- The selector has to re-cut many chunks just to fit the budget.

You can adjust chunk size, overlap, separators, or semantic chunking, but must re-evaluate recall, precision, evidence coverage, and token cost. Never pick a chunk size purely from one fixed token count while ignoring document structure.

In Spring AI, **TokenTextSplitter** supports splitting documents by token size and related options. However, splitting documents during ingestion does not replace final prompt budgeting: system prompts, history, citations, and output reservations still need separate accounting.

## 16. Limiting Top K and Fan-Out Retrieval

A `topK` that is too large inflates the candidate pool and reranking cost; a `topK` that is too small misses evidence. Choose K based on question type and budget.

With query expansion or multi-query retrieval, candidate counts can scale with query count:

\[
N_{candidates} \approx K \times N_{queries}
\]

This is only a pre-dedup estimate. If each question spawns multiple queries, enforce limits on total candidates, total tokens, and concurrency.

You can:

- Use a smaller K for the initial pass.
- Run independent sub-queries in parallel within bounds.
- Deduplicate by document/chunk ID before reranking.
- Use a reranker to rank the bounded pool.
- Expand retrieval only when a requirement remains unsupported.
- Stop when a new pass adds no evidence coverage.

Do not reduce K globally just to handle one long query type. Use per-use-case budget policies as long as upper bounds exist and are tested.

## 17. Integrating with Spring AI

Spring AI provides **ChatClient**, **PromptTemplate**, **Document**, document transformers, and the **VectorStore** abstraction. Applications can use these components for prompt building and retrieval while adding a dedicated budget-orchestration layer at the use-case level.

Separate responsibilities clearly:

- **PromptComposer:** assembles system, user, history, context, and citations.
- **TokenEstimator:** estimates tokens per model/provider.
- **ContextBudgeter:** calculates the token share available for documents.
- **EvidenceSelector:** selects `Document`/chunks by coverage and token cost.
- **ContextManifest:** records selected passage IDs and rationale.
- **ChatModelGateway:** dispatches the request and collects usage/error metadata.

These interfaces are application-defined contracts, not mandatory Spring AI APIs. They allow testing each piece without calling a real model in every unit test.

If using **RetrievalAugmentationAdvisor**, verify which context the advisor actually passes into generation. If the application adds its own selector or prompt composer, store the final context in orchestration state for logging, citation validation, and evaluation.

## 18. Example Budget and Selector Design

An application structure can model the budget:

~~~java
public record ContextBudget(
    int modelLimit,
    int reservedOutput,
    int fixedInput,
    int safetyMargin
) {
    public int availableForContext() {
        return Math.max(
            0,
            modelLimit - reservedOutput - fixedInput - safetyMargin
        );
    }
}

public record EvidenceCandidate(
    Document document,
    Set<String> supportedRequirements,
    int estimatedTokens,
    double relevance
) {}

public record SelectedContext(
    List<Document> documents,
    Set<String> coveredRequirements,
    int estimatedTokens
) {}
~~~

The selector can pick candidates by requirement coverage first, then use relevance and authority to break remaining ties. Avoid naive greedy selection if one passage supports multiple requirements and offers greater value than individual snippets combined.

Pseudo-code:

~~~java
SelectedContext select(
        List<EvidenceCandidate> candidates,
        Set<String> required,
        int budget) {

    List<EvidenceCandidate> selected = new ArrayList<>();
    Set<String> covered = new HashSet<>();
    int used = 0;

    for (EvidenceCandidate candidate : rankByCoverageAndAuthority(candidates)) {
        int cost = candidate.estimatedTokens();

        if (used + cost > budget) {
            continue;
        }

        selected.add(candidate);
        covered.addAll(candidate.supportedRequirements());
        used += cost;

        if (covered.containsAll(required)) {
            break;
        }
    }

    return new SelectedContext(
        selected.stream().map(EvidenceCandidate::document).toList(),
        covered,
        used
    );
}
~~~

This is illustrative logic, not an optimal implementation or a Spring AI API. In production, re-check total tokens after adding citations and separators, and evaluate authority, version, ACLs, and inter-chunk dependencies. If coverage is insufficient, return an insufficient-evidence status rather than assuming sufficiency just because the selector ran out of candidates.

## 19. Re-Estimating the Final Prompt Before Calling the Model

After the selector returns context, `PromptComposer` may still add tokens via headers, source locators, history, schemas, or extra instructions.

A service might execute:

~~~java
PromptMessages messages = promptComposer.compose(
    question,
    selectedContext.documents(),
    history,
    outputSchema
);

int estimatedInput = tokenEstimator.estimate(
    messages,
    modelConfiguration
);

if (estimatedInput + reservedOutput + safetyMargin > modelLimit) {
    throw new PromptBudgetExceededException(
        "Final prompt exceeds the configured model budget"
    );
}

ChatResponse response = chatClient.prompt()
    .messages(messages.toMessages())
    .call()
    .chatResponse();
~~~

`PromptMessages`, `tokenEstimator`, `modelConfiguration`, and `PromptBudgetExceededException` are illustrative application abstractions. How messages are passed to `ChatClient` must be adapted to the exact Spring AI version in use.

If the prompt exceeds budget, do not slice the final string inside the adapter without updating the context manifest. Return to the selector, trim elastic components per policy, recompose the prompt, and re-estimate. Cap adjustment iterations to prevent unbounded loops.

## 20. Distinguishing Input Overflow from Output Truncation

Not every "incomplete response" error comes from an overly long input context.

| Symptom | Possible Cause | Check |
|---|---|---|
| Provider rejects before generation | Input exceeds limit | Error code and estimated input |
| Response cuts off mid-sentence | Output token limit or finish reason | Max output and provider usage |
| JSON missing closing braces | Low output reservation or long schema | Completion tokens and structured output |
| Answer skips middle of context | Context dilution or position effect | Prompt manifest and evidence order |
| Citation mentioned without source ID | Citation metadata truncated or omitted by prompt | Context manifest |
| Model gives a generic answer | Evidence absent from prompt or weak instructions | Candidates vs. selected context |

If the provider returns a finish reason like `length`/`max_tokens`, adjust the output budget. If the provider reports input length exceeded, adjust the input budget. Do not shrink context when the real issue is an under-provisioned output reservation; doing so can drop evidence without fixing the cause.

## 21. When to Summarize vs. When to Drop

Summarization can save tokens, yet introduces a derived data layer that risks losing details.

Safe to summarize:

- Long structured history needed to preserve conversational intent.
- Background documents providing only general context.
- Repeated passages that can be consolidated without losing conditions.
- Verified intermediate analysis results with provenance.

Preserve verbatim or re-retrieve:

- Numbers, units, thresholds, and effective dates.
- Conditions, exceptions, and negations.
- Authoritative rules or legal obligations.
- Evidence requiring verbatim quotation.
- Content whose meaning shifts when paraphrased.
- Critical claims where the summary has not been verified.

A summary should preserve source references and versions. If a summary enters context, evaluate it as a separate evidence artifact; never treat a summary as carrying higher authority than the source document.

## 22. Handling Cases Where Enough Evidence Cannot Fit

Some questions demand more evidence than the current context window can hold. Never cram everything into the prompt or silently omit the missing pieces.

Options:

- Answer the supported parts and explicitly note what is missing.
- Split the question into controlled generation steps, retaining intermediate results with citations.
- Use iterative retrieval to find more targeted sources and drop noisy content.
- Ask the user to narrow the scope.
- Use a model with a larger context window if policy and cost permit.
- Abstain when mandatory evidence is missing.

For multi-part questions, you can generate answers per requirement and then synthesize. However, preserve sources for every claim and prevent the synthesis step from inventing unsupported conclusions.

## 23. Protecting ACLs When Selecting and Trimming Context

The token selector must never weaken access control. Candidate sets must undergo ACL filtering before reaching the prompt composer or model evaluator.

Ensure:

- Tenant and principal come from the authenticated security context.
- ACL filters are enforced in the retriever or server control layer.
- The selector receives only already-authorized candidates.
- Cache keys include security scope and policy version.
- Context manifests never expose unauthorized metadata.
- When ACLs change, in-flight requests are re-checked per policy.
- Citations point only to sources the user is allowed to view.

Never use "trimming context to fit" as a substitute for ACLs. When the context budget excludes a passage, that is an evidence-selection decision; when an ACL excludes a passage, that is an access-control decision. Keep both reasons distinct in traces to avoid misdiagnosis.

## 24. Observing Tokens and Context in Production

Metrics to record per request and model version:

- Model ID and configured context limit.
- Estimated input tokens and reserved output.
- Provider-reported input/output usage.
- Safety margin and remaining budget.
- Candidate count and selected count.
- Token estimates across system, history, context, format, and tools.
- Count of dropped chunks by reason.
- Evidence requirement coverage before and after selection.
- Context truncation count and truncation type.
- Provider errors and finish reasons.
- Output completeness and citation validation.
- Latency, retries, and cost.

There is no need to log full prompts or sensitive documents. Log protected document/chunk IDs, hashes, token counts, source versions, and selection reasons. If payloads are ever needed for investigation, enforce strict access controls, retention, and redaction policies.

A useful trace should answer: what retrieval found, what the selector dropped, what the final prompt contained, how many tokens the provider received, and why an evidence requirement went unsupported.

## 25. Distinguishing Token Estimator Bugs from Provider Errors

If the estimator reports the prompt fits within limits yet the provider rejects it, possible causes include:

- Tokenizer mismatch for the model.
- Provider adds extra message/tool overhead.
- Request includes images or multimodal payloads.
- Tool schemas or response formats were omitted from estimation.
- Model alias points to a revision with a different limit.
- Provider imposes a cap lower than the model's nominal context window.
- An advisor appends messages after the estimation step.

When this happens:

1. Record the actual model/provider and effective configuration.
2. Collect permitted usage or error details.
3. Compare prompt estimates against provider-reported usage.
4. Inspect every advisor and middleware running after estimation.
5. Temporarily raise the safety margin if needed to restore service.
6. Update the estimator using measured data and add regression tests.

Never inflate the margin indefinitely to mask a bug. Find the unaccounted component or tokenizer discrepancy and fix it properly.

## 26. Testing Edge Cases

The test suite should cover:

| Case | Expected Outcome |
|---|---|
| Prompt under budget | Dispatched |
| Prompt at exact threshold | Handled per defined inclusive/exclusive rule |
| Over by one token | Selector adjusts or rejects explicitly |
| Fixed input already exceeds limit | No context added |
| History too long | Condensed per policy while keeping current question |
| Chunk too long | Dropped or re-split on boundaries while preserving source locator |
| Critical evidence at the end | Not blindly truncated |
| Many duplicate chunks | Deduplicated prior to context budgeting |
| One requirement lacks evidence | Flagged as missing, never pretended sufficient |
| Large tool schema | Included in token estimation |
| Estimator does not support payload | Fails closed or applies a verified margin |
| Provider returns input-too-long | Logs accurate error without futile retries |
| Provider returns output-length | Output budget adjusted |
| ACL excludes all candidates | Model is never called with rejected data |

Deterministic tests should use a mock tokenizer or estimator fixture to verify budget logic. Integration tests against live providers should be limited in count and cost-monitored.

## 27. Testing Evidence Preservation

In addition to token-count tests, assert evidence invariants:

- Every major claim has a requirement ID.
- Each supported requirement has at least one evidence ID in the final context.
- Evidence IDs preserve document version and citation locators.
- No out-of-ACL evidence is present.
- No deleted or revoked chunks are present.
- Conditions/exceptions are not sliced away from selected passages.
- Context manifest accurately reflects dispatched messages.
- If the selector cannot maintain sufficient coverage, the response state explicitly indicates incomplete.

You can build a test fixture with passages supporting each requirement and intentionally set a tight budget. Tests should assert that the selector prioritizes high-coverage evidence and returns `INSUFFICIENT_EVIDENCE` when mandatory requirements cannot all fit.

Do not verify only that total tokens stay under the limit. A prompt can fit within budget while still missing the necessary evidence.

## 28. Troubleshooting Workflow

When receiving a report of "RAG answers incompletely after adding documents", proceed in order:

1. Record request ID, model ID, prompt version, and provider.
2. Inspect provider error or finish reason.
3. Compare token estimates against provider usage.
4. Inspect candidate documents and ACL filters.
5. Check which chunks the context selector kept vs. dropped.
6. Cross-check selected evidence against every requirement of the question.
7. Verify the final prompt contains full content and citations.
8. Check history, tool schemas, and output reservations.
9. Rerun using a small fixture with the same evidence.
10. Vary one factor at a time: budget, chunking, selector, or prompt ordering.
11. Re-evaluate coverage and answer quality.
12. Roll out changes with metrics and rollback capability.

Do not change `topK`, chunk size, prompt, and model simultaneously, as it becomes impossible to determine which change fixed the issue or degraded quality.

## 29. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting only context tokens | Final prompt still exceeds limit | Count all messages and schemas |
| Truncating by characters | Drops conditions or citations | Select by tokens and chunk boundaries |
| Keeping fixed top K | Request lengths go uncontrolled | Select according to token budget |
| Ranking solely by similarity | Misses low-keyword requirements | Evidence-aware selection |
| Dropping source metadata to save tokens | Citations become unverifiable | Compact format while keeping locators |
| Using one tokenizer for all models | Inaccurate estimates | Model/provider-specific tokenizer |
| Omitting output reservation | Responses get truncated | Separate input and output budgets |
| Truncating history arbitrarily | Loses references and negations | Structured summary, keep relevant turns |
| Conflating empty context with overflow | Misdiagnosis | Separate retrieval, selection, and provider errors |
| Retrying oversized requests | Increases cost without succeeding | Adjust budget before retrying |
| Passing out-of-ACL candidates to selector | Data leakage | Filter permissions before prompt assembly |
| Not saving context manifests | Failures cannot be reproduced | Record IDs, versions, tokens, and selection reasons |

## 30. Implementation Workflow

You can roll this out in sequence:

1. Identify the actual model/provider and context limit.
2. Decouple prompt assembly from model invocation.
3. Build a per-model token estimator and measure drift against actual usage.
4. Construct a budget covering fixed input, context, output reservation, and safety margin.
5. Bound history, tool schemas, and output formats.
6. Define evidence requirements for multi-part questions.
7. Build a selector prioritizing coverage, authority, relevance, and token cost.
8. Preserve chunk boundaries, citations, and provenance.
9. Re-estimate the final prompt after composition.
10. Reject or adjust over-budget requests per policy.
11. Capture provider usage, finish reasons, and context manifests.
12. Test token boundaries, evidence coverage, ACLs, and output truncation.
13. Run regressions on a representative query suite.
14. Deploy with metrics, alerts, and rollback capability.

Start with a query set that has ground-truth evidence. Measure token usage and coverage before tuning chunking or expanding model limits. This distinguishes changes that genuinely improve efficiency from changes that merely shorten prompts.

## 31. Pre-Release Checklist

- Context limits are determined per actual model/provider.
- Token estimates include system, question, history, context, tools, and format.
- Output reservation and safety margin are deducted upfront.
- Tokenizers match the model or have measured error bounds.
- Budgets are calculated before selecting context.
- Final prompts are re-estimated after composition.
- Candidates undergo ACL filtering before reaching the selector.
- Evidence selection preserves requirement coverage.
- Chunk boundaries, conditions, and exceptions are never truncated arbitrarily.
- Citations and provenance remain attached to every selected passage.
- History is condensed structurally while keeping the current question intact.
- Caps exist for top K, fan-out, context tokens, and adjustment passes.
- Input overflow is distinguished from output truncation.
- Provider usage and finish reasons are collected.
- Context manifests enable reproducing selection decisions.
- Tests cover exact threshold, over-threshold, and estimator drift cases.
- Tests cover evidence loss and requirement coverage.
- Tests cover ACLs, document revocation, and empty context.
- Requests exceeding hard limits are never retried futilely.
- Metrics monitor tokens, latency, cost, and citation completeness.
- Logs never expose sensitive content.
- Diagnostic and rollback runbooks are in place.

Exceeding the context window and losing evidence during token truncation are twin issues that must be solved together. Spring AI provides components for prompt creation, document splitting, and retrieval; the application must add a budget-management layer to account for the full request, select evidence by how well it supports the question, and verify the final prompt. When the selector preserves chunk boundaries, citations, and ACLs—and telemetry captures token usage alongside context manifests—operations teams can pinpoint exactly where evidence was lost and restore quality without arbitrarily chopping documents.

## References

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Prompt Templates](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — ETL Pipeline and Document Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI — TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_token_text_splitter)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
