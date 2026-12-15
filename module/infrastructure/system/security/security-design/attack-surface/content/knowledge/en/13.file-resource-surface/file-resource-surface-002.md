# File download

## Learning objectives

After this lesson, you will be able to:

- Identify endpoints, business flows, and infrastructure components that provide file downloads.
- Map from the requester's identity to the resource, storage key, file stream, and browser.
- Design authorization by user, tenant, object, and download action.
- Distinguish between file ID, filename, filesystem path, object key, and signed URL.
- Configure HTTP responses, MIME types, `Content-Disposition`, caching, and range requests appropriately.
- Recognize risks of IDOR, path traversal, sensitive file exposure, active content, cache leakage, and resource abuse.
- Manage temporary access, revocation, auditing, and file lifecycle.
- Test file download functionality within approved scope and record security evidence.

## 1. What is file download?

**File download** is functionality that allows users or systems to retrieve the contents of a file from an application, API, server, or object storage. Files may be documents, images, videos, reports, exports, backups, logs, installation packages, or attachments.

A typical download flow includes:

1. A user selects a resource or opens a download link.
2. The client sends a request to the application or storage endpoint.
3. The system authenticates identity and checks access permissions.
4. The backend looks up metadata and storage location.
5. The storage service opens the file or creates a data stream.
6. The HTTP layer returns the body along with response headers.
7. The browser or application receives, saves, or displays the file.

File download is part of the output and file-resource attack surface. A single misconfigured permission check or response header can cause the system to leak data, deliver dangerous active content, or suffer resource overload.

A securely stored file does not mean the download path is also secure. Every download must verify identity, permissions, resource scope, and how content is delivered to the client.

## 2. Attack surface of download functionality

Entry points may exist at:

- Download links in web or mobile apps.
- Download APIs by file ID or document ID.
- Report export endpoints.
- File sharing URLs.
- Signed URLs issued by object storage or CDN.
- Download links in emails or notifications.
- Batch download or archive creation features.
- Preview or thumbnail endpoints.
- Internal APIs serving service-to-service traffic.
- Background tasks generating files and serving results.

Participating components may include identity providers, API gateways, authorization services, metadata databases, object storage, CDNs, reverse proxies, antivirus scanners, export workers, and browsers.

~~~mermaid
flowchart TD
    A[User / Client] --> B[Download endpoint]
    B --> C[Authentication]
    C --> D[Authorization: user, tenant, file]
    D --> E[File metadata lookup]
    E --> F[Storage adapter]
    F --> G[(Private object storage)]
    G --> H[File stream]
    H --> I[HTTP response headers]
    I --> J[Browser / client]
    B --> K[Audit event]
    F --> L[CDN or signed URL, if approved]
~~~

The diagram depicts a reference architecture. Real systems may let a CDN or object storage serve directly after the backend grants temporary access. In that case, both the URL issuance step and the storage URL verification step must be controlled.

### 2.1. Mapping questions

- Who can request a file download?
- Which user, tenant, project, or group does the file belong to?
- Are permissions checked at the endpoint, storage, or both?
- Does the client send a file ID, filename, or path?
- Is the file retrieved from local filesystem, object storage, or CDN?
- Can the file be shared via long-lived URLs?
- Is the response downloaded by the browser or rendered inline?
- Can caches, proxies, and logs store the URL or content?
- Can the file be revoked, deleted, or modified while the link remains valid?
- Can downloads be audited by downloader, timestamp, and resource?

## 3. Distinguishing file identifiers, filenames, and storage locations

These values serve different purposes and should not be used interchangeably.

| Value | Meaning | Safe Usage |
|---|---|---|
| File ID / document ID | Logical identifier of the resource | Client sends ID; server looks up and checks permissions |
| Filename | Display name for the user | Use validated metadata; encode when placing into headers or UI |
| Filesystem path | Path within the filesystem | Managed exclusively by server with containment checks |
| Object key | Key locating the object in storage | Stored in server-side metadata; never treated as access permission |
| Signed URL | URL carrying temporary access rights | Treat as a bearer capability; strictly scope and protect |
| Storage bucket/container | Physical or logical storage area | Access granted only to necessary services and principals |

### 3.1. Clients should send logical identifiers

APIs should accept a document ID or attachment ID. The backend looks up metadata, verifies permissions, and then retrieves the server-managed storage key.

Do not allow clients to specify an arbitrary filesystem path or object key and open it directly. Knowing a filename or object key does not prove the caller is authorized to download the file.

### 3.2. Filename is display metadata only

Original filenames can contain control characters, path separators, or misleading characters. Do not use client-sent filenames to construct storage paths or concatenate directly into HTTP headers.

If the original name must be kept, store it separately as metadata, apply character policies, and encode it appropriately for each display context.

### 3.3. Storage keys are not authorization

Hard-to-guess object keys may reduce enumeration, but they do not replace permission checks. Backend and storage policies must restrict principals, buckets, prefixes, methods, and objects appropriately.

## 4. Authentication and authorization for downloads

### 4.1. Authenticating callers

Endpoints must identify users or services using sessions, access tokens, mutual TLS, or system-approved mechanisms.

Do not trust self-declared user IDs, tenant IDs, or roles in query parameters or request bodies. These values must come from authenticated identity or be verified against trusted data sources.

### 4.2. Resource-level permission checks

Being logged in or able to call an API does not mean a user can download every file. The backend must verify:

- Does the file exist and is it in a downloadable state?
- Which user, tenant, project, or conversation does the file belong to?
- Does the caller have the required role or relationship to the resource?
- Is the download action permitted in the current state?
- Is the file quarantined, locked, revoked, or pending approval?

### 4.3. Checking permissions on every download

Do not check permissions only when creating a link or when the file is uploaded. Permissions can change afterward: a user is removed from a project, a tenant is suspended, a document is revoked, or sharing is canceled.

If direct URLs or signed URLs are used, explicitly define whether permissions are evaluated at link issuance time or on every access. This is an architectural decision that affects revocation capability.

### 4.4. Tenant isolation

File lookups by ID must always be scoped to the appropriate tenant or principal. Do not query solely by file ID if IDs can be guessed, leaked in logs, or appear in other documents.

### 4.5. Field- and version-level permissions

A user may be permitted to download a published PDF but not a draft, internal copy, or administrative attachment. Authorization must consider file type, state, version, and business purpose.

## 5. IDOR and unauthorized file access

**Insecure Direct Object Reference (IDOR)** occurs when an application uses a client-provided resource identifier without verifying whether the caller is authorized to access that object.

For example, an API like:

~~~http
GET /v1/documents/doc-8472/download
Authorization: Bearer [redacted]
~~~

Replacing the document ID with another ID must not allow a user to access someone else's file. The backend must check permissions on the retrieved document, not just verify that the token is valid.

Measures:

- Verify ownership, tenant, and sharing relationships.
- Enforce policies across all download, preview, and export endpoints.
- Do not rely on unguessable IDs as authorization.
- Check permissions before returning sensitive metadata or file content.
- Use two-user and two-tenant tests to verify data isolation.
- Consider error responses that do not disclose whether another tenant's file exists.

Do not assume UUIDs or random IDs eliminate IDOR. Unpredictable IDs only reduce guessing; permissions must still be checked.

## 6. File visibility and resource states

Not every file in storage is permitted for download.

A file may be in states such as:

- `Uploading`: file write not yet complete.
- `Quarantined`: isolated or awaiting scan.
- `Pending review`: awaiting approval.
- `Active`: access permitted per policy.
- `Restricted`: downloadable only by certain roles.
- `Revoked`: sharing or publication permissions revoked.
- `Deleted`: logically deleted or pending physical deletion.
- `Expired`: retention period or access permission expired.

The backend must verify state before opening the file. Do not let download endpoints bypass moderation, scanning, or approval workflows.

### 6.1. Unverified files

Do not serve incomplete uploads or files that have not passed required inspection processes if policy mandates isolation. Files can be stored in a separate private bucket or zone and moved to the serving zone only after verification.

### 6.2. Revoked files

If a document is revoked, old URLs or caches must not continue serving content contrary to the new decision. Design capabilities to invalidate permissions, purge caches, or use appropriately short-lived URLs.

## 7. HTTP response headers for file downloads

Response headers dictate how browsers or clients handle content. Headers must be built from trusted metadata and match the file type.

Example download response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
Content-Length: 48210
~~~

This is an illustrative example. Actual values depend on data classification, file type, cache policy, and framework.

### 7.1. Content-Type

`Content-Type` must reflect the actual content type based on trusted metadata or inspection results. Do not rely solely on filename extensions or `Content-Type` sent by the client during upload.

Examples:

- `application/pdf` for PDF.
- `image/png` for PNG.
- `text/csv` for CSV.
- `application/octet-stream` for generic downloadable content when unknown or when browser rendering is undesirable.

Do not use an arbitrary MIME type to disguise content. If a file is untrusted, clearly decide to force download, preview in an isolated environment, or reject.

### 7.2. Content-Disposition

`attachment` typically instructs the browser to download the file rather than display it inline. `inline` may prompt the browser to render the content if the format is supported.

The header may include `filename` and `filename*` to support Unicode names per standards. Use framework libraries to build compliant headers; never concatenate untrusted filenames directly into headers.

### 7.3. X-Content-Type-Options

`X-Content-Type-Options: nosniff` helps reduce browser MIME-type sniffing in supported contexts. It does not replace accurate MIME types, `Content-Disposition`, or active content isolation.

### 7.4. Content-Length

If the exact file size is known, `Content-Length` helps clients show progress and verify transfer. Never calculate or declare an incorrect size. For dynamic streams, frameworks may omit this header or use an appropriate transfer mechanism.

### 7.5. Other headers

Depending on architecture, you may need:

- `Cache-Control` to define caching policy.
- `ETag` or `Last-Modified` for conditional requests.
- `Accept-Ranges` when supporting partial downloads.
- `Content-Range` in `206` responses.
- `Vary` when responses vary by request headers or origin.
- `Content-Security-Policy` for browser-rendered content, where appropriate.

## 8. Inline preview vs. attachment download

### 8.1. Behavioral differences

`Content-Disposition: inline` allows the browser to attempt displaying the content. `Content-Disposition: attachment` instructs the browser to download the content. Exact behavior also depends on MIME type, browser, settings, and device policies.

Do not treat `attachment` as the sole security boundary. A downloaded file can still be opened afterward, previewed by the OS, or passed to another application.

### 8.2. Active content

HTML, SVG, XML with stylesheets, PDFs with interactive features, and certain other formats can carry interpretable content. If rendered directly on the application's origin, untrusted content can interact with the browser in a context holding privileges tied to that origin.

Measures:

- Prefer download for content that does not require previewing.
- Use a separate origin for user-uploaded files or untrusted content.
- Do not share the main application's session cookies with the file-serving origin.
- If preview is required, use appropriate sandboxing and browser policies.
- Do not allow untrusted files to load scripts, stylesheets, or unnecessary external resources.
- Test across actual supported browsers and file types.

### 8.3. Preview service

If the application generates thumbnails or previews, the service must run with least privilege, resource limits, updated parsers, and isolated temporary storage. Do not grant preview workers access to the full filesystem or unnecessary secrets.

## 9. Filenames and header injection

Filenames may contain quotes, delimiters, newline characters, or confusing Unicode characters. Concatenating a filename directly into `Content-Disposition` or other headers can produce invalid headers or header injection.

Principles:

- Retrieve filenames from validated server-side metadata.
- Use framework/library APIs to construct `Content-Disposition`.
- Support `filename*` per standard when Unicode is needed.
- Strip or sanitize control characters per policy.
- Never use filenames as storage paths.
- Set a safe fallback name when a filename is invalid.
- Encode filenames separately for HTML, URLs, and HTTP headers.

Do not roll your own header-escaping function by replacing a few characters. Use standard libraries and test with Unicode names, quotes, dots, and boundary characters.

## 10. Caching, CDNs, and file exposure risks

File downloads can be cached in browsers, reverse proxies, CDNs, or object storage gateways. If cache keys and policies are misconfigured, private content may be served to other users.

### 10.1. Cache-Control by data classification

For private files or those containing sensitive data, consider:

~~~http
Cache-Control: private, no-store
~~~

`no-store` prevents caches from storing the response under corresponding HTTP rules. `private` restricts caching to the client's private cache. Actual policy should be based on data requirements and caching systems.

For public files, long-term caching can be used if the URL is bound to an immutable version and contains no personal data.

### 10.2. Shared caches

Do not let a CDN cache responses under a shared URL when content depends on the user or cookie without distinguishing the cache key. If a CDN must serve private files, use edge authentication or signed URLs/cookies with clearly designed policies.

### 10.3. Purging and revocation

When a file is revoked or deleted, account for caches, replicas, previews, thumbnails, and issued URLs. Deleting the original object does not guarantee cached copies vanish immediately.

### 10.4. ETag and conditional requests

`ETag` helps identify content versions and reduce transfers. However, the server must still check permissions before returning `304 Not Modified`. Do not allow conditional requests to become an authorization bypass path.

## 11. Signed URLs and share links

A signed URL is a URL containing a signature or temporary authentication material granting access to a resource. It is a bearer capability: anyone possessing the URL and meeting its conditions can exercise the granted permissions.

### 11.1. When to use them?

Signed URLs are useful when:

- Large files need to be downloaded directly from object storage.
- The backend wants to avoid proxying all file bytes.
- A file needs to be shared for a limited duration.
- A CDN needs to verify permissions at the edge.
- A client or partner needs to download a file under a specific permission.

### 11.2. Restricting permissions

Signed URLs should restrict:

- A single object or narrow scope.
- Only the required HTTP method.
- Short validity duration aligned with need.
- Content type or response disposition when constraints are supported by the platform.
- Size or other conditions if business logic requires.
- Usage count if supported by the platform and practically required.

Never issue a URL with permission to read an entire bucket or multiple files when the client only needs one file.

### 11.3. Protecting URLs

Signed URLs can leak in browser history, proxy logs, analytics, emails, chats, tickets, or `Referer` headers depending on usage. Therefore:

- Do not log full URLs.
- Avoid placing URLs on pages with unnecessary third-party resources.
- Restrict lifetime and permissions.
- Use HTTPS.
- Do not use URLs as a substitute for long-term identity management.
- Implement appropriate re-issuance and revocation mechanisms.

### 11.4. Revoking signed URLs

Many signed URLs cannot be individually revoked before expiration if the signing mechanism is stateless. When rapid revocation is needed, use short lifetimes, scoped key/policy rotation, object deletion or locking, or route verification through a stateful gateway.

Consider the impact of rotating signing keys, as it can invalidate many active URLs.

## 12. Proxying downloads through backend vs. direct storage download

| Model | How It Works | Controls Needed |
|---|---|---|
| Backend proxy | Backend checks permissions and streams file to client | Memory, bandwidth, timeouts, and storage permissions |
| Direct object storage | Backend issues temporary URL; client downloads from storage | Signed URL, expiry, method, object scope, and logs |
| CDN edge authorization | CDN verifies token/cookie then serves file | Cache key, edge policy, purge, and permissions |
| Public static file | Public file via stable URL | Public classification, integrity, and versioning |

### 12.1. Backend proxy

The advantage is that the backend can check permissions on every download and control the response. Stream data rather than loading entire large files into memory. Design timeouts, cancellation, and client disconnect handling.

### 12.2. Direct storage

The backend verifies permissions before signing the URL. Storage policies must allow only the necessary object and action. URLs must expire appropriately and must not leak via logs or other pages.

### 12.3. CDN

A CDN can offload traffic and improve performance, but ensure the edge does not mistakenly serve private files. Test cache hits/misses, origin authorization, signed cookies/URLs, and purging.

## 13. Range requests and partial downloads

HTTP `Range` allows clients to request a portion of a file. Browsers or download managers may use it to resume downloads or fetch a byte range.

Example:

~~~http
GET /v1/documents/doc-8472/download HTTP/1.1
Range: bytes=0-1023
~~~

The server may return:

~~~http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-1023/48210
Content-Length: 1024
~~~

### 13.1. Authorization remains unchanged

Every range request must still enforce appropriate permissions. Do not allow clients to retrieve parts of a file if they lack permission to download the entire resource per policy.

### 13.2. Range validation

Handle invalid, out-of-bounds, overlapping, or excessive ranges according to standards and framework capabilities. You may reject multi-range requests if support is unnecessary.

### 13.3. Resource exhaustion

Complex or repeated range requests can increase CPU, I/O, and connection load. Set limits on range count, response size, rate, and processing time.

### 13.4. Resume and file changes

If a file changes between download attempts, a client might assemble parts from different versions. Use `ETag` or an appropriate validator to identify the version and handle `If-Range` with proper semantics.

## 14. Large files, streaming, and error handling

### 14.1. Stream instead of loading entire files

For large files, the backend should stream from storage to the response rather than reading the entire file into memory. This reduces memory pressure but still requires limits on concurrent streams and bandwidth.

### 14.2. Timeouts and cancellation

Configure appropriate timeouts, handle client disconnects, and cancel storage operations when no longer needed. Avoid letting disconnected requests cause the backend to keep reading files indefinitely.

### 14.3. Size and state verification

Verify the file exists, its state allows downloading, and its size complies with policy. If generated dynamically, control generation time, size, and cleanup.

### 14.4. Consistent error handling

Do not send part of a file and then switch the response to an HTML error page in the same stream. When an error occurs before the response starts, return consistent error codes and formats. Once streaming has begun, close the connection safely and log the error internally.

### 14.5. Temporary files

If temporary files must be created, use server-generated names, dedicated directories, least privilege, and controlled cleanup. Do not place temporary files in public directories before completion and verification.

## 15. Protecting file exports and batch downloads

Exports typically aggregate data from multiple records and may produce CSV, XLSX, PDF, XML, or ZIP files.

Controls needed:

- Permissions on every individual record included in the export.
- Server-side tenant scope and filtering.
- Permissions to create the export and download the result.
- Size, duration, and record count limits.
- Temporary files and retention periods.
- Intended recipients and download links.
- Sensitive content within reports.
- Audit records of who created, who downloaded, and what data scope was included.

### 15.1. CSV and spreadsheet formulas

CSV or spreadsheet exports may contain content starting with characters interpreted by spreadsheet software as formulas. If user-controlled data is exported, apply formula injection handling rules appropriate to the viewing tools and business requirements.

Do not rely solely on `.csv` or `.xlsx` extensions to conclude a file is safe.

### 15.2. Archive exports

ZIPs containing multiple files must verify permissions on each file before packaging. Entry names must be safely constructed; never use arbitrary client-sent paths. Limit file count, total size, and archive creation time.

### 15.3. Asynchronous exports

Export jobs must be bound to an authenticated user/service identity. When a job completes, check download permissions when the user retrieves the result or explicitly enforce permission policy from creation time. Never let a guessable job ID act as access permission for the file.

## 16. Browsers, origins, and untrusted file content

### 16.1. Same-origin risk

If untrusted HTML or SVG files are served from the same origin as the application, the browser can process the content in a context with access privileges tied to that origin.

### 16.2. Isolating file-serving origins

Use a separate domain or subdomain for user-uploaded content. Do not share main application session cookies with this origin. Configure DNS, TLS, cookie domains, and CORS to preserve the boundary.

### 16.3. Sandboxing and CSP

If previewing HTML or active content is required, use sandboxed iframes and an appropriate Content Security Policy. Grant only required permissions; avoid letting untrusted content access top-level navigation, scripts, or unnecessary external resources.

### 16.4. Downloading does not eliminate all risks

Downloaded files can still be opened by browsers, Office, PDF readers, or other applications. Users need clarity on source and file type; the system must ensure content is verified per policy before delivery.

## 17. CORS, CSRF, and download links

### 17.1. CORS

CORS controls whether JavaScript from another origin can read a response. CORS does not replace authorization and does not prevent all ways a user can load a URL directly.

If an endpoint uses cross-origin cookie credentials, allow only specific origins and configure credentials strictly per policy.

### 17.2. CSRF

If a download endpoint relies on session cookies, requests may be sent automatically in certain browser contexts. Impacts can include data leakage through integration flows or exposing information via responses observable by an attacker under specific conditions.

Evaluate CSRF based on endpoint authentication, `SameSite` cookies, CORS, request type, and response readability. Apply CSRF protection for state-changing actions; for sensitive downloads, enforce appropriate origin checks and session policies.

### 17.3. Links in emails and notifications

Do not embed broadly privileged or long-lived signed URLs in easily forwarded content. Avoid token-bearing links in places that get logged or collected by analytics. If emails require links, use an authenticated flow and appropriately time-limited permissions.

## 18. Malware scanning, quarantine, and content control

Files may be stored from uploads, imports, or external systems before being downloaded.

Controls may include:

- Quarantine prior to release.
- Malware scanning by file type and risk.
- Verifying actual format.
- Keeping engines and signatures updated.
- Limiting large files or unsupported formats.
- Checking scan results and scan timestamps.
- Isolating files when scans fail or are indeterminate.
- Incident workflow for files detected as malicious.

Do not treat antivirus as an absolute guarantee. Files may contain undetected threats or exploit preview application parsers. Combine sandboxing, least privilege, library updates, and processing limits.

## 19. Logging, auditing, and anomaly detection

A download is a data access event. Audits must provide enough information to answer who downloaded what, when, from where, and with what result.

### 19.1. Metadata to log

- Request ID and timestamp.
- Authenticated user ID or service identity.
- Tenant/project and file ID.
- Operation type: `download`, `preview`, `export`, or `range`.
- Authorization result.
- File size or bytes transferred where appropriate.
- Client/application and endpoint.
- Storage/CDN route or signed URL issuance event.
- Policy/version and correlation ID.

Do not log tokens, cookies, full signed URLs, or file contents. For signed URLs, log a credential ID or safe fingerprint instead of the URL value.

### 19.2. Signals for alerting

- An account downloading an unusually large number of files.
- A client accessing multiple tenants or document types.
- Consecutive denied download requests.
- Signed URLs used outside expected time windows or contexts.
- Access requests to revoked files.
- Large exports generated or downloaded outside normal workflows.
- CDN returning cache hits for private resources violating policy.
- A service downloading files outside known dependencies.

A large download volume may be legitimate for business operations. Correlate identity, scope, frequency, data, timing, and approvals before concluding an anomaly.

## 20. Controlled file download testing procedure

### Step 1: Confirm scope

Record the application, endpoints, environment, tenants, test accounts, fixture files, and permitted operations. Never download real files belonging to others or out-of-scope data.

### Step 2: Gather architecture details

Determine whether backend proxy or direct storage is used, along with CDN, buckets, metadata stores, authorization policies, link issuance, and caching.

### Step 3: Test valid cases

Use dummy files created for testing. Confirm authorized users download the correct file with matching size, content, and appropriate response headers.

### Step 4: Test authorization

Use two test accounts and two test tenants. Verify account A cannot download B's files by altering IDs, URLs, or references. Check download, preview, export, and range requests.

### Step 5: Test file states

Verify pending, quarantined, revoked, expired, or deleted files cannot be downloaded per policy. Test old links after sharing permissions are revoked.

### Step 6: Test HTTP headers

Verify `Content-Type`, `Content-Disposition`, `filename`, `nosniff`, cache policy, `Content-Length`, and range behavior. Use dummy filenames containing Unicode and edge-case characters to verify header handling.

### Step 7: Test browser behavior

Verify untrusted files are not rendered in sensitive origins. If previews exist, verify isolated origins, sandboxing, CSP, and transformed content.

### Step 8: Test caches and CDNs

Test cache hits/misses between two users, two tenants, and after permission revocation. Verify purging or expiration per policy.

### Step 9: Test signed URLs

Verify URLs restrict object, method, and lifetime; expired URLs are rejected; and URLs do not appear in logs. Test only against fixture objects.

### Step 10: Test partial downloads and large files

Use test files of approved sizes to test ranges, resuming, timeouts, cancellation, and concurrency limits. Do not generate excessive load on production.

### Step 11: Record evidence and regression

Record request ID, fixture file ID, test user, response status, headers, and result. Do not include tokens or sensitive content in reports.

## 21. Practical example: downloading contracts from private object storage

A contract management application stores files in private object storage. A user opens a contract page and chooses to download the PDF. The backend may proxy the file or issue a short-lived signed URL.

Design and evaluation workflow:

1. **Mapping:** identify the web app, API, identity provider, metadata database, storage, and CDN.
2. **Authentication:** verify the user's session or access token.
3. **Lookup:** fetch document ID, tenant, owner, status, and object key from the database.
4. **Authorization:** verify the user has permission to view and download that specific contract.
5. **State check:** serve only files in `active` status that have passed inspection.
6. **Delivery method:** proxy stream if per-request control is needed; or sign a URL scoped to one object with a short lifetime if direct download is appropriate.
7. **Response construction:** set `application/pdf`, `Content-Disposition: attachment`, `nosniff`, and private cache policy.
8. **Auditing:** record user, tenant, document ID, request ID, timestamp, and outcome; do not store the signed URL.
9. **Revocation:** when a contract is revoked, disable new link issuance and handle existing caches/URLs as designed.
10. **Testing:** use two fixture tenants to verify cross-tenant access is blocked and expired URLs are no longer accepted.

The expected outcome is that files are issued only to authorized recipients, URLs do not carry broad or unnecessarily long-lived permissions, and every access is traceable.

## 22. File download inventory template

| Field | Content |
|---|---|
| Download ID | Download flow identifier |
| Application/endpoint | Application and route |
| File class | Document, image, export, media, or archive |
| Data classification | Sensitivity level |
| Identity | User, service, or client |
| Authorization policy | User, tenant, object, and action permissions |
| Storage backend | Filesystem, object storage, or CDN |
| Storage key source | Server-side metadata |
| Delivery model | Proxy, signed URL, CDN, or public |
| MIME policy | How `Content-Type` is determined |
| Disposition | `attachment` or `inline` |
| Cache policy | `private`/`no-store` or `public` immutable |
| Range policy | Support status and limits |
| URL expiry/revocation | Lifetime and revocation mechanism |
| Browser isolation | Origin, sandbox, and CSP if needed |
| Audit | Events and log fields |
| Owner/review | Team and review date |

Illustrative metadata example:

~~~yaml
download_id: CONTRACT-PDF-021
endpoint: GET /v1/documents/{documentId}/download
file_class: confidential_document
identity: authenticated_user
authorization:
  tenant_scoped: true
  document_permission: download
storage:
  backend: private_object_storage
  key_source: server_side_metadata
delivery:
  model: short_lived_signed_url
  method: GET
  object_scope: single_object
  expiry: 5m
http:
  content_type: application/pdf
  content_disposition: attachment
  nosniff: true
  cache_control: private_no_store
range:
  enabled: true
  limits: enforced
audit:
  record_download: true
  store_signed_url: false
owner: document-platform
review_date: "2027-05-01"
~~~

Values are illustrative only. Actual policies must be confirmed by the owner based on data type, storage provider, and revocation requirements.

## 23. Common mistakes

**Checking only whether the user is logged in:** permissions must be checked per file, tenant, and action.

**Using hard-to-guess file IDs instead of authorization:** random IDs do not stop IDOR if the backend lacks permission checks.

**Using filenames as storage paths:** filenames are display metadata, not trustworthy paths or object keys.

**Assuming signed URLs are absolute secrets:** URLs can be copied, logged, or forwarded. Restrict permissions and lifetimes.

**Using long-lived URLs for private files:** permissions may change before the URL expires. Plan for revocation or per-request authentication.

**Serving private files through shared caches:** improper cache keys can leak data across users or tenants.

**Setting only `Content-Disposition: attachment`:** files can still be opened by other applications; classify content and control browser origins.

**Trusting file extensions:** MIME types must rely on trusted metadata or detection, not filenames alone.

**Ignoring range requests:** each byte-range request still needs authorization and resource limits.

**Skipping permission checks before `304`:** conditional requests must still obey authorization.

**Logging signed URLs:** URLs can carry access rights like bearer credentials.

**Deleting original files but forgetting caches:** copies in CDNs, previews, or replicas may persist.

**Not auditing downloads:** lack of evidence hinders data leak investigations.

## 24. File download review checklist

- [ ] All endpoints, links, exports, and direct download flows inventoried.
- [ ] Clients send file IDs or document IDs rather than arbitrary paths.
- [ ] Filenames, filesystem paths, and object keys separated.
- [ ] Caller identity verified.
- [ ] Authorization checks user, tenant, object, state, and action.
- [ ] Permissions verified at download time per policy.
- [ ] Quarantined, revoked, expired, or deleted files handled properly.
- [ ] Storage buckets and objects grant access only to necessary principals.
- [ ] `Content-Type` based on metadata or reliable detection.
- [ ] `Content-Disposition` and filenames built using safe libraries.
- [ ] `X-Content-Type-Options` configured appropriately.
- [ ] Active content forced to download or served via an isolated origin.
- [ ] Previews use sandboxing/CSP where required.
- [ ] `Cache-Control` and CDN cache keys do not leak private files.
- [ ] Signed URLs restrict object, method, and lifetime.
- [ ] Full signed URLs not logged or captured in analytics.
- [ ] Revocation and cache-purge mechanisms defined.
- [ ] Range requests and conditional requests enforce permission checks.
- [ ] Large files streamed with timeouts and concurrency limits.
- [ ] Exports check permissions on every record and output file.
- [ ] Malware scan/quarantine states clearly defined.
- [ ] Audits log downloader, resource, timestamp, and outcome.
- [ ] Tested for IDOR, tenant isolation, headers, caching, signed URLs, and browser behavior.
- [ ] Owner, evidence, and review schedule recorded.

## 25. Conclusion

File download is a high-value data access path because it transfers content from storage to users or external systems. Risk lies not only in the URL but also in authorization, tenant isolation, storage mapping, file state, signed URLs, HTTP headers, browser rendering, caching, range requests, and auditing.

Secure design should use logical identifiers, look up storage keys server-side, check resource permissions at the appropriate time, restrict signed URLs, stream files safely, and configure responses based on content type. Isolate active content, protect caches/CDNs, handle revocation, and log audit events without exposing credentials. Testing with fixtures and multiple principals helps verify that files reach only authorized recipients throughout their lifecycle.

## Key terms to remember

- **File download:** functionality transferring a file from a system to a client or consumer.
- **IDOR:** insecure direct object reference vulnerability caused by missing permission checks.
- **Object key:** identifier locating an object in storage.
- **Signed URL:** URL with a signature or token granting access under restricted conditions.
- **Bearer capability:** a value whose holder can exercise the granted permissions.
- **Content-Type:** HTTP header declaring content format.
- **Content-Disposition:** HTTP header instructing the browser to display inline or download as an attachment.
- **Range request:** request retrieving a byte range of a resource.
- **ETag:** validator identifying a specific representation version of a resource.
- **CDN:** content delivery network serving content via distributed edge locations.
- **Cache leakage:** data exposure caused by a cache serving responses to the wrong user or context.
- **Tenant isolation:** ensuring tenant data and resources cannot be accessed across boundaries.
- **Quarantine:** isolation zone for unverified or unapproved files.
- **Data minimization:** providing only data necessary for the caller's purpose and permissions.
