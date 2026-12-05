# Preserving Links from Retrieved Segments Back to Source Documents

In a semantic search application, the vector store usually returns `Document` objects that were split into smaller pieces for embedding and retrieval. Users need to know which document, version, page, or section each segment came from, and be able to open the exact source to verify the content. Storing only chunk text without preserving its relationship to the original document makes search results hard to cite, hard to verify, and hard to update when the source changes.

With Spring AI, `Document` holds content, an ID, and metadata. During ingestion, attach a stable source identifier and location metadata to every chunk. When searching with `VectorStore.similaritySearch(...)`, that metadata is returned alongside each `Document`, enabling the application to build links back to the source document.

## 1. Why Preserve Source Links?

Suppose a 40-page guide is split into many chunks. A user asks “How do I rotate an API key?” and the vector store finds a passage on page 17. The application needs to display the excerpt together with the document title and a link that opens page 17 directly. Storing only chunk text leaves the application unable to reliably determine the original page or source.

Links from chunks back to sources support several capabilities:

- **Verifiable citations:** readers can open the original document to confirm the answer passage.
- **Context display:** provides title, page, chapter, section, or position of the excerpt.
- **Version management:** identifies which document version a chunk belongs to when source content changes.
- **Updates and deletions:** locates all chunks belonging to a source for replacement or revocation.
- **Authorization:** verifies whether the user has permission to read the source document before generating links or displaying content.

Source linking is part of the ingestion data model. Do not wait until query time to try guessing the source document from chunk text.

## 2. Relationship Model Across Source, Page, and Chunk

A common organization manages three levels:

1. **Source:** the original document, with a stable ID, name, storage location, version, and access permissions.
2. **Page or Section:** the location inside the source, such as a PDF page number, section title, or heading path.
3. **Chunk:** a small text segment embedded and stored in the vector store. Each chunk references its corresponding source and location.

```mermaid
flowchart TD
    S[Source: handbook.pdf<br/>sourceId=handbook-01<br/>version=3] --> P1[Page 16]
    S --> P2[Page 17]
    S --> P3[Page 18]
    P1 --> C11[Chunk 0]
    P1 --> C12[Chunk 1]
    P2 --> C21[Chunk 0]
    P2 --> C22[Chunk 1]
    P3 --> C31[Chunk 0]
    C21 --> R[VectorStore search result]
    R --> L[Source link: handbook.pdf#page=17]
```

This relationship can be expressed via `Document` metadata:

| Metadata | Example | Purpose |
|---|---|---|
| `sourceId` | `handbook-01` | Identifies the original document in the system |
| `sourceVersion` | `3` | Source version that produced the chunk |
| `sourceTitle` | `Engineering Handbook` | Display title |
| `pageNumber` | `17` | Page containing the chunk content |
| `section` | `API Key Rotation` | Section or heading of the content |
| `chunkIndex` | `1` | Position of the chunk within the page or section |
| `chunkCount` | `4` | Total number of chunks in the corresponding split scope |
| `chunkingVersion` | `token-800-v1` | Chunking rule set used |
| `tenantId` | `tenant-a` | Data scope to enforce during retrieval |

Metadata field names follow application conventions. Readers or vector stores may have their own default metadata; normalize them into a consistent key set before storing.

## 3. Distinguishing Chunk ID from Source Document ID

`Document.getId()` identifies a `Document` stored or returned in the pipeline. Once a document is split into multiple segments, each chunk needs its own ID so the vector store can distinguish individual records. `sourceId` is application-managed metadata used to link multiple chunks back to the same source document.

Example:

| Field | Value | Meaning |
|---|---|---|
| `Document.id` | `chunk-7f...` | Unique ID of a single chunk |
| `metadata.sourceId` | `handbook-01` | ID of the source document |
| `metadata.sourceVersion` | `3` | Version of the source document |
| `metadata.pageNumber` | `17` | Page of the chunk |
| `metadata.chunkIndex` | `1` | Chunk index within the page |

Do not reuse one shared ID across all chunks of a document. Conversely, do not use a chunk ID as the source document ID because a single source can have hundreds of chunks. This relationship allows querying individual chunks while grouping them back to the right source.

## 4. Attaching Source Metadata When Creating Documents

When reading a page or section, create a `Document` with metadata describing the source and location. The following example illustrates a page extracted from a PDF:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document pageDocument = new Document(
    "Administrators must rotate API keys periodically and revoke old keys after confirming the new key works.",
    Map.of(
        "sourceId", "handbook-01",
        "sourceVersion", "3",
        "sourceTitle", "Engineering Handbook",
        "pageNumber", 17,
        "section", "API Key Rotation",
        "tenantId", "tenant-a"
    )
);
```

If a reader produces `Document` instances from a PDF, metadata may already contain a page number or file name. Do not assume every reader uses the same key names, data types, or page numbering scheme. Inspect what the reader returns and map it to internal conventions—for example, standardizing `pageNumber` as a 1-based integer.

For sources without page numbers such as HTML or database records, use appropriate location data: canonical URL, heading, JSON path, record key, or content section ID. The goal is opening the exact original content, not forcing every source into a PDF page model.

## 5. Preserving Metadata During Chunking

When splitting a document into multiple chunks, every chunk must retain source metadata. You can add `chunkIndex`, `chunkCount`, and the chunking rule version. The following example uses `TokenTextSplitter`, then recreates a `Document` for each chunk with explicitly copied metadata:

```java
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.IntStream;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class SourceAwareChunker {

    private final TokenTextSplitter splitter = new TokenTextSplitter();

    public List<Document> splitPage(Document pageDocument) {
        List<Document> splitDocuments = splitter.apply(List.of(pageDocument));
        int chunkCount = splitDocuments.size();

        return IntStream.range(0, chunkCount)
            .mapToObj(index -> {
                Map<String, Object> metadata = new HashMap<>(
                    pageDocument.getMetadata()
                );
                metadata.put("chunkIndex", index);
                metadata.put("chunkCount", chunkCount);
                metadata.put("chunkingVersion", "token-default-v1");

                String identity = metadata.get("sourceId") + ":"
                    + metadata.get("sourceVersion") + ":"
                    + metadata.get("pageNumber") + ":"
                    + metadata.get("chunkingVersion") + ":" + index;
                String chunkId = UUID.nameUUIDFromBytes(
                    identity.getBytes(StandardCharsets.UTF_8)
                ).toString();

                return new Document(
                    chunkId,
                    splitDocuments.get(index).getText(),
                    metadata
                );
            })
            .toList();
    }
}
```

This snippet illustrates splitting a single page independently, so every chunk produced from that page inherits the exact `pageNumber`. For multi-page documents, create a `pageDocument` per page and call `splitPage` on each. If you concatenate an entire PDF's text into a single string, you cannot accurately assign page numbers to chunks unless the reader or splitter provides location tracking.

IDs in this example are deterministically derived from source, version, page, chunking rule, and index. When source content changes, increment `sourceVersion`; when chunking rules change, update `chunkingVersion`. That way new chunk IDs do not overwrite data belonging to older versions or chunking schemes. In production systems, a content hash combined with identity components can be used instead of a name-based UUID.

Not every splitter preserves custom metadata identically. Verify output metadata or explicitly copy it from `pageDocument` as shown. If exact character-range citations are required, also store `startOffset` and `endOffset` supplied by the splitting step; never infer character offsets from `chunkIndex`.

## 6. Storing Chunks and Retrieving Metadata With Results

After creating chunks, add them to the vector store:

```java
List<Document> chunks = sourceAwareChunker.splitPage(pageDocument);
vectorStore.add(chunks);
```

When searching, each returned `Document` includes its stored content and metadata:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("How do I rotate an API key?")
    .topK(5)
    .build();

List<Document> matches = vectorStore.similaritySearch(request);

for (Document match : matches) {
    String sourceId = (String) match.getMetadata().get("sourceId");
    Object pageNumber = match.getMetadata().get("pageNumber");

    System.out.println("Chunk ID: " + match.getId());
    System.out.println("Source ID: " + sourceId);
    System.out.println("Page: " + pageNumber);
    System.out.println("Excerpt: " + match.getText());
}
```

This example shows how to read metadata from results. In a real application, do not just log IDs and pages; transform them into a structured citation object so the frontend can display the title, excerpt, and link to open the source.

## 7. Building Links to the Exact Document and Location

There are two common approaches to building links:

- **Sources with stable, publicly accessible URLs:** store the canonical URL in metadata or a catalog, then append a fragment or location parameter as supported by the source system. For a PDF viewer supporting fragments, the link might look like `https://docs.example.org/handbook.pdf#page=17`.
- **Sources residing in internal systems:** store `sourceId` in metadata, then use a service/catalog to resolve storage location and build an internal route. That route must check user permissions before serving the file or redirecting.

For private data, store `sourceId` and location details in the vector store while managing internal URLs, object keys, or access permissions in a source catalog. Never store short-lived signed URLs as long-term identifiers because they expire. When returning results, the backend authenticates the user first and then mints a download URL or time-bounded link.

Example DTO for search results:

```java
public record SearchCitation(
    String chunkId,
    String sourceId,
    String title,
    Integer pageNumber,
    String excerpt,
    String sourceLink
) {}
```

A service can map vector results into citations by querying the source catalog:

```java
List<SearchCitation> citations = matches.stream()
    .map(document -> {
        Map<String, Object> metadata = document.getMetadata();
        String sourceId = (String) metadata.get("sourceId");
        Number pageValue = (Number) metadata.get("pageNumber");
        Integer pageNumber = pageValue == null ? null : pageValue.intValue();

        SourceRecord source = sourceCatalog.findReadableSource(
            sourceId, currentUser
        );
        String link = sourceLinkService.createLink(source, pageNumber);

        return new SearchCitation(
            document.getId(),
            sourceId,
            source.title(),
            pageNumber,
            document.getText(),
            link
        );
    })
    .toList();
```

`SourceRecord`, `sourceCatalog`, and `sourceLinkService` are illustrative domain components to be implemented in the application. `findReadableSource` must verify read permissions before returning source details. Never construct links solely from a client-supplied `sourceId`, and never allow arbitrary metadata to become a redirect URL to avoid unauthorized access or open redirect vulnerabilities.

For public sources, `sourceUri` can be used in metadata if the URL is canonical, durable, and validated. For internal or multi-tenant sources, resolving via a backend catalog makes it much easier to manage permissions, versions, expiring URLs, and storage location changes.

## 8. Displaying Multiple Chunks from the Same Document

A single query may return multiple chunks from the same document. Displaying each chunk as an independent result can clutter the UI with repeated titles and source links. You can group results by `sourceId` while keeping each chunk as a distinct citation.

Example search results:

| Chunk | Source | Page | Content |
|---|---|---:|---|
| `c-101` | `handbook-01` | 17 | Procedure for creating a new API key |
| `c-102` | `handbook-01` | 17 | How to verify the new key works |
| `c-203` | `security-policy-02` | 6 | Requirement to revoke old keys |

The UI can display two source documents, each with one or more excerpts. When grouping, do not discard each segment's `chunkId`, page, and text; the language model or reader needs to know which specific piece of evidence supports an answer. In RAG, pass a citation ID alongside each segment in the context so answers can be traced back to sources.

## 9. Filtering and Source-Level Authorization

Metadata such as `tenantId`, `classification`, `ownerId`, or `visibility` can be used to constrain search scope:

```java
SearchRequest request = SearchRequest.builder()
    .query("API key rotation procedure")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a'")
    .build();
```

Filter conditions must be built from server-side authenticated context. Never take an arbitrary `tenantId` or permission value from a query string and use it directly. Metadata filters narrow the dataset, but they do not replace ACL checks in the source catalog or business layer. Before creating a link, the backend must still confirm the user is authorized to read the source document and the cited version.

If permissions on a document change, update permissions across all chunks of that source or enforce dynamic permission checks at retrieval time. Never let stale chunks remain visible merely because permission metadata has not been synchronized.

## 10. Updating Versions and Deleting Old Chunks

When a source document changes, old chunks may no longer reflect current content. A controlled update workflow should:

1. Create a new version of the source and record an in-progress status.
2. Re-read the source, normalize metadata, and generate new chunks.
3. Add new chunks to the vector store with IDs tied to the new version.
4. Verify the chunk count and retrievability of the new version.
5. Switch the source catalog to make the new version accessible.
6. Delete chunks belonging to the old version by ID or adapter-supported filter.

If high availability is required, you can retain the old version during transition while ensuring queries select only the published version. Never let both versions appear accidentally in search results.

When deleting a source, remove the corresponding chunks from the vector store and handle the original copy in storage according to data retention policies. Specific deletion APIs and metadata filter support vary across adapters; check your vector store's capabilities and maintain a list of chunk IDs in the source catalog if exact deletion is required.

## 11. Testing Traceability

Do not test only whether relevant content is retrieved. Verify that every result resolves back to the right source and location.

| Test Case | Expected Result |
|---|---|
| Search a passage in a multi-page PDF | Citation has the exact `sourceId` and page number |
| One page produces multiple chunks | All chunks preserve the same source/version/page and have distinct `chunkIndex` values |
| Two documents have identical content | Each chunk still points to its own source ID |
| Document has a new version | Published results point to the new version; old chunks are hidden or deleted per workflow |
| User lacks permission to read source | No sensitive content or download link is returned |
| Metadata missing `sourceId` | Record is caught during ingestion validation or blocked from publishing |
| Source URL expired or changed | Backend mints a fresh link from the source catalog, independent of stale signed URLs |

Include a post-ingestion validation step to detect chunks missing `sourceId`, `sourceVersion`, or required location fields for the source type. You can record expected chunk counts per source and reconcile them against actual stored records after ingestion.

## 12. Common Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Results have content but no link | Chunk missing `sourceId` or catalog lacks source | Attach metadata during ingestion and verify source catalog |
| Link opens the wrong page | Reader indexes pages from 0 while app expects 1, or metadata wasn't normalized | Normalize page numbers at the reader boundary and test with sample documents |
| Multiple chunks share the same ID | ID assigned per source instead of per chunk | Generate unique chunk IDs while keeping `sourceId` in metadata |
| Chunks lose source metadata | Splitter or transformation step drops metadata | Copy source metadata into each chunk and read back before adding |
| Results point to outdated content | Old version chunks weren't revoked or version filter is missing | Manage `sourceVersion`, publication status, and delete old chunks |
| Users see unauthorized sources | Relying solely on metadata filters or directly generated links | Enforce backend ACL checks before returning excerpts and source links |
| Download URL is no longer valid | Stored an expiring signed URL in metadata | Store source ID/object key and mint a fresh link after authentication |

## 13. Key Takeaways

- Every chunk has its own ID; `sourceId` links the chunk back to the original document.
- Preserve source version and location such as page, section, or offset so citations are verifiable.
- Copy source metadata when splitting; inspect actual metadata after the splitter and before storage.
- Build links from verified sources. For internal data, prefer resolving a source catalog by `sourceId`.
- Group chunks by source when displaying while keeping individual chunk citations.
- When updating or deleting a document, process all associated chunks to avoid stale results.

When the relationship between chunks and source documents is preserved, Spring AI search results become verifiable evidence that can be cited and managed throughout the entire document lifecycle.
