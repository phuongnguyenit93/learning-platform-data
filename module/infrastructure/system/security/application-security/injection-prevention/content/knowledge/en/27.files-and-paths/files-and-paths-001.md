# Filename injection

## Learning objectives

After this lesson, you can:

- Explain **filename injection** when an untrusted filename string is interpreted as a **path, command, header syntax, HTML, or access rule**, rather than data.
- Distinguish display name, basename, filesystem path, URL path, object-storage key, and server-issued resource identifier.
- Analyze risks of `../`, cross-OS separators, absolute paths, Windows reserved names, Unicode, control characters, spoofed extensions, symlinks, hardlinks, and race conditions.
- Design upload, download, rename, and delete based on **server-generated storage key + metadata display name + backend authorization**, without using the raw filename to determine file location.
- Separate bug classes: path traversal, arbitrary file overwrite, archive entry injection (Zip Slip), shell option injection, HTTP header injection, HTML/DOM injection, and log/CSV injection.
- Use structured Python, Node.js, and Java APIs combined with validation, exclusive creation, and least-privilege system permissions.
- Build a test matrix covering unusual filenames, two operating systems, symlinks, archive extraction, cross-tenant permissions, and output testing.

This lesson belongs to the **Files and paths** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection vulnerabilities when untrusted data is interpreted as commands, queries, or execution syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. For filename injection, the primary boundary is **filename data → path/filesystem grammar or downstream parser**. SPECIAL_NOTE is provided empty, with no additional constraints.

## 1. A user-supplied filename is not permission to choose a storage location

An upload form contains:

~~~text
originalFilename: "Bao cao.pdf"
content: binary data
~~~

Unsafe implementation:

~~~js
// Wrong: client can influence the filesystem target.
const target = uploadRoot + "/" + req.file.originalname;
await fs.promises.writeFile(target, req.file.buffer);
~~~

If the filename contains separators or special values, the path after normalize/resolve can differ from what the application expects; duplicate names can also overwrite files.

Preferred design:

~~~text
Client: originalFilename="Bao cao.pdf"
                  ↓
Server: validate metadata, size, type, and permissions
                  ↓
Server: generate random storageId + policy-approved extension
                  ↓
Filesystem: privateRoot / storageId.ext
Database: id, ownerId, displayName, storageKey, mimeType, size
                  ↓
Download: lookup by id + authorization; only displayName
          is used for the download filename
~~~

**Principle:** The display name is data. **The storage path and permissions** are decided by the server.

## 2. Filename injection is a risk family, not a single payload

| Category | Data interpreted as | Consequence |
| --- | --- | --- |
| **Path traversal** | `..` and directory separators | Access outside the intended root |
| **File overwrite** | Duplicate filename or controlled path | Overwriting resources |
| **Symlink / hardlink abuse** | Filesystem links | Accessing an unintended target |
| **Race / TOCTOU** | File/path changed between check and use | Operating on a different object |
| **Archive filename injection** | Archive entry path | Writing files outside the extraction root |
| **Shell/option injection** | Shell metacharacters or CLI flags | Unintended commands/options |
| **HTTP header injection** | Filename in `Content-Disposition` | Malformed header or download name |
| **HTML/DOM injection** | Filename in HTML parser | XSS/HTML injection |
| **Log/CSV injection** | Filename in logs/spreadsheets | Log forging / formula interpretation |
| **Extension confusion** | Filename suffix deciding content type | Active content or policy bypass |
| **Name collision** | Identical names after normalize/case-fold | File confusion/overwrite |

These issues can occur simultaneously, yet defense must be applied **per sink**. Never equate every filename injection with code execution.

## 3. Trust boundary diagram

~~~mermaid
flowchart TD
  U["HTTP upload / API / DB / archive / partner"] --> V["Validate metadata, schema, size"]
  V --> M["Display name as metadata only"]
  V --> K["Server-generated storage ID"]
  K --> P["Trusted private root / controlled path"]
  P --> A["Exclusive write / read / delete + authorization"]
  M --> O{"Where does display name go?"}
  O -->|"HTTP download"| H["Content-Disposition builder"]
  O -->|"Web UI"| D["textContent / autoescape"]
  O -->|"CLI"| C["No shell, fixed argv + option boundary"]
  O -->|"Log/CSV"| L["Structured log / safe spreadsheet cell"]
  U -. "Do not concatenate raw" .-> X["Filesystem path or command source"]
  X -. "Risk" .-> A
~~~

Ask: where does the filename come from? Is there Unicode/URL encoding transformation? Who chooses the directory, owner, extension, and download filename? If the name is forwarded to a command/header/HTML/CSV, is the data serialized properly for the new context?

## 4. Distinguishing types of names and paths

| Type | Example | Should the client decide it? |
| --- | --- | --- |
| Display name | `Báo cáo quý 4.pdf` | Allowed, but must be validated/escaped at the sink |
| Basename | `report.pdf` | Not a safe identifier by itself |
| Filesystem path | `/srv/app/private/f_abc.pdf` | No, managed by the server |
| Relative path | `docs/2026/report.pdf` | Only when the feature has a dedicated policy |
| URL path | `/download/f_abc` | Server route checks permissions |
| Object storage key | `tenant/8/f_abc.pdf` | Server-generated and bound to tenant |
| Download filename | `Báo cáo quý 4.pdf` | Metadata, processed via header serializer |

The storage ID should not change when a user renames the display name. An object-storage key is not identical to a filesystem path, but it can later be interpreted by sync tools or archive exports; do not hand over the raw key namespace to the client.

## 5. Dot segments, slash, and backslash

Strings to test:

~~~text
../../private.txt
..\..\private.txt
./report.txt
a/b.txt
a\b.txt
/var/tmp/report.txt
C:\Temp\report.txt
\\server\share\report.txt
~~~

On Unix-like systems, `/` is the path separator; on Windows, many APIs also interpret `\` and drive/UNC syntax. A name that looks harmless on the current OS can become a path when transferred to another worker/host.

If an input must be **a single filename**, **reject slashes and backslashes** rather than silently taking the basename and writing to the filesystem. When a relative path is needed, design dedicated schemas for path segments, containment, symlink handling, and authorization.

Simply blocking `../` via substring fails because of backslashes, encoding, normalization, or multi-segment combinations.

## 6. URL path and filesystem path are two different languages

Raw/encoded examples:

~~~text
../private.txt
%2e%2e%2fprivate.txt
%252e%252e%252fprivate.txt
~~~

A request can pass through a browser, CDN, reverse proxy, web router, and then the application. These layers may decode at different times. If one representation is checked while a subsequently decoded representation is used, protections can lose effect.

You should:

1. Define whether the request field is a URL component or filename metadata.
2. Parse the URL per protocol specification; do not arbitrarily decode multiple times.
3. Validate the value after the designated transforms.
4. Never concatenate the request pathname into a filesystem path.
5. Only allow file IDs to look up server-owned records.
6. Test the entire proxy/router/handler chain with encoded separators.

**URL percent-encoding is not filesystem permission checking.**

## 7. Control characters and NUL

Characters to consider:

~~~text
NUL = \0
CR  = \r
LF  = \n
TAB = \t
DEL = 0x7F
~~~

Many modern filesystem APIs reject NUL, but do not assume every native binding, framework, and downstream serializer behaves identically. CR/LF can cause log forging or header injection if the name is concatenated raw. Control characters also make UI, CSV, and CLI output hard to read.

For short display filenames, policies typically **reject control characters**, cap character/byte counts, and handle invisible or bidi control characters according to business requirements.

## 8. Unicode, case folding, and confusable characters

A name can:

- Be represented in Unicode NFC or NFD.
- Look visually identical while having different bytes.
- Collide on a case-insensitive filesystem while remaining distinct on a case-sensitive one.
- Contain zero-width or bidi/RTL controls that alter visual ordering.
- Contain confusable characters that mislead users about the extension.
- Be normalized when moving files across Linux, macOS, Windows, or ZIP tools.

**Never use display name as a unique resource key.** You can normalize to NFC for UI metadata and apply clear bounds, but identity and permissions must be tied to an **opaque server ID**, not display-name comparisons.

## 9. Windows has many special names and characters

Names that Windows can treat specially:

~~~text
CON
PRN
AUX
NUL
COM1
LPT1
~~~

There are also trailing dots/spaces, drive letters, UNC paths, colons related to NTFS alternate data streams, and restricted characters such as `< > : " / \ | ? *`.

You do not need to manually list every filesystem rule if the **storage filename is server-generated from a restricted ASCII character set**. The display name is validated as metadata and tested for display/download across client operating systems.

## 10. Using basename is not enough

Example:

~~~js
// DO NOT treat basename as path/permission validation.
const name = path.basename(req.file.originalname);
~~~

`basename` is a path-processing operation according to a specific platform/grammar. It does not guarantee:

- That the name matches the schema or lacks control characters.
- That the name is not a reserved name on another OS.
- That the name does not collide with another user's file.
- That the name does not have an unapproved extension.
- That the owner has permission to write or overwrite the file.
- That all slash/backslash variants are interpreted consistently.

For typical uploads, **not using the client filename to build the storage path** reduces attack surface far more effectively than sanitizing basename and writing the file.

## 11. Path prefix comparison can be wrong

Python example:

~~~python
# INSUFFICIENT: /srv/app/uploads_backup shares the same string prefix.
if candidate.startswith("/srv/app/uploads"):
    allow()
~~~

Instead of string prefix matching, when containment checks are genuinely required, use a **filesystem-aware path relation** and evaluate symlinks:

~~~python
from pathlib import Path

root = Path("/srv/app/private-uploads").resolve(strict=True)
candidate = (root / "reports" / "x.txt").resolve(strict=False)

if not candidate.is_relative_to(root):
    raise ValueError("Outside allowed root")
~~~

**Important limitation:** This check is only a point-in-time snapshot; it **does not solve TOCTOU** if directory entries can change between check and open. `resolve(strict=False)` also has limitations when the target does not yet exist. For attacker-controlled paths, use directory handles and OS-appropriate no-follow/open-at primitives.

## 12. path.join has no authorization function

~~~js
// Unsafe if userFilename is uncontrolled.
const destination = path.join(uploadRoot, userFilename);
~~~

`join` constructs a valid path; it does not prove:

- That it stays within the intended root after normalization.
- That it does not traverse a symlink.
- That it does not overwrite an existing name.
- That the caller has permissions on the target record/file.
- That the filename will not be handled differently on another OS.

**Better approach:** the server generates an ID and approved extension, using only server-owned values to construct the path.

## 13. File records and storage keys should differ from display names

A metadata record:

~~~json
{
  "id": "f_8e8b9a",
  "ownerId": "u_123",
  "displayName": "Báo cáo quý 4.pdf",
  "storageKey": "f/8e8b9a/blob.pdf",
  "mediaType": "application/pdf",
  "size": 102400,
  "state": "ready"
}
~~~

Here, ID and storageKey are server-issued; displayName must not be used as a filesystem target; ownerId and permissions are enforced by the backend; mediaType is the result of content inspection rather than blindly trusting the client's Content-Type. Renaming the display name does not require changing the physical storage path.

**Foundational takeaway:** Separate the **untrusted display filename** from the **server-controlled storage identity**, then check each parser/sink wherever the data flows next.

## 14. Validate display filename without using it as a storage path

A display-name policy can specify that the value must be a non-empty string within UTF-8 character/byte limits, containing no `/`, `\`, NUL, CR/LF, tab, or control characters; and not `.` or `..`. You can apply Unicode NFC and reject confusing bidi controls.

Node.js example:

~~~js
function validateDisplayName(input) {
  if (typeof input !== "string") {
    throw new Error("Filename must be a string");
  }

  const name = input.normalize("NFC");

  if (name.length < 1 || name.length > 160 ||
      Buffer.byteLength(name, "utf8") > 240 ||
      name.trim() !== name ||
      name === "." || name === ".." ||
      /[\/\\\u0000-\u001F\u007F]/u.test(name) ||
      /[\u202A-\u202E\u2066-\u2069]/u.test(name)) {
    throw new Error("Invalid display filename");
  }

  return name;
}
~~~

**Limitation:** This is *metadata* validation; it does not cover all reserved device names, Unicode format characters, and Windows rules. Rules can be stricter or looser depending on business needs. **Never use this validated output as a physical filename to choose a write location.**

Why? Names can collide, can be handled differently by the filesystem, and authorization must still be tied to the file record.

## 15. Extension and Content-Type do not prove content type

A file named `report.pdf` does not self-prove that its bytes are PDF. Similarly, the MIME type in a multipart header or JSON request can be controlled by the client.

An upload policy should:

1. Allowlist formats based on actual functionality.
2. Enforce size, time, file count, and quota limits.
3. Inspect bytes/signatures/structure with tools suited to the file type.
4. For PDF, images, Office, archives, or complex content, consider scanner/CDR and parser hardening per threat model.
5. Do not serve uploaded content as executable code on the application origin.
6. Have the server derive the approved extension from MIME/content evaluation rather than taking the raw suffix.
7. When presenting files, distinguish download-only files from renderable files.

**Never treat renaming the suffix to `.txt` or `.pdf` as making a file safe.** Active content, malware, polyglot files, and parser bugs live at a different layer from the filename.

## 16. Double extensions and display-name confusion

Examples to test:

~~~text
report.pdf.exe
image.jpg.html
report.PDF
report.pdf.
report .pdf
hidden..pdf
~~~

Dot-like characters, case folding, or Unicode bidi controls can also make the displayed extension appear different from expected.

Verify actual MIME/content and only allow extensions on the policy allowlist; do not rely solely on `filename.endsWith(".pdf")`. If a format can contain active content, serve downloads with `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, and an isolated origin when appropriate; these headers **do not replace permission/content checks**.

## 17. Stateful secure upload pipeline

~~~text
Authenticate uploader
    ↓
Authorize tenant + quota + action
    ↓
Parse multipart/stream within limits
    ↓
Validate originalName for display purposes
    ↓
Content inspection and approved media type
    ↓
Generate storage ID + private storage target
    ↓
Exclusive create / streaming write
    ↓
Check size, hash, scan, and post-processing
    ↓
Commit metadata: owner + storage key + status READY
~~~

Use intermediate states such as `QUARANTINED`/`SCANNING`/`READY` when the workflow requires them. When write, scan, or DB commit fails, clean up temporary files and roll back metadata/idempotency appropriately.

If using object storage and pre-signed upload URLs, the server must bind **key, owner, content constraints, expiration, and permissions** before issuing them. Do not let clients pick arbitrary keys in another tenant's namespace.

## 18. Python: random storage key and exclusive file creation

The following example assumes `content` was safely parsed and `verified_mime` comes from **server-side** content inspection, not the client-declared multipart Content-Type:

~~~python
from pathlib import Path
from uuid import uuid4

# PRIVATE_ROOT exists; only the trusted service can modify it and its parents.
PRIVATE_ROOT = Path("/srv/app/private-uploads")

ALLOWED_SUFFIX = {
    "application/pdf": ".pdf",
    "image/png": ".png",
}

def save_verified_upload(content: bytes, verified_mime: str) -> str:
    if not isinstance(content, bytes):
        raise TypeError("Expected bytes")
    if not 1 <= len(content) <= 5 * 1024 * 1024:
        raise ValueError("Invalid upload size")

    suffix = ALLOWED_SUFFIX.get(verified_mime)
    if suffix is None:
        raise ValueError("Unsupported media type")

    storage_id = uuid4().hex
    destination = PRIVATE_ROOT / (storage_id + suffix)

    # xb: create new file only; fail if destination already exists.
    with destination.open("xb") as output:
        output.write(content)

    return storage_id
~~~

**Significance:** No `original_filename` enters path construction; the suffix comes from policy; `xb` will not overwrite an existing target. A critical precondition is that **PRIVATE_ROOT and all parent directories are not attacker-controlled**. Production code requires streaming, RAM limits, cleanup on partial writes, scan/quarantine, and metadata transactions; `xb` does not replace those steps.

## 19. Node.js: using random UUID and `wx`

~~~js
const crypto = require("node:crypto");
const path = require("node:path");
const fs = require("node:fs/promises");

const PRIVATE_ROOT = "/srv/app/private-uploads";
const SUFFIX_BY_VERIFIED_MIME = new Map([
  ["application/pdf", ".pdf"],
  ["image/png", ".png"]
]);

async function saveVerifiedBytes(bytes, verifiedMime) {
  if (!Buffer.isBuffer(bytes) ||
      bytes.length < 1 ||
      bytes.length > 5 * 1024 * 1024) {
    throw new Error("Invalid upload bytes");
  }

  const suffix = SUFFIX_BY_VERIFIED_MIME.get(verifiedMime);
  if (!suffix) throw new Error("Unsupported media type");

  const storageId = crypto.randomUUID();
  const filePath = path.join(PRIVATE_ROOT, storageId + suffix);

  await fs.writeFile(filePath, bytes, {
    flag: "wx",
    mode: 0o600
  });

  return { storageId, filePath };
}
~~~

`wx` requires creating a new file and fails if the destination exists; the filename is server-generated. POSIX permissions apply where supported by the environment. This example buffers bytes for brevity and should not be used for large files; real implementations must stream under quotas, handle I/O errors, remove failed partial files, and keep the private directory non-writable by attackers.

`path.join` is safe with respect to choosing the storage target in this example only because **the root, UUID, and suffix are all server-managed**, not because `join` inherently prevents traversal.

## 20. Java: creating temporary files in a trusted root

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class UploadStore {
    private final Path privateRoot;

    public UploadStore(Path trustedRoot) {
        this.privateRoot = trustedRoot;
    }

    public Path saveVerified(
        InputStream input,
        String approvedSuffix
    ) throws Exception {
        // approvedSuffix from server allowlist, not user filename.
        Path temp = Files.createTempFile(
            privateRoot, "upload-", approvedSuffix
        );

        try (OutputStream out = Files.newOutputStream(
                 temp, StandardOpenOption.WRITE)) {
            input.transferTo(out);
        }

        return temp;
    }
}
~~~

This illustrates **not using the user filename as the physical target**, not a complete upload service: streaming byte limits, MIME validation, cleanup, scanning, metadata mapping, directory permissions, and OS permission policies are still needed. `Files.createTempFile` allocates a new name under the managed root; do not let an attacker choose `approvedSuffix` or `privateRoot`.

## 21. Symlinks: path looks right, target object differs

Suppose the upload directory contains a link:

~~~text
/private-uploads/shared -> /other-location
~~~

A string check `candidate.startsWith("/private-uploads")` could still permit operations across the link into another area.

Defenses:

- The storage root must be a dedicated directory where the service has least-privilege access and external users **cannot modify entries in the path tree**.
- Never pass raw paths/filenames into file operations.
- When forced to handle **directories modifiable by an attacker**, use primitives that open relative to a directory descriptor and enforce no-follow across **every involved component**, as supported by the OS.
- Account for hardlinks, mount points, and rename steps.
- Enforce principal/tenant mapping at the application layer.

**Do not assume adding `O_NOFOLLOW` alone suffices in every case.** On some OSes this flag applies to the final path component; symlinks in intermediate directories and races still require separate mitigations.

## 22. TOCTOU: checking does not guarantee the path will not change

An anti-pattern:

~~~python
# Insufficient when an attacker can modify directory entries.
if not target.is_symlink() and target.parent == trusted_root:
    target.write_bytes(data)
~~~

Between `is_symlink()` and `write_bytes()`, the file/directory can be swapped. This is **Time-of-Check to Time-of-Use (TOCTOU)**.

Mitigations:

1. Dedicated root where attackers cannot create/modify links.
2. Server-generated storage keys only.
3. Exclusive create (`xb`, `wx`, `O_CREAT | O_EXCL`) to avoid overwriting an existing destination.
4. When operating on an untrusted directory tree, use directory handles/file descriptors and OS-level path resolution policies rather than checking a string and reopening it.
5. For intentional file updates, use a temp file, write/flush, and policy-compliant atomic replacement while checking owner and version.
6. Run the service with minimal OS privileges.

**Exclusive create partially protects against name collisions**, but does not by itself make an attacker-managed directory tree safe.

## 23. Collisions, overwrites, and races between two uploads

If two users both upload `report.pdf`, using the display name as the storage name can cause:

- User A overwriting User B's bytes.
- Metadata records pointing to another owner's file.
- Unclear versions and change history.
- Retries creating/overwriting data unexpectedly.
- Difficulty verifying delete/rename permissions.

Solutions:

- Random/opaque storage IDs with adequate uniqueness.
- Exclusive create with no silent overwrite.
- Database unique constraints and owner/tenant mappings.
- Idempotency keys for request retries when needed; **never use filename as an idempotency key**.
- If a file-replace feature exists, verify record ID, owner, and version before the transaction.
- Clean up failed states and keep metadata consistent with physical objects.

Content hashes can be used for deduplication, but **do not replace authorization** and must avoid cross-tenant information leaks via deduplication.

## 24. Download, rename, and delete must use authorized file IDs

Recommended API:

~~~http
GET /api/files/f_8e8b9a/download
POST /api/files/f_8e8b9a/rename
DELETE /api/files/f_8e8b9a
~~~

Flow:

~~~text
Authenticate
    ↓
Look up file record by ID
    ↓
Authorize principal, tenant, ownership, file state
    ↓
Obtain server-owned storage key
    ↓
Perform download / metadata rename / delete
~~~

Never accept `?path=/srv/.../file` or raw filesystem paths from the client. Even a random ID **does not replace backend permission checks**.

Rename should only modify **display metadata** when the user is changing the display name; changing the physical key is unnecessary. Delete must handle data, versions, backups, and audit per policy.

## 25. Content-Disposition: the filename enters another parser

A download response can include:

~~~http
Content-Disposition: attachment; filename="report.pdf"
~~~

Do not concatenate raw user values into the header:

~~~js
// DO NOT: user filename enters HTTP header grammar.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + userFileName + '"'
);
~~~

Quotes, CR/LF, backslashes, Unicode, and header parameters can require dedicated serialization. Modern runtimes often reject raw CR/LF in headers, but **never use that as an excuse to skip a safe header builder**. For UTF-8, frameworks can use `filename*` appropriately.

Flask example illustrating permission checks:

~~~python
from flask import abort, send_file

def download_file(file_id: str, principal):
    record = repository.lookup(file_id)

    if not record or not permissions.can_download(principal, record):
        abort(404)

    # storage_path is server-generated and stored in a trusted record.
    return send_file(
        record.storage_path,
        as_attachment=True,
        download_name=record.display_name
    )
~~~

`repository` and `permissions` are business pseudocode. You still need READY status, content inspection, private cache policy, filesystem permissions, Content-Type headers, and display-name normalization. **Use the framework API to construct headers**; do not serialize this value manually.

## 26. HTML/DOM/URL use filename as data, not syntax

A filename containing quotes or markup-like characters must not be placed raw into HTML:

~~~js
// UNSAFE: display name can break out of HTML context.
list.innerHTML = "<li>" + displayName + "</li>";
~~~

Use DOM text APIs:

~~~js
const item = document.createElement("li");
item.textContent = displayName;
list.appendChild(item);
~~~

When building a download link, pass the server ID through a URL component encoder:

~~~js
const fileId = "f_8e8b9a"; // Schema-validated ID.
const href = new URL(
  "/api/files/" + encodeURIComponent(fileId) + "/download",
  "https://app.example"
);

link.href = href.toString();
link.textContent = displayName;
~~~

**URL encoding does not replace HTML output encoding or authorization.** Do not use the display name as an arbitrary URL path. For server-rendered HTML, use context-aware template autoescaping, literal attribute names, and dedicated URL policies.

## 27. Filename in CLI: shell injection differs from option injection

If the backend invokes a file-processing tool, the filename crosses a new boundary:

1. **Shell command injection:** raw filename is concatenated into shell command source.
2. **Argument/option injection:** a name starting with `-` is interpreted by the CLI program as an option even without a shell.

Unsafe:

~~~python
import os

# Wrong: client input becomes shell source.
os.system("tool " + user_filename)
~~~

Better approach:

~~~python
import subprocess

# storage_path is server-managed, not the user filename.
subprocess.run(
    ["tool", "--", str(storage_path)],
    shell=False,
    check=True,
    timeout=30,
)
~~~

`--` acts as an end-of-options marker **only for executables that support it**; not every CLI tool accepts it. Restrict executables/flags, use an argument array without a shell, enforce timeouts/quotas, and prefer **server-generated absolute storage paths**. Even when option injection is blocked, verify that the tool processes **file contents** under a low-privilege account.

**Implementation conclusion:** Generated storage identities, exclusive create, controlled roots, and record-based authorization eliminate many filename injection paths before per-character checks are even needed.

## 28. Filenames entering logs and CSV can also become injection

An uploaded filename value such as:

~~~text
originalName = "report.pdf"
~~~

gets written to logs, CSVs, notification emails, or audit records. This name **remains untrusted data** at every sink.

Unsafe examples:

~~~js
// DO NOT: raw name with newlines can forge log lines.
logger.info("upload succeeded: " + originalName);

// DO NOT: raw name with delimiters/formula prefixes affects CSV.
csvRows.push(fileId + "," + originalName);
~~~

Better approach:

~~~js
logger.info({
  event: "file.uploaded",
  fileId,
  ownerId,
  displayName
});
~~~

However, **structured logging does not automatically protect CSV spreadsheet exports**: when logs are exported to CSV, use a CSV writer for field boundaries and a **text-cell formula prevention** policy if staff open files in spreadsheets. Names starting with `=`, `+`, `-`, or `@` must be handled according to the importer.

For email/HTML notifications, use templates and context-appropriate output encoding; never insert filenames into HTML/JS source.

## 29. Archive entry names are another filename requiring checks

A ZIP/TAR can contain:

~~~text
docs/report.pdf
images/cover.png
../outside.txt
/absolute/path.txt
nested/../../other.txt
~~~

If an extractor takes the **archive entry name** and joins it directly onto the extraction root, an entry with dot segments or an absolute path can cause **archive path traversal**, commonly known as **Zip Slip**.

Never treat an archive as trusted just because of its `.zip` extension or because it came from a partner. Entry name contents remain controlled by whoever built the archive.

Principles:

- Cap entry count, total uncompressed size, compression ratio, and depth.
- Validate every entry name before extraction; never use raw paths as output destinations.
- If the business case only needs flat files, **reject entries containing slashes/backslashes**.
- If a directory tree is required, define dedicated path-segment, containment, and symlink policies.
- Reject symlink/hardlink/special file entries unless the feature requires them.
- Extract into a **dedicated, fresh, private staging root**; never share a directory writable by attackers.
- After extraction, inspect file types/content and ownership before publishing.

Archive libraries may have default traversal mitigations, but **do not treat them as a complete security contract** for links, collisions, and resource exhaustion.

## 30. Python: extracting a flat ZIP with server-generated physical names

The following example intentionally supports only a **flat ZIP**: each entry must be a single filename with no subdirectories. This business choice simplifies the path boundary.

~~~python
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile
import stat

MAX_ENTRY_BYTES = 4 * 1024 * 1024
MAX_TOTAL_BYTES = 20 * 1024 * 1024
MAX_ENTRIES = 20

def extract_flat_zip(archive_bytes: bytes, private_staging: Path):
    # private_staging: fresh, private, server-managed root.
    # Check archive_bytes size at the HTTP layer before calling this.
    saved = []
    total = 0

    with ZipFile(BytesIO(archive_bytes)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Too many entries")

        for info in entries:
            if info.is_dir():
                continue

            original = info.filename
            mode = info.external_attr >> 16

            # Apply real policy per OS and business needs.
            if (not original or original in (".", "..") or
                "/" in original or "\\" in original or
                any(ord(c) < 32 for c in original) or
                stat.S_ISLNK(mode)):
                raise ValueError("Invalid archive entry")

            if info.file_size > MAX_ENTRY_BYTES:
                raise ValueError("Entry too large")

            storage_id = uuid4().hex
            destination = private_staging / (storage_id + ".bin")
            written = 0

            with archive.open(info) as source:
                with destination.open("xb") as output:
                    while True:
                        chunk = source.read(64 * 1024)
                        if not chunk:
                            break
                        written += len(chunk)
                        total += len(chunk)
                        if (written > MAX_ENTRY_BYTES or
                            total > MAX_TOTAL_BYTES):
                            raise ValueError("Extraction quota exceeded")
                        output.write(chunk)

            saved.append((storage_id, original, written))

    return saved
~~~

**Practical limitations:** This example omits full staging cleanup on error, ZIP parser hardening, compressed-size/ratio policies, scanning, file type validation, display-name duplicate/collision policies, and nested directories. Production implementations must add these steps. The key point is that the **entry name becomes metadata only**, while physical output names are independently server-generated and written into private staging.

If preserving a ZIP directory tree is required, a more complex design is needed for directory descriptors, symlink policies, path traversal, and quotas.

## 31. Object storage keys also require namespaces and permissions

With object storage, a key might look like:

~~~text
tenant-7/uploads/9af2/blob.pdf
~~~

The `/` character in an object key is usually just part of the name for prefix presentation, **not necessarily a filesystem path**. However:

- If clients can choose keys, they could overwrite other objects if permissions/SDKs allow it.
- A tool syncing keys down to disk may interpret separators and dot segments.
- A download URL or archive generator may pass the key through another parser.
- Cross-tenant auth bugs can cause access to the wrong record/object.

Keep these rules:

1. The backend generates keys under the owner/tenant namespace.
2. Never let users choose arbitrary keys.
3. The server validates upload/download/delete by record and action.
4. Signed URLs bind key, method, expiration, and content constraints where supported.
5. Never treat high-entropy object keys as a substitute for authorization.
6. Sync/restore tools must independently verify path containment.

## 32. File upload from a remote URL or filename in an HTTP response

An "import file from URL" feature might receive:

~~~text
sourceUrl = https://partner.example/files/export
suggestedFilename = "report.pdf"
~~~

The suggested name may come from the URL path, an external server's `Content-Disposition`, or a metadata API. **Never trust it just because another server provided it.**

Separate defense layers:

- **Network fetch:** validate scheme/host/IP, redirects, and SSRF policy.
- **Response:** limit bytes, media type, timeout, and download quota.
- **Filename:** metadata only after validation.
- **Storage:** server-generated key in a private directory/bucket.
- **Display/download:** serialize according to HTML/header context.
- **Authorization:** which user is allowed to import and access which file?

If the backend simply does `filename = url.pathname.split("/").pop()`, that proves neither that the file is safe, that its type is valid, nor that the user is authorized to store or retrieve it.

## 33. File rename and move are high-privilege operations

An API like:

~~~http
PATCH /api/files/f_123
Content-Type: application/json

{"displayName":"Báo cáo mới.pdf"}
~~~

should update **display metadata**, not mutate the physical storage path from raw input.

If changing the physical path is needed for technical reasons:

- The server must choose the destination namespace itself.
- Check file ID, owner, tenant, and version.
- Disallow overwrite by default.
- Use atomic rename/replace per OS semantics when needed after evaluating races.
- Keep metadata and bytes consistent on failure.
- Never accept arbitrary `newPath` or `destinationDirectory` from the client.

For user-managed copy/move across folders in the product, directories should be **resource IDs with ACLs**, not string filesystem paths.

## 34. Filenames in image, PDF, and document processing tools

When using an image transformer, PDF renderer, or antivirus/scanner, many programs take a filename as an argument. Possible bugs include:

- Names starting with `-` interpreted as CLI options.
- Names containing shell metacharacters parsed if the code uses a shell.
- Malicious file contents exploiting decoder/parser bugs.
- The tool writing output to a user-chosen name.
- Races between upload, scan, and publish.
- Workers running with overly broad filesystem/network permissions.

Design:

~~~text
File ID → trusted metadata → trusted private storage path
   ↓
Fixed executable + fixed argv + safe option boundary
   ↓
Worker container/sandbox per threat model
   ↓
Output ID/path also server-generated
   ↓
Validate result + update state
~~~

Invoking a tool via an argv array with `shell=False` reduces shell injection; **argument/option validation** and content parser isolation are still necessary. Never pass raw filenames to tools running under high-privilege accounts.

## 35. Script-like or formula-like filenames are not a sole reason to block

Names such as:

~~~text
=1+2.txt
report; draft.pdf
my file (final).pdf
--help.txt
~~~

are not inherently dangerous everywhere:

- As a DB string, they are just data.
- In UI `textContent`, they remain text.
- In a CSV opened by a spreadsheet, a name starting with `=` can become a formula.
- In CLI positional argv, a name starting with `--` can be treated as an option if the tool lacks a boundary.
- In a shell command string, certain punctuation can become syntax.
- In a server-generated filesystem path, the display name might **never appear at all**.

**Evaluate per sink**, rather than using a regex that "bans all strange characters" as a substitute for boundary design. When business requirements allow rich Unicode or punctuation in names, keep them in metadata and use context-appropriate typed/serialized output.

## 36. Unit testing: display-name policy

With Node.js `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("accepts valid display name", () => {
  assert.equal(
    validateDisplayName("Báo cáo quý 4.pdf"),
    "Báo cáo quý 4.pdf"
  );
});

test("rejects separators, controls, and dot segments", () => {
  const invalid = [
    "../private.txt",
    "dir/report.pdf",
    "dir\\report.pdf",
    "a\nb.txt",
    "a\rb.txt",
    "a\tb.txt",
    ".",
    "..",
    "  report.pdf",
    "report.pdf  ",
    "\u202Ereport.pdf"
  ];

  for (const name of invalid) {
    assert.throws(() => validateDisplayName(name));
  }
});

test("rejects wrong types and overly long names", () => {
  for (const value of [null, 42, {}, []]) {
    assert.throws(() => validateDisplayName(value));
  }

  assert.throws(() => validateDisplayName("a".repeat(500)));
});
~~~

This unit test checks an **illustrative policy**; it does not prove every filename is safe on every OS or that storage/write is safe. Testing Windows reserved names requires an additional policy/validator if cross-OS compatibility is required.

## 37. Filesystem integration test: overwrite and owner isolation

Inside a temporary private test root created by the test harness:

1. Upload two files with the same display name from two different users.
2. Verify different storage keys and that bytes are not overwritten.
3. Verify no file is created under the raw original filename.
4. Reject inputs with path separators and empty/control-character names.
5. Verify request retries do not overwrite unless a replace workflow exists.
6. Test generated-ID collisions with a deterministic stub; exclusive create must fail safely.
7. Verify OS-supported file permissions.
8. Check owner metadata and storage records, not just file byte existence.
9. Test partial uploads, quotas, scan failures, and cleanup.
10. Where the OS permits, test symlinks and directory mutations in an isolated environment.

**Never use system roots or sensitive files as "exploitation targets."** Use authorized sandbox/test fixtures and never open files outside the test directory.

## 38. HTTP integration test: upload, download, and headers

Cases to test:

- Uploads with normal names, Unicode, quotes, commas, and angle brackets.
- Uploads with slashes/backslashes, CR/LF, NUL, and overly long names.
- Files outside the allowed MIME/extension policy are rejected.
- After upload, the file is stored under a generated storage ID.
- Download succeeds only when the principal has permission.
- Another tenant cannot guess IDs and download files.
- `Content-Disposition` is properly serialized by the framework, with no filename-injected headers.
- Download URLs use IDs, not raw display names.
- `Content-Type`, `nosniff`, and cache/private policies are appropriate.
- Click/open in browser: display name renders as text, creating no DOM markup.
- Renaming display metadata leaves storage key and owner unchanged.
- Delete enforces ACLs properly and rejects arbitrary paths.

A test returning 200 is not enough; verify **header bytes/semantics, resource records, filesystem state, and authorization**.

## 39. Filename injection test matrix

| Category | Input/scenario | Expectation |
| --- | --- | --- |
| Path traversal | `../private.txt` | Does not affect storage path |
| Windows separators | `..\\private.txt` | Not interpreted as a directory |
| Absolute path | `/tmp/x.txt` or `C:\\Temp\\x` | Does not become the output target |
| UNC | `\\\\server\\share\\x` | Does not access network paths |
| URL encoding | `%2e%2e%2f` | No bypass after decoding |
| Double decoding | `%252e%252e%252f` | Does not change resource target |
| Separators | `/`, `\\` in name | Rejected by filename schema |
| Control characters | NUL, CR, LF, TAB | Rejected / serialized properly |
| Windows device names | `CON`, `NUL`, `COM1` | Handled per platform policy |
| Unicode | NFC/NFD, zero-width, bidi | Does not alter identity or mislead display |
| Case collision | `Report.pdf` / `report.pdf` | No overwrite |
| Duplicate names | Two users upload `report.pdf` | Distinct storage IDs, owner isolation |
| Double extension | `report.pdf.exe` | Content/extension policy checks properly |
| MIME spoof | `.pdf` with non-PDF bytes | Do not trust client name/Content-Type |
| Symlink | Entry linking outside root | Do not follow links outside policy |
| TOCTOU | Directory/file swapped between check/use | No operation on wrong object |
| ZIP entry | `../outside.txt` | No write outside extraction root |
| ZIP bomb | Abnormal entry count/size/ratio | Bounded by resource limits |
| Shell | Filename containing shell syntax | Never becomes command source |
| CLI option | Name starting with `--` | Not treated as an option |
| HTTP header | Quotes/Unicode/CRLF in name | Safe `Content-Disposition` |
| HTML | Markup-like name | Rendered as text only |
| CSV | Name starting with `=1+2` | Does not become a spreadsheet formula |
| Tenant A/B | A reads/deletes B's file | Denied by backend |
| Cleanup | Upload/scan fails | No orphaned temp files left behind |
| Download | Rename leaves ID unchanged | Retrieves exact bytes/owner |

## 40. Common anti-patterns

| Anti-pattern | Why it is insufficient/unsafe |
| --- | --- |
| `uploadRoot + "/" + originalName` | Client influences write location |
| `path.join(root, userFilename)` | Join does not check containment/permissions |
| `basename(input)` then write | Basename does not handle collisions, encoding, permissions |
| `candidate.startsWith(root)` | Confuses sibling directories sharing a prefix |
| Only stripping `../` | Misses backslashes, decoding, and symlinks |
| Check `is_symlink()` then write | Race window between check and use |
| Default `writeFile` | Can overwrite on duplicate names |
| Trusting `.pdf` extension | Fails to inspect bytes/media type |
| Trusting browser Content-Type | Client can declare anything |
| Changing storage path on rename | Introduces unnecessary race/permission risks |
| Download via raw path query | Client chooses filesystem target |
| Header `filename="` + name | Unserialized header context |
| `innerHTML` + filename | XSS/HTML injection |
| `os.system("tool " + filename)` | Shell injection |
| Safe argv but user name starts with `-` | Possible option injection |
| Extracting ZIP using raw entry paths | Archive traversal/Zip Slip |
| Only testing happy path on Linux | Misses Windows/Unicode/proxy/browser issues |
| Trusting storage ID alone | Must still verify owner/tenant/action |

## 41. Self-analysis scenarios

**A — Upload with parent path.** Client sends `../private.txt` as original filename.

*Analysis:* Do not use it for the storage path. Use a server-generated key and reject separators/dot segments in display metadata if policy requires.

**B — Two files with the same name.** Two accounts upload `report.pdf`.

*Analysis:* This is a collision that can cause overwrites or owner confusion. Storage IDs and exclusive creation must be independent of display name.

**C — Using basename only.** Application calls `path.basename` and allows overwrites.

*Analysis:* Basename does not check permissions, uniqueness, reserved names, or symlinks; it is insufficient.

**D — Declared MIME is PDF, bytes differ.** Server trusts `.pdf` extension.

*Analysis:* Filename does not prove content type. Inspect bytes/content + allowlist and control rendering.

**E — Symlink under upload root.** Path is lexically inside root.

*Analysis:* The filesystem can follow the symlink outside. Use a private root and OS-level containment primitives as needed.

**F — Archive containing `../outside.txt`.** Worker extracts every entry path.

*Analysis:* Zip Slip. Use private staging, validate entry paths, or store each entry under a generated storage name.

**G — Filename starts with `--help`.** Backend invokes CLI without a shell.

*Analysis:* Potential option injection. Use end-of-options where supported, fixed argv, absolute storage paths, and executable-specific policies.

**H — Filename contains HTML.** UI renders via `innerHTML`.

*Analysis:* HTML injection at the display sink. Use `textContent`/autoescaping.

**I — Filename contains CR/LF.** Backend concatenates it into the download header.

*Analysis:* Header injection risk depending on runtime. Validate metadata and use a `Content-Disposition` builder.

**J — Rename accepts a full path.** Client asks to move the file to another tenant's directory.

*Analysis:* Rename requires a resource ID and permissions; never accept arbitrary filesystem paths.

**K — CSV log export has name `=1+2.txt`.** Staff open it in a spreadsheet.

*Analysis:* Downstream spreadsheet formula risk. CSV quoting and text-cell policy are two distinct controls.

**L — Object storage file synced down to Windows.** Key contains slashes, reserved names, or dot segments.

*Analysis:* Object keys are not automatically paths; sync tools need mapping, generated IDs, and policies when creating filesystem paths.

## 42. Design and code review checklist

- [ ] Identified all filename sources: multipart, JSON, DB, partner, ZIP/TAR, remote responses, AI.
- [ ] Original filename is **metadata** only, never chooses physical storage path.
- [ ] Storage ID/key is server-generated with sufficient uniqueness.
- [ ] Display name validated by schema: type, length, UTF-8 bytes, separators, control chars, Unicode policy.
- [ ] Windows reserved names, colons/ADS, UNC, and trailing dots/spaces considered if multi-OS support is needed.
- [ ] Case folding, Unicode normalization, bidi/zero-width, and confusable names considered.
- [ ] Not relying on `basename`, regex stripping `../`, or string prefix to prove safety.
- [ ] No further decode/normalize after validation without re-checking semantics.
- [ ] Actual MIME/content type evaluated against allowlist; do not trust client extension/Content-Type.
- [ ] Files written to private non-executable storage/quarantine per policy.
- [ ] Trusted directories and path components prevent attackers from swapping symlinks.
- [ ] Exclusive file creation; no silent overwrite on duplicate names or retries.
- [ ] Analyzed symlinks/hardlinks/TOCTOU on write paths and replace/rename flows.
- [ ] For archive extraction, validated every entry path, link, depth, size, count, and zip bombs.
- [ ] Object storage keys/presigned URLs enforce owner/tenant namespaces and permissions.
- [ ] Download/rename/delete rely on file ID + backend authorization.
- [ ] Avoided raw filenames in shell commands; executables/argv/flags controlled.
- [ ] Where CLI supports it, `--` placed before positional filename; limitations understood.
- [ ] Download filename passes through framework header serializer; no manual `Content-Disposition` concatenation.
- [ ] HTML/DOM displays filename as text, never `innerHTML`.
- [ ] Logs are structured and CSV exports enforce field quoting/formula policies per sink.
- [ ] `Content-Disposition`, `Content-Type`, cache/privacy headers, and download flow tested.
- [ ] Byte limits, quotas, timeouts, file counts, and cleanup/rollback implemented.
- [ ] Unit tests cover filename schema and integration tests cover filesystem/proxy/browser.
- [ ] Tests cover cross-tenant permissions, duplicate names, symlinks, archives, and error states.
- [ ] Regression tests run whenever OS, storage backend, archive/library, or download framework changes.

## 43. Key takeaways

- **Filename injection** occurs when an **untrusted filename is interpreted as syntax or operation permission**, rather than just metadata: path traversal, file overwrite, CLI options, headers, HTML, logs, or CSV.
- **Separating display name from storage identity** is the foundational control. The server generates the storage key/ID; the backend authorizes by resource record, principal, and tenant.
- **Validation is only one layer**: separator/Unicode/extension checks do not replace filesystem permissions, no-follow policies, exclusive creation, or authorization.
- **Symlinks and TOCTOU** demonstrate that string-based path containment or check-then-open is insufficient when directory entries are attacker-controlled.
- **A single filename crosses multiple parsers**: filesystem, archive, shell, HTTP header, HTML, URL, CSV. Each sink requires the appropriate API and encoding.
- **MIME/content validation and resource limits** are independent of name checks; a file with a benign extension can still carry dangerous content.
- Effective defense combines **server-generated names + private storage + safe file APIs + strict ownership + contextual output handling + end-to-end testing**.
