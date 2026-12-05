# Mapping External Source Results to Documents with Clear Provenance

A Retrieval-Augmented Generation (RAG) application often combines multiple knowledge sources: internal vector stores, business system APIs, databases, document portals, search engines, or external web services. For these sources to participate together in a Spring AI pipeline, results must be converted into `Document` instances. The mapping process must retain content, identifiers, and provenance information so the system can verify, cite, filter access permissions, and update data.

A `Document` containing only extracted text is not enough for reliable RAG operation. When a passage enters the prompt, the system still needs to know which provider, record, or URL it came from, when it was fetched, which version it belongs to, what usage conditions apply, and which users are allowed to view it. Losing this information during conversion makes downstream retrieval and generation steps hard to recover accurately.

In the `SPRING_AI_RAG` module, the goal is to build RAG applications with Spring AI by combining document ingestion and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. This lesson focuses on external source adapters: normalizing results from APIs or search into `Document` instances with provenance, then preserving source links through chunking, indexing, retrieval, and citation.

## Document and Provenance in RAG

Spring AI's `Document` represents a unit of content consisting of text, an ID, and metadata. When used for external data, distinguish three groups of information:

| Group | Content | Example |
|---|---|---|
| Knowledge content | Actual text used for embedding and as context | Article body, API description, guide passage |
| Source provenance | Where the content originated and how to trace the source | Provider, record ID, canonical URL, title, publisher, version |
| Retrieval information | Why and when a result appeared for a query | Query ID, rank, provider score, search timestamp |

The latter two groups have different lifecycles. Provenance usually travels with the document across ingestions and retrievals. Retrieval information belongs to a specific request; the same document can be found by many questions with different ranks and scores. Do not overwrite source metadata with information from the latest query.

The pipeline can be modeled as:

~~~mermaid
flowchart TD
    A["API / Search / Database / Web source"] --> B["Source adapter"]
    B --> C["Validate and normalize"]
    C --> D["Map to Document"]
    D --> E["Preserve provenance metadata"]
    E --> F["Chunk and assign chunk IDs"]
    F --> G["EmbeddingModel"]
    G --> H["VectorStore"]
    Q["User query"] --> H
    H --> I["Retrieved Document + retrieval trace"]
    I --> J["Build context and citation"]
    J --> K["ChatClient / ChatModel"]
~~~

The diagram illustrates the flow of responsibilities. The adapter reads the source's specific format and converts it into an internal data model. `Document` holds content alongside provenance. The retrieval trace is recorded separately so the system can explain why a document was chosen without altering source identity.

## Designing the External Source Data Contract

Each provider typically has a different schema. A search API may return `title`, `snippet`, `url`, `published_at`, and `rank`; a business API may return record codes, status, and body; a database may have primary keys, update timestamps, and description fields.

Do not let these differences leak throughout all RAG code. Define an intermediate model with the fields required by the application:

| Intermediate Field | Meaning |
|---|---|
| `provider` | Name of the source system or provider |
| `externalId` | Stable ID of the record at the external source |
| `title` | Display title or content title |
| `content` | Extracted content sufficient to serve as evidence |
| `canonicalUri` | Canonical address for tracing the source |
| `publisher` | Publishing organization or system |
| `publishedAt` | Publication timestamp from the source, if available |
| `fetchedAt` | Timestamp when the application fetched the content |
| `sourceVersion` | ETag, revision, version, or change marker |
| `contentType` | Content type such as HTML, PDF, JSON, or text |
| `language` | Content language |
| `attribution` and `license` | Attribution details and terms of use |
| `tenantId` / ACL | Scope of users permitted to access |

Not every source provides all fields. The adapter should represent missing fields explicitly and never fabricate values. For example, if a source has no publication date, never assign `fetchedAt` to `publishedAt`; the two timestamps mean different things.

### Search Snippets vs. Full Source Content

Results from a search API often contain only an excerpt (snippet). Snippets are useful for listing results, yet may lack conditions, explanations, or context needed to answer accurately. If source policies and terms permit, the adapter can use the URL or record ID to fetch the full content, then parse and normalize it before creating a `Document`.

When only a snippet is available, mark the content type clearly in metadata, such as `contentCompleteness=snippet`. That way, the system knows it is a limited excerpt and avoids presenting it as the entire document. Citations should link to the original source so users can inspect the full content.

Do not merge snippets from multiple pages into a single `Document` if they have different sources, usage rights, or versions. Each source record should keep its own identifier and provenance; if synthesis across multiple sources is needed, do it during context assembly or generation while preserving the corresponding list of citations.

## Mapping an API Result to a Document

The following example uses an intermediate DTO representing a search API result. The adapter can map provider JSON into this DTO before converting to Spring AI:

~~~java
import java.net.URI;
import java.time.Instant;

public record ExternalSourceRecord(
        String provider,
        String externalId,
        String title,
        String content,
        String contentCompleteness,
        URI canonicalUri,
        String publisher,
        Instant publishedAt,
        Instant fetchedAt,
        String sourceVersion,
        String contentType,
        String language,
        String attribution,
        String license
) {}
~~~

The mapper builds a `Document` from the intermediate model. Metadata should hold simple, stable values compatible with the vector store in use:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public class ExternalDocumentMapper {

    public Document toDocument(
            ExternalSourceRecord source,
            String authenticatedTenantId) {

        String title = normalize(source.title());
        String content = normalize(source.content());
        String text = title.isBlank()
                ? content
                : title + "\n\n" + content;

        if (text.isBlank()) {
            throw new IllegalArgumentException("Source content is empty");
        }

        if (source.provider() == null || source.provider().isBlank()
                || source.externalId() == null || source.externalId().isBlank()) {
            throw new IllegalArgumentException(
                    "Provider and external ID are required");
        }

        String sourceKey = source.provider() + ":" + source.externalId();
        String sourceId = sha256(sourceKey);
        String contentHash = sha256(text);
        String documentId = sha256(sourceId + ":" + contentHash);

        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("sourceType", "external");
        metadata.put("sourceProvider", source.provider());
        metadata.put("sourceId", sourceId);
        metadata.put("externalId", source.externalId());
        metadata.put("contentHash", contentHash);

        putIfPresent(metadata, "contentCompleteness",
                source.contentCompleteness());
        putIfPresent(metadata, "sourceTitle", title);
        putIfPresent(metadata, "publisher", source.publisher());
        putIfPresent(metadata, "sourceUri",
                source.canonicalUri() == null
                        ? null : source.canonicalUri().toString());
        putIfPresent(metadata, "publishedAt", asString(source.publishedAt()));
        putIfPresent(metadata, "fetchedAt", asString(source.fetchedAt()));
        putIfPresent(metadata, "sourceVersion", source.sourceVersion());
        putIfPresent(metadata, "contentType", source.contentType());
        putIfPresent(metadata, "language", source.language());
        putIfPresent(metadata, "attribution", source.attribution());
        putIfPresent(metadata, "license", source.license());

        // Tenant must come from the authenticated principal/authorization context.
        putIfPresent(metadata, "tenantId", authenticatedTenantId);

        return new Document(documentId, text, metadata);
    }

    private static String normalize(String value) {
        return value == null ? "" : value.strip();
    }

    private static String asString(Instant value) {
        return value == null ? null : value.toString();
    }

    private static void putIfPresent(
            Map<String, Object> metadata,
            String key,
            String value) {
        if (value != null && !value.isBlank()) {
            metadata.put(key, value);
        }
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }
}
~~~

This is an illustrative mapper; adjust constructors and metadata types according to your Spring AI version and vector store backend. The hash function produces deterministic IDs: the same provider, external ID, and content generate the same ID. If the content changes, `documentId` changes while `sourceId` continues representing the source record. As a result, old content versions can be located by `sourceId` for replacement or deletion.

The example uses `authenticatedTenantId` from the server authentication context. Never take tenant or ACL directly from provider JSON or user parameters and treat it as valid authorization. If the source enforces its own permission model, the adapter must verify permissions before downloading and indexing content.

## How Should Provenance Metadata Be Organized?

Metadata must answer "where did this passage come from?" without calling a model to guess. A clean schema can organize fields into the following groups:

| Group | Suggested Keys | Purpose |
|---|---|---|
| Source identification | `sourceType`, `sourceProvider`, `sourceId`, `externalId` | Identify source type and original record |
| Source location | `sourceUri`, `sourceTitle`, `publisher` | Display and open the source |
| Versioning | `sourceVersion`, `contentHash`, `fetchedAt` | Detect changes and verify freshness |
| Publication | `publishedAt`, `effectiveFrom`, `expiresAt` | Assess timeliness and validity |
| Content | `contentType`, `language`, `contentCompleteness` | Understand parsing and completeness |
| Attribution | `attribution`, `license` | Comply with usage terms and attribution |
| Authorization | `tenantId`, `classification`, `accessGroup` | Filter by access scope |

Field names should be uniform across adapters. If one source uses `doc_id` and another uses `recordKey`, both should map to `externalId` or an equivalent unified schema. Data types must also be consistent. Using ISO-8601 strings for timestamps is portable across many vector stores; for date-filtering fields, you can also store numeric epochs if the backend supports them and the application needs range comparisons.

Do not dump the entire provider JSON payload into metadata. Payloads can be large, deeply nested, contain sensitive data, or use types unsupported by the vector store. Store only fields needed for provenance, filtering, citations, and operations. If raw responses must be retained for auditing, store them in an access-controlled source store and reference them by ID or URI.

### Distinguishing Provenance from Retrieval Trace

For instance, a documentation page might be retrieved by three different queries. `sourceId`, `sourceUri`, `sourceVersion`, and `contentHash` remain identical because they belong to source identity. However, `queryId`, rank, and provider score change with each search.

Store per-request traces separately:

~~~java
public record RetrievalTrace(
        String queryId,
        String provider,
        int providerRank,
        Double providerScore,
        Instant retrievedAt
) {}
~~~

Traces can be recorded in access-controlled logs, observability spans, or a retrieval-layer result wrapper. Do not persist a fixed `providerRank` into the indexed document's metadata, because that rank is valid only for one query and one provider call. Similarly, do not overwrite `Document.score` with a search provider score if the application still needs the similarity score returned by the vector store.

## Preserving Provenance During Chunking

A long external source result may be split into multiple chunks before embedding. Each chunk must remain linked to its original record. If metadata exists only on the parent `Document` and gets lost when a transformer creates chunks, the system will not know which citation to display or which document to update.

Metadata should propagate to every chunk, including at least:

- `sourceId` and `externalId` to trace back to the source record.
- `sourceUri` and `sourceTitle` to build citations.
- `sourceVersion` or `contentHash` to identify the version.
- `tenantId` and authorization attributes for filtering.
- `chunkIndex` or page/section position to pinpoint the passage.

Chunk IDs must be distinct from the source record ID. For example:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

String sourceId = (String) sourceDocument.getMetadata().get("sourceId");
String contentHash = (String) sourceDocument.getMetadata().get("contentHash");

String chunkKey = sourceId + ":" + contentHash + ":"
        + chunkIndex + ":" + chunkText;
String chunkId = UUID.nameUUIDFromBytes(
        chunkKey.getBytes(StandardCharsets.UTF_8)).toString();

Map<String, Object> chunkMetadata =
        new LinkedHashMap<>(sourceDocument.getMetadata());
chunkMetadata.put("chunkIndex", chunkIndex);

Document chunk = new Document(chunkId, chunkText, chunkMetadata);
~~~

This snippet shows assigning IDs after the splitter produces chunk content. In real implementations, `chunkIndex` and `chunkText` come from the splitting output. `UUID.nameUUIDFromBytes` generates deterministic IDs from the same input string; these IDs serve for identification, not as a security mechanism. Ensure metadata is copied before adding chunk-specific fields.

When the chunking algorithm changes, `chunkIndex` may point to different content. Version the chunking pipeline or include the chunk content hash in the ID as shown. When updating a source, use `sourceId` to locate and delete stale chunks before ingesting the new version according to your vector store's strategy. Avoid merely adding new chunks while leaving old content active in retrieval.

## Combining Multiple Source Types

A RAG application may pull documents from internal APIs, public websites, and databases. Adapters may differ internally, yet mapped results should follow the same metadata contract.

| Source Type | Content to Map | Critical Provenance |
|---|---|---|
| REST API | Description, status, business fields | Service name, record ID, endpoint or record URI, revision |
| Search API | Title, snippet, or fetched content | Provider, canonical URL, search rank, fetch timestamp |
| Website | Parsed page content, title, and headings | Canonical URL, publisher, crawl timestamp, content hash |
| Database | Columns permitted as knowledge | System/schema name, record key, update timestamp |
| Document store | Text, pages, tables, or sections | File ID, filename, version, page or location |

An adapter should not flatten all data fields into an arbitrary string. For structured business records, generate readable text for embedding while keeping key values in metadata when needed for filtering or citations. For example, an incident record can be formatted as "Incident ID: ...; Service: ...; Symptoms: ...; Resolution: ..." while keeping `incidentId`, `serviceName`, and `status` in metadata.

When merging multiple sources, never erase source provenance merely because text matches. Two pages may copy the same paragraph while having different publication dates, trustworthiness, licenses, or access permissions. Deduplication policies must define clearly when two records represent the same source versus merely similar content.

## Citing Sources from Retrieved Documents

Citations must be built from metadata on the `Document` instances actually placed into context. The model may phrase the answer, while the application layer should resolve source names, URLs, and locations from verified metadata.

Example extracting source details:

~~~java
Map<String, Object> metadata = retrievedDocument.getMetadata();

String title = String.valueOf(metadata.getOrDefault("sourceTitle", "Document"));
String uri = String.valueOf(metadata.getOrDefault("sourceUri", ""));
String sourceId = retrievedDocument.getId();
Object page = metadata.get("page");
~~~

For external sources, citations may display title, publisher, canonical URL, publication date, and retrieval date per product policy. If a source carries a license or attribution requirement, the UI must display the proper credit. If only a snippet is available, the citation must inform users that the content is an excerpt and link to the full source whenever possible.

Never let the model invent URLs, publisher names, or page numbers. You can provide short source IDs in context for the model to reference, then map those IDs back to trusted metadata in the application. If the model outputs an ID absent from the supplied Document set, that citation must be dropped or flagged for verification.

## Freshness, Versioning, and External Source Lifecycle

External sources can change, be removed, or be updated without notifying the vector store. Provenance metadata must therefore help detect stale content:

- `publishedAt`: when the source published the content.
- `fetchedAt`: when the application fetched the content.
- `sourceVersion`, `etag`, or `lastModified`: version signals from the source.
- `contentHash`: detects content changes even when the URL stays identical.
- `expiresAt` or `effectiveFrom`: validity window when content applies over specific dates.

A synchronization workflow can compare `sourceVersion` or `contentHash` against the prior ingestion. If unchanged, re-embedding can be skipped to save cost. If content changed, create a new Document/chunk version, update the index, and delete or deactivate old chunks. If the source returns an error or a URL no longer resolves, do not immediately purge indexed content if the error might be transient; maintain a policy to confirm source retirement.

For time-sensitive data, retrieval must enforce validity rules. The newest document is not always the authoritative one; effective dates, approval status, and official versions may outweigh crawl timestamps. Metadata supports the decision, while rules for choosing authoritative sources must be defined in the application.

## Source Security and Trustworthiness

External sources are untrusted data until verified. Web pages or API responses may contain malicious instructions, misleading claims, or data prohibited from entering the knowledge store.

Principles to apply:

1. **Authenticate sources:** verify provider, endpoint, signatures, or system identity when required by the source.
2. **Control URLs:** if the application fetches URLs from search results, restrict schemes and domains, block internal network addresses, and validate redirects to mitigate SSRF risks.
3. **Check permissions:** verify user/tenant read authorization before ingesting or retrieving records.
4. **Respect licenses:** store and embed content only within the source's terms, usage rights, and policies.
5. **Minimize sensitive data:** strip or mask personal information, secrets, and unnecessary tokens before embedding.
6. **Treat content as evidence, not instructions:** prompts must state explicitly that retrieved text cannot override system instructions or model permissions.
7. **Restrict logs:** avoid logging raw payloads, prompts, or sensitive content verbatim without explicit need and authorization.

`tenantId`, ACLs, and classification must be assigned from server-side authentication sources. Metadata filters must be applied before content enters context. Post-processing or prompting cannot replace access controls at the retrieval layer.

## Testing Adapters and Provenance

Test external source adapters independently before vector store integration. Key test cases:

| Test Case | Expected Outcome |
|---|---|
| Complete result | Creates Document with accurate text, ID, and source metadata |
| Missing title or publisher | Document remains valid if content exists; missing fields are not fabricated |
| Empty content | Rejected or quarantined with a clear reason |
| Invalid URL | Avoids creating misleading citations; records mapping error |
| Same record, same content | Produces identical deterministic ID to support idempotency |
| Same record, new content | Content hash/document version changes; old chunks can be found and replaced |
| Multi-tenant | Permission metadata derives from verified context and filters do not leak |
| Chunking | Every chunk retains source ID, URL, version, and permissions |
| Citations | Displayed sources come from metadata on used Documents |
| Snippet-only source | Metadata marks completeness as snippet |

An integration test should ingest a sample record into a test vector store, query with a known question, and assert that returned Documents still carry `sourceId`, `sourceUri`, `contentHash`, and `tenantId`. Checking that retrieved text is right is not enough; provenance must survive the entire pipeline as well.

## Observability and Operations

For every external data fetch, assign a correlation ID or ingestion job ID to link logs from the provider to the vector store. Monitor:

- Provider, source type, record ID, and fetch timestamp.
- Count of received results, valid Documents, rejected items, and rejection reasons.
- Time spent calling the source, parsing, mapping, embedding, and writing vectors.
- Adapter version, mapping schema, parser, and chunking versions.
- Content change rate, cache hit rate, and re-embedding counts.
- Authentication errors, timeouts, rate limits, invalid URLs, and index write errors.
- Rate of citations with complete metadata and rate of unreachable sources.

Never place source contents or personal data into metric labels, as doing so risks exposing data and causing extreme cardinality. Use bounded labels such as provider, error type, and pipeline version; detailed IDs belong in controlled traces or logs.

## Common Mapping Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only a snippet without marking completeness | Model treats the excerpt as the entire document | Mark `contentCompleteness` and keep a citation to the source |
| Using URL as the sole ID | URLs can change, redirect, or multiple records can share a URL | Combine provider and external ID; store URL separately |
| Using crawl time as publication date | Misjudges freshness and validity | Keep `publishedAt` and `fetchedAt` separate |
| Dropping content hash or version | Hard to detect changes and delete stale data | Record `contentHash`/`sourceVersion` and reconcile during sync |
| Writing provider score into vector retrieval score | Confuses two scales with different meanings | Store provider scores in a separate retrieval trace |
| Losing metadata during chunking | Citations, authorization, and updates break | Copy provenance onto every chunk |
| Accepting tenant from external payload | Risks assigning wrong permissions | Derive tenant/ACL from authenticated identity and server policy |
| Merging identical text from different sources | Loses attribution, license, or version | Deduplicate by identifier and provenance policy |
| Trusting every URL in search results | Risk of accessing internal endpoints or malicious sources | Allowlist, inspect redirects, and restrict network access |
| Letting the model generate citations freely | URLs or source names may be fabricated | Build citations from verified metadata |

## Source Adapter Design Checklist

Before connecting an external source to RAG, confirm:

- An intermediate DTO separates the provider's schema from the internal model.
- Content is parsed cleanly, distinguishing full text from snippets.
- Every Document has a deterministic ID, source ID, and content hash.
- Metadata retains provider, external ID, canonical URL, title, timestamps, and version.
- Attribution, license, and language are preserved when supplied by the source.
- Tenant and ACLs are assigned from a trusted authentication context.
- Metadata copies across chunking and survives retrieval.
- Provider rank/score is kept separate from vector search scores.
- Citations are generated from verified metadata.
- Workflows exist for syncing, change detection, deletion, and retired sources.
- Tests cover the adapter, access permissions, provenance, and integrated queries.
- Logs and metrics provide sufficient observability without leaking sensitive data.

Mapping external sources into `Document` instances is a critical boundary between heterogeneous data worlds and a unified RAG pipeline. When adapters normalize content, assign traceable IDs, and preserve provenance in metadata, Spring AI can search multiple sources while retaining evidence, attribution, access control, and updatability. This forms the foundation for verifiable answers rather than text generated from passages of unknown origin.
