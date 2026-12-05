# Path Traversal When Reading Files and Business Path Validation

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects HTTP requests and browsers via authentication, authorization, CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, HTTP firewall, and session protection. These mechanisms operate at the HTTP boundary, yet **they do not automatically know which operating system files may be opened** when a controller or service calls Java NIO, reads uploads, extracts ZIP archives, renders templates, or serves downloads.

**Path traversal** occurs when untrusted input influences the path an application uses to access files, allowing operations outside the intended directory or business scope. A user permitted only to download their own invoices might alter a filename parameter, document ID, or path segment to read data outside the allowed folder or tenant. This goes beyond blocking `../`: it also involves absolute paths, path normalization, symbolic links, Windows path semantics, archive entry names, mount points, and OS process permissions.

This lesson belongs to the **Protection Boundaries** chapter and focuses on the question:

> **How does the application decide which file is opened, and what proof guarantees that the actual file remains inside both the storage zone *and* the caller's business permissions?**

Dangerous example:

```java
// DO NOT USE: HTTP input becomes an OS filesystem path.
@GetMapping("/download")
byte[] download(@RequestParam String name) throws IOException {
    return Files.readAllBytes(
            Path.of("/srv/app/documents", name));
}
```

A request such as `/download?name=../../config/application.yml` tries to escape the documents directory. This is purely a defensive example to illustrate the flaw; actual files and URL handling depend on OS, container, framework, and configuration. Even if Spring Security rejects malformed URL paths, the `name` query parameter can still pass untouched into `Path.of(...)` on a normal-looking request URL.

**Preferred design** in this lesson: clients send only a **document ID**; the server checks authentication and ownership/tenancy; the database maps the ID to a **server-generated storage key**; and the storage service reads from a process-managed private directory rather than accepting arbitrary client paths. When business rules require dynamic filenames or folders, pair validation and real-path filesystem containment with OS privilege restrictions and race-condition controls.

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x, covering Servlet/Spring MVC, Reactive/WebFlux, unit/integration tests, and a checklist. Several examples are separated into distinct classes/files as described rather than one monolithic source file.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **path traversal**, **local file inclusion**, **archive traversal (Zip Slip)**, and **IDOR/BOLA** in document downloads.
- Map boundaries across URL parsing, Spring Security HTTP firewall, controllers, services, filesystems, and OS permissions.
- Avoid passing user input directly to `Path.of`, `Paths.get`, `Files.readAllBytes`, or template/file-resource loaders.
- Design APIs accepting only **opaque IDs**, mapped to **server-generated storage keys**, keeping display filenames separate from physical filenames.
- Use Java `Path.normalize`, `toAbsolutePath`, `startsWith(Path)`, `toRealPath`, and `NOFOLLOW_LINKS` appropriately while understanding each step's limits.
- Explain why `String.startsWith` differs from `Path.startsWith` and why lexical containment alone does not stop all symbolic-link traversal.
- Identify TOCTOU races when files/symlinks change between check and open, and recognize when `SecureDirectoryStream` or OS isolation is needed.
- Enforce owner/tenant and business state checks **before reading a file**, even when the path stays inside the allowed directory.
- Serve downloads via Servlet or WebFlux with safe content type/disposition, size caps, and zero path leakage.
- Prevent path traversal during uploads, archive extraction, imports/exports, static resources, and object-storage keys.
- Write tests for traversal inputs, symlinks, sibling-prefix folders, unauthorized files, malformed URLs, and modified files.
- Distinguish HTTP protections (CSRF/CORS/CSP/HSTS/firewall/sessions) from application filesystem access controls.

## 2. Where Path Traversal Crosses a Boundary

```mermaid
flowchart TD
    U["Browser / HTTP client"] --> P["Reverse proxy / Servlet or Reactive server"]
    P --> S["Spring Security inbound filters"]
    S --> C["Controller: document ID or file name"]
    C --> A["Service: principal, owner, tenant, state"]
    A --> R["Catalog/DB: ID -> server-managed storage key"]
    R --> V["Storage policy: root, key grammar, real path, file type"]
    V --> O["Filesystem/OS: actual open/read"]
    O --> D["HTTP response: attachment, content type, bounded bytes"]
    S -. "Authentication, CSRF, route auth" .-> S
    A -. "Record-level permission" .-> A
    V -. "Prevent input from altering location" .-> V
    O -. "Permission/symlink/race controls" .-> O
```

**At least two independent conditions** must hold before serving a file:

1. **Path containment:** the file resides inside the allowed storage zone without traversing links or filesystem mechanisms outside that zone.
2. **Business scope:** the caller is permitted to read that *specific file*, matching tenant/owner, record state (active, not revoked, not quarantined), and intended purpose.

A file sitting squarely inside `/srv/app-private/documents` **must still not be returned** if it belongs to another account. Conversely, permission to read a database record **does not entitle** a user to supply an arbitrary absolute filesystem path.

### 2.1. Sources of Untrusted Paths

| Source | Controllable Data | Common Vulnerability Point |
| --- | --- | --- |
| Query parameter | `?name=...`, `?path=...` | `Path.of(base, name)`, `new File(base, name)` |
| URL path variable | `/files/{name}`, wildcard routes | Path resolver joined with directory |
| JSON body | `{"template":"..."}`, `{"filePath":"..."}` | Reading client-chosen configs, templates, or files |
| Multipart upload | `getOriginalFilename()` | Saving or overwriting files using client-supplied names |
| Database record | User-edited `attachmentPath` | Later reads suffer stored traversal |
| ZIP/TAR archive | Entry names like `../...` | Extracting outside target directory |
| File links/shortcuts | Symbolic links, junctions, mounts | Path looks inside root, target lies outside |
| Object storage | Client-sent blob key | Accessing another tenant's object or prefix |
| Template/PDF engine | Includes, file URLs, static resources | Reading files bypassing service authorization |

Data loaded from a **database, job queue, or tenant configuration** can still be untrusted if originally supplied by a user. Never treat "read from DB" as equivalent to a developer-owned constant.

### 2.2. Path Traversal Is Not Only `../`

Input classes to account for across parsing layers:

- **Parent traversal:** `../` and deeply nested parent segments.
- **Absolute paths:** `/etc/...`, `C:\\...`, Windows UNC paths like `\\\\server\\share\\...`.
- **Sibling directories sharing a prefix:** `/srv/uploads-old` is not a child of `/srv/uploads`.
- **Different separators:** forward slashes, backslashes, and OS-specific filesystem syntax.
- **URL encoding:** `%2e%2e%2f`, encoded separators, double-decoding when multiple layers decode.
- **Intermediate symbolic links:** `root/shared` pointing outside `root`.
- **Archive entries:** `../secret.txt` or absolute entry names during extraction.
- **Special names:** `.`, `..`, control characters, NUL bytes, Windows reserved device names / NTFS alternate data streams.
- **Races:** files or symlinks swapped between check and open.

These are **risk classes to test in isolated test environments**, not assumptions that every container/OS accepts every string. Windows and Linux path semantics differ; never declare path handling portable based on tests on a single OS.

## 3. Common Mistakes in Path Validation

### 3.1. Concatenating Strings and Checking a String Prefix

```java
// DO NOT USE: string comparison ignores path segment boundaries.
String root = "/srv/app/documents";
String result = root + "/" + suppliedName;

if (result.startsWith(root)) {
    return Files.readAllBytes(Path.of(result));
}
```

`result.startsWith(root)` checks only **leading characters**—it ignores `..` and fails to distinguish `/srv/app/documents` from `/srv/app/documents-archive`. A lexical string prefix never guarantees filesystem containment.

### 3.2. `Path.normalize()` Is Helpful, Not Sufficient

```java
Path root = Path.of("/srv/app/documents")
        .toAbsolutePath().normalize();
Path candidate = root.resolve(suppliedName)
        .toAbsolutePath().normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path escapes root");
}
```

This is stronger for **lexical containment**:

- `normalize` collapses `.` and `..` at the path-component level.
- `Path.startsWith(Path)` compares path components rather than raw characters.
- `root.resolve(...)` combines paths; if input is absolute, `resolve` may return the absolute input depending on the filesystem provider—so checking containment remains critical.
- The check is meaningful only when **root and candidate share the same filesystem provider and representation**.

However, this code **still ignores symbolic links**. `root/shortcut/file.txt` satisfies lexical containment even if `shortcut` points outside root. It also lacks **owner authorization** and protection against filesystem mutations between check and open.

### 3.3. `toRealPath()` Resolves Real Paths, at a Point in Time

```java
Path trustedRoot = Path.of("/srv/app/documents").toRealPath();
Path candidate = trustedRoot.resolve(suppliedName).normalize();
Path realFile = candidate.toRealPath();

if (!realFile.startsWith(trustedRoot)) {
    throw new SecurityException("File outside storage root");
}
```

Here, `toRealPath()` follows **symbolic links by default**, requires the file to exist, and returns the provider's canonical path. If a link points outside, `realFile` falls outside `trustedRoot`, catching symlink escapes.

**Limitation:** this establishes truth **at resolution time**. If an attacker can swap the symlink or file afterward, `Files.newInputStream(candidate)` performs a fresh path lookup that may resolve elsewhere. Never call `toRealPath` alone and claim immunity to all traversal or race conditions.

### 3.4. Never URL-Decode Multiple Times

Spring MVC, WebFlux, and servlet containers normally parse and decode parameters per protocol rules. If another layer calls `URLDecoder.decode(...)` one or more times on already-decoded strings, sequences like `%2f` or `%2e` can change meaning **after validation ran**.

Rules:

- Establish **one owner for decoding** (container/framework/URL parser); avoid ad-hoc re-decoding.
- Validate the **exact final value** passed to path construction.
- Never "sanitize" by stripping literal `../` before another layer decodes or normalizes again.
- For ID-only APIs, use a grammar disallowing path separators and URL delimiters, eliminating decoding ambiguity altogether.
- Test through a real HTTP server/proxy to catch encoded path edge cases handled differently from string unit tests.

Do not relax `StrictHttpFirewall` to let encoded slashes or dot segments through merely because a download endpoint reads paths from URLs. **Redesigning the URL API** is much safer.

## 4. Preferred Design: Public IDs Separate from Storage Paths

Instead of:

```text
GET /download?path=customers/acme/contracts/2026.pdf
```

design:

```text
GET /documents/37a41e70-74e0-4b49-9817-b3ad20d2397c/download
```

The controller receives only `UUID documentId`. The service looks up metadata in the database:

| Field | Source and Meaning | Passed Straight from HTTP to Filesystem? |
| --- | --- | --- |
| `id` | Opaque public document ID | No. Used to look up metadata. |
| `ownerUsername` | Owner/tenant from database | No. Used for authorization. |
| `storageKey` | Server-generated random key, e.g., `6a...f.blob` | Only after validation and lookup from trusted metadata. |
| `originalName` | Display name suggested by uploader | **No.** Used only in download headers after validation. |
| `mediaType` | Verified or normalized media type | Never determines file paths. |
| `size` | Known/bounded byte count | Used for quotas and download guards. |
| `state` | `ACTIVE`/`QUARANTINED`/`REVOKED` | Used for domain authorization. |

Assume every `storageKey` matches `[a-f0-9]{32}\\.blob` in a **single flat server-controlled directory**. Users never pick folder names, absolute paths, symlinks, or OS filenames.

### 4.1. Separate Display Filenames from Storage Filenames

A client-supplied name like `invoice.pdf` is helpful for downloads, yet:

- It can contain `../`, backslashes, control characters, or OS reserved device names.
- It can collide with other users' files and overwrite them if used as a storage key.
- It can corrupt `Content-Disposition` headers if concatenated manually.
- It never proves file contents match the MIME type/extension or are malware-free.

**Display names** must be validated, normalized, and encoded via dedicated header APIs. **Storage names** are server-generated and independent of raw original filenames. Never pass `MultipartFile.getOriginalFilename()` or `FilePart.filename()` directly to `Path.resolve(...)`.

### 4.2. Unpredictable IDs Are Not Authorization

UUIDs/opaque IDs hinder sequential guessing, yet if an ID is shared or leaks via logs or links, other users can still call the endpoint. Always verify owner/tenant permissions on the record **at download time**, not only at upload time.

Flow:

```text
Document ID -> database lookup
            -> document exists and ACTIVE?
            -> actor owns it or has tenant grant?
            -> storageKey server-generated/validated?
            -> filesystem file allowed/readable?
            -> download
```

Never take `ownerId` from a query/body in place of the authenticated principal, and never let clients send `storageKey` directly to bypass metadata lookup.

## 5. Responsibility Table: Spring Security, Domain Logic, and OS

| Layer | What It Can Protect | What It Cannot Infer Automatically |
| --- | --- | --- |
| `SecurityFilterChain` / `SecurityWebFilterChain` | Authentication, route/method authorization, CSRF, headers | Which file belongs to which user; storage roots and symlinks |
| Servlet `HttpFirewall` | Rejects anomalous URL paths/methods per policy | Query/body values concatenated into filesystem paths, ZIP entries, symlinks |
| Controller | Parses UUIDs, maps HTTP errors and response headers | Should never construct storage paths from user input |
| Application service | Owner/tenant/state, quotas, record-level authorization | Cannot enforce OS permissions if filesystem is overly permissive |
| Catalog/repository | Maps ID → controlled metadata/key | Cannot turn user-written records into safe paths if schema permits arbitrary paths |
| Storage service | Key grammar, trusted root, containment, nofollow, bounded reads | Does not replace business authorization if called directly |
| Filesystem/OS | Permissions, ownership, mounts/read-only/sandboxing, race-resilient APIs | Has no awareness of logged-in HTTP users |
| Reverse proxy/server | URL parsing, body/rate limits, TLS | Does not replace domain authorization or Java NIO path validation |
| Browser headers/CSP | Limits execution of downloaded content in browsers | Does not stop Java backend from reading out-of-scope files |

**Combined rule:** return bytes to the client only when **record permission**, **storage containment**, **process OS permissions**, and **response content policy** are all satisfied.


## 6. Metadata Model and Private Directory

To build a safe read path, separate public `documentId` from internal `storageKey`, linked via a server-managed catalog.

```java
import java.util.UUID;

public record DocumentMeta(
        UUID id,
        String ownerUsername,
        String storageKey,
        String originalName,
        String state) {
}
```

```java
import java.util.Optional;
import java.util.UUID;

public interface DocumentCatalog {
    Optional<DocumentMeta> findById(UUID id);
}
```

Real applications implement `DocumentCatalog` with Spring Data JPA, JDBC, or a dedicated metadata store. Generate `storageKey` on the server during upload:

```java
String key = UUID.randomUUID()
        .toString().replace("-", "") + ".blob";
```

Store actual files in a directory **never served publicly by the web server**, such as `/srv/app-private/documents`. The service owns that folder and **prevents untrusted actors from creating or altering files, symlinks, subdirectories, or mounts**. Even guessing a key grants zero access: every download checks owner/tenant in the catalog.

### 6.1. Display Names Are Not Storage Names

`originalName` is strictly a filename hint for the downloader; it must **never** determine disk paths. An uploaded name may contain `../`, backslashes, CR/LF, or Windows reserved names. Validate display names before placing them in `Content-Disposition`, and never build that header by raw string concatenation.

### 6.2. Operating System Permissions Are Defense in Depth

- Run the file-reading service with least filesystem privileges; separate reader and writer OS accounts where feasible.
- Never use world-writable folders, shared `/tmp`, web roots, or directories where other users can create links.
- Avoid mounting secrets/config volumes into containers that only need to serve documents.
- Audit actual volume permissions, ACLs, symlinks, and container UIDs in deployment environments.
- Bound file counts, sizes, and read costs; never rely on hard-to-guess UUIDs instead of authorization.

## 7. Java NIO: Reading Files Inside a Controlled Flat Directory

This example is intentionally narrow: regular files **one level directly beneath root**, 32-hex-char `.blob` keys, no symlinks, small files capped at 256 KiB. It is not a general-purpose file browser or a solution for user-writable directories.

### 7.1. Download Payload

```java
public record DownloadPayload(byte[] bytes, String downloadName) {
}
```

### 7.2. Service Reading by ID and Owner

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.Channels;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class PrivateDocumentReader {

    private static final int MAX_BYTES = 256 * 1024;
    private static final Pattern STORAGE_KEY =
            Pattern.compile("[a-f0-9]{32}\\.blob");

    private final DocumentCatalog catalog;
    private final Path root;

    public PrivateDocumentReader(
            DocumentCatalog catalog,
            @Value("${app.storage.document-root}") String configuredRoot)
            throws IOException {

        this.catalog = catalog;
        // Configured strictly by deployment, never from HTTP.
        this.root = Path.of(configuredRoot).toRealPath();

        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalStateException("Invalid storage root");
        }
    }

    public DownloadPayload readOwned(UUID id, String actor)
            throws IOException {

        DocumentMeta meta = catalog.findById(id)
                .orElseThrow(PrivateDocumentReader::notFound);

        // Reject before constructing or opening any path.
        if (actor == null
                || !actor.equals(meta.ownerUsername())
                || !"ACTIVE".equals(meta.state())) {
            throw notFound();
        }

        String key = meta.storageKey();

        if (key == null || !STORAGE_KEY.matcher(key).matches()) {
            throw new IllegalStateException(
                    "Metadata contains malformed storage key");
        }

        // Key is a single filename, never a subdirectory.
        Path candidate = root.resolve(key).normalize();

        if (!candidate.startsWith(root)
                || candidate.equals(root)) {
            throw new IllegalStateException("File escapes root");
        }

        Path real = candidate.toRealPath(LinkOption.NOFOLLOW_LINKS);

        if (!real.startsWith(root)
                || !Files.isRegularFile(
                        real, LinkOption.NOFOLLOW_LINKS)) {
            throw notFound();
        }

        // Nofollow on the open call itself, not just the check.
        try (SeekableByteChannel channel = Files.newByteChannel(
                    real,
                    Set.of(StandardOpenOption.READ,
                           LinkOption.NOFOLLOW_LINKS));
             InputStream input = Channels.newInputStream(channel)) {

            byte[] bytes = input.readNBytes(MAX_BYTES + 1);

            if (bytes.length > MAX_BYTES) {
                throw new ResponseStatusException(
                        HttpStatus.PAYLOAD_TOO_LARGE,
                        "File exceeds sample size limit");
            }

            return new DownloadPayload(
                    bytes, safeDownloadName(meta.originalName()));
        }
    }

    private static ResponseStatusException notFound() {
        return new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found");
    }

    private static String safeDownloadName(String name) {
        // Suggested download filename; never affects storage location.
        if (name == null
                || !name.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
                || name.endsWith(".")
                || name.equals(".")
                || name.equals("..")) {
            return "document.bin";
        }
        return name;
    }
}
```

Protection breakdown:

1. Catalog resolves the ID, and the service verifies **owner and state** before touching the filesystem.
2. `STORAGE_KEY` forbids `/`, `\\`, standalone `.`, colons, and absolute paths, permitting only a single file directly under root.
3. `root` comes from deployment config and is canonicalized with `toRealPath()` at startup, never overridable via HTTP.
4. `Path.startsWith(Path)` adds segment-level containment even though the key grammar already blocks traversal.
5. `NOFOLLOW_LINKS` on both target inspection and `newByteChannel` avoids following a final-entry symlink.
6. `Files.isRegularFile` rejects directories and special files; `readNBytes(MAX_BYTES + 1)` avoids reading huge files into memory.
7. The download filename **never participates** in constructing `candidate`.

**Important limitation:** This code relies on a **flat, server-owned root where untrusted actors cannot modify entries**. Calling `toRealPath`, `isRegularFile`, and `newByteChannel` remains multiple steps; if an attacker can rename entries or swap inodes, TOCTOU races exist. `NOFOLLOW_LINKS` protects the final component, not an entire mutable directory tree. For large files or user-writable storage areas, use the stronger approaches in Section 10.

### 7.3. Server-Side Root Configuration

```yaml
# Illustrative application.yml inside a Spring Boot application
app:
  storage:
    document-root: /srv/app-private/documents
```

This is purely an application config snippet, **not lesson YAML metadata**. Adjust paths and permissions on Windows or in tests. If the directory is missing or mispermissioned, fail closed rather than creating an arbitrary root from HTTP input.

## 8. Spring MVC/Servlet: Route Checks and File Responses

A user with `ROLE_DOCUMENT_READER` may call the document download feature, yet only the service verifies **whether the specific document belongs to that user**.

### 8.1. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DocumentDownloadSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/documents/*/download")
                            .hasRole("DOCUMENT_READER")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

GET here only **reads files** without creating or deleting documents. Default Spring Security does not require CSRF on GET, which does not make IDs or filenames trustworthy. If the app also has POST uploads, PATCH renames, or DELETEs, keep CSRF enabled for cookie sessions per threat model and define explicit route rules.

### 8.2. Controller Accepts Only a UUID

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.NoSuchFileException;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class DocumentDownloadController {

    private final PrivateDocumentReader reader;

    public DocumentDownloadController(PrivateDocumentReader reader) {
        this.reader = reader;
    }

    @GetMapping("/documents/{id}/download")
    ResponseEntity<byte[]> download(
            @PathVariable UUID id,
            Authentication authentication) {

        try {
            DownloadPayload payload = reader.readOwned(
                    id, authentication.getName());

            ContentDisposition disposition =
                    ContentDisposition.attachment()
                            .filename(payload.downloadName(),
                                    StandardCharsets.UTF_8)
                            .build();

            return ResponseEntity.ok()
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .header(HttpHeaders.CONTENT_DISPOSITION,
                            disposition.toString())
                    .cacheControl(CacheControl.noStore())
                    .header("X-Content-Type-Options", "nosniff")
                    .body(payload.bytes());

        } catch (NoSuchFileException missing) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Document not found");
        } catch (IOException storageError) {
            throw new ResponseStatusException(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "Unable to download document");
        }
    }
}
```

Never return absolute paths or the real storage root in API responses or headers. `ContentDisposition.attachment()` avoids building headers by concatenating untrusted filenames. `application/octet-stream` and `nosniff` reduce browser active-content sniffing risks, yet **do not prove a file is clean**; validate file content during upload.

Returning 404 for both nonexistent and unauthorized records avoids confirming whether another user's record exists. Log unexpected I/O errors with a correlation ID without exposing filesystem paths or stack traces to users.

### 8.3. Large Files and Streaming

`ResponseEntity<byte[]>` intentionally caps files at 256 KiB. When documents can be large:

- Verify owner and file type before opening.
- Stream from an **already-safely-opened file handle**, rather than validating a `Path` and reopening it later after a race.
- Enforce stream byte/concurrency caps, cancellation, and response timeouts.
- Clean up handles if clients abort downloads.
- If using object storage, generate short-lived signed URLs from **server-controlled object keys** after checking permissions, never letting clients choose arbitrary buckets or keys.

Never bump `MAX_BYTES` to several GiB and keep reading everything into RAM with `readNBytes`.

## 9. When Business Rules Require Relative Paths

Some apps must select files inside a pre-existing directory tree (templates, batch files, reports from a shared directory). **Template-ID allowlists** remain preferable; if relative paths are unavoidable, enforce both lexical and real-path containment.

### 9.1. Sample Resolver for Existing Files

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

public final class RelativePathGuard {

    private final Path trustedRoot;

    public RelativePathGuard(Path configuredRoot)
            throws IOException {
        this.trustedRoot = configuredRoot.toRealPath();
    }

    public Path resolveExisting(String rawRelative)
            throws IOException {

        if (rawRelative == null || rawRelative.isBlank()) {
            throw new IllegalArgumentException("Empty path");
        }

        Path relative = trustedRoot.getFileSystem()
                .getPath(rawRelative);

        if (relative.isAbsolute()) {
            throw new SecurityException(
                    "Absolute paths are not allowed");
        }

        Path candidate = trustedRoot.resolve(relative).normalize();

        if (!candidate.startsWith(trustedRoot)
                || candidate.equals(trustedRoot)) {
            throw new SecurityException("Path escapes root");
        }

        // Follow symbolic links to verify actual location.
        Path real = candidate.toRealPath();

        if (!real.startsWith(trustedRoot)
                || !Files.isRegularFile(
                        real, LinkOption.NOFOLLOW_LINKS)) {
            throw new SecurityException(
                    "Not a file inside root");
        }

        return real;
    }
}
```

**This pattern suits only trees never modified by untrusted actors during reads.** Returning `real` does not hold a file descriptor; a symlink or path swap afterward can redirect the subsequent open call. For mutable trees, use directory-handle operations like `SecureDirectoryStream` or OS-level sandboxing.

### 9.2. String Prefixes Differ from Path Prefixes

Given root `/srv/documents` and sibling `/srv/documents-backup`, `String.startsWith("/srv/documents")` returns true whereas `Path.startsWith(Path)` returns false because it compares path segments. Even so, `Path.startsWith` **still does not resolve symlinks on its own**.

### 9.3. Watch Out for Windows and URL Decoding

Windows supports drive letters, drive-relative paths, UNC paths, reserved device names, trailing spaces/periods, and NTFS alternate data streams. Never assume Linux tests prove a path policy is portable. HTTP layers may already URL-decode inputs; **never decode a second time** after validation. For uploaded/imported files by name, keep those names out of filesystem paths instead of attempting to cover every OS quirk with a custom regex.

### 9.4. File Extensions Do Not Make Path Prefixes Safe

```java
// DO NOT USE: appending a suffix still accepts raw user paths.
Path path = root.resolve(userInput + ".pdf");
```

Even with `.pdf` appended, `userInput` can still contain path separators or special semantics. Prefer template IDs or server-generated storage keys, and validate file contents independently of extensions.


## 10. Symbolic Links, TOCTOU, and `SecureDirectoryStream`

A typical "safe path" check follows four steps:

```text
1. Input validated
2. Path normalized/resolved
3. Real path checked against trustedRoot
4. Files.newInputStream(path) opens the file
```

If another actor can alter the filesystem between steps 3 and 4, that is **Time-of-Check to Time-of-Use (TOCTOU)**. The opened file or directory may no longer be what was checked.

### 10.1. Why `NOFOLLOW_LINKS` Alone Does Not Secure Every Tree

`LinkOption.NOFOLLOW_LINKS` and `Files.newByteChannel(..., NOFOLLOW_LINKS)` prevent following a symlink on that specific operation. Yet across multi-level directories, you must account for **every path component and OS resolution behavior**. Blocking symlinks only on the final file does not stop a parent directory symlink from pointing outside, and separate check–open calls still leave a race window.

Summary:

| Mechanism | Primary Guarantee | Limitation |
| --- | --- | --- |
| `Path.normalize` | Removes lexical `.` and `..` | Does not query filesystem for symlinks or mounts. |
| `Path.startsWith` | Compares path components | Blind to real link targets. |
| `Path.toRealPath()` | Resolves real path at call time | Requires file existence; can change before open. |
| `isRegularFile(... NOFOLLOW_LINKS)` | Checks file type at call time | Races with open; holds no handle. |
| `newByteChannel(... NOFOLLOW_LINKS)` | Opens without following final symlink | Does not guard mutable parent directories. |
| `SecureDirectoryStream` | Relative ops on an open directory handle, reducing races | Provider-dependent; does not check owner/tenant. |
| OS permissions / sandbox | Prevents untrusted actors from swapping entries or reading outside scope | Must be configured/monitored; does not replace business authorization. |

### 10.2. Opening a Flat Entry via a Directory Handle

Java NIO offers `SecureDirectoryStream` on supporting filesystem providers to perform operations **relative to an already-open directory**, reducing races when directory paths change. This is a specialized API, and not all OSs or providers return `SecureDirectoryStream`.

The snippet below illustrates **opening a flat entry** after the service has already checked permissions and key grammar:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.Channels;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.util.Set;

public final class DirectoryHandleReader {

    private DirectoryHandleReader() {}

    public static byte[] readSmallFile(
            Path trustedRoot, String serverGeneratedKey)
            throws IOException {

        // Caller has already verified:
        // 1. owner/tenant;
        // 2. serverGeneratedKey matches single-filename grammar;
        // 3. root resides in a managed environment.
        try (DirectoryStream<Path> opened =
                     Files.newDirectoryStream(trustedRoot)) {

            if (!(opened instanceof SecureDirectoryStream<?>)) {
                // Fail closed: never silently fall back to check-then-open
                // if the threat model requires race-resistant operations.
                throw new IOException(
                        "Filesystem does not support SecureDirectoryStream");
            }

            @SuppressWarnings("unchecked")
            SecureDirectoryStream<Path> secure =
                    (SecureDirectoryStream<Path>) opened;

            try (SeekableByteChannel channel = secure.newByteChannel(
                         Path.of(serverGeneratedKey),
                         Set.<OpenOption>of(
                                 StandardOpenOption.READ,
                                 LinkOption.NOFOLLOW_LINKS));
                 InputStream input = Channels.newInputStream(channel)) {

                byte[] bytes = input.readNBytes(256 * 1024 + 1);
                if (bytes.length > 256 * 1024) {
                    throw new IOException("File too large");
                }
                return bytes;
            }
        }
    }
}
```

This is **not a general-purpose API for arbitrary paths**. It assumes `serverGeneratedKey` is a **single entry name**, `trustedRoot` is deployment-managed, and the caller verified ownership beforehand. Traversing subdirectories requires opening **each subdirectory step-by-step via `SecureDirectoryStream.newDirectoryStream(..., NOFOLLOW_LINKS)`** and holding those handles.

Also distinguish symlinks from **hard links, bind mounts, and volumes**: `NOFOLLOW_LINKS` does not catch every entry pointing to sensitive data. Never let untrusted actors create those entries; isolate storage and restrict OS privileges.

### 10.3. What If the Provider Lacks `SecureDirectoryStream`?

If race-resistant access is required by your threat model, **fail closed or change architecture** (isolated storage, key-based object storage, controlled OS-native handle APIs). Never quietly downgrade to `normalize + startsWith + open` and claim equivalent protection.

If the system uses an **immutable server-owned file tree**, the threat model may accept Java NIO check–open paired with OS permissions even without `SecureDirectoryStream`. Document that assumption and test that users cannot create symlinks, hard links, or renames inside the root.

## 11. Upload Paths: Never Use Original Filenames as Storage Paths

Path traversal does not happen only on **reads**. If uploads write files using client-supplied names, attackers can overwrite or plant files outside the intended folder, which other read flows may later trust.

### 11.1. Anti-Pattern with MultipartFile

```java
// DO NOT USE:
@PostMapping("/upload")
void upload(@RequestParam MultipartFile file) throws IOException {
    Path destination = uploadRoot.resolve(
            file.getOriginalFilename());
    file.transferTo(destination);
}
```

`getOriginalFilename()` is client-controlled and may contain special characters or colliding names. Never trust it even if ordinary browsers send only a basename.

### 11.2. Responsible Upload Pipeline

1. **Authentication, CSRF, and permission:** is the user allowed to upload to this document/tenant?
2. **Quotas and body limits:** cap request size, part counts, temp storage, and total usage per user/tenant.
3. **File type validation:** extension allowlist if applicable, MIME/magic-byte inspection, and malware scanning per threat model. Never trust `MultipartFile.getContentType()` alone.
4. **Server-generated key:** `UUID.randomUUID()` or random storage ID; never use the raw original filename.
5. **Private staging/quarantine:** store in a low-privilege folder outside static web roots with non-executable permissions.
6. **Safe write:** create new files exclusively without overwriting existing ones; do not follow symlinks; avoid user-writable parent folders.
7. **Commit metadata:** store owner, tenant, state, key, and size, handling transactions/cleanup if DB and file writes are not atomic.
8. **Download path:** resolve public document ID → metadata → owner → storage key; never return real disk paths to clients.

Example **internal key generator** (not a complete upload handler):

```java
import java.util.UUID;
import java.util.regex.Pattern;

String key = UUID.randomUUID()
        .toString().replace("-", "") + ".blob";

if (!Pattern.matches("[a-f0-9]{32}\\.blob", key)) {
    throw new IllegalStateException("Unexpected storage key");
}
```

When writing files, prefer `StandardOpenOption.CREATE_NEW` over `CREATE`/`TRUNCATE_EXISTING` for newly generated names, and handle atomic moves within the same filesystem. **Never treat a key-generator snippet as a complete upload pipeline** without scanning, owner checks, and quotas.

### 11.3. Multipart Parsing Can Happen Before CSRF

In Servlet apps, placing `MultipartFilter` before Spring Security so CSRF parameters can be read from multipart forms causes bodies to be parsed and temp files created before `CsrfFilter` rejects the request. WebFlux multipart readers/codecs follow their own pipeline.

For JavaScript uploads, sending the CSRF token in a header lets the framework verify it without parsing the entire multipart body just to read a form parameter. Still, **proxy and container upload limits remain mandatory** because bandwidth and buffering happen before any filter runs.

## 12. Extracting ZIP/TAR Archives: Zip Slip Is Path Traversal in Archives

A ZIP entry named `../secrets.txt` or an absolute path can trick naive extraction code into writing outside the target directory. This is known as **Zip Slip**.

### 12.1. Anti-Pattern

```java
// DO NOT USE with untrusted entry names:
Path target = extractionRoot.resolve(zipEntry.getName());
Files.copy(zipInputStream, target);
```

`ZipEntry.getName()` comes from a user-supplied archive; entry names must never dictate arbitrary host paths.

### 12.2. Simple Option: Strictly Flat Files with Tight Grammar

Suppose an import allows only `.txt` and `.pdf` files with no subdirectories:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.channels.Channels;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class RestrictedZipExtractor {

    private static final int MAX_ENTRIES = 20;
    private static final long MAX_ENTRY_BYTES = 2L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 8L * 1024 * 1024;

    private static final Pattern ENTRY_NAME = Pattern.compile(
            "[A-Za-z0-9_-]{1,60}\\.(txt|pdf)");

    public static void extract(
            InputStream archive, Path privateExtractionRoot)
            throws IOException {

        // Root must be server-created and not user-writable.
        Path root = privateExtractionRoot.toRealPath();
        int entryCount = 0;
        long totalBytes = 0;

        try (ZipInputStream zip = new ZipInputStream(archive)) {
            ZipEntry entry;

            while ((entry = zip.getNextEntry()) != null) {
                if (++entryCount > MAX_ENTRIES) {
                    throw new IOException("Too many ZIP entries");
                }

                String name = entry.getName();

                if (entry.isDirectory()
                        || !ENTRY_NAME.matcher(name).matches()) {
                    throw new IOException(
                            "Disallowed ZIP entry path");
                }

                Path target = root.resolve(name).normalize();

                if (!target.startsWith(root)
                        || target.equals(root)) {
                    throw new IOException(
                            "ZIP entry escapes extraction root");
                }

                // CREATE_NEW prevents overwrites; NOFOLLOW_LINKS
                // avoids opening a symlink as the final entry.
                try (SeekableByteChannel ch = Files.newByteChannel(
                             target,
                             Set.<OpenOption>of(
                                     StandardOpenOption.CREATE_NEW,
                                     StandardOpenOption.WRITE,
                                     LinkOption.NOFOLLOW_LINKS));
                     OutputStream out = Channels.newOutputStream(ch)) {

                    byte[] buffer = new byte[8192];
                    long currentEntry = 0;
                    int count;

                    while ((count = zip.read(buffer)) != -1) {
                        currentEntry += count;
                        totalBytes += count;

                        if (currentEntry > MAX_ENTRY_BYTES
                                || totalBytes > MAX_TOTAL_BYTES) {
                            throw new IOException(
                                    "ZIP exceeds extraction limits");
                        }
                        out.write(buffer, 0, count);
                    }
                }
                zip.closeEntry();
            }
        }
    }
}
```

This example **intentionally disallows nested directories**; valid archives containing folder trees are rejected. Beyond entry/byte caps, limit **compressed upload size, CPU time, and decompression ratios**, check file types and malware, and delete partial staging directories when extraction fails.

**Never extract directly into a live document store serving users.** Use a separate quarantine folder with minimal permissions, inspect contents, and publish only after the whole import succeeds.

### 12.3. If Preserving Archive Directory Structure Is Required

Define policies for depth, entry counts, separators, absolute paths, symlink/hardlink entries (especially in TAR), permissions, duplicate names, case-folding, and max expanded bytes. Normalizing and checking containment on every entry is necessary, while mutable directories still need symlink/TOCTOU controls from Section 10. Whenever feasible, convert every entry into **flat server-generated storage keys**, keeping logical folder hierarchies in the database rather than mapping raw archive paths to OS paths.

## 13. Object Storage and Signed URLs: IDOR Exists Even Without Filesystem Paths

With S3-compatible storage, GCS, or Azure Blob, code may never call `Path.of(...)`, instead accessing objects via **bucket + key**. Yet if clients supply keys or buckets directly, they can still read objects belonging to other tenants or disallowed prefixes.

### 13.1. Proper Design Pattern

```text
GET /documents/{opaqueId}/download
     |
     v
Authenticated principal
     |
     v
Catalog: record exists + owner/tenant ACTIVE?
     |
     v
Server obtains trusted bucket/key from metadata
     |
     v
Storage SDK fetches object or issues short-lived download URL
```

Never accept:

```text
GET /download?bucket=company-secrets&key=tenant-b/private.pdf
```

and fetch it directly with the server's cloud credentials. Buckets and keys are not user-selectable paths.

### 13.2. Signed Download URLs Need Constraints

When using signed URLs:

- Generate URLs **only after** verifying record-level authorization.
- Keep lifetimes short, scoped to the exact bucket, key, and operation.
- Never leak signed URLs in public logs or third-party Referer headers.
- Account for URL sharing and revocation: signed URLs usually remain valid until expiration.
- Restrict CDN caching and content type/disposition; never serve active HTML on a trusted origin without an isolation policy.
- Enforce IAM/bucket policies blocking objects outside the app's intended scope.

An object key like `tenant-a/reports/x.pdf` is just a naming convention unless the backend reliably checks tenancy. **Prefix strings do not replace authorization.**


## 14. WebFlux/Reactive: Never Block the Event Loop When Reading Files

In Spring WebFlux, Spring Security uses `SecurityWebFilterChain` and `CsrfWebFilter` instead of Servlet `SecurityFilterChain` and `CsrfFilter`. However, **storage key/owner/path verification** still belongs to the service; switching to Reactive does not solve path traversal.

This example reuses `PrivateDocumentReader` from Section 7 to share security logic. Because `Files.newByteChannel` and `readNBytes` perform **blocking I/O**, never call them directly on the Reactor event loop.

### 14.1. Reactive Adapter for Small Files

```java
import java.io.IOException;
import java.nio.file.NoSuchFileException;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public class ReactiveDocumentDownloadService {

    private final PrivateDocumentReader blockingReader;

    public ReactiveDocumentDownloadService(
            PrivateDocumentReader blockingReader) {
        this.blockingReader = blockingReader;
    }

    public Mono<DownloadPayload> readOwned(
            UUID id, String actor) {

        return Mono.fromCallable(() ->
                blockingReader.readOwned(id, actor))
                .subscribeOn(Schedulers.boundedElastic())
                .onErrorMap(
                        NoSuchFileException.class,
                        ex -> new ResponseStatusException(
                                HttpStatus.NOT_FOUND,
                                "Document not found"))
                .onErrorMap(
                        IOException.class,
                        ex -> new ResponseStatusException(
                                HttpStatus.INTERNAL_SERVER_ERROR,
                                "Unable to download document"));
    }
}
```

`Mono.fromCallable` defers I/O until a subscriber requests the result; `subscribeOn(Schedulers.boundedElastic())` offloads blocking calls onto an appropriate blocking-I/O scheduler. This is a **bridge when storage is not fully non-blocking**, not a true non-blocking filesystem API.

- Keep size caps low (such as 256 KiB here) and monitor concurrency and `boundedElastic` saturation.
- For large files, stream from a handle/connector preserving path and permission checks while testing backpressure and cancellation.
- Never call `Files.readAllBytes` inside `map`/`flatMap` on the event loop, and never call `block()` in a handler.
- If using `DataBufferUtils.read(path, factory, bufferSize)`, verify ownership, canonical path, and symlink threats first; creating a `Flux` from a `Path` does not enforce containment or prevent TOCTOU.

### 14.2. Reactive HTTP Security Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveDocumentDownloadSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET,
                                "/reactive/documents/*/download")
                            .hasRole("DOCUMENT_READER")
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This configuration is for a **separate WebFlux application**; do not copy `HttpSecurity`, Servlet `FilterRegistrationBean`, or `StrictHttpFirewall` into WebFlux assuming identical behavior.

### 14.3. Reactive Controller Accepts Only UUID and Principal

```java
import java.nio.charset.StandardCharsets;
import java.security.Principal;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveDownloadController {

    private final ReactiveDocumentDownloadService reader;

    public ReactiveDownloadController(
            ReactiveDocumentDownloadService reader) {
        this.reader = reader;
    }

    @GetMapping("/reactive/documents/{id}/download")
    Mono<ResponseEntity<byte[]>> download(
            @PathVariable UUID id,
            Mono<Principal> principal) {

        return principal
                .flatMap(actor ->
                        reader.readOwned(id, actor.getName()))
                .map(payload -> {
                    ContentDisposition disposition =
                            ContentDisposition.attachment()
                                    .filename(
                                            payload.downloadName(),
                                            StandardCharsets.UTF_8)
                                    .build();

                    return ResponseEntity.ok()
                            .contentType(
                                    MediaType.APPLICATION_OCTET_STREAM)
                            .header(HttpHeaders.CONTENT_DISPOSITION,
                                    disposition.toString())
                            .cacheControl(CacheControl.noStore())
                            .header("X-Content-Type-Options", "nosniff")
                            .body(payload.bytes());
                });
    }
}
```

The controller accepts no client path or storage key; ownership is checked inside the reader upon subscription. Downloads stay small and preserve attachment semantics just like Servlet.

**Limitation:** Principal/owner checking runs at read initiation. If permission revocation must interrupt a very long stream mid-transfer, design explicit expiration/cancellation/handle controls rather than assuming one initial `findOwned` check authorizes every subsequent byte forever.

### 14.4. Content Types and Active Documents

Whether Servlet or Reactive, serving user-supplied PDF/HTML/SVG files **can open another XSS boundary** if browsers render them inline on a trusted origin. Use `Content-Disposition: attachment`, verified MIME types, `nosniff`, and consider an isolated origin or sandbox when inline previews are allowed. Never assume protecting the URL path sanitizes file content.

## 15. Unit Tests with Temporary Directories: Real Files, Never Mock `Files`

Before writing HTTP tests, test the service against a **real filesystem inside a test-owned temp directory**. These tests verify metadata/OS path logic on the test host, though they still do not replace testing container mounts, ACLs, or symlink behavior on the production OS.

### 15.1. Fixtures for `PrivateDocumentReader`

These tests use JUnit 5 `@TempDir`, store files in an isolated temp folder, and use a simple in-memory catalog without requiring a database:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

class PrivateDocumentReaderTests {

    @TempDir
    Path temp;

    private static final String KEY =
            "0123456789abcdef0123456789abcdef.blob";

    private PrivateDocumentReader reader(
            Path root, DocumentMeta meta) throws Exception {

        DocumentCatalog catalog = id ->
                id.equals(meta.id())
                        ? Optional.of(meta) : Optional.empty();

        return new PrivateDocumentReader(
                catalog, root.toString());
    }

    @Test
    void ownerCanReadStoredFile() throws Exception {
        Path root = Files.createDirectory(temp.resolve("storage"));
        Files.writeString(root.resolve(KEY), "Valid content");

        UUID id = UUID.randomUUID();
        DocumentMeta meta = new DocumentMeta(
                id, "alice", KEY, "report.txt", "ACTIVE");

        DownloadPayload payload =
                reader(root, meta).readOwned(id, "alice");

        assertEquals("report.txt", payload.downloadName());
        assertEquals("Valid content",
                new String(payload.bytes(),
                        java.nio.charset.StandardCharsets.UTF_8));
    }

    @Test
    void wrongOwnerCannotReadEvenInsideStorageRoot()
            throws Exception {

        Path root = Files.createDirectory(temp.resolve("storage"));
        Files.writeString(root.resolve(KEY), "Alice's secret");

        UUID id = UUID.randomUUID();
        var meta = new DocumentMeta(
                id, "alice", KEY, "report.txt", "ACTIVE");

        var exception = assertThrows(
                ResponseStatusException.class,
                () -> reader(root, meta).readOwned(id, "bob"));

        assertEquals(HttpStatus.NOT_FOUND,
                exception.getStatusCode());
    }

    @Test
    void untrustedStorageKeyIsNeverResolved()
            throws Exception {

        Path root = Files.createDirectory(temp.resolve("storage"));
        UUID id = UUID.randomUUID();

        var meta = new DocumentMeta(
                id, "alice", "../secret.txt",
                "secret.txt", "ACTIVE");

        assertThrows(IllegalStateException.class,
                () -> reader(root, meta).readOwned(id, "alice"));
    }

    @Test
    void oversizedFileIsRejected() throws Exception {
        Path root = Files.createDirectory(temp.resolve("storage"));

        Files.write(root.resolve(KEY),
                new byte[256 * 1024 + 1]);

        UUID id = UUID.randomUUID();
        var meta = new DocumentMeta(
                id, "alice", KEY, "big.bin", "ACTIVE");

        var ex = assertThrows(ResponseStatusException.class,
                () -> reader(root, meta).readOwned(id, "alice"));

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE,
                ex.getStatusCode());
    }

    @Test
    void nonActiveFileIsNotReadable() throws Exception {
        Path root = Files.createDirectory(temp.resolve("storage"));
        Files.writeString(root.resolve(KEY), "Draft");

        UUID id = UUID.randomUUID();
        var meta = new DocumentMeta(
                id, "alice", KEY, "draft.txt", "QUARANTINED");

        var ex = assertThrows(ResponseStatusException.class,
                () -> reader(root, meta).readOwned(id, "alice"));

        assertEquals(HttpStatus.NOT_FOUND,
                ex.getStatusCode());
    }
}
```

These assertions do not merely test "typing `../` makes Spring Security return 403"; they prove the **storage service rejects bad metadata** and never reads another owner's file. In production, never give actors an API that updates `storageKey` directly.

### 15.2. Symlink Testing — Conditional on Operating System

Add this method to the test class above:

```java
import java.io.IOException;
import org.junit.jupiter.api.Assumptions;

@Test
void finalComponentSymlinkDoesNotEscapeRoot() throws Exception {
    Path root = Files.createDirectory(temp.resolve("storage"));
    Path outside = Files.writeString(
            temp.resolve("outside.txt"), "Do not read");

    try {
        Files.createSymbolicLink(root.resolve(KEY), outside);
    } catch (IOException | UnsupportedOperationException
             | SecurityException unsupported) {
        Assumptions.assumeTrue(
                false, "Test filesystem does not support symlinks");
    }

    UUID id = UUID.randomUUID();
    var meta = new DocumentMeta(
            id, "alice", KEY, "report.txt", "ACTIVE");

    assertThrows(ResponseStatusException.class,
            () -> reader(root, meta).readOwned(id, "alice"));
}
```

Some Windows setups require special privileges to create symbolic links. The test can **skip conditionally**, yet your CI/staging pipeline should include at least one environment supporting symlinks to exercise this check. A skipped symlink test is not proof that symlink policies work.

### 15.3. Testing Sibling Prefixes and Relative Paths

For `RelativePathGuard` in Section 9:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RelativePathGuardTests {

    @TempDir
    Path temp;

    @Test
    void siblingDirectoryWithSimilarPrefixIsNotInsideRoot()
            throws Exception {

        Path root = Files.createDirectory(temp.resolve("docs"));
        Path sibling = Files.createDirectory(
                temp.resolve("docs-backup"));
        Files.writeString(
                sibling.resolve("hidden.txt"), "Private content");

        var guard = new RelativePathGuard(root);

        assertThrows(SecurityException.class, () ->
                guard.resolveExisting(
                        "../docs-backup/hidden.txt"));
    }

    @Test
    void ordinaryFileInRootCanBeResolved()
            throws Exception {

        Path root = Files.createDirectory(temp.resolve("docs"));
        Path expected = Files.writeString(
                root.resolve("public.txt"), "Public");

        var guard = new RelativePathGuard(root);

        assertEquals(expected.toRealPath(),
                guard.resolveExisting("public.txt"));
    }
}
```

This test shows `Path.startsWith` properly distinguishes `docs` from `docs-backup` while `toRealPath` confirms the file exists. It **does not test all Windows path aliases or symlink races**.

### 15.4. Gaps Relative to Production Environments

| Condition | Where to Verify |
| --- | --- |
| Final and parent-component symlinks | Filesystem tests on supporting providers + OS integration |
| Hard links or bind mounts | OS/filesystem integration, permissions, and deployment review |
| Windows UNC/device/trailing-dot semantics | Windows CI or staging if deploying on Windows |
| Container volume permissions | Integration tests on real containers/clusters |
| Read-after-revoke | Domain/service tests after mutating metadata state |
| Storage object modified mid-stream | File-handle/stream lifecycle and concurrency tests |
| Huge, sparse, or special files | Resource-limit tests against isolated storage |
| Static routes exposing private root | HTTP integration tests on the deployed app |
| Data rollback/cleanup on upload/unzip errors | Service/job integration tests with a staging directory |

## 16. MockMvc: HTTP Security Does Not Replace File-Path Tests

Unit tests on `PrivateDocumentReader` verify owner/key/root file-reading logic. HTTP tests verify **Spring Security blocks unprivileged requests before calling the reader** and the controller never lets clients supply raw paths.

Examples use Spring Boot 3.4+ / Spring Framework 6.2+ with `@MockitoBean`. On Boot 3.2/3.3, use the corresponding mock bean annotation.

### 16.1. MockMvc with Security Chain and Mocked Reader

```java
import static org.hamcrest.Matchers.startsWith;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.server.ResponseStatusException;

@WebMvcTest(DocumentDownloadController.class)
@Import(DocumentDownloadSecurity.class)
class DocumentDownloadHttpTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    PrivateDocumentReader reader;

    private static final UUID ID = UUID.fromString(
            "37a41e70-74e0-4b49-9817-b3ad20d2397c");

    @Test
    void viewerCannotReachFileReader() throws Exception {
        mvc.perform(get("/documents/" + ID + "/download")
                        .with(user("bob").roles("VIEWER")))
                .andExpect(status().isForbidden());

        verifyNoInteractions(reader);
    }

    @Test
    void allowedRouteStillRequiresDocumentOwnership()
            throws Exception {

        when(reader.readOwned(ID, "bob"))
                .thenThrow(new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        mvc.perform(get("/documents/" + ID + "/download")
                        .with(user("bob").roles("DOCUMENT_READER")))
                .andExpect(status().isNotFound());

        verify(reader).readOwned(ID, "bob");
    }

    @Test
    void allowedOwnerDownloadsAsAttachment()
            throws Exception {

        byte[] content = "Document".getBytes(
                StandardCharsets.UTF_8);

        when(reader.readOwned(ID, "alice"))
                .thenReturn(new DownloadPayload(
                        content, "report.txt"));

        mvc.perform(get("/documents/" + ID + "/download")
                        .with(user("alice")
                                .roles("DOCUMENT_READER")))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.CONTENT_DISPOSITION,
                        startsWith("attachment;")))
                .andExpect(header().string(
                        "X-Content-Type-Options", "nosniff"))
                .andExpect(content().bytes(content));

        verify(reader).readOwned(ID, "alice");
    }

    @Test
    void malformedDocumentIdNeverCallsReader() throws Exception {
        mvc.perform(get("/documents/not-a-uuid/download")
                        .with(user("alice")
                                .roles("DOCUMENT_READER")))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(reader);
    }
}
```

**Limitation:** `reader` is mocked, so this test opens no real files, checks no symlinks, and proves no tenant scoping on its own. Pair it with `PrivateDocumentReaderTests` and production-like storage tests.

### 16.2. Never Treat Any Random 403 as Traversal Proof

If Spring Security blocks `/documents/../../...` before the controller, that only shows the **HTTP URL path** failed the filter under your test config. Another endpoint taking `?name=...` or JSON `{"filePath":"..."}` on a normal-looking URL could still be vulnerable.

Tests should distinguish:

- **HTTP 403:** route authorization or firewall rejection.
- **HTTP 400:** invalid UUID or path grammar.
- **HTTP 404:** nonexistent, wrong owner, or non-`ACTIVE` document.
- **Storage error:** missing file, volume failure, or wrong OS permissions.
- **Traversal blocked:** service never opens paths outside storage root, even when hidden in metadata.

Filter order and container path normalization vary, so **do not hardcode one single status code** for all encoded traversal URLs across deployments. Test on the real HTTP stack and verify **no sensitive file reads occurred**.

## 17. WebTestClient for WebFlux: Security and Reactive File Reads

On Reactive stacks, `WebTestClient` supports `SecurityMockServerConfigurers.mockUser` when bound directly to the application context.

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

@WebFluxTest(ReactiveDownloadController.class)
@Import(ReactiveDocumentDownloadSecurity.class)
class ReactiveDocumentHttpTests {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReactiveDocumentDownloadService reader;

    private WebTestClient client;

    private static final UUID ID = UUID.fromString(
            "37a41e70-74e0-4b49-9817-b3ad20d2397c");

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void viewerCannotRead() {
        client.mutateWith(mockUser("viewer").roles("VIEWER"))
                .get()
                .uri("/reactive/documents/" + ID + "/download")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(reader);
    }

    @Test
    void permittedUserDownloadsOnlyThroughReader() {
        byte[] file = "Small file".getBytes(
                StandardCharsets.UTF_8);

        when(reader.readOwned(ID, "alice"))
                .thenReturn(Mono.just(new DownloadPayload(
                        file, "report.txt")));

        client.mutateWith(mockUser("alice")
                        .roles("DOCUMENT_READER"))
                .get()
                .uri("/reactive/documents/" + ID + "/download")
                .exchange()
                .expectStatus().isOk()
                .expectHeader()
                    .valueMatches(
                            HttpHeaders.CONTENT_DISPOSITION,
                            "attachment;.*")
                .expectBody()
                    .isEqualTo(file);

        verify(reader).readOwned(ID, "alice");
    }
}
```

**Mocked `WebTestClient`** does not replace OS permission tests, file-handle race tests, or real HTTP server/proxy tests. When hitting a real `RANDOM_PORT` server, authenticate using real HTTP sessions/cookies; `mockUser` in a bound application context does not inject principals into external network servers.

### 17.1. CSRF in GET Downloads and Mutating Operations

Ordinary GET downloads are **read-only** and require no CSRF token by default. If your app logs audits or download counts, evaluate that secondary side effect, yet never use GET to **delete, rename, or grant access to documents**.

POST/PATCH/DELETE endpoints under browser cookie sessions must retain CSRF per threat model alongside dedicated file authorization. Never disable CSRF globally because one upload/download test returned 403.

## 18. URL Normalization and Spring Security HTTP Firewall

Servlet `StrictHttpFirewall` rejects many malformed URLs, paths, and methods to prevent discrepancies between security matchers and the servlet container.

Still, **file-path policy is a separate responsibility**:

- The firewall may reject dot segments or encoded slashes in the *request path*, yet **never reads the database** or constrains every `@RequestParam fileName`.
- Servlet containers, reverse proxies, and apps can normalize or decode differently. Never relax the firewall to pass arbitrary paths into download controllers.
- In WebFlux, filter chains and route parsing use Reactive mechanisms; never copy Servlet `StrictHttpFirewall` assuming full-app coverage.
- A matcher like `hasRole("DOCUMENT_READER")` guards the **endpoint type**, not record ownership, tenancy, or symlinks.
- `permitAll()` keeps requests inside the security chain; `web.ignoring()` bypasses the chain and can drop headers/filters. Either way, neither replaces filesystem authorization.

### 18.1. Never Expose the Private Root via Static Resource Configuration

Dangerous configuration in an app with a private directory:

```java
// DO NOT USE for document stores requiring per-record authorization.
@Override
public void addResourceHandlers(ResourceHandlerRegistry registry) {
    registry.addResourceHandler("/private-files/**")
            .addResourceLocations(
                    "file:/srv/app-private/documents/");
}
```

Spring resource handlers and path resolvers restrict locations within the handler per configuration, yet **they do not check per-record owner/tenant permissions**. Exposing a private root as static/public resources—especially if `permitAll` or ignored—leaks files to unauthorized callers.

For private downloads, use **controller/service authorization** as shown above or an authorized storage gateway. Reserve static resource locations strictly for genuinely public assets under explicit policy.

### 18.2. Local Template Includes and File Resources

Beyond downloads, audit places where the app uses:

- `FileSystemResource(userPath)` or `PathResource(userPath)`.
- `ResourceLoader.getResource("file:" + userInput)`.
- Template resolvers, email/PDF templates, and `include` directives taking filenames from requests.
- Config/export/import services opening `FileInputStream` or `RandomAccessFile` with client-chosen names.
- Plugin loaders or dynamic template names.
- XML/Markdown/PDF converters reading files referenced in user content.

These paths can suffer traversal even with no `/download` endpoint. Prefer **mapping template IDs to a deployed, reviewed list of resources**, never assembling file paths from user input.

### 18.3. Path Traversal and SSRF Are Distinct Boundaries

- **Path traversal:** the program reads or writes the wrong **filesystem file** or object key.
- **SSRF:** the program connects to the wrong **network destination** influenced by user input.
- An API opening user-supplied URLs may support `file:`, or an HTML renderer may fetch external URLs; at that point the two boundaries intersect.

A file URL or include path must never be treated as a safe network URL or validated using an SSRF host allowlist. Each mechanism needs its own parsing, allowlists, and access controls.

## 19. Common Business Scenarios

### 19.1. Multi-Tenant Documents Sharing One Root Directory

A system stores all files in a single root for operational simplicity:

```text
/srv/app-private/documents/
  0123456789abcdef0123456789abcdef.blob
  bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.blob
  cccccccccccccccccccccccccccccccc.blob
```

All files are **inside the root**, with zero traversal. Yet if a Tenant A user sends a document ID belonging to Tenant B and the service checks only `root.resolve(key)` before reading, that is **broken object-level authorization**.

Fix: metadata must bind tenant and owner; controllers obtain the actor from Spring Security; services verify membership/grants from trusted data before reading keys. Database row-level security or bucket policies can add defense in depth, yet never trust a client-selected `tenantId` as proof of permission.

### 19.2. Revoked File Still Accessible via Direct Download URL

A download link with a random ID can remain in bookmarks or logs. If a user is removed from a tenant while the endpoint only checks file existence, they can keep downloading.

Every request must check **current permissions**, record state, and TTL/revocation policy. When using signed object URLs, remember URLs remain valid until expiry—choose short TTLs and compatible revocation strategies.

### 19.3. Archives Imported by Background Jobs

A background job picks up a ZIP from an API, stages it, and publishes files for viewers. Even though the HTTP upload passed CSRF, archive entry names remain untrusted. Extraction must:

- Reject traversal/absolute entries and disallowed symlinks/hardlinks.
- Cap entry count, uncompressed size, nesting depth, and processing time.
- Avoid overwriting existing files or extracting directly into production storage roots.
- Scan contents by file type and verify metadata/owner before publishing.
- Clean up staging directories if the job fails or aborts.

Background jobs bypass the HTTP security chain when executing, so **you cannot rely on upload-time CSRF** to protect file I/O inside the job.

### 19.4. Valid Filename Containing Active Content

A file named `help.html` inside the allowed root with a valid owner can still trigger XSS if browsers render it inline from the application's origin. Even without path traversal, you still need **content-type validation, response headers, and origin isolation**.

A secure system controls both **which file is read** and **what the browser does with those bytes**.


## 20. Troubleshooting Download or Import Security Failures

| Symptom | Causes to Investigate | How to Verify and Fix |
| --- | --- | --- |
| `?name=../../...` reads files outside root | Controller/service uses raw request paths | Switch to opaque document IDs and catalog; enforce key grammar + root containment. |
| `../` blocked, yet path escape still works | Regex/string filter misses OS quirks, encodings, or symlinks | Stop writing custom path sanitizers; use ID mapping, `Path`, and root ownership. |
| `startsWith` returns true for sibling directory | `String.startsWith` used instead of `Path.startsWith` | Compare path components; add real-path containment where needed. |
| `normalize()` passes, yet file sits outside root | Symlink inside the path | Check real paths, symlink policy, and block writes inside the tree. |
| `toRealPath` passes, yet open reads another file | Check–open race window | Open via directory handles where supported; keep roots immutable and OS-isolated. |
| `NOFOLLOW_LINKS` on final file, yet parent symlink escapes | Guards only the final component | Keep parent directories non-user-writable; traverse directories with handle-based APIs. |
| Unprivileged user downloads files | Missing security matcher/chain or static exposure | Audit HTTP chains, static resource mappings, and route tests. |
| Authorized role downloads another user's document | Missing owner/tenant check in service | Bind records to server-side principal; add cross-user tests. |
| Unpredictable UUID link still works after revocation | Endpoint checks only ID existence | Verify live state and grants on every read; set TTL and revocation rules. |
| `QUARANTINED` file can still be downloaded | Service omits state validation | Reject before opening; permit only `ACTIVE` per contract. |
| `MockMvc` passes while production leaks files | Mocked reader hides bad static handlers, proxies, or volumes | Combine filesystem unit tests, app integration tests, and deployment checks. |
| Missing file returns 500 with full disk path | Raw `IOException` leaked to HTTP response | Map not-found cleanly; log internally with redaction and correlation ID. |
| Large files crash server with OOM | `readAllBytes` or missing size cap | Use bounded reads/streaming, quotas, and concurrency caps. |
| Browser executes scripts in downloaded HTML | Uncontrolled inline rendering | Force attachment, verified content type, `nosniff`, and isolated/sandboxed previews. |
| ZIP extracts outside staging folder | Raw entry names used as destinations | Allowlist entry grammar, normalize/contain, OS-isolate, enforce bounds. |
| Archive overwrites existing files on collision | Overwrites enabled or duplicate entries unchecked | Use `CREATE_NEW`, isolated staging, bounds, and rollback. |
| Uploaded file overwrites another user's file | `getOriginalFilename()` used as disk key | Server-generated keys, exclusive create, private root, owner metadata. |
| Linux tests pass while Windows fails | Drive-relative paths, UNC, reserved names, ADS, case-folding | Test on deployment OS; use provider-aware checks and ID mapping. |
| Cross-tenant S3 object access | Client supplies bucket or key directly | Catalog lookup and authorization before SDK reads or signed URLs. |
| GET download unexpectedly demands CSRF | Custom CSRF matcher or non-GET request method | Check method, chain, and CSRF policy without disabling CSRF globally. |
| Multipart POST without CSRF creates temp files | Multipart parsing runs before security | Fix filter order / header tokens and enforce proxy/container upload limits. |
| Logs expose paths containing secrets | File exceptions or request logs record raw paths | Never expose absolute paths; log IDs/error classes with redaction. |

### 20.1. Tracing Which Boundary Failed

When investigating a path traversal or unauthorized file-read alert, trace step by step:

1. **Input source:** URL path/query, form, JSON, multipart filename, DB record, or archive entry?
2. **Parsing layer:** how many times was the URL decoded, and did any normalizer run after validation?
3. **Business identifier:** did the API take a document ID or a raw path? Does the ID map to a server-managed catalog?
4. **Authorization:** does the actor hold permissions for that specific record (tenant, owner, state, revocation)?
5. **Filesystem root:** is root from trusted config? Do any static/public handlers map the same volume?
6. **Path composition:** how are `Path`, storage-key grammar, real-path containment, and `NOFOLLOW_LINKS` applied?
7. **Actual opened target:** could symlinks, hard links, mounts, or races redirect the file open?
8. **Response:** is the file downloaded or rendered inline? Do errors, headers, or logs leak paths?
9. **Deployment:** are OS permissions, container mounts, and proxy URL rules configured correctly?
10. **Evidence:** which test proves the file was never opened and zero bytes were returned?

A `403` from a security matcher and a `404` from service ownership policy may both be correct while **protecting different boundaries**. Never fix a filesystem flaw by disabling the HTTP firewall or stripping authentication.

## 21. Pre-Release Review Checklist

### 21.1. API, Domain, and Database

- [ ] Never accept full filesystem paths from clients when an **opaque document ID** can be used instead.
- [ ] Map IDs server-side to storage keys and metadata; never use uploaded filenames as keys.
- [ ] Obtain user principal and tenant from authentication and trusted memberships, never unverified headers or bodies.
- [ ] Verify owner, tenant, document state, and download purpose before reading files.
- [ ] Unauthorized files return appropriate errors without leaking storage paths or topology.
- [ ] Revoked permissions take effect immediately on access; signed URLs use short TTLs and clear sharing policies.
- [ ] Jobs, batch workers, and admin endpoints also pass through domain authorization, not just HTTP controllers.

### 21.2. Filesystem and Storage

- [ ] Storage root comes from trusted deployment config, canonicalized and verified at startup.
- [ ] Private files sit outside public static resources; no web handler serves the private root directly.
- [ ] Storage-key grammar forbids separators, absolute paths, and unneeded subdirectories.
- [ ] Where relative paths are unavoidable, canonical/real-path containment is enforced and TOCTOU limits are documented.
- [ ] Untrusted users cannot rename entries, create symlinks/hard links, or alter mounts in managed directories.
- [ ] Race-sensitive threat models use directory-handle APIs or sandboxes and fail closed when unsupported.
- [ ] File size, max bytes read, concurrency, and streaming timeouts are bounded.
- [ ] Only expected file types are opened, with explicit policies for symlinks, hard links, and special files.
- [ ] Uploads use server-generated keys, exclusive creation, private staging/quarantine, and cleanup.
- [ ] ZIP/TAR extraction blocks traversal, absolute entries, disallowed links, zip bombs, and overwrites.
- [ ] Object storage buckets/keys come from authorized catalog lookups; IAM/bucket policies stay tightly scoped.
- [ ] OS accounts and container volumes run with least privilege; secrets are not mounted into storage readers unnecessarily.

### 21.3. HTTP, Sessions, and Browsers

- [ ] Servlet/WebFlux route matchers protect download, upload, export, and import endpoints accurately.
- [ ] GET downloads perform no destructive mutations; unsafe browser requests retain CSRF per threat model.
- [ ] `StrictHttpFirewall` is not relaxed to permit traversal URLs, nor are download chains ignored.
- [ ] Query/path parameters are parsed once by the framework; never re-decoded after validation.
- [ ] Download responses set safe `Content-Disposition`, media types, `nosniff`, and data-appropriate cache headers.
- [ ] HTML/SVG/active files are never rendered inline as trusted application content outside policy.
- [ ] CORS, CSP, HSTS, and session cookies are configured properly without treating them as filesystem sandboxes.
- [ ] Absolute paths, secrets, and raw exception details never appear in HTTP responses or logs.

### 21.4. Testing and Observability

- [ ] Service tests use real files in `@TempDir` covering valid/invalid owners, bad keys, states, and size limits.
- [ ] Tests cover traversal, sibling prefixes, absolute paths, and final/parent symlinks on supporting environments.
- [ ] Integration tests run on production-like OSs and filesystem providers rather than relying solely on mismatched OS unit tests.
- [ ] MockMvc/WebTestClient tests verify unauthorized roles never reach the reader and malformed IDs fail before file APIs.
- [ ] Tests exercise encoding and normalization variants through a real HTTP stack/proxy.
- [ ] Failed uploads and ZIP extractions never write outside staging and clean up partial files.
- [ ] Tests confirm static resource mappings do not expose the private root.
- [ ] Audit events log document ID, actor, and outcome without recording raw private paths.
- [ ] Monitoring tracks permission denials, download sizes, storage failures, and rejected request rates.

## 22. Practice Exercise: Fixing Document Download and ZIP Import

**Context:** A Spring Boot document management app originally exposed `GET /download?name=...`. The controller joined `name` onto `/srv/documents` and called `Files.readAllBytes`. Any user with `ROLE_USER` could download any file in the folder. Additionally, a ZIP import feature used `ZipEntry.getName()` directly as the destination path. The team plans to migrate part of the API to WebFlux.

### 22.1. Implementation Steps

1. **Diagram trust boundaries:** browser → HTTP security → controller → service → catalog → OS storage; mark where CSRF, roles, ownership, and path containment apply.
2. **Reproduce flaws in test fixtures:** create a documents folder and a file in a sibling directory; test traversal-like inputs to demonstrate legacy path-escape risk without touching real secrets.
3. **Switch the API to IDs:** change GET to `/documents/{uuid}/download`, removing `name` and `path` parameters; clients never see storage keys.
4. **Create metadata catalog:** store ID, owner, `storageKey`, state, and `originalName`, generating keys on the server inside a private flat root.
5. **Enforce ownership:** Alice reads Alice's documents; Bob cannot read them even if he knows Alice's UUID; `QUARANTINED` files are rejected.
6. **Add storage guards:** canonical root, key grammar, `Path.startsWith`, regular-file/no-follow policy; document the non-user-writable root assumption.
7. **Test symlinks:** on a symlink-capable filesystem, create a symlink inside root pointing to a dummy file outside and verify reads fail.
8. **Handle large files:** keep bounded reads for small files; explain how to switch to file-handle streaming with cancellation controls.
9. **Harden download headers:** `Content-Disposition: attachment`, `no-store`, `nosniff`, and verified/safe media types.
10. **Harden ZIP extraction:** allowlist entry names, cap counts/bytes, forbid directory traversal, use `CREATE_NEW` and private staging.
11. **Test HTTP Servlet:** `VIEWER` never reaches the reader; `DOCUMENT_READER` still fails owner checks on another user's ID; invalid IDs fail cleanly.
12. **Test WebFlux:** build a reactive adapter on `boundedElastic` for small files; test routes, roles, and responses with `WebTestClient` without blocking the event loop.
13. **Verify static mappings:** ensure no public mapping like `addResourceLocations("file:/srv/app-private/documents/")` exists.
14. **Assess deployment environment:** document OS/mount permissions, symlink support, TOCTOU exposure, and isolation or `SecureDirectoryStream` where required.
15. **Write an evidence report:** specify which tests check HTTP only, which open real files, and which verify infrastructure.

### 22.2. Grading Criteria

| Scenario | Expected Result |
| --- | --- |
| `../` or absolute path used as storage key | Rejected before opening any file. |
| Valid ID owned by Alice | Downloads the exact file when `ACTIVE`. |
| Bob knows Alice's document ID | Denied; owner check blocks access. |
| Key violates grammar | Never converted into a filesystem path. |
| Symlink inside root points outside | Read rejected when filesystem supports the test scenario. |
| File exceeds size limit | Rejected without loading full file into RAM. |
| Viewer lacks download role | Blocked at `SecurityFilterChain`; reader never called. |
| Uploaded filename contains separators | Never becomes disk path; server generates independent key. |
| ZIP contains disallowed entry | Nothing written outside staging. |
| WebFlux request | File I/O runs on appropriate scheduler while keeping owner checks. |
| Browser download | Correct attachment/content-type headers with zero root path exposure. |
| Production filesystem | Least-privilege process, private storage, no public static mapping. |

**Passing criteria:** you can explain why a path may be **lexically inside root** yet escape via symlinks, and why a file **physically inside root** may still be forbidden to a caller. Security requires protecting both the **filesystem boundary** and the **business authorization boundary**.

## 23. Summary

Five core principles:

1. **Never let clients choose OS paths.** Prefer public document ID → metadata → server-generated storage key. Upload display names must never become filesystem paths.
2. **Path validation is multi-layered.** `normalize`, `Path.startsWith`, `toRealPath`, and `NOFOLLOW_LINKS` serve distinct purposes; no single check protects a mutable directory tree against all races.
3. **Record-level authorization is independent of file location.** Authentication and role checks guard only the endpoint category; owner, tenant, and state must be verified on every download.
4. **Control writes and imports too.** Uploads, archive extraction, and object storage can cause path/key traversal or overwrites; staging, exclusive creation, quotas, and cleanup are essential.
5. **Defense in depth.** Spring Security enforces HTTP/browser policies; services and OS controls enforce path containment, file access, response headers, and least privilege across both Servlet and Reactive stacks.

A review question for every file-reading feature is:

> **"Which value determines the actual file opened on disk, who authorized access to that specific document, and does the system preserve those guarantees all the way to the moment the file is opened?"**

## References

- [OWASP — Path Traversal Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Path_Traversal_Prevention_Cheat_Sheet.html): ID mapping preference, containment, and filesystem caveats.
- [OWASP — Path Traversal Attack](https://owasp.org/www-community/attacks/Path_Traversal): attack models, decoding, and path handling.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): upload filenames, quotas, storage, and content checks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): owner/tenant/object-level access control.
- [OWASP — Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): ID mapping and per-object authorization.
- [MITRE — CWE-22 Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html): definitions, causes, and traversal mitigations.
- [MITRE — CWE-23 Relative Path Traversal](https://cwe.mitre.org/data/definitions/23.html): traversal via relative paths.
- [MITRE — CWE-59 Improper Link Resolution Before File Access](https://cwe.mitre.org/data/definitions/59.html): links/symlinks and file-access risks.
- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `normalize`, `resolve`, `startsWith`, and `toRealPath`.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `isRegularFile`, `newByteChannel`, and link options.
- [Java SE 17 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle-relative operations and race-resistant file access.
- [Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [Spring Security — HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): URL normalization scope and request rejection.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): URL/method/role authorization.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): protecting unsafe browser requests.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): WebFlux controllers and the Reactive model.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): reactive buffer lifecycle and streaming considerations.
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): servlet HTTP security test integration.
- [Spring Security — WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): reactive HTTP security test integration.
