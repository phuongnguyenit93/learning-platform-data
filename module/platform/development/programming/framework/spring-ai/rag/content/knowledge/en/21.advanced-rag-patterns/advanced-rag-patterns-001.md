# Multi-Tier Retrieval by Title, Section, and Passage

In a **SPRING_AI_RAG** application, long documents often have a natural hierarchy: a document has a title, inside it are sections, and each section contains multiple paragraphs, tables, or code blocks. If every paragraph is indexed as an independent chunk, retrieval may find a matching sentence without knowing which section or document it belongs to, or whether conditions in a parent section change its meaning.

Multi-tier retrieval (hierarchical retrieval) leverages this structure to search from broad scope to fine detail: first selecting documents by title, then selecting relevant sections, and finally finding evidence passages within those selected sections. This approach reduces noise from unrelated sections and helps preserve the context of retrieved passages. It is especially useful for handbooks, policies, technical documentation, runbooks, standards, and multi-chapter documents.

## 1. The Idea Behind Retrieval by Title, Section, and Passage

Consider a structured operations document:

```text
Payment Platform Operations Guide
├── 1. Overview
├── 2. Authentication and Authorization
│   ├── 2.1. Access token lifecycle
│   │   ├── Passage 1: token expiration
│   │   └── Passage 2: refresh token
│   └── 2.2. Permission revocation
├── 3. API Error Handling
│   ├── 3.1. HTTP 429
│   └── 3.2. HTTP 5xx
└── 4. Service Recovery
```

A user asks: "When the API returns HTTP 429, how long does the client need to wait before retrying?". Searching directly across all chunks might return a passage mentioning retry in the refresh token or service recovery section. Those passages may contain the word "retry" but do not answer the question about HTTP 429.

Hierarchical retrieval splits the work into three steps:

1. **Document/title level**: find documents whose topic matches, such as "Payment Platform Operations Guide".
2. **Section level**: within the selected documents, find matching sections such as "API Error Handling > HTTP 429".
3. **Passage level**: search only chunks belonging to those sections to retrieve specific retry conditions, wait times, and exceptions.

```mermaid
flowchart TD
    Q[User question] --> T[Retrieve title nodes]
    T --> D[Top matching documents / revisions]
    D --> S[Retrieve section nodes in selected documents]
    S --> H[Top matching sections]
    H --> P[Retrieve passages in selected sections]
    P --> C[Evidence passages + heading path + source]
    C --> R[Rerank, deduplicate, select context]
    R --> G[Grounded generation with citations]
```

Each tier narrows the search space for the next tier. Titles and sections act as signposts; the final passages usually serve as the detailed evidence passed into the prompt. Document or section summaries can be added at upper tiers, but if they are auto-generated they must be marked as summary content so they are not presented as verbatim quotes from the source.

## 2. Why Not Search Directly Across All Passages?

Direct retrieval across all chunks is simple and can work well for small document collections, unstructured documents, or very specific questions. However, when the knowledge base is large and documents are long, this approach has several limitations:

- **Loss of parent context**: a chunk contains only a single passage, while applicability conditions may reside in the heading, parent section, or preceding definitions.
- **Cross-section noise**: passages across multiple chapters may share terminology while describing different workflows.
- **Difficulty preserving scope**: an answer about one product, environment, or user type can get mixed with a similar section from another document.
- **Unstructured context**: the prompt receives fragmented snippets, making it harder for the model to understand relationships between definitions, conditions, exceptions, and procedures.
- **Reranking cost**: reranking hundreds of passages across the entire corpus increases model calls and latency.

The title tier identifies the right documents; the section tier narrows down the content region; and the passage tier finds exact evidence. This structure also enables the application to display citations as a path such as `API Error Handling > HTTP 429 > Retry Policy` instead of only a file name.

Multi-tier retrieval is not always better. If documents are short or metadata filters already narrow the scope properly, a single passage search can be simpler and yield better recall. Add tiers only when benchmarks demonstrate a clear benefit.

## 3. Hierarchical Data Model

To support multi-tier retrieval, the ingestion pipeline needs to produce nodes with parent–child relationships. They can be stored in a single vector store using metadata to distinguish `node_level`, or each tier can be stored in a separate collection/index.

### Recommended Metadata

| Field | Meaning | Example |
| --- | --- | --- |
| `node_level` | Tier of the node | `title`, `section`, `passage` |
| `document_id` | Logical ID of the document | `OPS-HANDBOOK` |
| `revision_id` | Unique ID of a revision | `OPS-HANDBOOK:v4` |
| `section_id` | Stable ID of the section within a revision | `OPS-HANDBOOK:v4:sec-3-1` |
| `parent_id` | ID of the parent node | revision ID or section ID |
| `heading_path` | Heading path from root to node | `API Error Handling > HTTP 429` |
| `source_ref` | Reference to source document | `repo://runbooks/payment-api` |
| `document_version` | Business version | `4` |
| `tenant_id` | Server-assigned tenant scope | `tenant-42` |
| `status` | Publication status | `PUBLISHED` |
| `page_start`, `page_end` | Source page range | `18`, `19` |
| `chunk_index` | Passage order within the section | `0`, `1`, `2` |
| `content_kind` | Original content or summary | `SOURCE_TEXT`, `GENERATED_SUMMARY` |

Metadata should use simple scalar types for compatibility with vector databases. If you need to store lists of headings, permission lists, or multiple parent sources, store those relationships in a catalog/relational store and keep a reference ID in the vector metadata.

### Parent–Child Relationships

```mermaid
flowchart TD
    D[Document revision: OPS-HANDBOOK:v4]
    D --> S1[Section: Authentication and Authorization]
    D --> S2[Section: API Error Handling]
    S1 --> P1[Passage: access token expiration]
    S1 --> P2[Passage: refresh token]
    S2 --> S21[Subsection: HTTP 429]
    S2 --> S22[Subsection: HTTP 5xx]
    S21 --> P3[Passage: Retry-After]
    S21 --> P4[Passage: exponential backoff]
```

In a simple three-tier model, the document title can be the first tier, section/subsection the second tier, and passage the final tier. If a document has multiple heading levels, `heading_path` retains the full path; subheadings can be flattened into section nodes or expanded into more tiers if the dataset is large enough.

IDs should be stable and revision-aware. For example:

```text
title:   tenant-42:OPS-HANDBOOK:v4:title
section: tenant-42:OPS-HANDBOOK:v4:section-3-1
passage: tenant-42:OPS-HANDBOOK:v4:section-3-1:chunk-0002
```

Do not use `chunk_index` as a unique ID because multiple sections can each have a chunk numbered 0. When a document's content or heading structure changes, create a new revision or chunking version so parent–child relationships never point to stale nodes.

## 4. Creating Searchable Content at Each Tier

Each tier needs embedding content tailored to its level of abstraction:

| Tier | Content to Embed | Goal |
| --- | --- | --- |
| Title | Document name + description/abstract + main topics | Find the right document or document group |
| Section | Section name + heading path + short summary or key concepts | Find the right content region within the document |
| Passage | Heading path + actual paragraph/table/code | Find specific evidence to answer the question |

Avoid embedding a bare short heading such as "Configuration" or "Error Handling". Generic headings lack enough semantic signal to distinguish documents. Include the document name and parent headings, for example `Deployment Guide > Configuration > PostgreSQL Connection`.

Example embedding content:

```text
TITLE NODE
Document: Payment Platform Operations Guide
Summary: Authentication procedures, API error handling, rate limiting, and service recovery.

SECTION NODE
Document: Payment Platform Operations Guide
Heading: API Error Handling > HTTP 429
Summary: Rules for handling rate limits, Retry-After, backoff, and retry attempt limits.

PASSAGE NODE
Document: Payment Platform Operations Guide
Heading: API Error Handling > HTTP 429 > Retry-After
Content: When the response includes a Retry-After header, the client must wait the full
specified duration before resending the request...
```

At the passage tier, keeping the heading path inside the embedding text helps the vector carry parent-section context. When returning results, also store `heading_path` separately so citations can be displayed without re-parsing the text.

## 5. Indexing in One Vector Store or Multiple Indexes?

There are two common ways to organize the index:

| Organization | How It Works | Pros | Cons |
| --- | --- | --- | --- |
| Shared vector store | Store title, section, and passage nodes in the same index; filter by `node_level` and parent–child metadata | Easy to operate; shares embedding model and connection | Requires strong metadata filtering/indexing; all tiers share schema and embedding space |
| Separate index per tier | `title_index`, `section_index`, `passage_index` or separate collections | Can choose distinct model, dimensions, topK, and index settings per tier | Additional infrastructure; cross-index revision synchronization and error handling are more complex |

A shared vector store fits well when all tiers use the same embedding model and the backend supports efficient metadata filtering. Create indexes/filters on `node_level`, `tenant_id`, `revision_id`, and commonly queried parent–child fields.

Separate indexes are useful when titles/sections use a different embedding model, passages vastly outnumber higher-level nodes, or the backend struggles with the required filter conditions. Whichever approach is used, the application must maintain consistent IDs and revisions across tiers for accurate parent–child retrieval.

## 6. Preparing Document Structure Before Embedding

The ingestion pipeline should recognize document structure before splitting passages:

1. Read the document using a `DocumentReader` or parser suited for PDF, Markdown, HTML, DOCX, or other data sources.
2. Extract headings, section order, pages, tables, code blocks, and meaningful structural elements.
3. Build a structural tree from the document title down to sections/subsections.
4. Create the title node from the title and abstract/description.
5. Create section nodes from the heading path and a summary or key concepts.
6. Split each section's content into passages based on token limits and semantic boundaries.
7. Attach `document_id`, `revision_id`, `section_id`, `parent_id`, `heading_path`, page range, and tenant to each node.
8. Generate embeddings and write the nodes to the corresponding vector store or index.

For Markdown, a parser can use `#`, `##`, `###` headings to construct the tree. For PDFs, preserve page numbers and reading order; multi-column layouts or tables require a layout-aware parser. For code, class/method boundaries matter more than fixed character splitting.

Do not generate a section summary by simply taking the first few sentences if key details appear at the end. You can use a metadata enricher or LLM to generate summaries, but you must set `content_kind = GENERATED_SUMMARY`, record the summary's revision, and verify it was generated from the right source revision.

Example creating the three node types with scalar metadata:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

String revisionId = "OPS-HANDBOOK:v4";
String sectionId = revisionId + ":section-3-1";

Document titleNode = new Document(
        revisionId + ":title",
        "Payment Platform Operations Guide. "
                + "This document covers authentication, API error handling, and service recovery.",
        Map.of(
                "node_level", "title",
                "document_id", "OPS-HANDBOOK",
                "revision_id", revisionId,
                "tenant_id", "tenant-42",
                "status", "PUBLISHED",
                "content_kind", "GENERATED_SUMMARY"
        )
);

Document sectionNode = new Document(
        sectionId,
        "Payment Platform Operations Guide. "
                + "API Error Handling > HTTP 429. "
                + "This section describes rate limits, Retry-After, and backoff.",
        Map.of(
                "node_level", "section",
                "document_id", "OPS-HANDBOOK",
                "revision_id", revisionId,
                "section_id", sectionId,
                "parent_id", revisionId,
                "heading_path", "API Error Handling > HTTP 429",
                "tenant_id", "tenant-42",
                "status", "PUBLISHED",
                "content_kind", "GENERATED_SUMMARY"
        )
);

Document passageNode = new Document(
        sectionId + ":chunk-0001",
        "API Error Handling > HTTP 429 > Retry-After\n"
                + "When the response includes a Retry-After header, the client must wait "
                + "the specified duration before resending the request.",
        Map.of(
                "node_level", "passage",
                "document_id", "OPS-HANDBOOK",
                "revision_id", revisionId,
                "section_id", sectionId,
                "parent_id", sectionId,
                "heading_path", "API Error Handling > HTTP 429 > Retry-After",
                "source_ref", "repo://runbooks/payment-api",
                "document_version", "4",
                "page_start", 18,
                "page_end", 18,
                "chunk_index", 1,
                "tenant_id", "tenant-42",
                "status", "PUBLISHED",
                "content_kind", "SOURCE_TEXT"
        )
);

vectorStore.add(List.of(titleNode, sectionNode, passageNode));
```

This simplified example illustrates the metadata relationships; in a production pipeline, `tenant_id`, `status`, version, and `source_ref` must come from a trusted catalog or business system. Summaries should be tagged separately so they are not confused with verbatim source excerpts. `section_id` should include or map to the revision so passages from a new revision never link to a section from an older revision.

## 7. Three-Tier Retrieval with Spring AI VectorStore

Spring AI provides `VectorStore`, `SearchRequest`, `FilterExpressionBuilder`, and `DocumentRetriever` to build retrieval steps. The built-in `VectorStoreDocumentRetriever` performs semantic search with topK, similarity threshold, and metadata filters. However, Spring AI does not provide a dedicated built-in class that automatically runs the entire title → section → passage chain. You can implement that strategy with a custom `DocumentRetriever`.

With a shared vector store, each step uses `node_level` to target the right node type:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class HierarchicalSearchSteps {

    private final VectorStore vectorStore;

    public HierarchicalSearchSteps(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchTitles(String query, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
                b.eq("tenant_id", tenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.eq("node_level", "title")
                )
        ).build();

        return this.vectorStore.similaritySearch(SearchRequest.builder()
                .query(query)
                .topK(5)
                .filterExpression(filter)
                .build());
    }

    public List<Document> searchSections(
            String query,
            String tenantId,
            List<Object> revisionIds) {

        if (revisionIds.isEmpty()) {
            return List.of();
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
                b.eq("tenant_id", tenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.and(
                                b.eq("node_level", "section"),
                                b.in("revision_id", revisionIds)
                        )
                )
        ).build();

        return this.vectorStore.similaritySearch(SearchRequest.builder()
                .query(query)
                .topK(12)
                .filterExpression(filter)
                .build());
    }

    public List<Document> searchPassages(
            String query,
            String tenantId,
            List<Object> sectionIds) {

        if (sectionIds.isEmpty()) {
            return List.of();
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
                b.eq("tenant_id", tenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.and(
                                b.eq("node_level", "passage"),
                                b.in("section_id", sectionIds)
                        )
                )
        ).build();

        return this.vectorStore.similaritySearch(SearchRequest.builder()
                .query(query)
                .topK(30)
                .filterExpression(filter)
                .build());
    }
}
```

This example uses `revision_id` from title nodes to constrain sections, and then `section_id` from section nodes to constrain passages. Every tier still filters by `tenant_id` and `status`; never rely on an earlier tier's filter to replace security checks in subsequent tiers.

`FilterExpressionBuilder.in(...)` accepts a list of values. Your vector store adapter must support the `IN` operator and the corresponding metadata fields; test this against your actual backend. If the backend does not support `IN` or caps the number of elements in `IN`, you can use separate collections, batched queries, or a retriever backed by a catalog to resolve the eligible ID set.

## 8. Packaging as a Custom DocumentRetriever

To use the multi-tier strategy in Modular RAG, you can implement the `DocumentRetriever` interface. This interface takes a `Query` and returns `List<Document>`, allowing all three search steps to be encapsulated in a single component.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

public final class HierarchicalDocumentRetriever implements DocumentRetriever {

    private final HierarchicalSearchSteps searchSteps;
    private final Supplier<String> authenticatedTenantId;

    public HierarchicalDocumentRetriever(
            VectorStore vectorStore,
            Supplier<String> authenticatedTenantId) {
        this.searchSteps = new HierarchicalSearchSteps(vectorStore);
        this.authenticatedTenantId = authenticatedTenantId;
    }

    @Override
    public List<Document> retrieve(Query query) {
        String tenantId = this.authenticatedTenantId.get();
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalStateException("Authenticated tenant is required");
        }

        List<Document> titleNodes = this.searchSteps.searchTitles(
                query.text(), tenantId);

        List<Object> revisionIds = titleNodes.stream()
                .map(document -> document.getMetadata().get("revision_id"))
                .filter(Objects::nonNull)
                .filter(String.class::isInstance)
                .distinct()
                .toList();

        if (revisionIds.isEmpty()) {
            return List.of();
        }

        List<Document> sectionNodes = this.searchSteps.searchSections(
                query.text(), tenantId, revisionIds);

        List<Object> sectionIds = sectionNodes.stream()
                .map(document -> document.getMetadata().get("section_id"))
                .filter(Objects::nonNull)
                .filter(String.class::isInstance)
                .distinct()
                .toList();

        if (sectionIds.isEmpty()) {
            return List.of();
        }

        return this.searchSteps.searchPassages(query.text(), tenantId, sectionIds);
    }
}
```

`authenticatedTenantId` is an application-provided `Supplier` that reads the tenant from the server-side security context or authorization service. Never extract the tenant from the user question, user-uploaded metadata, or model-generated node IDs. If the retriever runs on an asynchronous executor, ensure the security context is propagated properly or pass an authenticated access context explicitly.

Attach the custom retriever to `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.context.annotation.Bean;

@Bean
RetrievalAugmentationAdvisor hierarchicalRagAdvisor(
        DocumentRetriever hierarchicalDocumentRetriever) {

    return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(hierarchicalDocumentRetriever)
            .build();
}
```

The advisor invokes this retriever during the retrieval phase and passes the returned passages to the augmentation step. If your application also needs title or section summaries in the context, add a `DocumentPostProcessor` or custom formatter to include selected parent details; do not treat every summary node as raw source evidence by default.

## 9. Choosing topK at Each Tier

Each tier has a different goal and data density. `topK` needs to be tuned separately:

| Tier | Initial topK Example | Design Question |
| --- | ---: | --- |
| Title | 3–8 documents | How many documents are needed so authoritative sources are not missed? |
| Section | 8–20 sections | How many sections should be expanded across the selected documents? |
| Passage | 20–50 passages | How many passages are needed before reranking to achieve sufficient coverage? |
| Final context | 4–12 passages | How many passages are enough to answer within the token budget? |

These are starting points for benchmarking, not universal defaults. For a small corpus, lower `topK` values may suffice. For long documents, multi-part questions, or similar sections, increase candidates at the corresponding tier.

A useful rule of thumb is to favor high recall at the upper tiers, then use rerankers and context selection to improve precision at the final tier. If title retrieval keeps only one document while the correct document ranks second, none of the correct document's sections or passages will ever be retrieved. An error at the first tier cascades down to every subsequent tier.

## 10. Similarity Thresholds and Scores at Each Tier

Do not assume a single similarity threshold works equally well for titles, sections, and passages:

- Title nodes typically contain short, broad summaries; score distributions differ from passages.
- Section nodes contain headings and summaries, which may match the query topically without containing the exact answer.
- Passage nodes contain detailed text; scores depend on length, chunking strategy, and surrounding content.

Calibrate thresholds per tier using a labeled evaluation query set. If the title threshold is too high, the right document is dropped immediately. If the passage threshold is too low, many irrelevant chunks enter the reranker and drive up cost.

Do not directly compare a title node score with a passage node score unless you have verified they share the same distribution and meaning. Use scores to rank within each tier; after retrieving passages, you can rerank the final candidate set using a unified model or business criteria.

## 11. Enriching with Parent Context and Neighboring Passages

Retrieved passages often need surrounding context to avoid cutting off important conditions. After finding a passage, the application can expand it in two ways:

1. **Fetch parent metadata**: include `heading_path`, section title, document title, and source version so the model knows where the snippet sits.
2. **Fetch neighboring passages**: retrieve preceding/following chunks sharing the same `section_id` based on `chunk_index`, when needed to understand definitions or exceptions.

For example, a retrieved passage says "the client must wait according to the header value." The preceding chunk might define `Retry-After`, and the next chunk might state the retry cap. Merging a few adjacent passages produces more complete evidence.

Avoid automatically stuffing the entire section into the prompt. Cap the number of neighboring passages, deduplicate overlapping text, preserve page/section citations, and check the total token budget. To expand neighbors, use a metadata query by `section_id` and `chunk_index` or fetch from the original document store/catalog; vector similarity is not the best tool for retrieving adjacent sequential chunks.

## 12. Fallbacks When Upper Tiers Find No Results

Multi-tier retrieval carries one major risk: if the title tier picks the wrong document or returns nothing, the section and passage tiers never get a chance to find the right evidence. Design controlled fallbacks:

| Situation | Recommended Fallback |
| --- | --- |
| No title node found | Run direct passage retrieval with mandatory tenant/status filters |
| Title found, no section found | Search passages within the selected revisions or run direct passage search |
| Section found, no passage found | Expand to sibling/parent sections or search directly within the revision |
| Too few results | Increase topK at the appropriate tier or lower the threshold after evaluation; never drop security filters |
| Query contains an exact ID or section name | Use direct metadata lookup instead of relying solely on vector similarity |

A direct passage search fallback helps recover recall when coarse retrieval misses a parent node. You can run hierarchical and direct retrieval branches in parallel, then merge, deduplicate by ID, and rerank. However, every branch must enforce the exact same tenant, ACL, status, and revision policies.

Never silently drop `tenant_id`, `status`, or effective-date constraints just to get enough results. If no evidence exists within the authorized scope, return an empty context and follow the system's abstention policy.

## 13. Preserving Access Control Across Every Tier

Every title, section, and passage node is a separate record in the vector store. Filtering at the title tier does not automatically protect section and passage queries, especially when they share an index.

At every tier, always enforce:

- `tenant_id` resolved from the server-side security context.
- ACLs or access groups matching the current user.
- `status = PUBLISHED` or policy-approved statuses.
- Revision active at query time.
- Product, environment, or data-classification scope if required by the business domain.
- Parent IDs sourced exclusively from retrieval results that already passed authorization checks.

Never accept `revision_id`, `section_id`, or `tenant_id` from the prompt and apply them directly as filters. Parent–child IDs are selected by the backend after applying security filters. When opening a citation or source document, the document API must re-verify permissions as well.

If using multiple separate indexes, ensure every index enforces the same tenant/ACL policy and that document deletions or revocations update all tiers. A leftover title node whose passages were deleted can cause the pipeline to select a document that no longer has evidence.

## 14. Version Management and Document Tree Synchronization

When a document changes, headings may be renamed, sections moved, or chunks re-split. Stale parent–child links will break if you merely upsert content without synchronizing IDs and metadata.

An update workflow should:

1. Generate a new `revision_id` from the document version or checksum.
2. Re-parse the heading tree and regenerate title/section/passage nodes.
3. Build node IDs containing the revision so older revisions are not overwritten accidentally.
4. Write the new nodes to a staging area or new index.
5. Validate node counts, parent IDs, section IDs, and retrieval across every tier.
6. Switch the active revision in the catalog once validation passes.
7. Delete or retire all nodes of the old revision according to the retention policy.

When using a shared index, `revision_id` and `status` filters must remain consistent. When using separate per-tier indexes, switch the active revision only after all indexes are ready; otherwise, a query could match a new title revision while the section index still holds stale data.

## 15. Optimizing Performance and Cost

Each tier adds a query embedding step and a vector search. When three tiers run sequentially, total latency roughly equals the sum of each search plus ID handling and filtering overhead. In exchange, the candidate pool at the passage tier is smaller than searching the entire corpus.

Trade-offs to balance:

- **Node counts per tier**: titles/sections are normally far fewer than passages; creating too many summary nodes can bloat the index.
- **TopK**: upper-tier topK drives coverage; passage topK drives the candidate count sent to reranking.
- **Number of searches**: three sequential searches increase latency; cache title/section lookups when queries or revisions repeat.
- **Filter indexing**: the backend needs indexes on metadata fields like `node_level`, `tenant_id`, `revision_id`, and `section_id` to filter efficiently.
- **Embeddings**: title/section summaries can be embedded once at ingest time; only query embedding and passage retrieval run per request.
- **Fallback**: run direct passage search only when needed, or run in parallel if latency is critical and resources permit.
- **Reranking**: rerank only candidate passages after section filtering; never send every passage from selected documents to the reranker.

Some systems retrieve title and section candidates via metadata lookup or a search engine, using vector search only at the passage tier. This is still hierarchical retrieval; all three tiers do not have to use embeddings.

## 16. Evaluating Quality at Each Tier

Do not measure only Recall@K on final results. You need to know which tier dropped the right document:

| Tier | Metrics to Measure | Evaluation Question |
| --- | --- | --- |
| Title retrieval | Document Recall@K, MRR | Is the document containing the evidence selected? |
| Section retrieval | Section Recall@K, parent coverage | Is the evidence section among the selected sections? |
| Passage retrieval | Passage Recall@K, Precision@K, nDCG | Is the direct-answer passage found and ranked well? |
| Context expansion | Context recall/precision, token count | Do neighboring passages add necessary conditions or just noise? |
| Generation | Faithfulness, citation correctness, answer relevance | Is the answer supported by the final passages? |
| Operations | Latency p50/p95, vector query count, cost | Is the quality gain worth the added tiers? |

Build a labeled question set containing ground-truth `document_id`, `revision_id`, `section_id`, and `passage_id`. For each question, measure whether the right node appears at each tier. If document recall is high but section recall is low, improve section node embedding content or raise section topK. If section recall is high but passage recall is low, revisit chunking, passage embeddings, and query formulation.

Compare at least three configurations:

1. Direct passage retrieval across the full index.
2. Hierarchical title → section → passage.
3. Hybrid: hierarchical retrieval plus direct passage fallback.

Keep the embedding model, filters, dataset, and question set identical during comparison. Measure both quality and latency; a configuration with higher Recall@K but several times higher latency may not meet product requirements.

## 17. Testing Structure and Retrieval

Key tests include:

| Test Case | Data | Expected Result |
| --- | --- | --- |
| Multi-section document | One title, multiple sections and passages | Every node has accurate revision ID and parent ID |
| Nested headings | H1/H2/H3 or section/subsection | `heading_path` reflects the exact parent–child order |
| Passages sharing terms | Two sections with identical keywords but different meanings | Section tier narrows to the right section before passage search |
| No title match | Query matches no title node | Direct passage fallback triggers per policy |
| No section match | Title matches but no section matches | Controlled fallback or empty return |
| Passage missing parent | Passage with a non-existent `section_id` | Ingestion validation detects the orphan node |
| New revision | Section structure changes | New nodes point to the new revision; old nodes never leak into retrieval |
| Tenant isolation | Two tenants with similar documents | Every tier returns only nodes of the current tenant |
| ACL/status | Draft, withdrawn, and published items | Only authorized nodes appear across all three tiers |
| Metadata filter | `IN` filter with multiple revision/section IDs | Adapter returns the correct subset; check backend limits |
| Context expansion | Passage in the middle of a section | Only the configured number of neighbor chunks are fetched |
| Citation | Passage returned from the document tree | Citation preserves document, version, page, and heading path |

Include integration tests against the real vector store adapter. A `Filter.Expression` is portable at the Spring AI API layer, but indexing/filtering semantics and performance depend on the backend. Test empty ID lists, large ID lists, missing fields, and expired revisions.

## 18. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Title tier misses the right document | Title node is too short or summary lacks topic keywords | Embed title together with abstract, domain keywords, and description |
| Right document found, wrong section | Section node contains only a generic heading | Include heading path and section content summary |
| Passage tier returns empty | Section ID mismatch or filter type mismatch | Verify metadata, parent IDs, and data types |
| Only a few documents are matched | Upper-tier topK is too low | Measure document/section recall and raise candidates at the bottleneck tier |
| Passage results lose conditions | Chunk splits across headings, tables, or explanations | Split on structural boundaries and keep heading path in chunks |
| Passages come from old revisions | Filter uses only document ID without revision/status | Filter by active revision at every tier |
| Cross-tenant data leak | Tenant filtered only at the title tier | Enforce tenant/ACL on every tier query |
| Index bloat | Storing too many summaries or duplicate nodes | Create only necessary upper-level nodes, use stable IDs, and purge old revisions |
| High latency | Three sequential searches and oversized topK | Cache upper tiers, reduce candidates, apply conditional fallback |
| Citation shows only file name | Page/section metadata not preserved | Preserve provenance on passage nodes and map back to the source |

## 19. Recommended Implementation Workflow

1. Identify documents with clear enough heading structure to organize hierarchically.
2. Design metadata for node level, document revision, section ID, parent ID, and tenant.
3. Parse the heading tree from the source; build title and section nodes with rich semantic embedding content.
4. Split passages within each section, preserving heading paths and source positions.
5. Index into a shared vector store or separate per-tier indexes.
6. Build title retrieval with tenant/status/revision policy filters.
7. Use selected revision IDs to search section nodes.
8. Use selected section IDs to search passage nodes.
9. Perform bounded parent/neighbor context expansion, then rerank and select context.
10. Design a direct passage fallback when upper tiers miss or yield low recall.
11. Test tenant isolation, revision consistency, orphan nodes, filter semantics, and citations.
12. Measure per-tier recall, answer quality, latency, and cost against a benchmark query set.

Multi-tier retrieval by title, section, and passage leverages existing document structure to narrow the search space. When every node carries clear IDs and parent–child metadata, all tiers enforce security filters, and the system tracks recall at each step, Spring AI RAG can pinpoint the right region before retrieving passages as evidence for the answer.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Modular RAG architecture and the `DocumentRetriever` extension point.
- [Spring AI API — DocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html): contract taking a `Query` and returning `List<Document>` for implementing custom retrievers.
- [Spring AI API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html): vector retrieval with topK, threshold, and metadata filters.
- [Spring AI API — SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html): configuring query, topK, and `Filter.Expression`.
- [Spring AI API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL for metadata conditions, `IN` expressions, and filter composition.
- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter`, and processing Documents before indexing.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): Document ID, text, and metadata.
