# Iterative Retrieval When Initial Evidence Is Insufficient

In Retrieval-Augmented Generation (RAG), an initial retrieval pass may surface relevant documents that are still not enough to answer a question completely. A user may pack multiple conditions into one question, require connecting information across several documents, or ask about an exception documented only in a specialized source. If the system stops immediately after the first top K results, the answer may miss a critical link. Conversely, searching repeatedly without discipline drives up cost and pulls in noise.

**Iterative retrieval** organizes the pipeline so the system evaluates its current evidence set, identifies what information is missing, generates targeted follow-up queries, and retrieves more evidence until a stopping condition is met. Every round must contribute new evidence toward the question being processed.

In the **SPRING_AI_RAG** module, this pattern helps handle multi-part questions and scenarios requiring evidence across multiple sources. It combines retrieval, query transformation, sufficiency evaluation, result merging, and budget enforcement. The goal is to gather an evidence set sufficient for a grounded answer while knowing when to stop or ask for clarification if the knowledge base does not contain the needed facts.

## 1. Why Might One Retrieval Pass Be Insufficient?

A single query is usually optimized to find passages closely matching the phrasing of the question. However, a business question can demand several distinct pieces of information.

For example:

~~~text
If a customer requests a refund more than 30 days after purchase,
which cases are accepted, who has approval authority, and what is
the maximum processing time?
~~~

The initial query might locate the refund guide page describing how to submit a request and verify the order. Yet that document may not contain:

- Exceptions for defective products.
- Which role holds authority to approve overdue requests.
- The accounting department's processing SLA.

If the model relies solely on that first passage, it may guess the missing details or skip part of the question. Iterative retrieval enables the system to recognize that it has found the general workflow but still lacks evidence for exceptions, approval roles, and the SLA.

A single retrieval pass can also fall short when:

- The question contains multiple clauses needing separate evidence.
- Information is scattered across policies, appendices, FAQs, and runbooks.
- Answering depends on the outcome of an earlier lookup step.
- Follow-up questions need subjects or conditions resolved from conversation history.
- Documents use different terminology than the question and the first query missed the right aliases.
- The first source states only the general rule while exceptions reside in a specialized document.

## 2. How Does Iterative Retrieval Work?

An iterative retrieval loop can be broken down into six steps:

1. Run initial retrieval from the original or contextualized query.
2. Evaluate collected evidence against the information required to answer.
3. Identify specific gaps, such as missing conditions, roles, or timelines.
4. Generate follow-up queries focused on each gap.
5. Retrieve additional candidates, merge, and rerank evidence.
6. Re-evaluate sufficiency and decide whether to continue, stop, or ask for clarification.

~~~text
Question
   |
   v
Build evidence requirements
   |
   v
Initial retrieval
   |
   v
Evaluate sufficiency
   |
   +---- Enough evidence? ---- Yes ----> Generation + verification
   |
   No
   |
   v
Identify gaps
   |
   v
Generate targeted queries
   |
   v
Targeted retrieval
   |
   v
Merge / dedup / rerank
   |
   +---- Sufficient, still missing, or conflicted?
             |
             +---- Sufficient ------> Generation + verification
             |
             +---- Missing, budget left --> Iterate
             |
             +---- Budget exhausted / unfindable --> Abstain or clarify
~~~

Crucially, each subsequent round must stem from an identified gap. Never repeat the exact same query merely because the model was unsatisfied with the initial results.

## 3. Distinguishing Iterative Retrieval from Related Techniques

Several techniques may appear in the same pipeline while solving different problems.

| Technique | Primary Goal | How It Differs from Iterative Retrieval |
|---|---|---|
| Query rewriting | Rewrite a query to fit the retriever | May run only once, without necessarily evaluating retrieved evidence |
| Query expansion | Generate variants to boost coverage | Typically spawns variants from the initial query; iterative retrieval creates new queries from observed gaps |
| Query decomposition | Split a complex question into sub-questions | Structures what needs to be found upfront; iterative retrieval uses partial results to decide the next step |
| Multi-hop retrieval | Find evidence across dependent steps | Can be a form of iterative retrieval when each hop depends on prior results |
| Reranking | Reorder already-retrieved candidates | Does not fetch new documents outside the candidate pool |
| Self-reflection | Critique or evaluate the model's answer | Becomes a retrieval loop only when feedback triggers new queries to fetch additional evidence |

For example, query decomposition might split the refund question into three sub-questions: overdue eligibility, approval authority, and processing time. If all three run in parallel upfront, that is multi-query retrieval. If the system retrieves the workflow first, detects that approval authority is missing, and then issues a follow-up query, that is conditional iterative retrieval.

The two can be combined. For questions with known independent parts, search them in parallel. For dependent parts, let the previous round's results determine the next query.

## 4. Identifying What Evidence the Question Requires

Before retrieving, the system needs to know what must be proven to answer the question. A long question does not always need multiple rounds; a short question can still require multiple sources.

You can derive an evidence requirements checklist from the question:

| ID | Requirement to Answer | Evidence Type |
|---|---|---|
| R1 | Which cases qualify for a refund after 30 days? | Conditions and exceptions |
| R2 | Who has approval authority? | Roles and authority |
| R3 | What is the maximum processing time? | SLA or deadline |
| R4 | Which order types does the rule cover? | Scope and applicability |

Each requirement should track its own status: missing, partially evidenced, supported, conflicted, or unverifiable. This prevents confusing "found one relevant document" with "answered every part of the question".

For simple questions, the checklist may have just one requirement. For multi-step questions, requirements may carry dependencies. For instance, finding the right approver for an overdue refund may first require identifying the request category and monetary threshold.

## 5. Evaluating Evidence Sufficiency

Do not conclude that evidence is sufficient merely because the retriever returned top K results or high similarity scores. Evaluate whether the retrieved content actually supports each specific requirement.

An evaluation model can track statuses such as:

| Status | Meaning |
|---|---|
| SUPPORTED | A source passage adequately supports the requirement |
| PARTIAL | Relevant info exists, but conditions, scope, or details are missing |
| MISSING | No suitable evidence has been found yet |
| CONFLICTED | Valid sources provide differing statements |
| UNVERIFIABLE | Cannot evaluate due to source, parser, or access errors |

For example, a document stating "customers submit refund requests via the support portal" only supports the submission workflow. It does not answer post-30-day eligibility, who holds approval authority, or the SLA.

Sufficiency can be evaluated across multiple layers:

- Check whether each requirement has a linked evidence reference.
- Check whether the evidence text actually entails the intended answer.
- Check metadata for version, effective dates, and authority.
- Check whether nearby passages introduce conditions or exceptions.
- Check whether other sources contradict it.

An LLM can help classify SUPPORTED, PARTIAL, or MISSING, though its output must be governed too. For structured fields such as amounts, dates, codes, and approval states, pair it with deterministic checks.

## 6. Identifying Gaps Before Creating New Queries

After evaluation, the system should produce a concise description for each gap—more specific than "needs more information".

For example:

~~~text
Already found:
- Refund request submission workflow.
- Support team order verification step.

Still missing:
- Exception conditions when a request is submitted after 30 days.
- Role authorized to approve exceptions.
- Processing SLA after approval.
~~~

Each gap description should specify:

- What information is missing.
- The subject or entity type involved.
- Known conditions from the question or existing evidence.
- The target document scope to search.
- Facts already confirmed so we do not search redundantly.

Never state unverified assumptions inside a gap description as fact. If the first document only says support verifies the order, do not assume support also holds approval authority.

## 7. Generating Targeted Follow-Up Queries

Subsequent queries must target the exact missing pieces, preserve question constraints, and leverage terminology discovered in known sources.

For example:

| Gap | Follow-Up Query |
|---|---|
| Exceptions after 30 days | "What are the refund exception conditions when a customer submits a request more than 30 days after purchase?" |
| Approval authority | "Which role is authorized to approve overdue refund exception requests?" |
| SLA | "What is the maximum processing SLA for a refund after an exception request is approved?" |

Follow-up queries should:

- Target one unsupported requirement.
- Preserve relevant subjects, timeframes, units, and conditions.
- Use aliases or official terminology discovered in retrieved docs.
- Avoid broadening into generic topics that do not close the gap.
- Not presuppose the answer the system is trying to find.
- Optionally include identified document IDs or types when filters allow.

If the initial query was "refund after 30 days", a follow-up query must not drop the 30-day threshold and search for "refund policy" in general. Dropping constraints pulls in documents that fail to address the specific scenario.

## 8. Example of an Iterative Retrieval Chain

Suppose a user asks:

~~~text
Under what circumstances can a customer get an order refund after 30 days,
who approves it, and how long does it take at most?
~~~

**Round 1 — Initial retrieval**

Query:

~~~text
Refund policy for orders after 30 days
~~~

Results surface the general guide. It states that customers submit a request, support verifies the order, and the request is forwarded to the relevant department. Assessment:

- General workflow: SUPPORTED.
- Exception conditions after 30 days: MISSING.
- Approval authority: PARTIAL.
- Maximum processing time: MISSING.

**Round 2 — Finding exceptions and authority**

The system issues two focused queries:

~~~text
Conditions for accepting a refund more than 30 days after purchase date.
Role authorized to approve overdue refund exceptions.
~~~

Results surface a policy appendix describing defective-product cases and stating that an operations manager holds approval authority. Assessment:

- Exception conditions: SUPPORTED.
- Approval authority: SUPPORTED.
- Maximum processing time: MISSING.

**Round 3 — Finding the SLA**

Query:

~~~text
Maximum refund processing SLA after an exception request is approved.
~~~

Results locate the accounting procedure specifying the processing deadline. The system verifies the document's version and applicability scope.

**Completion**

If all three requirements have valid, non-conflicting evidence, the system builds the context and generates the answer. If the SLA does not appear in the corpus after exhausting the budget or checking authoritative sources, the answer must explicitly state which part lacks evidence.

This example illustrates that each retrieval round serves a distinct purpose. The next round is driven by the current state of gathered evidence, not by repeating the original question.

## 9. Merging Results Across Rounds

Multiple retrieval rounds can return the same `Document` or chunk. Concatenating every result into context wastes tokens on duplicates and distorts how much independent evidence exists.

A merging workflow should:

1. Preserve stable IDs for `Document`s and chunks.
2. Deduplicate records by identifier within the appropriate scope.
3. If content matches across different IDs, preserve provenance and source links.
4. Track which query/round discovered each result.
5. Keep original per-round retrieval scores separate from reranker scores.
6. Merge or rerank across the deduplicated candidate set.
7. Select final context according to the token budget and requirement coverage.

For instance, a chunk retrieved in both round 1 and round 3 is not two independent pieces of evidence. The system can record that multiple queries matched it, while including its text only once in the context.

When multiple sources carry identical text, never discard provenance. An official policy document and an informational FAQ may share wording while carrying different authority. Citations must point to the authoritative source that the user is authorized to view.

## 10. Handling Conflicting Evidence

Additional retrieval may uncover a new source that contradicts initial evidence. This is not always a retrieval error; two documents may apply to different groups or effective dates.

For example:

- General policy allows up to 6 remote work days per month.
- An appendix for on-call operations staff caps it at 4 days.
- An older document lists 8 days but has expired.

Before declaring a conflict, check:

- Version and effective dates.
- Target audience or organizational unit.
- Geographic and tenant scope.
- Approval status.
- Issuing source and authority level.
- Precedence between general policy and specific appendices.

If a specific rule supersedes a general rule under defined policy, the system can select the applicable source. If it is unclear which group the user belongs to or no precedence rule exists, ask for clarification or present both scopes. Never let higher similarity scores arbitrarily decide which policy is authoritative.

## 11. Multi-Hop Retrieval and Dependency Chains

Some questions require multi-step discovery, where an earlier step supplies the entity or condition needed for the next step.

For example:

~~~text
Question:
Who approves a contractor's production system access request,
and what training must the approver have completed?
~~~

This may require:

1. Finding the contractor access provisioning workflow.
2. Identifying the approving role for that production access tier.
3. Using that role or approver group to look up training requirements.
4. Checking whether training requirements remain valid for that role and timeframe.

This is a multi-hop chain. If step 1 fails to establish the access tier, step 2 may pick the wrong role. If step 2 yields no evidence, do not assume a role just to continue searching training docs.

Model dependencies explicitly across sub-questions:

~~~text
Q1: What is the requested access type and scope?
 |
 v
Q2: Who holds authority to approve that access type?
 |
 v
Q3: What training must that approving role complete?
~~~

Independent sub-questions can run in parallel. Dependent sub-questions must wait for prior results and validate inputs before proceeding.

## 12. When Should Retrieval Run in Parallel?

Not every round must execute sequentially. When a question splits into independent parts, sub-queries can be generated right after planning and run concurrently.

For example, the refund policy question has three independent parts:

- Refund eligibility conditions.
- Approval authority.
- Processing deadline.

With no dependencies among them, sending all three queries simultaneously lowers latency. Afterwards, merge results and evaluate coverage.

Use sequential execution when:

- The next query depends on an entity discovered in the prior step.
- Version or scope must be resolved before looking up exceptions.
- Earlier results narrow down terminology or target sources.
- You need to avoid issuing queries built on unverified assumptions.

Use parallel execution when:

- Sub-questions are well-defined and independent.
- All queries share the same security context and filters.
- The backend can handle the concurrency.
- Request and latency budgets permit.

Both can be combined: run independent branches in parallel within a round, then proceed sequentially for dependent hops.

## 13. Stopping Conditions for the Retrieval Loop

Every loop requires clear stopping criteria. Without them, the system may keep generating queries even when no new evidence can be found.

Common stopping conditions include:

- All critical evidence requirements reach SUPPORTED.
- Remaining gaps are confirmed to have no matching docs after searching authoritative sources.
- New queries yield no unique evidence or fail to improve coverage.
- Duplicate candidate rate spikes.
- Maximum iteration count is reached.
- Token, request, time, or cost budget is exhausted.
- A conflict is detected that requires user input to resolve conditions.
- Safe retrieval cannot proceed due to ACL or source errors.

A stopping policy can pair quality conditions with hard technical limits. For example, stop once all mandatory claims have verified evidence, or stop after at most three rounds even if a secondary claim remains unresolved—in which case the answer must clearly disclose the unsupported secondary part.

Never rely on a single similarity threshold as the criterion for "sufficient evidence". Similarity scores depend on the embedding model and corpus and cannot prove that key conditions have been satisfied.

## 14. Preventing Duplicate Queries and Futile Loops

A retrieval loop can stall when every round generates phrasings nearly identical to the previous round. For example, failing to find an SLA, the planner generates "refund processing time", "refund deadline", and "how long does a refund take", all retrieving the same documents.

To prevent this:

- Track executed queries alongside a fingerprint or normalized form.
- Compare new queries against prior queries within the same request.
- Record empty result sets and already-checked sources.
- Avoid re-querying the same documents unless new constraints were added.
- Require the gap planner to explain what new information differentiates the next query.
- Stop if a new query adds neither new relevant evidence nor coverage.

Query similarity can help detect near-duplicates, but do not discard a query purely for lexical similarity when its scope differs. For example, "SLA for standard refunds" and "SLA for exception refunds" look lexically close yet target different requirements.

## 15. Designing the Orchestrator in Spring AI

Spring AI provides building blocks for chat, embeddings, vector stores, and retrieval-augmented generation. For iterative retrieval, applications usually need a use-case-level orchestrator to manage state across multiple search calls.

A `RetrievalAugmentationAdvisor` fits standard RAG flows well. However, when you need to evaluate retrieved evidence and formulate follow-up queries based on prior results, the application needs loop control at the orchestration layer. You can call `VectorStore` or a retriever repeatedly through an adapter, then pass the final evidence set into generation.

Separate responsibilities clearly:

- `EvidenceRetriever`: fetches `Document`s given a query and security filter.
- `EvidenceEvaluator`: assesses support level for each requirement.
- `GapQueryPlanner`: generates follow-up queries from gaps.
- `EvidenceMerger`: deduplicates and preserves provenance.
- `EvidenceRanker`: reranks candidates when needed.
- `RetrievalBudget`: tracks rounds, requests, tokens, and deadlines.
- `AnswerGenerator`: generates the final answer once evidence criteria are met.

The interfaces and records below are application-defined contracts, not mandatory Spring AI APIs.

~~~java
public record EvidenceRequirement(
    String id,
    String description,
    String status
) {}

public record RetrievalGap(
    String requirementId,
    String missingInformation,
    String targetedQuery
) {}

public record EvidenceAssessment(
    List<EvidenceRequirement> requirements,
    List<RetrievalGap> gaps,
    boolean sufficient
) {}

public record RetrievalState(
    String originalQuestion,
    List<EvidenceRequirement> requirements,
    List<Document> evidence,
    Set<String> executedQueryKeys,
    int iteration
) {}
~~~

Explicit state lets the system track what has been found, what remains missing, and how much budget has been spent. Never rely on free-form prose inside a prompt to hold the entire orchestration state.

## 16. Pseudocode for the Iterative Retrieval Loop

The snippet below illustrates how orchestration logic can be structured in a service. `EvidenceRetriever`, `EvidenceEvaluator`, `GapQueryPlanner`, and `EvidenceMerger` are implemented by the application using Spring AI components and vector store adapters.

~~~java
public RetrievalState retrieveUntilSufficient(
        String question,
        RetrievalBudget budget,
        SecurityContext securityContext) {

    List<EvidenceRequirement> requirements =
        requirementPlanner.plan(question);

    RetrievalState state = RetrievalState.initial(
        question, requirements
    );

    while (budget.canContinue(state.iteration())) {
        List<Document> initialOrAdditional =
            state.iteration() == 0
                ? evidenceRetriever.search(
                    question, securityContext, budget
                  )
                : List.of();

        state = state.withEvidence(
            evidenceMerger.merge(
                state.evidence(), initialOrAdditional
            )
        );

        EvidenceAssessment assessment =
            evidenceEvaluator.evaluate(
                question,
                state.requirements(),
                state.evidence()
            );

        state = state.withAssessment(assessment);

        if (assessment.sufficient()) {
            return state;
        }

        List<RetrievalGap> gaps =
            gapQueryPlanner.plan(
                question,
                assessment,
                state.executedQueryKeys()
            );

        if (gaps.isEmpty()) {
            return state;
        }

        List<Document> additional = new ArrayList<>();

        for (RetrievalGap gap : gaps) {
            if (!budget.canIssueAnotherQuery()) {
                break;
            }

            String key = normalizeQueryKey(gap.targetedQuery());
            if (!state.executedQueryKeys().add(key)) {
                continue;
            }

            additional.addAll(
                evidenceRetriever.search(
                    gap.targetedQuery(),
                    securityContext,
                    budget
                )
            );
        }

        state = state.withEvidence(
            evidenceMerger.merge(state.evidence(), additional)
        ).nextIteration();
    }

    return state;
}
~~~

This is orchestration pseudocode, not copy-paste compilable code. Helpers such as `initial`, `withEvidence`, `withAssessment`, `nextIteration`, `normalizeQueryKey`, and `canContinue` are application-defined. Production code must also handle provider failures, timeouts, concurrency, empty results, and `UNVERIFIABLE` states.

Key invariants in this example:

- The original question is preserved throughout the request lifecycle.
- Every retrieval call uses the same authenticated security context.
- Executed queries are recorded to prevent repeats.
- Evidence is merged incrementally rather than overwritten by the latest round.
- The loop stops when evidence is sufficient or the budget is exhausted.

## 17. Connecting the Retriever to VectorStore

An adapter translates follow-up queries into vector store searches. Method names and `SearchRequest` construction vary across Spring AI versions and vector store providers, so keep provider specifics encapsulated inside the adapter.

Conceptual interface:

~~~java
public interface EvidenceRetriever {
    List<Document> search(
        String query,
        SecurityContext securityContext,
        RetrievalBudget budget
    );
}
~~~

The implementation can use `VectorStore` or `VectorStoreDocumentRetriever` to fetch `Document`s. On every search call:

- Apply server-generated tenant and ACL filters.
- Cap top K.
- Enforce a timeout aligned with the remaining deadline.
- Log the query ID and retrieval round.
- Preserve source and version metadata.
- Never leak unauthorized results into the evaluator or gap planner.

Never allow the gap planner to generate arbitrary metadata filters. The model may propose search terms, but tenant, collection, namespace, and ACL rules must be set by the application from the security context.

## 18. Bounding Context and Selecting Final Evidence

Iterative retrieval can gather more evidence than fits in the context window. Therefore, after merging, the system still needs to pick the best passages.

Steps to follow:

1. Remove out-of-scope and duplicate records.
2. Prioritize authoritative, currently active documents.
3. Rerank against the question and evidence requirements.
4. Ensure coverage across every critical claim.
5. Enforce the total context token budget.
6. Preserve provenance and citations for every selected passage.

Do not blindly take a global top N if doing so leaves one evidence requirement completely unsupported. For instance, if there are three requirements—exceptions, approval, and SLA—the context selector should verify each group has supporting passages before allocating remaining tokens to supplemental docs.

If not all evidence fits in context, prioritize by question criticality and source authority. Any passage dropped from context must not be treated as supporting the final answer.

## 19. Enforcing ACLs Across Every Retrieval Round

Every round represents a new data access operation. Having filtered permissions in round 1 does not mean subsequent rounds can run unfiltered.

Core rules:

- Authenticate the principal and tenant at request entry.
- Use an immutable security context throughout the loop.
- Build mandatory server-side filters for every query.
- Never extract tenant or role from an LLM-generated query.
- Never use results from one round to widen permissions in the next round.
- Check permissions before passing `Document`s to the reranker, evaluator, or generation model.
- Partition caches by tenant, principal, and policy version.
- Re-verify permissions when building citations or opening sources.

For example, the gap planner detects a need to check "the appendix for the HR team". That is merely search text; it does not grant permission to read HR documents. The retriever must still enforce the current user's ACLs.

If ACLs change mid-loop, apply a consistent policy: either snapshot permissions per request or re-check current policy on every read. Never continue using previously retrieved records if access was revoked and policy requires re-verification.

## 20. Controlling Cost, Latency, and Budget

Every extra round adds embedding, vector search, reranking, and LLM evaluation costs. Thus, a retrieval loop needs explicit budgets.

Limits to enforce:

- Maximum number of iterations.
- Maximum queries per iteration.
- Total retriever calls.
- Top K per query.
- Total unique `Document`s.
- Total tokens allocated to evaluators and context.
- Overall request deadline.
- Cost budget or provider quota.
- Maximum concurrency and retries.

Illustrative configuration:

| Parameter | Trial Value | Purpose |
|---|---:|---|
| Max iterations | 3 | Prevent infinite loops |
| Additional queries per round | 2 | Bound fan-out |
| Top K per query | 5 | Control candidate pool |
| Total unique candidates | 30 | Bound merge/rerank |
| Retrieval deadline | 4 seconds | Protect latency budget |
| Context budget | Per model and app | Prevent exceeding context window |

These numbers are trial starting points, not Spring AI defaults. Measure against your actual corpus, vector store, models, and traffic.

Lower costs by running rule-based sufficiency checks before invoking an LLM evaluator, running independent queries concurrently, deduplicating before reranking, and expanding only when gaps impact the answer. Caching is safe only when keyed by query, evidence version, tenant, ACLs, and model version.

## 21. Handling Errors, Timeouts, and Fallbacks

A retrieval round can fail due to vector store errors, provider quota exhaustion, evaluator timeouts, or unreadable sources. Never treat every failure as "no evidence exists".

Distinguish clearly:

| Situation | Appropriate Status | Action |
|---|---|---|
| Search succeeded with zero hits | MISSING | Try another query if justified and within budget |
| Search timed out | UNVERIFIABLE | Bounded retry or stop per deadline |
| ACL denied | Access denied | Stop branch; never broaden query to bypass permissions |
| Evaluator failed | UNVERIFIABLE | Fall back to deterministic checks if sufficient, else stop |
| Conflicting sources | CONFLICTED | Check version, authority, and scope |
| Budget exhausted | Incomplete | Answer supported parts and explicitly disclose gaps |
| Gap planner produces duplicate queries | No progress | Terminate loop |

Fallbacks may retain evidence already retrieved and verified. However, if the sufficiency check itself fails, never declare the evidence set sufficient. Restrict the answer to verified claims or ask the user to retry.

## 22. Generating Answers Only After Sufficient Evidence

Once the retrieval loop terminates, pass the evidence status into generation. Never send a raw list of `Document`s and expect the model to guess which parts went unfound.

Context should include:

- The original question.
- Evidence requirements and their statuses.
- Permitted source passages.
- Citation IDs and necessary version metadata.
- Remaining gaps or conflicting sources.
- Instructions forbidding speculation on unsupported parts.

Example instructions:

~~~text
Answer based on the original question and the provided evidence passages.
Every policy statement must be backed by a source.
Do not invent details for any requirement marked MISSING.
If sources conflict, state their scope and versions clearly.
If part of the question lacks evidence, explicitly state that limitation.
Do not treat query outputs or conversation history as verified evidence.
~~~

After generation, validate claims and citations statement by statement. Passing the loop's sufficiency check does not guarantee the model will phrase everything faithfully; answer validation remains an independent necessity.

## 23. Evaluating Iterative Retrieval Effectiveness

Evaluate both evidence completeness and the cost of extra rounds. Counting retrieved `Document`s alone can make a system look productive even when new results add zero value.

Your evaluation dataset should include:

- Single-part and multi-part questions.
- Multi-source questions.
- Dependent multi-hop questions.
- Questions involving exceptions or conditions.
- Underspecified or unanswerable questions in the corpus.
- Questions with conflicting old and new sources.
- Questions where initial retrieval looks good but misses one critical claim.

Useful metrics:

| Metric | Meaning |
|---|---|
| Evidence requirement coverage | Share of evidence requirements marked supported |
| Claim support coverage | Share of final claims backed by valid evidence |
| Recall@K | Ability to surface relevant evidence |
| Precision@K | Share of retrieved items that are genuinely relevant |
| Marginal evidence gain | Count of new relevant evidence items added per round |
| Duplicate rate | Rate of duplicate candidates across rounds |
| Unsupported answer rate | Rate of answers containing unsupported claims |
| Clarification / abstention rate | How often clarification or abstention occurs |
| Iteration count | Average iterations per request |
| Latency and cost | End-to-end time and cost per question |

Compare at least two configurations: single-pass retrieval and conditional iterative retrieval. Hold the corpus, chunking, embeddings, ACLs, reranker, and generation model constant wherever possible. Evaluate on the same question set and relevance judgments.

Track marginal gain closely: does each extra round find useful new evidence? If rounds 2 and 3 mostly pull duplicates—raising cost without improving coverage—tune the gap planner or stopping criteria.

## 24. Observing the Retrieval Loop in Production

To debug an answer, you need visibility into what each round found and why the loop continued or stopped.

Log and trace:

- Protected request ID and conversation ID.
- Iteration count and queries per iteration.
- Original query and log-safe query keys.
- Evidence requirement IDs and statuses before/after each round.
- Raw candidate counts, unique `Document` counts, and duplicate rates.
- Source IDs, versions, and validity states within permitted bounds.
- Queries skipped due to deduplication or budget exhaustion.
- Latency breakdown across retriever, evaluator, merger, and reranker.
- Provider tokens, request counts, retries, and estimated cost.
- Stop reason: sufficient evidence, no progress, conflict, budget exhausted, or error.
- Generation and answer validation outcomes as metadata.

Do not dump sensitive content or raw prompts containing user data into default logs. Log IDs, hashes, statuses, and error codes; if storing payloads for audit, apply strict access controls and retention policies.

## 25. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Repeating the original query every round | Results barely change | Generate queries from specific gaps |
| Letting the LLM loop indefinitely | Unbounded cost and latency | Enforce max iterations, deadlines, and request budgets |
| Treating high top-K scores as sufficient | Misses required claims or conditions | Evaluate against explicit evidence requirements |
| Generating overly broad follow-up queries | Pulls noise and causes drift | Preserve subjects, conditions, and scope |
| Overwriting prior evidence with latest-round results | Loses good evidence from earlier rounds | Merge incrementally and deduplicate |
| Dropping provenance | Broken citations and zero auditability | Preserve source and per-round rank |
| Mixing incompatible document versions | Applies stale or superseded policy | Check version and effective dates |
| Letting model-generated queries control ACLs | Risk of crossing data boundaries | Enforce server-side permission filters every round |
| Continuing after evaluator failures | Confuses technical errors with missing evidence | Distinguish `UNVERIFIABLE` from `MISSING` |
| Ignoring marginal gain | Keeps searching while adding zero value | Track newly discovered evidence per round |
| Generation unaware of remaining gaps | Model fabricates missing pieces | Pass coverage status into the prompt |
| Skipping final answer validation | Unsupported claims reach users | Validate claims and citations |

## 26. Implementation Workflow

When introducing iterative retrieval into a Spring AI RAG application, proceed in order:

1. Identify question groups that genuinely require multiple sources or multiple hops.
2. Define evidence requirements and criticality per requirement.
3. Establish a single-pass retrieval baseline.
4. Build an evaluator returning per-requirement statuses.
5. Build a gap planner that emits queries strictly for missing or unverified parts.
6. Build a retriever adapter enforcing ACLs and budgets on every call.
7. Merge results by ID while preserving provenance and version.
8. Add reranking and context selection as needed.
9. Configure max iterations, timeouts, request/token budgets, and no-progress stopping.
10. Handle `MISSING`, `CONFLICTED`, and `UNVERIFIABLE` states explicitly.
11. Generate answers only when evidence is sufficient or limitations are clearly scoped.
12. Verify claims and citations post-generation.
13. Measure coverage, marginal gain, latency, cost, and abstention rates.

Start with a single conditional follow-up round. Expand to deeper multi-round or multi-hop orchestration only after evaluation data justifies it.

## 27. Pre-Release Checklist

- Questions are decomposed into verifiable evidence requirements.
- Each requirement tracks its own coverage status.
- Round 1 uses the original or properly contextualized query.
- Each subsequent round targets a specific identified gap.
- Follow-up queries preserve subject, conditions, timeframe, and scope.
- Independent queries run in parallel where appropriate; dependent ones run sequentially.
- Results across rounds are merged and deduplicated without overwriting earlier evidence.
- Provenance, version, authority, and citations are preserved.
- ACL and tenant filters are enforced on every retrieval call.
- Query history prevents stagnant repeated queries.
- Caps exist for iterations, top K, concurrency, tokens, timeouts, and cost.
- `MISSING`, `CONFLICTED`, and `UNVERIFIABLE` are handled distinctly.
- Stopping conditions check both coverage and marginal gain.
- Generation receives the status of any unsupported requirements.
- Claims and citations are validated post-generation.
- Evaluated across single-pass, multi-part, multi-hop, and unanswerable question sets.
- Iteration count, evidence gain, duplicate rate, latency, and cost are monitored.

Iterative retrieval lets RAG keep searching when initial evidence fails to cover the full question. In Spring AI, applications can implement this pattern via an orchestration layer managing repeated retriever calls, coverage evaluation, follow-up query planning, and `Document` merging. When each round targets a clear gap, ACLs stay consistent, and budgets and stopping rules are enforced, the system can gather enough evidence for complex questions while still knowing when to stop, ask for clarification, or acknowledge that the knowledge base lacks an answer.
