# Handling Duplicate Sources, Multi-Page Documents, and Different Versions

In a Retrieval-Augmented Generation (RAG) application, an answer may be supported by multiple chunks pointing to the same document, multiple pages of a document, or different releases of the same policy. If the system displays each chunk as an independent source, the citation list easily becomes repetitive and hard to read. If it groups too aggressively by filename or content, the system can lose provenance, page numbers, or differences between versions.

Citation design needs to distinguish three concepts: the **logical source** that users recognize, the **specific release** of the source, and the **evidence passage** used to generate the answer. One source can have multiple versions; each version has multiple pages; each page can yield multiple chunks. Citations need to preserve enough of this relationship so readers can verify the right content, right location, and right point in time.

This lesson belongs to the **Source Citations** chapter of the **SPRING_AI_RAG** module. The module guides you through building Retrieval-Augmented Generation applications with Spring AI, combining document ingestion and chunking, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, source citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Distinguish logical sources, document versions, pages, and retrieved chunks.
- Identify duplicate sources and duplicate chunks while preserving provenance.
- Group citations for multiple chunks from the same document while keeping pages and evidence passages.
- Handle chunks spanning page boundaries and page numbering conventions.
- Distinguish current versions, historical versions, and time-effective versions.
- Choose a citation policy when multiple versions or multiple sources contain conflicting content.
- Build structured citations from `Document` metadata in Spring AI.
- Enforce access permissions and ensure citation links point to the exact source version.

## 1. Three required identifier layers

A common mistake is using the filename as the sole identifier for citations. Filenames can change, multiple folders can share the same name, and one document can be released many times. To handle this properly, separate at least three layers:

| Layer | Meaning | Example |
|---|---|---|
| Logical source (`sourceDocumentId`) | The document users recognize across revisions | `HR-LEAVE-POLICY` |
| Source version (`sourceVersion`) | A specific release or revision of the document | `v4`, `2026-10`, revision `a83f...` |
| Evidence unit (`chunkId`) | A passage extracted and indexed from one version | `HR-LEAVE-POLICY:v4:chunk:0017` |

In addition, each chunk needs a source location, such as page number, heading path, table ID, line, or offset. This location allows the application to bring the reader to the exact passage in the original copy.

The data relationship is typically:

```mermaid
flowchart TD
    S[Source document: HR-LEAVE-POLICY] --> V1[Version v3]
    S --> V2[Version v4]
    V1 --> P11[Page 11]
    V1 --> P12[Page 12]
    V2 --> P21[Page 11]
    V2 --> P22[Page 12]
    P21 --> C211[Chunk 0017]
    P21 --> C212[Chunk 0018]
    P22 --> C221[Chunk 0019]
```

A citation can point to one chunk, multiple chunks, a page, or a page range. However, it must always identify the source version from which the evidence originated.

## 2. Distinguishing duplicate sources from duplicate content

Two documents can have identical content yet still be two distinct sources. For example, a regulation published on the HR portal and a PDF copy sent via email share the same text. Conversely, the same logical source can have two versions with different content.

A single comparison should not be used for all kinds of duplication.

| Duplicate type | Example | Appropriate handling |
|---|---|---|
| Duplicate source identifier | Two records with the same `sourceDocumentId` and same version | Deduplicate ingestion records by source/version key |
| Duplicate file bytes | Two paths holding the same PDF | Store one physical copy, but preserve aliases and provenance for each location |
| Duplicate content after extraction | PDF and HTML have identical text | Identify the authoritative source; keep links to copies if needed |
| Duplicate chunk within the same version | A chunk ingested twice due to a rerun job | Upsert by stable `chunkId` or drop duplicate records |
| Near-duplicate chunks from overlap | Two adjacent chunks repeat part of a sentence | Keep needed chunks, merge citations by source passage |
| Identical content across two versions | v3 and v4 did not change a section | Do not merge away the version; preserve version and effective-date relationships |
| Identical content in two independent sources | Two policies both quote a clause | Display primary and cross-reference sources if needed |

**Duplicate content does not equal identical provenance.** If two documents share the same content yet have different owners, approval statuses, or access permissions, merging them into a single source can corrupt both citations and authorization.

## 3. Selecting the authoritative source when copies exist

When duplicates are detected, the system must determine which source is authoritative for the type of question being answered. For example:

- An approved HR policy in the document management system is the official source.
- A downloaded PDF or email attachment may be a reference copy.
- An FAQ page may paraphrase a policy without replacing the promulgated text.
- A translation may be helpful to readers but should link back to the approved original.

You can store source relationships such as `canonicalSourceId`, `duplicateOf`, `sourceAuthority`, or `sourceRelationship`. These fields must be set by governance workflows or the backend, never inferred by the LLM from content.

A source selection rule can consider:

1. Approval status and effective status.
2. Data owner and official publishing system.
3. Version and update timestamp.
4. Applicability scope and tenant.
5. What the user has permission to view.
6. Traceability back to the original copy.

If an official source has not been designated, display multiple sources with clear labels or state that the sources contain similar content. Do not silently pick one copy merely because it has a higher similarity score.

## 4. Deduplicating chunks with stable identifiers

During ingestion, each chunk should have a deterministic ID derived from source, version, and position or chunk sequence. For example:

```text
HR-LEAVE-POLICY:v4:chunk:0017
HR-LEAVE-POLICY:v4:chunk:0018
HR-LEAVE-POLICY:v4:chunk:0019
```

When multiple queries return the same chunk, use this ID to keep a single candidate copy. If using vector store IDs or `Document.getId()`, ensure that ID is genuinely stable across retrievals and never reused for different content.

Simple deduplication example:

```java
Map<String, Document> uniqueByChunkId = new LinkedHashMap<>();

for (Document document : retrievedDocuments) {
    Object rawChunkId = document.getMetadata().get("chunkId");
    String chunkId = rawChunkId == null
        ? document.getId()
        : rawChunkId.toString();

    if (chunkId == null || chunkId.isBlank()) {
        throw new IllegalArgumentException(
            "Document is missing chunkId or a stable document ID");
    }

    uniqueByChunkId.putIfAbsent(chunkId, document);
}

List<Document> uniqueDocuments = List.copyOf(uniqueByChunkId.values());
```

The snippet illustrates deduplication by chunk ID. If the same ID appears with different text or versions, that signals a data conflict; do not arbitrarily keep the first copy. Detect conflicts, log by ID, and handle them per ingestion policy.

### 4.1. Do not merge two versions into one chunk

Suppose chunk 17 in v3 and chunk 17 in v4 have identical content. They still belong to two distinct versions:

```text
HR-LEAVE-POLICY:v3:chunk:0017
HR-LEAVE-POLICY:v4:chunk:0017
```

If the question asks about the current policy, retrieval should filter for v4 or the active version. If the question asks "what was the rule last year?", v3 may be required evidence. Do not discard a version simply because the text matches; effective status and question intent determine the right version.

### 4.2. Overlap is not always duplication

Chunking may repeat part of the content between adjacent chunks to preserve context. Two chunks share overlapping text yet carry different surrounding sentences or conditions. Do not delete a chunk solely because part of its content overlaps.

Distinguish:

- Same `chunkId`: same evidence unit, usually only one candidate is needed.
- Different `chunkId` with same source/version and partial overlap: likely two consecutive passages; keep both if both are needed.
- Completely identical content at different locations: check whether the parser repeated headers/footers or extracted duplicates.
- Identical content across different sources/versions: keep separate provenance and apply source policies.

## 5. Grouping citations for multiple chunks from the same document

An answer can use multiple chunks from the same document. Displaying each chunk as an independent citation shows readers a repetitive list like:

```text
[1] Employee Handbook, page 12
[2] Employee Handbook, page 12
[3] Employee Handbook, page 13
```

They can be grouped into a single displayed source:

```text
[1] Employee Handbook, version v4, pages 12–13
```

Grouping should apply only at the citation presentation layer. Internally, the application must still retain the list of specific chunks and locations that supported the answer. That way, citations stay concise while every claim remains verifiable.

A citation grouping key typically consists of:

```text
sourceDocumentId + sourceVersion
```

Do not group solely by `title` or filename because two different documents can share a name. If a document has multiple translations or representations, include representation type or language in the key where appropriate.

### 5.1. Merging consecutive pages

If used chunks reside on pages 12, 13, and 14 of the same version, the UI can display the page range 12–14. If the pages are 12 and 17, do not display 12–17 as if every page in between supported the answer. Display `pages 12, 17` or two separate ranges.

One approach:

1. Group chunks by `sourceDocumentId` and `sourceVersion`.
2. Collect unique page numbers of the chunks actually used.
3. Sort pages in ascending order.
4. Merge consecutive page numbers into ranges.
5. Retain the list of chunk IDs and offsets to retrieve specific passages.

Example:

| Pages with evidence | Suggested display |
|---|---|
| 4, 5, 6 | Pages 4–6 |
| 4, 6, 7 | Pages 4, 6–7 |
| 4, 9 | Pages 4, 9 |
| 4, 5, 9, 10, 11 | Pages 4–5, 9–11 |

### 5.2. Keeping evidence passages inside a grouped citation

A grouped citation can contain multiple evidence passages:

```json
{
  "sourceDocumentId": "HR-LEAVE-POLICY",
  "sourceVersion": "v4",
  "title": "Employee Handbook",
  "pageRanges": [[12, 13]],
  "evidence": [
    {"chunkId": "HR-LEAVE-POLICY:v4:chunk:0017", "page": 12},
    {"chunkId": "HR-LEAVE-POLICY:v4:chunk:0018", "page": 12},
    {"chunkId": "HR-LEAVE-POLICY:v4:chunk:0019", "page": 13}
  ]
}
```

This is an illustrative structure. `pageRanges` serves display; `evidence` retains links to each chunk actually used. Do not store only the page range and drop chunk IDs, as it becomes hard later to identify which passage supported which claim.

## 6. Multi-page documents and chunks spanning page boundaries

A PDF document can have paragraphs or tables spanning two pages. A chunker may produce a chunk starting near the bottom of page 12 and ending at the top of page 13. Citations must then accurately reflect the evidence span.

Some helpful metadata fields:

| Field | Example | Meaning |
|---|---|---|
| `pageStart` | `12` | First page containing content in the chunk |
| `pageEnd` | `13` | Last page containing content in the chunk |
| `pageNumbers` | `[12, 13]` | List of pages actually used by the chunk |
| `startOffset` | `18240` | Start offset in the extracted representation |
| `endOffset` | `19510` | End offset |
| `sectionPath` | `Leave > Conditions` | Source structural path |
| `chunkId` | `...:chunk:0019` | Evidence identifier |

If you only store `pageNumber=12` while the chunk also contains page 13 content, the citation can be incomplete. If storing page range 12–13, ensure both pages actually appear in the chunk rather than inferring from chunk sequence numbers.

### 6.1. PDF page numbering conventions

PDFs usually have 1-based physical page numbers in readers, whereas PDF processing libraries may use 0-based indices. A document may also have printed page numbers on paper differing from physical page position, such as Roman numerals in front matter.

Distinguish:

- `physicalPageIndex`: parser API index, which may start at 0.
- `physicalPageNumber`: physical page number displayed in the PDF, usually starting at 1.
- `printedPageLabel`: page label printed on the document, e.g., `iv`, `1`, `A-3`.

Citations displayed to users should follow the convention familiar from the document or PDF viewer, while retaining physical page numbers to open the exact location. Do not arbitrarily add or subtract 1 across multiple layers; convert once at the parser boundary and document the convention clearly.

### 6.2. Tables and figures spanning multiple pages

A table may have headers on a preceding page and rows continuing on the following page. If the parser splits the table into separate chunks, metadata must retain table ID, column headers, and corresponding pages. Citations can point to multiple pages, and the application should indicate the supporting row or table section when possible.

For images, diagrams, or charts, OCR/captions may be stored as text chunks. Citations must point to the page containing the figure, and metadata must distinguish OCR/caption content from original body text. Do not cite a page merely because a chunk sits nearby if the figure actually resides on another page.

## 7. Document version as part of the citation

One logical document can have multiple versions: drafts, approved versions, currently effective versions, expired versions, or audit-archived versions. A citation stating only the document name without a version can cause readers to open the wrong copy.

Version metadata should include appropriate fields:

| Field | Purpose |
|---|---|
| `sourceVersion` | Revision ID or stable version number |
| `publishedAt` | Publication timestamp |
| `effectiveFrom` | Effective start timestamp |
| `effectiveTo` | Effective end timestamp, if any |
| `approvalStatus` | Approval status |
| `supersedesVersion` | Superseded version |
| `isCurrent` | Whether it is the current version per policy |
| `sourceSnapshotId` | Immutable identifier of the ingested source copy |

`publishedAt` and `effectiveFrom` may differ. A policy published on October 10 might only take effect on November 1. If a user asks "what rule was in effect on October 20?", the new version is not necessarily the right answer even though it has already been published.

Do not rely solely on filenames such as `policy-final-v2.pdf` to determine version. Pull revisions from the source system or manage an immutable internal ID.

## 8. Selecting versions by question intent

Version selection policy should be based on user intent and the queried timeframe.

| Question | Version to prioritize |
|---|---|
| "What does the current policy state?" | Copy confirmed to be active at query time |
| "What was the rule on 2026-10-20?" | Copy whose effective range covers 2026-10-20 |
| "What did the copy say before the revision?" | Previous version, identified via revision history |
| "What changed between v3 and v4?" | Both versions, keeping separate citations for each |
| "Who approved the new copy?" | Released copy together with authoritative approval metadata |

For questions about the present, the backend can apply a current-version filter before retrieval. For historical questions, determine the point in time and retrieve the version effective then. If the timeframe is unclear and could change the answer, ask the user or state assumptions explicitly.

Do not take chunks from v3 and v4 and merge them into one citation. If an answer compares two versions, display two clear sources or two version labels so readers can see which claim belongs to which version.

## 9. Handling content changes across versions

A new release may:

- Modify a small paragraph while leaving other pages unchanged.
- Insert or delete pages, shifting page numbers of later sections.
- Reflow layout, moving the same clause onto a different page.
- Change headings, clause numbers, or table structures.
- Update only release metadata without changing content.

Therefore, do not assume `chunkIndex=17` in v3 and `chunkIndex=17` in v4 are the same passage. Both position and content may have changed. Content hashes, section paths, source anchors, or diff algorithms can be used to find corresponding passages between two versions, yet the alignment result should be treated as a reference relationship rather than replacing each version's distinct ID.

If version comparison is needed:

1. Retrieve both authoritative source snapshots.
2. Normalize through the same parser/chunker pipeline if possible.
3. Compare sections, passages, or content hashes.
4. Record additions, edits, deletions, and locations in each version.
5. Create separate citations pointing to each snapshot and corresponding location.

When the parser or chunker changes, the same source version can produce different chunks. Hence, metadata should record `parserVersion` and `chunkerVersion` so it is clear which pipeline generated the evidence.

## 10. Structured citation data model

Do not store citations merely as display strings like "Employee Handbook, page 12". That string is insufficient to check permissions, open the right snapshot, or regenerate citations after a UI change.

An internal DTO set can include:

```java
public record EvidenceReference(
    String sourceDocumentId,
    String sourceVersion,
    String sourceSnapshotId,
    String chunkId,
    String title,
    List<Integer> pageNumbers,
    String sectionPath,
    Integer startOffset,
    Integer endOffset
) {}

public record CitationGroup(
    String sourceDocumentId,
    String sourceVersion,
    String title,
    List<Integer> pageNumbers,
    List<EvidenceReference> evidence
) {}
```

These are application-defined data types, not required Spring AI classes. They can be extended with language, source authority, effective date, or representation type. Use `sourceSnapshotId` to point to an immutable content copy if the source system supports it.

For each chunk placed into context, create an `EvidenceReference` from trusted metadata. Then group references into `CitationGroup` by `sourceDocumentId` and `sourceVersion` for clean display.

## 11. Creating Documents with source metadata in Spring AI

`org.springframework.ai.document.Document` represents content alongside metadata. During ingestion, attach enough fields so citations can be traced back:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceDocumentId", "HR-LEAVE-POLICY");
metadata.put("sourceVersion", "v4");
metadata.put("sourceSnapshotId", "snapshot-2026-10-10-001");
metadata.put("chunkId", "HR-LEAVE-POLICY:v4:chunk:0017");
metadata.put("title", "Employee Handbook");
metadata.put("pageNumbers", List.of(12, 13));
metadata.put("sectionPath", "Leave > Conditions");
metadata.put("effectiveFrom", "2026-11-01");
metadata.put("parserVersion", "pdf-parser-v2");
metadata.put("chunkerVersion", "semantic-chunker-v3");

Document chunk = Document.builder()
    .id("HR-LEAVE-POLICY:v4:chunk:0017")
    .text("Employees must submit a leave request ...")
    .metadata(metadata)
    .build();
```

The example illustrates attaching metadata. Verify the `Document` builder API for your Spring AI version. Metadata types must be compatible with your vector store; some stores require flat metadata or only support scalar types. If list-typed `pageNumbers` is unsupported, store `pageStart`, `pageEnd`, and keep the page list in a separate citation store.

Do not place full PDF contents or unguarded access URLs into metadata. Store internal IDs or URIs, then use the backend to resolve them into authenticated links.

## 12. Grouping citations from multiple Documents

After retrieval and post-processing, the application may receive multiple `Document`s. Each document must be mapped to an evidence reference and then grouped by source/version.

Pseudocode:

```text
references = documents.map(toEvidenceReference)

groups = groupBy(references,
    sourceDocumentId + sourceVersion)

for each group:
    pages = uniqueSorted(all pageNumbers)
    pageRanges = mergeConsecutivePages(pages)
    evidence = keepEachChunkReference(group)
    createCitationGroup(group.source, group.version, pageRanges, evidence)
```

Importantly, `mergeConsecutivePages` is for presentation only. Do not discard original chunk references after building page ranges. When opening a citation, the application can use `chunkId` or `sourceSnapshotId` to fetch the exact evidence passage.

If a document lacks `sourceDocumentId` or `sourceVersion`, do not group it by title. Mark the citation as missing provenance, refuse to use that document for answers requiring citations, or queue it for metadata repair.

## 13. A single claim may need multiple citations

One answer does not always mean one source. A synthesized claim may require multiple independent documents. For example:

"Employees receive 12 days of annual leave per year; days increase with tenure and requests require manager approval."

Where:

- The number of leave days may be supported by the leave policy.
- Tenure escalation rules may reside in the collective labor agreement.
- The approval workflow may reside in internal guidelines.

Citations should attach to each claim or claim group, rather than merely placing a source list at the end of the answer without clarifying which source supports which point.

A response structure might store:

```json
{
  "claims": [
    {
      "text": "Employees receive 12 days of annual leave per year.",
      "citationIds": ["C1"]
    },
    {
      "text": "The number of days may increase with tenure.",
      "citationIds": ["C2"]
    }
  ],
  "citations": [
    {"id": "C1", "sourceDocumentId": "LEAVE-POLICY", "sourceVersion": "v4"},
    {"id": "C2", "sourceDocumentId": "COLLECTIVE-AGREEMENT", "sourceVersion": "2026"}
  ]
}
```

This is an example application structure. The backend must verify that `citationIds` exist and that the sources genuinely belong to the retrieved evidence set. Do not accept model-invented citation IDs if they cannot map to valid evidence references.

## 14. When versions or sources conflict

If v3 says the deadline is 30 days and v4 says 15 days, do not blend the two passages into one answer without stating the versions. First determine which point in time the question asks about and which document is authoritative.

Common cases:

- **Expired old version:** use the current version for current-state questions; cite the old version only when explaining history.
- **Published but not-yet-effective new version:** use the currently effective version for "current" questions; mention the new version's effective date if relevant.
- **Two conflicting official sources:** do not pick by similarity score; apply source precedence rules or clearly surface the conflict and request verification.
- **Translation differs from original:** determine which copy holds legal/business authority and specify the source language.
- **Unverified copy:** do not treat it as having equal authority to an approved copy.

You can store `supersedesVersion`, `effectiveFrom`, `effectiveTo`, and `authorityLevel` relationships to support filtering. Precedence rules must come from data governance or the business, not be improvised by the LLM.

If the system cannot determine the right version, the answer should clearly state the limitation, such as "I found two versions with different deadlines; the applicable effective date needs confirmation." An answer with citations that picks the wrong version is still a wrong answer.

## 15. Citations for version-comparison questions

When a user asks "what changed in v4 compared to v3?", both versions are required evidence. Do not filter out the old version simply because `isCurrent=false`.

One presentation format:

| Item | v3 | v4 |
|---|---|---|
| Registration deadline | 3 days in advance | 5 days in advance |
| Applicability scope | Full-time employees | Full-time and probationary employees |
| Effective date | 2026-06-01 | 2026-11-01 |

Each column needs citations pointing to the exact version and corresponding page/section. If a clause remains unchanged across two versions, both copies can still be cited if the goal is to prove continuity; if only the current answer is needed, usually only the current copy is required.

Do not use v3 page numbers to cite v4 because content may have shifted. When comparing, create two separate `EvidenceReference` entries and only state differences after comparing the source snapshots.

## 16. Linking citations to the exact document copy

A displayed citation may read "Employee Handbook, v4, page 12". When the user clicks to open the source, the backend needs to resolve by `sourceDocumentId`, `sourceVersion`, or `sourceSnapshotId` to return the exact copy.

Do not rely solely on the logical document's current URL if that URL always points to the latest copy. When versions change, users might open v5 while the answer was generated from v4. If auditability is required, store immutable snapshots or reloadable revision IDs.

A resolver can execute:

1. Receive the citation ID or evidence reference.
2. Authenticate the user and check tenant/ACL.
3. Locate the snapshot for the right version.
4. Verify the snapshot is still permitted for access.
5. Generate a time-limited link or open the viewer at the exact page/anchor.
6. Record an audit event if required by the business.

Do not embed public storage URLs or long-lived signed URLs into prompts. The LLM should never decide source URLs. The backend creates links after checking permissions.

## 17. Security and access control when grouping citations

When grouping multiple chunks into one citation group, ensure all chunks in the group share the appropriate permission scope. Do not combine a public chunk with a restricted chunk and display a shared citation when the user lacks permission to view the whole source.

Principles:

- Apply tenant and ACL filters right during retrieval.
- Only group evidence permitted for use in the current request.
- Re-check permissions when resolving or opening citations.
- Do not use user-uploaded titles, URLs, or metadata as authorization proof.
- If a source has multiple versions with different ACLs, check permissions per snapshot/version.
- Do not let a citation group reveal the name or existence of sources the user is unauthorized to know about.

Post-processing and citation grouping are presentation and verification steps. They do not replace backend authorization.

## 18. Integrating with Spring AI and DocumentPostProcessor

In Spring AI, retrievers return `Document`s containing text and metadata. `DocumentPostProcessor` can deduplicate chunks, filter versions, or rank candidates before context augmentation. Once evidence is selected, an application citation builder layer can construct citation groups.

Example pipeline:

```mermaid
flowchart TD
    A[VectorStore retrieval] --> B[ACL / tenant filter]
    B --> C[Version and status filter]
    C --> D[Deduplicate by chunk ID]
    D --> E[Rerank and select evidence]
    E --> F[Build evidence references]
    F --> G[Group by source ID + version]
    G --> H[Render citation metadata]
    E --> I[Context augmentation]
    I --> J[Chat model]
    J --> K[Answer with verified citation IDs]
```

Permission and version filtering steps must happen before content enters the prompt or an external reranker service. The citation builder only receives documents that have passed checks.

Example converting a `Document` into an evidence reference:

```java
static EvidenceReference toEvidenceReference(Document document) {
    Map<String, Object> metadata = document.getMetadata();

    String sourceId = Objects.toString(
        metadata.get("sourceDocumentId"), null);
    String version = Objects.toString(
        metadata.get("sourceVersion"), null);
    String chunkId = Objects.toString(
        metadata.get("chunkId"), document.getId());

    if (sourceId == null || version == null
            || chunkId == null || chunkId.isBlank()) {
        throw new IllegalArgumentException(
            "Document is missing required provenance for citation");
    }

    @SuppressWarnings("unchecked")
    List<Integer> pages = (List<Integer>) metadata.getOrDefault(
        "pageNumbers", List.of());

    return new EvidenceReference(
        sourceId,
        version,
        Objects.toString(metadata.get("sourceSnapshotId"), null),
        chunkId,
        Objects.toString(metadata.get("title"), "Document"),
        List.copyOf(pages),
        Objects.toString(metadata.get("sectionPath"), null),
        (Integer) metadata.get("startOffset"),
        (Integer) metadata.get("endOffset")
    );
}
```

This is illustrative code for an internal DTO. In production, validate metadata types instead of casting directly; vector stores may return `pageNumbers` as an array, JSON string, or lack list support. Normalize metadata in the vector store adapter before constructing evidence references.

## 19. Keeping citations accurate with streaming

If the answer is streamed, citations may arrive after the text they support. Do not let the model emit URLs or page numbers directly and treat them as verified citations.

A safer design:

1. Retrieval creates the evidence reference set and citation IDs on the backend.
2. The prompt provides only short source codes, such as `[C1]`, `[C2]`, alongside evidence content.
3. The model emits citation IDs in the answer.
4. The backend validates that every ID belongs to the request's citation set.
5. The UI maps IDs to title, version, and page after verification.

If citations are confirmed only after the stream completes, the UI can temporarily show markers while marking the response as incomplete. Do not allow clicking citations not yet resolved by the backend.

If policy requires showing no claims before citations are verified, buffer the response or use `call()` and validate before emitting content.

## 20. Testing duplicate sources, multiple pages, and versions

Build a test suite covering the following cases:

1. Two queries return the same `chunkId`; the citation has only one evidence reference for that chunk.
2. Two chunks from the same source/version on consecutive pages; the grouped citation shows the right page range.
3. Two chunks on pages 12 and 17; the citation does not erroneously display range 12–17.
4. One chunk spans two pages; the citation retains both pages.
5. Two documents share the same title yet have different `sourceDocumentId`; citations are not wrongly merged.
6. Two versions have identical text yet different effective status; current and historical queries pick the right version.
7. Version-comparison questions; separate citations for each version.
8. Chunks belonging to expired versions do not appear in current-state queries.
9. Document missing version or chunk ID; system reports a provenance error or handles per policy.
10. Unauthorized users do not see citation groups or source links.
11. Current source URL points to a new version; the resolver still opens the exact cited snapshot.
12. Model-invented citation IDs absent from the evidence set are rejected.

These tests should inspect both internal data structures and display strings. A citation that looks right in the UI yet points to the wrong snapshot is still a bug.

## 21. Evaluating citation quality

A useful citation needs the right source, right version, right location, and support for the attached claim. Evaluate using these criteria:

| Criterion | Verification question |
|---|---|
| Source accuracy | Does the citation point to a source actually containing the evidence? |
| Version accuracy | Does the cited version match the timeframe and question intent? |
| Page/section accuracy | Are the page, section, or excerpt at the right location? |
| Claim support | Does the source passage actually support the claim in the answer? |
| Duplicate handling | Does the citation avoid repeating sources while preserving provenance? |
| Coverage | Do important claims have sufficient supporting sources? |
| Access correctness | Does the user have permission to view the cited source and snapshot? |
| Link integrity | Does the link open the exact cited copy and location? |

You can measure citation precision (proportion of citations that actually support claims) and citation coverage (proportion of claims needing citations that have suitable citations). Do not optimize raw citation count alone; many irrelevant citations can make verification harder for readers.

## 22. Observability and citation lifecycle management

To investigate errors, log the necessary identifiers:

- `requestId` and `answerId`.
- `sourceDocumentId`, `sourceVersion`, `sourceSnapshotId`.
- `chunkId` of each piece of evidence.
- Source page, section, or offset.
- Parser, chunker, and embedding model versions if reproducibility is needed.
- Citation IDs attached to each claim.
- Retrieval timestamp and permission status at answer-generation time.

Do not log full document content. Use IDs, hashes, locations, and operational metadata; if snapshots must be stored for auditing, apply appropriate retention policies and access controls.

When a document is deleted or a version is revoked, historical citations may still need to remain in audit records. However, opening the source must follow current policy. You can retain citation metadata to explain old answers while displaying that the source is no longer available or was revoked, rather than misleadingly pointing to a new version.

## 23. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Same content means same source | Provenance, owner, approval, and permissions can differ |
| Title alone is enough to group citations | Group by source ID and version, not display name |
| Grouping citations means chunk IDs can be dropped | Keep evidence references for each chunk to verify claims |
| Start and end page suffice for every chunk | A chunk may only cover certain pages in a range; store actual page lists when needed |
| Parser page numbers always match PDF pages | Parsers may use 0-based indices; documents have distinct printed page labels |
| The newest version is always the active version | `publishedAt` can differ from `effectiveFrom`; questions may ask about history |
| Same chunk index means same passage across versions | Content and position can change; IDs must bind to the version |
| Rerankers or LLMs can choose the official source | Source authority must come from trusted metadata/governance rules |
| Model-generated citation IDs can be used directly | Backend must verify IDs are in the request's evidence set |
| Deleting an old version requires deleting historical citations | Audits may need citation metadata kept, while source access follows policy |

## 24. Implementation checklist

- [ ] Stable `sourceDocumentId` exists for logical documents.
- [ ] `sourceVersion` and `sourceSnapshotId` exist for every release.
- [ ] Every chunk has a unique `chunkId` within the source/version scope.
- [ ] Metadata stores page, section, offset, or appropriate source location.
- [ ] Deduplicate by stable ID and detect same-ID conflicts.
- [ ] Do not merge independent sources merely because text or title matches.
- [ ] Group displayed citations by source ID + version.
- [ ] Retain the list of evidence chunks inside each citation group.
- [ ] Merge consecutive pages without creating ranges that include pages lacking evidence.
- [ ] Define physical page, printed page label, and page index conventions clearly.
- [ ] Select versions by effective time and question intent.
- [ ] Version-comparison questions have separate citations for each version.
- [ ] Citation resolver opens the exact snapshot and checks ACLs.
- [ ] Citation IDs from the model are verified against the backend evidence set.
- [ ] Tested duplicate sources, chunk overlap, multiple pages, and conflicting versions.
- [ ] Track source accuracy, version accuracy, page accuracy, and citation coverage.

Reliable citations require preserving the links between the logical source, version, and individual evidence passages. Deduplicate by stable IDs, group citations at the display layer by `sourceDocumentId` together with `sourceVersion`, while still preserving the chunks and pages that actually support the answer. For multi-page or multi-version documents, determine the exact location and effective timeframe; the backend creates links to the authoritative snapshot and checks permissions every time a user opens a source.
