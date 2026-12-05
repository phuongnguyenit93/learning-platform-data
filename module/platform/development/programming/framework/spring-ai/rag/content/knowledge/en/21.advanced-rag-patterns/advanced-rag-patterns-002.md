# Parent-Child Strategy and Recovering Fine-Grained Evidence Passages

In a Retrieval-Augmented Generation (RAG) application, a small text passage typically yields more accurate search results because its embedding focuses on a single idea. However, if only that small snippet is fed to the generation model, it may lack the heading, definitions, conditions, or exceptions located nearby. Conversely, indexing an entire long document as a single unit produces overly broad search results and makes it hard to pinpoint which passage actually answers the question.

The **parent-child** strategy addresses both needs by storing documents at two levels. The system splits a larger content unit (the parent) into smaller chunks (children), indexes the children so retrieval locates exact evidence, and uses linking identifiers to recover the parent or a context window around the matched child. The model receives enough context to understand the evidence, while the application retains the exact location for citations.

In the `SPRING_AI_RAG` module, this organization spans document loading, chunking, embedding, vector storage, retrieval, and generation. A sound design clearly defines what a parent is, how children are split, where each is stored, how much context is recovered, and which evidence passage citations must point to.

## Why Do We Need Two Document Levels?

A document can contain multiple structural levels: file, chapter, section, subsection, paragraph, table, and sentence. The ideal size for retrieval is usually smaller than the size needed for a person or model to understand a complete topic.

For example, a section in an operations guide might contain:

- Title: "Handling Service Authentication Errors".
- Applicability condition: only for services running in production.
- Resolution steps: verify token, issuer, and expiration time.
- Exception: batch flows use a separate authentication mechanism.
- Verification: logs and result codes to cross-check.

If each child contains only one or two resolution steps, retrieval can locate the right instruction snippet. Yet if only that child enters the prompt, the model may not know whether the step applies to production or batch. The parent supplies the title and general conditions needed to interpret the child within the proper scope.

| Level | Role | Typical Target Size |
|---|---|---|
| Parent | Meaningful context unit: section, subsection, document part, or large record | Larger than child; big enough to hold necessary definitions, conditions, and relationships |
| Child | Unit for search and evidence localization | Small, focused on a single idea or independently retrievable passage |

There is no fixed parent/child size for every source. A table may need the entire table kept as the parent while individual rows or row groups serve as children. A multi-step procedure may need the entire procedure as the parent and each step as a child. Source structure and question types determine the right boundaries.

## The Parent-Child Model in RAG

A parent-child setup typically consists of four components:

1. **Parent store:** stores the full content of the larger unit, a stable ID, and source metadata.
2. **Child chunks:** smaller passages derived from the parent, each with its own ID.
3. **Vector index:** stores child embeddings and required metadata for search.
4. **Expansion/recovery step:** takes child hits, retrieves the parent or neighboring children, and builds the context for the generation model.

High-level diagram:

~~~mermaid
flowchart TD
    S["Source document"] --> P["Split parents by structure"]
    P --> PS["Save parents to Parent Store"]
    P --> C["Split parent into child chunks"]
    C --> M["Attach parentId, position, and provenance"]
    M --> E["Embed children"]
    E --> V["Vector index"]
    Q["Question"] --> R["Retrieve child candidates"]
    V --> R
    R --> H["Child hits"]
    H --> X["Recover parent / neighbor window"]
    PS --> X
    X --> B["Build token-bounded context"]
    B --> G["ChatModel"]
    G --> A["Answer + citation"]
~~~

The vector index primarily serves child lookup. The parent store can be a relational database, document database, object storage, or another suitable store. Both data types do not have to live in the same system. Even if the vector store backend supports storing both parents and children, maintain a clear identifier contract and parent retrieval path.

## Choosing Parent and Child Boundaries

### Parents Should Be Meaningful Context Units

A parent does not have to be an entire file. A file spanning hundreds of pages is usually too large to drop whole into context. A parent can be:

- A section or subsection with a heading and explanatory paragraphs.
- A procedure containing conditions, execution steps, and verification instructions.
- A business record with multiple related fields.
- A group of table rows sharing column headers.
- A code snippet along with its API description and usage conditions.

A parent should hold enough information to explain its children without bundling unrelated topics together. If a parent is too large, recovery introduces noise into the prompt and risks exceeding the token budget.

### Children Should Be Independent Evidence Units

A child should be small enough for retrieval to pinpoint a specific idea. When splitting children, favor natural boundaries such as headings, paragraphs, sentences, table rows, or code blocks. Token-count splitting helps control size, but it should not sever conditions from their outcomes.

Example:

| Parent | Child | Locating Metadata |
|---|---|---|
| Section "Handling Service Authentication Errors" | Production applicability condition | `parentId`, `childIndex=0`, `section` |
| Same parent | Checking issuer and token expiration | `parentId`, `childIndex=1`, `section` |
| Same parent | Exception for batch flows | `parentId`, `childIndex=2`, `section` |
| Same parent | Verification logs and result codes | `parentId`, `childIndex=3`, `section` |

Each child should preserve intentional overlap when meaning spans the boundary between two passages. Too much overlap creates near-duplicate children; too little overlap can drop conditional sentences. Tune this against real evaluation queries rather than applying a rigid percentage.

### Parent-Child Does Not Mean Arbitrary Large and Small Chunks

Parent-child links must be meaningful and traceable. Splitting a file into arbitrary-sized segments and assigning a shared `parentId` may leave the parent without the relevant context. Preserve source structure and establish these relationships:

- Which parent contains this child?
- On which page, section, table row, or character range does the child reside?
- Which version of the parent does the child belong to?
- Is the child a verbatim excerpt, normalized text, or summary?
- When the parent changes, which children must be regenerated?

## Required Identifiers and Metadata

A stable design separates IDs for the source, parent, and child:

| Field | Meaning |
|---|---|
| `sourceId` | Identifier of the original document or record |
| `sourceVersion` | Version, revision, or content hash of the source |
| `parentId` | Identifier of the larger context unit |
| `childId` | Identifier of the chunk used for retrieval |
| `parentIndex` | Order of the parent within the source, if needed |
| `childIndex` | Order of the child within the parent |
| `page` / `section` | Human-displayable location for citations |
| `startOffset` / `endOffset` | Position of the child within normalized parent content |
| `tenantId` / ACL | Authorized read scope |
| `chunkingVersion` | Version of the child-splitting rules |

`parentId` must be unique within its source and version scope. One option is deriving the ID from `sourceId`, `sourceVersion`, and the parent's structural path. `childId` can combine `parentId`, `childIndex`, and a content hash. Avoid using `childIndex` alone as an ID because chunk positions shift whenever a document is edited.

Child metadata should copy provenance and access-control fields from the parent. When retrieval returns a child, the application needs enough data to enforce permissions and locate the parent. Without `parentId`, a child hit cannot be expanded reliably.

## Ingesting Parents and Children into Appropriate Stores

In Spring AI, `Document` is a convenient abstraction representing text and metadata. `VectorStore` accepts child `Document` objects for embedding and indexing. Parents can be stored in an application-managed repository because parent content is usually fetched by ID rather than vector search.

An intermediate model might look like this:

~~~java
import java.util.List;
import java.util.Map;

public record ParentRecord(
        String parentId,
        String sourceId,
        String sourceVersion,
        String title,
        String text,
        Map<String, Object> metadata,
        List<String> childIds
) {}

public interface ParentDocumentStore {
    void save(ParentRecord parent);
    ParentRecord findById(String parentId);
    void deleteBySourceAndVersion(String sourceId, String sourceVersion);
}
~~~

`ParentDocumentStore` is an application-defined interface, not a mandatory Spring AI abstraction. It can be implemented with JDBC, JPA, MongoDB, or object storage depending on requirements. Save parents before or within the same logical ingestion workflow as children so the vector index never holds children pointing to a non-existent parent.

Example creating a child `Document`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public Document toChildDocument(
        String childId,
        String childText,
        ParentRecord parent,
        int childIndex,
        int startOffset,
        int endOffset) {

    Map<String, Object> metadata =
            new LinkedHashMap<>(parent.metadata());

    metadata.put("sourceId", parent.sourceId());
    metadata.put("sourceVersion", parent.sourceVersion());
    metadata.put("parentId", parent.parentId());
    metadata.put("childIndex", childIndex);
    metadata.put("startOffset", startOffset);
    metadata.put("endOffset", endOffset);
    metadata.put("chunkType", "child");

    return new Document(childId, childText, metadata);
}
~~~

After creating the child list:

~~~java
parentDocumentStore.save(parentRecord);
vectorStore.add(childDocuments);
~~~

This illustrates the flow; `vectorStore` and `parentDocumentStore` are dependencies configured by the application. `VectorStore.add(List<Document>)` is the standard Spring AI ingestion operation. For large datasets, ingest in batches and record job state so failures can be reconciled.

### Avoiding Partial Ingestion States

If a parent is saved but its children are not yet written to the vector store, the parent cannot be discovered via retrieval. If children are written while the parent is missing, recovery will fail. Because the parent store and vector database rarely share a single transaction, you need a consistency strategy:

1. Create a new ingestion version.
2. Write parents and children to a new index region or an inactive state.
3. Verify child counts, `parentId` links, and metadata.
4. Activate the new version only after all parts are ready.
5. Clean up the old version after confirming the switchover succeeded.

If a versioned index is not feasible, persist job state and support idempotent retries. Any child lacking a valid parent must be excluded from results or routed to a repair queue—never passed silently into the prompt.

## Retrieval: Find Children First, Recover Context After

A typical retrieval flow:

1. Receive the question and resolve identity, tenant, and ACLs.
2. Retrieve a candidate pool of children from the vector store.
3. Filter out unauthorized, wrong-version, or expired children.
4. Rank and deduplicate children by ID.
5. Group child hits by `parentId`.
6. Fetch corresponding parents or load neighboring children.
7. Select a sufficient context window around the evidence.
8. Build the context with source IDs and citation locations.

~~~mermaid
flowchart TD
    Q["Query + identity"] --> V["VectorStore search child"]
    V --> H["Child hits"]
    H --> F["Filter ACL / version / status"]
    F --> D["Deduplicate and rank"]
    D --> G["Group by parentId"]
    G --> L["Load parent or sibling chunks"]
    L --> W["Expand evidence window"]
    W --> T["Token budget + citation anchors"]
    T --> M["ChatModel"]
~~~

The key distinction is that a child hit pinpoints the **evidence location**, while the parent or sibling chunks provide the **interpretive context**. These two roles should not be conflated. If a citation points only to a long parent, readers cannot tell which passage supports the claim; if only the child is provided without parent context, the model may miss applicability conditions.

## Full Parent Recovery or Window Expansion?

There are three common strategies:

| Strategy | Approach | Pros | Limitations |
|---|---|---|---|
| Full parent | Fetch the entire parent content when a child matches | Preserves all definitions and conditions in the parent | Large parents consume context and add noise |
| Sibling window | Fetch the matched child plus a few preceding/following children | Controls size while preserving passage order | May miss context located farther away in the parent |
| Offset window | Use start/end offsets to extract a region around the child in the parent | Precisely recovers text regions within limits | Requires stable offsets and sentence/paragraph boundary handling |

### Full Parent

Fits when the parent is a small, tightly structured section that itself represents the required unit of knowledge—for example, a rule containing conditions, actions, and exceptions within one short section. When the parent is an entire long chapter, full-parent recovery is usually inefficient.

### Sibling Window

Fits when children are split in linear order. If child 4 matches, the system can retrieve children 3, 4, and 5. The number of neighbors must be tuned; for documents with headings or tables, preserve necessary structural elements and headers.

### Offset Window

Fits when you need to recover a contiguous span around a child. Store `startOffset` and `endOffset` computed against the normalized parent text. When retrieval finds a child, expand the range forward and backward and snap to sentence or paragraph boundaries.

Example skeleton:

~~~java
public record TextWindow(int start, int end, String text) {}

public TextWindow expandAround(
        String parentText,
        int childStart,
        int childEnd,
        int margin) {

    int start = Math.max(0, childStart - margin);
    int end = Math.min(parentText.length(), childEnd + margin);

    // In a real application, snap start/end to sentence,
    // paragraph, or structural boundaries before building context.
    return new TextWindow(start, end, parentText.substring(start, end));
}
~~~

`margin` in this example is a character count, intended for illustration only. Production systems should bound by token count, preserve sentence/paragraph boundaries, and check encoding. Offsets must be computed on the exact same normalized text version; if the parser or normalizer changes, old offsets may point to the wrong slice. For PDFs, tables, or multi-page content, also store page/section metadata so citations do not rely solely on string offsets.

## Example: Recovering Evidence from Child Hits

Suppose the vector store returns children `C-17` and `C-18`, both belonging to parent `P-04`. One child covers conditions for enabling MFA, and the other describes service-account exceptions. Rather than sending two isolated snippets without a heading, the application loads the parent to restore the title and relevant surroundings.

A DTO for the expanded result:

~~~java
import java.util.List;

public record EvidenceContext(
        String parentId,
        String parentTitle,
        String expandedText,
        List<String> matchedChildIds,
        List<String> citationAnchors,
        String sourceId,
        String sourceVersion
) {}
~~~

A service can group child hits, load parents, and construct context:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;

public class ParentChildContextService {

    private final ParentDocumentStore parentStore;

    public ParentChildContextService(ParentDocumentStore parentStore) {
        this.parentStore = parentStore;
    }

    public List<EvidenceContext> expand(List<Document> childHits) {
        Map<String, List<Document>> byParent = childHits.stream()
                .collect(Collectors.groupingBy(
                        doc -> String.valueOf(
                                doc.getMetadata().get("parentId")),
                        LinkedHashMap::new,
                        Collectors.toList()));

        return byParent.entrySet().stream()
                .map(entry -> toEvidenceContext(
                        entry.getKey(), entry.getValue()))
                .toList();
    }

    private EvidenceContext toEvidenceContext(
            String parentId,
            List<Document> hits) {

        ParentRecord parent = parentStore.findById(parentId);
        if (parent == null) {
            throw new IllegalStateException(
                    "Parent document is missing: " + parentId);
        }

        List<String> childIds = hits.stream()
                .map(Document::getId)
                .distinct()
                .toList();

        // Illustrates full-parent recovery; applications can substitute
        // a sibling window or offset window to bound context size.
        List<String> anchors = hits.stream()
                .map(doc -> String.valueOf(
                        doc.getMetadata().get("section")))
                .distinct()
                .toList();

        return new EvidenceContext(
                parent.parentId(),
                parent.title(),
                parent.text(),
                childIds,
                anchors,
                parent.sourceId(),
                parent.sourceVersion());
    }
}
~~~

This example illustrates the service structure. Add checks for missing/null `parentId`, verify access permissions before querying the parent store, handle expired parents, and cap `expandedText` size. In production, avoid blindly sending the entire parent as shown here if parents can be long; apply sibling or offset windows and a token budget.

### Preventing One Parent from Dominating the Context

If the top K child hits all belong to the same parent, grouping may collapse the context down to a single parent. That can make sense for deep questions about one procedure, but not for questions comparing multiple sources or aspects. You can:

- Cap the number of child hits allowed per parent in the candidate pool.
- Retain multiple high-relevance parents when the question calls for comparison.
- Merge adjacent child hits into a single window to avoid duplicate text.
- Apply relevance/diversity selection after forming candidate contexts.
- Keep child anchors separate so you know which part actually matched the query.

Do not force an equal number of parents artificially. An authoritative source or a parent containing direct evidence may merit more context budget than secondary sources.

## Citations Must Point to Child Evidence

A common mistake after recovering a parent is keeping only the parent ID and discarding the child ID. Citations then point to a long section without indicating which passage supports the claim. Keep all of the following together:

- Parent ID for broad context.
- Child ID to pinpoint the retrieval match.
- Source ID, version, and URI for source traceability.
- Page, section, or offset to jump to the exact position.
- The list of child hits actually included when constructing the context.

The model can receive expanded context tagged with evidence IDs. The application layer maps those IDs back to trusted metadata and displays citations only for children/passages that actually entered the context. If a claim is supported by multiple children, the citation can reference multiple locations. Never let the model invent URLs or page numbers.

The parent provides interpretive context; the child serves as the fine-grained evidence anchor. During claim-evidence verification, check that the child passage or corresponding parent region genuinely supports the statement—not merely that the parent shares the same topic.

## Preserving ACLs and Provenance During Parent Recovery

Parent recovery can widen data visibility beyond the child hit. Therefore, checking permissions solely on the child is insufficient if a parent spans segments with differing ACLs.

Core principles:

1. Attach trusted tenant/ACL metadata to both parents and children at ingest time.
2. Apply filters during vector retrieval so unauthorized children are never returned.
3. Re-verify permissions on the parent before loading its content.
4. If segments within the same parent have different ACLs, never return the whole parent; split parents along permission boundaries or recover only authorized children.
5. Never treat a user-supplied or LLM-supplied `parentId` as authorization.
6. When rendering citations, confirm the user still holds read access to the source at render time.

Provenance such as source URI, version, page, and attribution must flow through children and expanded results. Never overwrite source metadata with query or retrieval-run metadata.

## Versioned Updates and Deletions for Parents and Children

When a source document changes, parents and children must be updated together. Updating only the parent while leaving old children lets retrieval match passages that no longer exist in the new parent. Updating only children without updating the parent causes context recovery to return content out of sync with the matched evidence.

An update workflow should:

1. Identify the new `sourceId` and `sourceVersion`.
2. Create a new parent ID or parent version according to your identity strategy.
3. Split new children and attach `parentId`, offsets, index, and provenance.
4. Save the new parents, then ingest the new children into the versioned index.
5. Verify that all children point to an existing parent of the same version.
6. Run sample queries to confirm context recovery and citations.
7. Promote the new version to active; then delete old parents/children according to the retention policy.

When deleting a source, delete children from the vector index and parents from the parent store. Support deletion by `sourceId`/`sourceVersion` and run reconciliation to avoid orphan children or orphan parents. Retries must be idempotent, since delete/ingest operations may be replayed after timeouts.

## Optimizing Size, Latency, and Cost

Parent-child adds a parent read step after retrieval and can increase storage I/O. Balance these factors:

- **Children too small:** inflates vector count, increases duplication, and fragments retrieval.
- **Children too large:** dilutes embeddings and makes pinpointing exact evidence harder.
- **Parents too small:** fails to recover essential conditions and definitions.
- **Parents too large:** fills context with noise and wastes tokens.
- **Candidate pool too wide:** increases retrieval, grouping, and recovery cost.
- **Expanding too many neighbors:** dilutes primary evidence.

Optimization techniques:

- Store parents by ID and cache with an appropriate TTL to avoid repeated reads.
- Batch-load multiple parent IDs in one request instead of fetching one by one.
- Merge overlapping windows for child hits sharing the same parent.
- Use offset/sibling windows and a token counter to bound context size.
- Recover parents only for child hits exceeding a relevance threshold.
- Track parent load rate, cache hit rate, extra tokens added, and recovery latency.

Never optimize by stripping metadata or arbitrarily truncating context. Important conditions, exceptions, headings, and source locations must remain intact.

## Evaluating Parent-Child Effectiveness

Compare parent-child against flat chunking on the same corpus, embedding model, retriever, and evaluation query set. Evaluate both retrieval and post-recovery context.

| Layer | Metrics | Meaning |
|---|---|---|
| Child retrieval | Recall@K, Precision@K, MRR, nDCG | Do children pinpoint the right evidence passage? |
| Parent recovery | Parent hit rate, recovery success rate | Is a valid parent found for each child? |
| Context | Evidence coverage, context precision, token count | Is the expanded context sufficient and low-noise? |
| Citation | Child anchor accuracy, source/version accuracy | Do citations point to the exact evidence passage? |
| Generation | Groundedness, completeness, citation support | Does the model respect conditions and answer fully? |
| Operations | Recovery latency, storage reads, cost/request | Is the expansion overhead acceptable? |

Useful experiments:

1. **Flat chunking:** retrieve children and pass them directly into context.
2. **Full parent:** retrieve children and place the entire parent into context.
3. **Sibling window:** retrieve children and expand by a few neighboring chunks.
4. **Offset window:** recover text around the child within a token limit.
5. **Hybrid recovery:** use full parent for short sections and a window for long parents.

Hold the token budget constant when comparing generation quality. If parent-child uses twice as many tokens, better answers may come simply from providing more tokens rather than the recovery strategy itself. Analyze narrow questions, multi-condition questions, exception-heavy questions, table questions, and multi-source comparisons separately.

## Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Making an entire long file the parent | Context bloats and mixes unrelated topics | Scope parents to meaningful sections |
| Splitting children across headings or conditions | Retrieval matches keywords with the wrong scope | Preserve headings/conditions in children or during recovery |
| Omitting `parentId` | Impossible to recover the parent | Attach stable relational IDs to every child |
| Version mismatch between children and parents | Retrieved evidence disagrees with recovered context | Version both and validate links before serving |
| Keeping only the parent ID after recovery | Citations fail to indicate the exact passage | Retain child IDs and positions as evidence anchors |
| Always fetching the full parent | Inflates token usage and dilutes context | Choose full parent, sibling, or offset window based on size |
| Recovering parents without ACL checks | May expose restricted parts of a document | Enforce permissions on both parents and segments |
| Leaving children behind when revoking a parent | Retrieval returns orphan results | Cascade deletes and reconcile by source/version |
| Merging all child hits from a parent into one huge block | Loses evidence boundaries and adds noise | Merge overlapping windows while keeping individual anchors |
| Evaluating only final answer quality | Cannot tell whether retrieval or recovery failed | Measure child retrieval, parent recovery, context, and citations separately |

## Implementation Checklist

- Choose parents by document structure and semantics, not the entire file by default.
- Split children along natural boundaries with intentional overlap.
- Use distinct IDs for source, parent, and child.
- Attach `parentId`, version, child index, offsets, and provenance to children.
- Store parents in an ID-addressable store.
- Vector-index only the units needed for semantic retrieval.
- After retrieval, verify ACLs and versions before recovering parents.
- Choose full parent, sibling window, or offset window based on size and structure.
- Cap context with a token budget while preserving critical conditions.
- Keep child IDs as evidence anchors so citations pinpoint the exact passage.
- Update/delete parents and children together by source version, with retries and reconciliation.
- Measure retrieval quality, recovery success, context precision, citation accuracy, latency, and cost.

Parent-child decouples finding the exact passage from supplying enough context to interpret it. Children are embedded and retrieved to locate evidence; parents or neighboring windows are loaded afterward to restore headings, conditions, and relationships. When identifiers, versions, ACLs, and citation anchors are preserved end-to-end, this strategy improves answers to multi-condition questions while keeping every claim traceable to a specific evidence passage in a Spring AI RAG system.
