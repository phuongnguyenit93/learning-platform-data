# Multimodal

## Validating File Size, Format, and Data Access Permissions

When sending images, PDFs, audio, or video to a multimodal model, the application must validate the data before placing it into a prompt. A file may be too large, in the wrong format, corrupted, contain malicious content, or belong to another user. Relying solely on the filename or browser-sent `Content-Type` risks sending invalid data to the provider, incurring high costs, or leaking information.

In Spring AI, a user message can contain text along with media. `Media` represents the content type and `Resource` provides the data to the model integration. These abstractions help build multimodal prompts, but they do not replace the application's file validation and authorization checks. Authenticate the request, verify actual size and format, confirm the user has read access to the object, and only then construct the `UserMessage`.

```mermaid
flowchart TD
    A[User submits media] --> B[Authenticate request and user/tenant]
    B --> C[Enforce request and file size limits]
    C --> D[Place file into quarantine]
    D --> E[Detect MIME from content]
    E --> F[Verify signature and decode safely]
    F --> G[Check dimensions/pages/duration]
    G --> H[Scan for malware and check policy]
    H --> I[Verify object access permissions]
    I --> J{All checks pass?}
    J -->|No| K[Reject and record reason]
    J -->|Yes| L[Create approved Resource]
    L --> M[UserMessage + Media]
    M --> N[ChatClient / ChatModel]
```

### 1. Why validate media before calling the model?

Input media affects request correctness, security, and cost:

- **Size:** overly large files increase memory, bandwidth, upload time, and may exceed provider limits.
- **Format:** a `.png` extension does not prove the content is PNG; client-sent MIME headers can also be spoofed.
- **Decodability:** a file may be corrupted, use an unsupported encoding, or contain structures that cause excessive resource consumption.
- **Content dimensions:** images may have huge resolutions; PDFs may have thousands of pages; audio/video may last for hours.
- **Access permissions:** a user may pass a file ID from another tenant or a URL pointing to private data.
- **Model cost:** high-resolution images, many pages, and long media can consume far more tokens or processing units than short text.

Early validation rejects invalid data before building prompts or sending billable requests. It also lets the application return specific errors to the user and log the reason on the server.

### 2. Define limits per media type

Do not use a single global limit for all file types. Policy should reflect the capabilities of the application, model, provider, storage, and user experience.

| Media type | Size check | Additional content checks |
| --- | --- | --- |
| Image | Maximum bytes | Actual MIME, width/height, total pixels, frame count if animated |
| PDF | Maximum bytes | Page count, page dimensions, encryption, extractability or renderability |
| Audio | Maximum bytes | Codec, sample rate, channel count, duration, bitrate |
| Video | Maximum bytes | Container, codec, duration, resolution, frame rate, number of frames to extract |
| Text documents | Maximum bytes | Encoding, page/section count, embedded content types, and extraction limits |

Starting design example limits might be 10 MB for images, 20 MB for PDFs, 25 MB for audio, and 50 MB for video; these are illustrative values only, not universal limits for Spring AI or every provider. Before deploying, check the API limits of the target model and test under realistic load. Even if a provider allows larger files, the application can enforce lower limits based on budget and security policy.

Limits should be enforced at multiple layers: reverse proxy/ingress, web server, framework multipart or WebFlux layer, and then the business service. Checking only in the service means the server may already have received and buffered an oversized request before rejecting it.

### 3. Upload limits at the HTTP layer

With Spring MVC, you can set multipart limits in Spring Boot configuration:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

`max-file-size` limits a single file part; `max-request-size` limits the total multipart request. These values are only examples for a simple image-receiving endpoint. If a request includes multiple files or metadata, total request size must exceed a single file limit while staying within system budget.

With WebFlux, configure memory limits and multipart/DataBuffer handling suitable for your Spring Boot version, codecs, and infrastructure. Do not apply `spring.servlet.multipart.*` properties to a WebFlux application and assume they control uploads. Also verify limits on the reverse proxy and gateway.

In the controller, perform preliminary checks before calling the service:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.multipart.MultipartFile;

@PostMapping("/images")
public ImageAnalysisReply analyze(
        @RequestPart("file") MultipartFile file,
        Authentication authentication) {

    if (file.isEmpty()) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Image file must not be empty.");
    }

    if (file.getSize() > MAX_IMAGE_BYTES) {
        throw new ResponseStatusException(
            HttpStatus.PAYLOAD_TOO_LARGE, "Image file exceeds allowed limit.");
    }

    return imageService.analyze(file, authentication);
}
```

This is only initial input validation. The service must still verify MIME type, file signature, decodability, and access permissions. Controller-level limits also do not replace request limits at the proxy or container level.

### 4. Do not trust client-supplied extensions and Content-Type

Filenames and MIME types sent by browsers are client-controlled data:

- `invoice.png` may contain HTML, an executable, or other binary data.
- The `Content-Type: image/png` header can be set arbitrarily.
- A file without an extension can still be a valid image.
- A file can contain a polyglot format interpreted differently by different parsers.

Therefore, combine multiple checks:

1. Check the filename extension against an allowlist if the product requires extensions.
2. Detect MIME type from content using a format detection library or file signature.
3. Verify magic bytes/headers matching the expected file type.
4. Attempt to parse/decode with an appropriate parser inside a resource-bounded environment.
5. Check metadata and media-type-specific limits.

Do not rely on a single check as absolute proof. Magic bytes can be spoofed; parsers can have vulnerabilities; a detected MIME type alone does not prove a file is safe. For user-uploaded content, consider malware scanning and processing in a quarantine zone before allowing use.

### 5. Use a MIME allowlist and check file signatures

Explicitly define allowed MIME types per feature. For example, an image analysis feature accepts only specific raster formats:

```java
import java.util.Set;

private static final Set<String> ALLOWED_IMAGE_TYPES = Set.of(
    "image/jpeg",
    "image/png",
    "image/webp"
);
```

Do not allow every MIME type simply because a provider can accept media. An application that only analyzes product photos has no reason to accept SVG, HTML, executables, or archives. If PDF or audio is needed, create a separate policy with its corresponding parser and limits.

You can define an abstraction for content detection:

```java
import java.io.IOException;
import java.io.InputStream;
import java.time.Duration;

public interface MediaInspector {
    DetectedMedia inspect(InputStream content) throws IOException;
}

public record DetectedMedia(
    String mimeType,
    long sizeBytes,
    long width,
    long height,
    long pageCount,
    Duration duration
) {}
```

`MediaInspector` and `DetectedMedia` are application-defined types, not Spring AI APIs. Implementations can use Apache Tika for MIME detection, specialized image/PDF/audio/video parsers for structural checks, and infrastructure-specific malware scanners. Configure timeouts, memory caps, and maximum bytes read for each inspector.

Do not read an unbounded file into a `byte[]` just to detect its MIME type. For large files, stream into a quarantine area or temporary file with a quota, verify actual bytes written while streaming, and move to the approved area only after all checks succeed.

### 6. Verify decodability and actual dimensions

An image may be only a few megabytes on disk yet decode into hundreds of millions of pixels, consuming massive memory. A small PDF can contain thousands of pages or high-resolution embedded images. Audio/video can have a long duration even at a low bitrate.

For images, verify:

- Whether the format is supported by both the application's decoder and the model.
- Whether width, height, and total pixel count are within limits.
- For animated images, how many frames exist and whether the application actually needs to process animation.
- Whether EXIF metadata contains location or personal details that should be stripped.
- Whether the file decodes cleanly without checksum errors or structural anomalies.

For PDFs:

- Maximum page count and total pages when rendered.
- Whether the file is password-protected or encrypted, and whether the application is permitted to process it.
- Whether there are forms, annotations, attachments, or embedded content that must be ignored.
- Whether a parser can extract text or pages must be rendered as images.
- Whether page dimensions and render resolution exceed limits.

For audio/video:

- Whether the codec, container, and sample rate are supported by the pipeline.
- Whether duration exceeds business or model limits.
- Whether the video requires all frames or only representative frames sampled over intervals.
- Whether transcoding to a provider-supported audio/video format is required.
- Whether transcoding is bounded by CPU, memory, and time limits.

### 7. Normalize media before sending to the provider

After validation, the application can normalize media to fit the model:

- Convert images to an appropriate JPEG or PNG format while bounding pixel dimensions.
- Rotate images according to EXIF orientation, then strip unnecessary metadata.
- Render an allowed subset of PDF pages to images or extract text according to policy.
- Convert audio to a provider-supported codec/sample rate.
- Sample video frames using a bounded sampling strategy.
- Strip unnecessary metadata, tracks, or attachments.

Normalization must preserve the meaning needed for analysis. Do not degrade quality to the point of losing critical details such as small text on invoices or serial numbers. If resizing or cropping is necessary, record transform metadata and surface limitations when it could affect results.

Never run parsers or converters on untrusted files inside the same high-privilege process without resource bounds. For complex file types, use an isolated worker/process with CPU, memory, time, and filesystem permission limits.

### 8. Verify data access permissions before creating a Resource

A file with a valid format may still not belong to the requester. When a user supplies a `fileId`, `documentId`, or URL, the application must resolve that object and check read access by user, tenant, project, or conversation.

Authorization should happen before loading content or creating a `Resource`:

1. Authenticate the caller's identity.
2. Look up file metadata by internal ID.
3. Check tenant/owner and read permission on the object.
4. Confirm the file status has passed quarantine and is approved.
5. Create a resource scoped to that exact object and usage window.
6. Include only authorized content in the prompt.

Do not assume a client has access simply because they know a UUID or filename. This is a common IDOR (Insecure Direct Object Reference) vulnerability: a user swaps an ID in the request to read someone else's file. Data queries should enforce tenant/user conditions directly in the database or storage policy rather than loading the object and checking afterward.

Example service checking permissions before retrieving a resource:

```java
public Resource loadAuthorizedMedia(String mediaId, UserPrincipal user) {
    MediaRecord record = mediaRepository
        .findReadableByIdAndTenant(mediaId, user.tenantId())
        .orElseThrow(() -> new AccessDeniedException(
            "You do not have permission to access this media."));

    if (record.status() != MediaStatus.APPROVED) {
        throw new IllegalStateException("Media has not been approved for processing.");
    }

    return mediaStorage.getResource(record.storageKey());
}
```

`MediaRecord`, `MediaRepository`, `MediaStorage`, and `UserPrincipal` are illustrative application components. The `tenantId` condition must be enforced by an authoritative query; never rely solely on a client-sent value. Client error messages can use a shared response for not-found and unauthorized cases to avoid disclosing whether a file exists.

### 9. Do not fetch arbitrary user-supplied URLs

Some APIs or providers allow referencing media by URL. If the server fetches a user-supplied URL itself, the application can become vulnerable to SSRF: an attacker tricks the server into accessing internal addresses, metadata services, or admin systems.

Prefer sourcing media from application-managed storage. If the business workflow must accept URLs:

- Allow only the `https` scheme and allowlisted hosts whenever possible.
- Block loopback, private, link-local, multicast, and reserved IP ranges.
- Inspect DNS resolution and target IP addresses; protect against DNS rebinding.
- Do not automatically follow redirects to disallowed hosts.
- Limit timeouts, redirect hops, download size, and read duration.
- Do not send internal credentials or server cookies to external URLs.
- Validate MIME type and content after downloading just like a normal upload.

Do not use `new UrlResource(userSuppliedUrl)` or a default HTTP client assuming the URL is safe. Validating the URL string before fetching is insufficient because DNS can resolve to an internal IP or change between validation and fetch time.

### 10. Creating a UserMessage with media in Spring AI

Once the file has been validated and the user is authorized to access it, you can attach the media to a `UserMessage`. The example below sends a PNG image approved by the application:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

Resource approvedImage = mediaService.loadAuthorizedImage(mediaId, currentUser);

UserMessage userMessage = new UserMessage(
    "Describe the product in the image and read the label if present.",
    List.of(new Media(MimeTypeUtils.IMAGE_PNG, approvedImage))
);

Prompt prompt = new Prompt(List.of(userMessage));
ChatResponse response = chatModel.call(prompt);
```

This example illustrates Spring AI's `Media` and `UserMessage` APIs; verify constructors and imports against your release train. `approvedImage` must be a `Resource` produced by an internal service after authorization and validation, not an arbitrary client-supplied path.

If the actual MIME type is JPEG or WebP, use the exact verified `MimeType` and confirm provider/model support. Do not declare `IMAGE_PNG` just to force a non-PNG file through. For PDF, audio, or video, check the capabilities of your provider starter and model; being able to represent a MIME type in `Media` does not mean the target model can process it.

### 11. Access permissions when using URLs or signed URLs

If a provider requires a URL instead of inline content, a signed URL can grant temporary access to the exact object. Enforce:

- The URL points only to one specific object, with read-only permissions and a short TTL.
- It grants no broad access to the bucket/container or directory.
- It never points to an object belonging to another tenant.
- The full signed URL is never written to logs, analytics, or error messages.
- It can be revoked or expires promptly after the provider finishes fetching.
- Confirmation of whether the provider can reach the URL from outside or requires uploading via a separate API.

A signed URL is a bearer token: anyone holding it within its validity window can exercise the granted permissions. Do not return the signed URL to the frontend if only the provider server needs access. If the provider holds the URL or downloads media asynchronously, the TTL must cover that workflow while staying no longer than necessary.

### 12. Model and provider limits

Spring AI standardizes how messages and media are represented, but actual capabilities differ by provider and model:

| Capability | What to verify |
| --- | --- |
| Images | Supported MIME types, images per request, size/resolution, image token calculation |
| PDF | Whether the provider accepts PDF directly or requires page-to-image/text conversion; page and size limits |
| Audio | Codec, sample rate, duration, transcription vs. audio understanding task |
| Video | Whether direct video input is supported; duration, frame rate, and frame delivery limits |
| Media URLs | Whether the provider fetches URLs directly; required URL type, permissions, and TTL |
| Multimodal streaming | What content can be streamed in chunks and what metadata is preserved |

Limits vary by model, API version, region, and account tier. Read the provider documentation for your specific model and test in the target environment. Never assume all models from the same provider share the same capabilities.

### 13. Error handling and media states

Manage the media lifecycle through explicit states, such as `UPLOADED`, `QUARANTINED`, `VALIDATING`, `APPROVED`, `REJECTED`, and `DELETED`. Only `APPROVED` media may be used in prompts.

| Error | Handling |
| --- | --- |
| Empty or oversized file | Reject upload with HTTP 400 or 413 |
| MIME not on allowlist | Reject; log detected type, do not trust client MIME |
| Signature and MIME mismatch | Move to rejected/quarantine state for investigation |
| Parser fails to decode | Reject or ask user to re-upload in a supported format |
| Excessive pixels/pages/duration | Reject or require splitting per policy |
| Malware or dangerous content | Quarantine; never create a resource for the model |
| User lacks permission | Return 403 or 404 per policy; do not load content |
| Provider does not support media | Return capability error or route to an approved pipeline |
| Provider rejects due to size/format | Map to clear error; do not retry the unchanged payload |

Do not transition a file to `APPROVED` just because the upload succeeded. Approval must occur only after all checks pass with an auditable trail.

### 14. Observability, storage, and protecting media data

Media can contain faces, addresses, invoices, identity documents, or health information. The application should establish clear policies on storage, retention, deletion, encryption, and provider usage:

- Store files in private object storage, never in public buckets.
- Encrypt in transit and at rest according to infrastructure standards.
- Separate file metadata from content; use server-generated storage keys.
- Audit who uploaded, who accessed, the purpose, and when it was processed.
- Delete temporary/quarantine files according to TTL and retention policy.
- Do not log base64 content, images, or signed URLs.
- Send only necessary media to providers and comply with organizational data policies.

Useful observability metadata includes internal media ID, detected MIME type, byte size, dimensions/pages/duration, moderation status, tenant, selected model/provider, and request outcome. Do not log sensitive data for observability; use filtered IDs and metrics.

### 15. Testing the media pipeline

Testing should cover both valid data and spoofed cases:

| Scenario | Expected result |
| --- | --- |
| Valid PNG image within limits | Approved and eligible to create `Media` |
| Executable renamed to `.png` | MIME/signature mismatch; rejected |
| Header claims `image/png` but content is JPEG | Uses actual detected MIME and evaluates against allowlist |
| File exceeds max size | Rejected before reading the entire file into memory |
| Image has excessive dimensions | Rejected or normalized in a resource-bounded worker |
| PDF has too many pages | Rejected or split according to policy |
| Corrupted file or parser timeout | Never marked `APPROVED` |
| User swaps media ID to another tenant | Authorization rejects before loading resource |
| URL points to localhost/private IP | SSRF policy blocks the request |
| Signed URL expired or wrong object | Provider cannot access; error handled without escalating permissions |
| Provider does not support MIME | Request is not sent or a clear capability error is returned |

Unit tests should mock `MediaInspector`, storage, and authorization to verify processing order. Integration tests should use a safe, size-bounded fixture set and a test model/provider. Do not send real sensitive files to providers on every test run.

### 16. Checklist before adding media to a prompt

- [ ] Request is authenticated and bound to the current user/tenant.
- [ ] Proxy, server, and framework enforce request/upload limits.
- [ ] File is non-empty and within byte limits.
- [ ] MIME is detected from content and is on the allowlist.
- [ ] Signature/header and parser confirm the valid format.
- [ ] Dimensions, pages, duration, codec, and metadata are within limits.
- [ ] File passed quarantine, malware scanning, and approval.
- [ ] User has read permission on that exact object before creating Resource.
- [ ] No arbitrary URLs are fetched or SSRF vectors exposed.
- [ ] Provider/model supports the media MIME type and size.
- [ ] Only necessary content is sent; signed URLs have narrow scope and short TTL if used.
- [ ] Logs do not contain media content, secrets, or access-granting URLs.
- [ ] Tests cover spoofed, oversized, corrupted files, and unauthorized access.

### Summary

Before sending media to Spring AI, enforce upload limits at the HTTP layer, detect MIME from content, verify signatures and decodability, check dimensions/pages/duration, and authorize read access to the exact object. Only after media is approved should you construct `Resource`, `Media`, and `UserMessage`. Spring AI provides the abstractions to send multimodal content to models; the application remains responsible for size, format, access control, storage, and data policy. Layered validation reduces provider errors, controls cost, and prevents sending erroneous or unauthorized data.
