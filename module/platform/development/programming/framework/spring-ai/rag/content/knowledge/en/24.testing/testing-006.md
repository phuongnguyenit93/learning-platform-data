# Testing Transformer, Expander, Joiner, and Post-Processor Chains

## Why Test the Entire Retrieval Chain?

In Retrieval-Augmented Generation (RAG), a question can pass through several stages before documents enter the prompt. A transformer normalizes or rewrites the question; an expander generates additional queries; a retriever finds candidates; a joiner merges results; and a post-processor filters or reranks `Document` objects. Each component can pass its own isolated tests while the chain still fails due to passing the wrong query, wrong execution order, dropped metadata, or skipped steps.

For example, a transformer turns the question "What if a key is exposed?" into a standalone query about the API key incident procedure. An expander generates additional queries on key revocation and service updates. Both queries retrieve complementary `Document` objects. The joiner merges the lists, and the post-processor selects the strongest supporting passages. If the post-processor receives the original question instead of the normalized one, or the joiner misses some results, the final context can lack critical evidence.

Spring AI provides abstractions to build retrieval augmentation chains. Tests must verify both each step's contract and how they coordinate:

- **QueryTransformer:** transforms the question before retrieval.
- **QueryExpander:** generates multiple queries from a single question.
- **DocumentJoiner:** combines `Document` lists from multiple queries or sources.
- **DocumentPostProcessor:** processes the retrieved `Document` set, such as filtering, reranking, or capping results.

In the **SPRING_AI_RAG** module, these steps directly impact the evidence placed in context, citations, latency, and cost. Your test suite must catch functional bugs, ordering bugs, and security boundary regressions before the pipeline reaches production.

## Distinguishing Component Tests and Chain Tests

Two complementary test layers are needed.

**Component testing (unit/component test)** tests a single transformer, expander, joiner, or post-processor with deterministic inputs. Tests focus on contracts, transformation rules, ordering, deduplication, limits, and missing-data handling.

**Integration testing** verifies that components are wired properly inside a real pipeline—for example via `RetrievalAugmentationAdvisor`. Tests verify that the transformed query reaches the right step, expanded queries are retrieved, results are joined, and post-processors execute before context reaches `ChatModel`.

A component test can prove a joiner keeps the first `Document` when IDs collide. It does not prove the advisor actually invokes that joiner during a request. Conversely, an integration test verifies the pipeline works end-to-end, but asserting only on the final answer makes it hard to pinpoint which component failed.

| Test layer | Scope | Question to answer |
|---|---|---|
| Unit test | Single component | Does the input produce an output matching the contract? |
| Contract test | Interfaces and adapters | Does the component obey the agreed semantics? |
| Pipeline test | Component chain | Does data flow in the right order without loss? |
| Integration test | Advisor, retriever, and model | Is the real Spring AI wiring correct? |
| Evaluation test | Retrieval/context quality | Does the final evidence answer the question? |

Do not replace all test layers with a single end-to-end test. When a test fails, small tests isolate the root cause; integration tests confirm components work together when composed.

## Define Input/Output Contracts

Before writing tests, define what each component accepts and returns. Spring AI RAG abstractions primarily operate on `Query` and `Document`.

| Component | Input | Output | What to verify |
|---|---|---|---|
| `QueryTransformer` | One `Query` | Transformed `Query` | Intent and identifiers preserved, query non-empty |
| `QueryExpander` | One `Query` | List of `Query` | Valid count, no unnecessary duplicates, no drift |
| `DocumentRetriever` | One `Query` | List of `Document` | Query, filters, and limits applied |
| `DocumentJoiner` | Multiple `Document` lists | One `Document` list | Ordering, duplicate IDs, provenance |
| `DocumentPostProcessor` | `Query` and `Document` list | Processed list | Filtering/reranking/topK and metadata |
| Context formatter | Final `Document` list | Context sent to model | Citations, boundaries, and token budget |

In a pipeline with an expander, the retriever is typically called for each `Query` produced by the expander. Those result lists are then passed to the joiner. The post-processor receives the joined set along with the appropriate query before building context.

~~~mermaid
flowchart TD
    Q[Original Query] --> T[QueryTransformer]
    T --> E[QueryExpander]
    E --> Q1[Query 1]
    E --> Q2[Query 2]
    E --> QN[Query N]
    Q1 --> R1[Retriever]
    Q2 --> R2[Retriever]
    QN --> RN[Retriever]
    R1 --> J[DocumentJoiner]
    R2 --> J
    RN --> J
    J --> P[DocumentPostProcessor]
    P --> C[Final Context]
    C --> G[ChatModel]
~~~

This diagram shows the logical flow. Exact ordering and configuration depend on the Spring AI version and advisor in use. Tests must rely on your project's dependency contract rather than assuming every builder or execution order is identical.

## Prepare Test Fixtures

Fixtures should be small, with stable IDs and enough metadata to trace data across the pipeline. Avoid using real documents or sensitive data in unit tests.

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

Query originalQuery = new Query(
        "What if an API key is exposed?"
);

Document policyChunk = new Document(
        "policy-v3-chunk-12",
        "An exposed API key must be revoked according to the incident response procedure.",
        Map.of(
                "source_id", "api-key-policy",
                "section_path", "4.2 Key revocation",
                "tenant_id", "tenant-test"
        )
);

Document runbookChunk = new Document(
        "runbook-v2-chunk-08",
        "After revocation, issue replacement credentials and update dependent services.",
        Map.of(
                "source_id", "incident-runbook",
                "section_path", "7.1 Replace credentials",
                "tenant_id", "tenant-test"
        )
);
~~~

Create dedicated fixtures for cases such as: two `Document` objects with distinct IDs; two `Document` objects with the same ID but different metadata; missing optional metadata; a `Document` belonging to another tenant; empty lists; queries with exact identifiers; and queries containing negations or effective dates. Never mutate metadata on a shared `Document` instance across tests, as this creates execution-order coupling.

## Testing QueryTransformer

A transformer produces a `Query` better suited for retrieval. Tests must verify the rewritten content is clearer while preserving the original question's intent and constraints.

Cases to check:

1. History-dependent follow-up questions receive the right subject.
2. Questions that are already standalone are not altered unnecessarily.
3. Identifiers such as `refreshToken`, `AUTH-401`, or class names remain verbatim.
4. Constraints such as "only in production" or "before the effective date" are not dropped.
5. Empty outputs or model errors trigger the defined fallback.
6. Required query context is preserved per the transformer's contract.

Example test for a custom transformer:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.rag.Query;

class ContextualQueryTransformerTest {

    @Test
    void addsMissingSubjectWithoutChangingIntent() {
        var transformer = new ContextualQueryTransformer(
                history -> "API key rotation procedure for the payment service",
                rewriteClient
        );

        Query result = transformer.transform(
                new Query("What if the old key is exposed?")
        );

        assertThat(result.text())
                .contains("API key")
                .contains("exposed");
    }
}
~~~

`ContextualQueryTransformer` is an illustrative application-defined component; `rewriteClient` is replaced with a stub or mock in the test. The getter on `Query` may be `text()` or the corresponding method in your version. Tests should verify meaning and constraints rather than hardcoding a single exact rewrite when multiple phrasings are valid.

Do not merely assert that output differs from input. A transformer can change the text while losing intent. For critical workflows, verify subject, constraints, identifiers, and negations; consider adding a domain-expert labeled test set.

## Testing QueryExpander

An expander generates multiple queries to broaden coverage of phrasings or aspects of a question. Tests must verify that the query list is bounded and contains distinct value.

Useful checks:

- List is non-null and does not exceed configured bounds.
- No empty or whitespace-only queries.
- No excessive duplicate or near-duplicate queries.
- Every sub-query remains relevant to the original intent.
- Critical identifiers and constraints remain in appropriate queries.
- Policy on whether the original query is included is explicitly verified.
- When the expander fails, the pipeline falls back or fails according to design.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.rag.Query;

class MultiQueryExpanderTest {

    @Test
    void expandsQuestionIntoDistinctSearchQueries() {
        Query input = new Query(
                "How do we handle an exposed API key?"
        );

        List<Query> expanded = expander.expand(input);

        assertThat(expanded)
                .isNotEmpty()
                .hasSizeLessThanOrEqualTo(4);

        assertThat(expanded)
                .allSatisfy(query ->
                        assertThat(query.text()).isNotBlank());

        assertThat(expanded.stream()
                .map(Query::text)
                .distinct()
                .count())
                .isEqualTo(expanded.size());
    }
}
~~~

Here `expander` is the implementation injected into the test. The limit of four queries is an illustrative policy. If the implementation is designed to include the original query, assert that explicitly; do not assume every expander includes the original query in the returned list.

Also check for question drift using a sample dataset: a query about revoking a key must not drift into creating a new account; a constraint like "do not delete audit logs" must not turn into a query asking to delete logs. Keyword assertions help, but natural language requires semantic evaluation on a labeled query suite.

## Testing DocumentJoiner

A joiner accepts multiple result lists and produces a unified list. For `ConcatenationDocumentJoiner`, tests must verify ordering and deduplication behavior by `Document` ID.

Basic cases:

- Empty input lists.
- One source returns results while another is empty.
- Lists with distinct IDs.
- Same ID appearing across multiple lists.
- Identical content with different IDs.
- Changed input list ordering.
- Different source metadata on two duplicate-ID entries.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

class DocumentJoinerTest {

    @Test
    void keepsFirstDocumentWhenIdsAreDuplicated() {
        Document first = new Document(
                "shared-id",
                "Content from vector search",
                Map.of("source", "vector"));

        Document second = new Document(
                "shared-id",
                "Content from keyword search",
                Map.of("source", "keyword"));

        Document other = new Document(
                "other-id",
                "Additional content",
                Map.of("source", "keyword"));

        var joiner = new ConcatenationDocumentJoiner();

        List<Document> result = joiner.join(List.of(
                List.of(first),
                List.of(second, other)
        ));

        assertThat(result)
                .extracting(Document::getId)
                .containsExactly("shared-id", "other-id");

        assertThat(result.get(0).getText())
                .isEqualTo("Content from vector search");
        assertThat(result.get(0).getMetadata().get("source"))
                .isEqualTo("vector");
    }
}
~~~

`Document` constructors and text accessors may differ across Spring AI versions; adjust fixtures to your actual dependency. This test deliberately gives two duplicate-ID documents different metadata to prove the first occurrence is kept and metadata is not merged automatically.

For custom joiners, also test provenance merging rules, score fusion, or per-source quotas. Do not extrapolate `ConcatenationDocumentJoiner` test behavior as the semantics of every `DocumentJoiner`.

## Testing DocumentPostProcessor

A post-processor processes the `Document` list after retrieval and joining. It may filter documents, rerank, drop irrelevant passages, or cap results. Tests should verify both retained content and ordering.

Key scenarios:

- Relevant `Document` objects are retained; irrelevant ones are dropped.
- Post-rerank ordering reflects expected scores or policy.
- Final `topK` does not exceed the cap.
- Duplicate `Document` objects do not re-enter context if policy requires deduplication.
- Citation and provenance metadata remain intact.
- Empty lists are handled safely.
- Reranker model errors or timeouts follow the defined fallback policy.
- The post-processor does not mutate shared state across requests.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

class TopKDocumentPostProcessorTest {

    @Test
    void keepsHighestRankedDocumentsWithinLimit() {
        Query query = new Query("API key revocation procedure");

        List<Document> input = List.of(
                document("d1", 0.61),
                document("d2", 0.93),
                document("d3", 0.78)
        );

        List<Document> result =
                new TopKDocumentPostProcessor(2).process(query, input);

        assertThat(result)
                .extracting(Document::getId)
                .containsExactly("d2", "d3");
    }
}
~~~

`TopKDocumentPostProcessor` and `document(...)` are illustrative application-defined components. When using a real reranker, mock the scorer to return deterministic scores in unit tests; avoid calling external providers per unit test. Separate integration tests should verify the real reranker adapter and model.

Beyond ranking, verify source metadata is not dropped when constructing new `Document` instances. If a post-processor rebuilds a `Document` from text alone and forgets metadata, citations break even when content looks fine.

## Testing Ordering and Data Flow Across the Chain

Chain tests must verify that the output of each step is passed accurately to the next step. Use Mockito `InOrder` or fake components recording inputs to verify ordering.

A chain contract test suite should verify:

1. The transformer receives the original query exactly once.
2. The expander receives the transformed query, not the stale original query.
3. The retriever is invoked for each expanded query.
4. The joiner receives all result lists from the retriever.
5. The post-processor receives the appropriate query and the joined list.
6. The context formatter receives the post-processed list.
7. Citation mapping includes only the final `Document` objects placed in context.

~~~java
import static org.mockito.Mockito.inOrder;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class RetrievalChainOrderTest {

    @Test
    void invokesComponentsInExpectedOrder() {
        chain.retrieve(originalQuery);

        InOrder order = inOrder(
                transformer,
                expander,
                retriever,
                joiner,
                postProcessor
        );

        order.verify(transformer).transform(originalQuery);
        order.verify(expander).expand(transformedQuery);
        order.verify(retriever).retrieve(firstExpandedQuery);
        order.verify(retriever).retrieve(secondExpandedQuery);
        order.verify(joiner).join(expectedCandidateLists);
        order.verify(postProcessor).process(
                transformedQuery,
                expectedJoinedDocuments
        );
    }
}
~~~

This example assumes `chain` is the application orchestrator and components are mocked. Retriever signatures and joiner/post-processor argument types must match your Spring AI version. If the implementation runs retrievals in parallel, chronological call order can be non-deterministic; in that case assert invocation counts, the set of queries, and the set of results rather than thread execution order.

Do not assert internal call ordering that is not guaranteed by the contract. Verify data-flow dependencies instead: the joiner receives all lists only after retrieval completes; the post-processor receives the joined results; and the formatter receives the processed list.

## Testing RetrievalAugmentationAdvisor Wiring

Unit tests for individual components do not prove the advisor builder wired them together properly. Write an integration test using the real advisor configuration, a fake retriever or test vector store, and a fake `ChatModel`.

An advisor test can:

- Construct a deterministic test query.
- Configure a transformer and expander with controlled outputs.
- Use a fake retriever returning per-query `Document` lists.
- Use an observable joiner or post-processor.
- Call `ChatClient` with the advisor.
- Verify the final context passed to the model contains expected `Document` objects and excludes filtered-out ones.

Example configuration skeleton (check builder method names and packages against your project's Spring AI version):

~~~java
var advisor = RetrievalAugmentationAdvisor.builder()
        .queryTransformers(queryTransformer)
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(documentJoiner)
        .documentPostProcessors(documentPostProcessor)
        .build();

String answer = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build()
        .prompt()
        .user("Test question")
        .call()
        .content();
~~~

This snippet illustrates pipeline extension points; not every version exposes those exact overloads. If your version lacks a builder method or does not support an expander at that slot, use the API supported by your version or a custom orchestrator. Tests must verify runtime behavior, not merely that configuration compiles.

You can use a fake `ChatModel` to capture the prompt/context without calling a live provider. With a real advisor, inspect context metadata if the API exposes it; otherwise inspect the prompt received by the model stub. Never rely solely on natural-language answers from a real model to deduce which pipeline components ran.

## Testing Errors and Fallbacks

Each stage can fail differently. Define which errors allow fallbacks and which must abort.

| Stage | Scenario | Behavior to test |
|---|---|---|
| Transformer | Rewrite model times out | Use original query or return error per policy |
| Expander | Returns empty list | Fall back to transformed query if specified |
| Retriever | One source times out | Distinguish source failure from empty results |
| Joiner | Receives null or invalid structure | Fail explicitly; do not build bad context |
| Post-processor | Reranker times out | Fall back per policy or report unavailable |
| Context formatter | Missing metadata | Still format safe context; do not fabricate citations |

Do not automatically swallow every error. If a tenant filter fails to build, never fall back to unfiltered retrieval. If a post-processor is mandatory for filtering unsafe content, its failure may require failing closed. If a reranker merely optimizes ordering, falling back to the initial retrieval order may be acceptable if policy permits and logs it.

Tests should verify exception types, fallback states, retry counts, and absence of unintended calls. Never turn a timeout into an empty retrieval result; those two states carry very different operational meanings.

## Testing Permission and Provenance Preservation

A retrieval chain may combine results from multiple sources. Tests must prove authorization is enforced before content enters the joiner and context. Having a post-processor drop a `Document` is no substitute for upfront authorization.

Security tests should cover:

- Every retriever receives an authenticated retrieval scope or appropriate per-source scope.
- Zero out-of-tenant `Document` objects appear in the lists passed to the joiner.
- Transformers and expanders cannot modify tenant filters or permissions.
- The joiner preserves source ID, version, and chunk ID needed for citations.
- Post-processors never replace `Document` objects with copies missing source metadata.
- Citation references are assigned from the final `Document` set, not the initial candidate set.
- Concurrent requests never share mutable query, scope, or citation mappings.

You can include `Document` objects from tenant A and tenant B in fixtures, then verify the adapter returns only tenant A documents when scoped to A. Do not inspect only the final output: inspect inputs entering the joiner to catch unauthorized content slipping past an intermediate stage.

## Testing Performance and Resource Limits

Expanders can multiply queries; multi-source retrieval multiplies calls; rerankers process many candidates. Unit tests do not measure true production cost, but they can verify configured bounds and invocation counts.

Useful measurements:

- Number of queries produced by the expander.
- Retriever invocation count and number of sources queried.
- Total `Document` count before and after joiner and post-processor.
- Number of duplicate `Document` objects removed.
- Final `Document` count placed into context.
- Reranker call count, batch size, and timeouts.
- Per-step latency and total pipeline latency.
- Context token count and estimated cost.

Put guardrails in tests: query counts stay within bounds, fan-out source counts respect policy, final `topK` stays within budget, and timeouts are propagated properly. Benchmarks must run in a production-like environment with a representative corpus and backend; never treat unit tests as performance proof.

## Choosing the Right Test Double

External components like `ChatModel`, embedding models, vector stores, or source APIs should be replaced with test doubles in unit tests. Pick the right double for the goal:

| Test double | When to use |
|---|---|
| Stub | Return fixed outputs to test control flow |
| Mock | Verify invocations and arguments |
| Fake | Provide a lightweight implementation with realistic behavior |
| Spy | Observe calls while retaining part of the real behavior |

For example, stub the transformer to return a known `Query`; stub the expander to return two `Query` objects; fake the retriever to return `Document` lists from a query-to-results map; use the real joiner to verify ID semantics; and mock the post-processor to assert it receives the expected list. Follow up with separate integration tests running the real implementations you need to verify.

Never mock everything in an integration test and still call it an integration test. A meaningful integration test must keep at least the real wiring or adapter under verification.

## Pre-Change Pipeline Checklist

Before modifying a transformer, expander, joiner, or post-processor, check:

- Transformer tests verify intent, identifiers, and constraints are preserved.
- Expander tests verify query count, distinctness, and absence of drift.
- Joiner tests verify ordering, duplicate IDs, and provenance.
- Post-processor tests verify ranking, `topK`, and metadata.
- Chain tests verify each step's inputs come from the previous step's outputs.
- Advisor tests verify real configuration calls the intended components.
- Error tests verify fallback and fail-closed policies.
- Permission tests verify zero out-of-scope `Document` objects enter context.
- Citation tests verify mappings derive from final `Document` objects.
- Resource tests verify query count, source count, tokens, and timeouts stay within limits.

When upgrading Spring AI versions, re-run contract and integration tests for all abstractions in use. Builders, packages, or semantics can change between releases; compile and runtime tests catch incompatible wiring early.

## Common Pitfalls

**Testing only individual components.** Each step may pass in isolation while data passed between them is wrong. Add pipeline tests verifying order and arguments.

**Testing only the final answer.** Makes it hard to tell whether the transformer, expander, or post-processor caused a failure. Inspect intermediate outputs and final context.

**Mocking the entire advisor and calling it an integration test.** Fails to test real Spring AI wiring. Keep the advisor and the subsystem under test as real implementations.

**Asserting a single exact rewrite string.** Tests become brittle when phrasing changes while meaning stays valid. Assert intent, entities, and critical constraints instead.

**Skipping query drift checks on expanders.** Query count grows while queries drift away from the original question. Use labeled sample sets and verify covered aspects.

**Assuming joiners merge metadata.** A joiner may retain only the first occurrence and discard duplicates. Test exact ID and provenance semantics.

**Checking `topK` while forgetting metadata.** A post-processor can keep the right number of `Document` objects while dropping source URI or chunk ID. Assert both content and metadata.

**Treating timeouts as empty lists.** This hides dependency failures and can generate ungrounded answers. Distinguish zero results from retrieval failures.

**Skipping authorization checks early in the chain.** Out-of-tenant `Document` objects may already enter the joiner or prompt. Verify filters at the adapter and inspect intermediate lists.

## Key Takeaways

Testing transformer, expander, joiner, and post-processor chains requires combining unit, contract, and integration tests. Transformers must preserve intent; expanders must produce bounded, non-drifting queries; joiners must have clear ordering and ID semantics; and post-processors must preserve the right `Document` objects, ranking, and provenance. Pipeline tests must verify each step's output passes cleanly to the next, while advisor integration tests confirm real wiring. Always test errors, fallbacks, access permissions, citations, and resource bounds to ensure final context contains only valid evidence processed according to policy.
