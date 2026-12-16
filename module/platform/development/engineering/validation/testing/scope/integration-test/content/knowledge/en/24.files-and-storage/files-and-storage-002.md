# Paths, Encoding, Permissions, and Naming Rules

## 1. The Problem: Upload Succeeds Yet the File Lands in the Wrong Place or with Corrupted Content

Suppose an Order system lets users upload PDF invoices via `POST /orders/{orderId}/attachments`. The API returns `201 Created`, yet when CI runs on Windows instead of Linux, a storage path containing `U+005C` is interpreted differently; when a customer downloads the file, `Hóa đơn tháng 12.pdf` has mangled diacritics, CSV imports drop rows, or tenant B's account can download tenant A's file because the backend checked only the filename rather than permissions. Even more dangerously, a filename like `../../config/application.yml` or a symbolic link inside the upload directory lets the server write outside the allowed storage area.

All of these are **integration** bugs across HTTP multipart, Java/Spring, the filesystem or object storage, metadata databases, security identity, and OS environments. A unit test that only runs `verify(storageService).save(file)` proves nothing about bytes, paths, charsets, permissions, or final physical state.

The lesson **Paths, Encoding, Permissions, and Naming Rules** belongs to the **Files and Storage** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module scope covers designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies, practicing **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build a stable CI suite.

After this lesson, you will be able to:

- Distinguish **original filename**, **logical object ID**, **filesystem path**, **object key**, **URL**, and **database metadata**.
- Verify canonicalization, path traversal, symlinks, check-then-use races (TOCTOU), and relative/absolute paths.
- Choose and test Unicode normalization, UTF-8, binary integrity, content types, BOM, newlines, and encoding during import/export.
- Verify file/directory permissions, ownership, POSIX permissions, Windows ACLs, container UID/GID, cloud IAM, and application/tenant-level access control.
- Design collision-free naming rules that do not depend on untrusted input and scale cleanly to object storage.
- Practice JUnit 5 `@TempDir`, real Spring Boot HTTP multipart uploads, PostgreSQL Testcontainers, and S3-compatible test storage.
- Write negative tests, inject controlled faults, and clean up fixtures for stable CI runs.

**Core principle:** "file saved" is a multi-layer claim. A valuable integration test knows **where the bytes were written**, **under what name/key**, **who can read/modify/delete them**, and **whether the system reacts accurately when another layer fails**.

## 2. Running Example: Order Attachment API and Boundaries to Verify

Suppose a user attaches a file to an order:

```mermaid
flowchart LR
    C["HTTP multipart client"] --> S["Spring Boot API + Security"]
    S --> V["Filename, MIME, content, authorization validation"]
    V --> M[("PostgreSQL: attachment metadata")]
    V --> F["Storage adapter"]
    F --> FS[("Local filesystem / mounted volume")]
    F --> OBJ[("S3-compatible object storage")]
    M --> E["Outbox / Kafka attachment.created"]
    C --> GET["GET /orders/{id}/attachments/{attachmentId}"]
    GET --> S
```

An illustrative attachment record:

```json
{
  "attachmentId": "att-2bc4",
  "tenantId": "tenant-A",
  "orderId": "order-42",
  "originalFilename": "Hóa đơn tháng 12.pdf",
  "storageKey": "tenant-A/orders/order-42/attachments/att-2bc4",
  "mediaType": "application/pdf",
  "sizeBytes": 20580,
  "sha256": "the-full-sha256-hex-of-the-file",
  "status": "AVAILABLE"
}
```

The values above are a **data model illustration**, not a real hash you can assert against. This metadata must clearly separate:

| Field | Nature | What to Verify |
| --- | --- | --- |
| `attachmentId` | Server-generated logical ID | Unique and bound to the right owner/order |
| `originalFilename` | Client-supplied display name, untrusted | Safe display only; never determines write path |
| `storageKey` | Server-managed storage location | Namespace, tenant ownership, naming convention |
| `mediaType` | Content type per contract | Never trust client-sent headers alone |
| `sizeBytes` | Verified byte length | Matches real object and respects upload limits |
| `sha256` | Checksum of stored bytes | Matches again on download; never used as authorization |
| `status` | Workflow state | Never published as AVAILABLE before storage is ready |

### 2.1. Sample Business Contracts

- Tenant A customers can upload files to order A and download them.
- Tenant B customers cannot read, overwrite, delete, or list tenant A's files.
- Users may retain valid Unicode display names, yet **the server never uses that name as the physical filename**.
- Downloaded files must match uploaded bytes identically, without arbitrary charset or newline transformations.
- Storage failures must never leave an `AVAILABLE` attachment pointing to a nonexistent object.
- All fixtures and test files carry a dedicated `testRunId` or namespace; cleanup never deletes another test's files.

### 2.2. A Single Test Case Needs Three Sources of Evidence

```text
Client boundary:
  HTTP 201/4xx/5xx, response headers, attachmentId

Metadata boundary:
  PostgreSQL committed row, tenant/order/key/status

Storage boundary:
  Actual file/object exists, bytes/hash, permissions, and namespace
```

HTTP 201 alone **is insufficient** if metadata committed yet the file is missing. File existence alone proves neither tenant policies nor metadata consistency.

## 3. Vocabulary: A Filename Is Not a Path, and a Path Is Not a URL

| Concept | Example | Notes |
| --- | --- | --- |
| Original filename | `Hóa đơn.pdf` | Untrusted display metadata |
| Logical attachment ID | `att-2bc4` | System-generated, used in APIs |
| Relative filesystem path | `attachments/att-2bc4` | Resolved relative to a base directory |
| Absolute filesystem path | `/var/app/data/attachments/att-2bc4` | OS/filesystem-specific; never expose in public APIs |
| Canonical/real path | Path after OS resolves symlinks/actual entries | Usually requires the path to exist |
| Object storage key | `tenant-A/orders/42/attachments/att-2bc4` | Object identifier string, not necessarily a filesystem path |
| HTTP URL path | `/orders/42/attachments/att-2bc4` | Subject to percent-encoding and routing rules |
| Object URI | `s3://bucket/key` | Scheme-specific, not a local POSIX path |
| Physical filename | `att-2bc4.bin` | May differ from original filename |
| Content-Disposition filename | `filename*` or `filename` | Download header; needs proper encoding/quoting |

### 3.1. Do Not Combine Layers with String Concatenation

Anti-pattern:

```java
String target = uploadRoot + "/" + multipartFile.getOriginalFilename();
Files.copy(multipartFile.getInputStream(), Path.of(target));
```

This is a **trust-boundary** bug: client-supplied names may contain `..`, `/`, `U+005C`, control characters, or cause collisions. On Windows, names may include `:` related to drives or alternate data streams; certain names are reserved by the OS. Never use `getOriginalFilename()` directly as a storage path.

Better pattern:

```java
String attachmentId = UUID.randomUUID().toString();
Path storagePath = storageRoot.resolve(attachmentId + ".bin");
String displayName = validateDisplayName(
    multipartFile.getOriginalFilename()
);
```

`validateDisplayName` is a domain helper not implemented in this snippet. **Server-generated ID** and **client-supplied display name** are separate values; you still must protect `storageRoot`, check permissions, guard against directory/symlink escapes, and write files safely.

### 3.2. Path Separators Differ Across Operating Systems

- POSIX filesystems use `/` to separate path components.
- Windows accepts `U+005C` and in many APIs `/` as well; it has drive letters, UNC paths, and OS-specific filesystem rules.
- `java.nio.file.Path` uses the host runtime's provider. A string like `C:\\temp\\a.txt` does not carry the same semantics when parsed on Linux.
- S3-compatible object keys are **key strings**, where `/` is a naming convention/prefix rather than real POSIX directories with directory semantics.

Tests running only on Linux do not prove all Windows path semantics, and vice versa. If an application supports both, write OS-specific tests or enforce a stricter **portable filename policy**.

## 4. Java NIO: resolve, normalize, toAbsolutePath, and toRealPath

Java `Path` is an abstraction over file paths; its operations have distinct semantics.

```java
Path root = Path.of("/srv/orders/uploads");
Path candidate = root.resolve("tenant-A/../tenant-B/a.pdf");

System.out.println(candidate);
System.out.println(candidate.normalize());
System.out.println(candidate.toAbsolutePath());
```

On a matching POSIX environment, `normalize()` **syntactically** eliminates `tenant-A/..`. It **does not touch the filesystem**, does not check permissions, and **does not resolve symbolic links**.

### 4.1. Comparison Table

| API | Effect | What It Does Not Guarantee |
| --- | --- | --- |
| `root.resolve(child)` | Joins paths per provider semantics | That `child` is safe; if `child` is absolute, it may discard `root` |
| `path.normalize()` | Syntactically collapses redundant `.`/`..` segments | No symlink, permission, or TOCTOU safety |
| `path.toAbsolutePath()` | Converts to absolute path against working directory | Does not resolve symlinks |
| `path.toRealPath()` | Resolves real filesystem path; target must exist | Does not stay safe against concurrent changes after the check |
| `Files.exists(path)` | Attempts existence check | Result may mislead due to permissions/races; does not make create atomic |
| `Files.isReadable(path)` | Checks permissions at that instant | Does not guarantee a subsequent operation can read |
| `Files.createDirectories(path)` | Creates missing directories | Does not imply input was authorized or sandboxed |
| `Files.move(..., ATOMIC_MOVE)` | Requests atomic rename when provider supports it | No cross-filesystem atomicity or power-loss durability |

### 4.2. Block Client-Supplied Absolute Paths

```java
Path userPath = Path.of(clientValue);
if (userPath.isAbsolute()) {
    throw new IllegalArgumentException("Absolute path not allowed");
}
```

This check depends on the running OS/provider. `C:\\Windows\\...` may not be considered absolute on Linux; if data moves to a Windows host or another storage system, tests need **portable path-policy validation** beyond `Path.isAbsolute()`. A safer design for upload APIs is **never accepting paths from clients**—accept only a display name and use server-generated object IDs.

### 4.3. Do Not Use Current Working Directory as Source of Truth

```java
Path.of("uploads").toAbsolutePath();
```

This depends on `user.dir`, how Maven/Gradle is invoked, Docker `WORKDIR`, or CI agent layout. If the contract specifies writing into `app.storage.root`, tests must assert the effective configured root and point it to `@TempDir` or an isolated volume rather than implicitly relying on the project checkout location.

## 5. Path Traversal, Canonicalization, and Containment Checks

A system exposing file access by relative path can be attacked with inputs such as:

```text
../secrets.txt
../../config/application.yml
..\..\Windows\system.ini
%2e%2e%2fconfig
%252e%252e%252fconfig
//server/share/other.txt
```

These strings are **safe test inputs for isolated test environments**, never instructions to access external machines. Percent-encoding is decoded at the URL/HTTP layer; double-decoding and separator transformations can cause validation at one layer to see a different string than the storage layer sees. Document clearly **which inputs are decoded, how many times, and at which layer**.

### 5.1. Check Containment Using Path, Not String `startsWith`

Anti-pattern:

```java
if (target.toString().startsWith(root.toString())) {
    // Can mistakenly accept /data/uploads-evil/...
}
```

With `root=/data/uploads`, the string `/data/uploads-evil/file` shares the string prefix without being a child path. Use path-component comparison:

```java
Path base = configuredRoot.toAbsolutePath().normalize();
Path target = base.resolve(relativeInput).normalize();

if (!target.startsWith(base)) {
    throw new SecurityException("Outside allowed root");
}
```

This is only a **lexical containment check**. It remains vulnerable to symlinks inside the root, mount/reparse points, directory swaps between check and write, or paths interpreted differently by another system. For standard uploads, shrink the attack surface by **never letting clients control `relativeInput`**.

### 5.2. Never Pass Client Absolute Paths to `resolve()`

Per Java `Path.resolve` semantics, if `other` is an absolute path, the result is typically `other` itself rather than a child of `base`; without strict containment checks, the system can write outside the root.

### 5.3. Validation Must Happen Before Any Side Effects

When an API rejects `../` with `400`, tests must also assert:

- No file was created outside the storage root.
- No `AVAILABLE` metadata row was committed.
- No `attachment.created` event was published.
- The system did not delete or overwrite a dedicated sentinel file created by the test.

Status `400` alone does not prove a file was not written before being rejected.

## 6. Symlinks, Hard Links, Mounts, and TOCTOU: `normalize` Is Not Enough

Suppose the root contains:

```text
/srv/uploads/customer-A/shortcut -> /srv/secrets
```

`/srv/uploads/customer-A/shortcut/credentials.json` **passes the lexical prefix check** for uploads, yet when the filesystem resolves the symlink it escapes outside. On Windows there are also junctions and reparse points; mount points likewise redirect real storage boundaries. Hard links can share an inode with a file elsewhere under permissive privileges, so comparing path names alone does not identify the underlying file.

### 6.1. Real-Path Checks Help, Yet Do Not Eliminate Races

```java
Path rootReal = configuredRoot.toRealPath();
Path candidateReal = candidate.toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("Resolved outside root");
}
```

This helps **inspect an existing file** when the filesystem environment is controlled. However, another actor with permission to alter the directory tree can swap a symlink **after the check** and before the file is opened. For new files that do not yet exist, `candidate.toRealPath()` cannot be called directly either.

### 6.2. Defend According to Threat Model

- Never grant other users write permission on parent directories of the storage root.
- Use a private directory with tight ownership/permissions and server-generated filenames.
- Reject symlink entries when unsupported by the contract; check `NOFOLLOW_LINKS` on relevant operations.
- Create new files with `CREATE_NEW`, failing if the final entry already exists and avoiding naive check-then-create patterns.
- When the threat model includes a local adversary mutating directories concurrently, consider **directory-handle-relative operations** like `SecureDirectoryStream` (where supported by the provider), OS sandboxing/container policies, or an isolated file service. Never assume `normalize()` + `startsWith()` completely stops TOCTOU.
- On reads, verify owner/tenant via metadata and object ID instead of letting clients pick arbitrary paths.

### 6.3. Symlink Tests Must Respect Environment Capabilities

On Windows, creating symbolic links may require Developer Mode or elevated privileges depending on policy. Inside Linux containers it may succeed, yet mounts and security profiles vary. If symlink creation is unavailable, the test must **abort/skip with a clear reason** rather than pretending to pass. When symlink defense is mandatory, provide a capable CI runner or a dedicated security integration suite.

### 6.4. Never Place Sentinels Outside the Test Sandbox

To test traversal, create a `@TempDir` containing both `allowed/` and `forbidden-sentinel.txt` inside the **same test sandbox**. Send inputs attempting to escape `allowed/`, and assert the sentinel stays untouched. Never probe `/etc/passwd`, production configs, or developer home directories.

## 7. Naming Rules: Separating Logical ID, Display Name, and Physical Key

Write out a naming policy as a contract before writing code:

```text
Attachment ID:         UUID/ULID or server-issued ID
Tenant namespace:      authenticated tenant ID, never blindly taken from body
Order namespace:       order ID verified to belong to tenant
Physical filename:     attachment ID + internal extension if needed
Original display name: separate metadata, never passed to resolve()
Object storage key:    v1/<tenant>/<order>/<attachmentId>
```

### 7.1. Traits of a Good Storage Key

- **Unique** within its namespace, avoiding collisions when two users upload identical filenames.
- **Stable** after upload, or governed by an explicit versioning/migration policy.
- **Independent of user filenames**; renaming the display name does not move the object unless required by business rules.
- **Free of unnecessary PII** inside keys or URLs.
- **Safe for the adapter's filesystem/object-store parser**; rejects `..`, absolute paths, and untrusted separators.
- **Ownership-backed**: tenant/order/attachment verified via database/security context.
- **Cleanable** by `testRunId` or exact attachment IDs without wiping a shared bucket.

### 7.2. UUIDs Do Not Create Authorization

An unguessable UUID **does not replace access control**. If `GET /attachments/{uuid}` skips tenant/order checks, anyone who obtains or leaks the URL can access the object. Likewise, a pre-signed URL is a temporary bearer capability; anyone holding it can access within its TTL and signed policy, so scope TTL, method, and resource strictly.

### 7.3. Collisions and Overwrite Policy

Two uploads both named `invoice.pdf` can be two legitimate attachments. If storage paths derive from filenames, the second request risks overwriting the first. Generate fresh IDs or versions and test:

| Scenario | Expected Outcome |
| --- | --- |
| Two uploads with same display name | Two distinct attachment IDs and storage keys |
| Two requests racing to create same server-generated key | One succeeds, one conflicts/fails atomically |
| Display name renamed | Does not alter stored bytes or object ownership |
| Re-uploading identical binary content | Explicit dedupe policy if enabled; never accidental overwrites |
| Tenant A and B share `attachmentId` string (if allowed by API) | Zero cross-tenant access |

On local filesystems, `StandardOpenOption.CREATE_NEW` prevents silent overwrites at the final path. On S3-like object storage, use conditional requests (`If-None-Match: *` where supported by service/API) or sufficiently unique server-generated keys; do not assume `putObject` prevents overwrites by default.

## 8. Unicode in Filenames: UTF-8 and Normalization Are Two Separate Problems

Users may upload `Hóa đơn.pdf`, `résumé.txt`, `報告書.csv`, `📄-invoice.pdf`, or Vietnamese names using combining diacritics. Strings that look identical on screen **do not necessarily have identical Unicode code point sequences**.

For example, `é` can be encoded as:

```text
NFC (composed):    U+00E9              -> é
NFD (decomposed):  U+0065 U+0301        -> e + combining acute
Visible glyph:     can look virtually identical
UTF-8 bytes:       C3 A9              vs 65 CC 81
```

### 8.1. Unicode Normalization

In Java:

```java
String displayName = "Hóa đơn.pdf";
String nfc = Normalizer.normalize(
    displayName,
    Normalizer.Form.NFC
);
```

If the product compares names by canonical equivalence, pick one normalization policy consistently and test both NFC and NFD inputs. However, normalization **is not a security sanitizer**: `..`, separators, control characters, confusables, bidi controls, and reserved names still require explicit policy handling.

Different filesystems/platforms store and compare Unicode differently, so never assume exact code point sequences survive every filesystem unchanged. For **physical paths**, prefer server-generated ASCII keys; keep Unicode display names in the database and encode them properly in HTTP responses.

### 8.2. Case Sensitivity and Unicode Case Folding

| Storage / Platform | Possible Behavior | Test Consideration |
| --- | --- | --- |
| Linux ext4 default | Typically distinguishes `File.txt` vs `file.txt` | Do not rely solely on this in cross-OS apps |
| Common Windows NTFS | Case-insensitive lookups while preserving case | Two names differing only in case can collide |
| macOS filesystems | Case-sensitive or case-insensitive by volume | Verify Unicode normalization/case behavior |
| Object storage | Keys typically compare exact bytes/chars per service | `Key` and `key` are usually distinct objects |

Never call `String.toLowerCase()` with the default locale to build security-sensitive keys: certain locales have special rules (e.g., Turkish `I`). When a naming policy folds case, use `Locale.ROOT` and define normalization/identifier rules explicitly; better yet, never derive identities from user filenames.

### 8.3. Control Characters, Bidi, Zero-Width, and Confusables

A name like `invoice.pdf\u202Ecod.exe` can render misleadingly due to **right-to-left override**; zero-width characters and homoglyphs also complicate audits. A portable naming/display policy may reject suspicious control/format characters and bound lengths by **Unicode code points or bytes** (specify which). Never silently strip characters if doing so collapses two distinct names into one without a collision policy.

### 8.4. UTF-8 Byte Length Is Not `String.length()`

`String.length()` counts UTF-16 code units, not UTF-8 bytes or user-perceived grapheme clusters. When a provider bounds keys or headers in bytes, measure:

```java
int utf8Bytes = storageKey
    .getBytes(StandardCharsets.UTF_8)
    .length;
```

If an object store caps key length in bytes (S3 object keys max out at 1,024 UTF-8 bytes), 500 Unicode characters can exceed the limit even though `length() < 1024`. For display filenames, enforce a dedicated domain limit instead of coupling UI names to storage key limits when the fields are separated.

## 9. Content Encoding: Binary Bytes Are Not String Charsets

Not every file is text. PDF, PNG, ZIP, or protobuf are **binary data**; decoding their bytes into a `String` with a default charset and re-encoding can corrupt them permanently. For text files like CSV/JSON/XML, charset is part of the contract.

### 9.1. Rule One: Preserve Raw Bytes on Upload and Download

```java
byte[] uploaded = multipartFile.getBytes();
Files.write(
    targetPath,
    uploaded,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE
);
```

This snippet illustrates writing a small file after selecting a safe `targetPath`; never call `getBytes()` for very large files because it loads the entire payload onto the heap. Production code should stream with size limits, checksums, backpressure/throttling, and cleanup—and **never interpret binary files as `String`**.

### 9.2. Decode Text Only with an Explicitly Chosen Charset

```java
String csv = Files.readString(
    csvPath,
    StandardCharsets.UTF_8
);

Files.writeString(
    outputPath,
    csv,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW
);
```

`Files.readString` defaults to UTF-8 on modern Java versions, yet passing `StandardCharsets.UTF_8` explicitly makes the contract clear during reviews. For legacy imports specifying Windows-1258, Shift_JIS, or ISO-8859-1, tests must produce input bytes in **that exact charset** rather than blindly decoding everything as UTF-8 and hiding errors with replacement characters.

### 9.3. Wrong Encoding Passing Tests Because of ASCII-Only Fixtures

The string `invoice-123` has identical bytes in UTF-8 and many single-byte encodings. Therefore, ASCII-only round-trip tests miss charset bugs. Fixtures should include:

```text
Vietnamese: "Hóa đơn đã thanh toán"
French:     "résumé, façade"
CJK:        "請求書, 見積"
Emoji:      "📦"
Combining:  "e" + U+0301
```

Tests must state whether the app preserves the **exact code point sequence** or normalizes to NFC; if exact bytes must be preserved, assert SHA-256 or byte equality rather than display strings alone.

### 9.4. Replacement Characters Hide Data Loss

When a decoder hits invalid byte sequences, some APIs substitute `U+FFFD` instead of throwing. When an import requires "reject malformed UTF-8," configure `CharsetDecoder`:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8
    .newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

String text = decoder
    .decode(ByteBuffer.wrap(inputBytes))
    .toString();
```

In tests, feed invalid UTF-8 bytes, assert the proper domain error, and verify no `AVAILABLE` metadata is written when rejected. Conversely, if the application **intentionally supports replacement** per contract, test that policy rather than forcing rejection.

### 9.5. BOM, Newlines, and CSV

| Situation | Decision Required |
| --- | --- |
| UTF-8 BOM `EF BB BF` | Accept/strip BOM or preserve byte-for-byte |
| UTF-16 LE/BE BOM | Whether parser supports it and how charset detection works |
| LF `\n` / CRLF `\r\n` | Which newline exports use; avoid OS-dependent `System.lineSeparator()` if contract fixes one |
| CSV quoted newlines | CSV parser handles newlines inside quoted cells |
| CSV delimiter `,`/`;` | Never guess from locale when contract fixes delimiter |
| Unicode headers | Consistent charset and Unicode normalization |
| Malformed bytes | Reject or replace intentionally |

CSV requires a compliant RFC/contract parser—never `split(",")` when cells may contain commas, quotes, or newlines. Cross-platform tests should assert exported bytes or parsed records per contract, avoiding text fixtures whose line endings were rewritten by IDE git checkouts.

### 9.6. HTTP Body Charset vs. Filename Charset

These are two separate decisions. `Content-Type: text/csv; charset=UTF-8` describes the **CSV body encoding**, whereas `filename*` in `Content-Disposition` describes the **download filename encoding**. Never convert a PDF response to `text/plain;charset=UTF-8` just to support accented filenames.

## 10. HTTP Multipart Filenames, Content-Type, and Content-Disposition

Multipart uploads carry client-supplied metadata:

```http
POST /orders/order-42/attachments HTTP/1.1
Content-Type: multipart/form-data; boundary=abc123
Authorization: Bearer <test-token>

--abc123
Content-Disposition: form-data; name="file"; filename="Hóa đơn.pdf"
Content-Type: application/pdf

<binary bytes>
--abc123--
```

This is a protocol illustration; binary bytes cannot be literally represented by `<binary bytes>` inside a code block. `MultipartFile.getOriginalFilename()` is **client-controlled input**, which may be empty, null, or include path components from some clients. Never treat it as a browser-verified basename.

### 10.1. Client Content-Type Does Not Validate File Format

A client can send `Content-Type: image/png` while the payload bytes are a script or plain text. Depending on security/business policy, the server needs:

- Size limits before/during stream reading.
- Format allowlists and real magic-byte/parser validation.
- Never relying on user-supplied filename extensions to pick trusted content types.
- Malware scanning when required, with a quarantine pipeline; scan verdicts may be asynchronous.
- Never serving uploaded files directly from an origin that executes HTML/JS without protective response headers/policies.

Not every binary format has reliable magic bytes; ZIP-based formats like DOCX/XLSX need structural/parser validation per contract. MIME sniffing is not antivirus scanning.

### 10.2. Naming Downloads Safely

When returning files, use HTTP `Content-Disposition: attachment` with an ASCII fallback and RFC 5987-style `filename*`:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"; filename*=UTF-8''H%C3%B3a%20%C4%91%C6%A1n.pdf
Content-Length: 20580
```

Build the header with an appropriate framework encoder/builder to prevent CRLF header injection and unsafe quoting; never concatenate raw original filenames into headers. When supporting multiple browsers, test actual response headers and client compatibility per requirements; `filename*` and fallbacks must follow exact syntax rather than mechanically applying form-style `URLEncoder` (which encodes spaces as `+` instead of URI percent-encoding).

### 10.3. Header Injection and Response Splitting

Display names containing CR/LF or quotes can corrupt headers if concatenated directly. Test filenames containing `\r\n`, quotes, semicolons, and Unicode; assert the API **rejects or sanitizes per policy**, emits no injected headers, and delivers intact download bytes. Checking only status 200 misses header injection bugs.

### 10.4. Multipart Limits and Streaming

Spring Boot enforces multipart file/request limits, yet reverse proxies, gateways, and object storage have separate limits. Tests should distinguish:

- `413 Payload Too Large` or the corresponding domain error when exceeding limits.
- Zero-byte files when forbidden by policy.
- Multi-GB files never buffered completely in heap.
- Mid-stream client disconnects leaving no truncated `AVAILABLE` object.
- Servlet/container temporary multipart files cleaned up after failed requests.

To test large streaming, use a deterministic generated stream within CI limits; never commit multi-GB binary fixtures to the repository.

## 11. File Integrity: Check Byte-for-Byte Instead of Trusting Status 201

For any file, a strong round-trip test:

1. Generates deterministic input bytes with non-ASCII or binary patterns.
2. Uploads through a real HTTP multipart request.
3. Queries committed metadata in the DB.
4. Reads the object/file directly from the **real** storage adapter.
5. Downloads via the authenticated/authorized HTTP endpoint.
6. Asserts size, content type, and **byte-array equality**, or SHA-256 + size reading all bytes.

### 11.1. Compact Binary Fixture Capable of Catching Corruption

```java
byte[] original = new byte[] {
    0x00, 0x01, 0x02, 0x0A, 0x0D, 0x7F,
    (byte) 0x80, (byte) 0xC3, (byte) 0xA9,
    (byte) 0xFF
};
```

This fixture is not a valid PDF; it suits APIs accepting `application/octet-stream` or direct storage-adapter tests. If the API accepts only PDFs, use a **valid PDF test fixture** rather than faking a `.pdf` extension on arbitrary bytes to force 201.

### 11.2. SHA-256 Over Exact Bytes

```java
static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256")
            .digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(e);
    }
}
```

For large objects, update `MessageDigest` chunk-by-chunk instead of calling `getBytes()`. Hex encoding must be consistent when storing checksums in the DB. A hash match is valuable integrity evidence, yet **proves neither authorization** nor absence of malware. If defending against active tampering, use appropriate signatures, MACs, authorization, and versioning.

### 11.3. Object Store ETag Is Not Guaranteed to Be Content MD5

Never compare S3 ETag to MD5 by default: multipart uploads, encryption, and provider implementations can make ETag differ from content MD5. If the contract requires SHA-256, compute, store, and verify the defined checksum (or official checksum API) rather than relying on an unguaranteed ETag.

## 12. Filesystem Permissions: Owner, Group, POSIX Permissions, and Windows ACLs

A file at the right path can still leak or fail reads due to permissions or ownership. Linux/POSIX, Windows ACLs, mounted volumes, and container runtimes have distinct models.

### 12.1. POSIX Mode Bits

| Illustrative Mode | Typical Meaning | Use Case |
| --- | --- | --- |
| `0600` | Owner read/write, none for group/other | Private files containing sensitive data |
| `0640` | Owner read/write, group read | Authorized service group reads |
| `0644` | Owner read/write, everyone read | **Unsuitable** for private invoice files |
| `0700` | Directory owner read/write/execute | Private storage directory |
| `0750` | Directory owner rwx, group r-x | Shared service group per policy |
| `0777` | Everyone rwx | Never use as a workaround for CI permission errors |

On directories, `x` governs traverse/search while `r` governs listing entries. Effective permissions also depend on ACLs, ownership, SELinux/AppArmor, mount options, and process privileges. `Files.isReadable` on a developer laptop **does not guarantee** permissions inside a production container.

### 12.2. Umask and Default Permissions

Files created via `Files.createFile` or Java I/O receive effective modes shaped by provider, umask, and default ACLs. When security contracts mandate specific modes, set and verify POSIX permissions where supported:

```java
Set<PosixFilePermission> permissions =
    PosixFilePermissions.fromString("rw-------");

Path file = Files.createTempFile(
    privateDirectory,
    "upload-",
    ".part",
    PosixFilePermissions.asFileAttribute(permissions)
);
```

On Windows or filesystems lacking `PosixFileAttributeView`, this throws `UnsupportedOperationException`. Portable tests should detect provider support or run POSIX permission suites on designated Linux CI runners. Never swallow permission errors or assume leading dots make a file private.

### 12.3. Windows ACLs, File Locks, and Reserved Names

Windows uses Access Control Lists, user/group security principals, sharing modes, and file locking that differ from POSIX. Never treat `chmod 600` as a universal fix. When targeting Windows, test ACLs with `AclFileAttributeView` and test under **real identities** with and without permissions rather than inspecting a single attribute flag. Open files may block deletion or renaming depending on sharing modes; teardown must close handles properly.

### 12.4. File Permissions Differ from API Authorization

Even if only the service process can read the storage root, a `GET /attachments/{id}` endpoint missing tenant checks can **read on behalf of unauthorized callers**. OS permissions isolate process identities; the authorization layer isolates **users and tenants**. Test both whenever both belong to your security contract.

## 13. Portable Filename Policy: Windows, Linux, macOS, and Filesystem Limits

An application might receive a filename on Linux while a worker runs on Windows or an object store holds Unicode keys. Never treat `Path.of(filename)` succeeding on one OS as proof a name is portable.

### 13.1. Cases Likely to Cause Collisions or Platform Errors

| Input / Property | Issue to Consider | Policy-Dependent Test Expectation |
| --- | --- | --- |
| `invoice.pdf` and `Invoice.pdf` | Case-insensitive filesystems may collide | Never use display name as storage identity |
| `CON`, `PRN`, `AUX`, `NUL` | Windows reserved device names, often even with extensions | Reject/safe display policy or use UUID physical names |
| `COM1`, `LPT1` | Windows reserved device names | Never create physical files with these names |
| `report.` or `report ` | Windows handles trailing dots/spaces specially | Do not depend on exact path mapping |
| `file:name.txt` | Colons, Windows drive/ADS semantics | Reject in portable physical name policies |
| `a/b.txt` or `a\\b.txt` | Separators/path components | Never let clients pick directories |
| `../file.txt` | Traversal | Reject; never write outside root |
| `.hidden` | POSIX hidden convention, not access control | Explicit display policy; never treat as private |
| `a\u202Eb.pdf` | Bidirectional control misleads display | Reject/safe-display per policy |
| Extremely long names | OS component/path limits or object key byte limits | Controlled validation error |
| Whitespace-only names | Useless; prone to trimming/collisions | Reject with clear domain message |
| NFD/NFC variants | Identical glyph, different bytes | Separate display/physical identity; normalize per policy |

Windows reserved names carry many subtleties (case-insensitivity, extensions, even certain Unicode superscript digits in device-name parsing); the service's primary defense is **not using user filenames** to construct paths, rather than trying to build one regex to cure every platform quirk.

### 13.2. Long Paths and Network Paths

Windows long-path support can depend on OS settings, process manifests, and APIs; POSIX has filesystem limits; UNC paths `\\\\server\\share` have distinct semantics. If a **trusted admin config** points the storage root to a network share, test mount availability and permissions; **never accept UNC paths from HTTP clients** to read files. Remote object storage also has key naming and API availability semantics distinct from network mounts.

### 13.3. A Three-Layer Filename Policy

1. **Input validation:** non-null/non-empty within length limits; no control chars, separators, or invalid characters per display policy.
2. **Display representation:** store consistent Unicode normalization; escape properly in HTML, HTTP headers, and UIs.
3. **Storage identity:** purely server-generated; never equated with display name.

A test can accept display name `Hóa đơn.pdf` while storing under key `tenant-A/.../att-UUID`. Supporting Unicode does not force the physical filesystem to use that string.

## 14. Container UID/GID, Docker Volumes, and CI Permissions

A Spring Boot container may run under a non-root UID while the mounted directory was created by the host or an init container with a different owner. `/app/uploads` exists, yet `Files.write(...)` throws `AccessDeniedException`.

```mermaid
flowchart LR
    HOST["Host / CI runner filesystem"] --> VOL["Bind mount / Docker volume"]
    VOL --> APP["Spring Boot container UID 10001"]
    APP --> DIR["/app/uploads"]
    DIR --> META[("PostgreSQL attachment metadata")]
```

### 14.1. Process Privileges Are Not Just Directory Mode Bits

Tests running in a developer's JVM may write freely while the application container **fails** due to UID/GID or volume ownership mismatches. Conversely, CI containers running as `root` can make permission tests **falsely green**: root bypasses many mode checks and misrepresents non-root production identities.

### 14.2. How to Test Properly

1. Run the application or test worker under a **production-like UID/GID** when permissions are in scope.
2. Mount a dedicated test storage volume with realistic owner/mode settings.
3. Verify create/read/delete succeeds under the app identity.
4. Create a **test-controlled** directory/file denying permissions to that identity and assert the service maps the failure intentionally.
5. Inspect committed metadata to confirm no `AVAILABLE` record is created when the write is denied.
6. Clean up with an authorized identity—never run `chmod -R 777` to silence errors.

### 14.3. POSIX Ownership and Security Contexts

On Linux, `chown`, `chmod`, supplemental groups, umask, sticky bits, and default ACLs all affect access. SELinux/AppArmor or Kubernetes `securityContext`/`fsGroup` can also restrict writes. Local `@TempDir` tests on a host **do not test** deployment volume/UID rules. For Kubernetes/PVCs, run integration/deployment tests in a properly provisioned environment rather than calling local Docker tests proof of production PVC behavior.

### 14.4. Signs of Broken Test Fixture Setup

```text
AccessDeniedException: /app/uploads/att-123.bin
```

This may indicate an unprovisioned directory, wrong process UID, read-only filesystem, or an intentional restriction. Never assume it is a bug in `Files.write`. Safe diagnostics include effective UID/process identity, sanitized mount path, directory permissions (without dumping file contents), expected owner, and exception type.

## 15. Application Permissions: Ownership, Tenant Isolation, and Preventing IDOR/BOLA

Object keys are not authentication or authorization. If user A learns user B's attachment ID, the backend must still block access.

### 15.1. Proper Authorization Chain

```text
GET /orders/{orderId}/attachments/{attachmentId}
    -> authenticate JWT/session
    -> verify tenant and order ownership
    -> find attachment row scoped by tenant/order
    -> get storageKey from trusted metadata
    -> fetch object bytes
    -> return authorized response
```

Anti-pattern:

```java
@GetMapping("/attachments/{id}")
byte[] download(@PathVariable String id) {
    return Files.readAllBytes(storageRoot.resolve(id));
}
```

This anti-pattern skips authorization, metadata lookup, and validation. An opaque ID does not stop an attacker who extracts a valid ID from logs or leaks. Better pattern: `attachmentRepository.findByIdAndTenantIdAndOrderId(...)` after verifying the principal, passing only the **server-managed storage key** to the adapter.

### 15.2. Attachment API Permission Matrix

| Principal | Attachment | Operation | Expectation |
| --- | --- | --- | --- |
| Anonymous | Any | GET | 401 when endpoint requires authentication |
| Tenant A / customer A | Order A's file | GET | 200 and exact bytes |
| Tenant B / customer B | Order A's file | GET | 403 or 404 per anti-enumeration policy |
| Tenant A lacking upload permission | Order A | POST multipart | 403, no object created |
| Tenant A / customer A | B's file | DELETE | Forbidden/404; B's file remains intact |
| Scoped support agent | File within support scope | GET | Per policy/tenant limits |
| Service worker | Object for assigned job | Read/write | Strictly within service permissions |

### 15.3. Negative Assertions Must Check Real Storage

A `403` test should assert **the original object was not deleted or overwritten**, metadata stayed unchanged, and no unauthorized business event was published. If an endpoint checks permissions **after** creating a temporary upload file, tests must confirm temp cleanup; an `ACCESS_DENIED` audit log is an expected valid side effect, distinct from forbidden business writes.

## 16. Object Storage Differs from Local Filesystems: Buckets, Keys, Prefixes, and IAM

S3-compatible storage organizes objects by **bucket + key**, without a true POSIX directory tree. The key `tenant-A/orders/42/att-1` uses `/` by convention, yet `../` is usually just characters in a **key string** rather than traversing parent directories like a filesystem. Still, `..` remains dangerous if keys pass through URLs, proxies, other SDKs, or are synced down to a local disk; enforce clean keys and never take arbitrary keys from clients.

### 16.1. Naming for Object Storage

```text
bucket:   order-attachments-it-<runId>
key:      v1/tenant-A/orders/order-42/attachments/att-2bc4
metadata: originalFilename, mediaType, sha256, contentLength
```

**Do not embed secrets or unnecessary PII in keys or bucket names**: keys frequently appear in access logs, billing records, and request traces. Buckets carry DNS, region, and provider naming rules; if creating per-test buckets, weigh speed, quotas, and cleanup—or use **per-run prefixes** in a managed disposable bucket.

### 16.2. IAM Policies and App-Level Ownership

| Check | Example Permission | Scope Protected |
| --- | --- | --- |
| Object storage principal | `PutObject` on test prefix | Provider workload access |
| Object storage principal | `GetObject` on properly namespaced object key | Storage identity |
| Object storage principal | No `DeleteBucket` on shared buckets | Limits blast radius |
| Spring API security | Tenant A cannot read attachment B | End-user authorization |
| Presigned URL | GET specific object, short expiry | Time-bounded capability URL |

A service role permitted `GetObject` across an entire bucket **does not** replace tenant checks in the API. Conversely, strict API authorization cannot save leaked storage credentials or a misconfigured public bucket. Test both boundaries when in scope.

### 16.3. 403 and 404 for Missing Objects

With S3-like APIs, reading a nonexistent object can return `404 NoSuchKey` or `403 AccessDenied` depending on `ListBucket` permissions and provider behavior. Never assert **missing objects always return 404**. Distinguish true absence, invalid credentials, and wrong bucket/key using provider error codes, permissions, and metadata.

### 16.4. Presigned URLs, Key Encoding, and TTL

Presigned URLs sign **the exact HTTP method, bucket/key, headers, and expiry** per contract. Never alter percent-encoding or decode and re-encode URLs arbitrarily, as doing so invalidates signatures. Before issuing a URL to user B, the API must verify tenant ownership; once issued, a presigned URL is a shareable capability until expiry.

A test can verify:

1. Tenant A requests a presigned GET for A's attachment.
2. The URL downloads exact bytes within the TTL.
3. Tenant B requests a URL for A's attachment → denied.
4. After expiry (using an appropriate test clock/policy), the provider rejects the URL.
5. The URL does not accidentally sign `PUT` when the contract allows only `GET`.

Testing against MinIO or an S3-compatible emulator proves the emulator's behavior, **not** specific AWS IAM/KMS/bucket policies when production runs on AWS.

### 16.5. Object Versioning and Deletion

In a versioned bucket, `DELETE` may insert a **delete marker** instead of erasing physical versions. Tests must not infer from `GET` returning 404 that all historical versions are gone. For GDPR or data retention requirements, implement version/lifecycle cleanup policies and test in a real versioning-capable environment; do not extrapolate from local disk file deletions.

## 17. S3-Like Consistency, Retries, and Business-Level Proof

Object storage consistency guarantees vary by provider and operation. Modern Amazon S3 provides strong read-after-write consistency for object PUT/DELETE/LIST per service docs, yet **you must not automatically extrapolate that guarantee** to every S3-compatible implementation, CDN/cache, presigned proxy, or asynchronous replication layer.

### 17.1. Never Base Tests on "Waiting Long Enough"

If the storage adapter contract promises `put` visibility on immediate `get`, integration tests should:

- Upload the object and await the successful response/SDK future.
- Fetch the object via the **same provider/endpoint** and verify bytes/hash.
- Assert `AVAILABLE` metadata is never exposed prematurely.
- If the system uses an async pipeline or quarantine, wait for state transitions via bounded polling per contract.

Never slap `Thread.sleep(3000)` on tests as a cure-all for stale reads; it hides root causes and slows CI.

### 17.2. Testing Retries with Uncertain Outcomes

During a write timeout, the provider may have persisted the object while the response to the client was lost. Retrying `PUT` on the same key depends on conditional requests, versioning, and overwrite semantics. Naming keys by attachment ID plus deterministic content/versions aids reconciliation, though it alone does not prevent writing two versions.

Tests must reconcile:

| Client Observes | Provider May Have | What to Do |
| --- | --- | --- |
| Upload success | Object saved | Read-back/checksum |
| Connect failure before send | Nothing at destination | Bounded retry |
| Response timeout after PUT | May already be written | HEAD/GET/version check, idempotency |
| Conditional PUT conflict | Key already exists | Inspect owner/hash/version per policy |
| DELETE timeout | Object may be deleted or remain | Reconcile state; assume neither success nor failure |

### 17.3. ETag, Checksums, and Encryption

When buckets use multipart uploads or encryption, ETag is not guaranteed to be the content MD5. If data integrity is required, use contract-defined checksums (SHA-256 over bytes or provider checksum APIs) and verify on download. KMS key policies and encryption-at-rest can also affect `PutObject`/`GetObject`; emulators do not necessarily reproduce full cloud KMS authorization.

## 18. Designing `StoragePort` to Test Filesystems and Object Stores Under One Contract

Decouple the attachment domain from local filesystem vs. S3-compatible adapter choices:

```java
public interface StoragePort {
    StoredObject put(
        StorageKey key,
        InputStream source,
        long expectedSize,
        String contentType
    ) throws IOException;

    InputStream get(StorageKey key) throws IOException;
    void delete(StorageKey key) throws IOException;
    boolean exists(StorageKey key) throws IOException;
}

public record StorageKey(String value) {}

public record StoredObject(
    StorageKey key, long sizeBytes, String sha256
) {}
```

This is an **illustrative interface**. `InputStream` ownership and closing rules must be explicit (the caller closes the stream from `get`; decide consistently whether the adapter or caller closes `source` on `put`). For non-blocking WebFlux streaming, define the port around `Flux<DataBuffer>` or reactive resources—never wrap blocking filesystem I/O directly on Netty event-loop threads.

### 18.1. Shared Invariants for Every Adapter

- `put` prevents untrusted storage keys from escaping the namespace.
- Keys enforce unique/conditional create semantics per policy.
- If `put` returns success, bytes read back with matching checksum and size.
- If `put` fails mid-way, no incomplete `AVAILABLE` object is published.
- `get` on a missing key maps to domain not-found per provider classification.
- `delete` deletes only in-scope keys with clear idempotent semantics.
- Only storage-authorized code touches the provider; end-user authorization runs earlier in the API/domain layer.

### 18.2. Contract Tests Runnable Against Both Adapters

A contract suite using an abstract base class or parameterized harness:

```java
abstract class StorageContractTest {
    abstract StoragePort storage();
    abstract StorageKey freshKey();

    @Test
    void putThenGetReturnsIdenticalBytes() throws Exception {
        byte[] data = {
            0, 1, 2, 10, 13, (byte) 0x80, (byte) 0xFF
        };
        StorageKey key = freshKey();

        try (InputStream source = new ByteArrayInputStream(data)) {
            StoredObject stored = storage().put(
                key,
                source,
                data.length,
                "application/octet-stream"
            );
            assertThat(stored.sizeBytes()).isEqualTo(data.length);
        }

        try (InputStream actual = storage().get(key)) {
            assertThat(actual.readAllBytes()).containsExactly(data);
        }
    }
}
```

In real suites, one subclass provides a local file adapter over `@TempDir` and another provides an S3 adapter against a MinIO container; `freshKey` generates fresh namespaces/keys. When `put` does not take ownership of `InputStream`, caller-side try-with-resources as shown is appropriate. Add negative contract tests for missing keys, duplicate keys, oversized streams, partially failed writes, and scope isolation.

## 19. JUnit 5 `@TempDir`: Real Local Filesystem Testing Inside a Sandbox

JUnit Jupiter's `@TempDir` provisions a temporary directory scoped to a test class or method. It is a **real filesystem** capable of testing byte reads/writes and renames/deletes, yet does not fully represent Docker bind mounts, Windows ACLs, or cloud IAM.

### 19.1. Local Round-Trip Test

```java
class LocalAttachmentStorageIT {

    @TempDir
    Path tempRoot;

    @Test
    void givenBinaryData_whenWriting_thenReadBackSameBytes()
            throws Exception {
        Path uploads = Files.createDirectory(
            tempRoot.resolve("uploads")
        );
        String id = UUID.randomUUID().toString();
        Path output = uploads.resolve(id + ".bin");
        byte[] original = new byte[] {
            0x00, 0x0D, 0x0A, (byte) 0xFF, 0x20
        };

        try (OutputStream stream = Files.newOutputStream(
                output,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            stream.write(original);
        }

        assertThat(output).startsWith(uploads);
        assertThat(Files.readAllBytes(output))
            .containsExactly(original);
        assertThat(Files.size(output))
            .isEqualTo(original.length);
    }
}
```

This verifies Java NIO reading and writing bytes on the test runner's filesystem. Note that AssertJ's `assertThat(output).startsWith(uploads)` may depend on AssertJ version overloads; using `assertThat(output.startsWith(uploads)).isTrue()` avoids overload ambiguity. This test **does not** prove the service API validated names or tenant permissions. When testing a real storage adapter, call the adapter itself rather than calling `Files.write` directly.

### 19.2. Testing Two Files with the Same Display Name

```java
@Test
void sameDisplayNameMustNotOverwriteExistingAttachment() {
    String displayName = "Hóa đơn.pdf";
    String firstId = UUID.randomUUID().toString();
    String secondId = UUID.randomUUID().toString();

    assertThat(firstId).isNotEqualTo(secondId);
    assertThat(displayName).isEqualTo("Hóa đơn.pdf");
    // Create two files via the real adapter.
    // Assert distinct keys and intact bytes for the first file.
}
```

This skeleton **is insufficient** if it stops at UUID assertions. In actual exercises, invoke `storage.put(...)` twice and read back both objects to catch adapters that mistakenly turn `displayName` into the physical path.

### 19.3. Sensitive Edge Cases with `@TempDir`

- Create an `uploads/` directory and a sentinel file **outside `uploads/` yet inside `tempRoot`**.
- Send `../sentinel.txt` to any API/adapter accepting a filename or path.
- Confirm sentinel bytes remain unchanged and no unexpected files appear outside the allowed area.
- Test Unicode names, control chars, empty names, OS-style absolute paths, and doubled separators.
- Test `Files.createSymbolicLink` if supported by the OS; otherwise abort/skip the test with a clear reason.

### 19.4. Cleanup Does Not Automatically Close Open Handles

JUnit cleans up `@TempDir` per lifecycle, yet if a test leaves an open `FileInputStream`, `FileChannel`, mapped buffer, or background worker holding files, teardown can fail—especially on Windows. Use try-with-resources, wait for background processing to become quiescent, and test cleanup under deadlines.

## 20. Safe File Writing: CREATE_NEW, Staging, Checksums, and Rename

A reliable upload pipeline typically looks like:

```mermaid
flowchart LR
    IN["Stream upload"] --> TEMP["Private .part file"]
    TEMP --> HASH["Validate size + SHA-256 + file format"]
    HASH --> MOVE["Finalize object/file"]
    MOVE --> DB[("Commit metadata AVAILABLE")]
    DB --> EV["Publish durable event/outbox"]
```

**Filesystem atomicity** and **PostgreSQL transaction atomicity** are separate. Even an atomic file rename leaves a window where a crash occurs before the DB updates; recovery and cleanup policies are still required.

### 20.1. Pattern for `LocalFileStorage` Writing Inside a Private Root

```java
final class LocalFileStorage {
    private final Path root;

    LocalFileStorage(Path configuredRoot) throws IOException {
        Files.createDirectories(configuredRoot);
        root = configuredRoot.toRealPath();
    }

    Path writeNew(UUID attachmentId, InputStream input)
            throws IOException {
        Path target = root.resolve(attachmentId + ".bin");
        Path staged = Files.createTempFile(
            root,
            ".upload-",
            ".part"
        );
        boolean finalized = false;

        try {
            try (OutputStream out = Files.newOutputStream(
                    staged,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                input.transferTo(out);
            }

            // In practice: verify size, checksum, format,
            // quotas, and virus scan policy before finalizing.
            Files.move(
                staged,
                target,
                StandardCopyOption.ATOMIC_MOVE
            );
            finalized = true;
            return target;
        } finally {
            if (!finalized) {
                Files.deleteIfExists(staged);
            }
        }
    }
}
```

This is an **illustrative skeleton**, not a production-ready secure storage implementation. Gaps to address before real deployment:

- `ATOMIC_MOVE` may be unsupported, throwing `AtomicMoveNotSupportedException`; never silently fall back to non-atomic copy if the contract requires atomic finalization.
- If `target` already exists, `ATOMIC_MOVE` overwrite behavior depends on the provider; **never rely on it as the sole overwrite defense**. Generate collision-resistant keys and use explicit exclusive/conditional creates (DB uniqueness, `CREATE_NEW`, provider preconditions) where strong guarantees are needed.
- Total bytes are unbounded; `transferTo` can write until the disk fills. Enforce bounded streams/counters and reject before publication.
- Missing content validation, checksums, encryption, auditing, file permission modes, fsync/durability, and symlink-resistant directory descriptors.
- `root` is resolved via `toRealPath()` only at startup; if another actor mutates the directory tree at runtime, TOCTOU risks remain.
- Staged filenames would be visible if anyone else can list `root`; keep the storage root strictly private.
- Caller retains ownership of `InputStream` in this snippet; decide closing responsibilities explicitly in API design.

### 20.2. Atomic Rename Is Not a Durable Commit

An atomic rename makes the file appear whole at `target` per provider semantics, yet surviving power loss or filesystem crashes may require explicit flushing/syncing of file data and directory metadata depending on OS and filesystem. Java `Files.move(ATOMIC_MOVE)` **does not promise full durable fsync**. Process kill/restart tests are not equivalent to power-loss durability tests.

### 20.3. `CREATE_NEW` Is Safer Than Check-Then-Create

Anti-pattern:

```java
if (!Files.exists(target)) {
    Files.write(target, bytes);
}
```

Two concurrent requests can both observe the file missing and both write to it. `Files.newOutputStream(target, CREATE_NEW, WRITE)` performs an atomic create-if-absent at the destination entry per provider semantics; still, if writing fails mid-way, a partial file can remain. Clean up failures, never commit `AVAILABLE` metadata, and never delete another thread's file when `CREATE_NEW` rejects with already-exists.

### 20.4. Concurrency and Partial File Visibility

If a download API reads a file while it is still being written, callers receive truncated content. Stage uploads outside the publication path, finalize, commit metadata, and serve only `AVAILABLE` rows. For huge files, test stream cancellation, out-of-space errors, and mid-copy process crashes; assert temp objects are never published, cleanup/reapers remove them, and no bogus business events are emitted.

## 21. Spring Boot HTTP Integration: Real Uploads Checking Both Database and Storage

`MockMvc`/controller slice tests check multipart binding and validation **in a mock servlet environment**. To verify real HTTP sockets, multipart parsers, security filters, and actual storage endpoints, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` with a real HTTP client.

### 21.1. Configuring an Owned Test Storage Root

The suite must point `app.storage.root` to a dedicated temporary directory and ensure it outlives Spring TestContext caching. Use a class-level JUnit fixture or bootstrap helper creating the temp dir with `@DynamicPropertySource`, cleaning up once the context is done; never reference an instance `@TempDir` field from a static `@DynamicPropertySource` assuming it is already initialized.

When also using a PostgreSQL Testcontainer, register both `spring.datasource.*` and the storage root against the **effective configuration**. Never let an integration profile accidentally target `/srv/uploads` on a shared CI host.

### 21.2. HTTP Multipart Test with `TestRestTemplate`

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class AttachmentUploadHttpIT {

    @Autowired
    TestRestTemplate http;

    @Autowired
    AttachmentTestFixtures fixtures;

    @Test
    void uploadThenDownloadPreservesBytesAndMetadata() {
        String orderId = fixtures.createCommittedOrder("tenant-A");
        String accessToken = fixtures.customerToken("tenant-A");
        byte[] original = fixtures.validPdfBytes();

        ByteArrayResource part = new ByteArrayResource(original) {
            @Override
            public String getFilename() {
                return "Hóa đơn tháng 12.pdf";
            }
        };

        MultiValueMap<String, Object> body =
            new LinkedMultiValueMap<>();
        body.add("file", part);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);
        headers.setBearerAuth(accessToken);

        ResponseEntity<UploadResponse> uploaded =
            http.exchange(
                "/orders/" + orderId + "/attachments",
                HttpMethod.POST,
                new HttpEntity<>(body, headers),
                UploadResponse.class
            );

        assertThat(uploaded.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        UploadResponse response =
            Objects.requireNonNull(uploaded.getBody());
        fixtures.assertCommittedMetadataAndStoredBytes(
            response.attachmentId(),
            "tenant-A",
            original
        );

        HttpHeaders getHeaders = new HttpHeaders();
        getHeaders.setBearerAuth(accessToken);
        ResponseEntity<byte[]> downloaded = http.exchange(
            "/orders/" + orderId
                + "/attachments/" + response.attachmentId(),
            HttpMethod.GET,
            new HttpEntity<Void>(getHeaders),
            byte[].class
        );

        assertThat(downloaded.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(downloaded.getBody())
            .containsExactly(original);
    }
}
```

**This sample depends on application-specific types** rather than running standalone: `AttachmentTestFixtures`, `UploadResponse`, valid PDF fixtures, test JWT issuer, PostgreSQL Testcontainer, and storage root setup must be implemented. `ByteArrayResource.getFilename()` supplies the filename to the multipart converter. If the app requires part-level `Content-Type: application/pdf`, wrap `ByteArrayResource` in an `HttpEntity` carrying part headers instead of setting only the top-level request content type.

### 21.3. Assertions Beyond Status Codes

After upload:

- Database row holds the right `tenantId`/order and a server-generated storage key without `Hóa đơn...` when display names are separated.
- Stored file/object matches the original bytes' size and hash.
- Storage key contains no `../` or absolute paths.
- HTTP download returns exact binary bytes, `Content-Type`, and `Content-Disposition` per contract.
- Tenant B cannot download tenant A's attachment ID.
- If async malware scanning/outbox is used, `READY`/`AVAILABLE` occurs only after storage verification succeeds.

### 21.4. `MockMultipartFile` Still Has Its Place

`MockMultipartFile` with `MockMvc` works well for fast request-binding, validation, and error-mapping checks. It does not exercise HTTP sockets, proxy limits, or transport disconnects. When claiming "uploads went over a real network to Spring Boot," use `TestRestTemplate`, `RestClient`, or `WebTestClient` bound to the server rather than `MockMvc` alone.

## 22. Testcontainers with S3-Compatible Storage: MinIO Is a Test Dependency, Not AWS

When production uses the AWS S3 API, running an S3-compatible server like MinIO in Testcontainers lets tests exercise HTTP SDK behavior, bucket/object CRUD, metadata, key encoding, authentication, and byte read-backs without hitting a real cloud account.

### 22.1. MinIO Container Setup

```java
@Testcontainers
class S3CompatibleStorageIT {

    private static final String TEST_ACCESS_KEY = "itaccess";
    private static final String TEST_SECRET_KEY =
        "it-secret-" + UUID.randomUUID();

    @Container
    static final GenericContainer<?> MINIO =
        new GenericContainer<>(
            DockerImageName.parse(
                "minio/minio:RELEASE.2024-08-03T04-33-23Z"
            )
        )
            .withEnv("MINIO_ROOT_USER", TEST_ACCESS_KEY)
            .withEnv("MINIO_ROOT_PASSWORD", TEST_SECRET_KEY)
            .withExposedPorts(9000)
            .withCommand(
                "server", "/data", "--console-address", ":9001"
            )
            .waitingFor(
                Wait.forHttp("/minio/health/ready")
                    .forPort(9000)
            );

    static S3Client s3;
    static String bucket;

    @BeforeAll
    static void connect() {
        String endpoint = "http://" + MINIO.getHost()
            + ":" + MINIO.getMappedPort(9000);

        s3 = S3Client.builder()
            .endpointOverride(URI.create(endpoint))
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(
                        TEST_ACCESS_KEY, TEST_SECRET_KEY
                    )
                )
            )
            .region(Region.US_EAST_1)
            .serviceConfiguration(
                S3Configuration.builder()
                    .pathStyleAccessEnabled(true)
                    .build()
            )
            .build();

        bucket = "attachments-it-"
            + UUID.randomUUID().toString().replace("-", "");
        s3.createBucket(b -> b.bucket(bucket));
    }

    @AfterAll
    static void closeClient() {
        if (s3 != null) s3.close();
    }
}
```

This snippet uses AWS SDK for Java **v2**, JUnit Jupiter, and Testcontainers. Pin the image tag according to your project's allowlist/version policy and verify availability in CI's registry; Testcontainers APIs and image tags evolve over time. This MinIO instance is disposable with synthetic test-only credentials; if tests upload many objects, clean up owned keys/buckets or simply dispose of the container.

### 22.2. Writing and Reading Real Unicode Keys

```java
@Test
void putThenGetPreservesBytesForUnicodeObjectKey() {
    String key = "v1/tenant-it/"
        + UUID.randomUUID()
        + "/Hóa-đơn-📄.txt";
    byte[] bytes = "Đã thanh toán\n"
        .getBytes(StandardCharsets.UTF_8);

    s3.putObject(
        PutObjectRequest.builder()
            .bucket(bucket)
            .key(key)
            .contentType("text/plain; charset=UTF-8")
            .build(),
        RequestBody.fromBytes(bytes)
    );

    ResponseBytes<GetObjectResponse> downloaded =
        s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .build()
        );

    assertThat(downloaded.asByteArray())
        .containsExactly(bytes);
}
```

This test proves the SDK and provider emulator store and return exact bytes for a Unicode key. **It does not mean production should place original filenames into storage keys**: with a server-generated ASCII key policy, test Unicode in **metadata/display filenames** and keep object keys following internal rules. This Unicode key example illustrates SDK encoding behavior.

### 22.3. Authorization Failures Must Use Real Principals

An S3 mock programmed to return HTTP 403 tests adapter error mapping, **not IAM policies**. To verify S3-compatible account scoping:

1. Provision a credential permitted `PutObject`/`GetObject` on a test prefix.
2. Provision another credential lacking access to that prefix or bucket.
3. Send requests using **two clients with distinct credentials**.
4. Assert allowed/denied outcomes using provider-specific errors.
5. If production relies on AWS IAM/KMS/bucket policies, supplement with controlled cloud sandbox smoke/contract tests; MinIO ACLs do not always mirror full AWS IAM.

### 22.4. Host JVM S3 Endpoint Differs from Containerized Apps

`MINIO.getHost()`/`getMappedPort(9000)` works for a JVM **running on the host**. If the Spring Boot app itself starts inside another Testcontainer, it cannot reach `localhost:<mappedPort>` the same way. In that topology, use Docker network aliases + internal container ports or proper network routing, and verify the actual endpoint used by the SDK.

## 23. ZIP/TAR Extraction: Path Traversal from Inside an Archive

Even if the outer ZIP filename was replaced with a UUID, entries **inside the archive** can contain traversal paths:

```text
safe/report.txt
../outside.txt
safe/../../config/app.properties
\\absolute-on-windows.txt
C:\\temp\\outside.txt
```

Whenever an app unpacks user-supplied ZIP/TAR files, validate **every entry path**, not just the outer archive filename. This vulnerability is known as **Zip Slip**; archives can also carry symlink/hardlink metadata, sparse files, huge entry counts, extreme uncompressed sizes, and nested archives.

### 23.1. Lexical Containment Check per Entry

```java
Path extractRoot = Files.createTempDirectory(
    "extract-it-"
).toRealPath();

try (ZipInputStream zip = new ZipInputStream(inputStream)) {
    ZipEntry entry;
    while ((entry = zip.getNextEntry()) != null) {
        String name = entry.getName();
        if (name.startsWith("/")
                || name.startsWith("\\\\")
                || name.indexOf('\0') >= 0
                || name.contains(":")) {
            throw new IOException("Unsafe archive entry");
        }

        String portable = name.replace('\\', '/');
        Path relative = Path.of(portable);
        Path target = extractRoot
            .resolve(relative)
            .normalize();

        if (relative.isAbsolute()
                || !target.startsWith(extractRoot)) {
            throw new IOException("Archive path traversal");
        }

        if (entry.isDirectory()) {
            Files.createDirectories(target);
        } else {
            Files.createDirectories(target.getParent());
            try (OutputStream out = Files.newOutputStream(
                    target,
                    StandardOpenOption.CREATE_NEW)) {
                zip.transferTo(out);
            }
        }
        zip.closeEntry();
    }
}
```

This is a **starting example to illustrate Zip Slip detection**, not a complete safe extractor:

- Lacks limits on entry count, total uncompressed bytes, compression ratio, nested archives, and CPU/execution time.
- Does not address symlinks/hardlinks/reparse points or pre-existing entries planted by an adversary.
- `ZipInputStream.transferTo(out)` reads to the current entry's EOF per implementation, yet you still must **count actual bytes** to stop zip bombs; never trust `ZipEntry.getSize()`, which can be `-1` or forged metadata.
- Lacks `extractRoot` cleanup on failure and handling for duplicate entry names or Unicode normalization collisions.
- Archive extractors capable of creating symlinks/hardlinks must explicitly reject or handle them safely, especially for TAR.
- `Files.createDirectories(target.getParent())` can traverse a symlink inside the tree if an adversary can mutate the filesystem; extract only into a **private, empty root** and use secure descriptor-based APIs when the threat model demands it.

Do not use the snippet above as a production-ready extractor for untrusted archives. Tests should place a sentinel outside `extractRoot` yet inside `@TempDir`, verify it remains untouched, and verify staging cleanup when extraction is rejected.

### 23.2. Archive Entry Matrix

| Entry | Test Expectation |
| --- | --- |
| `docs/report.txt` | Valid if nested paths are permitted |
| `../sentinel.txt` | Reject |
| `docs/../../sentinel.txt` | Reject |
| `C:\\outside.txt` | Reject per portable policy |
| `/absolute.txt` | Reject |
| Two entries resolving to same normalized path | Reject/conflict per policy |
| Entries differing only in NFD/NFC | Explicit collision policy |
| Symlink entry pointing outside | Reject or handle via safe isolated strategy |
| 10,000 1-byte entries | Resource limits enforced per policy |
| Zip bomb expanding massively | Stop before quota, clean up |

### 23.3. Test Archive Extraction Without Crashing CI Runners

Never target paths outside the sandbox or generate real multi-GB zip bombs on CI. Craft archives with **declared sizes/entry counts** or bounded streams triggering quota limits at KB–MB scales, asserting the bounded extractor halts cleanly. Never write arbitrarily to shared `/tmp` when JUnit `@TempDir` works.

## 24. Metadata Transactions and Storage Writes Are Not One ACID Transaction

PostgreSQL and filesystem/S3-compatible object storage do not form a distributed transaction automatically. Under `@Transactional` on a Spring service, only database operations managed by the transaction manager commit or roll back; `Files.write` and `s3.putObject` do not roll back automatically.

```mermaid
sequenceDiagram
    participant API as Attachment API
    participant DB as PostgreSQL
    participant ST as File/Object storage
    API->>DB: INSERT attachment PENDING
    DB-->>API: Commit PENDING
    API->>ST: PUT object bytes
    ST-->>API: Stored successfully
    API->>DB: UPDATE attachment AVAILABLE
    DB-->>API: Commit AVAILABLE
```

### 24.1. Recoverable State Machine

```mermaid
flowchart LR
    NEW["NEW"] --> P["PENDING_UPLOAD"]
    P -->|Stored + validated| A["AVAILABLE"]
    P -->|Timeout/error| F["FAILED / RETRYABLE"]
    A -->|Delete requested| D["DELETE_PENDING"]
    D -->|Object deleted + metadata updated| DEL["DELETED"]
    F -->|Safe retry / reconciliation| P
```

Product states and transitions may vary, yet **durable metadata** is essential to track unfinished objects and cleanup ownership. Never publish `AVAILABLE` just because a DB insert succeeded before object PUT completed.

### 24.2. Crash Window Matrix

| When Crash / Timeout Occurs | DB State | Storage State | Recovery Test Needed |
| --- | --- | --- | --- |
| Before DB PENDING commit | No attachment | No object if PUT has not run | No orphan created |
| After PENDING commit, before PUT | PENDING | No object | Retry or mark failed |
| Mid-upload of local `.part` | PENDING | Partial temp file | Clean up/quarantine without publishing |
| After PUT succeeds, before AVAILABLE commit | PENDING | Object may exist | Reconcile without creating duplicate object |
| After AVAILABLE commit, before HTTP 201 response | AVAILABLE | Object exists | Client retries via operation ID/idempotency |
| DELETE storage fails | DELETE_PENDING | Object may remain | Retry delete per policy |
| After DELETE storage, before DB DELETED commit | DELETE_PENDING | Object gone | Idempotent finalization |

### 24.3. Side Effects via Kafka / Outbox

When emitting `attachment.created` for scan/thumbnail workers, publish only after the appropriate state or record an **outbox event** in the same DB transaction as the state transition. Kafka producer acknowledgments do not prove scanning or thumbnailing completed; workers can restart and events can redeliver, so consumers must be idempotent by attachment ID and version.

### 24.4. Lost 201 Response After Commit

Clients can time out after the object is saved and metadata commits as `AVAILABLE`. If a retry creates a fresh UUID, the system winds up with two identical attachments. Design an **idempotency key / operation ID** for the logical upload operation when retries are supported, backed by a DB unique constraint tied to the same attachment ID. Never use content SHA-256 as the default dedupe identity when different users or tenants intentionally upload identical content with separate permissions.

### 24.5. Tests Must Assert More Than Row Existence

An `AVAILABLE` row whose `storageKey` does not exist is an inconsistency. An existing object with no matching row is an orphan. Full-flow tests verify both stores and test cleanup/recovery after faults—never relying on a JUnit `@Transactional` thread to roll back files or objects written by an HTTP server thread.

## 25. Streaming Failures, Disk Full, Permission Denied, and Cancellation

During an upload stream, faults can strike **before the request**, **mid-copy**, **after bytes are written**, or **after metadata commits**.

| Fault | Symptom | Invariant to Preserve |
| --- | --- | --- |
| Client disconnects mid-multipart | EOF/broken pipe/cancel on server | No truncated `AVAILABLE` object |
| Request exceeds max upload size | 413/validation error per contract | No downloadable temp file remains |
| Disk full / no space | `IOException` | Metadata `FAILED`/`RETRYABLE`; partial cleaned up |
| Permission denied | `AccessDeniedException` | Never bypass via admin mode; never commit `AVAILABLE` |
| File already exists | `FileAlreadyExistsException`/conflict | Never overwrite existing file |
| S3 PUT times out after provider commit | Unknown outcome | HEAD/GET/reconcile by key and checksum |
| Storage returns 503 | Transient dependency failure | Bounded retry with stable operation key |
| S3 AccessDenied | IAM/bucket policy mismatch | Never retry forever like a transient 503 |
| PostgreSQL commit fails after storage PUT | Orphan object | Owner-scoped cleanup/recovery job |
| Background scanner fails | Unapproved file | `QUARANTINE`/`FAILED`; never expose as `AVAILABLE` |

### 25.1. Testing an InputStream That Intentionally Fails Mid-Way

```java
final class FailingInputStream extends InputStream {
    private int emitted;
    private final int failAfter;

    FailingInputStream(int failAfter) {
        this.failAfter = failAfter;
    }

    @Override
    public int read() throws IOException {
        if (emitted >= failAfter) {
            throw new IOException("Injected read failure");
        }
        emitted++;
        return 'x';
    }
}
```

In a storage-adapter integration test:

```java
@Test
void interruptedSourceMustNotPublishAvailableObject() {
    StorageKey key = freshKey();
    assertThatThrownBy(() ->
        storage.put(
            key,
            new FailingInputStream(128),
            2048,
            "application/octet-stream"
        )
    ).isInstanceOf(IOException.class);

    assertThat(storage.exists(key)).isFalse();
}
```

This is a **sample contract test**; `storage` and key helpers must target the real adapter. When an adapter writes to a separate staging object, temporary artifacts may still need cleanup, yet the **public final key** must remain unavailable. On certain S3 upload paths, an aborted or uncompleted multipart upload can leave parts needing abort/garbage collection; `exists(finalKey)=false` alone does not prove zero leftover multipart state.

### 25.2. Simulate Disk Full Without Breaking the CI Host

Never actually fill a shared CI agent's filesystem. Use a fault-injecting storage adapter or writable channel that throws `IOException` after N bytes to verify cleanup/policies, plus a separate deployment test against a capped volume/quota if OS-level `ENOSPC` verification is needed. Confine quotas to disposable containers/volumes rather than starving host resources.

### 25.3. Cancellation Testing Has Two Sides

A client `cancel`/disconnect does not automatically abort an upload already committed on the server. In reactive uploads, cancellation closes downstream subscriptions while a storage adapter may still be executing blocking I/O on another scheduler. If the requirement demands cleaning up partial uploads, tests must observe **server cleanup** and metadata state, not only that the client cancel method returned.

## 26. Designing Permission and File-Error Tests Around Reliable Boundaries

To test access control, distinguish **OS file permission errors** from **API authorization errors** and **object-store IAM errors**. An `AccessDeniedException` when Java opens a file is different evidence from an HTTP 403 caused by tenant ownership.

### 26.1. Three Kinds of Access Denial

| Boundary | Actor Tested | Signal | Recommended Oracle |
| --- | --- | --- | --- |
| Spring Security / domain | Tenant A/B users | HTTP 401/403/404 per API policy | Status and zero unauthorized committed effects |
| POSIX/Windows filesystem | OS process UID/GID/ACL | `AccessDeniedException` or OS error | Run under real restricted identity; file not written |
| S3-compatible IAM/policy | Storage access key/role | Provider `AccessDenied`/403 | SDK error, provider policy config, object unchanged |

If you test permissions with `Files.setPosixFilePermissions(..., "---------")` while the test JVM runs as `root`, `Files.readAllBytes` may still succeed due to root privileges. Never assert "guaranteed AccessDenied" across every CI OS. Run dedicated non-root containers/runners, or limit the test to a **permissions metadata check** while stating clearly that effective enforcement was not tested.

### 26.2. Verify Read, Write, and Delete Independently

A user or process may be able to read yet not write, write yet not delete (depending on directory permissions), or unlink a directory entry without reading file content. Never collapse everything into one `isReadable` check.

```text
read existing attachment
create new attachment
overwrite existing attachment
rename existing attachment
delete attachment
list directory/prefix
generate presigned URL
```

Each operation carries its own authorization policy; for example, tenant A has `order:read` without `attachment:delete`. If an object-store role allows `PutObject` without `DeleteObject`, run cleanup with a test provisioner or dispose of the container rather than granting wildcard Delete to the application role.

### 26.3. Response Mapping Must Never Leak Internal Paths

```text
Bad:
  HTTP 500:
  "Access denied /var/lib/private/tenant-A/orders/.../file.pdf"

Better:
  HTTP 503 or domain error per contract:
  "Storage is temporarily unavailable"
  Correlation ID: it-...
```

Exact responses depend on exception classification: permission and configuration errors are typically **non-transient** and should not be retried endlessly like an S3 503. Internal logs may capture sanitized path aliases/keys for investigation, yet never return absolute filesystem paths, account secrets, or raw provider credentials to end users.

### 26.4. "Not Found" vs. "Forbidden" in Multi-Tenant APIs

An API may intentionally return `404` when a caller does not own an attachment to hide resource existence. When that is the policy, cross-tenant tests must assert `404` **and zero content leakage** rather than assuming every unauthorized attempt returns `403`. Conversely, missing Bearer tokens should still return `401`—do not map every failure to `404` and mask misconfigurations.

## 27. Test Scenario Matrix for Paths, Encoding, Permissions, and Naming

Each row describes a test to place at the right layer. **Not every row needs a full-stack `@SpringBootTest`**: unit policy tests cover validation, local storage ITs cover file I/O, HTTP ITs cover request binding and security, and container tests cover S3/IAM/volumes.

| ID | Given | When | Then / Evidence |
| --- | --- | --- | --- |
| `PATH01` | Private root + server UUID | Simple file write | File exists under right root; bytes match |
| `PATH02` | Original filename `../outside.txt` | Upload | Reject/ignore unsafe name; outside sentinel unchanged |
| `PATH03` | `..\\outside.txt` | Upload on supported OS | Never escapes sandbox |
| `PATH04` | URL percent-encoded traversal | Call API | Consistent decode/validation; nothing written outside root |
| `PATH05` | Double-encoded traversal | Call API | Cannot bypass via double-decoding |
| `PATH06` | Client absolute path | Upload | Never used as target path |
| `PATH07` | Sibling sharing root string prefix | Resolve path | Path-component containment blocks sibling |
| `PATH08` | Existing symlink pointing outside | Read/write | Rejected per policy; sentinel untouched |
| `PATH09` | Directory swapped between check and use | Controlled concurrency test | Prevents attacker redirect when required by threat model |
| `PATH10` | Current working directory changes | Start app/test | Effective storage root still matches configured path |
| `PATH11` | Tenant A and B share original filename | Concurrent upload | Two storage keys; no overwrite |
| `PATH12` | Intentional duplicate ID | Create target | Atomic conflict; old file unchanged |
| `PATH13` | Extremely long filename | Upload | Controlled validation error; no OS stack trace |
| `NAME01` | `CON.txt` / Windows reserved name | Upload | Independent physical ID; never writes device path |
| `NAME02` | Trailing dot/space in name | Upload | Consistent display policy; no storage identity collision |
| `NAME03` | `Invoice.pdf` / `invoice.pdf` | Upload | No key collision on case-insensitive FS |
| `NAME04` | NFC Unicode filename | Upload/download | Display name matches normalization policy |
| `NAME05` | NFD Unicode looking identical to NFC | Upload/download | Clear collision/comparison policy; no unintended duplicate keys |
| `NAME06` | Emoji/CJK/Vietnamese | Upload | Metadata preserves code points/encoding per policy |
| `NAME07` | Bidi/control char | Upload/download | Rejected/sanitized; no header injection |
| `NAME08` | Two uploads with same name, different bytes | Upload | Never overwrites or wrongly dedupes |
| `ENC01` | Binary bytes containing `0x00`/`0xFF` | Put/get | Exact byte equality |
| `ENC02` | Vietnamese UTF-8 | CSV/text import | Accents and charset parsed accurately |
| `ENC03` | Malformed UTF-8 | Import | Rejected/replaced per declared policy |
| `ENC04` | UTF-8 BOM | Import/export | BOM handled per contract |
| `ENC05` | LF/CRLF | CSV import/export | OS-independent when contract fixes newline |
| `ENC06` | CSV quoted delimiters/newlines | Parse | Accurate records; no naive `split` |
| `ENC07` | Unicode object key | Put/get via MinIO SDK | Proper URL/key encoding; bytes match |
| `HTTP01` | Unicode multipart filename | HTTP socket POST | 201; DB display name and storage key accurate |
| `HTTP02` | Wrong file media type | POST | Policy rejects/scans; never trusts client `Content-Type` |
| `HTTP03` | Download PDF with Unicode filename | GET | Safe `Content-Disposition`; bytes unchanged |
| `HTTP04` | Filename containing CR/LF/quotes | Download | No response splitting or header injection |
| `HTTP05` | Oversized multipart | POST | 413/domain error; no `AVAILABLE` orphan |
| `HTTP06` | Client disconnects mid-stream | POST | Temp cleaned up; no truncated `AVAILABLE` metadata |
| `HTTP07` | Upload OK yet HTTP 201 lost | Retry same operation | No duplicate logical attachments |
| `SEC01` | Anonymous | GET protected attachment | 401 |
| `SEC02` | Tenant A | GET own attachment | 200, exact bytes |
| `SEC03` | Tenant B | GET A's attachment | 403/404 per policy, zero leaks |
| `SEC04` | Tenant B | DELETE A's attachment | Forbidden; A's file intact |
| `SEC05` | Non-root app process | Write allowed volume | Succeeds under UID/GID |
| `SEC06` | App process lacking write permission | Upload | Access denied; DB not `AVAILABLE` |
| `SEC07` | Restricted object-store credential | PUT outside prefix | Provider `AccessDenied`; no overwrite |
| `SEC08` | Presigned GET on own object | Download | Right URL TTL/method/key |
| `SEC09` | Presigned URL request for another tenant | Generate URL | API denies before signing |
| `STORE01` | Local file adapter | Put/get/delete contract | Consistent byte/key semantics |
| `STORE02` | MinIO Testcontainer | Put/get/delete contract | Accurate SDK/client behavior |
| `STORE03` | Missing S3 object, restricted permissions | Get | Distinguishes `NoSuchKey` vs `AccessDenied` |
| `STORE04` | Failed multipart object upload | Abort/cleanup | Incomplete final object never published |
| `STORE05` | Versioned bucket | Delete current version | Delete marker/version semantics per policy |
| `STORE06` | Response timeout after PUT | Retry/reconcile | One logical attachment, accurate data |
| `TX01` | DB PENDING committed, PUT fails | Finalize | Never `AVAILABLE`, retryable state |
| `TX02` | PUT succeeds, DB commit fails | Recovery | Orphan detected and handled |
| `TX03` | AVAILABLE committed, HTTP response lost | Retry | Exact attachment ID/idempotency |
| `TX04` | Storage delete fails | Delete endpoint | `DELETE_PENDING`/retry per policy |
| `ZIP01` | Normal nested ZIP entry | Extract | File under root; checksum matches |
| `ZIP02` | ZIP entry `../../sentinel` | Extract | Rejected; sentinel unchanged |
| `ZIP03` | TAR symlink pointing outside | Extract | Never followed or written outside |
| `ZIP04` | Zip bomb / excessive entries | Extract | Enforces quota, cleans up, never fills disk |
| `CI01` | Windows + POSIX build agents | Run portable filenames | Defined semantics verified |
| `CI02` | Parallel suites sharing backend | Upload same display filename | Never share physical IDs |
| `CI03` | Cached Spring context, stopped container | Start next class | Never reuses stale storage endpoint |
| `CI04` | Test fails mid-stream | Teardown | Temp files, handles, streams cleaned up |
| `CI05` | Test containers use synthetic credentials | Run | Never calls production buckets/endpoints |

### 27.1. Choosing High-Value Tests

Under tight CI budgets, prioritize:

1. **Byte round-trips** across both local and object storage adapters.
2. **Traversal/symlink** protections inside a sandbox preventing writes outside.
3. **Unicode names and normalization/collision** handling without corrupting metadata.
4. **Tenant B blocked from reading/deleting tenant A's objects**, even knowing the attachment ID.
5. **Metadata–storage failure recovery** preventing `AVAILABLE` rows pointing to missing files.
6. **Large/canceled uploads** leaving no partial public objects or leaked resources.
7. **Permissions under non-root identities** when production mounts container volumes.

Follow up with specialized tests for ZIP/TAR, cloud IAM/KMS, presigned URLs, and versioning when actually used by the product.

## 28. Diagnosing Failures Involving Paths, Encoding, or Permissions

```mermaid
flowchart TD
    A["Attachment integration test FAILS"] --> B{"Reached right API and authenticated?"}
    B -->|No| C["Auth/token, HTTP port, proxy, multipart request"]
    B -->|Yes| D{"Metadata valid and authorized?"}
    D -->|No| E["Tenant/order ownership, validation, DB state"]
    D -->|Yes| F{"Real storage write/read succeeded?"}
    F -->|No| G["Effective root/endpoint, UID/GID, IAM, capacity"]
    F -->|Yes| H{"Bytes and encoding match?"}
    H -->|No| I["Charset, BOM, newline, binary->String, headers"]
    H -->|Yes| J{"Lifecycle/cleanup and side effects right?"}
    J -->|No| K["Partial staging, DB commit, outbox, late worker"]
    J -->|Yes| L["PASS within verified scope"]
```

### Case A — Green on Linux, `InvalidPathException` on Windows

Check whether filenames contain `:`, `*`, `?`, `<`, `>`, Windows reserved names, or trailing dots/spaces, and verify whether the app concatenates `originalFilename` into physical paths. Under a sound server-generated ASCII key design, Windows errors on display filenames **should never break physical paths**. Do not blindly add platform-specific skips if the product must run on Windows.

### Case B — Uploading the Same Name Replaces the Old File

Check whether storage paths use `originalFilename` instead of IDs, whether `CREATE`/`TRUNCATE_EXISTING` or default S3 `PutObject` overwrites occur, and whether DB unique constraints or conditional creates exist. Tests must prove the first file's bytes **stay unchanged**, not merely assert two `201` responses.

### Case C — `normalize().startsWith(root)` Passes Yet Writes Outside

A symbolic link, junction, or mount inside `root` may point outside, or a directory changed after validation. Check real paths, parent directory ownership/modes, untrusted path usage, and the TOCTOU threat model. Never just tack on another `normalize()`—it does not resolve symlinks.

### Case D — Vietnamese Name Displays as "HÃ³a Ä‘Æ¡n.pdf"

This classic mojibake means UTF-8 bytes were decoded under another charset in metadata, HTTP headers, or the UI. Check source bytes, database collation/encoding, JSON encoder, `Content-Disposition filename*`, and client decoding. Do not randomly swap charsets until a test with UTF-8 bytes and code point assertions pinpoints the offending layer.

### Case E — PDF Uploads Fine Yet Download Won't Open

Check whether code converts `InputStream` to `String`, normalizes CRLF, truncates at a mismatched `Content-Length`, or flushes/closes streams improperly. Compare SHA-256 and sizes across original, stored, and downloaded bytes. An accurate `Content-Type: application/pdf` cannot rescue corrupted binary bytes.

### Case F — API Returns 403 Yet a New File Appears on the Filesystem

Authorization checks may be running **after** saving temporary files or uploading to the provider, or an error handler maps the error while skipping cleanup. Inspect order of operations, committed metadata, temp artifacts, and durable business events. Auditing `ACCESS_DENIED` is fine, yet unauthorized storage objects must never be published or left behind outside the cleanup contract.

### Case G — Permission Test Passes Locally, Fails in Docker

Compare process UID/GID, container volume ownership, file modes/ACLs, SELinux labels, read-only mounts, and effective storage roots. On Docker Desktop, bind-mount permissions behave differently from native Linux. A `0600` file owned by a host user will not automatically share the container's UID.

### Case H — MinIO Test Passes, AWS Returns `AccessDenied`

Inspect IAM roles/bucket policies, KMS encryption keys, VPC endpoint conditions, bucket locations, allowed prefixes, signed headers, endpoints/regions, and presigned URL policies. MinIO does not emulate every AWS permission or condition; never open wildcard IAM just to turn production green. Run controlled sandbox permission smokes with sanitized logs.

### Case I — S3 HEAD Finds Object Yet Download Returns 404

The HTTP API's metadata lookup may be using a different tenant/order ID, hitting stale CDN/proxy caches, altering key encoding, using a wrong key prefix, or hitting a versioned delete marker. Separate direct provider `GetObject` from API authorization/metadata routing; do not blame eventual consistency when using a strong-consistency provider without evidence.

### Case J — `FileAlreadyExistsException` Appears Randomly in CI

Tests may share fixed keys, leave uncleaned old files, or race two threads creating the same file. Check `runId`, `UUID`, `@TempDir` scope, test parallelism, persistent Docker volumes, and `CREATE_NEW` code. When keys are server-generated, test expected collisions explicitly rather than polluting happy paths.

### Case K — Zip Slip Test Returns 400 Yet Sentinel Was Modified

Validation may run after extraction or inspect only the outer ZIP filename rather than each archive entry. Check entry iteration, normalized path-component containment, symlink handling, staging cleanup, and failed metadata states. Returning 400 is insufficient if side effects happened beforehand; assert exact sentinel bytes.

### Case L — Test Passes Alone, Suite Fails with File Locks

An unclosed `InputStream`, `FileChannel`, memory-mapped buffer, or background worker from an earlier test still holds the handle. Windows surfaces this readily when deleting or renaming open files. Use try-with-resources, wait for workers to become quiescent, avoid shared temp filenames, and never add `Thread.sleep(2000)` to paper over leaks.

### Case M — DB Metadata Says `AVAILABLE` Yet Storage Key Is Missing

Status may have committed before PUT/finalization, the transaction manager does not cover the object store, cleanup fired erroneously, the provider timed out after writing, or CDN/object versions mismatched. Inspect the state machine, outbox/worker logs, object keys, and checksums; inject faults right at the crash window to prove recovery.

### Case N — Two Tenants Share a SHA-256 and Expose Files to Each Other

A content-addressed storage design may deduplicate physical bytes across tenants, yet authorization and reference counting must remain separated. If an API serves objects by public checksum, tenant B can probe tenant A's data. Deduplication tests must preserve distinct tenant ownership/references and never treat a `hash` as an access token.

## 29. CI Strategy and Fixture Isolation for File/Object Storage

| Resource | Possible Leftover State | Isolation Strategy |
| --- | --- | --- |
| JUnit `@TempDir` | Files/handles within method/class | Per-test temp root, close resources |
| Spring `app.storage.root` | Files from cached ApplicationContext | Root lifecycle matches context/test suite |
| Docker bind mount/volume | Ownership/permissions/partial uploads | Disposable volumes, proper UID/GID, cleanup |
| PostgreSQL attachment rows | `AVAILABLE`/`PENDING` metadata | Unique IDs, committed readers, owner-scoped cleanup |
| S3-compatible bucket | Objects/prefixes/versions | Per-run bucket or prefix, exact-key delete/dispose |
| MinIO/S3 SDK client | Connection pool, endpoint/credentials | Close clients; never reuse stopped container endpoints |
| HTTP multipart parser | Temporary spool files | Bounded size, close, cleanup after abort |
| Redis cache | Cached permissions/attachment links | Per-run namespace, TTL/targeted cleanup |
| Kafka/outbox workers | Late thumbnail/scan/upload tasks | Event IDs, quiescence checkpoints, idempotent handlers |
| Security tokens/presigned URLs | Expiry/authorization cache | Synthetic tokens, short TTLs, no secret logs |

### 29.1. Spring Context Caching and Dynamic Paths

Spring TestContext reuses contexts when test configurations match. If class A binds `app.storage.root` to a directory deleted in `@AfterAll`, class B reusing that cached adapter bean writes to a deleted directory or recreates unintended folders. Keep properties/container lifecycles alive at least as long as the cached context; when separate classes need separate paths, differentiate context properties or use controllable adapter fixtures with explicit ownership rather than slapping `@DirtiesContext` on every class indiscriminately.

### 29.2. Cleaning Up When Tests Abort Mid-Way

Never rely solely on `@AfterEach` deleting an uploaded file if a background scanner or consumer still reads it. Sequence:

1. Stop submitting new events or HTTP requests for the test operation.
2. Wait for upload/scan/thumbnail workers to complete or cancel cleanly within a deadline.
3. Assert no partial public state remains and durable metadata is consistent.
4. Close client streams, HTTP connections, and file handles.
5. Delete exact test-owned keys/rows or dispose of dedicated volumes/containers.
6. If an async orphan sweeper exists, wait for or verify cleanup per the state contract.

Test jobs killed mid-flight skip teardown hooks; rely on ephemeral storage namespaces/containers and TTL/run-ID cleanup in shared environments.

### 29.3. CI OS Matrix Helps, Yet Does Not Replace Architecture

If the product deploys strictly on Linux, POSIX + container UID/GID suites carry the highest value; a fast Windows unit suite on portable filename parsers still catches separator/case assumptions. If the product targets Windows/macOS/Linux, run integration smokes on representative OS/FS targets. Never demand macOS normalization behavior from a Linux container and declare cross-platform PASS.

### 29.4. Avoid Destructive Actions on Runners

Never wipe the runner's `/tmp`, never `chmod -R 777` workspaces, never `FLUSHALL` shared Redis, and never delete shared S3 buckets just to clean up one test. Cleanup must accept **exact test-owned roots/prefixes** and assert paths stay inside the sandbox before recursively deleting.

### 29.5. Secret and Log Hygiene

- Never log storage credentials, full presigned URLs, bearer tokens, or private encryption keys.
- Never write PII-bearing binary file contents into CI failure artifacts.
- Log sanitized attachment IDs, tenant aliases, file sizes, checksums, and provider error codes.
- When testing traversal, never print real sensitive host paths; use synthetic sentinels inside `@TempDir`.
- Ensure MinIO/LocalStack test endpoints can never silently fall back to production endpoints on property overrides.

## 30. Graded Practical Exercises

### Exercise A — `@TempDir`, Two Uploads, and Collisions

**Goal:** display names never control physical paths.

1. Instantiate `LocalAttachmentStorage` over JUnit `@TempDir`.
2. Upload two different binary fixtures both with `originalFilename="Hóa đơn.pdf"`.
3. Assert server-generated storage keys differ and both read back exact bytes.
4. Force a physical ID collision; assert `CREATE_NEW`/unique-key policy blocks overwrites.
5. Test filenames `../sentinel.txt`, `..\\sentinel.txt`, empty, control chars, and absolute-looking strings.
6. Assert a sentinel file outside `uploads/` yet inside the test sandbox remains untouched.

**Acceptance:** adapter never builds paths from untrusted filenames, writes nothing outside `root`, and prevents collision overwrites.

### Exercise B — Unicode, Charsets, BOM, and CSV

**Goal:** verify non-ASCII strings and bytes accurately.

- Generate UTF-8 text with Vietnamese, CJK, accented Latin, emoji, and combining marks.
- Create NFC and NFD display filenames; explicitly verify whether metadata normalizes or preserves them.
- Import UTF-8 text and assert code points/records.
- Import malformed UTF-8 and assert rejection if policy is strict.
- Import/export UTF-8 with and without BOM, LF/CRLF, and quoted-newline CSVs.
- Verify `Charset.defaultCharset()` is never used for fixed-contract data.

**Acceptance:** byte-level assertions and NFC/NFD tests exist, not just UI screenshots.

### Exercise C — HTTP Multipart, Metadata, and Download Round-Trip

**Goal:** verify across real network and state.

1. Start Spring Boot on `RANDOM_PORT`.
2. Use a PostgreSQL Testcontainer and an isolated storage root.
3. Send a valid PDF multipart request via `TestRestTemplate` with a valid test JWT.
4. Assert upload status, attachment ID, owner/tenant, and committed metadata.
5. GET download via a real HTTP client and compare exact PDF bytes/hash.
6. Verify `Content-Disposition` with safe Unicode filenames.
7. Test anonymous callers and tenant B; assert `401`/`403`/`404` per policy with zero leaked bytes or side effects.

**Acceptance:** HTTP responses, PostgreSQL state, and filesystem/object bytes stay consistent.

### Exercise D — Symlinks, Zip Slip, and Archive Quotas

**Goal:** prevent path escape inside private extraction roots.

1. Create `@TempDir` with `uploads/` and `sentinel.txt` in the parent sandbox.
2. When supported by OS, create a symlink inside `uploads/` pointing to parent and attempt writes/reads through it.
3. Build a ZIP containing one `../sentinel.txt` entry and one valid entry.
4. Reject unsafe archives before committing metadata and assert the sentinel stays untouched.
5. Test a ZIP exceeding entry-count or expanded-byte quotas at CI-safe sizes.
6. Assert staging cleanup without targeting `/etc` or production directories.

**Acceptance:** nothing writes outside the extraction root and no `AVAILABLE` orphans remain.

### Exercise E — MinIO Testcontainers and Storage Permissions

**Goal:** exercise a real S3-compatible SDK.

1. Start a MinIO container and create a dedicated bucket/prefix.
2. Put/Get non-ASCII bytes and assert checksums.
3. Test Unicode key encoding or verify an ASCII server-generated key policy.
4. Use two differently scoped credentials when testing storage ACL/IAM-like boundaries.
5. Test missing object GET, `AccessDenied`, duplicate keys, and conditional creates where supported.
6. Test presigned URLs for right method/TTL if supported by the adapter.
7. Dispose of containers / clean up exact keys without hitting production cloud.

**Acceptance:** clearly distinguishes MinIO evidence from real AWS IAM/KMS.

### Exercise F — Disk Full/Timeouts and DB–Storage Recovery

**Goal:** never leave `AVAILABLE` pointing to corrupted or missing objects.

- Inject a source `InputStream` throwing `IOException` after 128 bytes; assert the final object is not public.
- Inject `AccessDeniedException` or write faults inside private storage tests.
- Inject a crash/failure after DB `PENDING` commits before object `PUT`.
- Inject a failure after object `PUT` before DB `AVAILABLE` commits.
- Run recovery/sweepers per the state machine and assert no long-lived orphans violate SLAs.
- Simulate a lost HTTP response after `AVAILABLE` commits; retry with the same idempotency key.

**Acceptance:** assertions verify PostgreSQL committed state **and** object/file providers rather than mocked exceptions alone.

### Exercise G — Non-Root Container Permissions

**Goal:** volume permissions match real workloads.

1. Run the app/test container under a configured non-root UID/GID.
2. Mount a test volume with proper ownership/modes and verify create/read/delete.
3. Make a sandbox directory non-writable to that UID and assert permission error mapping.
4. Never mutate shared CI runner roots or workspaces; alter only disposable volumes.
5. Verify file modes/ownership after upload so files are not exposed to unauthorized users.

**Acceptance:** proves permission enforcement under real identities rather than false greens as `root`.

### Exercise H — Investigating Flaky Differences Between Local and CI

Given a suite that occasionally produces duplicate `invoice.pdf` files, `AccessDeniedException` on Windows, and `NoSuchKey` on MinIO:

1. Categorize symptoms into **naming collisions**, **OS permissions/locking**, and **provider object keys**.
2. Log sanitized diagnostics: `testRunId`, `attachmentId`, tenant alias, storage root alias, key, size/hash, and exception type.
3. Inspect threads/concurrency, stale Spring context URLs, dynamic roots, and cleanup races.
4. Add at least three regression tests.
5. Never "fix" by bumping timeouts or loosening permissions broadly.

**Acceptance:** root causes pinpointed at the right layers, isolated fixtures, and deterministic regression tests.

### Self-Check Questions

1. Why must `MultipartFile.getOriginalFilename()` never be used directly to construct paths?
2. How do `Path.normalize()` and `Path.toRealPath()` differ?
3. Why is `path.toString().startsWith(root.toString())` insufficient for containment checks?
4. How can symbolic links or TOCTOU defeat lexical containment?
5. At what level do NFC and NFD names look identical yet differ underneath?
6. Why does `String.length()` not equal UTF-8 byte count?
7. What risks arise from decoding a PDF through `String`?
8. How can BOMs and newlines affect CSV exports and imports?
9. Are HTTP body charsets and `Content-Disposition` filename encodings the same thing?
10. Why is `CON.txt` problematic if used directly as a physical filename on Windows?
11. What race window separates `CREATE_NEW` from `exists()` followed by `write()`?
12. Does `ATOMIC_MOVE` guarantee durability across power loss or prevent overwrites everywhere?
13. Is file mode `0600` enough to stop tenant B from downloading through a buggy API?
14. Why does a permission test running as `root` fail to prove non-root enforcement?
15. Is an object storage `prefix` a real directory that creates IAM isolation automatically?
16. Does S3 ETag always equal the MD5 of file bytes?
17. Why can `GetObject` for a missing key return `403` depending on permissions?
18. Does PostgreSQL `@Transactional` roll back `Files.write` or `s3.putObject`?
19. If object PUT succeeds yet `AVAILABLE` commit fails, what recovery is needed?
20. If a 201 upload response is lost after commit, can retries create duplicate attachments?
21. At which boundary do `MockMvc` multipart tests differ from `TestRestTemplate`?
22. Can Zip Slip still happen even when the outer ZIP filename was replaced with a UUID?
23. What does MinIO Testcontainers prove—and fail to prove—about AWS IAM/KMS?
24. Why must parallel tests use namespaced and test-owned cleanup?

## 31. Pre-Merge Checklist for File and Storage Integration Tests

### 31.1. Paths and Naming

- [ ] Distinguishes `originalFilename`, display name, attachment ID, physical path, object storage key, and HTTP URL.
- [ ] Never passes untrusted original filenames to `resolve()` for reading or writing files.
- [ ] Storage keys are server-generated, unique, stable per logical operation, and clearly namespaced/owned.
- [ ] Rules are defined for renames, duplicate display filenames, collisions, and overwrites/conditional creates.
- [ ] Containment is never checked via `String.startsWith` on raw path strings.
- [ ] Whenever relative paths are accepted, absolute paths, traversal, and portable separators are checked before storage I/O.
- [ ] `normalize()` is not treated as complete protection against symlinks, mounts, or TOCTOU.
- [ ] Storage roots and parent directories have ownership and write modes matching the threat model.
- [ ] Traversal/symlink tests place sentinels **inside the test sandbox**, never touching real sensitive paths.
- [ ] ZIP/TAR extraction validates every entry, links, duplicate normalized entries, and resource quotas.
- [ ] No reliance on `user.dir`, IDE working directories, or hardcoded CI paths.

### 31.2. Encoding, Filenames, and Byte Integrity

- [ ] Binary uploads/downloads preserve exact bytes; PDF/PNG/ZIP files are never converted to `String`.
- [ ] Text file charsets are explicitly declared: UTF-8 or legacy encodings per contract.
- [ ] Fixtures include Vietnamese/CJK/emoji and combining Unicode marks, not ASCII alone.
- [ ] NFC/NFD normalization and case-folding policies are defined wherever display names are compared.
- [ ] Unicode names are not used as storage identities when cross-platform portability is required.
- [ ] Windows reserved names, path separators, trailing dots/spaces, and length limits are accounted for.
- [ ] Malformed UTF-8, BOM, LF/CRLF, quoted CSV fields, and charset mismatches are tested where applicable.
- [ ] Client `Content-Type` is never trusted as format proof; parser/validation/allowlists run as needed.
- [ ] `Content-Disposition` encodes Unicode filenames safely with no CRLF or header injection.
- [ ] Original, stored, and downloaded sizes and SHA-256 or exact bytes are compared.
- [ ] S3 ETag is never assumed to be an MD5 checksum universally.

### 31.3. Permissions and Isolation

- [ ] API authentication/authorization checks tenant/order ownership **before** accessing objects.
- [ ] Positive and negative tests cover anonymous users, missing scopes, tenant B accessing A's file, and unauthorized deletes.
- [ ] Unauthorized attempts create, modify, or delete no business objects outside policy.
- [ ] OS permissions/owners/modes/ACLs are tested under realistic process identities rather than root metadata alone.
- [ ] Volume/container UID/GID, read-only mounts, and security contexts are verified when production differs from host JVM.
- [ ] `chmod 777` and admin IAM are never used to force tests green.
- [ ] Object storage credentials hold minimal bucket/prefix/method permissions.
- [ ] Bucket/key prefixes are never conflated with end-user tenant authorization.
- [ ] Presigned URLs enforce method, object, expiry, and access control; URLs never appear in logs.
- [ ] 403/404 tests distinguish missing objects from forbidden access per provider/API policy.

### 31.4. Consistency and Controlled Failures

- [ ] Staging/partial files are never published before validation/finalization finishes.
- [ ] `AVAILABLE` files/objects have matching bytes/hashes and committed metadata.
- [ ] Mid-stream errors, size limits, disk full/adapter faults, permission denials, and provider outages are tested.
- [ ] When `ATOMIC_MOVE` is required, provider support is verified; no silent non-atomic fallback.
- [ ] Atomic rename is not treated as proof of fsync/durability across power loss.
- [ ] Recovery/orphan cleanup handles DB `PENDING` rows without objects.
- [ ] Recovery/garbage collection handles objects whose DB `AVAILABLE` commit failed.
- [ ] Upload retries after response timeouts use operation identities/idempotency per contract.
- [ ] PostgreSQL `@Transactional` is never assumed to wrap filesystem/S3/Kafka operations.
- [ ] Async scan/thumbnail workers verify state transitions and idempotent event handling.
- [ ] Delete markers/versioning are tested if production buckets enable versioning.

### 31.5. Test Harness and CI

- [ ] Local filesystem tests use JUnit `@TempDir` or private disposable directories.
- [ ] HTTP upload tests needing real sockets use `@SpringBootTest(RANDOM_PORT)` and HTTP clients, not `MockMvc` alone.
- [ ] PostgreSQL Testcontainers tests run real migrations and use committed readers across transaction boundaries.
- [ ] MinIO/S3-compatible Testcontainers tests use synthetic credentials, pinned image versions, and isolated buckets/prefixes.
- [ ] MinIO is not treated as a full replica of AWS IAM, KMS, encryption, and production network policies.
- [ ] Container mapped hosts/ports match host JVMs; Docker network aliases are used when apps run inside containers.
- [ ] Spring TestContext caching never retains stopped or deleted storage roots/endpoints.
- [ ] Parallel tests use separate IDs and namespaces; never wipe shared roots or buckets.
- [ ] All streams/channels/HTTP clients close; background jobs reach quiescence before cleanup when required.
- [ ] Tests never generate giant files or real zip bombs that exhaust CI runner disks.
- [ ] Failure logs record error class, sanitized key/attachment ID, size/hash, and storage stage without secrets/PII.
- [ ] Tests never call production endpoints/buckets or delete shared staging resources out of scope.
- [ ] Tests explicitly state whether they prove filesystem semantics, HTTP behavior, DB metadata, IAM, or full-flow outcomes.

## 32. Summary

**Paths, encoding, permissions, and naming rules** form four contracts determining whether a file storage system is secure and data-safe. **Paths** require separating lexical normalization from real filesystem resolution while defending against traversal, symlinks, and TOCTOU per threat model. **Encoding** requires distinguishing binary bytes from Unicode text, body charsets from HTTP header filenames, and handling BOM, newlines, and NFC/NFD consistently. **Permissions** must be enforced at each proper layer: API tenant authorization, OS UID/GID/ACLs, and cloud IAM—none substitutes for another. **Naming** should use server-generated storage IDs/keys detached from untrusted display names, with clear collision and versioning policies.

In **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, combine **JUnit 5 `@TempDir`, Java NIO, real Spring Boot HTTP multipart, Spring TestContext, PostgreSQL Testcontainers, and MinIO/S3-compatible test storage** to inspect HTTP responses, committed metadata, and stored bytes together. Write negative tests for traversal, Zip Slip, Unicode/encoding errors, cross-tenant access, permission denials, interrupted uploads, and DB–storage commit windows. Never assume `@Transactional` rolls back files or objects; rely on staging, durable state machines, idempotency/reconciliation, and ownership-scoped cleanup.

A stable CI suite answers more than "did the upload return 200?" It proves **the file landed in the right allowed location, under a safe name/key, with intact bytes, accessible only to the right principals, without unexpected duplicates or orphans, and cleaned up without disturbing any other test**. Checking evidence at real boundaries catches OS, storage provider, and timing bugs long before they corrupt user data.
