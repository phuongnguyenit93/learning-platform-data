# Mapping Source Codes to Title, URL, Page, or Section

In a Retrieval-Augmented Generation (RAG) application, an answer is only useful when the reader can inspect the evidence supporting it. A retrieved `Document` passage usually contains chunk content and metadata, yet the language model does not inherently know the canonical URL, display title, page number, or section in the original document. The application needs to map the source identifier and chunk identifier to an openable source location.

A good design separates three concerns: identifying which chunk supported the answer, looking up authoritative source information, and generating a link to the exact location. Application-assigned citation codes let the model reference evidence; a source registry or catalog maps that code to a title, URL, page, or section. The application checks permissions and validity before displaying the link.

In Spring AI, a `Document` has `id`, `text`, and `metadata`. During ingestion, store the necessary identifiers and locators in metadata. During retrieval, preserve metadata through reranking, joining, and context augmentation. After generating the answer, use the set of `Document`s actually placed into context to build citations on the server side. Do not let the model generate URLs, page numbers, or document names itself.

## 1. Why map citations back to the original source?

A vector store might return a passage such as:

```text
Administrators must revoke login access within 4 business hours
after HR confirms the termination date.
```

This text alone is not enough to display a trustworthy citation. The application also needs to know:

- Which document does this passage belong to, and what title should the user see?
- Which version of the document is being cited?
- Is the source a PDF, web page, internal document, or another record?
- Which page, heading, section, or line is the passage on?
- What is the canonical URL, and is the current user authorized to open it?

If only a filename is displayed, the user may not be able to locate the passage to verify. If a generic URL without a locator is used, they must search manually through a long document. If a URL is taken from LLM-generated output, the application might display a non-existent link or point to the wrong source.

A citation should guide the reader from a statement in the answer to the exact evidence in the original document. When a precise locator is unavailable, the application should specify the source at the document or section level; it must never guess page numbers or anchors.

## 2. Distinguishing source ID, chunk ID, and evidence ID

These three identifiers have different lifecycles and purposes:

| Identifier | Scope | Purpose |
|---|---|---|
| `sourceId` | Logical document or data source | Identifies the origin, e.g., `POL-ACCESS` |
| `chunkId` | A split passage within a source version | Identifies the specific content that was embedded/indexed |
| `evidenceId` | A single retrieval or response call | Provides a short label for the model to reference evidence in the current request |

Example:

```text
sourceId: POL-ACCESS
sourceVersion: 2026-04
chunkId: POL-ACCESS-2026-04-p12-c03
evidenceId: E2
```

`sourceId` remains stable across document updates. `sourceVersion` distinguishes modified content. `chunkId` binds to a specific piece of content in that version. An `evidenceId` like `E2` typically only has meaning within a single request and is recreated for the set of documents actually put into the prompt.

Do not use `sourceId` in place of `chunkId`: one document can have hundreds of chunks across many pages or sections. Likewise, do not use `evidenceId` as a long-term storage key: another request may use `E2` for a completely different document.

## 3. Designing metadata to preserve locators from ingestion

Citation details should be captured while the parser still knows the exact position of the content. If you only keep extracted text and discard page numbers, headings, or offsets, it is difficult to recover exact locators at answer time.

A reference metadata schema:

| Key | Suggested type | Meaning |
|---|---|---|
| `sourceId` | String | Logical ID of the document |
| `sourceVersion` | String | Immutable version or revision |
| `chunkId` | String | Stable ID of the chunk |
| `contentHash` | String | Hash of original/passage content for verification |
| `title` | String | Source title at ingestion time, used to assist display |
| `sourceType` | String | `PDF`, `HTML`, `DOCX`, `CODE`, `DATABASE`... |
| `pageNumber` | Integer | Display page, 1-based by convention |
| `pageStart`, `pageEnd` | Integer | Page range if the chunk spans multiple pages |
| `sectionPath` | String | Heading/section path, e.g., `4 > 4.2 > Access review` |
| `sectionAnchor` | String | Stable HTML heading anchor if available |
| `paragraphIndex` | Integer | Paragraph index within the section if provided by the parser |
| `lineStart`, `lineEnd` | Integer | Line range for source code or logs |
| `sourceUri` | String | Canonical URI or system-managed reference key |
| `tenantId` / `accessScope` | String | Access permission scope |

Not every source type has all fields. For PDFs, `pageNumber` is usually helpful. For HTML, `sectionPath` and `sectionAnchor` can be more accurate than page numbers. For code, `lineStart`/`lineEnd` and the repository revision may be appropriate locators. Only record fields that the parser or source can reliably determine.

### Page numbering conventions

Many PDF libraries index pages starting at 0 in their APIs, whereas readers see the first page as page 1. Convert at the ingestion boundary and store `pageNumber` using the 1-based display convention. If you also need to store the technical index, use a separate field name such as `pageIndexZeroBased`; do not mix two conventions in one field.

For PDFs with cover pages or printed footer numbers that differ from physical order, distinguish `pdfPageNumber` from `printedPageLabel`. For example, the 8th physical page might carry the printed page number "iv". Citations should use the locator type that the document viewer can open accurately, and can display both when readers need to cross-reference.

## 4. Creating Spring AI Documents with citation metadata

A Spring AI `Document` can carry text and custom metadata. Example when creating a chunk from a PDF:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", "POL-ACCESS");
metadata.put("sourceVersion", "2026-04");
metadata.put("chunkId", "POL-ACCESS-2026-04-p12-c03");
metadata.put("contentHash", chunk.contentHash());
metadata.put("title", "Access Control Policy");
metadata.put("sourceType", "PDF");
metadata.put("pageNumber", 12);
metadata.put("sectionPath", "4.2 Access review");
metadata.put("sourceUri", "catalog://documents/POL-ACCESS/2026-04");
metadata.put("tenantId", tenantId);

Document document = Document.builder()
    .id("POL-ACCESS-2026-04-p12-c03")
    .text(chunk.text())
    .metadata(metadata)
    .build();
```

`catalog://...` in the example is an internal identifier for looking up the source registry, not a browser URL. The application can store `sourceUri` under an internal convention or store only `sourceId` and `sourceVersion` and look up the canonical URL in the catalog. Do not treat `title` or `sourceUri` metadata coming from an uploaded file as authoritative data for direct display.

When `VectorStore` persists and returns `Document`s, verify whether the adapter preserves metadata types such as integers, strings, and booleans accurately. Some backends normalize types or support a limited set of metadata types. If `pageNumber` gets converted to a string, the citation resolver layer must handle it per the defined schema, or ingestion must normalize data before writing.

## 5. Source registry: storing authoritative source info

Chunk metadata should hold identifiers and locators. Canonical source details such as approved title, display URL, document type, and access policy should be managed in a separate catalog or registry.

Example model:

```java
public record SourceDescriptor(
    String sourceId,
    String sourceVersion,
    String displayTitle,
    URI canonicalUri,
    String sourceType,
    boolean active
) {}

public interface SourceCatalog {
    Optional<SourceDescriptor> find(String sourceId, String sourceVersion);
}
```

`SourceCatalog` is an application-defined abstraction. It can read from a document management database, a content management system, or a dedicated metadata table. When citations are built, the catalog supplies the canonical title and URI for the exact version, avoiding reliance on self-reported URLs in chunks or LLM-generated URLs.

For internal documents with access controls, `canonicalUri` can be an application route like `/documents/{id}/versions/{version}`. That endpoint authenticates the user and checks permissions upon opening. For public sources, the catalog can store the official HTTPS URL. Do not store short-lived signed URLs as long-term canonical URLs; generate temporary links after authentication if storage requires them.

## 6. Mapping locators by source type

No single way of building location URLs fits every format. Store locators according to the source's semantics and use a `CitationLinkFactory` to generate links.

| Source type | Locators to store | How to display or open |
|---|---|---|
| PDF | Physical page, printed page, section if parsed | Open the PDF at the corresponding page or display "page 12" |
| HTML/web | Canonical URL, heading path, fragment/anchor | URL with `#section-anchor` if the anchor is stable |
| DOCX | Heading path, bookmark, or paragraph index if available | Open the document and show the section; do not invent anchors if viewer lacks support |
| Source code | Repository, revision/commit, file path, line range | Link to the exact commit and lines in the repository viewer |
| Database | Allowed entity/table and record key | Route to look up the record or record code, subject to permissions |
| Email/ticket | Message ID/ticket ID, subject, and timestamp | Open the detail page through an authenticated application |

### 6.1. PDF: linking to a page

For PDF viewers supporting the `#page=` fragment, you can generate a URL like:

```text
https://docs.example.org/policies/access-control.pdf#page=12
```

This is a convention supported by some common PDF viewers, not a guarantee across every viewer. If your system has a custom viewer, use the route/parameter published by that viewer. Do not add or subtract one page at display time if ingestion already normalized `pageNumber` as 1-based.

### 6.2. HTML: linking to a heading

If the page has stable anchors, the link can look like:

```text
https://docs.example.org/security/access-control#access-review
```

Do not generate fragments from `sectionPath` by custom slugification if the source HTML does not follow that rule. Extract the actual `id` from the parser or source catalog. If there is no anchor, display the section path alongside the main page URL.

### 6.3. Source code: linking to revision and lines

For code, a path pointing to the `main` branch can change over time. Store the commit SHA or immutable revision alongside `filePath`, `lineStart`, and `lineEnd`. Links are built according to the structure of the repository viewer used by the system. If no viewer supports line anchors, display the file path and line range as text.

## 7. CitationLinkFactory and CitationResolver

Separating metadata resolution from URL generation allows each source type to have its own rules and makes testing easier.

```java
public record SourceLocator(
    Integer pageNumber,
    Integer pageStart,
    Integer pageEnd,
    String sectionPath,
    String sectionAnchor,
    String filePath,
    Integer lineStart,
    Integer lineEnd
) {}

public record CitationTarget(
    String evidenceId,
    String sourceId,
    String sourceVersion,
    String title,
    URI uri,
    SourceLocator locator
) {}

public interface CitationLinkFactory {
    URI createLink(SourceDescriptor source, SourceLocator locator);
}
```

The resolver reads metadata from the `Document`s actually selected as context, queries the catalog, and creates `CitationTarget`:

```java
public final class CitationResolver {

    private final SourceCatalog sourceCatalog;
    private final CitationLinkFactory linkFactory;
    private final SourceAccessPolicy accessPolicy;

    public CitationResolver(
        SourceCatalog sourceCatalog,
        CitationLinkFactory linkFactory,
        SourceAccessPolicy accessPolicy
    ) {
        this.sourceCatalog = sourceCatalog;
        this.linkFactory = linkFactory;
        this.accessPolicy = accessPolicy;
    }

    public Optional<CitationTarget> resolve(
        String evidenceId,
        Document document,
        UserPrincipal user
    ) {
        Map<String, Object> metadata = document.getMetadata();
        String sourceId = requiredString(metadata, "sourceId");
        String version = requiredString(metadata, "sourceVersion");

        SourceDescriptor source = sourceCatalog.find(sourceId, version)
            .orElseThrow(() -> new IllegalStateException("Unknown source version"));

        accessPolicy.assertCanRead(user, source);

        SourceLocator locator = locatorFrom(metadata);
        URI uri = linkFactory.createLink(source, locator);

        return Optional.of(new CitationTarget(
            evidenceId,
            source.sourceId(),
            source.sourceVersion(),
            source.displayTitle(),
            uri,
            locator
        ));
    }

    private String requiredString(Map<String, Object> metadata, String key) {
        Object value = metadata.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException("Missing citation metadata: " + key);
        }
        return text;
    }

    private SourceLocator locatorFrom(Map<String, Object> metadata) {
        return new SourceLocator(
            integerValue(metadata.get("pageNumber")),
            integerValue(metadata.get("pageStart")),
            integerValue(metadata.get("pageEnd")),
            stringValue(metadata.get("sectionPath")),
            stringValue(metadata.get("sectionAnchor")),
            stringValue(metadata.get("filePath")),
            integerValue(metadata.get("lineStart")),
            integerValue(metadata.get("lineEnd"))
        );
    }

    // Type conversion helpers must validate ranges and data types against the schema.
}
```

`UserPrincipal`, `SourceAccessPolicy`, `integerValue`, and `stringValue` are application-defined components. The example focuses on the mapping flow; a production implementation must handle missing metadata, invalid page numbers, invalid line ranges, and catalog errors. If a source lacks a locator, the resolver can return a document-level citation with an empty locator rather than inventing a page or section.

`SourceAccessPolicy` must check permissions when building or opening citations. A citation is not an access grant. Just because a user sees a title in the answer does not mean they are allowed to open the original document.

## 8. Injecting evidence IDs into context for the LLM to reference

The model should reference an application-generated evidence code rather than writing filenames or URLs itself. Evidence IDs can be generated per request:

```text
[E1]
Administrators must revoke login access within 4 business hours...

[E2]
If the account is under legal hold, only disable login capability...
```

The prompt can instruct the model:

```text
Answer the question using the provided evidence.
After each factual statement, list the supporting evidence code, for example [E1].
Only use evidence codes that appear in the context. If there is no evidence,
clearly state that the information cannot be verified. Do not invent URLs, titles, or page numbers.
```

On the server side, keep a request-scoped map:

```java
Map<String, Document> evidenceById = new LinkedHashMap<>();

for (int i = 0; i < selectedDocuments.size(); i++) {
    String evidenceId = "E" + (i + 1);
    evidenceById.put(evidenceId, selectedDocuments.get(i));
}
```

The formatter adds the corresponding evidence label to the context. After the model responds, the parser extracts codes such as `E1`, `E2`, checks that each code exists in `evidenceById`, and only then calls `CitationResolver`. Non-existent codes must be stripped or flagged as invalid citations; never look up a source simply because the model named it.

`evidenceId` is a per-request label. If saving answers to history or cache, also store a mapping snapshot or the verified `sourceId`, `sourceVersion`, and `chunkId`. Do not reuse label `E1` in a new request without creating a new mapping.

## 9. Building statement-level citations

An answer may contain multiple statements and each statement may need different evidence. Citations at the very end of the entire answer may fail to show which source supports which point.

Example output structure:

```json
{
  "claims": [
    {
      "text": "Administrators must revoke login access within 4 business hours after HR confirms the termination date.",
      "evidenceIds": ["E1"]
    },
    {
      "text": "For accounts under legal hold, data must be preserved.",
      "evidenceIds": ["E2"]
    }
  ],
  "unanswered": []
}
```

This is an illustrative schema for structured output. The application must validate the JSON, limit the number of evidence IDs, and verify they belong to the request's evidence set. A claim without an evidence ID or referencing only non-existent IDs should be marked unverified, regenerated, or not displayed as a sourced conclusion.

Not every sentence needs a citation, such as greetings or transitional sentences. However, statements containing figures, clauses, requirements, deadlines, technical conclusions, or document-based recommendations need appropriate evidence.

Even a valid evidence ID does not prove the claim is true. The citation resolver only confirms the source and locator; a groundedness evaluation or claim-evidence check must determine whether the content actually supports the statement.

## 10. Deduplicating and grouping citations

Multiple chunks can come from the same document. They can be grouped under a single source title to keep the UI clean, without losing each piece of evidence's distinct locator.

Example:

```text
Access Control Policy (version 2026-04)
- Page 12, section 4.2 — supports the requirement to revoke login within 4 hours. [E1]
- Page 13, section 4.3 — specifies the legal hold exception. [E2]
```

Only merge citations when they share the same `sourceId`, `sourceVersion`, and equivalent locator. Two chunks on different pages must retain two separate locations. Two different versions of a document must not be merged as one source if the content may differ.

When `DocumentPostProcessor` compresses or creates new `Document`s, preserve IDs and locator metadata, or provide a mapping from the output document back to the source chunks. If a compressed summary combines evidence from multiple chunks, a single `pageNumber` metadata field is insufficient; a list of evidence spans and corresponding locators is needed.

## 11. URL management and link safety

URLs displayed in citations must come from a server-controlled catalog or link factory. Do not use URLs returned by the LLM and do not arbitrarily concatenate strings from untrusted metadata into links.

Checks to include:

- Only allow approved schemes, typically `https` or relative internal routes.
- For external domains, verify the hostname is in an allowlist or governed source registry.
- Disallow `javascript:`, `data:`, `file:`, or unexpected schemes.
- Do not create open redirects from client-supplied `sourceId` or `url` parameters.
- Do not place API keys, bearer tokens, or time-limited signed URLs into long-lived metadata.
- Check permissions at the document-opening endpoint; a citation URL must not be treated as an authorization mechanism.
- For revoked documents, apply the history policy: hide the citation, show an authorized archived copy, or report that the source is no longer available.

If you need to create a PDF `#page=12` or HTML `#section-id` link, encode the fragment per URL rules and test with the real viewer. Do not append query strings or fragments to URLs with complex structures via simple string concatenation; use a proper URI builder.

## 12. Source versioning and citation stability

Citations should point to the exact version that supported the answer. If document `POL-ACCESS` is updated from `2026-04` to `2026-10`, a claim created from the old version should not silently open a "latest" URL without informing the reader of the version.

Store:

- Stable `sourceId`.
- Immutable `sourceVersion` or revision.
- `contentHash` to identify the ingested content.
- `chunkId` and locator within that version.
- Ingestion timestamp and effective status if required by the business.

The source catalog should resolve the `(sourceId, sourceVersion)` pair to the title and URI of that exact revision. If the source does not support versioned URLs, the UI must display the version and retrieval timestamp; do not claim the current link holds the exact old content.

When a document is deleted or access is revoked, citations saved in history may no longer be openable. The application should have statuses such as `SOURCE_UNAVAILABLE`, `VERSION_ARCHIVED`, or `ACCESS_REVOKED` and handle them according to retention, deletion, and audit policies.

## 13. Security and multi-tenancy

A citation is a pathway to data, so all retrieval authorization principles also apply when building and opening citations.

- Build the set of retrievable `Document`s using server-side tenant/access filters.
- Only issue evidence IDs for documents that passed permission checks.
- Do not put internal `sourceUri` values or sensitive document names into the prompt if the model does not need them.
- Do not accept citation IDs injected by the client into the response.
- The resolver verifies that the evidence ID belongs to the current request and the document belongs to the current tenant.
- Check permissions again when the user opens the URL or internal route.
- Avoid logging URLs with tokens, document contents, or personal information.

Do not return "document X exists but you are not allowed to view it" if doing so leaks information. When sources are restricted, the answer can state that no matching documents are available within the current access scope.

## 14. Testing citation mapping

Tests should span from ingestion metadata to the final URL. A fixture suite can include PDF, HTML, and code:

| Evidence | Source | Expected locator | Citation result |
|---|---|---|---|
| `E1` | `POL-ACCESS@2026-04` | PDF page 12, section 4.2 | Title + page 12 URL + section 4.2 |
| `E2` | `RUNBOOK@v3` | HTML heading `restart-service` | Title + URL with fragment |
| `E3` | `APP-SOURCE@commit-a1b2` | `src/AuthService.java`, lines 80–96 | Repository link to exact commit and lines |

Cases to test:

1. Missing `sourceId` or `sourceVersion` causes the resolver not to fabricate a citation.
2. Source version missing from catalog returns an unavailable status.
3. `pageNumber` equal to 0, negative, or wrong type is rejected/flagged as an error.
4. `lineStart` greater than `lineEnd` is rejected.
5. Non-existent HTML anchor does not get a fabricated fragment.
6. URLs with out-of-policy schemes or hostnames are blocked.
7. LLM-generated evidence IDs absent from the request map are dropped.
8. Valid evidence IDs whose source belongs to another tenant are not resolved.
9. Two chunks from the same source on different pages preserve separate locators.
10. Citations of an old version are not silently mapped to the latest content.
11. Context compression preserves mappings to original chunks and locators.
12. Users with revoked access cannot open old citations if policy requires current permission checks.

## 15. Observability and operations

Monitoring citation quality helps detect ingestion, metadata, and generation bugs:

| Metric | Meaning |
|---|---|
| `rag_citation_rate` | Proportion of claims needing sources that have at least one citation |
| `rag_valid_evidence_id_rate` | Proportion of evidence IDs in output present in the request map |
| `rag_citation_resolution_success` | Proportion of source/version pairs successfully resolved by the catalog |
| `rag_locator_coverage` | Proportion of citations having page/section/line locators when supported by the source |
| `rag_broken_link_rate` | Proportion of links that fail to open or where the viewer fails to locate the position |
| `rag_access_denied_citation` | Count of citations denied due to permissions |
| `rag_stale_source_rate` | Proportion of citations pointing to expired versions |
| `rag_citation_groundedness` | Proportion of claims actually supported by evidence according to evaluation |

Logs should contain correlation ID, evidence ID, source ID/version, chunk ID, and resolver error codes. Avoid logging full contents, signed URLs, or tokens. When investigating wrong citations, use content hashes and locators to cross-check against the ingested document copy.

## 16. Common pitfalls and remedies

| Symptom | Possible cause | Remedy |
|---|---|---|
| Citation only shows filename | Ingestion did not store source registry or locator | Add source ID/version and page/section metadata |
| Link opens right document but wrong page | Inconsistent 0/1 page indexing convention | Normalize display pages at ingestion and test viewer |
| Citation points to new version instead of retrieved one | Storing only source ID, not version | Resolve by `(sourceId, sourceVersion)` |
| LLM generates non-existent URL | Using URL from model output | Render URLs only from catalog/link factory |
| Citation does not match claim | Model referenced wrong evidence ID or evidence does not support claim | Validate IDs and evaluate claim-evidence alignment |
| Citation after compression lacks locator | Post-processor dropped metadata or merged chunks | Preserve evidence map and original locators |
| One source listed multiple times | Multiple chunks from the same source | Group by source/version while keeping each locator |
| User can open another tenant's link | Citation endpoint lacks permission checks | Check authorization when resolving and opening |
| PDF/HTML link does not jump to position | Viewer lacks fragment support or anchor is unstable | Use a supported viewer route, or display locator as text |

## 17. Recommended implementation workflow

1. Identify source types and extractable locators right at ingestion.
2. Normalize `sourceId`, `sourceVersion`, `chunkId`, locator, and access scope metadata.
3. Maintain a source catalog with canonical titles and URIs per version.
4. Preserve metadata when storing `Document`s, retrieving, reranking, joining, and compressing context.
5. Create per-request evidence IDs for the exact set of chunks placed into the prompt.
6. Instruct the LLM to reference evidence IDs; do not ask it to invent URLs or page numbers.
7. Parse and verify evidence IDs before building citations.
8. Use a citation resolver and link factory to map sources to title, URL, page, section, or line range.
9. Validate URLs, versions, tenants, and access permissions at display/open time.
10. Keep claim-to-evidence mappings to evaluate groundedness and handle disputes.
11. Monitor locator coverage, link health, stale sources, and citation correctness.

Mapping source codes to titles, URLs, pages, or sections is part of RAG data design, not a cosmetic UI step. When ingestion saves accurate locators, the source catalog manages URLs and versions, and the server verifies evidence IDs before rendering, users can inspect every statement in an answer back to the exact document and position. This approach improves verifiability, supports auditing, and reduces the risk of fabricated or misattributed citations.

## References

- [Spring AI Reference — Document and Metadata](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
