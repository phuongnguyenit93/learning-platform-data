# Checksums, Scanning Jobs, and Post-Processing File Publication

## 1. The problem: receiving a file does not mean it is safe to download

An API accepts contract documents, user avatars, or large CSV reports. The client finishes uploading and receives a success response. If the application immediately exposes the file publicly, others may download a **corrupted, format-spoofed, or malware-laden** file before checks finish. Conversely, running virus scans synchronously inside the upload HTTP request can cause timeouts, tie up threads, and complicate retries for large files.

A reliable design separates three assertions:

1. **All bytes received:** transfer and temporary storage finished; checksum is verified per contract.
2. **Safely processed per policy:** the system identified the file type, scanned for malware/content policy violations, and obtained a valid verdict.
3. **Published:** metadata and download paths are opened under access controls **only after** mandatory steps succeed.

In the **Files and Large Payloads** chapter of module **INTEGRATION_API_REST**, this lesson links resource, URI, HTTP method, and status design with asynchronous processing, idempotency, security, data contracts, and Java/Spring testing. The focus is not antivirus algorithms, but **REST protocols and trust boundaries** around checksums, scanning jobs, and publication.

After this lesson, you will know how to design the file lifecycle, distinguish **integrity** from **safety**, implement isolated storage (*quarantine*), record durable scan jobs, close publication race windows, and test that **no unvetted file is ever distributed**.

## 2. A checksum is not a safety certificate

### 2.1. What does SHA-256 answer?

The client can compute **SHA-256 of the exact file content bytes** before uploading, send the expected digest, and have the server recompute it from the received bytes:

~~~text
expectedSha256 (client)
         |
         v
Upload bytes ----> Private quarantine
         |                |
         +---- SHA-256 ---+-- compare expected
                                |
                     match: continue checks
                     mismatch: reject / do not publish
~~~

Example hypothetical file SHA-256 (64 hex characters):

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

This is the SHA-256 of an **empty byte string**; it illustrates syntax only. Document APIs typically **disallow empty files** and must check size independently. For real files, the digest depends on **all bytes**, never on the filename.

Checksums detect byte corruption during transfer, storage, or processing. They **do not prove** the client is trustworthy, do not prove content is benign, and **are not digital signatures**: an attacker can modify a file and supply the matching new SHA-256. Proving **publisher origin** or authenticity from a trusted party requires digital signatures/MACs or appropriate authentication **in addition to** plain checksums.

### 2.2. Defining the exact hashed data

For `multipart/form-data`, `expectedSha256` in this lesson is the digest of the **file part's bytes**, not the entire multipart body with boundaries and form fields. When using `Content-Digest` (RFC 9530), follow **HTTP message content** semantics rather than conflating it with a single file part. The contract must pin algorithm, encoding, byte scope, and error reporting.

### 2.3. Three checks serving three distinct purposes

| Check | Question answered | What it does NOT guarantee |
|---|---|---|
| **SHA-256** | Do the server's bytes match the bytes the request declared? | Whether the source is trusted or malware-free |
| **Format inspection** | Do bytes match an allowed file type with valid structure? | Absence of exploits inside a valid format |
| **Malware/content scanning** | Does the scanner with current rules detect policy threats? | Absolute safety against all zero-day/novel threats |

Never use `checksumValid=true` as the sole condition for issuing a download link.

## 3. Architecture: quarantine, scanner workers, and publication gate

~~~mermaid
flowchart TD
    C["Client"] -->|POST multipart| API["Upload API"]
    API -->|stream + SHA-256| Q[("Private quarantine storage")]
    API -->|metadata + outbox| DB[("Database")]
    DB -->|event| W["Scanner worker"]
    W -->|read immutable version| Q
    W -->|scan / policy check| V{"Verdict?"}
    V -->|Fail| R["REJECTED - no download issued"]
    V -->|Unknown/error| F["SCAN_FAILED - retry/reconcile"]
    V -->|Pass| P["Private published object"]
    P -->|write READY metadata| DB
    C -->|GET /files/id/content| G{"Auth + READY?"}
    G -->|No| N["No bytes or URL issued"]
    G -->|Yes| D["Controlled download path"]
    DB --> G
~~~

Both **quarantine** and **published storage** should remain private. Workers only read quarantine with least privilege; the API/gateway serves from published storage only after verifying `READY` and caller permissions. Copying an object **must never automatically grant public-read access**.

### 3.1. File resource states

~~~mermaid
stateDiagram-v2
    [*] --> QUARANTINED: Upload + checksum succeeded
    QUARANTINED --> SCANNING: Worker claims job
    SCANNING --> VERIFIED: Scan passed, version pinned
    SCANNING --> REJECTED: Threat / prohibited type detected
    SCANNING --> SCAN_FAILED: Scanner error / no verdict
    SCAN_FAILED --> SCANNING: Bounded retry
    VERIFIED --> PUBLISHING: Create private published copy
    PUBLISHING --> READY: Object + metadata consistent
    PUBLISHING --> SCAN_FAILED: Publish error needing recovery
~~~

`READY` is the **only** state permitting the API to serve normal downloads. `VERIFIED` merely means the checks returned a passing verdict; it **does not permit publication yet**. `SCAN_FAILED` means **inconclusive**, not that the file contains malware. `REJECTED` is a policy verdict (malware, disallowed type, dangerous structure...) and should expose a sanitized reason code to the client.

Systems requiring re-scans after antivirus signature updates can move a `READY` copy back to restricted access or track **scan-policy-version** and verdict expiration. Never treat one "clean" scan as a permanent guarantee.

## 4. REST contract: upload, track, download

This example uses **API-proxied multipart upload** to illustrate a complete path. Payloads exceeding gateway capacity can shift to **direct-to-object-storage** (Section 5), while keeping the same invariants for checksums, scanning, and publication.

### 4.1. POST accepting the file into quarantine

~~~http
POST /v1/files HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: "upload-7d8eae6e-f15a-4f94-8687-d65748c9340c"
Content-Type: multipart/form-data; boundary=uploadBoundary

--uploadBoundary
Content-Disposition: form-data; name="purpose"

INVOICE_ATTACHMENT
--uploadBoundary
Content-Disposition: form-data; name="expectedSha256"

8f9c1b...64-hex-characters...d9
--uploadBoundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<PDF bytes>
--uploadBoundary--
~~~

The `expectedSha256` string in the example is **abbreviated for readability**, not a valid value; real requests must send **exactly 64 hex characters**. The server validates `purpose`, size limits, checksum, and upload permissions, then stores an immutable object in quarantine; only once metadata and scan request are durably saved does it respond:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/files/file-102
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{
  "id": "file-102",
  "status": "QUARANTINED",
  "sizeBytes": 428190,
  "sha256": "<64-hex-digest>",
  "scan": {"status": "PENDING"},
  "downloadAvailable": false
}
~~~

**202 means accepted for asynchronous processing**, not that the file is safe. If an API opts to create a file resource right upon saving to quarantine, `201 Created` can also be resource-valid when explicitly documenting `status=QUARANTINED`; this lesson uses 202 to emphasize the pipeline is incomplete.

Clients should treat `Location` as a URI for **GET status**, never inferring object storage URIs from `file-102`.

### 4.2. GET status after worker execution

~~~http
GET /v1/files/file-102 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "file-102",
  "status": "READY",
  "sizeBytes": 428190,
  "sha256": "<64-hex-digest>",
  "scan": {
    "status": "PASSED",
    "policyVersion": "policy-2026-11"
  },
  "downloadAvailable": true,
  "links": {
    "self": "/v1/files/file-102",
    "content": "/v1/files/file-102/content"
  }
}
~~~

Never include internal scanner signature details, real storage paths, bucket access rules, or private filenames of other tenants in the response. If a job is `SCAN_FAILED`, the response should indicate **no verdict yet** and processing state; never automatically transition to `READY` when scanning times out.

### 4.3. Issuing downloads only when READY and authorized

Client calls:

~~~http
GET /v1/files/file-102/content HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 302 Found
Location: https://objects.example.net/<short-lived-signed-reference>
Cache-Control: no-store
~~~

This is **one approach**: the API authenticates and authorizes, checks `status=READY`, and issues a **short-lived** download URL to the published object. Alternatively, the backend or a content gateway can stream `200 OK`. Because a signed URL is a *bearer capability*, anyone holding it while valid can access it; weigh TTL, log/referrer leaks, scope, and permission revocation.

When a file is not READY, the API can return `409 Conflict` with error `FILE_NOT_READY` without sending bytes or a signed URL. When `REJECTED`, return an error matching policy and **never serve content**; if the principal lacks permission to know the file exists, return a **neutral 404** before leaking state.

### 4.4. Clear status codes and errors

| Scenario | Suggested HTTP status | Behavior |
|---|---|---|
| Upload stored in quarantine and queued for scan | **202 Accepted** | `Location` for tracking |
| GET metadata of authorized file | **200 OK** | Safe status and metadata |
| Size exceeds limit | **413 Content Too Large** | Reject; never leave downloadable object |
| Unsupported media type/format | **415 Unsupported Media Type** or **422** per contract | Do not queue for scan as a valid file |
| Declared SHA-256 mismatches bytes | **422 Unprocessable Content** | Delete/mark temp copy unpublished |
| Malformed body, invalid digest syntax | **400 Bad Request** | Problem Details naming invalid field |
| Download while `QUARANTINED/SCANNING` | **409 Conflict** | `FILE_NOT_READY`; no link issued |
| File blocked by scan policy | **200** metadata `REJECTED`; download blocked | Do not conflate malware with server errors |
| Missing valid credentials | **401 Unauthorized** | Appropriate challenge |
| Authenticated but lacking permissions | **403 Forbidden**, or **404** when concealing | Never expose object key/tenant |
| Scanner/storage temporarily down | **503 Service Unavailable** for unprocessable operations | Bounded safe retry, never fail-open |
| Client exceeds rate limit | **429 Too Many Requests** | `Retry-After` if appropriate |

Checksum mismatch example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/checksum-mismatch",
  "title": "Unprocessable Content",
  "status": 422,
  "code": "CHECKSUM_MISMATCH",
  "detail": "Received file checksum differs from declared value."
}
~~~

Never return 500 because "scan found malware": that is a **policy outcome**. Conversely, a scanner timeout is an **operational failure** with no verdict, and must never default to clean or infected.

## 5. Very large files and direct-to-object-storage

Routing multi-GB files through a single application instance consumes bandwidth, temp disk, and connection time. An alternative architecture:

1. **POST /v1/upload-sessions**: verify auth, quota, and permissions; issue a session ID and temporary upload target in **private quarantine**, scoped by size/type/key/TTL.
2. Client uploads parts using object storage mechanisms, with controlled retries and checksums **per part or whole object** per provider contract.
3. **POST /v1/upload-sessions/{id}/completions**: client signals completion; server **verifies directly with storage** the size, object version, and whole-object digest from trusted bytes or provider-verified checksums. Never trust client claims alone.
4. Server locks an immutable object/version, saves metadata and outbox; worker scans prior to publication as above.

With object storage multipart uploads, **the object's ETag is not necessarily the whole-file MD5** (especially for multi-part or encrypted objects). Never treat a storage ETag as expected SHA-256 unless the provider and upload mode explicitly guarantee it. Standardize the algorithm and verify using provider-supported checksums or re-streaming bytes when needed.

Retrying "complete" after a client timeout **must never create two file resources**. Bind the session/operation with an idempotency key, unique constraint, and verified object version; transition into the scan pipeline at most once. When sessions expire or uploads fail, clean up incomplete parts with a dedicated job and never issue signed download URLs.

## 6. Scanning jobs: never trust filenames, MIME, or single retries

### 6.1. Checks to perform

Depending on file types, a pipeline may combine:

- **Size and quota checks:** on actual bytes, not just client-sent `Content-Length`; bounded per principal/tenant and document purpose.
- **Content-derived format identification:** check magic bytes, safe structural parsers, extensions, and client MIME. `Content-Type: application/pdf` or filename `invoice.pdf` never proves the content is PDF.
- **Malware scanning:** run the engine isolated with least privilege and versioned signatures/rules; enforce timeouts, CPU/RAM limits, and persist result state.
- **Policy-based content evaluation:** when needed, inspect sensitive content, executables, macros, embedded scripts, or apply *content disarm and reconstruction* (CDR) for suitable formats.
- **Archive management:** limit entry counts, nesting depth, decompressed size, total bytes, and compression ratios against zip bombs; block path traversal and symlinks inside archives.

Never execute or preview untrusted files inside the main process. Parsers/decoders themselves can have vulnerabilities; isolate workers in sandboxes, run as unprivileged users on safe temp filesystems, and block unnecessary network egress.

### 6.2. Verdict evidence must bind to the exact object

A scan result record should include at least:

~~~json
{
  "fileId": "file-102",
  "objectVersion": "immutable-object-generation-7",
  "sha256": "<64-hex-digest>",
  "scannerPolicyVersion": "policy-2026-11",
  "scannerRunId": "run-8b1",
  "verdict": "PASSED",
  "checkedAt": "2026-11-18T12:00:00Z"
}
~~~

The verdict is valid only for that exact **fileId + object version + digest**. Never allow overwriting quarantine objects: each upload uses an immutable key/version; any byte change requires a fresh scan.

### 6.3. Duplicate queue deliveries and worker retries

Message brokers/outboxes can redeliver events after timeouts. Two workers may also pick up the same job when a lease expires. Use **conditional claiming** in the database, leases, and generation/fencing tokens so an old scanner run cannot overwrite a newer run's verdict:

~~~sql
-- PostgreSQL example: claim only jobs awaiting scan.
UPDATE files
SET status = 'SCANNING',
    scan_generation = scan_generation + 1
WHERE id = :fileId
  AND status IN ('QUARANTINED', 'SCAN_FAILED')
RETURNING scan_generation, quarantine_key, object_version, sha256;
~~~

After scanning:

~~~sql
UPDATE files
SET status = :newStatus,
    scan_policy_version = :policyVersion
WHERE id = :fileId
  AND status = 'SCANNING'
  AND scan_generation = :claimedGeneration
  AND object_version = :scannedObjectVersion;
~~~

If the final UPDATE returns **0 rows**, the scan result is stale or the job transitioned elsewhere: never publish. Claims should use leases/heartbeats and recovery for crashed workers; never turn `SCANNING` into `READY` merely because a timeout elapsed.

### 6.4. Fail closed while retaining recovery paths

Scanner errors/timeouts must yield **SCAN_FAILED / NEEDS_REVIEW**, never `PASSED`. Retry with bounded backoff, monitor dead-letter queues and stuck jobs; true malware verdicts go to `REJECTED`. **Fail closed** means never serving unvetted content, while optionally retaining quarantined objects per policy. Never allow manual overrides to `READY` without a valid verdict/audit trail.

## 7. File publication: closing the scan-to-download race window

You cannot atomically commit an **object storage copy** and a **database transaction** in one standard transaction. Therefore, define a crystal-clear **download activation point**.

### 7.1. Safe workflow

1. Worker scans a **pinned object version** from quarantine, recording `PASSED` bound to SHA-256 and scan-generation.
2. Transition metadata `VERIFIED → PUBLISHING` via CAS, confirming the verdict still matches the current version.
3. Copy/transform the object into **private published storage** at a new immutable key; if transforming alters bytes, compute a **separate output digest** and re-scan if policy requires.
4. Confirm the object exists durably with expected size and digest for the **bytes that will serve downloads**.
5. In a transaction, update metadata to `READY` with `publishedKey/version/digest` guarded by `status=PUBLISHING`, matching `scanGeneration`, and `objectVersion`.
6. The download endpoint serves content only when `READY` and the caller is authorized; all other states are blocked.

~~~mermaid
sequenceDiagram
    participant W as Publish worker
    participant S as Private storage
    participant DB as Metadata DB
    participant C as Client
    W->>DB: CAS VERIFIED -> PUBLISHING
    W->>S: Copy/verify exact object version
    S-->>W: Published key + digest
    W->>DB: CAS PUBLISHING -> READY, save published key
    C->>DB: GET /files/id/content, auth + READY?
    DB-->>C: READY + authorized
    C->>S: Download with scoped auth/URL
~~~

**Publication happens at the READY commit**, not when the object is copied. Crashing before commit leaves a private orphan for the reconciler to clean or finish; losing the object after commit triggers alerts and recovery rather than issuing broken download links.

### 7.2. TOCTOU: scan file A, serve file B

Wrong:

~~~text
scan("quarantine/user-a/file.pdf") -> PASSED
client overwrites same key with different bytes
publish("quarantine/user-a/file.pdf") -> READY
~~~

Right: bind the scan verdict to an **object version or immutable key**, verified by checksum, copy that exact version, and forbid overwrites. An object-storage `ETag` can serve as a conditional check where supported, yet **never replaces the defined SHA-256 checksum**. When storage supports version IDs, lock explicitly by version.

### 7.3. Limits of signed download URLs

A signed download URL can **remain valid until its TTL expires** even after the DB marks `REVOKED`. When instant revocation is needed, route downloads through a gateway checking permissions per request or use provider revocation mechanisms. When serving files, set `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, and accurate Content-Type; these are defense-in-depth layers, not substitutes for scanning.

## 8. Java/Spring Boot: ingesting files, computing checksums, and enqueuing scans

**Java 17+, Spring Boot 3/Spring MVC** example using `MultipartFile`, staging privately, and placing into quarantine. This snippet focuses on core logic and is not standalone runnable: `PrivateObjectStorage`, `FileMetadataService`, `ActorFactory`, validators/exceptions, and DTOs must be implemented.

~~~java
record UploadAccepted(String id, String status) {}

@RestController
@RequestMapping("/v1/files")
class FileUploadController {
    private final FileIngestionService ingestion;
    private final ActorFactory actors;

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadAccepted> upload(
            @RequestPart("file") MultipartFile file,
            @RequestPart("expectedSha256") String expectedSha256,
            @RequestPart("purpose") String purpose,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) throws IOException {

        Actor actor = actors.fromVerifiedJwt(jwt);
        UploadAccepted result = ingestion.accept(
            actor, file, expectedSha256, purpose, key);
        return ResponseEntity.accepted()
            .location(URI.create("/v1/files/" + result.id()))
            .cacheControl(CacheControl.noStore())
            .body(result);
    }
}
~~~

### 8.1. Streaming bytes with a hard limit

~~~java
@Service
class FileIngestionService {
    private static final long MAX_BYTES = 50L * 1024 * 1024;
    private final PrivateObjectStorage storage;
    private final FileMetadataService metadata;
    private final FilePolicy policy;

    UploadAccepted accept(Actor actor, MultipartFile part,
            String expectedHex, String purpose, String key)
            throws IOException {
        policy.requireUploadPermissionAndQuota(actor, purpose);
        if (expectedHex == null
                || !expectedHex.matches("[0-9a-f]{64}")) {
            throw new InvalidChecksumException(); // 400
        }
        if (part.isEmpty() || part.getSize() > MAX_BYTES) {
            throw new InvalidUploadSizeException(); // 413/422
        }

        Path temp = Files.createTempFile("incoming-", ".bin");
        try {
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            long actualSize = 0;
            byte[] buffer = new byte[64 * 1024];
            try (InputStream in = part.getInputStream();
                 OutputStream out = Files.newOutputStream(temp)) {
                int n;
                while ((n = in.read(buffer)) != -1) {
                    actualSize += n;
                    if (actualSize > MAX_BYTES) {
                        throw new UploadTooLargeException(); // 413
                    }
                    sha.update(buffer, 0, n);
                    out.write(buffer, 0, n);
                }
            }
            if (actualSize == 0) {
                throw new InvalidUploadSizeException();
            }
            byte[] expected = HexFormat.of().parseHex(expectedHex);
            byte[] actual = sha.digest();
            if (!MessageDigest.isEqual(expected, actual)) {
                throw new ChecksumMismatchException(); // 422
            }

            policy.validateContentTypeFromBytes(temp, purpose);
            String objectKey = "quarantine/" + UUID.randomUUID();
            storage.putPrivateImmutable(objectKey, temp);
            // Separate DB transaction: file metadata + outbox scan event.
            return metadata.createQuarantinedAndEnqueue(
                actor, purpose, key, objectKey, actualSize,
                HexFormat.of().formatHex(actual));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

**When implementing:** handle checked exceptions from `MessageDigest.getInstance`; enforce size caps at proxy/servlet, disk quotas, and concurrent upload limits. Because `MultipartFile` may already spool to memory/disk, this is **not yet end-to-end streaming**. Temp space must be private/no-execute with cleanup; never use client filenames as paths. `putPrivateImmutable` writes to quarantine only; the DB transaction atomically writes metadata+outbox and an idempotency ledger, while a reconciler removes orphan private objects if DB commit fails.

### 8.2. Conditional scanning worker

~~~java
@Component
class ScanWorker {
    private final FileWorkflow workflow;
    private final MalwareScanner scanner;

    void onScanRequested(UUID fileId) {
        Optional<ScanClaim> claim = workflow.tryClaim(fileId);
        if (claim.isEmpty()) return;  // Duplicate event or job already handled.

        ScanClaim c = claim.get();
        ScanVerdict verdict;
        try (InputStream in = workflow.openExactQuarantineVersion(c)) {
            verdict = scanner.scanWithLimits(in, c.policyVersion());
        } catch (Exception ex) {
            workflow.markScanFailedIfCurrent(c); // Never READY.
            return;
        }

        if (verdict == ScanVerdict.PASSED) {
            workflow.markVerifiedIfCurrent(c);
            workflow.publishPrivateThenMarkReady(c);
        } else if (verdict == ScanVerdict.BLOCKED) {
            workflow.markRejectedIfCurrent(c);
        } else {
            workflow.markScanFailedIfCurrent(c);
        }
    }
}
~~~

`FileWorkflow` must check object version/digest, lease-generation, and CAS **at every state transition**; `publishPrivateThenMarkReady` executes the Section 7 pipeline rather than simply setting `READY`. Never rely solely on in-memory `@Async` for jobs: pod restarts would lose work. Durable outboxes/queues, bounded retries, and reconciliation are mandatory.

## 9. Access security and operations

**Permission to upload, read metadata, view scan outcomes, and download content are distinct permissions.** Enforce tenant/owner/ACL checks on every request, even if the caller knows `fileId`, received `Location`, or holds an idempotency key. Apply quotas, rate limits, and ID-enumeration defenses. Workers use separate credentials limited to reading quarantine and writing verdicts, without public-read or cross-tenant data access.

Status responses can be mis-cached: for private files, use `Cache-Control: no-store` or explicit private caching. Never log whole files, access tokens, signed URLs, or scanner details revealing storage paths. Monitor checksum mismatch rates, scan queue wait times, `SCAN_FAILED` counts, quarantine size, orphan objects, and pre-READY download rejections. Alert on queue backlogs and stale scanner signature versions.

## 10. Testing by state and failure

| Test | Scenario | Expectation |
|---|---|---|
| F01 | Valid file and SHA-256 | `202`, `QUARANTINED` metadata, no download yet |
| F02 | Flip one byte while keeping old checksum | `422 CHECKSUM_MISMATCH`, not enqueued/published |
| F03 | File exceeds actual limit despite smaller header | `413`, no published file stored |
| F04 | Renamed to .pdf with executable bytes | Rejected per file-type policy |
| F05 | Scanner `PASSED` on exact immutable version | `VERIFIED → PUBLISHING → READY` |
| F06 | Scanner `BLOCKED` or timed out | `REJECTED` or `SCAN_FAILED`, no link issued |
| F07 | Two workers scan same file / redelivered queue message | Stale generation cannot overwrite verdict |
| F08 | Worker crashes after copy, before READY commit | Private orphan object; downloads remain blocked |
| F09 | Object mutated after scan | Not published because version/digest mismatches |
| F10 | Other tenant GETs file or content URI | Neutral 404 or 403 policy; no key leaked |
| F11 | Upload/complete retried with same key | Single file resource and single logical pipeline |
| F12 | Decompressing archive balloons past quota | Scanner stops within limits; fails closed |

### MockMvc: invalid checksum must stop before queuing

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class FileUploadContractTest {
    @Autowired MockMvc mvc;

    @Test
    void wrongChecksumNeverAcceptsFile() throws Exception {
        byte[] bytes = "hello".getBytes(StandardCharsets.UTF_8);
        MockMultipartFile file = new MockMultipartFile(
            "file", "invoice.pdf", "application/pdf", bytes);
        MockMultipartFile hash = new MockMultipartFile(
            "expectedSha256", "", "text/plain",
            "0".repeat(64).getBytes(StandardCharsets.UTF_8));
        MockMultipartFile purpose = new MockMultipartFile(
            "purpose", "", "text/plain",
            "INVOICE_ATTACHMENT".getBytes(StandardCharsets.UTF_8));

        mvc.perform(multipart("/v1/files")
                .file(file).file(hash).file(purpose)
                .header("Idempotency-Key", "\"test-upload-1\"")
                .with(jwt()))
            .andExpect(status().isUnprocessableEntity());
        // Assert via fake storage/repository: no READY file,
        // no scan outbox, and no signed URL.
    }
}
~~~

This illustrative test needs an actor fixture with upload rights and a Problem Details mapper. Spring Security Test's `jwt()` **does not verify real token signatures**. Beyond MockMvc, run integration tests against versioned DB/object storage stubs, redelivering queues, and a controllable fake scanner (`PASSED/BLOCKED/TIMEOUT`). Use barriers to reproduce races; assert not only HTTP status, but also that **zero bytes or signed URLs are ever issued before READY**.

## 11. Exercise and implementation checklist

**Exercise:** a PDF is uploaded with valid SHA-256 and the scanner returns `PASSED`. While the worker is copying it to published storage, it crashes. Simultaneously, another request overwrites the quarantine object at the same key; a user calls download. How do you handle this?

**Reference answer:** forbid overwriting quarantine keys/versions; bind verdicts to immutable versions. The partial post-crash copy stays private and metadata is not `READY`, so download returns `409 FILE_NOT_READY`. The reconciler cleans up or completes the copy after verifying matching digest and generation, then commits `READY` via CAS. If the source version changed, require a re-scan or refuse publication; a matching checksum **never replaces** a scan verdict.

**Checklist:** define hashed bytes and algorithm; cap real sizes and quotas; distrust client names/MIME; store in private quarantine; persist metadata/outbox durably; scan in bounded sandboxes; bind verdicts to version+digest; fail closed on scanner errors; publish privately before committing `READY`; authorize and check state on download; handle retry/idempotency and orphan cleanup; test races, timeouts, cross-tenant access, and revoked permissions.

**Further reading:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530); [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

**Conclusion:** checksums confirm **bytes**, scanners supply **policy verdicts**, and `READY` marks **publication authorization**. Only when all three layers bind to an **immutable object** and are guarded by transactions/CAS can an API safely serve large files across retries, worker crashes, and concurrent mutations.
