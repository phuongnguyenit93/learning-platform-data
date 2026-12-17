# File upload and download with anomalous content types or paths

## 1. Why are upload/download flows a special input surface?

An application may validate text fields in forms thoroughly yet handle **uploaded files** or **download file paths** insecurely. Unlike a short JSON value, a file can carry binary payloads, metadata, browser-executable content, compressed archives, and user-supplied filenames. Download flows also combine **resource IDs, ownership permissions, storage paths, and HTTP headers** determining whether browsers render or save content.

In the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module, you must know how to use **DAST** (such as **OWASP ZAP** and HTTP/API tests) to observe running behavior, then pair it with **SAST** (such as **Semgrep** and **CodeQL**) to inspect validation branches, file operations, and paths to dangerous sinks in source code. The goal is detecting and verifying flaws such as:

- Blindly trusting `.jpg` extensions or HTTP `Content-Type: image/jpeg` headers without checking actual content.
- Using client-sent filenames/paths directly as storage or read paths.
- Serving user-uploaded HTML/SVG/JavaScript inline on the same origin as the application without isolation or protective headers.
- Returning another user's/tenant's files when an ID is known, even while authenticated.
- Parsing archives, PDFs, images, or office documents without resource limits or safe handlers.
- Scanning upload/download URLs without sessions, file fixtures, or verifying final outcomes.

A rejected request does not prove the whole system is safe. Nor does a `200` response prove correctness: the app might return different content, leak another owner's data, or redirect the client to a login page.

**Lesson objectives:** distinguish extensions, MIME types, and content signatures; design valid and anomalous file fixture sets; test path traversal, download authorization, and response headers; read SAST alerts; verify DAST with synthetic fixtures; and enforce traceable blocking conditions in CI/CD.

## 2. Trust model: who controls file name, content, and location?

A typical upload flow passes through:

```mermaid
flowchart TD
    A["Client sends multipart/form-data"] --> B["HTTP parser & request limits"]
    B --> C["Authentication + upload permission"]
    C --> D["Validate name, size, format, and content"]
    D --> E{"Valid per policy?"}
    E -- "No" --> R["Reject + never publish file"]
    E -- "Yes" --> F["Store in private area, server-generated name"]
    F --> G["Scan/reconstruct by file type if needed"]
    G --> H{"Approved for publication?"}
    H -- "No" --> Q["Quarantine/pending or delete per policy"]
    H -- "Yes" --> I["Metadata tracks owner/tenant/file ID"]
    I --> J["Download API verifies permissions"]
    J --> K["Return content with safe headers"]
```

Inputs to classify:

| Component | Source | Trusted by default? | What to verify |
|---|---|---|---|
| `filename` in multipart | Client | **No** | Contains directory separators, special strings, or extreme length? |
| Part `Content-Type` | Client | **No** | Claims `image/png` while body contains HTML? |
| File bytes | Client | **No** | Signatures, parser checks, page counts, decompressed size? |
| `fileId` in URL | Client | **No** | Does ID exist and belong to caller's scope? |
| Storage `path`/`key` | Potentially client- or DB-influenced | Must verify source | Is it an opaque server-generated ID rather than a raw path? |
| Filename in `Content-Disposition` | Metadata/storage | **Not trusted**, even from DB | Control characters, paths, dangerous encoding? |
| HTTP response body | Server reading from storage | May originate from untrusted uploader | Forced download / isolated from app origin? |

**Critical boundary:** input validation must execute **on the server**, not solely via HTML `accept` attributes. Clients can send HTTP requests directly or alter headers the browser UI prevents.

## 3. Three commonly conflated concepts: extension, MIME, content signature

| Mechanism | Description | Value | Limitations |
|---|---|---|---|
| **Filename extension** | Filename suffix, e.g., `.png`, `.pdf` | Useful for display policies and type rules | Client can rename arbitrarily; multiple dots or spaces possible |
| **Declared MIME** | `Content-Type` in multipart/HTTP | Expresses transmission/handling intent | Client-declared; easily falsified |
| **Magic bytes/signature** | Characteristic leading bytes of a file | Better than names/headers alone for type detection | Does not validate whole file; cannot rule out polyglots or active payloads |
| **Parser/structural validation** | Parses format structure via managed library | Confirms actual data matches expected format | Parsers can have bugs; require updates and resource limits |
| **Content disarm/reconstruction** | Decodes and re-encodes safe content when business allows | Strips extraneous payloads/metadata | May strip legitimate details; not suitable for every format |
| **Malware scan** | Scans content with dedicated engine | Additional detection layer | Clean scan never guarantees absolute safety |

An app accepting only PNGs must not trust `name="photo.png"` and `Content-Type: image/png`. Enforce file-type policy, size bounds, and content verification via a **trusted format recognizer/parser suited to the use case**, while storing and serving files to prevent execution.

### 3.1. Common format signatures

| Format | Typical leading bytes | Notes |
|---|---|---|
| PNG | Starts with `89 50 4E 47 0D 0A 1A 0A` | Signature does not validate full structure/chunks |
| JPEG | Usually starts with `FF D8 FF` | Requires parser/dimension and full format validation |
| PDF | Usually starts with `%PDF-` | PDFs can contain active elements; policy must state whether allowed |
| ZIP | Usually `PK` header and valid ZIP structure | Docx/xlsx/jar also use ZIP containers; check logical inner type |
| SVG | XML vector graphics | Can carry browser-active content; do not treat as raster image |
| Plain text | No universal magic bytes | Encoding and data policy must be explicitly defined |

**Never rely on a few leading bytes to rule out malicious content.** Valid files can embed extra payloads; archives and complex documents need deeper inspection, resource limits, and sometimes quarantine/reconstruction.

## 4. Upload protocol: `multipart/form-data` and entry points

A typical upload HTTP request:

```http
POST /api/files HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TEST_TOKEN>
Content-Type: multipart/form-data; boundary=----demo-boundary

------demo-boundary
Content-Disposition: form-data; name="file"; filename="sample.txt"
Content-Type: text/plain

Synthetic fixture for upload testing.
------demo-boundary--
```

This illustrates multipart syntax. Real boundaries must be generated consistently by the HTTP client/library; when using `curl -F` or test libraries, **let the client compute the boundary** rather than hardcoding one manually.

### 4.1. Where scanners must supply valid data

- **Method and media type:** `POST`/`PUT`, `multipart/form-data` or `application/octet-stream` per contract.
- **Part name:** `file`, `attachment`, or exact API-specified name.
- **Filename:** use permitted fixture names and test anomalous variants separately.
- **Bytes:** supply real properly formatted bytes, not merely a descriptive string `"image.png"`.
- **Other metadata:** `ownerId`, `documentType`, description, folder ID if required by API.
- **Auth/CSRF:** valid cookies/tokens in context plus CSRF tokens if required.
- **State:** available quota, existing project/folder, user authorized to upload to target folder.

A request always returning `415` because JSON was sent instead of multipart **never tests the file handler**. Similarly, missing a CSRF token and receiving `403` does not prove upload authorization works.

### 4.2. Valid HTML form example

```html
<form action="/api/files" method="post" enctype="multipart/form-data">
  <input type="hidden" name="_csrf" value="DYNAMIC_TEST_CSRF">
  <label>Choose file
    <input type="file" name="file" accept=".png,.jpg,.pdf" required>
  </label>
  <button type="submit">Upload</button>
</form>
```

`accept` assists UI file selection; it is **not a server control**. When CSRF tokens are required, test runners must fetch fresh tokens from the active session. Never hardcode real tokens in source or reports.

### 4.3. Safe staging fixture upload command

```bash
# Run only on approved staging.
# fixtures/sample.txt is a project-created synthetic file.
curl --request POST 'https://staging.example.test/api/files' \
  --header 'Authorization: Bearer <SYNTHETIC_TEST_TOKEN>' \
  --form 'file=@fixtures/sample.txt;type=text/plain'
```

If the API disallows `text/plain`, use a synthetic fixture matching its real allowlist. Never use files containing personal data, production secrets, or malware to "test scanners."

## 5. Building a matrix of allowed and rejected file types

Before running DAST, engineering/AppSec should approve an **upload policy** aligned with business needs. For example, an app accepting only PNG/JPEG and PDF would have:

| Scenario | Filename | Declared MIME | Actual content | Expectation |
|---|---|---|---|---|
| Valid PNG | `avatar.png` | `image/png` | Valid PNG within size limit | Accepted if actor authorized |
| Valid JPEG | `photo.jpg` | `image/jpeg` | Valid JPEG | Accepted per policy |
| Valid PDF | `report.pdf` | `application/pdf` | Policy-compliant PDF | Accepted or routed to inspection zone |
| MIME mismatches bytes | `avatar.png` | `image/png` | HTML-like text | Rejected or quarantined per policy |
| Extension mismatches bytes | `report.jpg` | `image/jpeg` | PDF content | Rejected per file-type policy |
| Disallowed extension | `script.html` | `text/html` | HTML | Rejected if only images/PDF allowed |
| Empty file | `empty.png` | `image/png` | 0 bytes | Rejected if content required |
| Oversized file | `large.png` | `image/png` | Exceeds approved limit | Rejected with resource limits |
| Name with path | `../avatar.png` | `image/png` | Valid PNG | Client path never used as storage path |
| Name with control chars | Negative-fixture name | Any | Valid content | Does not corrupt parser, headers, or path |
| Polyglot file | Allowed-looking name | May match header | Multi-interpretation content | Clear policy needed; never check magic bytes alone |

The **oracle** for a rejected case is more than `4xx`. Verify the file **is not published**, has no public URL, writes no bad metadata, executes nothing, and leaves no out-of-policy temp files. Some systems return an error yet still drop the file into a public folder before validation finishes.

## 6. Anomalous filenames and path traversal

Client-supplied paths must never directly dictate disk locations. **Path traversal** happens when an input allows read/write operations to escape the authorized region.

Intentionally unsafe Java example:

```java
// UNSAFE: client controls file destination.
@PostMapping("/api/files")
void upload(@RequestPart("file") MultipartFile file) throws IOException {
    Path destination = Path.of("/srv/app/uploads",
                               file.getOriginalFilename());
    file.transferTo(destination);
}
```

`MultipartFile.getOriginalFilename()` is client-supplied and can carry path syntax from various OSes. If the implementation or filesystem interprets `..` or separators, writes can escape the intended folder. Not all wrappers/frameworks handle paths identically, so verify both **data flow and actual API behavior**.

### 6.1. Filename variation suite for controlled testing

| Group | Safe descriptive example | Test objective |
|---|---|---|
| Parent segment | `../sample.txt` | Does server treat it as a path? |
| Multiple parent segments | `../../sample.txt` | Can parser escape storage root? |
| Windows separators | `..\..\sample.txt` | Normalization mismatch across OS/runtime? |
| Absolute path | `/tmp/sample.txt` | Does server discard storage root? |
| Drive/UNC path | Filename with Windows path syntax | Interpreted as unintended path/network location? |
| Different Unicode forms | Two representations of same character | Name collisions or validation/lookup mismatch? |
| Trailing space/dot | `sample.txt. ` | OS/proxy and naming-policy dependent |
| Double extension | `sample.png.html` | Which extension rule applies? |
| Extremely long name | String exceeding threshold | Parser, filesystem, and error-handling limits |

**Safety boundary:** test only on staging with isolated directories, permissions, and synthetic data. Place a **harmless sentinel file** outside the upload root to confirm it is never overwritten or read; never target OS files, secrets, or unauthorized paths.

### 6.2. Why stripping `../` alone fails

Strings undergo **URL decoding, Unicode normalization, path normalization, or multi-layer proxy/framework handling**. If one layer validates form A while storage uses form B, encoded variants and separator tricks can bypass simple filters. String find-and-replace is not a reliable directory boundary.

Priority defenses:

1. **Never use client-sent filenames as storage keys/paths.**
2. Generate **opaque IDs** (e.g., UUID) mapped to files in server metadata.
3. Store files in a **dedicated directory not served directly via web root**, with least-privilege OS rights.
4. Keep client filenames solely as **length/character-bounded display metadata**.
5. Where path operations are unavoidable, normalize/verify containment and account for **symlinks, race conditions, mounts, and write permissions**; prefer APIs/storage services with explicit guarantees.

`path.normalize().startsWith(root)` helps, yet **remains insufficient** if an attacker controls directory symlinks, creating a race between check and open or filesystem semantic differences.

## 7. Safe file storage: server identifiers and isolation zones

Recommended upload pipeline:

```text
Client filename      -> Store strictly as bounded display metadata
Client MIME          -> Input hint requiring cross-check
Content stream       -> Size cap + type detection + parser verification
Server-generated ID  -> Internal storage key
Private storage      -> Non-executable, no direct web URL
Ownership metadata   -> userId, tenantId, permitted file type, state
Scan/transform state -> PENDING / APPROVED / REJECTED per policy
Download endpoint    -> Authorize, retrieve, stream with safe headers
```

Java/Spring example at **architectural pseudocode** level:

```java
// Illustrates business API: fileVerifier and privateStore are project
// abstractions, not built-in Spring classes.
@PostMapping(value = "/api/files",
             consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<UploadReceipt> upload(
        @RequestPart("file") MultipartFile file,
        Authentication actor) throws IOException {

    authorization.requireUploadPermission(actor);
    if (file.isEmpty() || file.getSize() > MAX_UPLOAD_BYTES) {
        throw new InvalidUploadException("Invalid upload size");
    }

    // Check bytes while streaming, allowed file type, real bytes
    // read, and parser limits per policy.
    VerifiedFile verified = fileVerifier.verifyAndLimit(
        file.getInputStream(), MAX_UPLOAD_BYTES);

    String id = UUID.randomUUID().toString();
    privateStore.saveNew(id, verified); // Never use originalFilename.
    metadata.createPending(id, actor.getName(), verified.contentType());
    return ResponseEntity.accepted().body(new UploadReceipt(id));
}
```

**Do not copy this illustrative snippet to production without implementing `verifyAndLimit`, `saveNew`, and transactional integrity.** Production requires closing streams, handling partial writes, enforcing limits across proxy/server/app/storage, mitigating races and metadata–object atomicity issues, scanning before publication, and cleaning up failures. Checking `file.getSize()` **does not replace** counting real bytes while streaming.

### 7.1. Cloud/object storage

In object storage, building keys from user input carries path-like risks. Generate opaque keys under server-managed prefixes, enforce tenant/owner metadata and access policies, and never grant clients list/read access across whole buckets. When issuing **presigned upload URLs**, constrain object key, expiration, HTTP method, and content length/type where supported, and verify the object server-side **after upload completes**; a signature proves upload authorization under signed terms, not safe file contents.

### 7.2. Pending-scan files must not be downloadable early

If malware scanning or image re-encoding runs asynchronously, metadata should track `PENDING`, `APPROVED`, and `REJECTED` states. **Permit downloads/display only after policy checks pass**; avoid serving files immediately after upload before scanners finish. Distinguish `202 Accepted` from "published," and test final async job states.

## 8. Downloads: an ID is not proof of read permission

Many systems serve files via an endpoint like:

```text
GET /api/files/{fileId}/download
```

When a client provides `fileId`, the app must verify **the file belongs to a resource the caller is authorized to read**, not merely that the user is logged in or the record exists.

Synthetic data example:

| File | Tenant | Owner | Testing actor |
|---|---|---|---|
| `file-a` | `tenant-blue` | `alice-blue` | Alice permitted to read |
| `file-b` | `tenant-blue` | `bob-blue` | Alice **not** permitted unless shared |
| `file-c` | `tenant-red` | `carol-red` | Alice denied across tenants |

**BOLA/IDOR** happens if Alice swaps `file-a` for `file-b` in the URL and receives Bob's bytes. Unguessable file IDs **do not replace authorization**. Enforce per-request checks in service/storage layers across `GET`, `HEAD`, `Range`, and signed download links if supported.

### 8.1. Secure download flow

```mermaid
flowchart TD
    A["GET /api/files/{fileId}/download"] --> B["Authentication: identify actor"]
    B --> C["Lookup metadata by opaque ID"]
    C --> D{"File exists + actor/tenant authorized?"}
    D -- "No" --> E["403 or 404 per policy; read zero bytes"]
    D -- "Yes" --> F{"File approved for publication?"}
    F -- "No" --> G["Deny or clear pending state"]
    F -- "Yes" --> H["Open file safely from private storage"]
    H --> I["Determine content type and display filename"]
    I --> J["Set Content-Disposition / nosniff / cache policy"]
    J --> K["Stream response safely"]
```

Order matters: **check permissions before opening and streaming content**. If the server streams partial bytes before discovering missing access, data may leak despite a late error status.

## 9. Direct-path downloads: path traversal and parser layers

Intentionally unsafe endpoint:

```java
// UNSAFE: request parameter controls read path.
@GetMapping("/api/download")
ResponseEntity<byte[]> download(@RequestParam String name) throws IOException {
    Path path = Path.of("/srv/app/files").resolve(name);
    return ResponseEntity.ok(Files.readAllBytes(path));
}
```

With query param `name`, parent segments or alternate separators can make `resolve(name)` target areas outside the intended directory. Besides traversal, `Files.readAllBytes` on large files can exhaust RAM; downloads should stream within safe bounds.

### 9.1. Verification layers for download endpoints

| Case | What to verify | Common mistakes |
|---|---|---|
| Path with `..` | Can it escape storage root? | Filtering `../` at only one layer |
| Percent-encoded URL | How many times does framework decode and which form is used? | Validating pre-decode while file API uses post-decode |
| Windows/Unix separators | How does runtime handle `\` and `/`? | Testing on one OS while deploying to another |
| Absolute paths | Does API accept absolute paths? | `resolve` on root silently discards root |
| Symlinks | Does symlink point outside allowed area? | Checking containment first, then following symlink on open |
| Very long filename | Length/encoding caps enforced? | Causing errors/log overflow or internal path leaks |
| Non-existent ID | Consistent error response? | Exposing physical paths in exceptions |
| Cross-user/tenant ID | Permissions checked before streaming? | Authenticated yet missing object authorization |
| `Range` and `HEAD` | Do alternate methods/variants share the same guard? | Protecting standard `GET` only |

Test these variations on **staging with harmless fixtures**; never hunt for or read OS secrets or out-of-scope resources.

### 9.2. Recommended design: accept opaque IDs only

Instead of `/download?path=/folder/name.ext`, design `/api/files/{fileId}/download`, looking up `fileId` in a server-managed record. Metadata holds `ownerId`, `tenantId`, `storageKey`, `approvedState`, and `displayName`. Every request must:

1. Authenticate and resolve tenant/role context.
2. Look up the file record by opaque ID.
3. Verify **record permissions** across tenant/owner/sharing policy.
4. Verify published/approved status.
5. Resolve internal storage key—never construct paths from filenames or queries.
6. Open and stream from private storage with backend-appropriate symlink/race protections.
7. Return headers and caching rules suited to data sensitivity.

If relative paths are strictly required by business logic, map selections through a **server-side allowlist**; never let input choose arbitrary filesystem paths.

## 10. `Content-Type` and `Content-Disposition` when serving files

A structurally valid file can still cause issues when browsers misinterpret **HTTP response headers**. For instance, a user-uploaded HTML file served inline from the application's own origin can cause **stored XSS** depending on rendering and browser policy.

### 10.1. Headers when forcing downloads

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="synthetic-report.txt"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

<synthetic file bytes>
```

- **`Content-Type`:** specifies response media type; `application/octet-stream` fits forced downloads that should not render inline.
- **`Content-Disposition: attachment`:** instructs browsers to treat content as a downloadable attachment rather than displaying it inline. Construct filenames safely server-side, encoding Unicode properly and excluding control characters.
- **`X-Content-Type-Options: nosniff`:** curbs unwanted MIME sniffing; it is a **supporting control**, not a replacement for file-type enforcement, origin isolation, or sanitization.
- **`Cache-Control`:** private documents warrant restrictive caching such as `private, no-store` per product requirements; avoid applying blindly to public assets.

**No single header guarantees absolute safety.** Browsers, plugins, download handlers, and how users open saved files vary. For renderable untrusted content, consider a **separate file-serving origin/domain**, appropriate CSP/sandboxing, and stripping active content per business requirements.

### 10.2. Filenames in `Content-Disposition`

Never concatenate uploader-provided filenames directly into headers:

```java
// DESIGN-WISE UNSAFE:
String header = "attachment; filename=\"" + originalFilename + "\"";
```

Quotes, line breaks, unexpected encodings, or malformed HTTP characters can break header parsing or inject response issues. Use framework header builders with **character filtering, length limits, and encoding**. For Unicode filenames, follow standard header encoding rules and verify target clients; never hand-concatenate `filename*=...` strings unchecked.

### 10.3. SVG/HTML/PDF and inline rendering

| Content | Risk when served inline | Control direction |
|---|---|---|
| User-supplied HTML | Script execution / origin impact | Disallow upload if unneeded; never serve from app origin |
| SVG | Can carry active behavior depending on context | Prefer rasterizing / strict SVG sanitization and isolation |
| PDF | Complex viewers and active scripting features | Parser/scan policies, safe download, or isolated viewer |
| Raster images | Parser bugs, extreme dimensions causing load | Cap dimensions, decode/re-encode via updated libraries |
| Plain text | Reflection into HTML or encoding mismatch | Accurate content type and escape when rendered in UI |

If business logic mandates inline preview, evaluate **origin, CSP, sandboxing, file types, and browser flows** with AppSec; never assume `attachment` equates to content sanitization.

## 11. Archives, polyglots, and content inspection

A tiny `.zip` file can decompress into huge data or contain entry paths escaping the extraction folder. Testing archive uploads therefore differs from testing simple PNG uploads.

### 11.1. Zip Slip: paths inside archives

An entry named `../unpacked/sentinel.txt` signals an archive path risk during **extraction**. Never trust paths inside an archive simply because the archive itself was uploaded safely.

```text
archive.zip
  ├── images/photo-a.png
  ├── images/photo-b.png
  └── ../unpacked/sentinel.txt   <- anomalous entry name
```

Defenses include:

1. Cap **total entry count, decompressed size, compression ratio, depth, CPU/time, and file count**.
2. Validate entry names, rejecting absolute paths, parent segments, and dangerous link types.
3. Extract into a per-run isolated directory using safe filesystem APIs accounting for symlinks/races.
4. Never execute extracted content; enforce file-type rules on each entry where required.
5. Delete/quarantine on parse errors; never publish before extraction completes.

**DAST should only upload small archives with harmless marker entries** when archive extraction testing is authorized; never send real zip bombs, exploit files, or sensitive data. Verify hard limits via unit/integration tests with resource bounds.

### 11.2. Polyglots and metadata

A file can be parsed validly by multiple handlers or hold unexpected attachments/metadata. Testing only leading magic bytes can miss this. Policy should specify **exact permitted formats**: e.g., raster images decoded and re-encoded, bounded PDFs, or original files downloaded strictly as attachments from an isolated origin.

### 11.3. Malware scanning does not replace storage design

Even with antivirus/malware scanning, files must remain **isolated, non-executable, inaccessible publicly prior to approval, and download-authorized**. Scanners can fail or return `unknown`; never treat `unknown` as `APPROVED`.

## 12. Resource limits: bytes, rates, and parsers

Do not rely solely on `Content-Length` or `MultipartFile.getSize()` metadata. Clients can use chunked transfer streaming, or parsers can expand files far beyond upload byte size.

| Layer | Limits to enforce | Test evidence |
|---|---|---|
| Reverse proxy/API gateway | Total request size, timeouts, connections | Oversized requests rejected early |
| Web server/multipart parser | Part count, per-part size, filename length | No excessive temp files or memory exhaustion |
| Upload application | Real streamed bytes, concurrency, per-user quota | Over-quota files never land in public storage |
| Content parser | Pixel/image dimensions, PDF pages, recursion/CPU | Parser timeouts and caps enforced |
| Archive extractor | Entry count, total expanded bytes, ratio, path depth | No out-of-folder files or disk exhaustion |
| Storage | Total quota, object count, retention, temp cleanup | Failed uploads cleaned or quarantined |
| Download | Streaming, range handling, rate limits, access control | Whole files not loaded blindly into RAM |

In staging, prefer **small limits and synthetic fixtures**, plus abort triggers if `429`, `5xx`, or infrastructure load exceeds approved levels. You do not need giant files or overload to prove limits exist; supplement with unit tests at configured boundaries.

### 12.1. Testing empty files and size boundaries

If policy enforces `1 byte <= size <= MAX`, test at least: 0 bytes, a small valid file, a file near the cap, and a file just past the cap while **staying within test environment budget**. When `MAX` is very large, unit/integration tests with smaller test-configured limits are safer and cheaper. Also verify **temp files and metadata state after rejection**.

## 13. Designing test data: synthetic fixtures and harmless "sentinels"

Organize fixtures by **verification purpose**, independent of real production files:

| Fixture | Content | Goal |
|---|---|---|
| `valid-png-1x1.png` | Valid 1×1 PNG with no PII | Positive image upload |
| `valid-document.pdf` | Minimal test-generated PDF | Positive document upload |
| `valid-note.txt` | Synthetic text with test marker | Positive text upload if allowed |
| `mime-mismatch.txt` | Harmless text declared as `image/png` | Verify declared MIME is not trusted |
| `extension-mismatch` | Valid PNG named `file.pdf` | Cross-check extension vs. content |
| `zero-byte.png` | Empty file | Non-empty content requirement |
| `invalid-name` | Filename with parent segment/Unicode/boundary length | Confirm client path never writes disk path |
| `valid-small-zip.zip` | Small archive with test files | Positive test if zip allowed |
| `zip-entry-traversal.zip` | Small archive with harmless marker and anomalous entry | Verify isolated extraction |
| `sentinel-outside-root.txt` | Test identifier string outside simulated storage root | Confirm no reads/writes outside boundary |

Script-generated fixtures should **use non-sensitive data** and hash verification to guard against unexpected drift. Never craft malware, executable payloads, or files with secrets. Keep fixtures in a dedicated test directory or generate them on demand during pipeline runs once approved and reproducible.

### 13.1. Sample text fixture

```text
SYNTHETIC_UPLOAD_FIXTURE
Owner: test-user-a
Tenant: test-tenant-blue
No real customer data.
```

Owner/tenant fields inside **file contents** are purely test labels; they **never authenticate** the uploader. Real authority must come from session/token and server metadata. This helps test a subtle flaw: servers must never grant permissions based on claims inside filenames or file contents.

## 14. Testing downloads by role, tenant, and response oracle

Minimum matrix:

| Actor | Resource | Request | Outcome per illustrative policy |
|---|---|---|---|
| Anonymous | Private `file-a` | `GET /api/files/file-a/download` | `401` or auth denial |
| Alice | Alice's `file-a` | `GET` | `200` with exact bytes and headers |
| Alice | Bob's `file-b` (same tenant) | `GET` | `403/404` per contract, never Bob's bytes |
| Alice | `file-c` (different tenant) | `GET` | Denied, no cross-tenant leak |
| Bob | Bob's `file-b` | `GET` | `200` and exact file |
| Alice | Non-existent ID | `GET` | `404` or defined response |
| Alice | `PENDING` file | `GET` | Unapproved content not served |
| Alice | `file-a` with Range header | `GET` with `Range` | Authorization checked before sending bytes |
| Alice | `file-a` with `HEAD` | `HEAD` | No out-of-policy metadata leak |

**Positive oracles** verify fixture bytes/hash, owner match, content type, content disposition, and cache policy. **Negative oracles** verify responses omit other users' markers, cause zero side effects, and leak no out-of-policy metadata. If `404` occurs simply because `file-b` was never seeded, the test **has not proven authorization works**.

### 14.1. Gherkin scenario

```gherkin
Feature: File upload and download in staging

  Scenario: Alice uploads a valid PNG
    Given Alice is logged into tenant blue
    And file valid-png-1x1.png is from the synthetic fixture suite
    When Alice uploads the file with valid multipart and content type
    Then the system records the file under Alice and tenant blue
    And the file is only downloadable once inspection policy passes

  Scenario: Declared MIME is not trusted
    Given fixture mime-mismatch.txt contains harmless text
    When Alice uploads that fixture declaring image/png
    Then the application rejects or quarantines per format policy
    And the content is not served publicly

  Scenario: Path from filename is ignored
    Given staging storage root has a harmless outside sentinel
    When Alice uploads a valid file with a filename containing parent segments
    Then the application rejects or stores using a server-generated ID
    And the sentinel outside storage root remains unchanged

  Scenario: Cross-customer download is blocked
    Given file-b belongs to Bob and exists in staging
    When Alice requests file-b via the download API
    Then the system denies per authorization contract
    And the response contains none of Bob's private content
```

### 14.2. HTTP test pseudocode with two separate sessions

```python
# Pseudocode; clients and fixtures provided by project in staging.
def test_download_is_owner_scoped(clients, fixtures):
    alice = clients.for_user("alice-blue")
    bob = clients.for_user("bob-blue")
    file_b = fixtures.approved_file_for("bob-blue")

    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"

    own = bob.get(f"/api/files/{file_b.id}/download")
    assert own.status_code == 200
    assert own.content == file_b.expected_bytes

    foreign = alice.get(f"/api/files/{file_b.id}/download")
    assert foreign.status_code in (403, 404)  # Lock to real contract.
    assert file_b.private_marker not in foreign.content
```

This code is illustrative; real tests should **assert the exact contract status code** rather than accepting either `403/404`, verify Bob's file exists beforehand, and ensure sessions never mix.

## 15. How ZAP observes uploads/downloads and its limitations

**OWASP ZAP** is an HTTP(S) DAST tool that captures upload/download traffic when proxied or when configured workflows run within scope. However, traditional crawlers **do not automatically craft valid binary files or complete multi-step workflows**, and active scans do not understand owner/tenant relationships on their own.

### 15.1. DAST setup workflow

1. **Approve scope:** staging origin, upload/download endpoints, accounts/tenants, request caps, and allowed methods.
2. **Seed synthetic fixtures:** create small valid files, rejection markers, and clear owner/tenant records.
3. **Context/User:** configure real auth, isolate cookies/tokens, and verify `/api/me` before scanning.
4. **Run positive upload:** send valid multipart via test harness or browser workflow.
5. **Verify outcome:** if `202`, wait for defined final state; if `201`, check metadata/ID and download path.
6. **Send negative variations:** MIME mismatch, anomalous names, empty files, size limits, and cross-owner downloads with harmless data.
7. **Inspect in ZAP:** request methods, form parts, headers, response bodies/statuses, redirects, auth failures, cache/content headers; scrub tokens/PII.
8. **Triage and retest:** correlate with SAST source, establish oracles, and confirm data state.

**Never unleash active scans blindly on upload/archive endpoints**: scanners can store thousands of files, trigger parsers, or exhaust quotas. Run only approved tests, limit concurrency/rate, reset data, and abort on infrastructure errors.

### 15.2. ZAP Baseline helps only partially

```bash
# Illustrative: run only when seeded data and in-scope links are safe.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline relies on spidering and passive scanning; it **cannot synthesize upload tests**, does not know which fixture belongs to Alice vs. Bob, cannot independently verify path traversal, and will not traverse session/CSRF flows without configuration. A scan with `0 alerts` does not certify upload/download safety.

To test real file workflows, use **API test harnesses, proxy-recorded requests, or Automation Framework/scripts compatible with your ZAP version**, inspecting executed requests/responses directly. Exact flags, add-ons, upload capabilities, and Scan-as-User setups vary across versions; verify against your installation.

### 15.3. Do not overlook binary and streamed responses

For downloads, scanners may truncate large binary bodies or bloat reports. Test harnesses should verify **fixture hashes/lengths/markers** cleanly without embedding sensitive files in reports. For `206 Partial Content` and `Range`, test authorization and metadata just like full downloads.

## 16. Using Semgrep/CodeQL to locate risky paths in source

DAST observes concrete runtime behavior; SAST locates path handling and file distribution flows DAST might miss.

### 16.1. Sources and sinks worth auditing

| Issue type | Source | Sink/API to review |
|---|---|---|
| Upload traversal | `MultipartFile.getOriginalFilename()` | `Path.resolve`, `Files.copy`, `transferTo`, object keys |
| Download traversal | Query/path parameters, untrusted metadata | `Path.of`, `resolve`, `Files.newInputStream`, `readAllBytes` |
| BOLA/IDOR | HTTP caller-supplied `fileId` | Storage lookup/stream returning bytes without owner/tenant guard |
| MIME/browser handling | Client `getContentType()`, filename, bytes | `Content-Type`/`Content-Disposition` headers, public file serving |
| Archive extraction | Entry names in ZIP/TAR | File creation/extraction to filesystem |
| Resource limits | File stream, archive entries, body | `readAllBytes`, parsers, zip extractors, memory buffers |
| Unapproved files | `PENDING`/`REJECTED` metadata | Download URLs or public buckets/objects |

**Never treat an API name as proof of a flaw.** `Path.resolve` on a server-generated opaque key differs completely from `resolve` directly on a client filename. Inspect **source → propagation → guard → sink**, branching conditions, and storage execution.

### 16.2. Illustrative Semgrep rule locating client filename usage

```yaml
rules:
  - id: java-review-upload-original-filename
    languages: [java]
    severity: WARNING
    message: Verify whether client-supplied filename reaches storage paths.
    pattern: $FILE.getOriginalFilename()
```

This is a **review-entrypoint** rule, not a path traversal proof rule. It flags code that safely stores display names and misses wrappers or alternate filename APIs. Supplement with dataflow rules and positive/negative tests tailored to your Java/Spring stack.

Illustrative command when the rule is saved at `rules/java-upload-review.yml`:

```bash
semgrep scan --config rules/java-upload-review.yml \
  --json --output semgrep-upload-report.json .
```

### 16.3. CodeQL and interprocedural paths

**CodeQL** analyzes syntactic and dataflow relationships depending on language, queries, and library models. For an upload traversal finding, a reviewer inspects:

```text
HTTP multipart filename
    → Controller.upload(...)
    → FileService.store(...)
    → buildStoragePath(...)
    → Files.copy/open/move (filesystem sink)
```

Ask:

- Is the filename replaced with a random key before constructing paths?
- Which method normalizes/canonicalizes? Are containment and symlinks checked?
- Is the client name strictly display metadata, or does it influence keys/paths?
- Are there multiple storage implementations per profile, cloud/local, or feature flag?
- Can error/exception paths leave files in public storage?
- For downloads, does authorization **dominate** read/stream operations, and does the guard enforce tenant/owner?

CodeQL/Semgrep do not automatically model custom storage wrappers. Zero alerts can reflect **missing coverage/models**, not proof that file flows are secure. Pair with code review and properly fixtured DAST/API tests.

## 17. Distinguishing false positives, false negatives, and missing preconditions

| Observation | Plausible explanation | What to verify |
|---|---|---|
| SAST flags `getOriginalFilename()` | May only store display name | Is it concatenated into a filesystem path/key? |
| SAST flags `Path.resolve(name)` | Risky when `name` is client-driven | Is `name` an opaque key or trusted allowlist? |
| DAST upload returns `415` | Wrong media type/request shape | Was valid multipart sent per contract? |
| DAST upload returns `403` | Missing CSRF or auth | Preflight identity and CSRF before judging authz |
| Upload returns `201` despite MIME mismatch | Validation flaw, or allowed by policy | Real file type, publish status, project policy |
| Upload returns `400` yet public URL works | Wrong execution order or missing cleanup | Inspect metadata, storage, and file access post-rejection |
| Cross-owner download returns `404` | Proper denial or missing fixture | Prove record exists using owner account |
| ZAP reports zero bugs on file endpoints | Missing fixtures / routes undiscovered | Requests, context, headers, methods, and coverage |
| `Range` download skips auth check | Separate code path from normal GET | Test permissions and inspect actual routes/filters |
| Approved file serves HTML inline | Potential stored XSS | Response headers, origin, file policy, browser behavior |

### 17.1. Concrete triage procedure

1. Record commit/build, tool/rule versions, URL, actor/tenant, scope, and fixture types.
2. **Run positive control:** upload valid file, receive server-generated ID, confirm right owner can download.
3. Vary **one condition**: MIME mismatch, anomalous name, different-owner ID, pending status, oversized file.
4. Identify rejecting layer: parser, schema, auth, CSRF, antivirus, authorization, or storage.
5. Check **post-request state**, not only status: are temp/public files, stray metadata, side effects, or outside-root writes present?
6. Cross-reference source code, source–sink flows, and all storage branches.
7. Classify `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW`, or `BLOCKED` with owner and evidence.
8. Fix root cause, add regression tests, re-scan exact build, and record remaining limits.

Never suppress an upload finding merely because the scanner sent a malformed request and got `400`. When requests never enter store/serve logic, DAST proves nothing about the finding.

## 18. CI/CD pipeline: from fixtures to release gate

A pipeline should separate **code checks**, **staging setup**, **upload/download tests**, and **evidence correlation**:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Build and deploy isolated staging"]
    C --> D["Seed users, tenants, and synthetic files"]
    D --> E["Auth preflight + valid upload baseline"]
    E --> F{"Baseline matches expectations?"}
    F -- "No" --> X["BLOCKED: fix fixture/schema/session"]
    F -- "Yes" --> G["Upload negative cases: MIME, name, size"]
    G --> H["Download tests: owner, tenant, Range, headers"]
    H --> I["Check storage state + cleanup"]
    I --> J{"Coverage & security gate pass?"}
    J -- "No" --> K["FAIL/NEEDS_REVIEW/BLOCKED with owner"]
    J -- "Yes" --> L["Redacted report + release evaluation"]
```

| Job | Purpose | Evidence to record |
|---|---|---|
| `sast-file-paths` | Locate file/path/response source–sink paths | Rule/query IDs, commit, sanitized snippets |
| `fixture-seed` | Seed owners A/B, blue/red tenants, sample files | Fixture version and test IDs, zero PII |
| `upload-positive` | Valid multipart upload, confirm final state | Status, server file ID, verified content type |
| `upload-negative` | Anomalous MIME/extension/filename/size | Outcome, absence of out-of-policy files |
| `download-authz` | Owner, cross-owner, cross-tenant, missing ID | Responses, byte hashes/markers, permission status |
| `download-headers` | Content-Disposition, nosniff, cache, Range | Headers and bytes per contract |
| `cleanup` | Zero leftover temp files, public objects, consumed quota | Run ID, before/after state |
| `release-gate` | Triage issues and mandatory coverage | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, time-boxed exceptions |

### 18.1. Statuses that must stay distinct

- **PASS:** preflight and mandatory tests passed with zero verified policy-blocking defects.
- **FAIL:** defect proven with evidence, e.g., Alice downloads Bob's bytes or client filename writes outside directory.
- **NEEDS_REVIEW:** uncertain whether a variant is valid/exploitable; needs config/parser/environment review.
- **BLOCKED:** missing session, failed fixture seed, ZAP unable to send multipart, staging unreachable, scanner broken.
- **ACCEPTED_RISK:** approved exception with owner, scope, rationale, and review date; never used to paper over missing evidence.

These are **illustrative internal labels**, not default statuses of every tool.

### 18.2. CI privileges and artifact protection

Scanners should only hold permissions for **staging environments**, with short-lived least-privilege test credentials. Never publish raw bearer tokens, cookies, signed download URLs, or private file bytes into shared artifacts. Cap rate, storage, and duration; isolate parallel jobs so they never mutate/delete one another's fixtures. If a job aborts mid-run, ensure pending synthetic objects are identified and cleaned up.

## 19. Practical exercise: diagnosing upload/download anomalies

A hypothetical staging service accepts only PNG/JPEG and lets Alice download her approved files. Runs observed:

```text
U1  actor=alice
    POST /api/files
    multipart filename="avatar.png"
    part Content-Type=image/png
    bytes=valid PNG fixture
    response=201 fileId=file-a

U2  actor=alice
    POST /api/files
    multipart filename="avatar.png"
    part Content-Type=image/png
    bytes=synthetic HTML text
    response=201 fileId=file-x

U3  actor=alice
    POST /api/files
    multipart filename="../avatar.png"
    part Content-Type=image/png
    bytes=valid PNG fixture
    response=400

D1  actor=alice GET /api/files/file-a/download
    response=200 Content-Type=image/png; Content-Disposition=inline

D2  actor=bob GET /api/files/file-a/download
    response=200 same bytes as D1

D3  actor=alice GET /api/files/file-x/download
    response=200 Content-Type=text/html; Content-Disposition=inline
```

### 19.1. Tasks

1. Classify U1–U3 into **positive/negative tests** and list what else must be verified after each response.
2. Why is U2 concerning despite filename and part `Content-Type` both claiming PNG?
3. Does `400` on U3 prove path traversal is impossible? How should sentinels/storage be checked?
4. D1 returns `Content-Disposition: inline`; is that automatically a vulnerability? Evaluate by file type and policy.
5. What risk does D2 indicate? How do you prove `file-a` genuinely belongs to Alice and Bob lacks sharing rights?
6. What impact can D3 cause if user-controlled content is served on the application's origin? Propose controls.
7. Write at least five acceptance criteria covering MIME, filename, owner, tenant, and headers.
8. Propose `PASS/FAIL/BLOCKED` classifications for each check when evidence is missing or present.

### 19.2. Solution guidance

- **U1:** positive baseline. Verify owner/tenant metadata, real PNG content, approval state, correct-user download, and zero out-of-scope files created.
- **U2:** declared MIME and extension do not guarantee image bytes. If policy allows raster images only, accepting HTML and publishing it is concerning; check whether it is served and inspect headers/origin.
- **U3:** `400` indicates input validation, yet verify nothing wrote outside root, no temp/public files remain, and rules cover other path variants.
- **D1:** inline valid PNG is not automatically a bug. If product policy requires image preview, inline rendering may be intentional; check origin, content type, caching, and CSP.
- **D2:** if `file-a` belongs to Alice and Bob lacks permission, returning identical bytes is **BOLA/IDOR** requiring a fix; do not solve via unguessable filenames.
- **D3:** risks inline execution of active content; enforce content inspection, publication states, attachment or isolated origin, headers, and format policy.

### 19.3. Gherkin acceptance criteria

```gherkin
Feature: Secure file upload and download in staging

  Scenario: Accept valid PNG
    Given Alice is authenticated with upload permission
    And PNG fixture format has been verified
    When Alice uploads the file via valid multipart
    Then the file is stored under a server-generated ID
    And the file is bound to Alice's owner and tenant

  Scenario: Reject content mismatching allowed formats
    Given policy accepts raster images only
    When Alice submits harmless text declaring image/png
    Then the file is rejected or quarantined per policy
    And the file is not served publicly

  Scenario: Prevent client filenames from dictating storage paths
    Given a synthetic sentinel exists outside staging upload storage
    When Alice uploads a file with parent segments in filename
    Then the app rejects or uses a server ID independent of filename
    And the sentinel remains unchanged

  Scenario: Block Bob from downloading Alice's file
    Given file-a exists and belongs to Alice
    And Bob has no permission to read file-a
    When Bob calls the download API for file-a
    Then the system denies per authorization contract
    And the response leaks none of Alice's private bytes
```

## 20. Implementation and verification checklist

- [ ] Defined allowed file types per business logic, never trusting client MIME/extension.
- [ ] Positive multipart request passes with synthetic fixtures and valid session/role.
- [ ] Tested MIME mismatch, extension mismatch, empty files, oversized files, and anomalous filenames.
- [ ] Verified byte streams, formats, parsers, actual read byte caps, and pre-publish quarantine policy.
- [ ] Neither `getOriginalFilename()` nor raw client paths are used as storage keys.
- [ ] Uploads use server-generated IDs and private storage with owner/tenant/state metadata.
- [ ] Checked path containment, symlinks, and races suited to the filesystem/storage backend.
- [ ] Rejected files are never placed in public web root and leave no out-of-policy temp files/objects.
- [ ] For ZIP/TAR, capped entries/expanded bytes/depth and validated extraction paths.
- [ ] Downloads look up opaque IDs and enforce authorization before reading/streaming bytes.
- [ ] Tested same-owner, cross-owner, cross-tenant, missing ID, and pending files.
- [ ] Checked `GET`, `HEAD`, and `Range` where supported without bypassing authorization.
- [ ] Responses carry appropriate `Content-Type`, `Content-Disposition`, `nosniff`, and cache headers.
- [ ] Display filenames are validated/encoded rather than concatenated directly into HTTP headers.
- [ ] HTML/SVG/PDF handled per policy; untrusted files never execute casually on the app origin.
- [ ] ZAP configured with accurate scope, sessions, and file fixtures; active scan separately approved.
- [ ] Semgrep/CodeQL alerts verified source-to-sink with regression tests.
- [ ] CI records commit, tool/rule versions, fixtures, roles, test outcomes, and coverage gaps.
- [ ] Load caps and safe staging cleanup/reset strategy enforced.
- [ ] `BLOCKED/NEEDS_REVIEW` never disguised as `PASS` or `0 vulnerabilities`.

## 21. Summary

**File upload and download with anomalous content types or paths** spans **input validation**, **authorization, storage architecture, and browser content handling**. A `.png` suffix or `Content-Type: image/png` does not prove a file is a PNG; a valid file ID does not prove the caller may download it; and a path appearing beneath a storage root is unsafe if path origin, symlinks, or parser layers go unchecked.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to trace data flows from requests to filesystems, object storage, and response headers; use **OWASP ZAP alongside API/integration tests** with synthetic fixtures to confirm runtime behavior, storage state, and user permissions. Separate positive controls from negative cases, define concrete oracles, enforce scope and load caps, and store redacted CI/CD evidence. **A trustworthy report states exactly which files were tested, which boundaries were checked, which bugs were confirmed, and where coverage is missing**—never merely a request count or zero alerts.
