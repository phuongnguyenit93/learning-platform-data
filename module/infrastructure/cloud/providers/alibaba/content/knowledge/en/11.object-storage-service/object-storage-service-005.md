# Data Integrity and Checksum Verification

## 1. Problem Statement: Does a Successful Upload Mean the File Is Intact?

An e-commerce application uploads product images to **Object Storage Service (OSS)**. The backend returns HTTP 200, writes the object key to RDS, and lets users download the images. Yet what guarantees that the bytes users receive **match the exact bytes the seller provided**? If the app serves the wrong image revision, an upload gets altered, one part of a multipart upload is wrong, or two callers write to the same object key concurrently, checking only an HTTP success code is insufficient to prove expected integrity.

**Data integrity** answers the question: *does the data at the destination match the trusted data at the source?* A **checksum** is a value computed from data bytes to detect changes. On Alibaba Cloud OSS, primary mechanisms include **ETag**, **Content-MD5**, and **CRC64-ECMA**. When end-to-end verification across independent systems is required, applications can also store **SHA-256** in a trusted manifest or metadata record.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build Alibaba Cloud applications spanning accounts and RAM, VPC, ECS, OSS, and databases through containers, serverless, events, security, monitoring, and cost management. This lesson belongs to the **Object Storage Service** chapter and focuses on proving that an object is **uploaded, stored, downloaded, and processed** with its intended content intact.

After this lesson, you will be able to:

1. Distinguish **data integrity**, *authenticity*, *durability*, encryption, and access control.
2. Explain precisely when **ETag** corresponds to MD5 and why ETag must not be treated as a whole-file checksum in every case.
3. Supply **Content-MD5** in the proper format—**Base64 of the 16-byte MD5**—without confusing it with a hex string.
4. Read and verify the **`x-oss-hash-crc64ecma`** header on upload/download, including exceptions for multipart, copy, and range downloads.
5. Design verification across individual parts, final assembled objects, downloaded files, and transformed variants.
6. Use versioning, SHA-256 manifests, and appropriate policies to avoid comparing the wrong version or accidental overwrites.
7. Troubleshoot **`InvalidDigest`**, CRC mismatches, unexpected object contents, and SDK-related issues.
8. Build checklists, hands-on labs, and monitoring strategies for applications on ECS/ACK/Function Compute.

**Scope:** checksums and integrity of **object bytes**. Examples use only synthetic data and authorized sandbox buckets; this lesson does not create, modify, or delete live objects.

## 2. Distinguishing Commonly Confused Properties

| Property | Question | Typical Mechanism | What It Does **Not** Guarantee |
| --- | --- | --- | --- |
| **Integrity** | Were bytes altered unintentionally? | Per-request MD5, CRC64, end-to-end SHA-256 | Does not prove who created the data if the checksum could also be forged |
| **Authenticity** | Was the data issued by the rightful party? | Digital signature / MAC with trusted keys | Does not guarantee data remains available |
| **Confidentiality** | Can unauthorized parties read it? | TLS, SSE-KMS/SSE-OSS, or client-side encryption | Does not prevent uploading wrong content |
| **Durability** | Does data survive hardware failures? | OSS multi-copy storage / recovery mechanisms | Does not protect against authorized overwrites/deletes |
| **Availability** | Is the service reachable when needed? | SLA, backups, replication, CDN, DR plans | Does not prove downloaded file contents match source |
| **Authorization** | Who may read/write/delete objects? | RAM, bucket policy, STS, signed URLs | Does not catch byte errors during transfer |

For example, an attacker with write access can replace **both the object and the checksum they provide**. Matching values prove only internal consistency between the two; they do **not** prove the object came from an authorized publisher. Data requiring protection against deliberate tampering needs digital signatures or MACs whose keys are withheld from the uploader.

OSS provides **atomic object operations** and **strong consistency**: once a PUT succeeds, subsequent GETs on the same key read the new object rather than a half-written one. However, strong consistency does not guarantee the client uploaded the right file for business logic. Checksum checks and version management remain essential.

## 3. Which Bytes Is a Checksum Computed From?

A checksum is meaningful only when both sides compute it over the **exact same byte sequence, with the same algorithm, in the same order**:

~~~text
Source file A
  ├─ bytes 0 .. n-1 ───────> hash(A) = H_A
  └─ upload to OSS ────────> object has bytes B
                                  ↓
                            hash(B) = H_B

Algorithmic integrity condition: H_A == H_B.
~~~

Do not compare the hash of an original PNG image with the hash of an image **resized to JPEG**, because the transformation itself produces new bytes. Whenever encryption, compression, CRLF→LF conversion, or UTF-8 re-encoding occurs, explicitly specify whether you are hashing *plaintext*, *ciphertext*, *HTTP payload*, or the *post-processed file*.

Examples:

- `photo.png` before upload and unmodified `GET /photo.png`: expected to share the same checksum.
- `photo.png?x-oss-process=image/resize,w_800`: processed output differs from original; validate against a **variant checksum** if needed.
- `Content-Encoding: gzip`: SDKs/clients may transparently decompress on read; verify checksum against the exact byte stream OSS hashes.
- Multipart: assembly order must follow **partNumber**, not request completion timestamps.

### 3.1. Hash Is Not File Size

`Content-Length` catches byte-count errors but **fails to catch** two different files of identical length. Filenames, MIME types, timestamps, and object keys cannot substitute for checksums either.

## 4. Comparing ETag, Content-MD5, CRC64, and SHA-256

| Method | Where Does the Value Come From? | Proper Use Case | Primary Limitations |
| --- | --- | --- | --- |
| **ETag** | OSS metadata/response | Identifying content revisions, conditional HTTP | **Not always the whole-object MD5**; varies by object creation method |
| **Content-MD5** | Client-sent **request header** (Base64 MD5 of body) | OSS recomputes to reject corrupted upload/request bodies | MD5 is weak against collision attacks; per-request or per-part, does not inherently prove whole object |
| **CRC64-ECMA** | Computed and returned by OSS as **`x-oss-hash-crc64ecma`** where supported | Client/server byte verification for uploads and full-object downloads | Not a cryptographic security signature; absent on some objects/operations; Range GET cannot compare fragment CRC against whole-object CRC |
| **SHA-256** | Computed by application from source or downloaded file | Trusted manifests, end-to-end data checks | OSS **does not automatically verify an app-stored `sha256`** without custom validation logic |
| **Digital signature / HMAC** | Publisher and verifier using trusted keys | Proving origin and detecting deliberate tampering | Requires key management, canonicalization, and trusted records |

**Rule of thumb:** **ETag detects changes**, **Content-MD5 lets OSS validate request bodies**, **CRC64 verifies transport integrity**, **SHA-256 gives apps source-to-destination checks**, and **digital signatures prove origin**. Multiple layers can be combined rather than picking just one.

### 4.1. MD5 and CRC64 Are Not Adversarial Security Controls

CRC64 is an **error-detecting code** (cyclic redundancy check) suited for accidental transit corruption. MD5 has known cryptographic weaknesses and should not stand alone as proof against deliberate tampering. For legally sensitive assets or software supply chains, rely on **SHA-256 from a trusted source** plus digital signatures or MACs for authenticity.

## 5. ETag: What You Should and Should Not Infer

ETag appears in HTTP responses and is queryable via **HeadObject/GetObject**. Per OSS **Data Consistency Verification** documentation:

- For objects created via standard **PutObject**, ETag is the **MD5 of the object content**.
- For objects created by **other methods** (notably Multipart Upload and certain copy/append operations), ETag follows a service-specific algorithm and **must not be assumed to be the MD5 of the entire file**.
- Use ETag to detect object changes or with conditional HTTP operations where supported; **never** assume ETag always equals `md5sum(file)`.

| Case | Can ETag Be Compared to Source File MD5? | More Reliable Check |
| --- | --- | --- |
| Standard PutObject, exact bytes, untransformed | Per docs, yes under supported conditions | Content-MD5 and/or CRC64/SHA-256 |
| 10-part Multipart upload | **No**: whole-object ETag is not whole-file MD5 | Whole-object CRC64 if present, SHA-256 after re-download |
| AppendObject | **Do not assume** | CRC64 and app-level verification |
| CopyObject/UploadPartCopy | **Do not assume** | Source/target checksum comparison or download/hash |
| Image/video processed via URL parameters | **Do not compare** to source ETag | Checksum of the transformed output itself |

Identical ETags **must not replace publisher signatures**. In short, **`ETag` is an identifier string, not an end-to-end integrity contract for every upload path**.

### 5.1. Real-World Bug: Validator Misinterpreting Multipart ETags

~~~text
file-local.zip       : MD5 = 8fa...c1b (example)
OSS multipart object : ETag = "f43...-8" (illustrative example)

Directly comparing ETag to MD5:
  "mismatch" → does NOT prove data corruption.

Choose a whole-object supported checksum or
re-download the exact version and compute SHA-256.
~~~

Never write rules like "ETag containing `-` means corrupted file" or "strip `-8` to get the MD5." That is not OSS's integrity contract.

## 6. Content-MD5: Letting OSS Validate Request Payloads

With **PutObject**, clients can attach:

~~~http
PUT /documents/report.pdf HTTP/1.1
Host: example-bucket.oss-ap-southeast-1.aliyuncs.com
Content-Type: application/pdf
Content-MD5: <Base64 of MD5 over exact request body bytes>
Authorization: <SDK-generated request signature>

<bytes of report.pdf>
~~~

**`Content-MD5` is not a 32-character hex MD5 string.** Steps:

1. Compute MD5 over the **actual bytes** being sent.
2. Result is 16 raw bytes (128 bits).
3. **Base64-encode those 16 bytes** and pass as `Content-MD5`.
4. OSS recomputes MD5 on the received body; if mismatched, OSS returns **`InvalidDigest`** and rejects the request.

> The HTTP example above illustrates structure; never send raw requests with placeholder Authorization headers. In real apps, use SDK V4 signing, STS/RAM roles, and the bucket's real endpoint.

### 6.1. Distinguishing Three Common Formats

~~~text
Input: UTF-8 text string "hello"

Hex MD5:
  5d41402abc4b2a76b9719d911017c592

Content-MD5 (Base64 of 16-byte MD5):
  XUFAKrxLKna5cZ2REBfFkg==

Hex SHA-256:
  2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
~~~

Adding a trailing newline `hello\n` or extra spaces changes all three values. Always distinguish **visible text** from **hashed bytes**.

### 6.2. How Does Content-MD5 Apply to Multipart Uploads?

When uploading parts, clients can set Content-MD5 on **each UploadPart** so OSS validates that individual part. **`Content-MD5` on CompleteMultipartUpload (if sent)** validates only the **XML body of the completion request**, not the concatenated bytes of the assembled object.

In other words:

~~~text
UploadPart 1 + MD5(part1) → validates part1
UploadPart 2 + MD5(part2) → validates part2
...
CompleteMultipartUpload + MD5(XML) → validates XML body

None of the steps above turns MD5(XML)
into the MD5 of the completed file.
~~~

OSS supports MD5 verification on other operations per documentation, though exact headers/bodies depend on the operation. Check the contract of **PutObject, UploadPart, AppendObject, or PostObject** instead of assuming identical behavior everywhere.

## 7. CRC64-ECMA: Service-Provided Integrity Value

OSS computes **ECMA-182 CRC-64** on supported operations. After an upload, OSS can return:

~~~http
HTTP/1.1 200 OK
ETag: "<object-etag>"
x-oss-hash-crc64ecma: 1844674407370955161
x-oss-request-id: <request-id>
~~~

The CRC64 number above is **strictly illustrative**. CRC64 is an **unsigned 64-bit integer**, formatted as a **decimal string** in the header. In Java, do not blindly cast every CRC64 value into a signed `long` for text comparison without unsigned handling; use `Long.toUnsignedString()` or `BigInteger` when needed.

### 7.1. When Is CRC64 Returned?

Per OSS **Check data integrity by using CRC-64** documentation:

| Operation | CRC64 Behavior |
| --- | --- |
| **PutObject** | Response includes object CRC64 when supported |
| **AppendObject** | Response includes CRC64 reflecting the object after append |
| **PostObject** | Response supports CRC64 per product specs |
| **UploadPart** | Each part returns its CRC64 in the response |
| **CompleteMultipartUpload** | Whole-object CRC64 returned **only if all parts have CRC64** |
| **GetObject** | Returns object CRC64 if stored in metadata |
| **HeadObject / GetObjectMeta** | Can return CRC64 for comparison if object has CRC metadata |
| **GetObject Range** | CRC64 header (if present) represents the **entire object**, not just the downloaded range |
| **CopyObject / UploadPartCopy** | Objects created via copy **may lack CRC64** |

Objects uploaded **before OSS added CRC64 support** may also lack the CRC64 field. A missing header does not prove corruption or data loss; fall back to another verification strategy.

### 7.2. CRC64 Comparisons Must Match Scope and Bytes

~~~mermaid
sequenceDiagram
    participant C as Client / OSS SDK
    participant O as Object Storage Service
    C->>C: Compute CRC64 from source bytes
    C->>O: PutObject/UploadPart
    O->>O: Compute CRC64 from received bytes
    O-->>C: x-oss-hash-crc64ecma
    C->>C: Compare local CRC64 with server CRC64
    alt Match
        C->>C: Mark transfer successful
    else Mismatch
        C->>C: Raise error; do not publish object
    end
~~~

On download, **read the entire body** before checking CRC. If you read only the first 4 KiB and close the stream, your computed CRC covers only 4 KiB and cannot match the whole-object CRC.

### 7.3. Range GET Is an Easy-to-Miss Exception

Suppose an object is 10 MiB and the client requests Range `bytes=0-1023`. The response may still carry `x-oss-hash-crc64ecma` for the **full 10 MiB**. Therefore:

- **Never** compare a 1 KiB fragment checksum against the whole-object CRC64 header.
- For multi-range downloads, validate range order/length, assemble all parts, and verify the **completed file's** checksum.
- Several OSS SDKs **do not automatically check CRC64 on range downloads**; design verification at the application layer or post-assembly.

## 8. SDK Checksum Verification: Configuration and Expectations

OSS SDKs differ in CRC64 support across **languages and versions**. Never assume "using the SDK" guarantees every download is verified.

| SDK / Operation | Behavior to Know | Recommended Action |
| --- | --- | --- |
| **OSS Java SDK V1** | Docs indicate CRC64 is enabled by default on supported operations; mismatches throw `InconsistentException` | Keep validation enabled; handle exceptions and test failure paths |
| **OSS Python SDK V1 upload** | CRC64 enabled by default; mismatches raise `InconsistentError` | Keep validation enabled; handle exceptions |
| **OSS Python SDK V1 download** | `get_object` requires draining the stream and comparing `client_crc` / `server_crc` per docs | Do not call `get_object` and assume it is already verified |
| **Go SDK V1** | CRC64 enabled by default on supported operations | Verify exact configuration and SDK version |
| **Other SDKs/devices** | Some SDKs do not provide automatic CRC64 checks per docs | Use request Content-MD5 or compute/compare CRC/SHA-256 yourself |
| **Range GET** | Not verified via whole-object CRC64 in many SDKs | Reassemble fully and verify whole file |

CRC64 adds CPU overhead and can affect throughput. If you tune it for performance, **define a replacement integrity control** (such as per-request Content-MD5 on upload + end-to-end SHA-256 checks) and benchmark real impact rather than blindly disabling checks.

**Version note:** Alibaba Cloud maintains V1 and V2 SDKs with different APIs. Never copy Java V1 methods verbatim into Java V2 without consulting the V2 documentation.

## 9. Multipart Upload: Verifying Parts and the Final Object

Multipart upload splits a large file into parts, uploads them independently, and assembles them into one object:

~~~mermaid
flowchart TB
    F["Large local file"] --> SPLIT["Split parts 1..N"]
    SPLIT --> P1["UploadPart #1 + MD5/CRC64"]
    SPLIT --> P2["UploadPart #2 + MD5/CRC64"]
    SPLIT --> P3["UploadPart #N + MD5/CRC64"]
    P1 --> LIST["List of PartNumber + ETag"]
    P2 --> LIST
    P3 --> LIST
    LIST --> COMPLETE["CompleteMultipartUpload"]
    COMPLETE --> FINAL["Completed OSS object"]
    FINAL --> V["Whole-object CRC64 if available; end-to-end SHA-256"]
~~~

### 9.1. Safe Design Steps

1. Compute **whole-file SHA-256** when the application receives the source file; record size and digest in a backend-controlled store.
2. Call **InitiateMultipartUpload**, saving `uploadId`, bucket/key, part size, and session ID.
3. For **each part**, compute **Content-MD5 of that exact part's bytes** and attach it to UploadPart if supported; record returned `ETag`, `partNumber`, and part CRC64.
4. If a part fails checksum or errors out, **retry that part** per policy and reconcile state; do not assume a timed-out request failed to write.
5. Call **CompleteMultipartUpload** with the ordered PartNumber/ETag list per contract. Never assemble based on response arrival order.
6. If OSS returns whole-object CRC64 and the SDK computes whole-file CRC64 or properly combines part CRCs, compare them. Otherwise rely on the stored SHA-256 via download/stream or an equivalent check.
7. Run **HeadObject** to capture size, ETag, CRC64 (if present), versionId (if enabled), and status; never mark `PUBLISHED` prior to validation.
8. Clean up **incomplete multipart uploads** per policy to curb storage charges without aborting active sessions.

### 9.2. Part ETag vs. Whole-Object ETag

OSS returns **per-part ETags** on UploadPart for building the completion list. Having valid part ETags **does not make** the final object ETag equal to the whole file's MD5. Validate the completed file using **whole-object** checks.

### 9.3. Conditional Whole-Object CRC64 on Multipart Objects

OSS returns a whole-object CRC64 after CompleteMultipartUpload **only if every part carries CRC64**. If any part lacks CRC64 metadata, the whole-object header may be omitted. Do not immediately treat this as a "corrupted upload"; fall back to end-to-end SHA-256 or your designated check.

**Never concatenate part CRC64 strings and re-hash them:** part CRC64s must be **mathematically combined using each part's byte length**; it is simpler and safer to compute CRC64 over the **entire source file** or let a supporting SDK handle it.

## 10. Resumable Upload: Avoiding Mixed File Versions

Resumable upload checkpoints progress to resume unfinished parts. If the source file **changes while an upload is paused**, individual part checksums can all look valid while the final object stitches bytes from **two different file revisions**.

A safe application protocol:

~~~text
uploadSession = {
  bucket, objectKey, uploadId,
  expectedSize, expectedSha256,
  sourceFileIdentity, partSize,
  expectedPartCount,
  actorId, expiresAt
}
~~~

Before resuming:

- Check file size, source identity, and expected SHA-256/checkpoint; **never** trust filename alone.
- If the source changed, **start a new upload session** instead of mixing old and new parts.
- Upon completion, persist **versionId** (if versioning is on), expected SHA-256, and object size in a controlled transactional record.
- Enforce bounded retries, timeouts, backoff, and detection of parts OSS already received to prevent duplicate uploads.
- Keep `uploadId` and temporary credentials out of public logs.

## 11. Download: Verify Before Using Data

A robust downloader never calls GET straight into a live production path and uses it immediately. A safer flow:

~~~mermaid
flowchart LR
    GET["GET exact bucket/key/version"] --> TEMP["Write to temp file"]
    TEMP --> SIZE["Verify byte count & full stream"]
    SIZE --> CRC["Check CRC64 if whole-object & metadata present"]
    CRC --> SHA["Compare SHA-256 against trusted manifest"]
    SHA -->|Match| MOVE["Atomic rename / publish file"]
    SHA -->|Mismatch| FAIL["Quarantine file, do not use"]
~~~

**Implementation:** download the exact object **and exact version**, stream into a temp file while hashing SHA-256, confirm EOF/full stream, verify expected size and checksums, and only then **atomically rename** on the same filesystem (where supported) into the target path. On mismatch, retain or purge the temp file per policy and log the cause.

### 11.1. Why Is an Independent Manifest Necessary?

Suppose an object sits at `reports/2026/summary.csv` and an authorized process overwrites it with different content of identical length. HeadObject still reports valid metadata for the **new object**, and server CRC64 matches the new bytes. If the application must ensure it reads the **approved version**, it must check against an **expected SHA-256 / version ID** stored in a trusted store (such as RDS with write access separated from uploaders).

### 11.2. Downloads via CDN and Image Processing

When downloading through a **CDN** or image/preview processing URLs, bytes at the client can differ from the source object because:

- CDN edge cache hasn't expired after an object update.
- Image/video processing parameters generated a transformed variant.
- HTTP compression/`Content-Encoding` or proxies altered wire representation.
- Range GET fetched only a byte slice.

To verify the original file, fetch directly from OSS/SDK via unmodified `GetObject` on the pinned version. To verify CDN/processed outputs, track **expected checksums for those exact variants** or maintain per-rendition manifests.

## 12. Pure Java Example: Computing File Content-MD5 and SHA-256

Java apps on ECS/ACK can compute hashes locally before calling the OSS SDK. The Java 17 example below performs **local file reads only**, with no network calls or uploads:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

public class IntegrityHashes {
    private static byte[] digest(Path file, String algorithm) throws Exception {
        MessageDigest md = MessageDigest.getInstance(algorithm);
        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > 0) {
                    md.update(buffer, 0, n);
                }
            }
        }
        return md.digest();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java IntegrityHashes <file>");
        }
        Path file = Path.of(args[0]);
        byte[] md5Bytes = digest(file, "MD5");
        byte[] sha256Bytes = digest(file, "SHA-256");

        // Used as Content-MD5 on PutObject:
        String contentMd5 = Base64.getEncoder().encodeToString(md5Bytes);
        // Used as application checksum in a trusted manifest:
        String sha256Hex = HexFormat.of().formatHex(sha256Bytes);

        System.out.println("size=" + Files.size(file));
        System.out.println("Content-MD5=" + contentMd5);
        System.out.println("SHA-256=" + sha256Hex);
    }
}
~~~

Run on a **dev machine or test environment with JDK 17**:

~~~bash
javac IntegrityHashes.java
java IntegrityHashes /path/to/sample.bin

# Linux/macOS usually provide sha256sum to cross-check SHA-256:
sha256sum /path/to/sample.bin
~~~

The two digest calls read the file sequentially; for huge files, optimize into a single pass updating **two `MessageDigest` instances**, while ensuring the file is **not modified during hashing/uploading**.

### 12.1. Integrating Hashes into the Java OSS SDK Flow

**Pseudocode** to clarify requirements, not directly runnable SDK code:

~~~java
Path file = Path.of("/uploads/report.pdf");
String md5Base64 = calculateContentMd5(file); // per example above
String expectedSha256 = calculateSha256(file);

// Configure OSS SDK with RAM role/STS rather than root AccessKey.
// Build PutObjectRequest for bucket/key, set Content-MD5 = md5Base64.
// Upload exact hashed file bytes; SDK verifies CRC64 if supported.
// Read response ETag, x-oss-hash-crc64ecma, requestId, and versionId if any.
// Verify whole-object checksum, persist manifest, then publish.
~~~

In real implementations, consult the exact **Java OSS SDK version** documentation; request classes, header setters, and exception types differ between V1 and V2.

## 13. Command-Line Examples: Verifying Files and Object Metadata

The commands below are **illustrative** for labs; do not run against live buckets without permission:

~~~bash
# Compute local file SHA-256:
sha256sum report.pdf

# Compute hex MD5 (NOT Content-MD5):
md5sum report.pdf

# Inspect object metadata via ossutil per installed command syntax.
# Check --help for your ossutil version because V1 and V2 syntax differ.
ossutil stat oss://example-bucket/reports/report.pdf
~~~

`ossutil stat` can display ETag/size/CRC64 depending on version and how the object was created. Do not assume a missing CLI field means metadata does not exist in OSS without checking the **HeadObject API** and tool version.

### 13.1. Do Not Use Public URLs to Fetch Privileged Metadata

A private object returns 403 on unsigned HTTP HEAD/GET requests. That does not indicate missing metadata or a bad checksum; it is an access-control denial. Use the OSS SDK or ossutil with **least-privilege credentials** and the bucket's regional endpoint—never open public ACLs to debug.

## 14. Application Integrity Manifest Model

For contracts, master product images, or deployment artifacts, a manifest storing approved input metadata enables end-to-end verification. Example **backend-defined** schema (not a standard OSS JSON response):

~~~json
{
  "assetId": "asset-20261129-001",
  "bucket": "example-private-media-bucket",
  "objectKey": "imports/2026/11/receipt-001.pdf",
  "versionId": "example-version-id-if-versioning-enabled",
  "contentLength": 248921,
  "sha256Hex": "d72a7c2c11bc95e350b7a4bdf8a3f209f70848684f7cc530a6aef95c13e42b4a",
  "integrityStatus": "VERIFIED",
  "source": "approved-upload-session",
  "verifiedAt": "2026-11-29T03:30:00Z"
}
~~~

**The SHA-256 value is synthetic**, matching no real file. Manifests must be generated from verified sources and protected from unauthorized edits. Never store the entire trust anchor in the same object location where an uploader has overwrite rights: an attacker with write access could replace both the **object and the manifest**.

Recommended workflow:

1. Backend creates `assetId`, `uploadSessionId`, random key, owner, and expected size/hash.
2. Uploader uses STS or signed upload within scoped permissions; backend avoids granting `DeleteObject` loosely.
3. Post-upload, a worker inspects OSS metadata and **re-downloads or streams the object** to verify SHA-256 when high assurance is needed.
4. Compare against expected SHA-256; record `versionId` and `VERIFIED` status in DB.
5. Only then expose the file to business flows; on mismatch, **quarantine** the key/version, alert the uploader, and investigate.

Avoid computing SHA-256 **only after downloading from OSS** and treating that as the expected source hash: that only describes current contents and misses corruption introduced earlier.

## 15. Versioning, Overwrites, and Consistency: Checksums Are Not Enough

OSS is object storage; writing to the **same key** again can replace current contents depending on permissions and bucket settings. With **versioning** enabled, each upload creates a new version while older versions stay retained per policy, enabling recovery from unintended overwrites or deletes.

### 15.1. Why Bind Checksums to Versions?

~~~mermaid
sequenceDiagram
    participant A as Uploader A
    participant O as OSS object K
    participant B as Uploader B
    participant APP as Backend
    A->>O: PUT K, content A
    O-->>A: versionId VA
    B->>O: PUT K, content B
    O-->>B: versionId VB
    APP->>O: GET K without version
    O-->>APP: B (current version)
    APP->>APP: SHA-256(B) differs from SHA-256(A)
    APP->>O: GET K?versionId=VA
    O-->>APP: A if VA is still retained
~~~

If the application approved A, record `versionId=VA` and `SHA-256(A)` to retrieve the exact content. **Strong consistency** guarantees reads reflect committed writes; it does not stop another authorized writer from replacing the object afterward.

### 15.2. Preventing Accidental Overwrites

- Enable **versioning** when retaining historical revisions is needed; consider **noncurrent version expiration** to control costs.
- Use `x-oss-forbid-overwrite: true` where supported by API/SDK and bucket type to prevent overwriting existing keys.
- Use non-reusable keys per upload session, e.g., `tenant/<id>/<uuid>/original.bin`, instead of `uploads/current.zip`.
- Separate upload roles from approve/publish and delete roles; review policy changes.
- For legal immutability, evaluate **OSS retention policies/WORM** where supported; versioning alone does not defeat deliberate deletions.

Versioning protects against **overwrite/delete accidents**, yet does not validate bytes during upload. Combine **both** checksum verification and data lifecycle policies.

## 16. Server-Side Encryption, Copy, and Object Processing

### 16.1. Encryption Is Not a Checksum

With **SSE-KMS/SSE-OSS**, OSS encrypts data at rest; authorized SDKs/clients operate on the plaintext returned after decryption. Always clarify which bytes checksums cover in the pipeline. If your app performs **client-side encryption** prior to upload, ciphertext checksums cannot match plaintext SHA-256; manage both digests as needed.

| Case | Bytes to Verify | Policy |
| --- | --- | --- |
| Plain upload and GET | Unmodified original/GET bytes | Upload CRC64/MD5 + end-to-end SHA-256 |
| Server-side encryption | Decrypted bytes returned via authorized API | Check SDK/OSS behavior and plaintext SHA-256 |
| Client-side encryption | Plaintext before encrypt; ciphertext on upload | Record both digests and authenticated encryption (AEAD/MAC) |
| Server-side CopyObject | Copied object may lack CRC64 | Verify source/target checksums, version, or re-download |
| Image processing / transcoding | Transformed output | Compute dedicated output checksum; never compare to source |

### 16.2. CRC64 May Be Absent After Copy

OSS docs note that **CopyObject** and **UploadPartCopy** can produce objects **without CRC64**. After copies or migrations, never flag every object lacking CRC64 as corrupted. Provide a **fallback**: source/target manifest SHA-256 or verification by reading the exact version.

### 16.3. Account for Re-Verification Costs

Re-downloading huge objects via GET to hash SHA-256 consumes **requests, bandwidth, CPU, and time**. Prefer CRC64/MD5 in the transfer path where appropriate; reserve mandatory re-download SHA-256 for high-value datasets or risk-based sampling on massive files. In legal workflows, evidentiary certainty may outweigh download costs.

## 17. Reference Architecture: Uploading Product Images and Contracts

**Scenario:** Spring Boot on ECS/ACK, RDS for metadata, OSS for product images and contracts, and post-upload events routed to MNS/EventBridge or app callbacks. Public images distribute via CDN; private contracts download only for authorized users.

~~~mermaid
flowchart TB
    USER["Uploader"] --> API["Spring Boot API: auth, metadata, checksum"]
    API --> DB["RDS: owner, SHA-256, versionId, status"]
    API --> STS["STS/RAM: temporary upload creds"]
    STS --> USER
    USER --> OSS["OSS private bucket: object bytes"]
    OSS -. "Upload-complete event if configured" .-> EVT["EventBridge / MNS / worker"]
    EVT --> WORKER["Integrity verification worker"]
    WORKER --> OSS
    WORKER --> DB
    DB --> PUB{"VERIFIED and approved?"}
    PUB -->|Yes| CDN["CDN / signed download"]
    PUB -->|No| Q["Quarantine / unpublished"]
~~~

**Business workflow:**

1. Uploader logs in; backend creates a **PENDING** record and issues scoped temporary credentials for the exact key/prefix.
2. Client computes file SHA-256 and uploads with Content-MD5 (per part if multipart) or SDK CRC64.
3. Backend/worker receives the completion event, **never treating the event alone as checksum proof**; it verifies bucket/key/version/size/CRC64 and checks trusted SHA-256.
4. Marks **VERIFIED** on match; **FAILED_INTEGRITY** on mismatch. Workers are idempotent since events can repeat.
5. For resized images, track manifests/ETags/checksums **per variant**—never validate thumbnails against the master image hash.
6. Issue signed playback/download URLs only after checking both business permissions and verification status.

**An object with a valid checksum can still contain malware or forbidden content.** Malware scanning, magic-byte MIME validation, size limits, file-type checks, and moderation are **separate** control layers from integrity.

## 18. Checksum Mismatch Runbook

### 18.1. Mismatch During Upload

| Symptom | Common Causes | Checks |
| --- | --- | --- |
| HTTP 400 `InvalidDigest` | Wrong Content-MD5, hex instead of Base64, altered body | Recompute MD5 over **actual sent bytes** and Base64 raw digest |
| SDK `InconsistentException`/`InconsistentError` | Local CRC64 differs from OSS-returned CRC64 | Check streams, retries, source file, proxies, SDK config |
| UploadPart #k repeatedly fails | Wrong offset read, altered part bytes, stale resume checkpoint | Check partNumber, offset, length, file mtime / expected SHA-256 |
| CompleteMultipartUpload succeeds yet SHA-256 differs | Out-of-order parts, source changed mid-upload, wrong version | Check part manifest, upload ID, source digest, final object |
| ETag differs from local MD5 while CRC64 matches | Multipart/copy means ETag is not full-file MD5 | Stop treating ETag as whole-file checksum |

### 18.2. Mismatch After Download

| Symptom | Cause | Investigation |
| --- | --- | --- |
| Local CRC64 differs from OSS header | Truncated read, altered stream, wrong algorithm | Object size, byte count, codec/processing mode, CRC implementation |
| CRC64 missing in HEAD/GET | Old/copied object, unsupported operation | Inspect object origin, use SHA-256 fallback |
| Range GET fails CRC against header | Header reflects whole object | Assemble full file and verify complete checksum |
| SHA-256 differs while server CRC64 matches | Exact bytes **of a different version** or bad source input | Check versionId, expected hash manifest, overwrite audit |
| CDN download differs from OSS bytes | Stale cache, processed variant, Content-Encoding | Bypass CDN to inspect origin object; check TTL/transforms |
| Same size yet wrong content | Multiple keys/versions, unverified hash | Verify SHA-256 from trusted source, confirm exact key |

### 18.3. Controlled Investigation Procedure

1. Record UTC timestamp, bucket, key, versionId, operation, `x-oss-request-id`, SDK + version, Region, and size.
2. Record **sourced expected checksum** and actual checksum; never log credentials, signed URLs, or sensitive files.
3. Distinguish HTTP/SDK pre-commit rejection from upload success with app-level mismatch.
4. For **ETag mismatch**, check whether the object came from PutObject, multipart, append, or copy before concluding corruption.
5. For **CRC mismatch**, inspect full byte streams, byte counts, Range flags, Content-Encoding, and algorithm details.
6. For multipart, audit `uploadId`, every `partNumber`/ETag/length, and source file identity.
7. For overwrites, check `versionId`, change history, and ActionTrail/logs where available; never delete suspect objects before preserving backups/evidence.
8. Pause publishing, quarantine the object or version, retry with limits from trusted sources; re-verify checksums before downstream release.
9. If deliberate tampering with sensitive data is suspected, escalate to security/incident response, preserving manifests, signatures, and copies.

**Never "fix" integrity errors by disabling CRC64/Content-MD5 or opening buckets publicly.** Turning off checks simply hides corruption.

## 19. Lab 1: Verifying Checksums with Small Data

**Goal:** distinguish hex MD5, Base64 Content-MD5, and SHA-256; predict outcomes when data bytes change.

### 19.1. Prepare the File

On Linux/macOS with standard utilities:

~~~bash
# printf avoids trailing newlines, ensuring exact 5 bytes "hello".
printf 'hello' > hello.txt

md5sum hello.txt
sha256sum hello.txt
wc -c < hello.txt
~~~

Expected hex MD5 is `5d41402abc4b2a76b9719d911017c592`; hex SHA-256 is `2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824`. Size is **5 bytes**.

Compute **Base64 Content-MD5** using the Java example in Section 12, or OpenSSL if installed:

~~~bash
openssl dgst -md5 -binary hello.txt | openssl base64 -A
# XUFAKrxLKna5cZ2REBfFkg==
~~~

Next:

1. Replace `hello` with `hello\n`, recompute all three values, and explain why they changed.
2. Perform a PutObject upload **in a sandbox only**, setting exact Content-MD5 via SDK and checking the response CRC64 if present.
3. Supply the old file's Content-MD5 for **new bytes** in a properly signed request; verify OSS rejects with `InvalidDigest` (without affecting production objects).
4. Download the object to a temp file, compute SHA-256, and compare to the pre-upload digest.
5. Practice classification: `ETag != MD5(local)` on multipart does not prove file corruption.

## 20. Lab 2: Multipart, Versioning, and Logic Errors

**Scenario:** An application ingests large report files via multipart into a private, versioning-enabled bucket. Two employees can act nearly concurrently; content may be published only if its checksum matches an approver-confirmed revision.

**Requirements:**

1. Create two local files with the same name but different bytes; compute SHA-256 for each.
2. Build a table of `partNumber`, `byteStart`, `byteLength`, `localPartMd5Base64`, `returnedPartEtag`, `returnedPartCrc64` for at least three parts (hypothetical or sandbox results).
3. Describe `InitiateMultipartUpload → UploadPart → CompleteMultipartUpload` and why neither the XML completion MD5 nor the final ETag serves as whole-file MD5.
4. Check whole-object CRC64 **only when the header is present**; if absent, show the SHA-256 fallback.
5. Record `versionId` and expected SHA-256 after worker verification; upload a new version and demonstrate that an unversioned GET retrieves different bytes.
6. Describe a Range GET and why fragment bytes must not be compared against the whole-object CRC64 header.
7. Design behavior when the worker reads an object overwritten right after checking metadata. The solution must thread **`versionId`** end-to-end.
8. Write an at-least-eight-step runbook for when CRC matches yet expected SHA-256 mismatches.

### 20.1. Acceptance Test Matrix

| Test | Input / Scenario | Expected Result |
| --- | --- | --- |
| T01 | PutObject with valid Content-MD5 | Upload succeeds; CRC64/metadata verifiable |
| T02 | Hex Content-MD5 instead of Base64 | Rejected or invalid per request validation |
| T03 | File A's Content-MD5 with File B's body | OSS returns `InvalidDigest` |
| T04 | Multipart with all valid parts and bytes | Object matches version; final ETag not mistaken for MD5 |
| T05 | A resumed part's bytes changed | Workflow detects mismatch / invalid checkpoint |
| T06 | Range GET compared against whole-object CRC header | Test catches invalid comparison |
| T07 | CopyObject without CRC64 | Workflow falls back to SHA-256 |
| T08 | GET wrong versionId | SHA-256 check fails despite intact OSS transfer |
| T09 | Full file download, SHA-256 matches | Published / atomically renamed |
| T10 | Checksum mismatch | Not published; retried/quarantined and requestId logged |
| T11 | Unauthorized user download | 403 via IAM/bucket policy, not checksum error |
| T12 | Missing object | 404/NoSuchKey per permission context, not CRC mismatch |

## 21. Performance, Cost, and Checksum Monitoring

| Component | Cost / Impact | Recommendation |
| --- | --- | --- |
| **SDK CRC64** | CPU overhead computing stream checksums | Enable on flows needing assurance; benchmark with huge files |
| **Content-MD5** | CPU to hash MD5 before upload/part; extra validation | Ensure hash covers exact request body bytes |
| **SHA-256** | CPU to hash full file; potential extra disk read | Hash while streaming; keep source immutable |
| **Re-download to verify** | GET requests, traffic/egress, I/O, temp storage | Apply selectively by criticality and assurance policy |
| **Multipart retries** | Extra requests and bandwidth, lingering parts | Bounded backoff; abort incomplete uploads |
| **Versioning** | Current and historical versions consume storage | Align lifecycle with retention; never drop legally required versions |
| **Audit manifests** | Database, event logs, operations | Apply retention and access controls to preserve trust |

Monitor:

- Upload/download counts by SDK version and operation; `InvalidDigest` / CRC mismatch rates.
- SHA-256 verification failure rates; categorize as *bad byte*, *wrong version*, or *wrong transform*.
- Rate of objects lacking CRC64 and cause: old object, copy, unsupported operation.
- Failed multipart/completions, orphan `uploadId`s, uncleaned staging bytes.
- Verification queue wait times, files stuck in **PENDING**, worker queues/DLQs.
- RAM/bucket/versioning permission changes, overwrites/deletes, and GET/egress spend.

Attach a **correlation ID** linking `uploadSessionId`, `assetId`, `bucket/key/versionId`, `requestId`, and hash outcomes. Never log secrets, contract bodies, access tokens, signed URLs, or sensitive data.

## 22. Common Mistakes

| Mistake | Problem | Correct Practice |
| --- | --- | --- |
| "ETag always equals file MD5" | Multipart/copy/append breaks that assumption | Verify whole-object CRC64 or SHA-256 |
| "Content-MD5 is 32 hex chars" | Invalid header format | Base64 of the **16-byte digest** |
| "MD5 of CompleteMultipartUpload = object MD5" | Hashes only the XML request body | Hash the complete file separately |
| "CRC64 in Range GET is the range's CRC" | Header represents the whole object | Reassemble full file before comparing |
| "Missing CRC64 means object is corrupt" | Old/copied objects may lack it | Fall back to SHA-256 |
| "Current OSS hash is the expected source hash" | Misses corruption from wrong source | Store expected hash from trusted origin |
| "Matching SHA-256 proves uploader identity" | Does not provide authentication/authenticity | Use digital signatures/MACs + key management |
| "CRC64/MD5 replaces TLS" | Checksums do not encrypt or hide data | Use HTTPS/TLS alongside checksums |
| "Download succeeded = verification complete" | May have truncated stream or wrong version | Check byte count, CRC/SHA-256, version ID |
| "Retrying multipart is always safe" | Source file changed, stale checkpoint | Pin source/version and verify fingerprint |
| "Versioning is free" | Old versions consume storage | Retention/lifecycle and cost monitoring |
| "Public bucket makes debugging 403 easier" | Widens data exposure | Keep private; debug with authorized RAM/STS |

## 23. Self-Check Questions

**1. Is ETag in OSS the MD5 checksum of every object?** No. For standard PutObject it matches MD5 per documentation; for multipart/copy objects, do not rely on that assumption.

**2. What does Content-MD5 in an HTTP request hold?** The Base64 encoding of the 16-byte MD5 digest computed over the **exact request body**, not a hex string.

**3. What happens if an upload's Content-MD5 mismatches?** OSS rejects the request, typically returning `InvalidDigest`.

**4. Which header carries OSS's CRC64?** `x-oss-hash-crc64ecma`, formatted as an unsigned 64-bit integer string.

**5. Can a 1 KiB Range GET compare its CRC against the CRC64 header?** No, when the header reflects the whole object; verify a range-specific checksum or verify after assembling the whole object.

**6. Why doesn't a successful multipart Complete guarantee expected SHA-256 matches?** Valid parts could come from the wrong source or assemble unexpectedly; check a trusted whole-object digest.

**7. What should you do when a copied object lacks CRC64?** Do not assume corruption; verify against source-stored SHA-256 or re-download to check.

**8. Why store version ID alongside the checksum?** To verify and retrieve the exact approved revision if the key is later overwritten.

**9. Does CRC64 replace a digital signature?** No. CRC64 catches accidental errors; it cannot prove origin against an adversary with write access.

**10. Why aren't checksums alone enough to prevent data loss?** Checksums detect differences; you still need versioning/backups, least-privilege deletes, and recovery workflows.

## 24. Official Alibaba Cloud Documentation

The references below were used to verify OSS mechanics. Endpoints, SDK APIs, verification options, quotas, and interfaces may change by version/Region; verify again at deployment time.

1. [OSS – Data Consistency Verification](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/) – scope of ETag, MD5, and CRC64, plus CompleteMultipartUpload caveats.
2. [OSS – Check data transmission integrity by using CRC-64](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64) – CRC64 headers, copy/Range GET, supported SDK versions.
3. [OSS – Java SDK V1 data verification](https://www.alibabacloud.com/help/en/oss/developer-reference/data-verification-2) – Content-MD5, CRC64, and `InconsistentException`.
4. [OSS – Python SDK V1 data verification](https://www.alibabacloud.com/help/en/oss/developer-reference/data-verification-4) – default upload CRC64, download comparison.
5. [OSS – Go SDK V1 data verification](https://www.alibabacloud.com/help/en/oss/developer-reference/data-verification) – MD5/CRC64 and performance.
6. [OSS – MD5 validation for Java multipart upload](https://www.alibabacloud.com/help/en/oss/how-to-implement-md5-verification-during-multipart-upload-in-oss) – per-part MD5 and whole-object limits.
7. [OSS – Multipart upload using Java SDK](https://www.alibabacloud.com/help/en/oss/developer-reference/java-multipart-upload) – Initiate, UploadPart, Complete, and `PartETag`.
8. [OSS – Multipart upload using Go SDK V2](https://www.alibabacloud.com/help/en/oss/developer-reference/v2-multipart-upload) – uploadId, partNumber, part retry/overwrite.
9. [OSS – HTTP 400 error codes](https://www.alibabacloud.com/help/en/oss/user-guide/http-400-error-code) – `InvalidDigest` and Content-MD5 formatting.
10. [OSS – Terms and strong consistency](https://www.alibabacloud.com/help/en/oss/terms-2) – atomicity, read-after-write, verifying stored data.
11. [OSS – Enable versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) – retaining versions on overwrite/delete, noncurrent version billing.
12. [OSS – Prevent accidental data loss](https://www.alibabacloud.com/help/en/oss/can-i-recover-an-oss-object-after-the-object-is-deleted-or-overwritten) – versioning, `x-oss-forbid-overwrite`, least privilege.
13. [OSS – Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) – version IDs, retrieving/restoring old versions.
14. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) – backups, versioning, and replication.

**Summary:** An HTTP success code or the presence of an ETag is **insufficient** to prove an object meets business integrity requirements. Systems should verify across layers: **Content-MD5/CRC64 during transfer**, **SHA-256 from a trusted source for the whole object**, **version IDs to read the exact revision**, and **permissions/backups/monitoring for long-term data protection**. Test both success and mismatch cases—covering multipart uploads, Range GETs, copies, and overwrites—before promoting any pipeline to production.
