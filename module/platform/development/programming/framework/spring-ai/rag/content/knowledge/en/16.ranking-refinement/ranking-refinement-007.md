# Retrieving Parent or Neighboring Passages to Restore Semantics

In Retrieval-Augmented Generation (RAG), documents are commonly split into small chunks for accurate embedding and search. Small chunks keep vector representations focused on a single idea, but they can sever context: one passage holds the condition while the next holds the exception; a table row needs its header above it; or a code snippet needs its class name and method signature to be interpreted properly. Passing only the exact query-matching chunk to the model can produce incomplete answers even when retrieval hit the right spot.

One way to improve this is **parent retrieval** or **neighboring-chunk expansion**. The system still searches over small chunks (child chunks) for precision, then uses linked metadata to retrieve broader text: the parent passage containing that chunk, a window of adjacent chunks, or a bounded combination of both. The goal is to retain search precision while restoring sufficient context before answer generation.

In **SPRING_AI_RAG**, the pipeline can use Spring AI's `Document` and `VectorStore` to store and search child chunks, while keeping parent text in a document repository or a separate application-managed store. Spring AI provides abstractions for documents, retrieval, and vector stores; how parents are stored, neighbors are fetched, and windows are merged must be designed for the backend and library version in use. This lesson explains both strategies, metadata structure, processing flows, orchestration examples, and how to evaluate quality, cost, and security.

## 1. The Problem with Retrieving Only Small Chunks

Suppose a policy document contains:

```text
4. Refund conditions
Customers may request a refund within 14 days from the delivery date.

Exception:
Products that have been activated or show signs of damage due to improper use
are outside the scope of standard refunds.

5. Required documents
Customers submit the order ID and product photos.
```

After chunking, the content might become:

| Child chunk | Content |
|---|---|
| `c-01` | Refund condition within 14 days from the delivery date |
| `c-02` | Exception: activated products or damage from improper use |
| `c-03` | Required documents: order ID and product photos |

A user asks: "Can an activated product be refunded within 14 days?". Vector search might find `c-01` or `c-02`, depending on embedding and chunking. If only `c-01` is retrieved, the answer may state that products are refundable within 14 days while omitting the exception. If only `c-02` is retrieved, the model may miss the 14-day window being asked about.

Parent retrieval or neighbor expansion can supply the parent passage containing both the condition and the exception, or fetch adjacent chunks around the hit to put full context into the prompt.

## 2. Distinguishing Parent Retrieval and Neighboring-Chunk Expansion

The two strategies share a similar goal but select context differently.

### Parent Retrieval: Fetching the Parent Passage

During ingestion, documents are divided into meaningful parent units such as sections, subsections, pages, or large paragraphs. Each parent is further split into smaller child chunks for embedding. The vector store holds children; parents are stored in a text store or document repository lookable by `parent_id`.

At search time, the system retrieves relevant children and fetches their corresponding parents. The model receives the broader parent passage to understand surrounding conditions, definitions, and related sentences.

```text
Parent: policy-refund#section-4
  ├── Child 0: deadline conditions
  ├── Child 1: exceptions
  └── Child 2: required evidence
```

The advantage is that a parent has clear semantic boundaries, typically holding a complete section or subsection. The risk is that a parent is too large, containing noisy content and overflowing the token budget.

### Neighboring-Chunk Expansion: Fetching Adjacent Passages

The system stores the order and position of child chunks within a document. Once a child is found, it fetches one or more preceding/following chunks by index or offset.

```text
... [c-04] [c-05] [c-06] [c-07] [c-08] ...
                 ^
            retrieved chunk

Expansion window: [c-05] [c-06] [c-07]
```

The advantage is adding only a small window around the hit with exact control over chunk count. The risk is that adjacent chunks are not always relevant; if document or section boundaries are ignored, expansion may cross into an unrelated section.

### Comparing the Two Strategies

| Criterion | Parent retrieval | Neighbor expansion |
|---|---|---|
| Added unit | Parent passage/section/page | Preceding or following chunks |
| Boundaries | Follows document structure | Follows chunk order or offset |
| Semantics | Usually preserves a complete section | Preserves local context around the match |
| Size | Can be large and uneven | Easy to bound by chunk count or tokens |
| Required metadata | `parent_id` and parent storage key | `document_id`, `chunk_index`, or offset |
| Main risk | Oversized parent with noisy content | Expanding across section boundaries or into unrelated content |
| Best suited for | Policies, procedures, section-structured docs | Continuous prose, explanations, ordered source code |

Both can be combined: search children, fetch small parents if they fit within budget; if a parent is too large, fetch a neighbor window around the child.

## 3. Designing the Parent-Child Relationship at Ingestion

To fetch parent passages, each child needs a stable linking key. A parent can be a section, subsection, page, or large paragraph; a child is the smaller unit embedded for search. Do not fabricate parents by arbitrarily concatenating chunks after indexing, as this can lose original structure and positions.

Suggested metadata for a child:

| Field | Meaning |
|---|---|
| `source_id` | Data source or corpus |
| `document_id` | Original document ID |
| `document_version` | Indexed content version |
| `parent_id` | ID of the containing section/parent |
| `chunk_id` | Unique ID of the child |
| `chunk_index` | Order of the child within the parent or document |
| `start_offset` / `end_offset` | Position in normalized text |
| `section_path` | Heading path, e.g., `4 > Refund conditions` |
| `language` | Content language |
| `tenant_id` / `classification` | Access scope and classification |
| `chunking_version` | Version of the chunking strategy |

Parent storage should keep:

- A `parent_id` that is stable and unique within source/document/version scope.
- Normalized parent content.
- Title, section path, page, and source location.
- `source_id`, `document_id`, `document_version`.
- Authorization metadata and effective status.
- Child ID list or a way to query children by parent.

Parent keys can use namespacing such as:

```text
policy-store:refund-policy:v3:section-4
```

Do not use bare `section-4` if multiple documents can have a section 4. When a document changes, the version must be part of the identifier or the index relationship must be updated atomically so children never point to a stale parent.

## 4. Where Should Parents Be Stored?

Several storage options exist depending on size, access requirements, and infrastructure:

1. **Document store or object storage:** store parent text by ID in a database, document store, or object storage. The vector store only holds `parent_id` metadata.
2. **A dedicated parent table:** a relational table holding parent ID, content, source, version, and ACL; child vectors store the logical foreign key.
3. **A separate vector store for parents:** suitable only if parents must be searched directly; if parents are only fetched by ID after a child hit, embedding parents is unnecessary.
4. **Storing parent text in child metadata:** suitable only for very small parents when the backend allows large metadata; avoid for long sections because metadata size grows and may hit backend limits.

Typically, storing parents in a separate document store avoids duplicating full parent text across every child vector. If one parent has 20 children, copying parent text into all 20 metadata records significantly inflates storage and sync cost.

The parent store must match the vector store's access controls and lifecycle. If a child vector exists while its parent has been deleted or is unreadable, the pipeline must return an explicit status and never guess another parent based on a similar title.

## 5. Parent Retrieval Workflow

The parent retrieval flow has two phases: ingestion and query.

```mermaid
flowchart TD
    subgraph Ingest
        A[Source document] --> B[Reader and normalization]
        B --> C[Split parents by section]
        C --> D[Store parent by parent_id]
        C --> E[Split parent into child chunks]
        E --> F[Attach parent_id and metadata]
        F --> G[Embed children]
        G --> H[(VectorStore child index)]
    end
    subgraph Query
        Q[Question] --> R[Retrieve children]
        H --> R
        R --> S[Check score and permissions]
        S --> P[Fetch parent by parent_id]
        D --> P
        P --> M[Deduplicate and check token budget]
        M --> L[Chat Model generates answer]
    end
```

Key steps:

1. Find relevant child chunks via vector search.
2. Filter children by `topK`, thresholds, and metadata filters.
3. Verify access permissions for both the child and its corresponding parent.
4. Group children sharing the same `parent_id` to avoid redundant parent reads.
5. Fetch parents from storage using exact keys.
6. Check parent version, effective status, and ACL.
7. Rank parents by their best child evidence or a defined aggregation score.
8. Extract or select the needed portion of the parent to fit the context budget.
9. Pass parent content along with provenance into the prompt.

You do not necessarily fetch parents for every child in `topK`. If multiple children belong to the same parent, fetch that parent once. If a parent is too large, extract the relevant sub-passage plus surrounding sentences rather than sending the entire section.

## 6. Neighboring-Chunk Expansion Workflow

Neighbor expansion relies on stable chunk ordering. After finding a child, the system identifies preceding/following chunks within the same document, same version, and appropriate section boundaries.

For example, if a chunk with `chunk_index = 12` is retrieved with a window of one chunk before and two after, the expanded range is 11, 12, 13, and 14. The system must verify indices stay within the same document/version and do not cross section boundaries if policy forbids it.

```mermaid
flowchart TD
    A[Vector search returns child hits] --> B[Group by document/version]
    B --> C[Read chunk_index or offset]
    C --> D[Compute neighbor window]
    D --> E[Bound by section and permissions]
    E --> F[Fetch missing chunks]
    F --> G[Sort by source position]
    G --> H[Deduplicate and merge]
    H --> I[Check token budget]
    I --> J[Context for LLM]
```

Do not simply increment/decrement `chunk_index` without checking document ID, version, and parent/section. Chunk 12 of another document is not a neighbor of the retrieved chunk 12. If an index is rebuilt with a new chunking strategy, old and new indices may reuse the same numbers for different content; use `chunking_version` or index version to prevent mis-merging.

### Choosing the Neighbor Window Size

You can start with a small window like one chunk before and one after, but treat this only as a test baseline. The right count depends on chunk length, document type, and how queries use context. Code may need method signatures and class declarations; policies need condition sentences and exceptions; tables need headers alongside matching rows.

A sound strategy prioritizes semantic boundaries:

- Never expand across different documents.
- Limit crossing into different sections when sections represent independent policy units.
- For tables, include headers and relevant rows.
- For source code, include the enclosing class/method and necessary dependency declarations.
- For prose, fetch adjacent passages by position and stop when hitting the token budget or a section boundary.

## 7. Data Model and Retrieval Example in Spring AI

A Spring AI `Document` can carry `parent_id`, `document_id`, `chunk_index`, and other metadata. `VectorStore` performs child search; reading parents and finding neighboring chunks can go through an application repository or service.

Example of creating a child document:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document child = Document.builder()
    .id("policy-store:refund:v3:child-0012")
    .text("Activated products are outside the scope of standard refunds.")
    .metadata(Map.of(
        "source_id", "policy-store",
        "document_id", "refund-policy",
        "document_version", "v3",
        "parent_id", "policy-store:refund:v3:section-4",
        "chunk_index", 12,
        "section_path", "4 > Refund conditions",
        "language", "vi",
        "tenant_id", "tenant-42",
        "classification", "internal"
    ))
    .build();
```

Metadata values must retain consistent types matching the schema and backend filtering capabilities. For example, use strings for versions and integers for `chunk_index`; never mix types across ingestion runs.

A child retrieval service can use `SearchRequest`:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(trustedFilterExpression)
    .build();

List<Document> childHits = childVectorStore.similaritySearch(request);
```

`trustedFilterExpression` must be constructed from the authenticated security context and conform to the backend's filter grammar. Then convert child hits into parent fetch requests:

```java
record ParentKey(
    String sourceId,
    String documentId,
    String documentVersion,
    String parentId
) {}

List<ParentDocument> loadParents(List<Document> childHits) {
    Set<ParentKey> keys = childHits.stream()
        .map(this::parentKeyOf)
        .collect(Collectors.toCollection(LinkedHashSet::new));

    return parentRepository.findAllByKeys(keys);
}
```

`ParentDocument`, `parentRepository`, and `parentKeyOf` are application-defined types/interfaces, not built-in Spring AI APIs. Decoupling them from `VectorStore` lets the application store parents in a database or object storage depending on its architecture.

## 8. Orchestration Example: child → parent → context

The code below illustrates the orchestration service's responsibilities. DTOs and repositories are application-defined abstractions; add error handling, authorization, and token budgeting appropriate for production.

```java
import java.util.*;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class ParentContextRetriever {

    private final VectorStore childVectorStore;
    private final ParentRepository parentRepository;
    private final ParentAuthorization authorization;
    private final ContextAssembler contextAssembler;

    ParentContextRetriever(
            VectorStore childVectorStore,
            ParentRepository parentRepository,
            ParentAuthorization authorization,
            ContextAssembler contextAssembler) {
        this.childVectorStore = childVectorStore;
        this.parentRepository = parentRepository;
        this.authorization = authorization;
        this.contextAssembler = contextAssembler;
    }

    List<ContextDocument> retrieve(
            String question,
            Principal principal,
            String trustedFilterExpression) {

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .filterExpression(trustedFilterExpression)
            .build();

        List<Document> childHits = childVectorStore.similaritySearch(request);

        List<ParentKey> parentKeys = childHits.stream()
            .map(this::toParentKey)
            .distinct()
            .toList();

        List<ParentDocument> parents = parentRepository.findAllByKeys(parentKeys);

        List<ParentDocument> allowed = parents.stream()
            .filter(parent -> authorization.canRead(principal, parent))
            .toList();

        return contextAssembler.selectRelevantWindows(childHits, allowed);
    }

    private ParentKey toParentKey(Document child) {
        Map<String, Object> metadata = child.getMetadata();
        return new ParentKey(
            (String) metadata.get("source_id"),
            (String) metadata.get("document_id"),
            (String) metadata.get("document_version"),
            (String) metadata.get("parent_id")
        );
    }
}
```

This is an illustrative skeleton rather than a built-in Spring AI class. `Principal`, `ParentRepository`, `ParentAuthorization`, `ContextAssembler`, `ContextDocument`, and `ParentDocument` are defined by the application. In real implementations, validate metadata types instead of unsafe casting; handle missing fields; ensure the repository returns only the exact version; verify permissions before parent content enters memory or prompts; and preserve provenance of the child hit leading to the parent.

If using `QuestionAnswerAdvisor` or a built-in retrieval advisor, verify whether your Spring AI version supports the exact parent/neighbor strategy your application requires. When fine-grained control over context expansion is needed, perform retrieval and expansion in a dedicated service and pass verified `Document` objects to the generation layer.

## 9. Neighbor Expansion with Offsets and Section Boundaries

Chunk indices are useful when all chunks are generated in the same ingestion run. Text offsets can be even more precise if the parser preserves original positions. A child record can store:

```text
source_id       = policy-store
document_id     = refund-policy
document_version= v3
parent_id       = section-4
chunk_index     = 12
start_offset    = 4810
end_offset      = 5290
section_path    = 4 > Refund conditions
```

If the child spans `[4810, 5290)`, the application can fetch chunks in the same section with nearby offsets. When merging, sort by `start_offset` to restore reading order. Do not use normalized-text offsets directly against the original file without a mapping between normalized offsets and source positions.

A neighbor policy can specify:

- Maximum chunks to fetch before and after.
- Maximum token or character expansion span.
- Whether crossing paragraph/section boundaries is permitted.
- Rules for handling headings, tables, lists, and code blocks.
- Stop conditions when hitting the token budget or a different source/version.

When multiple child hits sit close together, merge windows before reading content to avoid fetching the same neighbor chunk multiple times. For instance, hits at chunks 12 and 13 with a ±1 window can merge into range 11–14 instead of producing two windows 11–13 and 12–14 and inserting both into the prompt.

## 10. Limiting Parent Size and Context Budget

Parent retrieval can return far more text than child retrieval. If a parent is a chapter spanning dozens of pages, putting the entire parent into the prompt will overflow the context window or inflate cost significantly.

One way to control this:

1. Preserve the score and position of child hits to know which part is truly relevant.
2. Fetch the parent, but select only the relevant subsection or a window around the child.
3. If the parent is small, the entire parent can be used.
4. If the parent is large, select passages containing child hits and add neighbors within the token budget.
5. Deduplicate intersecting windows.
6. Measure total tokens with the chat model's tokenizer before building the prompt.

The budget can be expressed as:

\[
T_{context} = T_{parent/windows} + T_{system} + T_{query} + T_{history} + T_{metadata} + T_{answer}
\]

The `T_parent/windows` portion must fit within the remaining budget after reserving space for the system prompt, query, history, source metadata, and answer. Count tokens with the chat model's tokenizer; ingestion-time token counts from the embedding model cannot be substituted.

If context must be trimmed, prioritize keeping the passage containing the child hit and adjacent condition/exception sentences. Never cut away headings, table headers, or negations that alter meaning. If sufficient evidence cannot fit, run targeted follow-up retrieval or state that context is insufficient.

## 11. Ranking Parents or Expanded Context

After fetching parents or neighbors, do not assume every expanded portion has the same relevance as the child hit. The child was chosen by vector search; surrounding passages were added strictly due to positional proximity.

Ranking approaches:

- **Best child score:** rank parents by the highest score among their matched children.
- **Aggregated score:** use max, weighted average, or RRF across child hits, calibrated against data.
- **Reranking parents:** send the query and parent/window to a reranker to re-evaluate relevance.
- **Preserving document order after selection:** within the same parent, sort passages by source position rather than score to restore reading flow.

Never assign a child's raw similarity score to the entire parent as if the parent itself had been embedded and evaluated directly. If a parent score is needed, explicitly mark it as child-derived or reranker-derived. When a parent contains considerable irrelevant content, a reranker or window selector helps retain only the pertinent part.

## 12. Security and Provenance During Context Expansion

Fetching parents or neighbors can widen data scope beyond the retrieved chunk. Therefore, permissions must be enforced on all expanded content too.

Principles:

- Child hits must be retrieved within the authenticated tenant and ACL scope.
- Parents are fetched using exact keys comprising source, document, version, and parent ID.
- Verify read permissions on the parent rather than inferring access from the child hit.
- Neighbors must belong to the same document/version and same ACL scope; never expand into another document merely because indices are adjacent.
- Revoked or expired documents must be excluded prior to generation.
- Citations must point to the actual origin and location, not only to a synthetic chunk ID.
- Caches must be partitioned by tenant, permissions, and version; re-verify ACLs on cache hits if permissions can change.

If a parent spans multiple sections with different classifications, permission to read one child does not imply permission to read the entire parent. Partition parents along permission boundaries or filter each passage before building context. When permissions for an expanded portion cannot be verified, omit that portion from the prompt.

## 13. Citing Sources After Parent or Neighbor Retrieval

When an answer relies on a parent or neighbor window, citations should identify the original document and the specific evidence location. Avoid vague citations like "parent section" without page or heading when concrete locators exist.

Suggested citation metadata:

| Field | Example |
|---|---|
| `source_id` | `policy-store` |
| `document_id` | `refund-policy` |
| `document_version` | `v3` |
| `section_path` | `4 > Refund conditions` |
| `page_number` | `12` |
| `start_offset` / `end_offset` | `4810` / `5290` |
| `retrieved_child_ids` | `child-0012`, `child-0013` |
| `expansion_method` | `parent` or `neighbor-window` |

Preserve the list of child hits that led to the parent/window so you can explain why that context was selected. If one parent supports multiple answers, still identify which passage supports which claim. The LLM may suggest citation markers, but the application must map markers to valid evidence and verify sources before returning.

## 14. Evaluating Parent Retrieval and Neighbor Expansion

Both strategies can improve context completeness, yet also increase token counts. Evaluate on the same question set and compare against a child-chunk-only baseline.

Configurations to test:

1. Child-only: use only retrieved chunks.
2. Parent: fetch parents corresponding to child hits.
3. Neighbor ±1: fetch one chunk before and after.
4. Neighbor ±2: fetch a wider window.
5. Hybrid: use small parents directly, and windows around children for large parents.

Metrics to track:

| Metric | Meaning |
|---|---|
| Child Recall@k | Ability to find children containing evidence |
| Context completeness | Does context retain required conditions, exceptions, and references? |
| Answer faithfulness | Is the answer supported by the expanded context? |
| Citation accuracy | Do citations point to the exact source document and location? |
| Context token count | Additional tokens introduced by expansion |
| Duplicate ratio | Proportion of repeated content caused by overlapping windows |
| Noise ratio | Share of context occupied by irrelevant expanded text |
| Latency | Time spent fetching parents/neighbors and assembling context |
| Cost per answer | Associated embedding, storage, and generation cost |

The evaluation set should include questions requiring preceding/following sentences, conditions and exceptions, tables with headers, multi-step lists, code needing method signatures, and single-passage questions. If parent retrieval only inflates tokens without improving faithfulness or citation accuracy, reduce parent size or switch to selective neighbor windows.

## 15. Common Pitfalls

- **Oversized parents:** dumping an entire chapter into the prompt when only a small passage is relevant.
- **Unstable parent IDs:** children pointing to wrong parents after document re-ingestion.
- **Unversioned links:** children of a new revision matching parents of an old revision.
- **Boundary-crossing neighbors:** expanding into another section, document, or tenant.
- **Using chunk index without checking document/version:** merging chunks sharing the same number from different sources.
- **Failing to deduplicate overlapping windows:** identical text appearing repeatedly in context.
- **Assigning child scores to parents:** giving the impression the whole parent was scored directly when only a child matched.
- **Expanding without ACL checks:** parent or neighbor text may contain restricted data.
- **Losing source positions:** inability to generate accurate citations after merging.
- **Not measuring post-expansion tokens:** prompts may exceed the context window or incur unexpected cost.

## 16. Implementation Workflow in Spring AI RAG

When adopting parent retrieval or neighbor expansion, follow this sequence:

1. Choose meaningful parent units such as sections, pages, or paragraph groups; define permission and version boundaries.
2. Generate stable parent IDs and store parent text with provenance in a store readable by ID.
3. Split parents into child chunks fitting embedding model limits; attach `parent_id`, `chunk_index`, offsets, and source metadata.
4. Store children in `VectorStore` and verify child-parent links remain intact.
5. Retrieve children with `SearchRequest`, applying thresholds and filters built from the security context.
6. Verify child permissions and status; collect unique parent keys.
7. Fetch parents or neighbors within the same document/version without crossing invalid boundaries.
8. Enforce ACL and provenance checks across all expanded text.
9. Deduplicate, merge overlapping windows, and sort by source position.
10. Rank parents/windows from child evidence or a reranker; keep raw and derived scores separate.
11. Enforce token limits using the chat model's tokenizer, keeping key conditions and exceptions.
12. Build context and citations from verified evidence; measure quality, latency, and cost against the child-only baseline.

Parent retrieval and neighbor expansion address the inherent weakness of small chunks: search precision can be high while the context handed to the model remains incomplete. Effective design preserves parent-child links, positions, versions, and access permissions; expands only as much as needed; and measures whether extra context genuinely improves answers and citations.

## 17. Self-Check

1. How does parent retrieval differ from neighbor expansion in the unit of added content?
2. Why must each child preserve `parent_id`, document version, and source position?
3. When two child hits have overlapping neighbor windows, how should they be handled before building the prompt?
4. Why can't we assume a parent has the same score as the child found by vector search?
5. Which permissions must be re-verified when expanding from a child to a parent or neighbor?
6. When a parent is too large, how can context be selected to preserve semantics while respecting token limits?
7. Which metrics indicate whether parent/neighbor expansion actually improves quality rather than merely adding cost?
