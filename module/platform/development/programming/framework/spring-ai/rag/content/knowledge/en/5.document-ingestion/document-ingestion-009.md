# Size Limits, Access Sources, and Unreadable Documents

The document ingestion pipeline of a Retrieval-Augmented Generation (RAG) application must handle data arriving from diverse sources: user uploads, internal repositories, document management systems, or external services. Not every file is safe, valid, or extractable as text. A massive file can exhaust memory; a user-supplied URL can point to an internal service; a corrupted or encrypted PDF can cause the parser to fail.

In Spring AI applications, `DocumentReader` and specific readers convert data sources into `Document` objects for downstream chunking, embedding, and vector store persistence. Readers are only one part of the pipeline. The application must enforce limits on size, content type, access permissions, processing time, and failure recovery before admitting documents into the index. The goal is to ensure every document is processed within resource bounds, within proper access scopes, and with an explicit status when it cannot be read.

## 1. Limits That Must Be Controlled

Do not set a single upload file size limit and consider it sufficient. A document passes through multiple layers, each consuming a different kind of resource:

| Layer | Limits to Consider | Risks Without Control |
|---|---|---|
| HTTP upload | Request size and per-file size | Large requests exhaust bandwidth, heap, or temporary disk |
| Intake storage | Capacity per tenant, user, and retention period | Storage fills up or gets abused |
| Format and extraction | File type, decompressed size, entry count | Spoofed files, archive bombs, or unwanted payloads |
| Parser/OCR | Page count, runtime, memory, character count, and image count | Parser stalls, exhausts CPU/RAM, or generates huge output |
| Chunking | Chunk size, total chunk count, and overlap | Sudden spike in vector counts |
| Embedding | Batch size, tokens, provider limits, and concurrent requests | Timeouts, throttling, and rising costs |
| Vector store | Batch size, metadata size, and index capacity | Write failures, higher latency, or storage exhaustion |

Limits should be configured by document type and use case. For instance, a 300-page report PDF may be valid in a background batch pipeline, whereas a synchronous endpoint expecting fast responses may accept only smaller files. Distinguish technical limits, product quotas, and model provider limits.

## 2. Upload Limits in Spring Boot

For applications accepting multipart uploads, Spring Boot lets you configure request and file limits:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 25MB
      file-size-threshold: 1MB
```

`max-file-size` bounds a single file's size; `max-request-size` bounds the total multipart request. `file-size-threshold` sets the threshold at which multipart data is flushed to temporary disk storage instead of held entirely in memory. These values are only starting examples and must be tuned to deployment resources and business requirements.

Spring Boot limits must align with reverse proxies, API gateways, load balancers, and servlet containers. If a proxy has a lower limit, requests will be rejected before reaching the application. If a proxy allows much larger requests than the application, the system must still handle application-layer errors cleanly.

Do not read entire large files into a `byte[]` just to inspect or forward them. Stream the data, write to a quota-bound staging area, compute checksums while streaming, and clean up temporary files upon completion or failure. Client-supplied filenames should be used solely as sanitized display names; never concatenate them directly into storage paths.

## 3. Verifying File Types and Input Content

Client-provided filename extensions and HTTP `Content-Type` headers are insufficient to determine true format. A file named `report.pdf` can still hold completely different contents. Combine:

- An allowlist of accepted business formats, e.g., PDF, DOCX, TXT, or HTML.
- Actual byte counting while reading the stream, even if the client declares `Content-Length`.
- File signature checks (magic bytes) or a format-detection library such as Apache Tika.
- Rejecting empty files, invalid files, and unsupported formats.
- Malware scanning per environment policy before parsers run.
- For archives or compressed formats, limiting total decompressed size, entry count, and nesting depth.

Do not rely solely on file extensions to pick a `DocumentReader`. After identifying the true format, select the matching reader and inspect extraction output. For example, PDFs can use a PDF reader, DOCX files can use an Office-capable reader, and plain text can use a simple reader. For scans or images, run OCR rather than expecting a regular text parser to read them.

An application-level input validation step can be structured as follows:

```java
public record AcceptedUpload(
    String originalName,
    String detectedMediaType,
    long size,
    String sha256
) {}

public AcceptedUpload validateUpload(MultipartFile file) throws IOException {
    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("File is empty");
    }

    long maxBytes = 20L * 1024 * 1024;
    if (file.getSize() > maxBytes) {
        throw new IllegalArgumentException("File exceeds the upload limit");
    }

    String detectedType;
    try (InputStream input = file.getInputStream()) {
        detectedType = tika.detect(input);
    }

    Set<String> allowedTypes = Set.of(
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain"
    );

    if (!allowedTypes.contains(detectedType)) {
        throw new IllegalArgumentException("Unsupported document type");
    }

    return new AcceptedUpload(
        sanitizeDisplayName(file.getOriginalFilename()),
        detectedType,
        file.getSize(),
        calculateSha256(file.getInputStream())
    );
}
```

This example illustrates a validation boundary assuming the application has configured `tika`, `sanitizeDisplayName`, and `calculateSha256`. In production code, compute the checksum during the first stream pass or save to staging and read from that file; avoid opening redundant streams. Nor does `MultipartFile.getSize()` replace counting actual bytes read. If strict streaming enforcement is required, the copy routine must abort immediately once `maxBytes` is exceeded.

## 4. Controlling Access Sources

Data sources are not limited to file uploads. A RAG application may fetch documents from object storage, content management systems, internal APIs, websites, or connectors. Each source carries its own authentication model and trust boundary.

### 4.1. Internal Sources and Repositories

For internal sources, prefer system-managed document IDs or object keys rather than accepting arbitrary filesystem paths. The ingestion service must verify:

- The requester has permission to read the source document.
- Which tenant or data scope the document belongs to.
- The document's source version and active status.
- Credentials used to access the source come from a secret store or trusted identity context.
- URIs or object keys map strictly into an approved storage area.

Never allow clients to pass an arbitrary filesystem path and read it with `FileSystemResource`. That can lead to path traversal or reading config files, secrets, and OS data. Map document IDs to object keys only after authorization checks and ensure operations stay within the permitted namespace.

### 4.2. External URLs and SSRF Risks

If an application lets users submit URLs for document ingestion, that endpoint becomes a potential Server-Side Request Forgery (SSRF) vector. Attackers may try to trick the application into accessing loopback addresses, private IPs, cloud metadata endpoints, admin ports, or internal-only services.

Combine these protections:

- Allow only necessary schemes, typically `https`; reject `file:`, `ftp:`, `jar:`, and unexpected schemes.
- Enforce a managed hostname allowlist or domain list when business requirements allow.
- Resolve DNS and block loopback, private, link-local, multicast, unspecified, and sensitive IP ranges; re-check after redirects and at actual connection time.
- Disable automatic redirects or cap redirect hops; re-verify hostname and target IP at every hop.
- Enforce connect timeouts, response timeouts, maximum downloaded bytes, and redirect limits.
- Use an egress proxy or network policy to block access to internal networks and metadata services.
- Never forward cookies, bearer tokens, or user credentials to another domain on redirect.

Validating the URL string or hostname before invoking the HTTP client is not enough, because DNS can change between validation and connection (DNS rebinding). Egress-level network policy is a crucial layer of defense. Never use `new URL(userInput).openStream()` or an HTTP client with default redirects to fetch arbitrary URLs.

### 4.3. Credentials and Tenant Scope

When connecting to authenticated sources, use dedicated service credentials or tokens scoped to the exact audience and permissions needed. Never store access tokens in `Document` metadata, chunk content, or logs. If a source holds multi-tenant data, derive the tenant from the authenticated identity and enforce filters at the retrieval layer; never treat a client-supplied tenant ID as proof of access.

## 5. Limits When Reading and Processing Documents

Even after receiving a valid file, parsers can consume unexpected resources. Set limits for each processing stage:

| Stage | Example Limits |
|---|---|
| PDF parser | Maximum page count, parse timeout, memory, and image count to process |
| Office/archive | Entry count, decompressed size, archive nesting depth, and total duration |
| OCR | Concurrent OCR pages, render DPI, timeout, and total pixel count |
| Text extraction | Output character count, block count, and empty-content ratio |
| Chunking | Max chunks per document, max tokens per chunk, and overlap |
| Embedding | Batch size, tokens per batch, concurrency, and retry budget |
| Vector store | Batch size, write timeout, and retry count |

Exact numbers depend on infrastructure and SLAs. A fixed page limit may work for PDF contracts, yet it does not replace time and memory limits because a single page can contain ultra-high-resolution images. For parsers without built-in timeouts, run processing inside workers or processes/containers with enforced CPU, memory, and runtime caps.

Limit concurrent parsing tasks. If many users upload simultaneously, each individual file might stay under limits while aggregate tasks still exhaust CPU, heap, or temporary disk. Use bounded queues, semaphores, or capped worker pools; reject or defer tasks when the queue is full.

## 6. Classifying Unreadable Documents

"Unreadable" has multiple root causes, and each requires a different response. Do not lump them all into one generic error or silently skip failing pages.

| Error Category | Symptoms | Handling Strategy |
|---|---|---|
| Corrupted file | Parser reports structural error, unexpected EOF, or cannot open | Mark failed; allow re-upload or request a clean copy |
| Unsupported format | MIME/format not on the allowlist | Reject early with a clear reason |
| Encrypted/password file | Parser requests a password or fails decryption | Prompt user via a secure channel or reject per policy |
| Scanned PDF | No text layer or nearly empty extracted text | Route to OCR if supported |
| Low-quality OCR | Many garbled chars, low confidence, or missing diacritics | Flag for review, retry preprocessing, or request a better scan |
| Oversized document | Exceeds byte, page, character, or time limits | Reject or route to a higher-quota batch workflow |
| Unreachable source | 401/403, 404, timeout, DNS, or network failure | Verify permissions and source status; retry conditionally |
| Partial extraction | Some pages succeed while others fail | Record succeeded/failed pages and apply partial ingestion policy |
| Empty or useless content | Only headers/footers, garbage chars, or too little text | Do not index; route to inspection queue |

An encrypted document is not the same as a corrupted document. If business rules permit password-protected files, provide a secure mechanism to supply passwords, never log passwords, and clear them from memory after use. Never attempt to brute-force or crack document passwords.

## 7. Processing States and Failure Recovery

Manage state per document and, when needed, per page or stage. A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid or exceeds quota
    VALIDATING --> STAGED: Input accepted
    STAGED --> EXTRACTING
    EXTRACTING --> EXTRACTED: Full content read
    EXTRACTING --> PARTIAL: Some pages failed
    EXTRACTING --> RETRY_WAIT: Transient error
    EXTRACTING --> UNREADABLE: Unrecoverable error
    RETRY_WAIT --> EXTRACTING: Retry budget remaining
    EXTRACTED --> CHUNKING
    PARTIAL --> REVIEW: Requires partial handling policy
    CHUNKING --> EMBEDDING
    EMBEDDING --> INDEXING
    INDEXING --> INDEXED
    REVIEW --> INDEXED: Approved by policy
    REVIEW --> REJECTED: Failed requirements
```

You can add states like `CANCELLED`, `QUARANTINED`, or `DELETED` depending on lifecycle needs. Every state transition should record timestamp, error code, failing stage, attempt count, and correlation ID. Avoid recording sensitive content in error fields.

### Conditional Retries

Retries fit transient failures such as network timeouts, HTTP 429, certain 5xx errors, or temporary embedding provider unavailability. Retries do not fix corrupted files, unsupported formats, missing permissions, or locked documents. Use exponential backoff with jitter, cap attempt counts and total elapsed time, and respect `Retry-After` headers when returned by providers.

Once retry budget is exhausted, move the document to a pending-investigation state or dead-letter queue. Never retry indefinitely, as doing so creates fetch loops, drives up costs, and clogs queues.

### Partial Handling

For multi-page PDFs, some pages may succeed while others fail. Define policy by document type:

- Reject the entire document if any mandatory page is missing.
- Allow indexing successful pages while marking the document `PARTIAL`, without claiming full ingestion.
- Require an operator or document owner to approve before publishing a new version.

Never silently drop failed pages and mark the document `INDEXED`. That creates the false impression that the entire source is searchable and can leave answers missing critical evidence.

## 8. Protecting the Live Index from Bad Documents

Separate staging areas from the live query-serving index. A safe workflow:

1. Store the file in staging with ID and checksum.
2. Validate permissions, file type, size, and quotas.
3. Extract and check quality; log failed pages or sections.
4. Chunk, attach metadata, and generate embeddings.
5. Write vectors to an unpublished area/version.
6. Verify chunk counts, mandatory metadata, and write status.
7. Switch the version to `ACTIVE` only after passing quality checks.
8. Clean up staging data and old versions per retention policy.

If a new document version is unreadable, the previously active version can keep serving queries if source policy permits. If a document is revoked or access expires, deactivate the old source per governance requirements—never leave revoked data live simply because the new ingest failed.

Ingestion operations should be idempotent. The same `sourceId`, `sourceVersion`, and pipeline version must not create duplicate chunks when a job re-runs. Use checksums, deterministic chunk IDs, upserts, or state tracking tables to detect already-completed work.

## 9. Cost Limits and Abuse Prevention

Beyond technical bounds, enforce quotas per user, tenant, or data source. Limits can include:

- Total uploaded bytes per day/month.
- Pending documents and concurrent jobs.
- OCR pages or total pixels processed.
- Total embedding tokens and provider API calls.
- Maximum indexed chunks per document.
- Storage footprint and original-file retention period.

Estimate cost before running heavy pipelines, especially OCR and embeddings. When quotas are exceeded, return clear status messages and let users choose batch processing, narrow scope, or contact administrators per product flows. Prevent repeated uploads of the exact same file from triggering redundant embedding runs; checksums help detect duplicates, but always scope checks by tenant and permissions to avoid leaking the existence of another user's documents.

## 10. Observability and Error Reporting

Every document should carry an `ingestionId` or correlation ID to link logs across steps. Trackable metrics include:

| Group | Metrics |
|---|---|
| Intake | Upload count, received bytes, file types, rejected count and reasons |
| Source | HTTP 401/403/404/429/5xx rates, timeouts, redirects, and DNS errors |
| Parser | Read duration, page count, character count, failed pages, empty-text ratio |
| OCR | OCR page count, confidence, latency, and manual-review rate |
| Resources | CPU, heap, staging disk usage, queue depth, and active concurrent jobs |
| Indexing | Chunk count, embedding tokens, vectors succeeded/failed, update latency |
| Quality | `PARTIAL`/`UNREADABLE` rates, missing metadata, and quarantined documents |

Logs should record error codes, failing stage, source type, size, duration, and internal IDs. Never log API keys, PDF passwords, full signed URLs, document content, or access tokens. When troubleshooting, use approved sample fixtures or sanitized test environments.

## 11. Example Service Organization for Ingestion

Split the pipeline into dedicated Spring services so each responsibility can be tested and bounded independently:

```java
public interface SourceAccessPolicy {
    AuthorizedSource authorize(IngestionRequest request, UserContext user);
}

public interface DocumentValidator {
    ValidatedDocument validate(StagedFile file);
}

public interface DocumentExtractor {
    ExtractionResult extract(ValidatedDocument document);
}

public interface ExtractionQualityChecker {
    QualityReport inspect(ExtractionResult result);
}

public interface IngestionCoordinator {
    IngestionStatus ingest(IngestionRequest request, UserContext user);
}
```

These interfaces illustrate application design, not built-in Spring AI APIs. `DocumentExtractor` can delegate to `PagePdfDocumentReader`, Office readers, or OCR adapters. `SourceAccessPolicy` verifies source and permissions before fetching; `DocumentValidator` enforces quotas and allowlists; `ExtractionQualityChecker` decides whether a document passes quality checks to enter chunking.

Do not let controllers download URLs, parse PDFs, call embeddings, and write vectors inside a single synchronous request. Controllers should validate requests, enqueue an ingestion job, and return an ID/status; workers process the queue with bounded concurrency and timeouts. Even for small documents needing immediate responses, retain appropriate limits and cancellation controls.

## 12. Pre-Production Pipeline Checklist

1. Enforce request/file limits at both gateway and Spring Boot; count actual bytes read.
2. Configure storage and processing quotas per user/tenant.
3. Enforce format allowlists, magic-byte checks, and policy-based malware scans.
4. Cap decompressed size, page count, parser runtime, OCR volume, and output character counts.
5. Read internal sources solely via authorized IDs/object keys.
6. When fetching URLs, enforce allowlists, DNS/IP checks, redirect limits, timeouts, byte caps, and egress policies against SSRF.
7. Keep credentials out of metadata and logs; enforce permissions at both ingestion and retrieval.
8. Classify corrupted, encrypted, unsupported, scanned, partial, and network errors separately.
9. Use conditional retries, backoff, attempt caps, and dead-letter queues.
10. Never publish `PARTIAL` or `UNREADABLE` documents as complete ingestions.
11. Use staging, version states, and idempotent writes to protect the active index.
12. Monitor metrics, safe logs, costs, and resource usage at every stage.

A trustworthy document ingestion pipeline knows exactly where files come from, who is authorized to read them, how many resources are consumed, and what happens when a parser fails. When limits are enforced end-to-end from upload to indexing, Spring AI applications can handle large documents and diverse sources while keeping security, data quality, resilience, and operational costs under control.
