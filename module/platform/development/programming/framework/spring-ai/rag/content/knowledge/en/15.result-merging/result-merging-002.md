# ConcatenationDocumentJoiner and Keeping the First Duplicate Result

## Why Is Retrieval Result Merging Needed?

A Retrieval-Augmented Generation (RAG) application can retrieve documents from multiple branches. For example, the system may run semantic search via a vector store alongside keyword search via full-text search, or generate multiple sub-queries and retrieve separately for each query. Each branch returns a list of Documents. Before placing evidence into the prompt, the application needs to combine those lists into a unified result set.

Spring AI provides the `DocumentJoiner` abstraction for this result-combining step. `ConcatenationDocumentJoiner` concatenates the input lists in order and removes Documents with duplicate IDs. When multiple Documents share the same ID, the first occurrence is kept.

This behavior has an important implication: the joiner does not pick the copy with the highest score, does not merge the content or metadata of duplicates, and does not automatically judge which copy is newer. The output depends on the order of the input lists passed in and the order of Documents within each list.

In the **SPRING_AI_RAG** module, the result-merging step sits between retrieval and context augmentation for the model. The merging strategy affects which evidence is kept, which sources are cited, prompt token count, latency, and answer quality.

## DocumentJoiner in the RAG Pipeline

A single query can be turned into multiple retrieval branches. For example:

- A vector search branch finds passages semantically close to the question.
- A keyword search branch finds passages containing exact API names, error codes, or terms.
- A third branch searches a specialized document repository.
- Sub-queries search individual aspects of a complex question.

Each branch produces a list of Documents. DocumentJoiner receives those lists and produces a single combined list for the pipeline to continue processing.

~~~mermaid
flowchart TD
    Q[User question] --> T[Query transformation or splitting]
    T --> V[Vector retrieval]
    T --> K[Keyword retrieval]
    T --> S[Retrieval from specialized source]
    V --> RV[Document list A]
    K --> RK[Document list B]
    S --> RS[Document list C]
    RV --> J[ConcatenationDocumentJoiner]
    RK --> J
    RS --> J
    J --> D[Merged and ID-deduplicated list]
    D --> P[Post-processing or reranking]
    P --> C[Context for ChatModel]
~~~

A joiner does not replace a retriever. A retriever finds documents in a source or via a strategy; a joiner combines the results already returned by retrievers. Nor does it replace a reranker: merging lists and re-ranking them are two separate responsibilities.

## How ConcatenationDocumentJoiner Retains Results

Suppose two branches return:

| Rank | Vector branch | Keyword branch |
|---:|---|---|
| 1 | ID `doc-10`, content A | ID `doc-20`, content C |
| 2 | ID `doc-11`, content B | ID `doc-10`, content A' |
| 3 | ID `doc-12`, content D | ID `doc-21`, content E |

When merging in vector-first, keyword-second order, the logical output is:

| Result Position | Retained Document | Reason |
|---:|---|---|
| 1 | `doc-10` from vector branch | First occurrence |
| 2 | `doc-11` from vector branch | ID not seen yet |
| 3 | `doc-12` from vector branch | ID not seen yet |
| 4 | `doc-20` from keyword branch | ID not seen yet |
| 5 | `doc-21` from keyword branch | ID not seen yet |
| Skipped | `doc-10` from keyword branch | ID already seen; keep first occurrence |

The result does not contain two copies of `doc-10`. The content and metadata of the first copy are kept; later duplicates do not overwrite or append to the existing copy.

The rule can be described in steps:

1. Iterate through the result lists in the order passed to the joiner.
2. For each Document, check whether its ID has already appeared in the result.
3. If the ID has not appeared yet, add the Document to the result.
4. If the ID has already appeared, skip the current Document.
5. Preserve the first-seen order of unique IDs.

Therefore, the input order itself forms part of the priority policy. If the vector branch precedes the keyword branch, duplicates from vector are kept. If the two lists are reordered, duplicates from keyword may become the retained ones.

## Using ConcatenationDocumentJoiner

The Spring AI API provides `ConcatenationDocumentJoiner` to merge lists of Documents. The example below assumes two retrievers have completed and returned results:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

List<Document> vectorResults = vectorRetriever.retrieve(query);
List<Document> keywordResults = keywordRetriever.retrieve(query);

DocumentJoiner joiner = new ConcatenationDocumentJoiner();

List<Document> mergedDocuments = joiner.join(
        List.of(vectorResults, keywordResults));
~~~

`vectorRetriever` and `keywordRetriever` represent the application's retrieval components. How `retrieve` is invoked depends on the interface or adapter used; the main point of the example is passing a list of Document lists into the joiner.

If there is only a single retrieval source, a merge step is usually unnecessary. When there are multiple sources or multiple sub-queries, you can pass additional lists in your desired priority order:

~~~java
List<Document> mergedDocuments = joiner.join(
        List.of(
                vectorResults,
                keywordResults,
                policyResults
        ));
~~~

In this example, vector results are examined first, then keyword results, and finally policy results. If an ID appears in multiple lists, the first occurrence in that order is kept.

Package names and APIs may vary across Spring AI versions. Check your project's dependencies when integrating, especially the package of `DocumentJoiner` and the signature of the `join` method.

## How Does ID Determine Duplicates?

ConcatenationDocumentJoiner's deduplication rule is based on Document identity. Two Documents with identical text content but different IDs can still both appear in the result. Conversely, two Documents with the same ID are treated as the same identifier and the first occurrence is kept, even if their content or metadata differ.

| Document A | Document B | Result by ID |
|---|---|---|
| Same ID, same content | Same ID, same content | Keep A |
| Same ID, different content | Same ID, different content | Keep A; drop B |
| Different IDs, same content | Different IDs, same content | Keep both |
| Different IDs, different content | Different IDs, different content | Keep both |

This makes how IDs are generated during ingestion critical. If the same chunk is indexed into multiple sources or found across multiple branches, the application should use a stable, consistent ID whenever it wants the joiner to recognize them as the same Document.

An ID can be constructed from the source document identifier, version, and chunk position, for example:

~~~text
<source-id>:<document-version>:<chunk-index>
~~~

This is an illustrative convention, not a mandatory Spring AI format. When content or version changes, clearly decide whether it represents the same updated resource or a distinct version that should be retained separately. If old and new versions must coexist to support point-in-time queries, the identifier should distinguish versions.

Avoid generating new random IDs for the same chunk on every ingestion run if the goal is cross-source deduplication. If each ingestion produces different IDs, the joiner cannot recognize duplicates based on content alone.

## Keeping the First Occurrence: Consequences for Content and Metadata

Suppose vector search and keyword search both find the same chunk, but each adapter attaches different metadata:

~~~text
Copy from vector:
  id: policy-2026-03:chunk-04
  text: "Compromised keys must be revoked..."
  metadata.source: "vector-index"

Copy from keyword:
  id: policy-2026-03:chunk-04
  text: "Compromised keys must be revoked..."
  metadata.source: "policy-search"
  metadata.highlight: "revoked"
~~~

If the vector copy appears first, the joiner keeps the Document from vector. The `highlight` metadata present only on the keyword copy will not automatically be merged into the retained Document. Similarly, if the two copies have different content, the joiner does not compare them to choose the more complete one.

Therefore, standardize how Documents are constructed across branches:

- Use a stable ID for the same source chunk.
- Keep core content and metadata consistent across adapters.
- Structure provenance information in a traceable format.
- If you need to keep every source that found the same content, use a custom joiner to merge metadata or record a list of sources.
- If you need to choose the highest-quality copy, rank or select before deduplicating.

ConcatenationDocumentJoiner fits when the desired policy is "keep the first copy". If business requirements demand merging content, summing scores, or retaining provenance from all sources, a different strategy is needed.

## List Order Creates Priority Order

Because the first occurrence is kept, the order of input lists affects which copy wins on ID collisions. The order of Documents within each list has a similar effect.

Example:

~~~java
List<Document> mergedVectorFirst = joiner.join(
        List.of(vectorResults, keywordResults));

List<Document> mergedKeywordFirst = joiner.join(
        List.of(keywordResults, vectorResults));
~~~

If two branches return the same ID with different content or metadata, the two merged outputs may retain different copies. That is why list ordering should not be treated as an accidental implementation detail.

You can use input order to express a predefined source priority, such as:

1. Approved policy documents.
2. Internal guidelines.
3. General search results.

However, source priority order is not the same as relevance ranking. If a policy document is placed first, it can beat a duplicate ID from another source even if the later copy has a higher retrieval score. Clearly decide whether the goal is source priority, rank priority, or keeping the most complete copy.

## What Does ConcatenationDocumentJoiner Not Do?

The joiner has a narrow scope. Do not expect it to perform the following tasks automatically:

- **Does not rerank:** result order follows input order, not a global relevance score across retrievers.
- **Does not merge scores:** scores from branches are not automatically normalized or summed.
- **Does not merge metadata:** metadata from later duplicate occurrences is not automatically added to the first copy.
- **Does not compare content:** two identical passages with different IDs may both be retained.
- **Does not enforce a global topK:** the joiner does not automatically guarantee the final list has at most K items.
- **Does not check access permissions:** filters and authorization must be applied at each retrieval source before Documents are returned.
- **Does not guarantee evidence quality:** merged results still require post-processing and evaluation.

If the total number of Documents from all branches is large, the merged result can exceed any individual retriever's topK. For instance, three branches each returning up to five Documents can yield up to fifteen distinct IDs after merging. If the prompt only has budget for a smaller number of chunks, a reranking or context-limiting step is needed after the joiner.

## When Is a Custom Joiner Needed?

ConcatenationDocumentJoiner is suitable when:

- Branches return the same Document structure.
- IDs are normalized and reliable for identifying duplicates.
- The application wants to preserve source order and the first copy.
- Merging scores or metadata across duplicates is unnecessary.

Consider a custom joiner when:

- You need to preserve all URIs or source references for the same chunk.
- You need to merge metadata, such as the list of retrievers that found a Document.
- You need to pick the copy with the latest version or most complete content.
- You need to combine scores from multiple retrieval strategies.
- You need to cap results per source or per document group.
- You need to balance authoritative sources and relevance according to a complex policy.

For example, a custom joiner can group Documents by ID, retain the canonical content from the authoritative repository, and attach a `retrieved_from` list containing the branches that found that document. This approach helps observability and citations, provided you clearly define which source is trusted and how conflicting metadata is resolved.

Do not build a custom joiner merely to change display ordering if a downstream sort or rerank step already solves it. Keeping merging, ranking, and context construction separate makes the pipeline easier to test.

## Testing First-Duplicate Retention Behavior

Tests should verify three properties: each unique ID appears only once, first-seen order is preserved, and the first copy's content/metadata are not overwritten by later copies.

Illustrative example with JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

class ConcatenationDocumentJoinerTest {

    @Test
    void keepsFirstDocumentForDuplicateId() {
        Document first = new Document(
                "shared-id",
                "Content from vector",
                Map.of("source", "vector"));

        Document second = new Document(
                "other-id",
                "Separate content",
                Map.of("source", "keyword"));

        Document duplicate = new Document(
                "shared-id",
                "Content from keyword",
                Map.of("source", "keyword"));

        var joiner = new ConcatenationDocumentJoiner();

        List<Document> result = joiner.join(List.of(
                List.of(first, second),
                List.of(duplicate)));

        assertEquals(
                List.of("shared-id", "other-id"),
                result.stream().map(Document::getId).toList());

        assertEquals("Content from vector", result.get(0).getText());
        assertEquals("vector", result.get(0).getMetadata().get("source"));
    }
}
~~~

Document constructors and API signatures may vary across Spring AI versions; adjust fixture creation to match your actual dependency. Tests should include two Documents sharing an ID with different content and metadata to prove the second copy does not overwrite the first.

Additional cases to cover:

- Empty input list.
- An empty list interleaved among non-empty result lists.
- Multiple lists containing the same ID.
- Same content with different IDs.
- Reordering input lists to verify the retained copy changes with input order.
- Different source metadata to verify there is no implicit merge behavior.

## Evaluating Impact on RAG Quality

Deduplication reduces repetitive context and saves tokens. However, when search branches yield complementary results, an inappropriate priority order can drop desired metadata or content variants.

Measure:

- Document counts before and after merging.
- Unique ID count and duplicate rate.
- Which branch supplies the first occurrence for IDs appearing multiple times.
- Number of chunks remaining after reranking or context limiting.
- Recall@K and Precision@K before/after merging, if evaluation labels exist.
- Context token count, latency, and valid citation rate.

Do not use sensitive document content or IDs as metric labels. You can record source type, counts, and merge status for monitoring. When investigating a specific result, capture controlled traces showing branch ordering and which IDs were dropped as duplicates.

Citations should be generated from the Documents actually placed into the context. If the joiner keeps the first copy, that copy's citation metadata is what remains in the list. If you want to display all sources that found the same content, proactively merge provenance before generating citations.

## Common Pitfalls

**Assuming the joiner keeps the copy with the highest score.** ConcatenationDocumentJoiner keeps the first occurrence by ID. Order input sources by priority policy or use a different reranker/joiner.

**Assuming two passages with identical content are automatically deduplicated.** Duplicate detection relies on ID, not semantic or text comparison. Normalize IDs if cross-source deduplication is desired.

**Using random IDs for the same chunk per source.** The joiner will treat them as distinct Documents. Generate stable IDs based on document, version, and chunk position.

**Expecting metadata to be merged.** Later occurrences are skipped, so their unique metadata is not added to the first copy. Use a custom joiner if aggregated provenance is required.

**Assuming each retriever's topK is the final topK.** Merging multiple lists can produce more results than a single branch's limit. Add a rerank or context-capping step after merging.

**Not controlling input order.** When the same ID has differing copies, output changes depending on list order. Define and test priority ordering.

**Using a joiner in place of access control.** Deduplication does not protect tenant data. Each retriever must enforce authorization and filtering before returning Documents.

## Key Takeaways

ConcatenationDocumentJoiner merges Document lists in input order and retains the first occurrence of each ID. Subsequent duplicate IDs are skipped; their content and metadata are not automatically merged. Therefore, applications must generate stable IDs for identical chunks, control retrieval branch ordering, and explicitly decide whether multi-source provenance needs to be preserved. A joiner only performs merging and ID-based deduplication; ranking, access control, context limiting, and quality evaluation remain the responsibilities of other steps in the RAG pipeline.
