# Result Storage, URL Expiration, and Capacity Management

After `ImageModel` generates an image, the application needs to decide where the image will be kept, who has permission to view it, how long the URL can be used, and when the data is deleted. Some providers return temporary URLs; those URLs can expire or depend on the provider's retention policy. Other providers return image data in Base64 format. Simply saving the raw provider URL to the database and reusing it days later can result in images that are no longer accessible.

A durable design typically stores image content in object storage or a dedicated media store, while storing metadata and ownership in the database. The application downloads or decodes the provider result right after generation, validates the data, stores it in an application-managed store, and then issues internal URLs or expiring signed URLs to users. At the same time, quotas, retention policies, cleanup workflows, and storage monitoring are needed to prevent unexpected cost growth.

This lesson covers the lifecycle of images generated from Spring AI, handling temporary URLs and Base64, media store design, protecting image download endpoints, capacity estimation, expiration management, and testing storage/deletion workflows.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish provider-returned URLs from application-issued URLs.
- Explain why provider URLs should not be used as long-term storage identifiers.
- Design image blob storage separated from metadata in the database.
- Download images from URLs or decode Base64 with safe limits.
- Prevent SSRF and verify content types before saving.
- Issue expiring signed URLs and enforce access controls.
- Estimate capacity, configure quotas, and define retention policies.
- Clean up expired objects, handle orphaned files, and test the media lifecycle.

## 1. Post-Generation Image Lifecycle

`ImageModel` returns an `ImageResponse`; each result in the response can contain an `Image` with a URL or Base64 data depending on the provider and response format. This data is only the raw result from the provider, not yet a media asset managed long-term by the application.

A typical lifecycle:

```mermaid
flowchart TD
    A[ImageModel generates image] --> B[ImageResponse]
    B --> C{URL or Base64?}
    C -->|URL| D[Download via safe ProviderImageFetcher]
    C -->|Base64| E[Limit and decode]
    D --> F[Validate bytes, MIME, dimensions]
    E --> F
    F --> G[Save blob to private object storage]
    G --> H[Save metadata and ownership]
    H --> I[Issue media ID or signed URL]
    I --> J[Monitor quota and retention]
    J --> K[Expired: delete object and metadata]
```

Each step has distinct responsibilities:

- The provider is responsible for generating the image and returning results according to its API.
- The backend validates and ingests the result, deciding whether to store or reject it.
- Object storage holds the image bytes.
- The database holds metadata, owner, status, and expiration.
- The media API checks permissions before serving images to the frontend.
- Background jobs enforce retention policies and clean up expired data.

Do not bundle all responsibilities into a controller or store large images directly as Base64 in a regular database column. Separating blobs and metadata makes permissions, backups, capacity, and lifecycle management much clearer.

## 2. Differences Between Provider URLs and Application URLs

### Provider-Returned URLs

Some image generation APIs return a URL pointing to an image hosted on provider infrastructure. That URL may:

- Exist only for a limited time window.
- Contain a signature or access token in the query string.
- Be restricted to a specific project, region, or request authorization.
- Have no guarantee of long-term availability.
- Be unsuitable as a public database URL or for sending directly to end users.

The exact lifespan depends on the provider, model, and endpoint. Do not assume all URLs expire after the same duration; read the documentation for your provider. Even if the lifespan is long, a provider URL remains an externally managed resource.

### Application-Issued URLs

Once the image has been stored in a private media store, the application can issue:

- A stable media ID, such as `assetId`, for the frontend to call the media API.
- An internal URL requiring login and backend authorization checks.
- A short-lived signed URL for direct access to object storage.

The application should store the object key or media ID as the permanent identifier. A signed URL is only a temporary access ticket; do not store it as the primary address in the database because it will expire.

### Distinguishing URL Types

| URL Type | Managed By | Lifecycle | Store Long-Term? |
|---|---|---|---|
| Provider result URL | Provider | Per provider policy | Do not use as primary identifier |
| Internal media URL | Application | Per asset and API lifecycle | Can store route/asset ID; still requires permission checks |
| Signed object URL | Application/object storage | Expires per signature | No; generate on demand |
| Public CDN URL | Application/CDN | Per cache config and public permissions | Only when asset is genuinely permitted to be public |

## 3. Separating Image Blobs and Metadata

A common design stores files in object storage and metadata in a database.

### Blob Storage

Object storage is well suited for large binary data and can support:

- Storing objects by unique key.
- Multipart uploads or streaming uploads.
- Lifecycle rules to transition storage tiers or delete objects.
- Encryption at rest, versioning, and access policies.
- Signed URLs for time-limited uploads/downloads.

Examples include Amazon S3, Azure Blob Storage, Google Cloud Storage, or self-hosted S3-compatible services. The exact choice depends on organizational infrastructure and policies.

### Metadata Database

The database holds information required to locate, authorize, and manage assets, such as:

| Field | Purpose |
|---|---|
| `id` | Application-generated asset identifier |
| `tenantId` / `ownerId` | Partitioning and ownership verification |
| `objectKey` | Object location in storage |
| `contentType` | Verified MIME type |
| `byteSize` | Actual byte size |
| `width`, `height` | Image dimensions read safely from header/metadata |
| `sha256` | Integrity check and duplicate detection |
| `provider`, `model` | Traceability for image generation source |
| `promptVersion` | Template/policy version if applicable |
| `createdAt`, `expiresAt` | Creation timestamp and policy-based expiration timestamp |
| `status` | Status such as `PENDING`, `READY`, `DELETE_PENDING`, `DELETED`, `FAILED` |

You do not need to store verbatim prompts if prompts may contain personal data or secrets. For traceability, prefer storing prompt version, request ID, and filtered metadata.

### Application Data Type Example

```java
public record GeneratedImageAsset(
    UUID id,
    String tenantId,
    String ownerId,
    String objectKey,
    String contentType,
    long byteSize,
    int width,
    int height,
    String sha256,
    String provider,
    String model,
    Instant createdAt,
    Instant expiresAt,
    AssetStatus status
) {}

public enum AssetStatus {
    PENDING,
    READY,
    DELETE_PENDING,
    DELETED,
    FAILED
}
```

This is an illustrative DTO for metadata; in real applications you can use a JPA entity, JDBC, or a document store. `objectKey` should be generated by the backend using a UUID or unpredictable random token, never directly using a user-supplied filename.

## 4. Saving Images from Provider URLs

When a provider returns a URL, the backend usually needs to download the image into its own store before the URL expires. Avoid letting the frontend call the provider URL directly and treating it as application-managed media.

### Safe Download Workflow

1. Extract the URL from a recognized provider response.
2. Allow only HTTPS and hosts on a provider-appropriate allowlist.
3. Reject loopback, private, link-local, multicast, reserved, and metadata service IP addresses.
4. Control DNS resolution and actual socket connections to prevent DNS rebinding.
5. Disable automatic redirects or re-validate scheme/host/IP on every redirect.
6. Set connection and read timeouts.
7. Cap downloaded bytes without trusting the remote `Content-Length`.
8. Check file signature, actual MIME type, and image decodability.
9. Save the object under a backend-generated key.
10. Never log signed URLs because query strings may contain temporary credentials.

This scenario carries SSRF (Server-Side Request Forgery) risk: the backend is fetching a URL returned by an external service. Even when the URL comes from a configured provider, egress policies and destination checks remain necessary. Never write a `WebClient.get()` helper that accepts arbitrary URLs for every source.

### Isolating the Downloader Behind a Policy Port

You can define an interface so the image generation service does not make arbitrary HTTP calls:

```java
public interface ProviderImageFetcher {
    Mono<DownloadedImage> fetch(URI providerUri, long maxBytes);
}

public record DownloadedImage(
    byte[] bytes,
    String declaredContentType
) {}
```

The `ProviderImageFetcher` implementation is responsible for host allowlisting, IP checks, redirects, timeouts, and byte limits. This example interface is not a complete downloader; it must not be implemented by fetching arbitrary URLs while skipping the checks above.

For large files, use streaming downloads to a temporary file or storage multipart upload instead of holding the entire byte array in RAM. Byte limits must be enforced while reading the stream, even if the server omits or falsifies `Content-Length`.

## 5. Saving Images from Base64

If the provider returns Base64, the backend can decode it into bytes and save it to object storage. Cap string length before decoding to avoid allocating an excessively large array.

```java
public byte[] decodeImage(String encoded, int maxBytes) {
    if (encoded == null || encoded.isBlank()) {
        throw new InvalidImageDataException("Image data is empty");
    }

    long maxEncodedChars = 4L * ((maxBytes + 2L) / 3L);
    if (encoded.length() > maxEncodedChars) {
        throw new ImageTooLargeException();
    }

    byte[] bytes;
    try {
        bytes = Base64.getDecoder().decode(encoded);
    } catch (IllegalArgumentException ex) {
        throw new InvalidImageDataException("Invalid Base64 image data", ex);
    }

    if (bytes.length == 0 || bytes.length > maxBytes) {
        throw new ImageTooLargeException();
    }
    return bytes;
}
```

This code uses Java's standard Base64 decoder; if a provider uses URL-safe Base64 or a data URI format, handle the provider's exact contract before decoding. Post-decode size limits remain essential since string length checks are only an initial allocation guard.

### Verifying Image Format

Do not trust externally provided `Content-Type`, filenames, or extensions. Check magic bytes/file signatures, confirm an allowed format, and read image metadata using an appropriate library. Bound width, height, and total pixel count to mitigate decompression bombs where a small compressed image expands into massive data.

If processing untrusted images, consider decoding inside workers with CPU/RAM limits and keep image processing libraries regularly updated. Reject unsupported formats instead of attempting arbitrary handling.

## 6. Consistently Storing Objects and Metadata

Object storage and databases typically do not participate in the same transaction. Therefore, the application must handle cases where one operation succeeds and the other fails.

A possible workflow:

1. Create an asset ID and metadata with `PENDING` status.
2. Write the blob to object storage using a unique key.
3. Verify the object was written and obtain actual size/hash.
4. Update metadata to `READY`.
5. Only expose the asset to users after `READY` status is confirmed.

If the database write fails after the object has been stored, the object can become an orphaned file. You can perform compensating deletion immediately on the error path and run a scheduled job to find objects without metadata. If the object upload fails, transition the asset to `FAILED` or remove the `PENDING` record per policy.

Do not assume database transactions can roll back object storage. For complex workflows or multi-service architectures, use an outbox/job state and compensating actions to ensure eventual consistency.

### Asset Deletion Also Spans Both Systems

A safe approach is to mark `DELETE_PENDING`, delete the object, and then update metadata to `DELETED`. If object deletion fails, retain the state for worker retries. If the object is already gone while metadata remains, a reconciliation job can flag an error or complete metadata deletion per policy.

## 7. Expired URLs and Signed URLs

### Provider URL Expiration

If the application needs to keep an image longer than the provider URL's lifespan, download and save the image into application-managed storage immediately after receiving the response. Do not wait until a user opens the image to fetch from the original URL; by then the URL may have expired.

If the provider URL expires before the backend downloads it, you may need to regenerate the image or ask the provider to reissue a URL if supported by the API. Regeneration can incur charges and produce a different image; do not assume a new result will be byte-identical to the old one.

### Signed URLs for Object Storage

With a private bucket, the backend can generate a short-lived signed URL after verifying the user has access to the asset. A signed URL is typically a bearer capability: anyone with the URL can access it within the signed timeframe and scope. Therefore:

- Choose a short TTL matching actual need; do not set it overly long.
- Do not write full URLs into logs or analytics.
- Do not store signed URLs in the database as primary asset addresses.
- Sign only the exact object key and HTTP method needed.
- Never let users pick buckets or object keys themselves.
- Set appropriate `Content-Disposition` and `Content-Type` when signing download URLs.

If immediate revocation is required, an internal backend URL may be more suitable than a signed URL, since an issued signed URL generally remains usable until expiration or storage-level invalidation.

### Internal Backend URLs

An endpoint such as `GET /api/media/{assetId}` can authenticate the user, verify tenant/owner permissions, and stream the object to the client. This allows per-download authorization checks, though the backend bears the bandwidth and serving load. You can combine this with a CDN or signed URLs after the authorization step.

## 8. Managing Capacity and Quotas

### Estimating Storage Capacity

Storage growth can be estimated from image count, average size, and retention duration:

\[
S_{GB} \approx \frac{N_{day} \times B_{MB} \times R_{days}}{1000}
\]

Where:

- `N_day`: number of images stored per day.
- `B_MB`: average size per image in decimal MB.
- `R_days`: number of retention days.
- `S_GB`: approximate capacity in decimal GB.

For example, a system storing 2,000 images per day, averaging 1.5 MB each, retained for 60 days:

\[
S_{GB} \approx \frac{2,000 \times 1.5 \times 60}{1000} = 180\ GB
\]

This is estimated blob capacity, excluding metadata, object versioning, replicas, backups, temporary files, and storage overhead. Use consistent units when comparing against cloud bills (decimal GB vs. binary GiB).

### Accounting for Bandwidth and Requests

Storage is not the only cost. Monitor:

- Stored volume and daily growth rate.
- PUT/GET/LIST counts and other storage requests.
- Download bandwidth and egress fees.
- Backup capacity, old versions, and cross-region replicas.
- Provider image generation costs.
- Temporary objects and orphaned files.

Frequently viewed images can generate significant egress fees even when stored volume does not grow.

### Quotas by User or Tenant

Multiple types of limits can be enforced:

- Number of images generated per day/month.
- Total stored bytes.
- Maximum images per task or album.
- Concurrent generation count.
- Image retention duration by service tier.

Implement both hard quotas and near-threshold alerts. When multiple requests arrive concurrently, quota checks and capacity accounting must be atomic or use a reservation mechanism to prevent two requests from exceeding the limit together.

For instance, before calling the provider, the application can reserve one generation unit and cap maximum image count. After receiving the output, update the quota based on actual bytes. If generation fails, release the reservation. Avoid checking quotas only after generating and storing images, as costs have already been incurred by then.

## 9. Retention Policies and Cleaning Up Expired Data

A retention policy defines how long assets are kept, when state transitions occur, and when physical deletion happens. Policies may vary by image type, tenant, service plan, or legal requirements.

A simple lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> READY: Blob and metadata saved
    PENDING --> FAILED: Generation or storage failed
    READY --> DELETE_PENDING: Expired or owner requested deletion
    DELETE_PENDING --> DELETED: Object and metadata processed
    DELETE_PENDING --> DELETE_PENDING: Deletion failed, awaiting retry
    FAILED --> DELETED: Temporary data cleaned up
    DELETED --> [*]
```

### Determining Expiration

`expiresAt` should be calculated from a clearly named policy, for example:

- Temporary preview images: retained for a few hours or days.
- User library images: retained until deleted by the user or plan expiration.
- Internal task images: retained for the required operational period and organizational retention schedule.

Do not apply the same TTL to every asset type when product requirements differ. Distinguish access URL expiration from object storage retention: a signed URL can expire in minutes while the image is retained for months.

### Scheduled Cleanup Jobs

A scheduled worker can:

1. Query `READY` assets whose `expiresAt` has passed.
2. Safely transition status to `DELETE_PENDING` when multiple workers run concurrently.
3. Delete the object from storage.
4. Update metadata to `DELETED` or purge metadata per policy.
5. Retry failed `DELETE_PENDING` records.
6. Reconcile objects without metadata and metadata pointing to non-existent objects.

Object storage lifecycle rules can serve as an additional cleanup layer, provided rules never accidentally delete active assets. If object storage deletes objects automatically by prefix/age, the database must stay synchronized or have a reconciliation job.

### User-Requested Deletion

When a user deletes an image, the backend must verify ownership or tenant permissions, mark the deletion status, and perform object deletion. If CDN caching exists, invalidate it or wait out the appropriate TTL. With versioning/backups, understand version deletion policies and backup retention; deleting the current object does not necessarily erase all copies immediately.

## 10. Media Store Security

Generated images may contain internal data, personal likenesses, or private content. Baseline measures:

- Use private buckets/containers by default.
- Grant service account permissions following least privilege.
- Enable encryption at rest and TLS in transit.
- Verify tenant/owner on every read, download, and delete API.
- Use random object keys without emails or identifying information.
- Enforce limits on file type, byte size, width, height, and pixel count.
- Never trust external MIME types, extensions, or URLs.
- Log audit events for sensitive read/delete operations while avoiding logging signed URLs.
- Maintain retention policies and workflows for data deletion requests.

Signed URLs should be treated like temporary secrets. If a URL leaks via logs, referrers, or analytics, anyone can use it until it expires. For web pages, consider an appropriate `Referrer-Policy` and avoid placing signed URLs where they could be inadvertently shared.

## 11. Testing the Storage Lifecycle

### Unit Tests for URL and Base64 Handling

Verify:

- Provider returns a valid URL and the fetcher downloads the image.
- Non-allowlisted URLs are rejected.
- Redirects to other hosts or private addresses are blocked.
- Timeouts, oversized responses, and missing `Content-Length` are handled.
- Malformed Base64, overly long strings, or decoded files exceeding limits are rejected.
- Declared MIME types mismatching file signatures are rejected.

### Unit Tests for Metadata and Permissions

- Object keys are backend-generated, not arbitrary filenames.
- Metadata records accurate tenant, owner, byte size, hash, and expiration.
- Users from other tenants cannot read or delete the asset.
- Signed URLs are issued only after authorization checks.
- Issued URLs are not saved as permanent identifiers.

### Storage Integration Tests

Using a storage emulator or test bucket, verify upload, download, delete, signed URL, and lifecycle behavior. Test the case where upload succeeds but database update fails; verify that compensation or orphan cleanup resolves it.

### Testing Retention and Quotas

- Expired assets transition to `DELETE_PENDING`.
- Workers retry when storage is temporarily unavailable.
- Concurrent workers do not double-delete or corrupt state.
- Quotas are not exceeded under concurrent requests.
- Deleting an asset updates used capacity accurately.
- Versioning/backups and CDN caches adhere to chosen policies.

## 12. Observing and Alerting on Capacity

Monitor metrics with bounded label cardinality:

- Total stored bytes and object count.
- Average, p95, and p99 image bytes.
- Daily/weekly storage growth rate.
- Counts of `PENDING`, `DELETE_PENDING`, and `FAILED` assets.
- Counts of orphaned objects and metadata missing objects.
- Provider URL fetch failure rate or expired URL rate.
- Upload/download/delete error rates.
- Capacity per tenant or service tier on permissioned dashboards.
- Signed URLs issued and configured TTLs.

Set alerts when storage nears quota, growth spikes abnormally, deletion backlog grows, or orphaned objects persist too long. Do not use user IDs, object keys, or asset IDs as high-cardinality metric labels; use controlled logs/traces for specific identifiers.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only the provider URL | Image may disappear when URL expires | Download and save blob in application-managed store |
| Saving signed URLs in the database | Links expire and stop working | Store object key/asset ID; sign new URL on access |
| Leaving buckets public by default | Private images exposed unintentionally | Private buckets and authorize before issuing URLs |
| Fetching URLs without validation | SSRF or internal network access | Allowlist, IP policy, redirect validation, timeout, and byte limit |
| Trusting Content-Type/filename | Saving wrong format or malicious files | Verify file signatures and decode safely |
| Decoding Base64 without bounds | Exhausted RAM | Bound encoded length and decoded bytes |
| Deleting only metadata | Blobs still consume storage | Delete objects and reconcile both systems |
| Deleting only objects | Database retains broken records | Deletion states, retries, and reconciliation |
| Having no retention policy | Unbounded storage growth | Per-asset-type TTL and lifecycle worker |
| Non-atomic quota checks | Concurrent requests exceed quota | Reservation/transaction or atomic counters |

## 14. Implementation Workflow for Storing Generated Images

When integrating `ImageModel` into a product, follow this sequence:

1. Determine whether images are kept temporarily or long-term and who has access.
2. Select object storage and design the metadata database.
3. Read `ImageResponse`, identifying URL or Base64 for each result.
4. For URLs, use a fetcher with allowlisting, IP/redirect controls, timeouts, and byte limits.
5. For Base64, bound string length before decoding and verify image format.
6. Validate dimensions, pixel count, MIME type, and content per policy.
7. Save blobs using backend-generated object keys; update metadata to `READY`.
8. Issue media IDs, internal URLs, or short-lived signed URLs after authorization.
9. Apply quotas, retention, deletion retries, and orphan file reconciliation.
10. Monitor capacity, bandwidth, errors, and cost; test upload, download, delete, and expiration.

## Conclusion

Images generated by Spring AI require a clear storage lifecycle. Provider URLs can be temporary; object storage signed URLs also expire. Applications should store blobs in a media store they manage, save object keys and metadata in the database, and issue new access URLs after checking permissions.

To control safety and cost, bound URL/Base64 ingestion, prevent SSRF, verify image formats, enforce quotas and retention policies, handle storage and database saves/deletions consistently, and monitor capacity alongside orphaned files. Separating image content, metadata, and access control allows the system to retain images long-term without depending on provider URL lifespans.
