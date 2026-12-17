# Detecting Insecure File Access, Paths, and Archive Handling

## Learning Objectives

After this lesson, you will be able to:

- Point out **untrusted path sources** in Java/Spring applications and the APIs for reading, writing, deleting, or moving files that can become sensitive points.
- Recognize **path traversal**, out-of-scope file access, object-level authorization flaws, **Zip Slip**, resource-exhausting archives, and risks related to symbolic links.
- Distinguish string-based path checks from component-based checks using **java.nio.file.Path**, while explaining the limits of normalize, startsWith, and toRealPath.
- Read, write, and evaluate syntax-level SAST rules for Java/Spring using Semgrep; know when data-flow analysis via Semgrep taint, CodeQL, or dynamic testing is needed.
- Design positive/negative test cases, verify false positives, and integrate file, directory, and extraction checks into scoped CI/CD.

## 1. Why Are File Operations an Attack Surface?

A Spring Boot application may allow downloading invoices, uploading avatars, extracting documents, exporting reports, or importing data from shared folders. Most of these features convert data from HTTP requests, forms, or archive files into **paths on the filesystem**.

Hazard arises when externally controlled values participate in deciding where the program reads or writes, for example:

- Users submit a filename, document ID, folder name, or relative path.
- Multipart uploads carry the original filename from the client.
- ZIP/TAR archives contain entry names as part of archive metadata.
- APIs receive paths from a message queue, CSV import, or modifiable configuration.
- Code concatenates a filename string onto a purportedly safe directory.

In the **DEVSECOPS_SAST_DAST** module, this is a classic example for coordinating:

1. **SAST** (Semgrep, CodeQL) identifies paths from untrusted data to file operations and finds unconstrained access or extraction patterns.
2. **Code review and unit testing** verify path normalization, root checks, authorization, symbolic link handling, size limits, and error handling.
3. **DAST** (for example OWASP ZAP) observes HTTP responses of upload/download features in an authorized environment. DAST cannot see all code paths and does not automatically verify full ZIP processing paths.

### 1.1. Data Path Diagram to Inspect

~~~mermaid
flowchart LR
    A[HTTP request / Multipart / ZIP entry] --> B[Spring Controller]
    B --> C[Service handling name or ID]
    C --> D{Permission and boundary checks?}
    D --> E[Files / FileInputStream / Zip extraction]
    E --> F[(Storage directory and data)]
~~~

This diagram highlights the **source** (data origin), transformation steps, **sink** (sensitive operation), and where controls ought to reside. A call to Files.readAllBytes is not a vulnerability by itself; risk depends on the data reaching the Path argument, process privileges, directory layout, and checks in other layers.

## 2. Sources and Sinks to Review in Java/Spring

| Category | Common APIs or Constructs | Questions to Ask |
|---|---|---|
| HTTP Input | @RequestParam, @PathVariable, HttpServletRequest.getParameter | Can the user determine the filename or path? |
| Upload | MultipartFile.getOriginalFilename, Part.getSubmittedFileName | Is the client-supplied name used directly as the destination path? |
| Archives | ZipEntry.getName, TarArchiveEntry.getName | Can entries contain absolute paths or .. segments? |
| Path Creation | Path.of, Paths.get, Path.resolve, new File | Is an untrusted value joined onto a system path? |
| Read/Write | Files.readAllBytes, newInputStream, newOutputStream, copy, move, write | Is the path validated and does the user have permission for the resource? |
| Delete/Traverse | Files.delete, deleteIfExists, walk, list, walkFileTree | Can files outside the intended directory be deleted or traversed? |
| Spring Resources | FileSystemResource, UrlResource with file: URI | Can a resource be created from a client-specified path? |
| Extraction | ZipInputStream, ZipFile, third-party archive libraries | Are Zip Slip, overwrites, symlinks, entry counts, and extracted bytes guarded? |

**Two distinct concerns must be separated:** *File location control* answers "is this path within the allowed area?", whereas *authorization* answers "is this user permitted to read/modify that document?" A file inside the right application folder can still belong to another account. Fixing path traversal does not automatically fix broken authorization.

## 3. Path Traversal via Download Functionality

### 3.1. Vulnerable Example

An application exposes an endpoint returning files by client-supplied name:

~~~java
@RestController
class DownloadController {
    private final Path storageRoot = Path.of("/srv/app/documents");

    @GetMapping("/api/files")
    public byte[] download(@RequestParam String name) throws IOException {
        return Files.readAllBytes(storageRoot.resolve(name));
    }
}
~~~

When name receives a normal value like invoice-001.pdf, the application reads a file inside the directory. However, with paths containing .. segments, Path.resolve can produce a path pointing outside the root directory:

~~~text
root:       /srv/app/documents
input:      ../../config/application.yml
combined:   /srv/app/documents/../../config/application.yml
normalized: /srv/config/application.yml
~~~

The paths in this example are illustrative; actual outcomes depend on the operating system's directory layout. If the Java process has read permission on the target, the endpoint may disclose files not intended for the user. **Path traversal** is the ability to manipulate path components beyond the permitted area; whether a specific file exists or is readable must be verified separately.

Common variants include:

- Paths containing ../ or nested segments such as dir/../../secret.
- Absolute paths such as /etc/hosts or Windows drive-letter forms.
- Different separators across Windows and Unix; backslashes are typically treated as separators on Windows.
- Values URL-decoded at the framework, proxy, or application layer, which can reveal .. segments after decoding.
- Names passing through multiple encode/decode, normalize, or concatenation layers causing the checked path to differ from the used path.

Do not rely on a blacklist looking only for `../` to claim traversal is prevented. The objective is controlling the **final path actually used by the file API** and keeping it within the allowed region.

### 3.2. Why String Prefix Checks Are Wrong

The following check pattern easily introduces vulnerabilities:

~~~java
String path = storageRoot.resolve(name).normalize().toString();
if (!path.startsWith(storageRoot.toString())) {
    throw new SecurityException("Outside storage");
}
~~~

If root is /srv/app/docs, the string /srv/app/docs-backup/secret still starts with /srv/app/docs. String comparison does not respect directory component boundaries.

In Java NIO, once a trusted, normalized absolute base Path is established, **Path.startsWith(Path)** compares path components rather than character prefixes. Even so, this remains a **syntactic** check; it does not automatically handle symbolic links or cases where the path changes after validation.

### 3.3. Constrained File Reading Pattern Using Path

The example below assumes the storage directory is configured by a trusted party, already exists, and cannot have its structure modified by untrusted actors:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DocumentStore {
    private final Path root;

    public DocumentStore(Path configuredRoot) throws IOException {
        this.root = configuredRoot.toRealPath();
    }

    public InputStream openDocument(String requestedName) throws IOException {
        if (requestedName == null || requestedName.isBlank()) {
            throw new IllegalArgumentException("Missing document name");
        }

        Path relative = Path.of(requestedName);
        if (relative.isAbsolute()) {
            throw new SecurityException("Absolute paths are forbidden");
        }

        Path candidate = root.resolve(relative).normalize();
        if (candidate.equals(root) || !candidate.startsWith(root)) {
            throw new SecurityException("Path escapes document root");
        }

        // Also resolves path segments pointing through existing symbolic links.
        Path resolved = candidate.toRealPath();
        if (!resolved.startsWith(root) || !Files.isRegularFile(resolved)) {
            throw new SecurityException("Not an allowed regular file");
        }
        return Files.newInputStream(resolved);
    }
}
~~~

Meaning of each layer:

1. **root.toRealPath():** obtains the real path of the existing trusted directory.
2. **Path.of + isAbsolute:** rejects absolute inputs according to the current OS rules.
3. **resolve + normalize:** resolves . and .. components syntactically.
4. **candidate.startsWith(root):** checks containment by path component boundaries.
5. **candidate.toRealPath():** resolves the real path of the existing file, including symbolic links.
6. **resolved.startsWith(root):** prevents accessing a final target outside root.
7. **isRegularFile:** avoids treating directories or special file types as regular documents.

**Important limitation:** This is an instructional example for reading within an application-managed directory, **not an unconditionally safe function for directories that an attacker can modify concurrently**. An actor with write permissions to the directory tree could still swap a symbolic link between check and open (race/TOCTOU). In environments where other actors share write access to the directory, isolate write permissions, use private storage structures, or consider handle-relative APIs like SecureDirectoryStream where supported by the OS/provider.

Even when the path is valid, the service/controller must still check **user authorization for the document**. Avoid returning internal filenames or error messages containing absolute paths in HTTP responses.

### 3.4. Better Design: Use Resource IDs Instead of Paths

For application-managed documents, an API such as GET /api/documents/{id} is typically easier to secure than GET /api/files?path=...:

~~~text
User + documentId
      -> check ownership in database
      -> look up server-assigned storageKey (UUID or internal object key)
      -> open file inside private storage area
      -> return data with appropriate Content-Type and Content-Disposition
~~~

Do not let clients directly pick directories or storageKeys. Using IDs only improves path control; **it does not replace authorization checks** and does not eliminate symlink/overwrite risks inside the storage directory.

## 4. Multipart Upload: Untrusted Original Filenames

### 4.1. Exploitable File-Saving Example

~~~java
@PostMapping("/api/attachments")
public void upload(@RequestParam("file") MultipartFile file)
        throws IOException {
    Path destination = uploadRoot.resolve(file.getOriginalFilename());
    Files.copy(file.getInputStream(), destination);
}
~~~

**MultipartFile.getOriginalFilename()** is client-supplied metadata and may be empty, null, or contain path components. If used directly, file writes can escape the permitted folder or collide with existing filenames. Beyond paths, you must also control file content, size, format, access permissions, and how the file is served back.

### 4.2. Workflow for Saving Files with Server-Generated Names

A simpler approach for application-managed files is:

1. Check whether the user is authorized to upload to the business object.
2. Enforce size limits at Spring multipart/proxy layers and in the processing stream; never trust Content-Length alone.
3. Validate extension, media type, and content per policy. **Client-declared Content-Type is not trustworthy proof** of file type.
4. Generate a new server-controlled storageKey, such as a UUID; store the original name **only as sanitized display metadata**.
5. Write to a private directory, avoid overwriting existing files, and grant no execute permissions.
6. Store metadata alongside owner/tenant; enforce authorization again upon download.

Example file-saving snippet, assuming uploadRoot exists and only the application has write permissions:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.web.multipart.MultipartFile;

public String save(MultipartFile file, Path uploadRoot) throws IOException {
    long maxBytes = 10L * 1024 * 1024;
    if (file.isEmpty() || file.getSize() > maxBytes) {
        throw new IllegalArgumentException("Unsupported upload size");
    }

    String storageKey = UUID.randomUUID().toString();
    Path destination = uploadRoot.resolve(storageKey);
    try (InputStream input = file.getInputStream()) {
        // By default, Files.copy(InputStream, Path) does not overwrite an existing target.
        Files.copy(input, destination);
    }
    return storageKey; // Never return physical paths to the client.
}
~~~

This snippet illustrates **destination path construction**, not a complete upload service. In production, enforce byte limits directly while reading the stream, configure multipart limits, handle interrupted uploads, write metadata consistently, scan content/malware, and configure directory permissions. If files may be HTML, SVG, or executable content, avoid serving them inline from an origin holding sensitive login sessions; consider a separate domain or forcing downloads.

**Note on display names:** Sanitize names when setting Content-Disposition, logs, and UI to prevent control characters, misleading data, or untrusted content. Replacing `/`, backslashes, and special characters in a display name does not turn that name into a safe storage path.

## 5. Handling Archives: Zip Slip

### 5.1. Where Does the Flaw Arise?

In a ZIP file, each **ZipEntry** has a name provided by the archive creator. If the application uses that name directly to join with the destination directory, an entry may point outside the extraction folder:

~~~java
try (ZipInputStream zin = new ZipInputStream(Files.newInputStream(zipPath))) {
    ZipEntry entry;
    while ((entry = zin.getNextEntry()) != null) {
        Path target = extractionRoot.resolve(entry.getName());
        if (entry.isDirectory()) {
            Files.createDirectories(target);
        } else {
            Files.createDirectories(target.getParent());
            Files.copy(zin, target);
        }
        zin.closeEntry();
    }
}
~~~

Entry names like ../config.yml or folder/../../outside.txt can escape extractionRoot. When code calls Files.copy, an archive supplier can cause the program to write files to unintended locations if paths and permissions allow. This is **Zip Slip / archive path traversal**. Similar flaws occur in TAR and other archive libraries.

**Note:** A malicious ZIP file does not strictly need an entry visibly starting with ../; risks also involve absolute paths, cross-OS separators, directory creation order, symbolic links restored by libraries, and duplicate name handling.

### 5.2. Mandatory Controls

| Condition | Reason |
|---|---|
| Extract only into a dedicated private directory | Limits operational scope and reduces concurrent modification risk |
| Reject absolute entries, .. components, and invalid names | Prevents targeting files outside the destination area |
| Normalize names and confirm target stays under extraction root | Reduces directory-escape risk from path joining |
| Inspect symbolic/hard link behavior per library and format | Some libraries preserve entry types or permissions from the archive |
| Do not overwrite existing files by default | Reduces collisions, system file overwrites, or unexpected output changes |
| Limit entry count, bytes per entry, total bytes, and processing time | Mitigates archives exhausting memory, disk, or CPU |
| Validate extracted files before use | Archives may still hold unsafe content even when paths are valid |

### 5.3. Example Enforcing Path and Size Controls During ZIP Extraction

The Java snippet below illustrates reading a ZIP with **ZipInputStream** inside an **existing private directory not writable by outsiders**. The root directory should be dedicated per job; never share it with upload staging or the running application directory.

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class BoundedZipExtractor {
    private static final int MAX_ENTRIES = 500;
    private static final long MAX_ENTRY_BYTES = 20L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 100L * 1024 * 1024;

    public static void extract(Path archive, Path privateRoot)
            throws IOException {
        Path root = privateRoot.toRealPath();
        int count = 0;
        long total = 0;

        try (ZipInputStream zin =
                 new ZipInputStream(Files.newInputStream(archive))) {
            ZipEntry entry;
            while ((entry = zin.getNextEntry()) != null) {
                if (++count > MAX_ENTRIES) {
                    throw new IOException("Too many archive entries");
                }
                String name = entry.getName();
                if (name == null || name.isBlank() || name.startsWith("/")
                        || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0) {
                    throw new IOException("Invalid archive entry name");
                }

                final Path raw;
                try {
                    raw = Path.of(name);
                } catch (InvalidPathException ex) {
                    throw new IOException("Invalid entry path", ex);
                }
                if (raw.isAbsolute()) {
                    throw new IOException("Absolute entry path");
                }
                for (Path segment : raw) {
                    if (segment.toString().equals("..")) {
                        throw new IOException("Parent traversal in archive");
                    }
                }

                Path relative = raw.normalize();
                Path target = root.resolve(relative).normalize();
                if (relative.toString().isBlank()
                        || target.equals(root) || !target.startsWith(root)) {
                    throw new IOException("Archive entry escapes root");
                }

                if (entry.isDirectory()) {
                    Files.createDirectories(target);
                    if (!target.toRealPath().startsWith(root)) {
                        throw new IOException("Directory escapes root");
                    }
                } else {
                    Files.createDirectories(target.getParent());
                    if (!target.getParent().toRealPath().startsWith(root)) {
                        throw new IOException("Parent escapes root");
                    }

                    // CREATE_NEW refuses to overwrite an already existing destination file.
                    try (OutputStream out = Files.newOutputStream(
                            target, StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)) {
                        byte[] buffer = new byte[8192];
                        long entryBytes = 0;
                        int n;
                        while ((n = zin.read(buffer)) != -1) {
                            if (n == 0) continue;
                            if (n > MAX_ENTRY_BYTES - entryBytes
                                    || n > MAX_TOTAL_BYTES - total) {
                                throw new IOException("Archive exceeds limits");
                            }
                            entryBytes += n;
                            total += n;
                            out.write(buffer, 0, n);
                        }
                    }
                }
                zin.closeEntry();
            }
        }
    }
}
~~~

Key takeaways from the example:

- The policy intentionally rejects backslashes and colons in entry names to reduce cross-OS ambiguity; organizations may design different naming policies, but must test on **all deployment platforms**.
- `..` is checked per component **before normalizing**. Checking only whether the raw string contains `../` or merely normalizing is insufficient to express the policy clearly.
- **Path.startsWith(Path)** enforces directory boundaries; this method does not automatically protect against all symbolic links or race conditions.
- **CREATE_NEW** prevents overwriting existing targets; on duplicate filenames, extraction intentionally fails.
- Size limits are enforced on **actual decompressed bytes**; never rely solely on ZipEntry.getSize since metadata can be missing or falsified.

**Remaining limitations:** The example is intentionally scoped to ZIP, paths, and output bytes. It does not enforce timeouts/CPU quotas, does not automatically clean up all created files upon exception, does not inspect file contents, and does not eliminate risks when the destination directory is writable by outsiders. For formats and libraries supporting creating symbolic/hard links from archives, handle those entry types explicitly. For production use, create an isolated per-task directory with strict permissions, clean up on failure, enforce time and resource limits at the service/container layer, and apply post-extraction content and file-type policies.

### 5.4. Zip Bombs and Resource Consumption

A small uploaded ZIP can expand into massive data. Beyond byte counts, an archive may contain tens of thousands of entries, extremely long names, or nested structures consuming CPU and file descriptors.

Limits should be applied across **multiple layers**:

1. Reverse proxy and Spring multipart limit upload sizes and request duration.
2. Extraction jobs limit **entry count, bytes per entry, total bytes**, path depth, and disk quotas.
3. Tasks/containers enforce CPU, memory, and time limits; terminate on timeout.
4. Do not recursively extract nested archives unless business requirements demand it.
5. Outputs are used only after extraction completes and passes validation; on failure, delete temporary files safely.

Relying solely on **compressed-to-uncompressed ratio** is insufficient; missing or forged metadata can mislead checks. Use actual extracted byte counts as a primary control, combined with resource limits.

## 6. Symbolic Links, TOCTOU, and Filesystem Permissions

### 6.1. Why Does normalize Not Solve Symbolic Links?

Suppose directory /srv/app/documents/public exists, but public is actually a symbolic link to /srv/shared. When the program runs:

~~~java
Path candidate = root.resolve("public/report.pdf").normalize();
boolean inside = candidate.startsWith(root);
~~~

inside may be true **syntactically**, while the real path resolves to a file outside root. **toRealPath()** reveals the true target for an existing file. However, if another party can modify the symbolic link after the check and before opening, a **time-of-check to time-of-use (TOCTOU)** risk remains.

### 6.2. When Are Stricter Solutions Needed?

| Storage Model | Preferred Approach |
|---|---|
| Files managed only by the app, no untrusted writers | Private root, normalized Path, real path check, ID-based authorization |
| Concurrent multi-user uploads | Server-generated storage key, no user-chosen paths, private directory, non-overwriting writes |
| Extracting untrusted archives | Separate private directory per job, validate every entry, enforce quotas, clean up on failure |
| Other processes can alter symlinks in the directory tree | Redesign access permissions; consider relative operations via directory handle/SecureDirectoryStream if supported |
| Shared directory with broad write permissions | Do not treat standalone normalize/startsWith checks as full protection; isolate storage areas |

**LinkOption.NOFOLLOW_LINKS** is helpful in supported Java checks/operations, yet adding this option to a single call does not automatically protect traversal across parent directories. Solutions must consider permissions on every directory, concurrent modification potential, and actual filesystem interfaces.

## 7. SAST Patterns to Detect Risk Candidates

### 7.1. Separating Data Sources, Sinks, and Controls

Data model:

~~~text
SOURCE                         TRANSFORM                  SINK
@RequestParam name         ->  Path.resolve(name)    ->  Files.readAllBytes
MultipartFile.filename     ->  uploadRoot.resolve    ->  Files.copy
ZipEntry.getName()         ->  target Path           ->  Files.newOutputStream
request parameter          ->  service -> helper     ->  Files.delete
~~~

| Location | Examples | Analyst's Task |
|---|---|---|
| Source | @RequestParam, MultipartFile.getOriginalFilename, ZipEntry.getName | Identify who controls the value and which layers it can cross |
| Propagation | resolve, Path.of, string concatenation, helpers, mapping services | Verify whether the tool traces through functions, aliases, and transformations |
| Sink | read, write, delete, move, extract | Identify the operation, root, and OS permissions |
| Guard | Path.startsWith, toRealPath, ID allowlist, business authorization | Verify the guard is properly placed, runs before the sink, and is strict enough |

Seeing getOriginalFilename alone is not proof of path traversal; only when that value helps choose a sensitive path without appropriate controls is there basis for a vulnerability assessment.

### 7.2. Syntactic Semgrep Rule to Highlight Extraction Sites

The example below intentionally finds **patterns worth reviewing** where a ZIP entry name directly builds a destination path:

~~~yaml
rules:
  - id: java-archive-entry-direct-path-review
    languages: [java]
    severity: WARNING
    message: >-
      An archive entry name participates in path construction.
      Verify canonical/normalized path, containment,
      symlinks, overwrite protection, and extraction limits before writing files.
    pattern-either:
      - pattern: $ROOT.resolve($ENTRY.getName())
      - pattern: new File($ROOT, $ENTRY.getName())
~~~

This rule cannot tell whether the author validated target after the resolve line. Therefore, **a syntax match does not prove Zip Slip exists**. The rule can also miss code storing the name in an intermediate variable:

~~~java
String archiveName = entry.getName();
Path target = root.resolve(archiveName);
~~~

To connect source and sink across intermediate variables, build a **taint/data flow** model combining appropriate sources and file-operation sinks. Simply adding more pattern-either variants will not cover all data-flow paths.

### 7.3. Semgrep Rule to Audit Upload Filenames

~~~yaml
rules:
  - id: spring-upload-original-name-path-review
    languages: [java]
    severity: WARNING
    message: >-
      A client-supplied filename is used directly in a Path expression;
      prefer a server-issued storage key.
    pattern-either:
      - pattern: $ROOT.resolve($UPLOAD.getOriginalFilename())
      - pattern: Path.of($ROOT, $UPLOAD.getOriginalFilename())
~~~

This is a syntactic rule—easy to test and useful as a starting point. It may alert on code that strictly validates on the very next line, and it will miss cases where the original filename is assigned to a variable or passed across services. During triage, examine the full processing flow, not just the highlighted line.

### 7.4. When to Use CodeQL or Taint Rules?

With **CodeQL Java**, query authors can model:

- Sources: paths controlled by HTTP/multipart or archive metadata.
- Sinks: APIs creating/opening/writing/deleting files or extraction methods with side effects.
- Propagation: passing values through methods, constructors, helpers, and supported transformations.
- Barriers/sanitizers: well-founded controls; **never treat every normalize or replace("..", "") as a safe sanitizer by default**.

Semgrep also supports taint mode with appropriate source, sink, and propagation rules. Capabilities across **functions, files, Path objects, Spring frameworks, and archive libraries** depend on the engine, rules, version, and configuration. Do not claim a scanner covers those paths without test fixtures proving it.

For CodeQL, verify the active query suite and language/framework models in the analysis; query IDs and alert levels can change across versions. For new findings, record the query/rule, source revision, and tool-provided data flow.

## 8. Analyzing False Positives and False Negatives

### 8.1. Classification Examples

| Finding | What Might It Be? | What to Verify |
|---|---|---|
| Files.readAllBytes(Path.of("/trusted", "fixed.txt")) | Valid file reading pattern | No untrusted input, proper access controls |
| root.resolve(name), followed by normalize + root check | Possibly protected code | Verify ordering and completeness, symbolic links, permissions |
| ZIP entry name passed straight to Files.copy | Zip Slip candidate | Are components, root, entry types, and overwrite policy validated? |
| MultipartFile.getOriginalFilename used only for display | Not necessarily path traversal | Is it encoded/stripped of unsafe characters in UI/logs? |
| Filename passes through helper to FileOutputStream | Direct-search patterns may miss | Taint propagation and multi-layer tracing |
| App caps upload bytes but extraction is unbounded | Zip bomb / resource exhaustion candidate | Track decompressed bytes, entry counts, quotas, and timeouts |
| Path.startsWith(Path) is right but parent folder is a symlink | Potential root-escape risk remains | toRealPath, symlink modification permissions, and TOCTOU |
| File endpoint returns 403 for one request | Insufficient proof all files are protected | Check roles, object IDs, route variants, and environments |

A finding is a **false positive** only after verifying it fails the vulnerability/rule criteria in its concrete context. A syntax pattern can be a *true positive for API usage* without proving an *exploitable vulnerability*. Document clearly what kind of result each rule defines.

### 8.2. Minimum Evidence During Triage

A report should include:

- Repo, commit, file path/line, and rule/tool versions.
- Identified filename source, data-flow path, and file sink.
- Relevant filesystem root, application permissions, symlink conditions, and deployment environment.
- Existing controls: ID allowlist, authorization, normalize/realpath, private directories, quotas.
- Impact if controls fail: arbitrary file disclosure, out-of-scope write, overwrite, accidental deletion, or resource exhaustion.
- Verification outcome, assignee, and rationale for accepting/fixing/dismissing the alert.

Never include confidential file contents or real environment tokens in reports. Use non-sensitive fixtures for reproduction.

## 9. Scoped Testing: From Unit Tests to DAST

### 9.1. Essential Unit Test Suite

For document-opening and extraction functions, prepare independent scenarios:

| Category | Illustrative Input | Expectation |
|---|---|---|
| Reading valid document | report.pdf inside private directory | Reads the intended file when authorized |
| Traversal | ../outside.txt or nested/../../outside.txt | Rejected; does not read files outside root |
| Absolute path | /tmp/outside.txt or OS-appropriate drive form | Rejected per policy |
| Symbolic link escaping root | documents/link -> elsewhere | Does not open targets outside permitted area |
| Wrong object permission | User B requests User A's document ID | Returns permission error; discloses no data of A |
| Valid ZIP | Only file/folder entries under root | Extracts strictly inside private area |
| ZIP with .. or absolute name | ../outside.txt, /tmp/outside.txt | Rejects archive and cleans up temp data |
| Duplicate ZIP entries | Two entries with the same filename | Does not silently overwrite |
| Many entries or huge data | Exceeds published limits | Halts, fails cleanly, cleans temp area |
| Different OSes | `/` separator, backslash, drive prefix | Consistent results matching portable policy |

Fixtures should be created inside temporary test directories, with files outside root also consisting of dummy data. Never use real system files or real documents to test directory escape behavior.

JUnit 5 example for a straightforward case:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class DocumentStoreTest {
    @TempDir Path tempDir;

    @Test
    void rejectsParentTraversal() throws Exception {
        Path root = Files.createDirectory(tempDir.resolve("documents"));
        DocumentStore store = new DocumentStore(root);

        assertThrows(SecurityException.class,
                () -> store.openDocument("../outside.txt"));
    }
}
~~~

This test verifies **specific behavior** of openDocument; it does not prove safety against all symlink race conditions. For multi-OS deployments, run tests on corresponding runners matching production targets.

### 9.2. What Can DAST Observe?

For a document download API, in an authorized staging environment with test accounts:

1. Send a request to read an authorized sample document and record status/evidence.
2. Send a name or ID representing an invalid path **targeting only a safe test fixture**, verifying the request is rejected without disclosing files outside root.
3. Try a second account against User A's document to catch object-level authorization bugs.
4. Cross-check application logs, actual resolved paths, and HTTP results; 404/403 status codes alone do not prove comprehensive defense.
5. Test uploads/ZIPs with small fixtures, size boundaries, and test-data cleanup; never attempt resource-exhausting extraction on shared environments.

OWASP ZAP helps capture requests/responses and automatically checks certain HTTP behaviors; **it cannot by default detect all Zip Slip variants, symlink races, or asynchronous archive worker behaviors**. Those require unit/integration tests, source review, and background process inspection.

## 10. Integrating into CI/CD

### 10.1. Recommended Workflow

~~~mermaid
flowchart TD
    A[Java/Spring pull request] --> B[SAST: Semgrep / CodeQL]
    B --> C[Path and ZIP unit tests]
    C --> D[Build artifact]
    D --> E[Deploy staging with dummy data]
    E --> F[Scoped API tests / DAST]
    F --> G[Triage findings and store evidence]
    G --> H[Release decision per policy]
~~~

At the pull request stage, scan Spring controllers, storage services, and ZIP-handling libraries. An illustrative Semgrep command once a reviewed rule file exists:

~~~bash
semgrep scan --config rules/java-file-paths.yml --json src/main/java
~~~

This is an example command and does not imply every project already has rules/java-file-paths.yml. For CodeQL, build the database for the exact source revision/build and run approved Java security queries. **Never conclude there are no vulnerabilities merely because a command returns exit code 0**: know which rules/queries ran, which code was analyzed, and whether reports were actually stored.

### 10.2. Conditions for a Meaningful Pipeline

| Item to Record | Purpose |
|---|---|
| Repo, commit SHA, Java modules, and source paths | Proves the exact code slated for deployment was analyzed |
| Semgrep/CodeQL versions, rules/query suites | Reproduces and explains differences across scans |
| Source/sink list and model limitations | Recognizes where wrappers or APIs might be missed |
| Fixtures and positive/negative test outcomes | Catches rule edits that inflate FP/FN |
| Path/ZIP unit/integration test logs | Verifies actual runtime behavior, not just syntax patterns |
| DAST environment, roles, endpoints | Links findings to observed application behavior |
| Assignee, severity, triage rationale | Tracks open issues with auditability |

For noisy new rules, roll them out in **report-only** mode first, triage against labeled data, tune rules, and only then decide on merge-blocking gates. Never add repo-wide exemptions for a single finding; every suppression must carry rationale, scope, and an approver.

## 11. Hands-on Exercise: Auditing a Report Submission Feature

**Scenario:** A Spring application has three endpoints: download report by name, upload document, and receive ZIP for background processing. Your team owns the Java code and staging environment, with test accounts and testing authorization.

### Task A — Read Code and Locate Sources/Sinks

~~~java
String name = request.getParameter("name");
Path report = reportsRoot.resolve(name);
byte[] bytes = Files.readAllBytes(report);

String uploadName = multipartFile.getOriginalFilename();
Files.copy(multipartFile.getInputStream(), uploadRoot.resolve(uploadName));

String archiveName = zipEntry.getName();
Path out = extractRoot.resolve(archiveName);
Files.copy(zipInputStream, out);
~~~

Identify the **three sources**, transformation paths, and **three sinks**. Explain what assumptions must be verified before concluding path traversal or Zip Slip can occur.

### Task B — Propose Remediations

For download, design an API taking documentId and verifying authorization before looking up storageKey. For upload, generate a UUID for the physical path, separate the display name, and enforce size limits. For ZIP, use a dedicated directory, validate every entry, and enforce quotas. Explain how **normalize** checks differ from **toRealPath** checks and when TOCTOU protection is still needed.

### Task C — Write Rules and Tests

Use Semgrep to write at least one rule covering upload filenames or ZipEntry names used directly in path expressions. Prepare:

- Two examples that **should be detected** (paths taken straight from untrusted values).
- Two examples that **should not trigger** according to the rule's syntactic target.
- One example that is **properly validated** yet still matches the rule; explain why triage is required.
- One example **passing through an intermediate variable/helper** missed by the syntax rule; state how to extend to data flow.

Do not automatically attach critical severity or CWEs to every match; clearly present **candidate findings** and conditions for verifying impact.

### Task D — Build a Test Matrix

Create a table covering valid paths, traversal, absolute paths, symbolic links, root-escaping ZIP names, duplicate filenames, and extraction limits. For each case state **input, expected outcome, test layer (unit/integration/DAST), and evidence to retain**.

### Answer Hints

- In all three snippets, client-supplied data or archive metadata determines the file-operation destination without visible boundary checks. Each snippet is a **risk candidate**, yet you must know OS permissions, controllable data, checks in calling layers, and actual execution flows.
- Simply replacing `../` with an empty string or checking paths with String.startsWith does not guarantee containment. Use normalized Path, component-based boundary checks, real paths, permissions, and race analysis.
- For ZIP, validate each entry destination **before writing**; enforce quotas on actual extracted bytes, not just uploaded ZIP size.
- Syntactic Semgrep rules isolate code for review; CodeQL/taint assists in tracing data flow, while unit/integration/DAST verify behavior. No single layer fully replaces the others.

## 12. Checklist When Reviewing File I/O in Java/Spring

- [ ] Identified the origin of every filename, path, and archive entry.
- [ ] Validated the final destination path at the layer performing file I/O, not only in the UI/controller.
- [ ] Avoided letting users choose physical paths; preferred server-issued IDs and storageKeys.
- [ ] Used Path.startsWith(Path) for component-wise checks after normalize; evaluated toRealPath and symlinks per permission model.
- [ ] Enforced user/tenant authorization for every document.
- [ ] For uploads, restricted size, file type, storage location, display-name handling, and execute permissions.
- [ ] For archives, verified entry names, private directories, overwrite policies, symlinks, and post-extraction data.
- [ ] Enforced limits on entry count, extracted bytes, disk quota, CPU, and processing time.
- [ ] Assessed concurrency, symbolic links, and TOCTOU when untrusted writers exist.
- [ ] Wrote positive/negative tests and verified SAST findings in real code context.
- [ ] Recorded source revision, rules, DAST scope, and triage evidence in CI/CD.

## Summary

In Java/Spring, file-access flaws often start with a tiny step: passing a client- or archive-supplied name into Path.resolve and calling Files or storage APIs. **Path traversal** can expose or alter data outside permitted areas; **Zip Slip** can write files beyond the extraction directory; **zip bombs** and resource flaws can cause disruption even with valid path names. Remediation requires combining authorization, server-controlled storage keys, Path-based containment, symlink/TOCTOU awareness, resource limits, and behavioral testing. Semgrep and CodeQL help locate code paths to inspect; results become valuable when verified with proper tests and evidence from an authorized environment, rather than treating a syntax match as a proven vulnerability.
