# File Name Validation — Safe Filename Specification

## 1. A filename is input data, not permission to choose storage location

An upload feature receives the name `invoice.pdf` and concatenates it directly onto a storage directory. This approach looks convenient because operators see familiar names. However, the caller is allowed to influence the name of the object the server will create, replace, or look up.

If the input is a path, a name with special OS meaning, or a name interpreted differently by components, the result is no longer simply "saving a document." The system can write outside the intended area, overwrite another file, select the wrong object, or render misleading display content.

In the Input Validation chapter, **file name validation** defines and enforces the contract for values called filenames: where they come from, what they mean, which forms are allowed, and at which boundaries they are used.

This lesson aims to turn the generic requirement "validate filename" into sign-off-ready conditions. The design must prove:

- Users cannot choose storage paths through the filename.
- Valid names are handled consistently across parsers, applications, storage, and download flows.
- Invalid input is rejected explicitly rather than silently altered into another object.
- Filename checks do not replace content validation, authorization, or path protection.

Thresholds and requirement IDs in this lesson are examples for a hypothetical system, not a naming rule applicable to every product.

## 2. Distinguish four values often lumped together as "filename"

| Value | Who decides | Role | Can it be used directly as a path? |
|---|---|---|---|
| Client-supplied name | Client or integration source | Untrusted metadata | No |
| Policy-validated display name | Application per product contract | Display and download name suggestion | No |
| File record ID | Server | Metadata lookup and authorization check | Must not treat the ID itself as access permission |
| Storage key or physical name | Server per internal structure | Identifies object inside permitted storage area | Only through controlled storage layer |

Example:

```text
client filename:     invoice-2026.pdf
display filename:    invoice-2026.pdf
file record ID:      file-demo-472
storage key:         9414d94f-4654-48c8-95fa-6e85edcc0bd0.blob
owner:               tenant-demo-12
state:               QUARANTINED
```

In the example, the storage key is not built by appending the client name to a prefix. The display name can change via a rename feature, while the stored object is still looked up by record and internal key.

If two people upload the same name `invoice-2026.pdf`, the system does not need to overwrite or auto-suffix the same path. Two records can hold two independent storage keys. Whether duplicate display names are permitted within the same business folder is a separate product rule.

OWASP recommends using application-generated names, restricting user-controlled names, and setting appropriate bounds on filenames. This lesson uses that principle as the foundation for separating metadata from storage keys. See [OWASP File Upload Cheat Sheet — Filename Safety](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html#filename-safety).

## 3. Ways a filename can escape metadata semantics

### 3.1. Names containing path structures

The following values must be treated as test scenarios, not ordinary flat filenames:

```text
../report.pdf
folder/report.pdf
folder\report.pdf
/var/example/report.pdf
C:\example\report.pdf
C:report.pdf
\\server\share\report.pdf
```

Some strings carry relative, absolute, drive-relative, or platform namespace path semantics. Interpretation depends on OS and API. Therefore, checking with a Linux machine's path parser does not automatically guarantee safety if the data is later handled by a Windows worker.

If the contract accepts only a flat name, detecting separators is not a reason to extract the trailing segment and continue. A strict endpoint can reject the entire value because the caller violated the contract.

Some protocols or integration sources genuinely send paths alongside names. When support is needed, design a dedicated translation layer specifying how metadata is extracted while still never using client-supplied paths as storage targets.

### 3.2. Platform-specific special names

Windows has reserved device names such as `CON`, `NUL`, `COM1`, or `LPT1`; appending an extension does not always turn them into ordinary names. Trailing dots or spaces also carry compatibility restrictions. Policies must reconcile against real platforms rather than testing only a few examples. See [Microsoft — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file).

Colons also carry meaning in NTFS stream naming. Thus, `report.pdf:extra` should not be treated as a normal flat name in a policy requiring Windows compatibility. Refer to [Microsoft — File Streams](https://learn.microsoft.com/en-us/windows/win32/fileio/file-streams).

Do not infer that every colon produces the same effect across all platforms. What must be specified is the set of names accepted by the application and the environments the data traverses.

### 3.3. Names causing file-type confusion

`report.pdf.exe`, `report.PDF`, `report.pdf.`, or names with dot-like characters can be handled differently across layers. UIs might truncate names; one component might inspect the prefix or extension differently from the component serving content.

Requirements must explicitly define how extensions are identified, whether multiple dots are accepted, and whether matching is case-sensitive. Never use a substring check like "name contains `.pdf`" to conclude a file belongs to an allowed type.

Even a proper name `report.pdf` does not prove the content is a safe PDF. The name is only one metadata condition; content checks and file-serving controls belong to separate requirements.

### 3.4. Names entering new contexts

Filenames may be rendered in HTML, written to logs, placed in HTTP headers, emailed, or passed as arguments to processing tools. A name that does not escape paths can still contain control characters or data dangerous for those contexts.

Hence, "filename validated" does not mean the raw name can be inserted everywhere. Each point of use requires an appropriate API and representation.

## 4. Preferred architecture: separating display name from storage key

An illustrative flow:

```text
Multipart / API input
        |
        v
Bounded protocol parser
        |
        v
Untrusted client name
        |
        v
Display name policy
        |
        +------> File record metadata
        |
        v
Server generates independent storage key
        |
        v
Create new object in dedicated quarantine area
        |
        v
Content inspection and related upload workflow
        |
        v
Publish READY status per system conditions
```

Three boundaries matter.

First, the protocol parser decodes and parses strictly within protocol responsibilities. The application does not repeatedly decode until the string "looks valid." Post-parse input must carry one consistent meaning when validated and used.

Second, the display name is metadata. A rename operation must never implicitly become a physical path move or cross-tenant object relocation.

Third, server-generated physical names do not depend on whether the original name "looks safe." Original name validation remains necessary for UX and metadata consumers, yet flaws in display-name handling should not grant control over write destinations.

An unguessable UUID or ID does not replace authorization checks. Read, download, rename, and delete flows must still verify the caller is permitted to act on that exact file record.

## 5. Writing a clear filename contract

A policy must answer the following question groups.

### 5.1. Source and decoding

- From which protocol parameter or API field is the name taken?
- When multiple name sources exist, which takes precedence and how are conflicts handled?
- Does the parser bound header length, part count, and total metadata size?
- Which data has already been decoded by the protocol, and which is plain literal characters?

Do not apply URL decoding by default to names in multipart forms. Strings with percent signs should be interpreted solely by the rules of the corresponding data field and protocol. If another layer decodes again post-validation, the design must eliminate that inconsistency.

### 5.2. Name shape and length

Explicitly state whether Unicode names, spaces, multiple dots, hidden names, or leading hyphens are accepted. These choices depend on the product and downstream components consuming the name.

Length must specify a unit: UTF-8 bytes, code points, or another defined unit. Under an ASCII-only policy, UTF-8 bytes and ASCII character count match; never extrapolate that to a Unicode policy.

Beyond business length limits for names, the parser still needs a cap before allocating large string objects. Never read unbounded metadata before checking long names.

### 5.3. Permitted transformations

If Unicode normalization, trimming, or case normalization is allowed, the contract must specify ordering and which value is persisted. Never "sanitize" by stripping dangerous characters and silently accepting the result.

For example, mutating `folder/report.pdf` into `folderreport.pdf` changes meaning rather than proving the original input was valid. Two different inputs can also collapse into the same name after mutation.

If the product wants to suggest a replacement name, it can return the suggested name for user confirmation in the product flow. That must be explicit behavior, not an invisible validation mechanism.

### 5.4. Extension policy

The specification must state allowed extensions, how extensions are split, and case handling. If only a single dot between stem and extension is supported, say so explicitly; this is a tight choice for a specific feature, not a universal definition of valid filenames.

Never use a client-sent extension to select an executable program, decide the final MIME type, or skip content inspection.

## 6. Illustrative contract for a document upload endpoint

Suppose an endpoint accepts only simple document names for a workflow with a fixed naming pattern. The product team decides on the following narrow policy:

| Attribute | Illustrative policy |
|---|---|
| Input type | Filename string after protocol parser |
| Missing, null, empty | Reject |
| Character set | ASCII: letters, digits, hyphens, underscores, and one structural dot |
| Stem | 1 to 64 characters; first character is letter or digit |
| Remaining stem characters | Letters, digits, `-`, `_` |
| Extension | Exact lowercase `pdf` or `png` |
| Dot count | One dot separating stem and extension |
| Total length | Maximum 68 ASCII characters, including dot and extension |
| Implicit normalization | No trim, no case change, no additional decoding |
| Reserved device names | Reject per set declared in policy |
| Display name | The exact accepted name |
| Storage key | Server-generated independently, containing no client name |
| Duplicate display names | Never overwrite objects; business duplicate-name rules handled separately |

This policy does not support accented Vietnamese names or names with spaces. That is an explicit trade-off of the example, not a recommendation to ban international names in every application.

If the product needs to preserve names like `Hóa đơn tháng 11.pdf`, build an appropriate Unicode policy for metadata, length bounds, and display protections. The storage key should still remain independent of that name.

## 7. Security requirement set and evidence

The codes below are examples to link with system risks, design, and acceptance scenarios.

### FNAME-01 — Client names cannot choose storage targets

All create, read, or delete operations on stored objects must rely on internal keys looked up through authorization-checked records. Client names and display names must not be concatenated directly into paths or object keys for those operations.

**Evidence:** record-to-storage-key mapping flow; tests with two different names, names containing paths, and metadata renames causing no unintended physical target changes.

### FNAME-02 — Accept only names matching the published contract

The server must enforce type, length, structure, character set, extension, and special-name limits per endpoint policy. The frontend is not the sole enforcer.

**Evidence:** valid and invalid test vectors; direct API calls; consistent outcomes across relevant upload, import, and metadata update paths.

### FNAME-03 — Validate and use the exact same representation

Names must be validated after the protocol-defined parsing or decoding step. No downstream layer may transform the name further in a way that alters the validated meaning.

**Evidence:** tests with encoded names, percent signs, Unicode, and conflicting metadata sources; observe exact values reaching each component.

### FNAME-04 — Do not silently fix invalid names

Out-of-contract input must be rejected or routed through a product-defined rename flow. Never strip characters, truncate lengths, or extract basename to turn invalid input into success without the caller's knowledge.

**Evidence:** names with paths or over-limit lengths do not create an altered name in storage; responses never report upload success for a silently altered object.

### FNAME-05 — Do not overwrite on key collision

Object creation must use conditional create-new semantics, failing if the key already exists. Never use separate check-existence-then-overwrite operations.

**Evidence:** forced collision and concurrent creation tests; existing objects remain intact; retries if any use new keys under an explicit budget.

### FNAME-06 — Path bounds and filesystem permissions

If using a filesystem, storage areas and parent directories must be configured from trusted sources with proper permissions, preventing callers from altering directory structures. Path checks must account for symlinks and concurrent modifications.

**Evidence:** permission configs, deployment layout, path-escape tests, and symlink scenarios in a controlled test environment.

### FNAME-07 — Name does not prove content safety

Filename validation confirms only metadata compliance. Files must not transition to ready-to-use state solely because their names have an allowed extension.

**Evidence:** files with valid names but invalid content still pass through content inspection and are not published before meeting required conditions.

### FNAME-08 — Protect names across every output context

Rendering names, logging, and building download names must use context-appropriate mechanisms; never concatenate untrusted metadata directly into HTML, HTTP headers, or shell commands.

**Evidence:** tests with control characters and international names across supported flows; responses/headers/logs suffer no record injection or structural corruption.

### FNAME-09 — Names do not expand access rights

Duplicate names, names resembling system documents, or guessable IDs must not grant access to another user's file. Renaming and downloading must check permissions on the record before accessing the object.

**Evidence:** cross-tenant tests, renaming to another user's filename, and direct access using unauthorized IDs or keys.

## 8. Java example: flat-name validator and independent storage key

The code below illustrates the narrow ASCII policy in Section 6. It is neither a content-type recognizer nor a complete upload service.

```java
import java.io.IOException;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class DocumentFileNames {
    private static final int MAX_NAME_LENGTH = 68;

    private static final Pattern NAME = Pattern.compile(
            "([A-Za-z0-9][A-Za-z0-9_-]{0,63})[.](pdf|png)");

    private static final Set<String> RESERVED = Set.of(
            "CON", "PRN", "AUX", "NUL");

    public static final class AcceptedName {
        private final String displayName;
        private final String storageKey;

        private AcceptedName(String displayName, String storageKey) {
            this.displayName = displayName;
            this.storageKey = storageKey;
        }

        public String displayName() {
            return displayName;
        }

        public String storageKey() {
            return storageKey;
        }
    }

    public static AcceptedName validateAndAllocateKey(String suppliedName) {
        if (suppliedName == null || suppliedName.isEmpty()) {
            throw failure("FILE_NAME_REQUIRED");
        }

        if (suppliedName.length() > MAX_NAME_LENGTH) {
            throw failure("FILE_NAME_TOO_LONG");
        }

        Matcher matcher = NAME.matcher(suppliedName);
        if (!matcher.matches()) {
            throw failure("FILE_NAME_INVALID_FORMAT");
        }

        String stem = matcher.group(1).toUpperCase(Locale.ROOT);
        if (isReserved(stem)) {
            throw failure("FILE_NAME_RESERVED");
        }

        // Do not derive storage key from client name, extension, or path.
        String key = UUID.randomUUID() + ".blob";
        return new AcceptedName(suppliedName, key);
    }

    public static SeekableByteChannel openNewQuarantineObject(
            Path trustedPrivateRoot,
            AcceptedName acceptedName) throws IOException {

        Objects.requireNonNull(trustedPrivateRoot);
        Objects.requireNonNull(acceptedName);

        // Root comes from trusted config and is protected by deployment permissions.
        Path root = trustedPrivateRoot.toRealPath();
        Path target = root.resolve(acceptedName.storageKey());

        return Files.newByteChannel(
                target,
                StandardOpenOption.WRITE,
                StandardOpenOption.CREATE_NEW);
    }

    private static boolean isReserved(String stem) {
        return RESERVED.contains(stem)
                || stem.matches("COM[1-9]")
                || stem.matches("LPT[1-9]");
    }

    private static IllegalArgumentException failure(String code) {
        return new IllegalArgumentException(code);
    }
}
```

Key characteristics to read accurately:

- `matches()` validates the full string rather than searching for a valid-looking segment.
- The pattern accepts ASCII only, so code-unit measurement here creates no Unicode discrepancy within accepted names.
- The policy rejects multiple dots, separators, colons, spaces, and control characters at the structural level.
- Reserved ASCII device names are checked case-insensitively; non-ASCII Unicode variants do not pass the ASCII pattern.
- `AcceptedName` has a private constructor; callers cannot use a public constructor to pass an arbitrary storage key into the persistence method.
- The storage key uses a neutral `.blob` suffix; MIME type and safety state are not decided from client extensions.
- Opening the object returns a channel so the caller writes through that exact handle rather than checking, closing, and reopening by name.

Per the [Java Files API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html), `CREATE_NEW` creates a new file and fails if the name already exists; the existence check and creation are atomic per API contract. This differs from calling `exists()` and then writing in a mode that can replace objects.

The example assumes the root and parent directories are protected and callers cannot swap them. Calling `toRealPath()` before opening does not solve every race if an untrusted process can alter directory structures between those two points. When the threat model includes that capability, use directory-handle-relative operations or platform-appropriate isolation.

Callers must still close the channel, cap actual bytes written, clean up partial files, and publish the record only after completing upload checks. These responsibilities must not be assumed already handled by the name validator snippet.

## 9. When paths must be handled: string checks are not enough

Some file-management features genuinely need relative paths, such as a user's folder manager. That is a different contract from a flat filename.

Define the allowed root, component structure, permissions on objects, and containment enforcement. The example below illustrates lexical path checking only:

```java
Path candidate = root.resolve(relativePath).normalize();

if (!candidate.startsWith(root)) {
    throw new IllegalArgumentException("PATH_OUTSIDE_ROOT");
}
```

Do not copy this snippet and treat it as a complete solution. It assumes `root` and `candidate` are in compatible forms. `normalize()` resolves path components lexically without verifying actual symlink structure. A path that looks nested under root can still point elsewhere through the filesystem.

Also never replace `Path.startsWith` with string prefix comparison. A directory name sharing a text prefix is not necessarily a subdirectory.

For files that do not exist yet, you cannot merely call `toRealPath()` on the file itself and ignore creation races. Design parent directory access, directory modification permissions, creation operations, and race handling for the platform. See [Java Path API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html) and [OWASP Path Traversal Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Path_Traversal_Prevention_Cheat_Sheet.html).

If business logic does not require callers to pick paths, the simpler contract is not accepting paths at all. Have callers send record IDs and enforce authorization on those IDs.

## 10. Unicode and multi-platform compatibility

An international system has legitimate reasons to keep names like `Báo cáo quý IV.pdf`. Do not use an ASCII allowlist example as an excuse to conclude every non-ASCII name is dangerous.

Instead, display-name policies must address clearly:

- Length in the chosen unit and byte caps for channels transmitting the name.
- Normalization form if the product considers equivalent Unicode representations the same name.
- Control characters, directional formatting characters, and forms that can make UI rendering misleading.
- Duplicate-name rules regarding casing or normalization within business scope.
- How overly long names and extensions are displayed without hiding important details.
- The target platforms to which names are exported or archived.

Do not promise that normalization catches all visually similar characters. A name with Latin lookalike characters can still differ in representation; that is a policy and UX issue rather than an automatic effect of NFC.

When exporting multiple files into an archive, metadata names can once again become entry paths. Define a separate export policy for entry names, duplicate names, and directory structures. A display name accepted for database storage is not automatically a safe archive entry name.

Likewise, entry names read from an archive are not flat upload filenames. Extraction workflows must check each entry's path, size, and related properties per that feature's contract.

## 11. Download names and output contexts

### 11.1. HTTP headers

Download names often appear in `Content-Disposition`. Never concatenate raw original names directly into a header. Use framework header builders, restrict control characters, and support international filename encoding per protocol.

`filename` is a hint for the receiver, not permission for the sender to impose a local path. The RFC also warns against path components and trusting extensions. Refer to [RFC 6266, Section 4.3](https://www.rfc-editor.org/rfc/rfc6266.html#section-4.3).

Download names must not independently dictate MIME types. Served content types must bind to system data and policies, accompanied by appropriate controls on browser content handling.

### 11.2. HTML and UI

Insert names into text nodes using framework escaping mechanisms. Never build HTML by concatenating raw names into markup, attributes, or scripts.

For long names, the UI can truncate display while still letting users inspect the full name safely. Do not let truncation hide the extension or create a false impression of the file type.

### 11.3. Logs and processing tools

Logs should use file record IDs, policy codes, and outcomes. If names are needed, enforce size caps and safe representations, considering that names may contain personal data or business details.

Never use raw names to assemble shell commands. When invoking processing tools, use structured argument APIs and internal paths; still understand the tool's argument parsing rules. Avoiding a shell does not automatically eliminate every case where a name is parsed as an option flag.

## 12. Test matrix under the illustrative contract

The table below applies to the ASCII policy in Section 6, not as a statement about filename validity on every filesystem.

| Input or scenario | Expected outcome | What is verified |
|---|---|---|
| `invoice-2026.pdf` | Accept name; content not yet concluded | Ordinary business case |
| `scan_01.png` | Accept name | Allowed character set and extension |
| 64-char stem + `.pdf` | Accept | Includes 68-character boundary |
| 65-char stem + `.pdf` | Reject | Stem and total-length limits |
| Missing, null, empty string | Reject | Required filename contract |
| `invoice.PDF` | Reject | Lowercase extension policy, no silent folding |
| `invoice.backup.pdf` | Reject | Single-dot contract |
| `../invoice.pdf` | Reject | Rejects relative paths |
| `folder\\invoice.pdf` | Reject | Independent of test host separator |
| Absolute, drive-relative, or UNC name | Reject | Prevents choosing storage namespace |
| `NUL.pdf`, `con.png`, `COM1.pdf` | Reject | Policy reserved names |
| `invoice.pdf:extra` | Reject | Rejects stream structures |
| Name with trailing space or dot | Reject | No silent compatibility stripping |
| Name with CR, LF, or NUL | Reject | Rejects control characters |
| Name with percent sign or Unicode | Reject in example | Explicit ASCII allowlist enforced |
| Two uploads with same display name | No overwrite | Independent storage keys and metadata |
| Forced storage key collision | Creation fails safely | Existing object not replaced |
| Valid name with unsuitable content | Not published solely due to name | Separates metadata and content inspection |

Beyond unit-testing the validator function, send real payloads through the protocol parser. If the parser returns only the trailing path segment or picks one of multiple name fields, verify whether that behavior matches the contract.

For systems supporting Unicode, add equivalence tests for normalization, directional characters, and duplicate names per product rules. Do not transfer expectations from the ASCII table onto a Unicode policy without adjusting.

When testing containment or symlinks, use a dedicated test directory with dummy data. Evidence must confirm no object was created or modified outside the scenario's allocated area.

## 13. System-level acceptance criteria

An illustrative set of criteria:

1. All filename sources and transformations are defined in the contract.
2. The server rejects structurally invalid names before producing business side effects.
3. Storage keys are generated independently; no client name appears directly in physical paths or object keys.
4. Records sharing a display name never modify existing files.
5. Conditional creation and collision handling are verified under concurrency tests.
6. Storage areas, directory permissions, and containment mechanisms match the threat model.
7. Downloads, renames, and deletes verify permissions on the exact record.
8. Names do not break HTML, headers, or logs across supported flows.
9. Files failing content checks are not published solely because their filename is valid.
10. Error responses contain no internal paths and do not echo full untrusted metadata.

A "validator PASS" result proves only part of the contract. System-level sign-off requires runtime configurations, data paths, and post-operation state.

For failures occurring after creating a quarantine object, the workflow must define how partial files and incomplete metadata are managed. Cleanup must rely on internal keys and trusted state, never targeting files by client name.

If a legacy flow still stores files directly by client name, document that as a gap. Never conclude the entire system is compliant simply because a new endpoint uses storage keys.

## 14. Specifications that easily lead to flawed implementations

| Insufficient specification | Problem | Clarification |
|---|---|---|
| "Strip `../` from name" | Targets one pattern only, can silently alter meaning | Define flat names or separate paths; reject out-of-contract |
| "Taking basename is safe" | Behavior depends on parser and platform | Never use client name to pick target; specify translation layer if needed |
| "Accept `.pdf` only" | Unclear extension splitting and no content check | State name grammar, extension, and separate content gate |
| "UUID name needs no ACL" | Unguessability is not authorization | Check permissions on the record for every operation |
| "Normalize then startsWith root" | Ignores filesystem structures and races | Establish permission model, containment, and safe creation |
| "Sanitized name can go into headers" | Validation does not replace output representation | Use header APIs and protocol-compliant encoding |
| "Overwrite if duplicate" | Callers can replace unauthorized objects | Conditional create-new; file update is a separately authorized feature |
| "All Unicode names banned" | Unexplained product trade-off | Separate international metadata policy, independent storage key |

## 15. Practice exercise

A submission portal receives `filename` from multipart upload, saves the file as `uploadRoot + filename`, displays `filename` in a list, and reuses it as the download name. A thumbnail-generation job runs on a different OS from the API. Users can rename submissions after upload.

Build verifiable requirements:

1. Distinguish client name, display name, record ID, and storage key.
2. Choose a policy for international names and explain permitted transformations.
3. State how to ensure renaming neither moves objects nor expands permissions.
4. Write non-overwriting creation requirements and key-collision scenarios.
5. Define path, directory permission, and symlink checking boundaries.
6. Build a test matrix for parsers, Windows/Linux, and download flows.
7. Specify content inspection that extensions cannot replace.
8. Define evidence that a rejected name creates no published object.

Outputs must clearly state policies, enforcement points, and evidence. A regex or character ban list is only an implementation detail, not the complete filename security requirement.

## 16. References

- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): upload defense layers and application-generated names.
- [OWASP Path Traversal Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Path_Traversal_Prevention_Cheat_Sheet.html): path boundaries and containment.
- [Microsoft — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file): Windows naming rules and reserved names.
- [Microsoft — File Streams](https://learn.microsoft.com/en-us/windows/win32/fileio/file-streams): NTFS stream syntax in filenames.
- [Java Path API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html) and [Java Files API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): path operation and file creation semantics.
- [RFC 6266](https://www.rfc-editor.org/rfc/rfc6266.html): suggested filenames in HTTP Content-Disposition.

A sign-off-ready filename design controls both what a name means and where it is used. Separating metadata from storage keys narrows the power of input data; clear contracts and end-to-end testing prove that boundary holds when the system handles real files.
