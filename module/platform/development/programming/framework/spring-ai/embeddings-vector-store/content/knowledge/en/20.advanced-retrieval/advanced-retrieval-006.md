# Retrieving Small Chunks and Expanding Context to Parent Documents

In RAG, a long document often needs to be split into small chunks so embeddings accurately reflect localized topics. However, passing only the smallest chunk to the language model can omit definitions earlier in the text, conditions later on, relationships across sections, or exceptions located in another passage. Retrieving small chunks and expanding context to the parent document solves both requirements: locating exact evidence via the child chunk, then fetching additional relevant content from the parent document.

In this architecture, the vector store holds small chunks alongside metadata identifying the parent document. The full content of parent documents resides in a repository, relational database, or object storage. After similarity search returns child chunks, the application layer groups results by parent ID, verifies access permissions, and loads the required context. For long documents, applications typically expand to a section or neighboring window rather than sending the entire document into the prompt.

Spring AI provides `VectorStore`, `VectorStoreRetriever`, `SearchRequest`, and metadata on `Document` to implement child chunk search. Starting in Spring AI 2.1.0, `DocumentMetadata.CONTENT_REF` provides a standard metadata key for storing pointers to external content. The vector store treats this pointer as ordinary metadata; the application itself must resolve and fetch the content. This article covers the data model, ingestion, retrieval, context expansion, orchestration code, security, versioning, and quality evaluation.

## 1. Why search small passages when larger context is needed?

Two retrieval goals often operate at different lengths:

- **Matching:** a passage short enough for the embedding to focus on one specific idea or piece of evidence.
- **Understanding:** context broad enough for the model to grasp surrounding conditions, definitions, exceptions, and relationships.

For example, a regulation contains the passage:

> Employees are permitted to access customer data when there is a valid business request.

Retrieving only this passage may cause the model to miss the sentence immediately following it:

> Access must be approved by the data manager, bounded by the duration of the request, and recorded in the audit log.

The first child chunk matches the question "When are employees permitted to access customer data?" very well, yet a complete answer requires the approval, duration, and audit conditions. Parent context recovers relevant content outside the child chunk's boundaries.

Other common scenarios:

| Document Type | Child chunk helps find | Parent context helps understand |
|---|---|---|
| Policy | A specific clause | Scope, definitions, exceptions, and responsibilities |
| Technical guide | A step or configuration setting | Prerequisites, preceding/following steps, and expected outcomes |
| Contract | A clause | Definitions, appendices, and cross-referenced clauses |
| Report | A figure or finding | Methodology, reporting period, and explanations |
| API documentation | An endpoint or parameter | Authentication, request/response, and related errors |

Fetching the entire parent document intact is not always ideal either. If the parent is a book or a hundred-page manual, stuffing all of it into the prompt wastes tokens, dilutes evidence, and can overflow the context window. The goal is to expand just enough to preserve the child chunk's meaning.

## 2. Parent–Child Retrieval model

The model involves two entities:

- **Parent document:** the source document or a larger content unit such as a chapter, section, or policy.
- **Child chunk:** a small passage split from the parent and embedded for search.

Relationship:

~~~text
Parent document
  ID: policy-042
  Version: 7
  |
  +-- Section 1
  |     +-- Child chunk 1.1
  |     +-- Child chunk 1.2
  |
  +-- Section 2
  |     +-- Child chunk 2.1
  |     +-- Child chunk 2.2
  |     +-- Child chunk 2.3
  |
  +-- Section 3
        +-- Child chunk 3.1

Child chunks + embeddings + metadata
              |
              v
          VectorStore
              |
              v
        Similarity search
              |
              v
      Matching child chunks
              |
              v
     Group by parent document
              |
              v
    Fetch parent / expand section
              |
              v
       Deduplicate and rank
              |
              v
       Context for the LLM
~~~

A parent does not have to be the entire original file. It can be a section or a passage larger than a child chunk. A multi-level hierarchy is often helpful:

~~~text
Document
  |
  +-- Chapter
        |
        +-- Section
              |
              +-- Child chunks
~~~

If a child chunk points to a section as its parent, the application can expand further up to the chapter when a question requires broader context. This layering avoids loading oversized documents unnecessarily.

## 3. Comparing retrieval strategies

| Strategy | How It Works | Strengths | Limitations |
|---|---|---|---|
| Retrieve child only | Returns chunks closest to query directly | Short, focused context | May lack surrounding conditions |
| Retrieve full parent | Finds child then loads entire parent | Preserves full document structure | Expensive in tokens for large parents |
| Retrieve parent section | Finds child then loads containing section | Balances breadth and cost | Section may still be too long |
| Retrieve neighboring window | Loads child plus adjacent chunks | Preserves local context | Requires stable chunk positions |
| Hierarchical expansion | Expands child -> section -> chapter as needed | Flexible for large documents | Requires managing multi-level IDs |
| Multi-vector per parent | Creates multiple child embeddings for one parent | Improves chance of matching intent | Requires deduplication and parent grouping |

A practical choice is starting with child retrieval and expanding to the section. Load the full parent only when the document is short enough or the question genuinely requires the entire text.

## 4. Separating VectorStore and Parent Document Store

You do not have to store parent content inside the vector database. The two stores serve different responsibilities:

| Component | Data | Primary Access |
|---|---|---|
| `VectorStore` | Child text, embedding, parent ID, version, offsets, and metadata filters | Similarity search |
| `ParentDocumentStore` | Parent text or section content, title, version, source, and ACL | Fetch by ID |
| Object storage | Original files or large payloads | Fetch by object key |
| Document catalog | Parent–child relationships, versions, status, and provenance | Lifecycle management |

`ParentDocumentStore` can be:

- A Spring Data JPA/JDBC repository.
- A document database.
- Object storage such as S3-compatible storage.
- An internal content service.
- A document management system offering a read API by document ID and version.

`VectorStore` only needs to store a stable pointer so the application can locate the parent. Keeping parent content outside the vector index lets you change file storage without regenerating embeddings as long as content and chunks stay unchanged.

## 5. Metadata to store on child chunks

Each child chunk should carry enough metadata to identify its parent and position.

| Metadata key | Example | Purpose |
|---|---|---|
| `parentDocumentId` | `policy-042` | Parent document ID |
| `parentVersion` | `7` | Parent version |
| `tenantId` | `tenant-a` | Tenant scope |
| `sourceId` | `policy-source-042` | Document origin |
| `sectionId` | `section-2` | Section containing the child |
| `chunkIndex` | `12` | Chunk position within section or parent |
| `startChar` | `1840` | Start offset in normalized content |
| `endChar` | `2260` | End offset |
| `content_ref` | `docs/policy-042/v7` | Pointer to parent content |
| `sourceType` | `policy` | Source category |
| `language` | `vi` | Language |
| `aclGroup` | `compliance` | Permission group when using policy filters |

The most critical keys are parent ID, version, and tenant/ACL scope. Section ID and offsets support more accurate context expansion.

### 5.1. Offsets must reference the same content representation

If storing `startChar`/`endChar`, define clearly which string representation the offsets measure:

- Raw content or normalized content?
- After stripping headers/footers or before?
- After newline normalization or before?
- Measured in UTF-16 code units, Unicode code points, or byte offsets?

Java `String.substring` indexes UTF-16 code units. If offsets are computed in UTF-8 bytes or code points, they cannot be passed directly to `substring`. Store offsets matching the exact representation and indexing convention of your chunking system.

For structured documents, `sectionId` and `chunkIndex` are often more durable than raw character offsets. Storing both gives you exact positioning plus a structural fallback.

### 5.2. Stable IDs

Child IDs should be derived from deterministic components, for example:

~~~text
tenant / parentDocumentId / version / sectionId / chunkIndex
~~~

Do not generate random positions or fresh UUIDs on every ingestion if you want idempotent upserts. When content or chunking strategy changes, bump the version so older data is not overwritten mistakenly.

## 6. Indexing pipeline

The ingestion pipeline should persist the parent first, then create child chunks and write them to the vector store.

~~~text
Source file
    |
    v
Parse and normalize
    |
    v
Create canonical parent version
    |
    +----------------------+
    |                      |
    v                      v
Persist parent content   Build sections
                           |
                           v
                     Split into children
                           |
                           v
                  Add parent metadata/ref
                           |
                           v
                    EmbeddingModel
                           |
                           v
                      VectorStore
~~~

Steps:

1. Read the source and produce a canonical representation.
2. Determine parent ID and version.
3. Save parent content or section content into `ParentDocumentStore`.
4. Split the parent into sections if the document is structured.
5. Split sections into child chunks according to token/character budgets.
6. Record parent ID, version, tenant, section, index, and offsets in metadata.
7. Call `VectorStore.add()` to embed child text.
8. Verify the written child count and version status.
9. Mark the parent version as searchable only once parent and child indexes are consistent.

Saving the parent before writing children prevents searches from returning a child whose parent does not yet exist. For asynchronous pipelines, maintain ingestion state and retry handling for partial child-write failures.

## 7. Example: creating a child Document in Spring AI

Spring AI uses `Document` to hold text and metadata. The following example creates a child chunk carrying a pointer to its parent:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentMetadata;

public class ChildChunkFactory {

    public Document create(
            String childId,
            String text,
            String parentId,
            String parentVersion,
            String tenantId,
            String sectionId,
            int chunkIndex,
            int startChar,
            int endChar,
            String parentContentRef) {

        Map<String, Object> metadata = Map.of(
            "parentDocumentId", parentId,
            "parentVersion", parentVersion,
            "tenantId", tenantId,
            "sectionId", sectionId,
            "chunkIndex", chunkIndex,
            "startChar", startChar,
            "endChar", endChar,
            DocumentMetadata.CONTENT_REF.value(), parentContentRef
        );

        return new Document(childId, text, metadata);
    }
}
~~~

This example uses Spring AI 2.1.0, where `DocumentMetadata.CONTENT_REF` is the standard metadata key for pointing to content outside the vector store. If a project uses an older version without this enum, define a stable application key such as `parentContentRef`.

Because the child has actual text, it can be written using:

~~~java
vectorStore.add(List.of(childDocument));
~~~

`add()` uses the store's `EmbeddingModel` to generate embeddings from the child text. Spring AI does not automatically resolve the pointer on search; the application reads the metadata and calls `ParentDocumentStore` or `ContentStore`.

Do not use `upsert()` merely because the child carries `CONTENT_REF`. Per the current API, `upsert()` is intended for cases where the application supplies precomputed embeddings; a textless row carrying only a pointer also requires `upsert()` because there is no text content for `add()` to embed.

## 8. Storing parent content and versions

A lightweight abstraction decouples the application from storage details:

~~~java
import java.util.Optional;

public interface ParentDocumentStore {

    Optional<ParentDocument> find(
        String tenantId,
        String parentDocumentId,
        String version
    );
}

public record ParentDocument(
    String id,
    String tenantId,
    String version,
    String title,
    String content,
    String sourceUri
) {}
~~~

Implementations can use JPA, JDBC, or object storage. For large payloads, the record may store only an object key; on fetch, the repository downloads the file and returns the normalized representation.

Fetches must verify tenant, parent ID, and version together. Never look up by parent ID alone, because multiple versions or identical IDs across different tenants may exist.

## 9. Retrieving child chunks with VectorStoreRetriever

The retrieval layer needs read-only access. Spring AI provides `VectorStoreRetriever` to expose similarity search without allowing services to invoke add/delete operations.

Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(20)
    .similarityThreshold(0.0)
    .build();

List<Document> childHits = vectorStoreRetriever.similaritySearch(request);
~~~

Here `topK` is the number of child candidates. It is typically larger than the final parent count because multiple children may belong to the same parent. The value 20 is illustrative only; tune it based on corpus, chunk size, and latency.

In a multi-tenant system, attach a metadata filter derived from the security context:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var tenantFilter = new FilterExpressionBuilder()
    .eq("tenantId", authenticatedTenantId)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(20)
    .filterExpression(tenantFilter)
    .build();
~~~

Never extract tenant ID or ACL scope directly from query text. The child search filter must enforce the exact same permission scope that the parent store checks when fetching content.

## 10. Grouping child hits by parent

A query can return multiple children from the same parent. Before fetching parents, group hits by a composite key of tenant, parent ID, and version.

Example:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class ParentHitGrouper {

    public Map<ParentKey, List<Document>> group(
            List<Document> childHits) {

        Map<ParentKey, List<Document>> grouped = new LinkedHashMap<>();

        for (Document child : childHits) {
            Map<String, Object> metadata = child.getMetadata();

            String tenantId = (String) metadata.get("tenantId");
            String parentId =
                (String) metadata.get("parentDocumentId");
            String version = (String) metadata.get("parentVersion");

            if (tenantId == null || parentId == null || version == null) {
                continue;
            }

            ParentKey key = new ParentKey(
                tenantId, parentId, version
            );

            grouped.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(child);
        }

        return grouped;
    }

    public record ParentKey(
        String tenantId,
        String parentId,
        String version
    ) {}
}
~~~

Using `LinkedHashMap` preserves the order in which parents first appear in `childHits`. If `VectorStore` returns hits in relevance order, parents with higher-ranking child hits are processed first.

In production, never silently ignore missing metadata. Emit metrics or structured logs for children missing parent ID/version, as that indicates an ingestion data bug. The example skips them for illustration; a system may choose to reject the request or route records to a dead-letter workflow.

## 11. Expanding context from the parent

Once a parent is identified, there are several ways to expand context:

### 11.1. Fetching the full parent

Fits well when the parent is an FAQ, short policy, or bounded guide page.

The advantage is simplicity and complete content retention. The drawback is token cost for long parents, plus potential injection of irrelevant sections into the prompt.

### 11.2. Fetching the section containing the child

If the parent has chapter/section structure, child metadata should record `sectionId`. After grouping by parent, fetch the section containing the child hit.

This approach usually fits technical docs, procedures, contracts, and policies. It preserves headings and topically aligned paragraphs without loading the entire document.

### 11.3. Fetching a neighboring window

If chunks are numbered sequentially within a document, fetch the child hit plus a number of preceding and following chunks:

~~~text
Chunk 08  ─┐
Chunk 09   │
Chunk 10  ─┼─> Context window
Chunk 11  ─┤
Chunk 12  ─┘
           ^
      Matched child
~~~

For example, take two chunks before and two chunks after. The neighbor count is a tunable parameter; section boundaries can terminate the window early to avoid mixing two topics.

### 11.4. Merging multiple windows

If a parent has multiple child hits at different locations, build a window per hit and merge overlapping windows.

Example:

~~~text
Parent document
|------------------------------------------------------|
      [Window A]       [Window B]
       ^ hit 1          ^ hit 2

If the two windows overlap:
      [--------- merged window ---------]
~~~

Never blindly take `min(start)` to `max(end)`. If two hits sit far apart, doing so pulls nearly the whole parent into context. Keep separate windows or select relevant sections within the token budget.

### 11.5. Multi-level expansion

For very long documents:

1. Retrieve the child chunk.
2. Fetch the parent section.
3. If the section still lacks referenced definitions or conditions, fetch the referenced chapter or appendix.
4. Stop once sufficient evidence is gathered or the token budget is reached.

You do not need to expand every result to the full parent. Expansion depth can depend on parent length, document type, and the question.

## 12. Extracting ContextExpander into a dedicated component

Expansion logic depends on document formatting. Encapsulate this logic behind a dedicated abstraction:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public interface ParentContextExpander {

    String expand(
        ParentDocument parent,
        List<Document> matchedChildren,
        int tokenBudget
    );
}
~~~

Implementations can:

- Load sections by `sectionId`.
- Use `startChar`/`endChar` to build windows.
- Fetch sibling chunks by `chunkIndex`.
- Merge overlapping windows.
- Enforce token budgets while preserving titles/headings.
- Return source spans for citations.

You do not need one universal algorithm for every corpus. Legal documents should prioritize clauses and headings; API docs should prioritize endpoints with request/response payloads; logs or transcripts can expand by time intervals.

## 13. Example: ParentContextRetriever in the application layer

The example below wires the components together: finding children, grouping by parent, fetching the exact version, and invoking the expander.

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class ParentContextRetriever {

    private final VectorStoreRetriever childRetriever;
    private final ParentDocumentStore parentStore;
    private final ParentContextExpander contextExpander;

    public ParentContextRetriever(
            VectorStoreRetriever childRetriever,
            ParentDocumentStore parentStore,
            ParentContextExpander contextExpander) {
        this.childRetriever = childRetriever;
        this.parentStore = parentStore;
        this.contextExpander = contextExpander;
    }

    public List<ParentContext> retrieve(
            String question,
            String authenticatedTenantId,
            int childTopK,
            int contextTokenBudget) {

        var tenantFilter = new FilterExpressionBuilder()
            .eq("tenantId", authenticatedTenantId)
            .build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(childTopK)
            .filterExpression(tenantFilter)
            .build();

        List<Document> childHits =
            childRetriever.similaritySearch(request);

        Map<ParentKey, List<Document>> grouped =
            groupByParent(childHits, authenticatedTenantId);

        List<ParentContext> contexts = new ArrayList<>();

        for (Map.Entry<ParentKey, List<Document>> entry
                : grouped.entrySet()) {

            ParentKey key = entry.getKey();

            ParentDocument parent = parentStore.find(
                key.tenantId(),
                key.parentId(),
                key.version()
            ).orElseThrow(() ->
                new IllegalStateException(
                    "Parent document version is missing"
                )
            );

            String expanded = contextExpander.expand(
                parent,
                List.copyOf(entry.getValue()),
                contextTokenBudget
            );

            contexts.add(new ParentContext(
                parent.id(),
                parent.version(),
                parent.title(),
                expanded,
                List.copyOf(entry.getValue())
            ));
        }

        return List.copyOf(contexts);
    }

    private Map<ParentKey, List<Document>> groupByParent(
            List<Document> childHits,
            String authenticatedTenantId) {

        Map<ParentKey, List<Document>> grouped =
            new LinkedHashMap<>();

        for (Document child : childHits) {
            Map<String, Object> metadata = child.getMetadata();

            String tenantId = (String) metadata.get("tenantId");
            String parentId =
                (String) metadata.get("parentDocumentId");
            String version = (String) metadata.get("parentVersion");

            if (!authenticatedTenantId.equals(tenantId)
                    || parentId == null
                    || version == null) {
                continue;
            }

            ParentKey key = new ParentKey(
                tenantId, parentId, version
            );

            grouped.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(child);
        }

        return grouped;
    }

    public record ParentKey(
        String tenantId,
        String parentId,
        String version
    ) {}

    public record ParentContext(
        String parentId,
        String version,
        String title,
        String expandedContent,
        List<Document> matchedChildren
    ) {}
}
~~~

This orchestration is application-defined. `ParentDocumentStore`, `ParentContextExpander`, `ParentKey`, and `ParentContext` are application types, not built-in Spring AI classes.

In production, add caps on parent counts, timeouts on parent fetches, handling for deleted parent versions, expansion metrics, and a partial-failure policy. If a parent fails to load, never silently substitute a newer version's content, as that can distort the evidence represented by the child hit.

## 14. Using DocumentMetadata.CONTENT_REF

Spring AI 2.1.0 adds `DocumentMetadata.CONTENT_REF`, a standard metadata key for storing pointers to content kept outside the vector store.

A child chunk still carries text, so it can be written via `VectorStore.add()`:

~~~java
Document child = Document.builder()
    .id(childId)
    .text(chunkText)
    .metadata("parentDocumentId", parentId)
    .metadata("parentVersion", parentVersion)
    .metadata(
        DocumentMetadata.CONTENT_REF.value(),
        parentContentReference
    )
    .build();

vectorStore.add(List.of(child));
~~~

After similarity search, the application reads the pointer:

~~~java
List<Document> childHits =
    vectorStore.similaritySearch(request);

for (Document hit : childHits) {
    String contentRef = (String) hit.getMetadata().get(
        DocumentMetadata.CONTENT_REF.value()
    );

    ParentDocument parent = parentContentStore.fetch(
        authenticatedTenantId,
        contentRef
    );
}
~~~

Key points to remember:

- `CONTENT_REF` is solely a metadata pointer.
- Spring AI does not automatically fetch or validate the referenced content.
- The application is responsible for resolving the pointer.
- Parent content may reside in a database, S3-compatible storage, or a content service.
- If the child still has text, use `add()` so Spring AI generates its embedding.
- If a vector row has no text and points solely to external media/content, supply the embedding via `upsert()` according to the store's API and capabilities.

For backends that return only metadata fields declared in the index schema, ensure the pointer field is configured for retrieval. Spring AI documentation notes Redis as an example where `content_ref` must be declared in the store's metadata fields. Other providers may also impose metadata rules.

If using Spring AI prior to 2.1.0, define a custom metadata key such as `parentContentRef`; there is no need to recreate framework enums yourself.

## 15. Building context windows with offsets

If ingestion stores `startChar`/`endChar` on each child, the expander can locate the exact spans to pull from the parent.

Principles:

1. Extract offsets of all child hits belonging to the same parent.
2. Expand each span by an appropriate margin.
3. Clamp spans to section boundaries.
4. Sort spans by position within the parent.
5. Merge overlapping or adjacent spans.
6. Select spans according to relevance and token budget.
7. Preserve titles, headings, and citation locations.

Example:

~~~java
public record TextWindow(int start, int end) {}

public List<TextWindow> mergeWindows(
        List<Document> hits,
        int parentLength,
        int margin) {

    List<TextWindow> windows = new ArrayList<>();

    for (Document hit : hits) {
        Map<String, Object> metadata = hit.getMetadata();

        int start = ((Number) metadata.get("startChar")).intValue();
        int end = ((Number) metadata.get("endChar")).intValue();

        int expandedStart = Math.max(0, start - margin);
        int expandedEnd = Math.min(parentLength, end + margin);

        windows.add(new TextWindow(expandedStart, expandedEnd));
    }

    windows.sort(Comparator.comparingInt(TextWindow::start));

    List<TextWindow> merged = new ArrayList<>();

    for (TextWindow current : windows) {
        if (merged.isEmpty()) {
            merged.add(current);
            continue;
        }

        TextWindow previous = merged.get(merged.size() - 1);

        if (current.start() <= previous.end()) {
            merged.set(
                merged.size() - 1,
                new TextWindow(
                    previous.start(),
                    Math.max(previous.end(), current.end())
                )
            );
        }
        else {
            merged.add(current);
        }
    }

    return merged;
}
~~~

This algorithm is illustrative; production code must validate offsets, handle missing metadata, and respect section boundaries. When windows sit far apart, keep them separate rather than pulling a massive irrelevant span into context.

Margins should not be a fixed number across every document type. You can calculate them by token budget, sentence counts, paragraph boundaries, or heading structure.

## 16. Selecting parents and ranking results

A parent may have multiple child hits. Several ways exist to rank parents:

- **Best child rank:** use the rank of the parent's highest-ranked child.
- **Best similarity:** use the highest similarity if scores are provided and semantics are clear.
- **Aggregate score:** combine several child scores or ranks.
- **Section coverage:** prioritize parents with multiple matching sections when the question requires synthesis.

Do not mechanically sum scores across all children. A parent with more chunks gets more opportunities to accumulate score, even if only a tiny slice is relevant.

An easy-to-control rule is ordering parents by their best child hit, then capping the number of parents and context windows per parent. If using aggregate scoring, benchmark carefully to avoid favoring long documents merely because they produce more chunks.

If the vector store returns distance metadata, verify whether lower distance or higher similarity indicates a better match for that provider. Never compare raw scores across different stores or metrics without normalization.

## 17. Deduplication and avoiding repeated content

A parent can be retrieved multiple times via different child chunks. Before sending context to the LLM:

- Group by tenant + parent ID + version.
- Deduplicate child IDs.
- Merge overlapping windows.
- Avoid re-adding sections already covered by another parent.
- Retain distinct regions if they contain separate evidence.
- Record sources and positions of each region for citations.

Do not discard distinct child hits simply because they share a parent. Two passages inside one policy can answer two separate parts of the question.

## 18. Security and authorization when fetching parents

Vector search filters are the first line of defense, not the sole security boundary. After receiving child hits, the application must verify permissions before loading parent content.

Principles:

1. Obtain tenant and principal from the authenticated security context.
2. Apply tenant/ACL filters during child search.
3. Fetch parents by tenant + parent ID + version.
4. `ParentDocumentStore` must verify ACLs independently.
5. If `content_ref` is a URL or object key, allow only configured buckets/prefixes or hosts.
6. Never fetch arbitrary URLs supplied by untrusted metadata.
7. Never log sensitive parent contents or pointers.
8. Citation endpoints must also check permissions before returning sources.

If a child appears accessible yet the parent's ACL has since changed, parent fetch must deny access. Never treat vector-store metadata as the final authorization authority because ACLs can change after ingestion.

## 19. Versioning and consistency between parent and child

Parents and children must belong to the same version. If parent content changes while the vector index still holds stale children, the system could match an old passage and expand into a newer parent, producing contradictory context.

A safe update workflow:

1. Create a new parent version.
2. Store immutable parent content keyed by version.
3. Generate child chunks from that exact representation.
4. Write child metadata containing `parentVersion`.
5. Index vectors for the new version.
6. Verify child counts and run sample queries.
7. Flip the active version in the document catalog.
8. Once readers have switched to the new version, retire old child and parent versions per retention policy.

You can use an outbox or job state to ensure parent persistence and vector indexing are retried reliably. Never mark a version active before both parent and child data are ready.

If rollback is required, retain old versions for a defined retention period. Never overwrite content under the same parent ID without versioning if the child index may still reference earlier data.

## 20. Handling large parents and token budgets

Context expansion can sharply increase the tokens sent to the LLM. Enforce limits at multiple levels:

- Number of child candidates.
- Maximum number of parents.
- Number of sections or windows per parent.
- Token budget per parent.
- Total token budget across the entire context.
- Maximum number of citations.

Suppose a request has an 8,000-token budget for retrieved context. It can be allocated as:

| Component | Illustrative Budget |
|---|---:|
| Top-ranked parent/section | 3,000 |
| Second parent | 2,000 |
| Additional windows | 2,000 |
| Titles, citations, and display metadata | 1,000 |

This allocation is purely illustrative. Real budgets depend on the chat model's context window, question length, system prompt, and output token reservation.

If a parent is too large, split it into sections before fetching or run a second retrieval pass to locate relevant sections inside the parent. Never truncate strings arbitrarily in ways that sever headings or conditional clauses.

## 21. Integrating parent expansion with RAG

After assembling `ParentContext`, the RAG layer should preserve evidence sources and locations:

~~~text
User question
      |
      v
Child vector search
      |
      v
Group by parent/version
      |
      v
Fetch parent sections/windows
      |
      v
Deduplicate and token budget
      |
      v
Build context with source markers
      |
      v
ChatModel
      |
      v
Answer + citations
~~~

Example context formatting:

~~~text
[Source: policy-042, version 7, Section 2.1]
...expanded section content...

[Matched child: chunk 12, chars 1840-2260]
...passage directly matching the question...

[Source: runbook-018, version 3, Section 4]
...expanded section content...
~~~

Keep matched children and expanded context separate in your DTO. When an answer requires citations, the application can point to both the directly matched passage and the expanded context. Avoid attributing an entire parent to a single child's citation if the exact evidence span cannot be identified.

## 22. When is re-retrieval inside a parent needed?

A parent may contain many sections while child search matched only one passage. If a question has multiple parts, a single parent expansion pass might not be enough.

A two-step strategy:

1. Child retrieval locates the initial parent and section.
2. Search within that identified parent's content using the question or sub-questions to find additional relevant sections.

Constrain the second-step query to the already-verified parent set. Do not fall back to another corpus-wide vector search without reason, as that can pull unrelated parents into context.

For synthesis questions, split into sub-questions and retrieve children separately for each part. Then merge parent sections and deduplicate.

## 23. Performance and caching

Parent fetching can introduce an extra network round-trip after vector search. Mitigations include:

- Batch-fetch multiple parent IDs instead of calling the repository sequentially per ID.
- Cache parents by tenant + ID + version.
- Cache sections by section ID and version.
- Load content only when a parent has at least one valid child hit.
- Use object storage range reads when format and layout permit.
- Bound concurrency when fetching multiple parents.
- Measure child search latency and parent expansion latency separately.

Cache keys must include tenant and version. Caching solely by parent ID risks serving content from another tenant or version if IDs are not globally unique.

Never cache parent content indefinitely when ACLs can change. Use short TTLs or invalidation keyed by version or policy version.

## 24. Evaluating parent expansion quality

Evaluate both layers:

### 24.1. Child retrieval

- Recall@k: does search find chunks containing evidence?
- MRR: at what rank does the first relevant chunk appear?
- nDCG@k: does child ranking prioritize key evidence?

### 24.2. Parent expansion

- Parent recall: are parents containing evidence loaded?
- Context precision: how much of the expanded context is actually relevant?
- Context coverage: are necessary conditions/exceptions present in context?
- Duplicate ratio: are there many repeated regions?
- Token expansion ratio: how many times longer is final context than the child hits?
- Parent fetch latency: time spent loading parents/sections.
- Missing-parent rate: rate of children pointing to nonexistent parents.

### 24.3. End-to-end RAG

- Answer groundedness.
- Citation correctness.
- Answer completeness.
- Hallucination rate caused by missing context.
- Overall latency.
- Token cost.

A configuration might improve context coverage while spiking token costs. Compare child-only, full-parent, and section/window expansion on the same labeled question set.

## 25. Common pitfalls

### 25.1. Child chunk missing parent ID

Search returns a child, yet the application does not know which parent document to load. Always record parent ID and version in metadata at ingestion.

### 25.2. Parent ID exists, but parent store has no content

The parent may not have been persisted yet, was deleted prematurely, or ingestion partially failed. Check version status and retry jobs.

### 25.3. Parent content changed version

The child belongs to an old version while parent fetch loads the latest version. Store `parentVersion` and fetch the matching immutable version.

### 25.4. Loading oversized full parents

Context exceeds budget and dilutes evidence. Expand by section, window, or hierarchical retrieval.

### 25.5. Merging two distant hits into one giant window

Use separate windows and merge only when overlapping; cap tokens per parent.

### 25.6. Deduplicating solely by parent ID

This can discard two distinct pieces of evidence inside the same document. Deduplicate by child ID/window and group by parent only for fetching.

### 25.7. Trusting content_ref without authorization checks

Pointers could reference data outside the tenant or unsafe URLs. Resolve through an authorized repository/service with an allowlist.

### 25.8. Filtering child search while skipping checks during parent fetch

This can expose content the user is not allowed to see. The parent store must enforce permissions independently.

### 25.9. Assuming CONTENT_REF triggers automatic fetching in Spring AI

Spring AI stores the pointer as metadata without automatically reading the target content. Applications must implement their own resolver.

### 25.10. Lacking a failure policy when parent fetch fails

Never substitute another parent version or swallow errors silently. Either omit that parent from context and record a metric, or return a retrieval error depending on business rules.

## 26. Implementation runbook

1. Choose the parent unit: whole document, chapter, or section.
2. Choose a child chunking strategy suited to document structure and embedding model.
3. Design deterministic parent IDs, versions, and child IDs.
4. Persist parent content in `ParentDocumentStore`.
5. Store parent ID/version, tenant, section, chunk index, and offsets in child metadata.
6. Write children via `VectorStore.add()`.
7. Run similarity search and verify child metadata is returned.
8. Group hits by tenant + parent ID + version.
9. Fetch the matching parent/section version and verify ACLs.
10. Expand using sections or context windows.
11. Merge overlapping windows while keeping distant regions separate.
12. Enforce token budgets and add citation markers.
13. Benchmark child-only, full-parent, and window expansion.
14. Test version updates, deletions, partial failures, and missing parents.
15. Monitor parent fetch latency, missing-parent rate, token expansion, and citation quality.

## 27. Production checklist

- [ ] Defined parent granularity as whole document, chapter, or section.
- [ ] Every child carries stable `parentDocumentId` and `parentVersion`.
- [ ] Tenant/ACL metadata is present on every child.
- [ ] `sectionId`, `chunkIndex`, or offsets are stored for accurate expansion.
- [ ] Offsets are computed on a normalized representation with a clear convention.
- [ ] Parent content is persisted before children become searchable.
- [ ] Child chunks are written with deterministic IDs for idempotent retries.
- [ ] `VectorStore` returns all metadata needed to resolve parents.
- [ ] If using `CONTENT_REF`, the application provides its own resolver.
- [ ] Parent fetch verifies tenant, ACL, ID, and version.
- [ ] Object storage pointers are restricted via an allowlist.
- [ ] Child search uses an appropriate `topK` and security-context filters.
- [ ] Multiple children of the same parent are grouped before fetching.
- [ ] Distinct child evidence is not dropped merely for sharing a parent.
- [ ] Large parents expand by section/window instead of loading full documents unconditionally.
- [ ] Overlapping windows merge while distant windows remain separate.
- [ ] Context enforces token budgets and citation/source markers.
- [ ] Missing parents, version mismatches, and partial failures are handled.
- [ ] Parent updates follow a versioned workflow and atomic active-version switch.
- [ ] Parent caches include tenant and version in cache keys.
- [ ] Parent recall, context precision, token expansion, and latency are measured.
- [ ] Access controls are tested on both vector search and parent fetch.

## 28. Takeaways

- Small child chunks help embeddings focus on one idea; parent context restores surrounding conditions, definitions, and relationships.
- Spring AI provides `VectorStoreRetriever`/`SearchRequest` for child similarity search; parent lookup and expansion are application-layer orchestration.
- Store parent ID, version, tenant, and section/chunk position in child metadata.
- Spring AI 2.1.0 includes `DocumentMetadata.CONTENT_REF` for pointers to external content; the framework does not resolve pointers automatically.
- Children with actual text can use `VectorStore.add()`; use `upsert()` only when supplying embeddings manually or when rows lack text to embed.
- Group child hits by tenant + parent ID + version before fetching.
- Choose full parent, section, or neighboring windows based on document length and structure.
- Merge overlapping windows, but never combine distant hits into one oversized block.
- Parent fetches must verify ACLs and versions independently of vector search filters.
- Preserve matched children, expanded context, and citation locations so answers remain traceable.
- Evaluate child recall, parent/context coverage, token cost, and end-to-end answer quality.

## References

- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference – Vector Store API](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/index.html)
- [Spring AI API – DocumentMetadata](https://docs.spring.io/spring-ai/docs/current-SNAPSHOT/api/org/springframework/ai/document/DocumentMetadata.html)
- [Spring AI Reference – Metadata Filters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/filters.html)
- [Spring AI Reference – Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

APIs, metadata fields, and filter capabilities may vary by Spring AI version and `VectorStore` provider. Verify your project's BOM and backend implementation—especially metadata storage/retrieval support and filter capabilities—before deploying parent expansion on production data.
