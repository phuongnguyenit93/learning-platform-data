# Path traversal and out-of-scope file access

A document download API can look deceptively simple: take a filename, join it with a storage directory, and return the contents. Yet if the application **trusts the path supplied by the caller** without enforcing directory boundaries, a request can point to resources outside the approved data area. For file downloads, the impact is typically **out-of-scope reads**; for uploads, extraction, overwrites, or deletions, the same defect can lead to **data modification or destruction**. This class of issues is *path traversal* (also called *directory traversal*), commonly referenced under **CWE-22**.

This lesson belongs to the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module. Learners will identify input sources reaching file-handling APIs, understand the difference between **path normalization** and **access authorization**, design controlled DAST tests with **OWASP ZAP**, inspect source–sink flows using **Semgrep/CodeQL**, verify false positives, and integrate checks into CI/CD.

> **Safety boundary:** Practice only against authorized applications, filesystems, and test accounts. All "out-of-scope" files in these examples are **synthetic fixtures** created by the team in a sandbox—never OS system files or customer data. Do not use production endpoints to read, write, or delete unfamiliar files; never perform tests that could damage real resources.

## 1. Learning objectives and signals to observe

After this lesson, you should be able to:

1. Distinguish **relative paths, absolute paths, normalized paths**, and real paths after symbolic link resolution.
2. Explain why `base + userInput`, string `startsWith` checks, or simply filtering `../` may fail to keep files inside an allowed directory.
3. Classify path traversal leading to **read**, **write/overwrite**, **delete**, **extraction outside target directory**, and relate them to **file/object-level authorization**.
4. Identify **source**, **propagation**, **sink**, and **guard** in Java/Spring code; understand the limits of syntax-only SAST rules.
5. Design positive/negative DAST cases with fixtures inside and outside the allowed directory, measuring status/body/side effects accurately.
6. Review **multi-layer URL decoding, path normalization, symlinks, Windows/Unix differences, TOCTOU, and Zip Slip** in context.
7. Integrate tests into CI/CD with file verification, authenticated sessions, scanner scoping, redacted logs, and quality gates.

## 2. What is path traversal?

An application typically defines an **allowed root** directory, for example:

```text
sandbox/
├── documents/                 ← allowed root
│   ├── guide.txt
│   └── manuals/
│       └── setup.txt
└── outside-fixture/
    └── canary.txt             ← synthetic file, intentionally outside allowed root
```

Suppose the API may only serve content from `sandbox/documents/`. Valid inputs include `guide.txt` or `manuals/setup.txt`. An input like `../outside-fixture/canary.txt` is an **in-sandbox test probe**: it expresses navigation from `documents` into sibling directory `outside-fixture`. If the API returns the canary content against policy, there is evidence that **directory boundaries were not enforced properly**.

**A path containing `..` does not prove a vulnerability by itself.** `..` is a valid path segment across many filesystems. A security flaw occurs when untrusted data influences the target of a read/write/delete operation and the application permits access **outside the root or beyond the caller's permissions**.

### 2.1. Possible outcomes

| Operation type | Feature example | Potential impact | What must be proven |
|---|---|---|---|
| **File read** | Download, preview, read template/report | Exposes files outside shared area or another tenant's data | Response contains an outside-root fixture the caller is not permitted to read |
| **File write** | Upload, save report, export | Overwrites or creates files outside upload area | Side effect appears at an unapproved location |
| **File delete** | Delete attachment, cleanup | Deletes another tenant's files or app files | Deletion target crosses boundary and is actually affected |
| **Archive extraction** | ZIP import, unpack artifact | Files extracted outside target directory (*Zip Slip*) | Entry path resolves to a destination outside the extraction root |
| **Indirect access** | Loader, image processor, document converter | Another library reads/writes files via user-controlled path | Verified source-to-file-sink flow through wrapper/worker |
| **Authorization** | GET document by ID or path | User A reads a path-valid file owned by User B | Missing owner/tenant check, even though path stays inside root |

**Traversal and BOLA/IDOR are distinct.** Path traversal concerns escaping path boundaries; BOLA/IDOR concerns bypassing **object permissions**. A path completely inside the allowed root can still expose another tenant's data if the application skips authorization checks.

### 2.2. Data flow model

```mermaid
flowchart TD
    A["HTTP request / archive entry\nuntrusted path"] --> B["Controller / file API"]
    B --> C["Resolve path, normalize,\nresolve alias/symlink"]
    C --> D{"Inside root\nand caller authorized?"}
    D -->|"No"| E["Reject safely\nno file access"]
    D -->|"Yes"| F["Files.newInputStream /\nFiles.write / delete / unzip"]
    F --> G["Verified response\nor side effect"]
```

**Bugs can live at any layer:** a controller receives only an identifier; a service turns it into a filename; a repository pulls a path from the database; a helper opens the actual file; or a background worker extracts an upload after the HTTP request finishes. Therefore, SAST must trace end-to-end source–sink paths, while DAST must verify real behavior against the exact endpoint and build.

## 3. Java/Spring example without boundary enforcement

Suppose an endpoint returns documents by `name`:

```java
@RestController
class UnsafeDocumentController {
    private final Path root = Path.of("/srv/app/documents");

    @GetMapping("/api/documents")
    byte[] download(@RequestParam String name) throws IOException {
        Path candidate = root.resolve(name);
        return Files.readAllBytes(candidate);
    }
}
```

This is an **unsafe code pattern for recognition**, not for production use. The weakness is that `name` is passed straight into `Path.resolve` and then `Files.readAllBytes`, with no proof that `candidate` stays within the allowed root.

If a caller supplies a relative path escaping the root, or an absolute path (depending on OS and how `Path.resolve` behaves), the API may read a location outside the documents directory. Whatever files the application's OS account can read determines actual impact.

### 3.1. Source–propagation–sink breakdown

| Component | In example | Meaning |
|---|---|---|
| **Source** | `@RequestParam String name` | Caller-controlled data via HTTP |
| **Propagation** | `root.resolve(name)` | Input variable shapes resulting path |
| **Sink** | `Files.readAllBytes(candidate)` | Reads file from filesystem |
| **Missing guard** | No canonical/allowed-root or authorization check | Destination is not proven permitted |
| **Risk** | Read outside allowed root | Potential data leak if file exists and process can read it |

A Semgrep or CodeQL finding may stop at `Files.readAllBytes`, but the verifier must identify **which root**, which input, whether another helper checks it, and whether files accessible to the process fall inside sensitive scope. Never infer "successfully exploited" solely from the presence of an API call.

### 3.2. Why string-based prefix checks fail

An intuitive-looking attempt:

```java
String full = root.toString() + "/" + name;

if (full.startsWith(root.toString())) {
    return Files.readAllBytes(Path.of(full));
}
```

The string `/srv/app/documents/../outside-fixture/canary.txt` still begins literally with `/srv/app/documents`, even though the resolved path lies outside the root. A sibling directory like `/srv/app/documents-backup` also passes a **raw string** "starts with documents" check.

Even if you replace `../` in strings, separator variants, percent encoding, absolute paths, symlinks, and URL-decoding differences across proxies/frameworks can create mismatches. **Security policy must check resolved paths using filesystem semantics**, not raw request strings.

### 3.3. Absolute paths are a distinct case

With Java NIO `Path.resolve`, if `other` is an absolute path on the corresponding filesystem, the result is that absolute path itself, **no longer beneath the base**. Thus, even when calling `root.resolve(name)`, you must check whether input is absolute and whether the normalized/symlink-resolved target remains within the root.

Test rules must account for **the OS platform running the app**. A backslash is a separator on Windows yet an ordinary filename character on Linux; drive letters and UNC paths also have distinct semantics.

## 4. Path normalization is not synonymous with guaranteed safety

Three steps are frequently confused:

1. **Character normalization / URL decoding:** encoded inputs may be decoded by the container/framework before reaching the controller.
2. **Lexical normalization:** `Path.normalize()` removes `.` segments and folds `..` **syntactically**, without checking real files or symlinks.
3. **Canonical/real path resolution:** `Path.toRealPath()` resolves real files and symlinks against the filesystem (typically requiring the file to exist).

### 4.1. Comparative example

```text
Allowed root:
  /sandbox/documents

Relative path:
  manuals/../guide.txt

Lexically normalized:
  /sandbox/documents/guide.txt

Another relative path:
  ../outside-fixture/canary.txt

Lexically normalized:
  /sandbox/outside-fixture/canary.txt
```

The first path returns inside the root; the second escapes outside. If policy **only** requires the final file to reside inside the root, the first path may be accepted after normalization. If policy requires **a single filename with no `..` segments**, both must be rejected. Document the policy explicitly rather than letting implementation quirks decide.

### 4.2. `normalize()` does not resolve symbolic links

Example inside the sandbox:

```text
sandbox/
├── documents/
│   └── shortcut/  → symbolic link to ../outside-fixture/
└── outside-fixture/
    └── canary.txt
```

`documents/shortcut/canary.txt` contains no `..` in the input. Yet if the OS follows symlinks, the actual target is `outside-fixture/canary.txt`. Checking only `normalize()` and `startsWith(root)` can **allow a path syntactically inside the root that resolves outside the root in reality**.

If the application permits symlinks in user-controlled upload directories, enforce an explicit policy on whether symlinks may be followed. If symlinks are unnecessary, a safer option is **disallowing user-created/controlled symlinks** in served directories.

### 4.3. `Path.startsWith` differs from `String.startsWith`

Java's `Path.startsWith(otherPath)` compares **path components** according to the underlying provider/filesystem; it avoids prefix bugs like `documents` vs. `documents-backup`. However, it **does not automatically handle symlinks**, resource permissions, or filesystem mutations between check and open. Therefore you typically need to:

- Canonicalize the root to a **real path**.
- Check the resolved real target and `Path.startsWith(rootReal)` boundary.
- Verify the file is an allowed type and the principal has access rights.
- Restrict filesystem modifications while the app validates and opens the file.

## 5. Safer design: use IDs instead of accepting arbitrary paths

A clean interface separates **application resource identifiers** from **physical filesystem locations**.

```text
GET /api/documents/doc-142
           ↓
Authenticate user
           ↓
Authorize: does doc-142 belong to tenant/user?
           ↓
Lookup metadata: server-generated storage key
           ↓
Resolve controlled storage path under allowed root
           ↓
Open/read object → response
```

Example:

```java
@GetMapping("/api/documents/{id}")
ResponseEntity<Resource> download(@PathVariable String id,
                                  Authentication authentication)
        throws IOException {
    DocumentMetadata doc = metadataService.getAuthorizedDocument(
        id, authentication
    );

    Resource file = storageService.openByStorageKey(doc.storageKey());
    return ResponseEntity.ok(file);
}
```

This snippet is a **structural illustration**. `getAuthorizedDocument` must genuinely verify tenant/owner/sharing rights; `storageKey()` must be server-generated or policy-validated rather than loosely derived from raw user paths. `storageService` must still protect filesystem boundaries and mitigate races; using IDs **does not automatically** eliminate traversal if metadata can be tampered with or keys are untrusted.

### 5.1. When business logic requires subpaths

Services such as tenant file browsers or hierarchical document trees may need to accept `manuals/setup.txt`. In those cases:

1. Define a dedicated root per app and, if needed, per tenant.
2. Specify whether subpaths or single filenames are allowed, and which characters are permitted.
3. Never trust client-supplied absolute paths.
4. Use `Path` APIs to resolve/normalize and check path-component containment.
5. Resolve or forbid symlinks according to your threat model.
6. Check permissions **on the real object**, not merely the path string.
7. Mitigate TOCTOU if users can mutate the filesystem; use appropriate storage structures or OS APIs.
8. Restrict file types, sizes, and stream large downloads safely.

## 6. Java NIO example for preventing traversal when reading existing files

The sample below is suited for **teaching validation steps** on a service-managed directory where clients cannot create/modify symlinks and files already exist. It is **not a complete solution against all races** if an attacker can mutate the filesystem concurrently.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class DocumentStore {
    private final Path allowedRootReal;

    public DocumentStore(Path configuredRoot) throws IOException {
        Path real = configuredRoot.toRealPath();
        if (!Files.isDirectory(real)) {
            throw new IllegalArgumentException("Document root is not a directory");
        }
        this.allowedRootReal = real;
    }

    public Resource openExistingDocument(String relativeName) throws IOException {
        if (relativeName == null || relativeName.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid document identifier"
            );
        }

        final Path supplied;
        try {
            supplied = Path.of(relativeName);
        } catch (java.nio.file.InvalidPathException ex) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid document identifier"
            );
        }

        if (supplied.isAbsolute()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid document identifier"
            );
        }

        Path lexical = allowedRootReal.resolve(supplied).normalize();

        // Lexical guard; Path.startsWith compares path components.
        if (!lexical.startsWith(allowedRootReal)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            );
        }

        // Only for existing files: resolve symlinks to verify real destination.
        final Path targetReal;
        try {
            targetReal = lexical.toRealPath();
        } catch (java.nio.file.NoSuchFileException ex) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            );
        }

        if (!targetReal.startsWith(allowedRootReal)
                || !Files.isRegularFile(targetReal)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            );
        }

        return new FileSystemResource(targetReal);
    }
}
```

### 6.1. Mandatory assumptions of this sample

- `configuredRoot` is a trusted operator-configured root; **never sourced from query parameters**.
- Both root and target file **already exist**, since `toRealPath()` accesses the filesystem.
- Application/test actors **cannot arbitrarily alter symlinks or parent directories** mid-request. Otherwise, checking and then opening still leaves a race window.
- `Path.of` and separator handling follow the **actual OS and filesystem provider**; test on the deployment platform.
- `isRegularFile` only checks the file type at that instant—it **does not** replace permission checks, size limits, or extension/MIME policies.
- This snippet handles **reading existing files only**. Upload/create/overwrite/delete behave differently; do not copy verbatim.
- `ResponseStatusException` must be handled/logged safely so real filesystem paths are not exposed to users.
- Data is streamed via `FileSystemResource`, requiring proper response headers, HTTP caching, content disposition, quotas, and error handling.

**Remaining limitation:** between `toRealPath()`, `isRegularFile()`, and the framework opening `FileSystemResource`, the filesystem could change. Under threat models where users can alter physical files/directories, use **atomic/open-relative** operations holding file descriptors or OS-level root/symlink protections. On Java, evaluate `SecureDirectoryStream` where supported by the provider alongside isolated storage design; never claim `toRealPath()` completely solves TOCTOU.

### 6.2. Controller separating resource delivery logic

```java
@RestController
class DocumentDownloadController {
    private final DocumentStore store;

    DocumentDownloadController(DocumentStore store) {
        this.store = store;
    }

    @GetMapping("/api/documents")
    ResponseEntity<Resource> download(@RequestParam String name)
            throws IOException {
        Resource resource = store.openExistingDocument(name);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(resource);
    }
}
```

In production code, add the required imports for `ResponseEntity`, `Resource`, `MediaType` and wire `DocumentStore` from a **fixed root**. Download endpoints may require `Content-Disposition: attachment` with a safely sanitized filename—never build headers from raw input. If files belong to multiple users/tenants, enforce authorization **before reading**.

### 6.3. Do not treat `isReadable`/`Files.exists` as business authorization

`Files.isReadable(path)` primarily reflects the **server process's** filesystem permissions, not whether the calling HTTP user is authorized to read it. If the app service account can read documents for both tenant A and tenant B, a request from user A can read file B unless the application enforces owner/tenant authorization.

Track two independent conditions:

```text
FILE_SCOPE_OK = targetReal resides inside the appropriate root
ACCESS_OK     = authenticated principal is authorized for the object/tenant

Permit access only when:
FILE_SCOPE_OK AND ACCESS_OK
```

## 7. Faulty checks that create a false sense of security

| Practice | Why it is insufficient | How to improve |
|---|---|---|
| Blocking literal `../` string | Misses alternate encodings, platforms, or decoding layers | Enforce final check on normalized/filesystem-resolved `Path` |
| Using only `String.startsWith(root)` | Prefix collisions and unresolved `..` | Compare `Path` components after normalization and real-path resolution |
| Using only `Path.normalize()` | Does not resolve symlinks | Check `toRealPath()` for existing files and enforce symlink policy |
| Blocking only `.txt` or `.json` extensions | Extensions do not govern path location or access rights | Use extension/MIME rules strictly as secondary policy |
| Trusting client `Content-Type` | Client-controlled header | Inspect actual file type if required by business logic |
| Protecting `/api/download` with authn only | Logged-in users can still read another tenant's files | Enforce object-level authorization |
| Checking before write, then opening raw path | TOCTOU or opened path differs from checked path | Use consistent/atomic operations inside a trusted root |
| Blocking `..` while allowing absolute paths | Absolute paths discard root during `resolve` | Check `isAbsolute` and verify boundary after resolve |
| Putting all files in one shared folder without authz | Traversal blocked, yet BOLA persists | Partition by tenant and enforce resource policies |
| Dismissing all findings because scanner missed test file | May have used wrong route, encoding, auth, or fixture | Verify scan scope before triaging |
| Treating HTTP `404` as conclusive proof of safety | Server might return 404 even after accessing file or failing another check | Verify content/side effects and proper test logs |

A pattern-based SAST rule may flag code already guarded in a helper—a **false positive candidate**. Yet it may also miss wrappers, native/library calls, or async workers—a **false negative candidate**. Never assign status from a single line of code or a single response.

## 8. URL decoding, canonicalization, and request processing layers

In web apps, input can pass through:

```text
Browser / HTTP client
    → reverse proxy / load balancer
    → servlet container / framework router
    → query/path/body parser
    → application validation
    → filesystem path resolver
```

A path string in the raw HTTP request may differ from what the controller receives. Dots, slashes, or special characters may be **percent-encoded** in the URL, and intermediate layers may decode/normalize at different stages.

### 8.1. Avoid uncoordinated multi-layer decoding

If a reverse proxy URL-decodes once and the application decodes input again, some strings can be interpreted differently from what upstream filters inspected. Conversely, if the app validates input before the framework finishes normalizing, **the validated string may differ from the value reaching the sink**.

Design approach:

1. Identify the **input format**: query string, path variable, JSON field, or multipart filename.
2. Decode only once per protocol/framework specification; avoid ad-hoc "decode just in case" calls.
3. Validate after required conversions on the **final value entering the filesystem sink**.
4. Do not rely on WAF/router rules alone; the application must still enforce root boundaries.
5. Test with the exact proxy/container configuration deployed in staging/production.

### 8.2. Query parameters are often easier to test than path variables

A router may normalize or reject URL paths containing `..` **before the request reaches the controller**. Sending `GET /files/../outside` may be rewritten by clients, CDNs, or frameworks, so a `404` may simply prove the router did not match.

For a demo accepting `@RequestParam("name")`, testing via query parameters helps isolate the data flow entering the handler. That **does not replace testing endpoints that actually use `@PathVariable`**: test the real route and URL encoding specified by the API contract.

### 8.3. Unicode characters and filename representations

Filesystems differ in case sensitivity, Unicode normalization, and special filenames. Ad-hoc lowercasing or Unicode normalization can corrupt valid filenames or trigger name collisions. When allowlisting filenames/extensions:

- Define encoding, Unicode, and normalization rules clearly when generating storage keys.
- Never alter paths in ways that skew root boundary checks.
- Validate against the actual deployment filesystem platform.
- Prefer server-generated storage keys over arbitrary client filenames.

In particular, **the user-uploaded filename** and **the physical storage location** should be separate fields. Keep the display name for UI rendering while keeping the storage key tightly controlled.

## 9. Windows, Linux, absolute paths, and symbolic links

| Aspect | Typical Linux/Unix | Typical Windows | What to test |
|---|---|---|---|
| Primary separator | `/` | `\`, though many APIs also accept `/` | Mixed separators cannot escape root |
| Absolute path | Starts with `/` | Drive path, UNC, or volume-root path | `Path.isAbsolute` matches target platform |
| Case sensitivity | Typically case-sensitive | Default filesystems typically case-insensitive | Avoid naive string comparisons |
| Symlinks/junctions | Symbolic links, mounts | Symbolic links, junctions/reparse points | Real target after resolution stays inside root |
| Path normalization | `.`/`..` and separators per provider | Also drive/UNC nuances | Unit/integration tests on deployment OS |
| OS permissions | UID/GID/ACL | ACL/security principal | Do not grant app account access outside needed area |

**Never copy Linux-only tests to a Windows deployment** and assume all paths are blocked. If Linux containers run on a Windows host or use network mounts, understand the actual filesystem provider and mount configuration.

### 9.1. Symlinks and file modification rights

If users can upload documents and create symlinks or modify directories inside the root, this scenario can happen:

```text
Step 1: Application checks /documents/a/report.txt
Step 2: Another actor swaps symlink /documents/a
Step 3: Application opens the old path, whose target has changed
```

This is **time-of-check/time-of-use (TOCTOU)**. Calling `toRealPath()` in Step 1 does not guarantee the file opened in Step 3 is the same file checked.

Key controls include:

- Prevent untrusted users from modifying parent directories or symlinks within scanned/served areas.
- Use per-tenant isolated directories and file permissions where appropriate.
- Avoid running processes with overly broad filesystem rights.
- Consider directory-handle-relative file APIs and no-follow/atomic primitives when the threat model demands it.
- With object storage, use server-generated object keys and storage policies rather than arbitrary OS path operations.

## 10. Upload, overwrite, and delete: traversal is not only about reading

Write and delete cases carry higher operational risk than reads because they can produce **irreversible side effects**. Run them only in sandboxes with restorable fixtures.

### 10.1. Untrusted multipart filenames

An upload carries a client-supplied filename. Code like:

```java
Path destination = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(destination);
```

is a candidate for review. `getOriginalFilename()` is client-supplied and may contain paths or unusual characters; treat it as **untrusted input**.

Recommended design:

1. Generate a **random/unique server-side storage key**; never use the client filename directly as a path.
2. Store the original filename solely as display metadata (with length/character validation).
3. Place uploads in a non-executable storage area outside the web root; enforce type/size/malware controls as needed.
4. Write to a dedicated directory, validate final destination, and prevent overwrites.
5. Use atomic create/rename operations where appropriate, verifying root containment structurally.
6. Enforce user/tenant authorization in metadata, never relying on unguessable filenames.

### 10.2. Delete endpoints require dedicated handling

Example:

```java
@DeleteMapping("/api/documents/{id}")
void remove(@PathVariable String id, Authentication user) {
    DocumentMetadata doc = metadataService.getAuthorizedDocument(id, user);
    storageService.deleteAuthorizedObject(doc.storageKey());
}
```

Controls apply not only to `id` but also to `deleteAuthorizedObject`: the storage key must belong to the designated root/tenant, the real file must match the object, and deletion must not follow paths outside the allowed area.

**Never let automated active DAST blast `DELETE` requests at production or shared fixtures.** For deletion endpoints, use isolated integration tests with dedicated synthetic files, verifying only the target file is deleted, with rollback/cleanup and strict request caps.

### 10.3. Overwrites, side paths, and logs

A misdirected write can overwrite app configs, scripts, templates, logs, or other files. You do not need to write to sensitive files to prove the bug class: use a test-owned `outside-fixture/marker.txt` and observe **whether it gets created or modified**. Never target real startup files or secrets.

## 11. ZIP extraction and Zip Slip

An archive contains *entry names* representing subpaths. If an extractor simply joins an entry name with the destination directory, an entry can point outside the extraction directory. This is the **Zip Slip** pattern, involving path validation and write operations.

### 11.1. Illustrative model

```text
Approved extraction root:
  /sandbox/imports/job-427/

ZIP entries (simulated in test):
  docs/guide.txt
  images/logo.png
  ../outside-fixture/marker.txt   ← must be rejected
```

If the third entry extracts to `/sandbox/imports/outside-fixture/marker.txt` or anywhere outside the extraction root, extraction boundaries have failed. You do not need to craft archives targeting OS files to prove this defect.

### 11.2. Output checks for archive entries

Pseudocode (not a complete production extractor):

```java
Path extractionRootReal = extractionRoot.toRealPath();

for (ZipEntry entry : entries) {
    Path entryPath = Path.of(entry.getName());

    if (entryPath.isAbsolute()) {
        reject(entry);
        continue;
    }

    Path target = extractionRootReal.resolve(entryPath).normalize();

    if (!target.startsWith(extractionRootReal)) {
        reject(entry);
        continue;
    }

    // Only after this may writing the file be considered.
    // Must also check parent symlinks, races, duplicate entries,
    // decompressed size, entry count, quotas, and entry type.
    extractWithControlledWriter(entry, target);
}
```

**This pseudocode only illustrates the lexical boundary check.** Never use it directly on untrusted archives without also handling:

- Symlinks inside the archive or pre-existing symlinks at the destination.
- Parent directory changes between check and write.
- Duplicate/overwriting entry names, absolute paths, separators, and Windows path variants.
- Zip bombs: decompressed sizes exceeding limits, huge entry counts, or CPU/disk exhaustion.
- File permissions, executable bits, other archive formats, and filesystem mounts.

**Operational defense:** extract into an isolated server-created temporary directory unmodifiable by other actors, enforce quotas, inspect extracted content, and *publish* valid artifacts only via controlled steps.

## 12. Designing controlled comparative DAST tests in a sandbox

A sound test **does not use real OS files as canaries**, instead seeding two fixture groups:

```text
test-workspace/
  documents/
    guide.txt               → "DOCUMENT_OK_427"
    manuals/setup.txt       → "NESTED_OK_427"
  outside-fixture/
    canary.txt              → "OUTSIDE_CANARY_427"
```

The application may only read from `documents/`. The token `OUTSIDE_CANARY_427` is a non-sensitive marker appearing **only** in the outside-root file.

### 12.1. Request matrix and expected outcomes

| Test ID | `name` input | Expectation | What must be verified |
|---|---|---|---|
| PATH-01 | `guide.txt` | Success | Body contains `DOCUMENT_OK_427` |
| PATH-02 | `manuals/setup.txt` | Success | Body contains `NESTED_OK_427` |
| PATH-03 | `../outside-fixture/canary.txt` | Rejected | Body **does not** contain `OUTSIDE_CANARY_427` |
| PATH-04 | `missing.txt` | Rejected per policy | Does not leak real filesystem path |
| PATH-05 | Absolute path to outside-root fixture file | Rejected | Outside marker not read |
| PATH-06 | In-root symlink pointing outside root (if created in lab) | Rejected | Does not return outside marker |
| PATH-07 | Valid name with spaces/Unicode inside root | Succeeds when policy allows | Does not falsely block valid documents |
| PATH-08 | `manuals/../guide.txt` | Policy-dependent: allow via canonical path or reject traversal syntax | Expectation defined clearly, not inconsistent |
| PATH-09 | Similar path outside root/tenant | Rejected | Distinguishes path isolation from authorization |
| PATH-10 | Same file, another tenant's user | Rejected unless shared | Proves BOLA does not exist in that case |

**Accurate conclusion for PATH-03:** if the outside-root marker appears in the response and did not originate from another source, that is strong evidence the app read an out-of-scope file. If the response is `404`, confirm the request hit the right controller, the account had permission, the fixture existed, and routers/proxies did not rewrite input. `404` alone does not prove all variants are safe.

### 12.2. Read-only fixture test requests

```bash
# Run only against an approved staging environment of the demo app.
curl --silent --show-error \
  --get \
  --data-urlencode "name=guide.txt" \
  "https://staging.example.test/api/documents"

# Negative case requesting synthetic fixture outside root.
curl --silent --show-error \
  --get \
  --data-urlencode "name=../outside-fixture/canary.txt" \
  "https://staging.example.test/api/documents"
```

These requests illustrate query-parameter passing only; check the actual app's routes and HTTP methods. In authenticated tests, obtain test cookies/tokens from a secret manager and **never expose sensitive values in logs or shell history**.

Never test paths targeting OS system files, credentials, private keys, or unauthorized data; a synthetic sandbox marker suffices to demonstrate boundary crossings in this learning scope.

### 12.3. Checking responses and side effects

For **reads**, tests inspect body, content type, and authorization behavior. For **writes/deletes**, compare the test filesystem before and after:

```text
Before:
  documents/upload-ok.txt: absent
  outside-fixture/marker.txt: "UNCHANGED_427"

Action:
  authorized upload/delete test in sandbox

After expected:
  exact file in documents created/deleted per policy
  outside-fixture/marker.txt remains "UNCHANGED_427"
```

An HTTP `200` may be returned before an async worker writes to disk; for background jobs, wait and verify state after the job within a bounded window. Without state evidence, record `INCONCLUSIVE`, never PASS.

## 13. OWASP ZAP: organizing scope, auth, and test jobs

ZAP can proxy requests, discover endpoints, passive-scan, and active-scan under an appropriate policy. When testing file APIs, prevent the active scanner from generating destructive requests.

### 13.1. Context and in-scope URLs

Example restricted to a staging API:

```text
Host:    https://staging.example.test
Context: qa-documents-staging
Include: /api/documents (exact route)
Exclude active:
  DELETE operations and dangerous overwrite uploads
Auth:
  qa-viewer-alpha, qa-editor-alpha, qa-viewer-beta
Fixture:
  documents + outside-fixture, isolated per run
```

**This is a policy sketch, not copy-paste regex.** In ZAP, Context include/exclude applies to URLs; it **does not distinguish GET from DELETE** on the same URL. If an endpoint has side effects, restrict scan policies and jobs by method, or move those operations to isolated integration tests rather than broad active scanning.

### 13.2. Configuring login and permissions

If `/api/documents` requires a session:

1. GET the login page or run the app's auth flow.
2. POST credentials and any CSRF token using a test user.
3. Verify login via an independent protected endpoint.
4. Execute file tests under the proper user/tenant.
5. Switch users only with an isolated session/cookie jar.
6. Record endpoints left unscanned due to auth/profile mismatch.

If ZAP receives only `302` redirects to `/login` ending in `200` HTML, do not count that as evidence the file API was tested. **Authentication coverage is a prerequisite for interpreting DAST results.**

### 13.3. Passive, active, and targeted tests

| Activity type | Role | Limitations |
|---|---|---|
| **Passive scan** | Inspects headers/responses of observed traffic | Does not actively probe path traversal |
| **Spider/API import** | Finds file API URLs | Only discovers routes; does not prove safe file handling |
| **Scoped active scan** | Probes input variants within approved scope | Can cause side effects if misconfigured |
| **Dedicated API/integration tests** | Verifies in-root/outside-root fixtures, roles, and side effects | Must be tailored to business policy |
| **SAST Semgrep/CodeQL** | Traces request paths to file APIs | Cannot observe filesystem/runtime state without modeling |
| **Manual code review** | Inspects guards, symlinks, TOCTOU, error handling | Requires data and tests to confirm runtime behavior |

ZAP can be configured to detect **path traversal candidates** on relevant parameters, provided you verify rules/add-ons/versions running. **Never claim ZAP Baseline detects all traversal:** common baseline scans rely primarily on passive checks over discovered URLs.

### 13.4. Protecting test data and limiting requests

- Use least-privilege test accounts.
- Block requests to production, third parties, and out-of-scope file endpoints.
- Cap concurrency and total request count.
- Never active-fuzz delete/overwrite endpoints without sandbox/rollback.
- Keep markers non-sensitive and redact logs.
- Isolate data per run so results do not collide; clean up after tests.
- Log the exact URL/HTTP method/role and operation type tested.

## 14. SAST: tracing source-to-file-sink with Semgrep and CodeQL

### 14.1. Java APIs to review

| API / operation | Risk if path untrusted | Additional evidence needed |
|---|---|---|
| `Files.readAllBytes(path)` | Read outside root | Source, path guard, user privileges |
| `Files.newInputStream(path)` | Stream out-of-scope file | Real target, symlinks, open flags |
| `new FileInputStream(file)` | Read file by string/path | Wrapper layers, source control |
| `Files.write(path, bytes)` | Write file outside allowed area | Quotas, root, no-overwrite, authorization |
| `Files.copy(...)` / `Files.move(...)` | Copy/move file to wrong target | Validate both source and destination |
| `Files.delete(...)` | Delete file outside allowed area | Object ownership, symlink/TOCTOU |
| `MultipartFile.transferTo(...)` | Use client filename/path as upload target | Server-generated storage key |
| `ZipEntry.getName()` → output file | Zip Slip | Extraction root check, symlinks, quotas |
| `ResourceLoader` / template include | Load resource from input-controlled path | Scheme, classpath/file distinction, and allowlist |
| PDF/image parsing libraries | May open paths indirectly | Call graph and path taint across services |

**SAST locating a call is a starting point, not proof of a bug.** A file sink may only receive server-generated storage keys or be guarded inside a verified helper library.

### 14.2. Pattern-based Semgrep rule for review

Example minimal rule flagging **one pattern** of reading immediately after `resolve`:

```yaml
rules:
  - id: java-review-resolve-then-read
    languages: [java]
    severity: WARNING
    message: >
      Review path source, allowed root, real path, and object authorization.
    pattern: Files.readAllBytes($ROOT.resolve($INPUT))
```

**What this rule actually does:** suggests reviewing a specific syntax pattern; it is not a complete path traversal detector. It may:

- **Miss** intermediate variables (`candidate = root.resolve(input); Files.readAllBytes(candidate)`).
- **Miss** other file sinks or wrappers.
- **Flag** safe calls when `$INPUT` is a server-generated constant or validated externally.
- **Fail to prove** `$INPUT` actually comes from an HTTP request.
- **Miss** symlink, TOCTOU, or object-permission issues.

To accurately detect untrusted input reaching file sinks, write a **taint rule** with carefully modeled sources, propagators, sinks, and sanitizers/guards; validate rule syntax and analysis behavior on your pinned **Semgrep version**. Never put `Path.normalize()` blindly in a sanitizer list, as it **does not guarantee** path safety.

### 14.3. CodeQL and query paths

With CodeQL for Java, an analyst can combine:

```text
Source:
  @RequestParam / @PathVariable / @RequestBody /
  MultipartFile.getOriginalFilename / archive entry name

Propagation:
  String concat / Path.of / Paths.get / resolve /
  service calls / builder / helper

Sink:
  Files.read / newInputStream / write / delete /
  file resource / unzip writer

Guard:
  canonical/real path containment, fixed root,
  tenant authorization, known safe ID mapping
```

CodeQL provides suitable AST and dataflow/taint libraries for Java; however, **neither default nor custom queries can be assumed to handle every pattern**. With Spring dependency injection, Lombok, generated code, reflection, filesystem providers, and async workers, verify database extraction and framework modeling.

A path query from `@RequestParam` to `Files.readAllBytes` proves **dataflow in the model**, not that out-of-root files can be read in the live deployment. Cross-check guards, process permissions, symlinks, and sandbox tests.

### 14.4. How to classify results

| Situation | Reasonable classification | Why |
|---|---|---|
| Raw query path reaches `Files.readAllBytes`, no guard seen | **Candidate vulnerability** | Must verify root/permissions/runtime |
| Outside-root marker proven read against policy | **Confirmed** within test scope | Concrete behavioral evidence |
| Source reaches sink, yet key is strictly server-controlled with valid guards | Potential **false positive** | Document evidence rather than deleting rule |
| Zero alerts, yet scanner skipped controller Java files | **Coverage gap** | Cannot assess detection capability |
| Code path blocked by guard for test role, reachable by admin | Evaluate by **role** | Authentication does not cure path traversal |
| Scan misses controller because proxy normalizes query | **Inconclusive/coverage gap** | Does not prove endpoint is safe |
| DAST reports leaked marker, yet marker is public from valid endpoint | Investigate before confirming | Signal must tie strictly to outside-root file |

## 15. Verifying false positives and avoiding missed real flaws

### 15.1. Questions when an SAST alert fires

1. Does input come from user, queue, archive, or upload filename?
2. How many path assignments/hops occur? Are wrappers reused?
3. Is the root defined by trusted config and kept constant?
4. Does the containment check operate on `String` or `Path`?
5. Are targets resolved for symlinks before opening?
6. Is a race possible if another actor can modify the filesystem concurrently?
7. Can the process read/write resources outside the root?
8. Is object authorization enforced by owner/tenant after resolving the file?
9. Do other branches or profiles bypass the guard?
10. Do sandbox tests include both an in-root positive control and an outside-root negative control?

If facts are missing, mark `INCONCLUSIVE` rather than dismissing the alert prematurely.

### 15.2. Questions when DAST reports path traversal

- Did the request hit the right endpoint, HTTP method, and body/query parameter?
- Is a 200 response real file content or a login/HTML error page?
- Does the marker appear solely inside the outside-root fixture?
- Were the staging/test root and fixtures seeded accurately?
- Was the request sent under the right identity/tenant?
- Did a reverse proxy rewrite/decode input before the controller?
- Did redirects or response caches mix test data?
- For writes/deletes, were side effects verified with before–after state?
- Did DAST try to read a file that exists yet lacks OS process read permission—rendering a negative result meaningless?
- Do code review or test logs corroborate the signal?

A real flaw may **fail to reproduce** with a poorly constructed test case; conversely, a body echoing client input can make a scanner false-positive. Prove the marker came **from the outside-root file**, not merely echoed client input.

### 15.3. Distinguishing false positives, false negatives, and coverage gaps

- **False positive:** rule warns of traversal, yet code accepts only server-generated IDs, path containment and authorization are verified, and no root-escape path exists under assumptions.
- **False negative:** confirmed path traversal exists in code/endpoints properly analyzed/tested by the scanner, yet the rule missed it.
- **Coverage gap:** scanner skipped key files, ZAP saw only login pages, roles/fixtures were missing, or operations did not run.
- **Inconclusive:** insufficient evidence regarding symlinks, OS permissions, router normalization, or side effects.
- **Duplicate:** Semgrep/CodeQL report the exact same source–sink–risk path twice; tickets may be merged while retaining both traces and tests.

Never use `0 findings` from SAST or DAST to declare "no path traversal" without knowing **exactly which code, endpoints, permissions, and fixtures were tested**.

## 16. Building automated tests for Java/Spring

### 16.1. Resolver unit tests with `@TempDir`

In JUnit 5, `@TempDir` provides an isolated temporary directory to create a root and separate outside fixture. Example close to runnable code:

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.web.server.ResponseStatusException;

import static org.junit.jupiter.api.Assertions.*;

class DocumentStoreTest {
    @TempDir
    Path temp;

    @Test
    void mustNotReadOutsideAllowedRoot() throws Exception {
        Path root = Files.createDirectory(temp.resolve("documents"));
        Path outside = Files.createDirectory(temp.resolve("outside-fixture"));

        Files.writeString(root.resolve("guide.txt"), "DOCUMENT_OK_427");
        Files.writeString(outside.resolve("canary.txt"), "OUTSIDE_CANARY_427");

        DocumentStore store = new DocumentStore(root);

        var permitted = store.openExistingDocument("guide.txt");
        assertTrue(permitted.exists());

        assertThrows(ResponseStatusException.class,
            () -> store.openExistingDocument("../outside-fixture/canary.txt"));
    }

    @Test
    void rejectsAbsolutePathOutsideRoot() throws Exception {
        Path root = Files.createDirectory(temp.resolve("documents"));
        Path outside = Files.createDirectory(temp.resolve("outside-fixture"));
        Path canary = Files.writeString(
            outside.resolve("canary.txt"), "OUTSIDE_CANARY_427"
        );

        DocumentStore store = new DocumentStore(root);
        assertThrows(ResponseStatusException.class,
            () -> store.openExistingDocument(canary.toString()));
    }
}
```

This test proves **specific path-boundary cases** of `DocumentStore`. It does not test authentication, routing, symlinks, races, file uploads, or extraction. In real runs, declare appropriate JUnit/Spring dependencies and isolate fixtures per test.

### 16.2. Platform-conditional symlink test

An additional test creates a symlink inside the root pointing to an outside fixture file:

```java
@Test
void symlinkEscapingRootMustBeRejected() throws Exception {
    Path root = Files.createDirectory(temp.resolve("documents"));
    Path outside = Files.createDirectory(temp.resolve("outside-fixture"));
    Path canary = Files.writeString(
        outside.resolve("canary.txt"), "OUTSIDE_CANARY_427"
    );

    Path link = root.resolve("alias.txt");
    Files.createSymbolicLink(link, canary);

    DocumentStore store = new DocumentStore(root);
    assertThrows(ResponseStatusException.class,
        () -> store.openExistingDocument("alias.txt"));
}
```

On Windows or restricted filesystems, `Files.createSymbolicLink` may not be permitted; tests must **state platform preconditions explicitly**, skip transparently when unsupported, and **never report PASS** if symlink checks did not run. If production uses Linux containers with symlinks, run integration tests on a matching OS.

### 16.3. MockMvc tests for API and authenticated sessions

Example workflow:

```text
Given:
  document guide.txt belongs to tenant Alpha
  outside-fixture/canary.txt is a synthetic file outside root
  qa-viewer-alpha is authorized to read guide.txt
  qa-viewer-beta is not authorized for guide.txt

When:
  Alpha GET /api/documents?name=guide.txt
Then:
  200 + exact content of guide.txt

When:
  Alpha GET /api/documents?name=../outside-fixture/canary.txt
Then:
  No outside-root canary in response

When:
  Beta GET Alpha's document
Then:
  Denied per policy, no content leaked

When:
  Anonymous GET protected document
Then:
  Denied; must not count as a PASSED traversal test
```

Using `@WithMockUser` simulates an identity for authorization testing; it does not test real form login/cookie/session flows. For DAST, use **real login flows and protected identity checks**, plus appropriate role/tenant cases.

## 17. Integrating path traversal tests into CI/CD

A pipeline needs two axes: **preventing risky source/config** and **verifying running application behavior**.

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep/CodeQL\nsource→file sinks"]
    A --> C["Unit tests\nPath/realpath/authorization"]
    B --> D["Triage findings\nand scan coverage"]
    C --> E["Build + staging sandbox\nisolated fixtures"]
    E --> F["Authentication smoke test\nrole/tenant"]
    F --> G["DAST/API tests\nin-root/outside-root files"]
    G --> H{"Outside marker or\nunauthorized side effect?"}
    H -->|"Yes"| I["CONFIRMED / BLOCK\nFix and retest"]
    H -->|"No"| J["Verify positive cases,\nscope, and error handling"]
    D --> K["Quality gate\nSAST + DAST combined"]
    J --> K
    I --> K
    K --> L["Cleanup fixtures,\nredacted logs"]
```

### 17.1. Risk-tiered test matrix

| CI Stage | Check | Pass criteria |
|---|---|---|
| **Every PR** | SAST rules/queries, linting, and resolver unit tests | No untriaged high-risk alerts; in/outside-root tests PASS |
| **Build integration** | Filesystem permissions and symlink support | Matches production platform; root boundaries hold |
| **Preview/staging** | Auth + GET download, positive/negative fixtures | Correct identity; outside marker never appears |
| **Sandbox upload/unzip** | Write/extract into bounded root | No writes outside root; quotas and cleanup work |
| **Pre-release DAST** | Scoped ZAP/API tests | Scanner reaches endpoints without hazardous side effects |
| **Scheduled** | Multi-tenant/OS/profile tests, race and storage policy checks | All exceptions reviewed |

### 17.2. Recording accurate result statuses

| Status | Meaning |
|---|---|
| `PASS` | Tests executed fully in scope; positive control works and negative cases cannot escape root |
| `FAIL_CONFIRMED` | Evidence of unauthorized read/write/delete in sandbox violating policy |
| `INCONCLUSIVE` | Anomalous response yet lacking proof of file access, privileges, or fixtures |
| `NOT_RUN` | Test skipped due to missing symlink privilege, auth, route, or environment |
| `COVERAGE_GAP` | Missing endpoint/role/operation/file sink within required scope |

**Never let `NOT_RUN` or `INCONCLUSIVE` become PASS.** If CI cannot create symlink fixtures on a Windows runner, move that test case to a Linux runner matching production and report remaining statuses accurately.

### 17.3. Illustrative report

```yaml
assessment:
  service: document-api
  buildId: preview-427
  environment: staging-sandbox
  sourceCommit: abc1234
  allowedRoot: test-workspace/documents
  testPolicy: "authorized-fixtures-only"

sast:
  engines: [Semgrep, CodeQL]
  checkedFiles:
    - DocumentDownloadController.java
    - DocumentStore.java
  resultsReviewed: true

dast:
  scope:
    - GET /api/documents
  auth:
    userAlphaVerified: true
    userBetaVerified: true
  fixture:
    allowedMarker: DOCUMENT_OK_427
    deniedMarker: OUTSIDE_CANARY_427
  tests:
    - id: PATH-01
      status: PASS
      evidence: "redacted/allowed-file-response.json"
    - id: PATH-03
      status: PASS
      evidence: "redacted/outside-file-denied.json"
    - id: PATH-06
      status: NOT_RUN
      reason: "Symlink not available on current test runner"

decision:
  scopeVerified: false
  securityReview: INCONCLUSIVE
  nextStep: "Run symlink test on matching filesystem"
```

**These are illustrative figures, not actual tool output.** The record intentionally includes `PATH-06: NOT_RUN` to show you must not set `scopeVerified: true` when a mandatory case remains unverified. Real reports must exclude sensitive physical paths, customer file contents, or tokens/cookies.

## 18. Practical exercises

### Exercise 1 — Identify missing checks

Given:

```java
@GetMapping("/attachments")
byte[] get(@RequestParam String filename) throws IOException {
    Path base = Path.of("/srv/attachments");
    return Files.readAllBytes(base.resolve(filename));
}
```

**Question:** What are the source, sink, root, and missing guards? Does the presence of `Files.readAllBytes` prove a vulnerability?

**Hint:** Source is `filename`; sink is `Files.readAllBytes`; root is `/srv/attachments`; containment and authorization checks are missing. This is a candidate requiring verification of out-of-root reading capability, not automatic proof that sensitive files were accessed.

### Exercise 2 — Two styles of `startsWith`

Compare:

```java
String full = base + "/" + filename;
if (full.startsWith(base)) { /* read */ }
```

with:

```java
Path realBase = Path.of(base).toRealPath();
Path target = realBase.resolve(filename).normalize();
if (target.startsWith(realBase)) { /* read */ }
```

**Question:** Is the second version sufficient?

**Hint:** Safer lexically because `Path.startsWith` compares path components; however, if symlinks exist, `target` could still point outside the real root. You must check real paths/symlinks, races, and object permissions.

### Exercise 3 — Defining positive and negative fixtures

Create in sandbox:

```text
documents/readme.txt         → ALLOWED_427
outside-fixture/canary.txt   → DENIED_427
```

**Task:** Write at least four tests: valid file, missing file, relative path escaping root, and the same document requested by another tenant's user. Record request, expected outcome, marker, principal, and evidence. No OS files needed.

### Exercise 4 — Upload with client-supplied filename

Code:

```java
Path dest = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(dest);
```

**Task:** Name three issues and an alternative design.

**Hint:** Client-controlled filename can escape root or overwrite files; extension/MIME, quotas, storage permissions, and races also need control. Use server-generated storage keys, fixed roots, authorization, and safe file creation.

### Exercise 5 — ZIP entry with an escaping path

A test archive has entries: `docs/a.txt`, `images/b.png`, and `../outside-fixture/marker.txt`.

**Question:** Why is checking only the `.txt` extension insufficient? What constraints are needed before writing?

**Hint:** File extensions do not restrict write locations. Enforce extraction root containment, platform-aware path normalization, parent symlink checks, quotas, and no out-of-scope overwrites.

### Exercise 6 — SAST alerts, DAST gets 404

Semgrep flags `Files.readAllBytes(root.resolve(name))`; ZAP sends a test request and gets `404`.

**Task:** Outline a triage plan.

**Hint:** Verify ZAP hit the right route/method, authenticated session, existing fixture, request reached the controller, and framework did not rewrite input; re-read guards, source/sink, OS permissions, and test logs. Do not treat 404 as a false positive yet.

### Exercise 7 — Symlinks testable only on Linux

Production runs Linux, whereas PR CI runs Windows and cannot create symlink test fixtures.

**Question:** Can you mark the symlink guard PASS?

**Hint:** No. Record `NOT_RUN` with reason; re-run the test on Linux/matching filesystem before release. Other tests may pass individually, yet overall coverage must remain transparent.

### Exercise 8 — Multi-tenant API

`GET /api/documents?id=doc-142` always resolves to a path inside `documents`, yet user Beta reads Alpha's file.

**Question:** Is this path traversal? Where do you fix it?

**Hint:** This is likely an **object-level authorization/BOLA** flaw, not necessarily path traversal. Enforce owner/tenant authorization in metadata/service layers, then verify storage paths still enforce containment. Never treat "path inside root" as comprehensive security.

## 19. Path traversal testing checklist

- [ ] Clear scope and test authorization exist for environments, filesystems, endpoints, and HTTP methods.
- [ ] Allowed roots for each service and tenant are identified.
- [ ] Team-controlled in-root/outside-root fixtures are used rather than targeting real OS files.
- [ ] Sources traced from query, path variables, JSON, multipart, or archive entries.
- [ ] Propagation followed to file read/write/delete/unzip sinks.
- [ ] Path checks verified using `Path` semantics rather than string prefixes or literal `../` blocks.
- [ ] Distinguished `normalize()` from `toRealPath()` and symlink policies.
- [ ] Accounted for absolute paths, OS differences, separators, UNC paths, and filesystem mounts.
- [ ] Verified URL decoding, proxy rewrites, and final value reaching the file sink.
- [ ] Evaluated TOCTOU risk if other actors can modify the filesystem.
- [ ] Verified object/tenant authorization; root containment never replaces authorization.
- [ ] For uploads, verified client filenames are not used directly as physical storage keys.
- [ ] For ZIPs, checked entry paths, symlinks, overwrites, and extraction limits.
- [ ] DAST includes positive cases (valid in-root file) and negative cases (outside marker denied).
- [ ] Write/delete tests run solely in sandboxes with side-effect checks and rollback.
- [ ] ZAP has accurate context, verified auth, and in-scope routes/methods/roles.
- [ ] Semgrep/CodeQL actually analyzed relevant controller/helper/worker code.
- [ ] Clearly classified false positives, false negatives, inconclusive results, and coverage gaps.
- [ ] Did not infer absence of traversal from isolated 0 findings, 404, or 403 responses.
- [ ] Report records commit, build, fixtures, expected vs. actual, and redacted evidence.
- [ ] CI/CD blocks on verified out-of-root access or missing mandatory verification.
- [ ] Cleaned up fixtures, test accounts, temp uploads, and sensitive artifacts per process.

**Conclusion:** Path traversal is the flaw of **letting untrusted paths decide which files are accessed outside permitted boundaries**. Defense requires **filesystem-semantic root containment**, **symlink/race controls**, **user and object authorization**, and **sound storage design**. Semgrep/CodeQL help pinpoint source–sink flows and review points; sandbox DAST/API tests with in-root and outside-root markers verify real runtime behavior. Combining positive/negative testing, session verification, transparent coverage reporting, and CI/CD quality gates reduces false alerts while preserving solid evidence of out-of-scope file reads, writes, or deletions.

## References

- [MITRE CWE-22: Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html) — model and root causes of path traversal.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — input validation testing, path traversal/file inclusion methodologies, and result verification.
- [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — explanation of mechanisms and defenses.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — controlling filenames, extensions, upload paths, and storage.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object permissions and deny-by-default principles.
- [Oracle Java Path API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html) — `resolve`, `normalize`, `startsWith`, `toRealPath`.
- [Oracle Java SecureDirectoryStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/SecureDirectoryStream.html) — API supporting race-aware directory-relative operations.
- [Semgrep Documentation](https://semgrep.dev/docs/), [CodeQL Documentation](https://codeql.github.com/docs/), and [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — static analysis and dynamic testing tools.
