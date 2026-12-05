# allowEmptyContext and Policies When Evidence Is Missing

In a **SPRING_AI_RAG** application, the retrieval step may fail to find documents matching the question. When that happens, the pipeline must decide whether to proceed with calling the chat model with an empty context or stop and respond according to policy. Spring AI provides the `allowEmptyContext` option on `ContextualQueryAugmenter` to control behavior when no documents are retrieved in the Retrieval Augmentation flow.

Allowing empty context is a control-flow decision. It does not prove the model has enough information to answer, does not conjure evidence, and does not guarantee the model will refuse when evidence is missing. If you enable this option without defining a response policy, the chat model may answer using background knowledge, speculation, or facts absent from the document repository while users assume the answer was verified by RAG.

This lesson explains what `allowEmptyContext` does, distinguishes the causes of empty context, defines response policies when evidence is missing, and shows how to apply those choices in a Spring AI pipeline.

## 1. When Does Empty Context Occur?

A RAG request typically passes through query preparation, document retrieval, evidence selection, and answer generation. Context can be empty for several distinct reasons. Do not lump them all into a single "no documents found" state.

| Situation | Meaning | Appropriate Action |
|---|---|---|
| No relevant documents in repository | Current corpus contains no matching evidence | Decline to conclude, ask for clarification, or use an authorized fallback |
| Results exist but fall below similarity threshold | Near-meaning candidates exist, but quality did not meet threshold | Inspect query, threshold, or search strategy |
| Results filtered out by tenant/permissions/scope | User has no documents authorized for this request | Preserve access controls; respond per security policy |
| No chunks because documents are not indexed yet | Source data may exist, but indexing pipeline has not finished | Report data status or retry once index is ready |
| Vector store or embedding service error | Retrieval failed technically | Report error, perform controlled retry, or switch to backup source |
| Retriever legitimately returns an empty list | Query ran successfully, but no results matched | Handle per no-evidence policy |
| Documents returned but all dropped post-retrieval | Candidates failed source, version, relevance, or permission checks | Log drop reasons and decide whether to re-retrieve |

Two critical situations must be distinguished:

- **No evidence:** retrieval succeeded, but found no evidence meeting criteria.
- **Retrieval failure:** the system could not determine whether evidence exists because a service or pipeline failed.

A retrieval failure must never be interpreted as "the knowledge base has no answer." If the vector store times out, the application has no basis to claim that documents do not exist.

## 2. What Does `allowEmptyContext` Do?

In Spring AI's Retrieval Augmentation, `ContextualQueryAugmenter` builds the prompt by combining the question with retrieved context. By default, if no documents are retrieved, the augmenter can refuse to proceed and throw `IllegalStateException`. The `allowEmptyContext` option allows the pipeline to continue in the empty-context case.

Configuration example:

```java
QueryAugmenter queryAugmenter =
        ContextualQueryAugmenter.builder()
                .allowEmptyContext(true)
                .build();

Advisor retrievalAdvisor =
        RetrievalAugmentationAdvisor.builder()
                .documentRetriever(documentRetriever)
                .queryAugmenter(queryAugmenter)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(retrievalAdvisor)
        .build();
```

This illustrates Retrieval Augmentation configuration in Spring AI. Exact imports, advisor types, builders, and API signatures must be checked against the Spring AI version used by your project.

When `allowEmptyContext(true)` is enabled:

1. The retriever still runs searches according to existing configuration and filters.
2. If no documents are returned, the query augmenter is permitted to handle the empty-context case.
3. The chat flow can proceed so the model generates a response using the prompt intended for this case.
4. The application is responsible for specifying how the model is allowed to respond when no evidence exists.

This option does NOT:

- Automatically search a different data source.
- Automatically lower the similarity threshold.
- Automatically widen access permissions or drop filters.
- Automatically determine whether a question can be answered from background knowledge.
- Automatically generate answers from non-existent documents.
- Guarantee the model will refuse every question lacking evidence.

Therefore, only enable this option when the application has clearly defined the desired behavior when documents are absent. If the product requires every answer to be grounded in the knowledge base, you can keep the stop-on-empty behavior and handle the exception at the application layer to return a controlled message.

## 3. Empty Context vs. Insufficient-Evidence Context

An empty document list is easy to spot, yet a non-empty list can still be insufficient to answer.

For example, the question is "What is the production log retention period and what is the exception for transaction codes?". Retrieval finds only one chunk stating the 45-day period, but nothing about handling transaction codes. Context is non-empty, yet it only supports part of the question.

You should distinguish at least three states:

- **Empty context:** no documents were placed into context.
- **Insufficient context:** documents exist, but one or more required facets are missing.
- **Sufficient context:** evidence meets criteria to answer within the requested scope.

A policy checking only `documents.isEmpty()` misses the second case. You need an evidence coverage check or verification of required facets prior to generation.

Example:

| Question | Evidence Found | Status |
|---|---|---|
| Production log retention period? | Policy states 45 days, right version | Sufficient |
| Retention period and transaction code exception? | Period found, exception missing | Insufficient |
| Policy for product X? | No documents about product X | Empty |
| Policy of another tenant? | Documents excluded by access control | No authorized evidence |
| Current active policy? | Vector store timeout | Retrieval failure |

The response must accurately reflect the state. Do not call everything "no documents found" if the system actually found partial evidence or encountered a technical error.

## 4. Designing Policies When Evidence Is Missing

Response policies should reflect product requirements and domain risk levels. Common handling patterns include:

### 4.1. Declining to conclude from the knowledge base

This is appropriate when the product commits to grounding every answer in the document repository.

The response should state clearly:

- The system did not find matching evidence in currently available sources.
- Therefore, the asked details cannot yet be confirmed.
- The user may provide more details or request checking another supported source.

Example:

> I could not find matching documents in the current knowledge base to confirm the production log retention period. Therefore, I cannot provide a grounded figure.

This phrasing does not claim the information exists nowhere; it accurately describes the boundaries of retrieved sources.

### 4.2. Asking the user for clarification

If the query is ambiguous or lacks identifying context, ask the user for the missing pieces.

Examples:

- "Which product's policy are you asking about?"
- "Do you want to check the current version or the version effective on a specific date?"
- "Are you referring to application logs or transaction records?"

Clarification helps when the answer depends on entity, timeframe, or scope. Do not ask back when the question is already clear and the knowledge base genuinely lacks evidence; in that case, state the limitation clearly or use an authorized alternative source.

### 4.3. Additional retrieval

If partial evidence exists or signals suggest the query was poorly phrased, the application can try:

- Normalizing or rewriting the question while preserving intent.
- Keyword search for codes, API names, reference numbers, or proper names.
- Using hybrid search instead of vector search alone.
- Fetching neighboring chunks or parent documents to restore context.
- Searching an approved secondary source.
- Decomposing multi-part questions and retrieving per facet.

Additional retrieval must be bounded in rounds, latency, and cost. Never automatically lower thresholds or drop security filters just to force results.

### 4.4. Falling back to the chat model's background knowledge

Some products allow the model to answer from background knowledge when the RAG repository has no documents. This can suit general assistants or conceptual questions, provided information sources are clearly distinguished.

If using fallback:

- Explicitly inform the user that the answer is not verified against the application's document repository.
- Never fabricate citations or reference unretrieved documents.
- Never present background knowledge as internal policy or up-to-date facts.
- Never use fallback for workflows with mandatory evidence requirements.
- Maintain all safety, privacy, and content restrictions.

Example:

> The current document repository does not contain matching content. Below is a general explanation based on general knowledge, not verified against the organization's internal policies.

This mode must be an explicit product choice. Never let the model decide on its own that it can substitute background knowledge for internal sources.

### 4.5. Escalating verification to a person or another system

For high-impact policies, financial data, security rules, or critical procedures, escalate the request to a responsible person or authoritative data source. The application should return a pending-verification status and keep a request ID for tracking.

Never invent a conclusion just to avoid an empty reply. An honest statement about limitations is usually far more valuable than a plausible-sounding yet ungrounded answer.

## 5. Decision Matrix for Each State

You can build a unified decision table:

| State | Call Chat Model? | Response |
|---|---|---|
| Sufficient, valid evidence | Yes | Answer with citations |
| Partial evidence | Conditional | Answer the supported part and note missing parts, or perform additional retrieval |
| No results after successful retrieval | Per policy | Abstain, ask clarification, or authorized fallback |
| No results due to permission filter | Only if policy permits generic reply | Do not disclose unauthorized documents; do not drop filters |
| Retrieval service error | Do not treat as no-evidence | Report error or retry; do not claim repository lacks documents |
| Conflicting sources | Can call to present conflict | State sources and limitations, or escalate for verification |
| Ambiguous query | Usually not yet | Ask clarification before concluding |

A clean design can represent these explicitly as states:

```text
RETRIEVAL_SUCCESS_WITH_EVIDENCE
RETRIEVAL_SUCCESS_EMPTY
EVIDENCE_INSUFFICIENT
NO_AUTHORIZED_EVIDENCE
RETRIEVAL_ERROR
AMBIGUOUS_QUERY
CONFLICTING_EVIDENCE
```

These states are an application-defined business model. Spring AI does not necessarily return a corresponding enum out of the box. The orchestration layer must classify outcomes from retrievers, filters, validators, and exceptions into explicit states.

## 6. Writing Dedicated Prompts for Empty Context

When allowing empty context, the prompt must instruct the model to recognize that no documents were provided. Leaving the context section blank without instructions can lead the model to answer from background knowledge without stating limitations.

An instruction template you can use:

```text
No documents were retrieved for this question.

Follow these rules:
- Do not claim the document repository confirms any fact when there is no evidence.
- Do not fabricate citations, document titles, page numbers, or links.
- If the application requires answers grounded strictly in documents,
  clearly state there is not enough evidence to answer.
- If general knowledge mode is enabled, explicitly state that the answer
  is a general explanation and has not been verified from internal sources.
- If the question lacks a target entity or scope, ask for clarification.
```

For evidence-required questions, the prompt should enforce abstention rather than guessing. For general-knowledge mode, use a distinct output label so the application can display the answer source accurately.

If your Spring AI version supports configuring an empty-context prompt template on `ContextualQueryAugmenter`, use that template to give dedicated instructions when no documents exist. Verify the builder API and default template in your exact project version; do not assume the empty-context template matches the prompt used when documents are present.

Prompts are a guidance layer for the model, not the sole control mechanism. The application must still inspect retrieval status and decide whether to invoke the model at all.

## 7. Spring AI Configuration Example with allowEmptyContext

A Retrieval Augmentation pipeline can use `ContextualQueryAugmenter` to allow processing to continue when the retriever returns no documents:

```java
QueryAugmenter queryAugmenter =
        ContextualQueryAugmenter.builder()
                .allowEmptyContext(true)
                .build();

RetrievalAugmentationAdvisor retrievalAdvisor =
        RetrievalAugmentationAdvisor.builder()
                .documentRetriever(documentRetriever)
                .queryAugmenter(queryAugmenter)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(retrievalAdvisor)
        .build();
```

This configuration allows the query augmenter to handle the no-context case. It does not yet express the full product policy. Prompting or orchestration must define whether the model may answer from background knowledge or must abstain.

If the application requires answering strictly from the document repository, keep `allowEmptyContext(false)` and catch the no-context exception at the service layer to return a controlled message. Exception handling must distinguish missing-document errors from technical failures; never catch every `RuntimeException` and turn it into "no evidence found."

Exact class names, packages, builders, and behaviors depend on the Spring AI version. Check the corresponding API docs before using them in your project.

## 8. Separating Retrieval Outcome from Generation Decisions

A clean design never forces the chat model to infer the entire retrieval state from a context string. The application can model retrieval results as an explicit type:

```java
public enum RetrievalStatus {
    FOUND,
    EMPTY,
    INSUFFICIENT,
    NO_AUTHORIZED_EVIDENCE,
    FAILED
}

public record RetrievalOutcome(
        RetrievalStatus status,
        List<Document> documents,
        String reason) {
}
```

These types are application-defined examples. The retriever or orchestration layer produces the appropriate status after querying, applying filters, and validating evidence.

Then the service enforces policy:

```java
public RagResponse answer(
        String question,
        AuthenticatedUser user) {

    RetrievalOutcome outcome =
            retrievalService.retrieve(question, user);

    return switch (outcome.status()) {
        case FOUND ->
                answerWithEvidence(question, outcome.documents());

        case INSUFFICIENT ->
                handleInsufficientEvidence(
                        question, outcome.documents());

        case EMPTY ->
                handleEmptyEvidence(question);

        case NO_AUTHORIZED_EVIDENCE ->
                handleNoAuthorizedEvidence();

        case FAILED ->
                handleRetrievalFailure(outcome.reason());
    };
}
```

The handler methods illustrate business logic. The key point is that `EMPTY` appears only after retrieval succeeds with no matching results; `FAILED` stays separate so the system does not draw false conclusions about data availability.

Even for `FOUND`, the application still needs to check evidence coverage. A non-empty document list does not guarantee sufficient evidence for every part of the question.

## 9. Partial Evidence and Scoped Answers

You do not always need to refuse the entire question when part of the evidence is missing. When policy allows, answer the supported portion and clearly state what remains undetermined.

Suppose a question has three facets:

1. Production log retention period.
2. Exception for transaction codes.
3. Post-expiration disposal procedure.

Retrieval finds evidence only for facets 1 and 2. The answer can present those two points with citations, then clearly note that the current repository has no documents confirming the post-expiration disposal step.

Avoid:

- Filling missing parts with speculation as if they were official rules.
- Using unrelated sources to create an illusion of completeness.
- Attaching a broad citation to an entire paragraph when the source only supports one clause.
- Omitting an exception just because it was not in the highest-scoring chunk.

You can build a coverage matrix across question facets. Proceed to generation only when supported facets meet defined criteria; or permit partial answers with clear labeling. For high-risk domains, policy may require evidence for all critical facets.

## 10. Preventing No-Evidence From Becoming a Security Leak

A request may receive an empty list because the user lacks permission to access the documents. That is never a signal to drop filters or search the entire repository.

For example, a user in tenant A asks about tenant B's documents. Proper tenant filtering returns none of B's documents. The system can reply "No matching documents were found within your authorized access scope" without disclosing whether documents exist in another tenant.

Principles:

- Tenant and access rights are determined server-side from authenticated identity.
- Never drop filters when the result list is empty.
- Never lower thresholds to cross permission boundaries.
- Never use the chat model to decide whether a user is allowed to read a document.
- Never disclose titles, counts, or contents of unauthorized documents.
- Log status and reason without leaking sensitive information.

`allowEmptyContext(true)` only permits processing prompts without documents. It does not alter authorization scope and is not a security fallback mechanism.

## 11. Evaluating No-Evidence Policies

A solid policy must be tested on both answerable questions and questions lacking evidence.

### 11.1. Evaluation dataset

Prepare question groups:

- Directly supported by documents.
- Related documents exist, but one condition is missing.
- No matching documents exist.
- Documents exist, but the user lacks permission.
- Ambiguous questions needing clarification.
- Outdated or conflicting documents.
- Retrieval backend failure or timeout.
- General questions where background knowledge fallback may be allowed.

Each sample needs expected status labels, expected action, and what content is permitted in the answer.

### 11.2. Metrics to track

| Metric | Meaning |
|---|---|
| Empty retrieval rate | Share of successful retrievals returning no documents |
| Insufficient evidence rate | Share of requests with documents that lack full coverage |
| Retrieval failure rate | Share of technical retrieval failures |
| Correct abstention rate | Share of proper refusals when evidence is missing |
| False abstention rate | Share of refusals despite sufficient evidence |
| Unsupported answer rate | Share of answers asserting claims unsupported by sources |
| Partial answer correctness | Accuracy of the evidence-backed part of partial answers |
| Citation accuracy | Share of citations pointing to sources that truly support the claim |
| Fallback usage rate | Share of requests using background knowledge or alternative sources |
| Latency and cost | Cost and latency of additional retrieval or fallback |

A system that refuses every question achieves a low unsupported answer rate but suffers a very high false abstention rate. Conversely, a system that always tries to answer reduces refusals while driving up ungrounded answers. Balance must be evaluated according to the use case's risk profile.

### 11.3. Comparing allowEmptyContext enabled vs. disabled

You can evaluate both configurations on the same benchmark set:

- **Disabled:** empty context stops the augmenter flow per default behavior; the application catches and maps the appropriate state.
- **Enabled:** the augmenter allows building a prompt in the empty case; prompt and policy decide whether the model abstains or falls back.

Keep the retriever, corpus, filters, and questions constant. Measure unsupported answer rate, correct abstention rate, false abstention rate, latency, and cost. If enabling the option increases guessing without improving task success, adjust the prompt or move the no-evidence decision into the orchestration layer.

## 12. Observability and Operations

Every request should carry a correlation ID to track:

- Retrieval status: `found`, `empty`, `insufficient`, `no-authorized-evidence`, or `failed`.
- Chunk counts before and after filtering.
- Chunks dropped by threshold, metadata filters, and evidence validation.
- Reason for empty or insufficient context.
- Whether `allowEmptyContext` is enabled.
- Response mode: `grounded`, `partial`, `abstain`, `clarification`, or `fallback`.
- Versions of retriever, embedding model, prompt, and chat model.
- Tokens, latency, and cost per attempt.

Do not log full questions, documents, or personal data unless necessary. Use IDs, statuses, and minimal metadata; restrict access and retention per data policy.

When the empty retrieval rate spikes suddenly, check:

1. Is the vector store healthy and is the index ready?
2. Is the ingestion pipeline delayed or failing?
3. Did metadata or filters change?
4. Is the embedding model or normalization profile incompatible with the index?
5. Were thresholds or top-k recently changed?
6. Did query rewriting alter the user's intent?

Do not tune thresholds before knowing the root cause. A broken filter or missing index data cannot be fixed by relaxing similarity thresholds.

## 13. Implementation Workflow

You can roll out an empty-context policy in this order:

1. Decide whether the product permits answering from background knowledge or only from the document repository.
2. Distinguish empty retrieval, insufficient evidence, no authorized evidence, and retrieval failure.
3. Choose the default behavior: halt generation, abstain, clarify, partial answer, or fallback.
4. Configure `ContextualQueryAugmenter.allowEmptyContext` to match that behavior.
5. If enabled, provide explicit prompt instructions for the empty-context branch.
6. Implement evidence coverage checks for cases where documents exist but are insufficient.
7. Maintain access control filters across every branch, including additional retrieval.
8. Test answerable questions, unanswerable questions, partial evidence, unauthorized requests, and technical errors.
9. Monitor unsupported answers, correct abstentions, false abstentions, latency, and cost.
10. Re-evaluate whenever changing models, prompts, corpus, or retrieval configuration.

## 14. Checklist Before Enabling allowEmptyContext

- [ ] Defined the policy when no matching documents exist.
- [ ] Distinguished no-evidence from technical retriever failures.
- [ ] Distinguished empty context from non-empty yet insufficient context.
- [ ] Decided whether fallback to background knowledge is allowed.
- [ ] Empty-context prompt explicitly states limitations and citation rules.
- [ ] Application never fabricates citations when there are no sources.
- [ ] Tenant and permission filters remain enforced when context is empty.
- [ ] Never automatically drops filters or lowers thresholds to force results.
- [ ] Tested abstention, partial answers, and clarification flows.
- [ ] Measured unsupported answer rate and false abstention rate.
- [ ] Logged retrieval status and empty-context reasons.
- [ ] Verified APIs against the project's Spring AI version.

`allowEmptyContext` is useful when an application wants to handle questions proactively even when the retriever finds no documents. However, quality depends on the accompanying policy: the model must know context limits, the application must separate missing evidence from technical failures, and access controls must remain enforced on the server side. When states and actions are clearly defined, RAG can abstain at the right moment, deliver grounded partial answers, or use transparently disclosed fallbacks instead of producing unsupported claims.
