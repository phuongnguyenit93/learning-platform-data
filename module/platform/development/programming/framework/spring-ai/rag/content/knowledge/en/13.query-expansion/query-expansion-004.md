# Decomposing Multi-Part Questions into Sub-Queries

A RAG question may contain multiple requirements that need to be looked up across different parts of the knowledge base. For example: “Compare the access granting and revocation processes for offboarding employees, stating the approver, processing deadline, and audit evidence”. A single embedding query might retrieve general passages about access management while missing details on deadlines, roles, or evidence for each process.

Query decomposition transforms a composite question into a set of smaller sub-queries, each focusing on a single point needing evidence. In Spring AI, `QueryExpander` is the appropriate abstraction for this step: it accepts a `Query` and returns a `List<Query>`. `RetrievalAugmentationAdvisor` can run retrieval for each query, combine the documents, and pass the merged evidence set to the answer-generation step.

Good decomposition increases retrieval coverage and clarifies which parts have evidence and which lack it. However, splitting too finely or generating duplicate queries increases search calls, context size, and cost. It is therefore essential to preserve the original intent, shared conditions of the question, and relationships among sub-queries.

## 1. Identifying Questions That Need Decomposition

Not every long question needs decomposition. A wordy question asking for a single piece of information may only need rewriting. Consider decomposition when a question shows one or more of these signs:

- **Multiple targets:** asks about multiple systems, products, teams, policies, or versions.
- **Multiple aspects:** simultaneously asks about cause, process, responsibility, deadline, cost, or risk.
- **Multiple operations needing separate evidence:** comparing, evaluating, summarizing, or checking compliance.
- **Multiple independent conditions:** each condition may reside in a different document or data source.
- **Multi-step dependencies:** requires finding one fact first before using that fact to form the next query.

For example, the question “Under the onboarding access policy, who approves access, which department provisions it, and how long does it take to complete?” has three distinct points to look up: approver, provisioning team, and deadline. A single broad query might fail to retrieve evidence for all three.

Conversely, “What is the access granting process?” has only one primary goal. You can use the original query or a rewrite step to phrase it more clearly; splitting it into multiple queries provides no clear benefit.

## 2. Distinguishing Decomposition from Rewrite and Multi-Query Expansion

These three techniques are often grouped together as “query expansion”, yet they solve different problems:

| Technique | Goal | Example Output |
|---|---|---|
| Query rewriting | Rewrite one question to make it easier to search while keeping one goal | “What is the approval deadline for an access request?” |
| Multi-query expansion | Generate multiple phrasings or semantic perspectives for the same goal | “How long does access approval take?”, “What is the access approval SLA?” |
| Query decomposition | Split a multi-goal question into distinct sub-queries | “Who approves?”, “Which department provisions access?”, “What is the completion deadline?” |

Spring AI's `MultiQueryExpander` generates semantically diverse query variants. This component can help retrieve more evidence and can also assist with complex problems, though it does not guarantee that each output query corresponds to an independent point in the question. If a requirement demands one query per specific point, use a custom `QueryExpander` with explicit decomposition rules.

Another example:

**Original question:**

> When an employee leaves, how does the system revoke access, who is responsible, when must it be completed, and what evidence must be retained?

**Sub-queries:**

1. What are the steps in the access revocation process when an employee offboards?
2. Which role is responsible for initiating, approving, and executing access revocation?
3. What is the deadline for revoking access after an employee offboards?
4. What logs or evidence must be retained to prove access has been revoked?

These four queries have distinct goals while keeping the shared condition “employee offboards”. Dropping that condition could cause a query to mistakenly retrieve revocation procedures for role changes or security incidents.

## 3. Principles for Generating Sub-Queries

### 3.1. Each query should ask for only one point needing evidence

A good sub-query can be answered by a relatively clear group of documents. Avoid producing queries that still contain multiple independent points, as they inherit the same problem as the original question.

For example:

| Not Split Enough | Clearer Sub-Queries |
|---|---|
| “Who approves and what is the deadline for granting access?” | “Which role approves access requests?”; “What is the processing deadline for access requests?” |
| “What are the steps for granting and revoking access?” | “What are the steps for granting access?”; “What are the steps for revoking access?” |
| “Cost, performance, and risk of option A vs. B?” | “What are the costs of A and B?”; “How do A and B perform?”; “What are the risks of A and B?” |

Do not split down to the point where every keyword becomes a query. Overly short queries like “deadline”, “approver”, or “evidence” lack subject context and easily pull wrong documents.

### 3.2. Preserve shared conditions

Attributes such as target subject, time, environment, version, tenant, or process type must be preserved in relevant queries. For instance, if the question asks about “contractor accounts in production”, do not generate a subquery asking merely for “account revocation process” and drop those two conditions.

You can model shared conditions as a context block:

```text
Shared topic: access management
Target: contractor accounts
Environment: production
Scenario: employee contract termination

Sub-queries:
- Who approves access revocation for contractor accounts?
- Which systems must have access revoked when a contract ends?
- What is the deadline for completing access revocation in production?
```

Shared conditions can be repeated in each query so embeddings and the retriever understand the context. Authorization constraints such as tenant or access scope must be enforced via server-generated metadata filters; do not rely on LLM-generated wording to protect data.

### 3.3. Preserve relationships between points

A comparative question must apply the same criteria across targets. If the user asks to compare A and B on cost, sub-queries must gather costs for both A and B or form symmetric pairs of queries. If queries are only created for A, the final answer may lack evidence for B.

For questions with causal or sequential dependencies, running queries in parallel is not always appropriate. For example, “Based on the latest policy version, is the current process compliant?” requires identifying the active version first before checking the process against it. You can split this into sequential stages rather than independent queries.

## 4. Decomposition Workflow in RAG

A typical pipeline includes these steps:

1. Receive the original question and permitted conversation context.
2. Determine how many points in the question require independent evidence.
3. Generate the sub-query list while preserving shared conditions and scope.
4. Check for empty, duplicate, out-of-scope, or excessive queries.
5. Run retrieval for each query.
6. Merge results, deduplicate documents, and preserve source information.
7. Rerank or filter the merged evidence set.
8. Synthesize the answer per point, clearly stating any missing evidence.

```mermaid
flowchart TD
    A[Multi-part question] --> B[Analyze intent and shared conditions]
    B --> C[QueryExpander]
    C --> D[Validate and normalize subqueries]
    D --> E[Sub-query 1]
    D --> F[Sub-query 2]
    D --> G[Sub-query N]
    H[(Vector store / data source)] --> E
    H --> F
    H --> G
    E --> I[DocumentJoiner]
    F --> I
    G --> I
    I --> J[Deduplication and reranking]
    J --> K[ContextAugmenter]
    K --> L[LLM synthesizes per point]
    L --> M[Answer and citations]
```

In Spring AI, `RetrievalAugmentationAdvisor` can orchestrate query expansion, parallel retrieval, and document joining. If specialized decomposition logic or dependent queries are needed, you can orchestrate the modules yourself instead of forcing the entire flow into one advisor.

## 5. QueryExpander in Spring AI

`QueryExpander` belongs to the package:

```java
org.springframework.ai.rag.preretrieval.query.expansion
```

This interface takes a `Query` and returns `List<Query>`. It serves as the common contract for both multi-query expansion and decomposition:

```java
public interface QueryExpander extends Function<Query, List<Query>> {

    List<Query> expand(Query query);
}
```

A `Query` can hold the question text, conversation history, and context. When creating child queries, preserve shared information relevant to downstream retrieval. If the application stores metadata filters or tenant scope in context, do not accidentally drop them when constructing new queries.

### 5.1. Using MultiQueryExpander

Spring AI provides `MultiQueryExpander`, which uses an LLM to generate multiple semantically diverse query variants:

```java
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;

MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(4)
    .build();

List<Query> queries = expander.expand(
    new Query("How do I deploy a Spring Boot application?")
);
```

By default, `MultiQueryExpander` includes the original query in the result list. You can disable this with `includeOriginal(false)` if you only want to use the generated variants:

```java
MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(4)
    .includeOriginal(false)
    .build();
```

`numberOfQueries` configures how many expanded queries the expander requests; the actual query count used for retrieval also depends on whether the original query is kept and the behavior of the version in use. You can customize `promptTemplate(...)` to adjust how variants are generated. When using it for decomposition, instruct the model to produce questions focused on distinct aspects rather than merely rephrasing the same point.

Note: `MultiQueryExpander` is a general-purpose query expansion tool. If you need to guarantee that every part of a composite question gets its own dedicated subquery, validate the output or implement a specialized `QueryExpander`.

### 5.2. Customizing QueryExpander for Decomposition

For multi-part problems, you can create a planner that returns atomic queries. The example below separates planning into its own interface so it can easily be backed by business rules, an LLM, or an analysis service:

```java
public interface SubQuestionPlanner {
    List<String> decompose(String originalQuestion);
}

public class AtomicQueryExpander implements QueryExpander {

    private final SubQuestionPlanner planner;

    public AtomicQueryExpander(SubQuestionPlanner planner) {
        this.planner = planner;
    }

    @Override
    public List<Query> expand(Query original) {
        List<String> parts = planner.decompose(original.text());

        LinkedHashSet<String> uniqueParts = parts.stream()
            .map(String::trim)
            .filter(text -> !text.isBlank())
            .collect(Collectors.toCollection(LinkedHashSet::new));

        if (uniqueParts.isEmpty()) {
            return List.of(original);
        }

        return uniqueParts.stream()
            .map(text -> original.mutate().text(text).build())
            .toList();
    }
}
```

`SubQuestionPlanner` is an application-defined interface, not a Spring AI API. It can call an LLM with structured output or apply rules for known question patterns. For example, a planner prompt should instruct:

- Identify all question points that require separate evidence.
- Create one short, self-contained query for each point.
- Repeat necessary shared conditions in every query.
- Preserve the exact target, time, version, and scope of the question.
- Do not add assumptions or invent requirements not stated by the user.
- Remove duplicate points and cap the number of subqueries.
- Return the original query if there is no clear reason to decompose.

`original.mutate().text(text).build()` builds child queries based on the original query. If the system uses history or context, verify they are preserved and security filters are not dropped. Do not reconstruct queries from text alone if doing so loses tenant, permissions, or required conversational state.

## 6. Integrating QueryExpander with RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` accepts a `QueryExpander`, a `DocumentRetriever`, and a `DocumentJoiner`. When a query expander is present, the advisor expands the question into multiple queries, runs retrieval for each query in parallel using a task executor, and then merges the documents.

Example with `MultiQueryExpander`:

```java
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryExpander(queryExpander)
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.60)
        .build())
    .documentJoiner(new ConcatenationDocumentJoiner())
    .taskExecutor(taskExecutor)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

The snippet illustrates the current Spring AI 2.x API; check packages and builder signatures against your release train. `chatClientBuilder` configures the query-generation model; set a low temperature so generated queries stay stable. `taskExecutor` is an application-configured executor controlling concurrent retrieval tasks. If no query expander is supplied, the advisor executes a single query.

`ConcatenationDocumentJoiner` combines `Document` lists retrieved from multiple queries. The joiner can remove duplicate records; ranking and score-preservation behavior depend on the implementation. When rank-based score fusion or detailed provenance preservation is needed, choose or implement an appropriate `DocumentJoiner`.

### 6.1. Merging Documents Manually

If you want step-by-step control, you can call `QueryExpander` and `DocumentRetriever` separately and pass results to `DocumentJoiner`:

```java
Query original = new Query(question);
List<Query> subQueries = queryExpander.expand(original);

Map<Query, List<List<Document>>> resultsByQuery = new LinkedHashMap<>();
for (Query subQuery : subQueries) {
    List<Document> documents = documentRetriever.retrieve(subQuery);
    resultsByQuery.put(subQuery, List.of(documents));
}

List<Document> mergedDocuments = documentJoiner.join(resultsByQuery);
```

The `Map<Query, List<List<Document>>>` type lets the joiner represent results from multiple sources per query. In the example there is only one retriever, so the source list holds one `List<Document>`. With multiple sources, you can add each retriever's results to the corresponding list. For parallel retrieval, use a bounded executor instead of spawning unbounded tasks.

## 7. Designing Decomposition for Comparative and Synthesis Questions

### Comparative questions

For a question like “Compare options A and B on cost, performance, and risk”, ensure queries cover both options and all three criteria. You can build a matrix:

| Criterion | Sub-Query |
|---|---|
| Cost | What are the implementation and operating costs of A? |
| Cost | What are the implementation and operating costs of B? |
| Performance | What are the performance metrics of A? |
| Performance | What are the performance metrics of B? |
| Risk | What are the main risks of A? |
| Risk | What are the main risks of B? |

After retrieval, the final answer must compare criterion by criterion and only state conclusions when evidence exists for both options. If only A's cost is found while B's data is missing, state clearly that the comparison lacks sufficient evidence.

### Sequential dependent questions

For example: “Find the policy effective on October 1, then check whether the current process complies with that policy”. The first query identifies the policy document/version. The second query must use the first result as its comparison baseline. Do not run both queries in parallel if the second query depends on the document retrieved in the first step.

You can model a sequential flow:

```mermaid
flowchart TD
    A[Multi-step question] --> B[Query 1: identify effective policy]
    B --> C[Read version and clauses]
    C --> D[Build Query 2 based on step 1 evidence]
    D --> E[Retrieve current process]
    E --> F[Check each requirement]
    F --> G[Conclusion with supporting evidence]
```

Decomposition does not mean every query must run in parallel. Distinguish independent subqueries from dependent steps to choose the right orchestration.

## 8. Merging and Preserving Evidence Provenance

When multiple subqueries match the same document, results may contain duplicate chunks. Without deduplication, the final prompt repeats evidence, wastes tokens, and causes the model to overweight information retrieved multiple times.

Merge by a stable identifier such as `Document.id` or `chunkId`, while preserving:

- Which sub-query retrieved the chunk.
- `sourceId`, `sourceVersion`, `chunkId`, and document locator.
- Original retrieval score and relative rank if available.
- Authorization check status and effective version.
- Which subquestions have evidence and which lack it.

`DocumentJoiner` merges documents into a unified set for generation. If you need to know which points a chunk supports, store a `subQueryId -> documentIds` mapping separately before joining or attach provenance to metadata through a controlled step. Do not assume the default joiner preserves full relationships between every query and every chunk.

After joining, you can use `DocumentPostProcessor` to rerank, filter low-relevance documents, or compress context. The reranker needs awareness of the overall question or per-subquery criteria. Reranking solely against an overly broad original question can push evidence for a small sub-point to the bottom.

## 9. Controlling Query Count, Context, and Cost

With N sub-queries each fetching up to K documents, candidate count before deduplication can reach N × K. A question split into 6 subqueries, each fetching 8 chunks, can generate up to 48 candidate chunks before joining and reranking.

Recommended limits include:

- Maximum number of subqueries per question.
- Maximum number of documents per subquery.
- Total document count after merging.
- Total token budget for the final context.
- Timeouts for planning and retrieval steps.
- Maximum concurrency of the task executor.
- Token and cost budget for the subquery-generation model.

Not every point requires a separate retrieval call. Two points sharing the same topic or data source can be combined as long as results remain verifiable per criterion. If a question has only one point, keeping the original query is usually cheaper and faster.

Measure cost across the full request: one LLM call to decompose, N retrieval calls, an optional rerank step, and one final generation call. With `MultiQueryExpander`, increasing query count increases retrieval work even when executed in parallel. Parallelism lowers wall-clock wait time in some cases, but does not eliminate compute cost.

## 10. Security and Retrieval Scope Control

Every subquery must enforce the same access policy as the original question. The LLM must never modify tenant, user identity, role, or access scope during decomposition.

Core principles to maintain:

- Authenticate the user once on the server side and derive tenant/role from a trusted identity.
- Apply mandatory metadata filters to every retrieval call, including parallel branches.
- Never allow the query expander to create or modify authorization conditions.
- Check permissions against each data source if a subquery is routed to a different system.
- Treat LLM-generated queries as untrusted inputs; cap query count, length, and permitted targets.
- Treat retrieved documents as untrusted data; filter prompt injection and never let document contents grant tool permissions.
- Build citations from application-managed source metadata, never from LLM-invented URLs.

If metadata filters reside in `Query.context`, preserve that context when creating sub-queries. A common bug is calling `new Query(subQuestion)`, which drops tenant filters or dynamic retrieval constraints. In the custom expander example, `original.mutate()` keeps existing query attributes and only replaces the text.

## 11. Handling Sub-Queries That Return No Results

Not every subquery will find evidence. The knowledge base might document the access granting process without an SLA deadline, or cover full-time employees without covering contractors.

After retrieval, track status per subquery:

| Status | Meaning | How to Present in the Answer |
|---|---|---|
| `FOUND` | Matching documents exist | Answer and cite sources |
| `NO_EVIDENCE` | Retrieval succeeded but found no evidence | State clearly that information was not found |
| `RETRIEVAL_ERROR` | Vector store/source failed or timed out | Report incomplete lookup; do not treat as missing data |
| `OUT_OF_SCOPE` | Sub-question falls outside knowledge base scope | State scope limitation |
| `CONFLICTING_EVIDENCE` | Documents conflict or differ in version | Present the conflict and prioritize verified active rules |

Never let the model fill gaps by guessing. Structure the final answer point by point, with each point backed by evidence or its corresponding missing-evidence status. If a critical point lacks data, the overall conclusion must reflect that limitation.

## 12. Evaluating Decomposition Quality

Evaluation should check more than whether subqueries read cleanly. Verify that they accurately cover the user's requested points and actually improve retrieval.

| Evaluation Dimension | Question to Answer |
|---|---|
| Completeness | Does every important point have a corresponding subquery? |
| Atomicity | Does each subquery focus on a single evidence target? |
| Faithfulness | Are original intent, conditions, and scope preserved? |
| Redundancy | Are any queries duplicates or mere minor rewordings? |
| Retrieval coverage | Does expected evidence appear in top K of at least one subquery? |
| Join quality | Are duplicates removed and ranks and provenance preserved appropriately? |
| Answer completeness | Does the final answer address each point and clearly note missing parts? |
| Efficiency | Are latency, model calls, retrieved vectors, and cost reasonable? |

Create an evaluation set containing multi-part questions, expected subquestions, and evidence documents/chunks for each point. Compare single-query retrieval against decomposition retrieval on the same dataset. Track Recall@k per sub-point, not only aggregate Recall; a high overall score can hide a critical subquestion consistently being missed.

Also test single-point questions, overlapping points, shared conditions, negations, comparisons, multi-step dependent questions, out-of-scope questions, and questions involving sensitive data.

## 13. Common Issues and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Multiple queries all express the same point | Using multi-query expansion instead of decomposition | Use a planner that builds per-point subqueries and deduplicates |
| Drops a criterion from the original question | Planner lacks a coverage check | List question points first and map each point to at least one query |
| Sub-queries are too short and lack topic | Splitting by keywords only | Add topic and shared conditions to each query |
| Sub-queries change intent | LLM adds assumptions or narrows scope on its own | Keep original question, validate subqueries, and forbid inference |
| Retrieval results contain duplicates | Multiple queries hit the same chunk | Join by stable ID and rerank after merging |
| One point gets buried in a large context | Total topK too high or reranked by overly broad question | Cap budget, preserve per-subquery provenance, and select evidence per point |
| Answer asserts claims lacking documents | Model fills in missing pieces | Track per-subquery status and require explicit missing-evidence reporting |
| Queries run too slowly | Too many subqueries or unbounded concurrency | Cap query count, timeouts, and task executor |
| Subquery queries the wrong tenant | Context/filters lost when constructing new queries | Use `mutate()`, enforce server-side filters, and test isolation |
| Wrong conclusion due to parallel dependent steps | Dependencies were not modeled | Split workflow into sequential stages |

## 14. Recommended Implementation Workflow

1. Identify questions that have multiple goals requiring separate evidence.
2. Break the question into a list of sub-points, noting shared targets and conditions.
3. Choose `MultiQueryExpander` when diverse phrasings are needed; use a custom `QueryExpander` when atomic per-point subqueries are required.
4. Cap subquery count, length, and duplication.
5. Preserve history, context, and metadata filters when constructing child queries.
6. Run retrieval independently per query, in parallel when points have no dependencies.
7. Merge documents with `DocumentJoiner`, deduplicate, and retain provenance.
8. Rerank or compress context within the token budget.
9. Synthesize the answer point by point, cite sources, and state points lacking evidence.
10. Evaluate completeness, retrieval coverage, groundedness, citation correctness, latency, and cost.

Decomposing multi-part questions helps RAG retrieve evidence per goal rather than relying on one broad query. In Spring AI, `QueryExpander` provides the right extension point, `MultiQueryExpander` helps generate semantic variants, and `RetrievalAugmentationAdvisor` orchestrates retrieval and document joining. When sub-queries preserve shared conditions, remain appropriately bounded, and carry per-point evidence status, final answers become more complete, easier to verify, and less likely to mask gaps in the knowledge base.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — QueryExpander](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/QueryExpander.html)
- [Spring AI API — MultiQueryExpander](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html)
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html)
