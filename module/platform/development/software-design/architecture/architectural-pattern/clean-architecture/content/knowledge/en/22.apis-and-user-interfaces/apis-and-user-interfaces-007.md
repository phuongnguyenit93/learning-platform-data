# Handling Uploads, Downloads, and Streaming Through Contracts Tailored to Resource Needs

## Learning outcomes

After this lesson, learners can:

- Choose buffered or streaming contracts based on size, lifetime, and how content is used.
- Design input/output ports independent of `MultipartFile`, `HttpServletResponse`, `Resource`, or storage SDKs.
- Enforce size limits, verify content types, and control access permissions.
- Stream data sequentially, manage resource closing, and handle mid-transfer failures.
- Test use cases with fakes, adapters against real storage/databases, and HTTP with appropriate tests.

## 1. Choose contracts based on resource characteristics

Not every file needs streaming. Contracts should reflect **how the application uses content**, rather than copying framework types.

| Need | Suitable contract | Trade-off |
| --- | --- | --- |
| Small avatar, tight size limit | `byte[]` or bounded content | Simple, but holds the entire file in RAM |
| Large file, sequential processing | `InputStream`/`OutputStream` via port | Steadier RAM usage; must manage stream lifecycle |
| Very large file, direct client transfer | Time-limited upload/download URL issued by adapter | Offloads API server; requires permission checks, expiry, and upload completion |
| Resume download from offset | Range contract with offset/length | Requires HTTP 206, `Content-Range`, and validators |
| Resumable multipart upload | Use cases/ports managing sessions and parts | More complex; must handle duplicate parts, expiry, and assembly |

Buffered is not inherently wrong: when file size limits are small and clear, `byte[]` is easy to test, easy to retry, and avoids stream lifecycle bugs. Streaming is not automatically better: if downstream must buffer everything anyway or read repeatedly, its benefits can vanish.

Running example: a user uploads a document to an asset repository and later downloads it. Use cases enforce permissions and policies; the HTTP adapter handles multipart/responses; the storage adapter handles the filesystem or object storage.

## 2. Application contracts: metadata and content separated

The types below belong to the application. They use Java/JDK only and have no knowledge of Spring MVC, Servlet, JPA, or S3 SDKs.

~~~java
// application/UploadContent.java
package example.application;

import java.io.IOException;
import java.io.InputStream;

public interface UploadContent {
    String originalFilename();
    String declaredMediaType();
    long declaredSize();

    // Returns a fresh stream per call; caller is responsible for closing it.
    InputStream openStream() throws IOException;
}
~~~

~~~java
// application/AssetContentStore.java
package example.application;

import java.io.IOException;
import java.io.InputStream;
import java.util.Optional;

public interface AssetContentStore {
    // Consumes source fully before returning; does not retain stream past call.
    // Caller owns and closes source. Adapter must bound actual bytes read,
    // detect format from content, and only publish valid objects.
    StoredContent put(
        String assetId, InputStream source,
        long maxBytes, String declaredMediaType
    ) throws IOException;

    Optional<OpenedContent> open(String assetId) throws IOException;
    void delete(String assetId) throws IOException;
}
~~~

~~~java
// application/StoredContent.java
package example.application;

public record StoredContent(
    long actualSize, String detectedMediaType, String checksum
) {}
~~~

~~~java
// application/OpenedContent.java
package example.application;

import java.io.InputStream;

public record OpenedContent(
    InputStream stream, long size, String mediaType, String etag
) implements AutoCloseable {
    public OpenedContent {
        java.util.Objects.requireNonNull(stream);
        if (size < 0 || mediaType == null || mediaType.isBlank()) {
            throw new IllegalArgumentException("INVALID_OPENED_CONTENT");
        }
    }

    @Override
    public void close() throws java.io.IOException {
        stream.close();
    }
}
~~~

**Lifecycle conventions are part of the port:** `put` consumes the stream synchronously without closing the caller-owned stream; `open` returns a stream that the caller must close. Never store a stream in a singleton field, and never return a stream from an already closed transaction if the adapter needs an open session to keep reading.

Do not put `MultipartFile`, `ServletOutputStream`, Spring `Resource`, `S3Object`, or `ResponseEntity` into contracts. `InputStream` is a JDK API acceptable in a port dedicated to content transfer; if an application needs a non-blocking/reactive environment, design an appropriate contract instead of forcing `InputStream` everywhere.

## 3. Upload: validate metadata, bound actual bytes, and save metadata

Illustrative policy assumptions:

- Maximum 20 MiB per file.
- Only PDF and PNG accepted.
- Original filename is used solely as a display name; storage keys are server-generated.
- Owner comes from the authenticated principal, never from a multipart field.

Client-supplied `declaredSize` and `declaredMediaType` are **untrusted**. The use case can fail fast based on declared size, yet the adapter must still bound actual bytes read and inspect content (magic bytes/format, malware scanning, or quarantine per policy).

~~~java
// application/Asset.java
package example.application;

public record Asset(
    String id, String ownerId, String displayName,
    long size, String mediaType, String checksum
) {
    public Asset {
        if (id == null || id.isBlank()
            || ownerId == null || ownerId.isBlank()
            || size < 0 || mediaType == null || mediaType.isBlank()) {
            throw new IllegalArgumentException("INVALID_ASSET");
        }
    }
}
~~~

~~~java
// application/AssetCatalog.java
package example.application;

import java.util.Optional;

public interface AssetCatalog {
    void save(Asset asset);
    Optional<Asset> findById(String id);
}
~~~

~~~java
// application/AssetIdSource.java
package example.application;

public interface AssetIdSource {
    String nextId();
}
~~~

~~~java
// application/UploadAsset.java
package example.application;

import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;
import java.util.Objects;

public final class UploadAsset {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private final AssetContentStore contentStore;
    private final AssetCatalog catalog;
    private final AssetIdSource ids;

    public UploadAsset(
        AssetContentStore contentStore,
        AssetCatalog catalog,
        AssetIdSource ids
    ) {
        this.contentStore = Objects.requireNonNull(contentStore);
        this.catalog = Objects.requireNonNull(catalog);
        this.ids = Objects.requireNonNull(ids);
    }

    public String execute(String trustedOwnerId, UploadContent file)
            throws IOException {
        if (trustedOwnerId == null || trustedOwnerId.isBlank()) {
            throw new IllegalArgumentException("OWNER_REQUIRED");
        }
        if (file.declaredSize() < 1 || file.declaredSize() > MAX_BYTES) {
            throw new IllegalArgumentException("FILE_SIZE_NOT_ALLOWED");
        }
        String declaredType = file.declaredMediaType()
            .toLowerCase(Locale.ROOT);
        if (!declaredType.equals("application/pdf")
            && !declaredType.equals("image/png")) {
            throw new IllegalArgumentException("MEDIA_TYPE_NOT_ALLOWED");
        }

        String id = ids.nextId(); // Server-generated storage key.
        StoredContent stored;
        try (InputStream input = file.openStream()) {
            stored = contentStore.put(
                id, input, MAX_BYTES, declaredType
            );
        }
        if (stored.actualSize() < 1 || stored.actualSize() > MAX_BYTES
            || (!"application/pdf".equals(stored.detectedMediaType())
                && !"image/png".equals(stored.detectedMediaType()))) {
            try {
                contentStore.delete(id);
            } catch (IOException cleanupFailure) {
                throw new IOException(
                    "REJECTED_UPLOAD_CLEANUP_FAILED", cleanupFailure
                );
            }
            throw new IllegalArgumentException("CONTENT_NOT_ALLOWED");
        }
        // Do not trust declared size/type: use adapter-verified results.
        Asset asset = new Asset(
            id, trustedOwnerId, safeDisplayName(file.originalFilename()),
            stored.actualSize(), stored.detectedMediaType(),
            stored.checksum()
        );
        try {
            catalog.save(asset);
        } catch (RuntimeException metadataFailure) {
            // Best-effort compensation; object store and DB do not share
            // a transaction. Orphan cleanup still needs reconciliation.
            try {
                contentStore.delete(id);
            } catch (IOException cleanupFailure) {
                metadataFailure.addSuppressed(cleanupFailure);
            }
            throw metadataFailure;
        }
        return id;
    }

    private static String safeDisplayName(String name) {
        if (name == null || name.isBlank()) return "download";
        String leaf = name.replace('\\', '/');
        leaf = leaf.substring(leaf.lastIndexOf('/') + 1);
        leaf = leaf.replaceAll("[\\p{Cntrl}]", "_");
        return leaf.length() > 120 ? leaf.substring(0, 120) : leaf;
    }
}
~~~

The illustrative code injects an application-owned `AssetIdSource`; the use case never generates IDs directly or reads environment configuration. `safeDisplayName` only sanitizes the display name; **never** use client-supplied names as filesystem paths or object keys.

**Consistency note:** the catalog database and object storage rarely participate in the same transaction. If storing the object succeeds while writing metadata fails, the compensating delete may also fail. Systems need upload states (`PENDING`/`AVAILABLE`), an outbox, or an orphan reconciliation job depending on required guarantees; never claim two systems commit atomically just because of a `try/catch`.

## 4. HTTP upload adapter: multipart is only a transport detail

The Spring controller adapts `MultipartFile` into `UploadContent`. The use case has no knowledge of multipart boundaries, servlet requests, or Spring types.

~~~java
// adapter/http/AssetController.java — upload part
@PostMapping(
    value = "/assets",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
public ResponseEntity<?> upload(
        @RequestPart("file") MultipartFile file,
        Principal principal
) throws IOException {
    if (principal == null) {
        return ResponseEntity.status(401).build();
    }
    UploadContent content = new UploadContent() {
        public String originalFilename() {
            return file.getOriginalFilename();
        }
        public String declaredMediaType() {
            return file.getContentType() == null
                ? "" : file.getContentType();
        }
        public long declaredSize() {
            return file.getSize();
        }
        public InputStream openStream() throws IOException {
            return file.getInputStream();
        }
    };
    String id = uploadAsset.execute(principal.getName(), content);
    return ResponseEntity.created(URI.create("/assets/" + id)).build();
}
~~~

This fragment assumes `UploadAsset` is injected into the controller. `principal.getName()` is valid only when security configuration maps the subject to a stable owner ID; never use an `ownerId` field from the multipart body instead of `principal`.

**Limits must be configured at both layers:**

- Reverse proxies, servlet/containers, and multipart parsers must enforce appropriate request/file size limits and timeouts; if the container buffers the whole file before hitting the controller, streaming in the use case cannot undo that buffering.
- Use cases/adapters still check actual bytes read, because headers and multipart metadata can be forged.
- Client-supplied filenames, extensions, and `Content-Type` are all untrusted; verify content signatures, allowlists, and scanning/quarantine according to risk.
- Never store files directly under the web root or build paths from client strings; prevent path traversal, file overwrites, and content execution.
- Limit concurrent uploads, total quota per owner, and transfer rates to prevent RAM/disk/bandwidth exhaustion.

## 5. Download: check permissions before opening content

The download use case must verify that the asset exists and the actor is authorized to read it. Only then does it ask storage to open the stream.

~~~java
// application/DownloadAsset.java
package example.application;

import java.io.IOException;
import java.util.Objects;

public final class DownloadAsset {
    private final AssetCatalog catalog;
    private final AssetContentStore contentStore;

    public DownloadAsset(
        AssetCatalog catalog, AssetContentStore contentStore
    ) {
        this.catalog = Objects.requireNonNull(catalog);
        this.contentStore = Objects.requireNonNull(contentStore);
    }

    public DownloadFile execute(String actorId, String assetId)
            throws IOException {
        Asset asset = catalog.findById(assetId)
            .orElseThrow(() -> new AssetNotFound());
        if (!asset.ownerId().equals(actorId)) {
            // May return the same NOT_FOUND outcome to avoid disclosing existence.
            throw new AssetNotFound();
        }
        OpenedContent content = contentStore.open(assetId)
            .orElseThrow(() -> new AssetNotFound());
        return new DownloadFile(
            asset.displayName(), content.mediaType(),
            content.size(), content.etag(), content.stream()
        );
    }

    public record DownloadFile(
        String filename, String mediaType,
        long size, String etag, java.io.InputStream stream
    ) implements AutoCloseable {
        public DownloadFile {
            java.util.Objects.requireNonNull(stream);
            if (size < 0 || mediaType == null || mediaType.isBlank()) {
                throw new IllegalArgumentException("INVALID_DOWNLOAD");
            }
        }

        @Override
        public void close() throws IOException {
            stream.close();
        }
    }
}
~~~

~~~java
// application/AssetNotFound.java
package example.application;

public final class AssetNotFound extends RuntimeException {
    public AssetNotFound() {
        super("ASSET_NOT_FOUND");
    }
}
~~~

In systems with group document sharing, replace the simple owner comparison with an authorization policy/port. **Never** grant public URLs solely on the basis of knowing an asset ID.

### HTTP download streaming

~~~java
// adapter/http/AssetController.java — download part
@GetMapping("/assets/{id}/content")
public void download(
        @PathVariable String id,
        Principal principal,
        HttpServletResponse response
) throws IOException {
    if (principal == null) {
        response.setStatus(401);
        return;
    }
    try (var file = downloadAsset.execute(principal.getName(), id)) {
        response.setContentType(file.mediaType());
        response.setContentLengthLong(file.size());
        response.setHeader("ETag", file.etag());
        response.setHeader(
            "Content-Disposition",
            ContentDisposition.attachment()
                .filename(file.filename(), StandardCharsets.UTF_8)
                .build().toString()
        );
        response.setHeader("X-Content-Type-Options", "nosniff");
        file.stream().transferTo(response.getOutputStream());
    }
}
~~~

This writes sequentially to the response output stream without allocating a `byte[]` holding the entire file. `try-with-resources` closes the stream even if the client disconnects or copying throws an `IOException`. In practice, filenames must be properly encoded per `Content-Disposition` standards with strict character control; never build headers from raw untrusted strings.

Once the response has begun streaming, a mid-stream failure typically cannot be replaced by a clean JSON error response; the server must close the stream and log the correlation ID, and the client may receive truncated content. Never retry writing further into the same broken connection.

## 6. Range, resumable upload, and direct URLs are separate contracts

**HTTP Range** is useful for video, large files, or resumable downloads. When supported, the adapter parses `Range`, validates bounds, and returns `206 Partial Content`, `Content-Range`, `Accept-Ranges`, plus `ETag`/`If-Range` per HTTP semantics. The storage port can provide `openRange(id, offset, length)`; do not fake range support by reading the whole file and discarding the prefix.

**Resumable upload** requires session IDs, part numbers/offsets, per-part checksums, total size limits, expiration, and complete/abort operations. That is an explicit set of use cases and ports; a single `InputStream` does not magically create resumable upload capabilities.

For very large files, the adapter can issue a time-limited **presigned URL**:

1. The use case authenticates/authorizes the actor and creates an upload intent with size/type/quota.
2. The storage adapter issues a URL scoped to the object key, HTTP method, and expiration.
3. The client uploads directly to object storage.
4. The client calls complete; the use case verifies object existence, size, checksum, and scan status before marking it `AVAILABLE`.

A presigned URL is a temporary capability that must be tightly scoped in permissions and duration. Never log secret URLs/tokens; never mark a file downloadable merely because the client claims upload succeeded.

## 7. Testing focused on contracts

### Upload use case unit test

~~~java
@Test
void rejectsOversizeBeforeOpeningStream() {
    var store = new FakeAssetContentStore();
    var catalog = new FakeAssetCatalog();
    var useCase = new UploadAsset(store, catalog, () -> "a-1");
    var content = new TestUploadContent(
        "report.pdf", "application/pdf", 30L * 1024 * 1024
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> useCase.execute("owner-1", content)
    );
    assertEquals(0, content.openCount());
    assertEquals(0, store.putCount());
}
~~~

This test verifies declared limits and ensures the use case does not open the stream when the file already exceeds the cap. Another test must verify that the adapter rejects uploads when **actual bytes read** exceed the limit even if `declaredSize` was small.

### Minimum test matrix

| Layer | Valuable test cases |
| --- | --- |
| **Upload use case** | Declared size too large; media type outside allowlist; missing actor; metadata save fails; cleanup fails |
| **Storage adapter** | Reads full stream; counts actual bytes; checksum; detects content type; closes/keeps stream open per contract; mid-stream failure |
| **Download use case** | Not found; wrong owner never opens storage; accurate stream metadata; caller closes stream |
| **HTTP adapter** | Missing/malformed multipart; missing principal; 201/401/4xx; `Content-Type`, length, disposition, `ETag` |
| **Streaming** | Large file copied sequentially; client disconnect; storage timeout; does not buffer entire file on heap |
| **Range** | Boundary offsets/lengths; 206 and `Content-Range`; `If-Range`/`ETag`; invalid range |
| **Object storage** | Expired URL; incomplete upload; bad checksum; orphan cleanup; URL permissions stay within scope |

Adapter integration tests should use a temporary filesystem or appropriate object storage emulator/Testcontainers. HTTP tests use `MockMvc`/`WebTestClient` depending on stack; **never mock `MultipartFile`/`ServletOutputStream` in domain tests** because the domain knows nothing about those types.

## 8. Design checklist

- [ ] Choose buffered, streaming, range, or presigned upload based on size and usage.
- [ ] Contracts use only application/JDK types; never leak frameworks or storage SDKs.
- [ ] Clearly define who opens and who closes streams; whether ports consume synchronously or retain streams.
- [ ] Enforce limits on request size, declared size, **and** actual bytes; enforce quotas and concurrency.
- [ ] Verify media types by inspecting content, not merely extension/header.
- [ ] Storage keys are server-generated; filenames are sanitized metadata only.
- [ ] Check permissions before reading or issuing URLs.
- [ ] Never assume object storage and database share a transaction; implement compensation/reconciliation or upload states.
- [ ] Downloads close streams on success, error, or client disconnect.
- [ ] If supporting Range/resumable transfers, define dedicated contracts and test proper semantics.
- [ ] Maintain use case unit tests, adapter integration tests, and HTTP streaming tests.

## Takeaways

**Upload/download contracts must accurately reflect resource demands and data lifecycles.** Use `byte[]` for small bounded content; use streams for large content; use range or presigned URLs when direct access/transfers demand them. The application enforces permissions and policy, ports describe storage/read capabilities, and adapters handle specific HTTP and storage details.

Streaming is safe only when actual byte limits, content inspection, stream lifecycle management, error handling, and access control are explicitly designed. Testing at each boundary lets you swap storage or HTTP frameworks without pulling those details into use cases.
