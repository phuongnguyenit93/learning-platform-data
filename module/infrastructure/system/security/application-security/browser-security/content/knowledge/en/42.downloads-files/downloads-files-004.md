# Filename handling: safely processing filenames on upload and download

## 1. What is filename handling?

**Filename handling** is the process of accepting, validating, storing, displaying, and sending filenames when an application allows users to upload or download documents. Filenames are typically supplied by users, browsers, operating systems, or external systems. Therefore, applications must treat filenames as untrusted data.

A filename can contain path traversal, control characters, separators from other operating systems, deceptive Unicode, spoofed extensions, or strings crafted to break HTTP headers. If a filename is used directly as a file storage path, the application may overwrite files outside the upload directory. If a filename is placed into a header without proper encoding, the application may suffer header injection. If only extensions are trusted, executables can be disguised as images or documents.

Examples of filenames that must be checked:

```text
report.pdf
../../config/secrets.txt
..\..\Windows\win.ini
invoice.pdf.exe
CON.txt
report
X-Injected: yes.pdf
résumé-2026.pdf
```

A filename that is valid for display is not necessarily valid as a storage path. Conversely, a file can be stored under a safe random ID while keeping a sanitized original name for display or download.

**Principle:** separate display names, storage names, and physical paths. Never use client-supplied filenames as storage paths or access permission identifiers. Validate file content independently of the extension, and construct storage paths from server-generated IDs.

This article belongs to the **Downloads and files** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. Its content connects filename handling with upload/download, path traversal, canonicalization, Unicode, HTTP `Content-Disposition`, MIME validation, archive extraction, and browser/server security boundaries.

After this lesson, you can:

- Distinguish original filenames, display filenames, storage keys, and physical paths.
- Recognize path traversal on POSIX and Windows.
- Understand canonicalization, URL decoding, and why multi-pass decoding is dangerous.
- Handle Unicode normalization, control characters, bidi controls, and Windows reserved names.
- Validate extensions, MIME types, and file signatures across multiple layers.
- Store files using random IDs, avoid overwrites, and control collisions.
- Build safe `Content-Disposition` headers with UTF-8 filenames.
- Configure download responses with appropriate `Content-Type` and security headers.
- Prevent ZIP Slip and filename flaws during archive extraction.
- Check filenames in the browser without trusting client-sent paths.
- Practice filename checking with a local Node.js lab.

## 2. Separating display names, storage keys, and physical paths

A secure design distinguishes three values:

| Value | Purpose | Example |
|---|---|---|
| Original filename | Value received from client or archive metadata | ../../report.pdf |
| Display filename | Normalized and sanitized name for display/download | report.pdf |
| Storage key | Server-generated internal ID | Random UUID |

The physical path is constructed from the storage root and storage key:

```text
Storage root:  /srv/app/private-uploads
Storage key:   8b5f2c4a-7a01-4f23-9c30-1d7f...
Physical path: /srv/app/private-uploads/8b5f2c4a-7a01-4f23-9c30-1d7f...
Display name:  báo-cáo-quý-3.pdf
```

The filename is only metadata describing the file. The storage key is the internal identifier used to locate file content, and access must still go through application authorization.

### 2.1. Original filename is not a path

Browsers normally do not expose real local machine paths through file inputs. `File.name` is only a filename; browsers typically strip path portions before exposing it to the page.

Even so, the server must still not trust the filename value from multipart requests. Clients can craft HTTP requests and send arbitrary filenames. Files uploaded from scripts, mobile apps, or HTTP tools also do not necessarily follow browser file picker behavior.

### 2.2. Display filename is not a storage key

Two users can upload files with the same name `report.pdf`. That does not mean the second file should overwrite the first. Storage keys must be unique or managed within controlled namespaces.

Never use filenames to decide read permissions. A user who guesses `salary.pdf` or `report.pdf` must not be allowed to download the file without permissions on the corresponding file record.

### 2.3. Physical path is a server detail

Storage paths must be built by the server from a fixed root directory and a verified ID. Never directly concatenate `uploadRoot + filename` or `path.join(uploadRoot, clientFilename)` and assume it is safe.

Ideally, uploaded content resides outside the web root and cannot be accessed directly by browsers guessing URLs. The server provides a download handler with authorization and appropriate response headers.

## 3. Filename sources and trust boundaries

Filenames can originate from multiple sources:

- Multipart uploads: the `filename` parameter in `Content-Disposition`.
- Browser File API: `File.name`.
- API clients or mobile apps: JSON fields or multipart metadata.
- Archives: entry names inside ZIP/TAR files.
- Cloud storage: user-set object keys or metadata.
- Imports from other systems: filenames in databases or message queues.
- Download responses: filenames sent by the server in `Content-Disposition`.

Each source has its own encoding and rules. Do not assume a filename is already normalized simply because it came from a browser or multipart library.

### 3.1. Multipart filenames

An upload request may contain:

```http
Content-Disposition: form-data; name="file"; filename="../../private/report.pdf"
Content-Type: application/pdf
```

The `filename` value is sent by the client. It does not prove the file is actually a PDF and must not be used as a path. Multipart parsers may handle quoted strings, encodings, or separators differently; use a maintained parser library rather than parsing multipart manually with strings.

### 3.2. Browser File API

Example:

```js
const input = document.querySelector('input[type="file"]');

input.addEventListener("change", () => {
  const file = input.files?.[0];
  if (!file) return;

  console.log({
    name: file.name,
    size: file.size,
    type: file.type
  });
});
```

`file.name`, `file.size`, and `file.type` are all client-supplied metadata. `file.type` can be empty or inaccurate. The server must re-verify filename, size, and content.

### 3.3. Archive entries

Entry names in ZIP/TAR files can contain relative paths, absolute paths, separators from other platforms, or `..` components. During extraction, every entry is untrusted input just like an uploaded filename.

Do not trust that an archive created by a popular application is safe. Archives can be hand-crafted by an attacker or modified after creation.

## 4. Path traversal and canonicalization

### 4.1. What is path traversal?

Path traversal occurs when user-controlled data causes a path to escape the directory the application intended to use. The `..` component means moving up to the parent directory in many filesystems.

Dangerous example:

```js
const destination = path.join(uploadRoot, clientFilename);
await fs.writeFile(destination, fileBuffer);
```

If `filename` is `../../config/app.env`, the resulting path may fall outside the upload root. Depending on process privileges, this flaw can overwrite configuration files, source code, or other data.

### 4.2. Path forms to recognize

| Form | Example | Risk |
|---|---|---|
| POSIX traversal | ../../etc/passwd | Ascends to parent directories |
| Windows separator | ..\..\Windows\win.ini | Backslash is a separator on Windows |
| Absolute path | /var/app/config.yml | Ignores root directory when resolving |
| Drive path | C:\data\secret.txt | Specifies a drive |
| UNC path | \\server\share\file.txt | References a network share |
| Mixed separator | ..\../secret.txt | Bypasses filters checking only one separator |
| Encoded traversal | %2e%2e%2fsecret | URL-encoded form |
| Double encoded | %252e%252e%252fsecret | Can become traversal if decoded multiple times |

A filter checking only for the string `../` will miss backslashes, absolute paths, mixed separators, or encoded forms.

### 4.3. Canonicalization and containment checks

Canonicalization is the process of bringing a path into a canonical form for comparison. When truly needing to process paths, verify that the resolved path still stays inside the storage root.

Containment check example in Node.js:

```js
import path from "node:path";

function isInsideRoot(root, candidate) {
  const relative = path.relative(root, candidate);

  return (
    relative === "" ||
    (
      relative !== ".." &&
      !relative.startsWith(".." + path.sep) &&
      !path.isAbsolute(relative)
    )
  );
}

const root = path.resolve("/srv/app/uploads");
const candidate = path.resolve(root, "generated-file-id");

if (!isInsideRoot(root, candidate)) {
  throw new Error("Path is outside the storage root");
}
```

This is an additional check layer. For typical uploads, use a server-generated ID as the filename and never include the original filename in path resolution. If symlinks or attacker-controlled directories exist, string-based path checks alone are insufficient to stop all race conditions.

### 4.4. Do not rely solely on basename

A common approach is calling `path.basename(clientFilename)`. `basename` can help extract the final component under current platform rules, but it is not a complete solution:

- A server running POSIX may not treat backslashes as separators like Windows does.
- Filenames can contain control characters or deceptive Unicode.
- Windows reserved names and alternate data streams still need handling.
- Filenames can still cause header injection or misleading display.
- It does not validate file type or access permissions.

Use appropriate parsers/path libraries, reject path-like input at the ingestion boundary, and store files under independent storage keys.

### 4.5. Decode exactly once

If a protocol requires percent-decoding, perform it at the exact boundary with a standard parser and validate the decoded value. Never decode repeatedly across multiple layers.

For example, `%252e%252e%252f` after one decode becomes `%2e%2e%2f`; after a second pass it becomes `../`. If a gateway decodes once and the application decodes again, the two layers can interpret the same input differently.

Rules:

1. Identify which parser is responsible for decoding.
2. Decode exactly once per protocol.
3. Validate the decoded form.
4. Do not forward a still-encoded value to another layer to be decoded again.
5. Do not manually decode multipart filenames if the parser library already handled encoding.

## 5. Operating system differences

Filenames are interpreted under filesystem rules. A string that is valid on Linux may be invalid or carry special meaning on Windows.

### 5.1. Windows reserved names

Windows has reserved device names, for example:

```text
CON
PRN
AUX
NUL
COM1 ... COM9
LPT1 ... LPT9
```

These names can still be considered reserved when they have an extension, such as `CON.txt`. Applications generating files for download by Windows users should handle these names.

### 5.2. Symbols and special characters

Windows disallows certain characters in filenames, including:

```text
< > : " / \ | ? *
```

The colon also carries special meaning in contexts like alternate data streams. Never let clients determine path names on Windows.

### 5.3. Trailing dots and spaces

Some Windows APIs/filesystems normalize or strip trailing dots and spaces from names. Two strings that an application assumes are different can point to the same actual name.

Normalize before checking collisions, and do not rely on simple string comparisons to guarantee unique names across all platforms.

### 5.4. Case sensitivity

Some filesystems are case-sensitive while others are not. `Report.pdf` and `report.pdf` may be two different files on one system but collide on another.

Random storage keys avoid depending on the case sensitivity of display filenames. If collision checks are required for display names, use rules compatible with the actual storage backend.

## 6. Unicode and confusing characters

### 6.1. Unicode normalization

A visible character can be represented by multiple code point sequences. For example, an accented letter can be a single precomposed code point or a base letter combined with a diacritic mark.

Unicode normalization such as NFC brings equivalent strings into a common canonical form:

```js
const normalized = filename.normalize("NFC");
```

NFC is useful for reducing cases where names look identical but differ in bytes. However, normalization does not remove all dangerous characters and does not produce unique names.

### 6.2. Consider NFKC carefully

NFKC can convert compatibility characters into compatible canonical forms. It can be helpful for certain identifiers, but it may alter spellings users expect.

Do not blindly apply NFKC to every filename. Define a clear policy, preserve original metadata if needed for auditing, and use independent storage keys.

### 6.3. Homoglyphs and confusable characters

Some characters from different scripts look nearly identical. For example, Latin `a` and certain Cyrillic characters can be hard to distinguish at a glance.

This can be abused to craft fake official document names or filenames whose extensions look like `.pdf`. Never rely on human eyes as the sole check; display verified file types, download sources, and warnings when needed.

### 6.4. Bidirectional controls

Text-direction control characters can cause displayed order to differ from actual character order. A filename can appear to end with `.pdf` while the actual extension is another type.

Pay special attention to bidi control ranges such as:

```text
U+202A ... U+202E
U+2066 ... U+2069
```

Reject or strip these characters in filenames used for UI/downloads. If complex bidirectional languages must be supported, design the UI to clearly display verified names and actual extensions.

### 6.5. Control characters and null bytes

Reject or strip control characters such as CR, LF, NUL, and DEL before using filenames in logs, headers, or UI. Do not rely on legacy library behavior that truncates strings at null bytes.

Never put raw filenames into log lines or HTTP headers. Use structured logging and proper escaping.

## 7. Rules for generating display filenames

A display filename is a sanitized value for display or download suggestion. Policies should be explicit, consistent, and length-limited.

A typical workflow:

1. Verify input is a valid string.
2. Apply the chosen Unicode normalization, typically NFC.
3. Reject path separators `/` and `\`.
4. Reject disallowed control characters and bidi controls.
5. Replace characters invalid on target platforms with underscores, or reject them.
6. Strip dangerous leading/trailing dots/spaces per policy.
7. Handle reserved device names.
8. Limit code point count and UTF-8 byte length.
9. Validate extension against an allowlist.
10. Escape/encode properly when rendering HTML or placing into `Content-Disposition`.

### 7.1. Sanitization is not content validation

The name `invoice.pdf` only says the sender wants to call the file that. It does not prove the content is PDF.

The name `photo.jpg` does not guarantee the bytes are a JPEG image. The file could be HTML, an executable, a script, or a polyglot named differently.

Separate the steps:

- Sanitize the display filename.
- Validate the extension against policy.
- Detect MIME/content type from content.
- Parse the file using an appropriate library.
- Scan for malware or apply extra processing per threat model.
- Store under a server-generated storage key.

### 7.2. Do not try to preserve every character at all costs

If a filename contains characters unsupported on target platforms, replace or reject them per policy. The goal is to produce a clear name that causes no errors and carries no unintended path/header meaning.

There is no need to sanitize filenames using a single regex intended for all OSes. Display and storage rules should be independent of the filesystem.

## 8. Extensions, MIME types, and file content

### 8.1. Extensions are a weak signal

The extension is the part after the last dot, but it can be spoofed:

```text
invoice.pdf.exe
photo.jpg.html
report.pdf.
archive.tar.gz
.env
```

If you only check whether the string contains `.pdf`, `invoice.pdf.exe` can slip past a flawed filter. Extract the final extension according to defined rules and compare it against an allowlist.

### 8.2. Client-sent MIME types are untrusted

Multipart requests can send:

```http
Content-Disposition: form-data; name="file"; filename="photo.jpg"
Content-Type: image/jpeg
```

Clients can declare their own `Content-Type`. Browsers may also send generic types like `application/octet-stream` or empty values.

Never rely solely on `file.type` in the browser or multipart `Content-Type` to decide whether a file is safe.

### 8.3. File signatures and content inspection

Some file types have magic bytes or characteristic format structures. The server can use content-based file identification libraries to check against allowed types.

Example multi-layer inspection:

| Layer | Example | Role |
|---|---|---|
| Filename extension | .pdf, .png | Restricts types the product accepts |
| Declared MIME | application/pdf | Client signal, reference only |
| Detected MIME | Type inferred from bytes | Checked against allowlist |
| Parser validation | Parse PDF/image/document | Validates format structure |
| Malware scan/CDR | Antivirus, content disarm and reconstruction | Reduces risk per file type and threat model |

Magic bytes do not prove a file is completely safe. A file can have a valid header while containing a parser exploit or active content. Keep parsers updated, enforce resource limits, and sandbox when handling high-risk files.

### 8.4. Double extensions and active content files

For example, `invoice.pdf.exe` can deceive users when the UI hides the final extension. An HTML or SVG file can also contain active content when opened inline by a browser.

Countermeasures:

- Display the final extension and verified content type.
- Disallow uploading active content formats unless needed.
- Never serve untrusted files on the same origin as sensitive applications.
- Prefer attachment downloads for content meant to be saved.
- Use sandboxes or isolated origins if preview is needed.
- Do not trust uploader-declared `Content-Type`.

### 8.5. Size and parser limits

Files can cause excessive CPU, RAM, or disk consumption even with valid extensions/MIME types. Limit:

- Request size and individual file size.
- Number of files in one request.
- Number of entries in an archive.
- Decompressed size.
- Directory depth.
- Parse/scan time.
- CPU/memory resources of file-processing workers.

## 9. Secure storage for uploads

### 9.1. Generating random storage keys

Example:

```js
import { randomUUID } from "node:crypto";

const storageKey = randomUUID();
```

The storage key contains no filename, user input, or path. The database can store metadata:

| Field | Example |
|---|---|
| file_id | Server-generated UUID |
| owner_id | Authenticated user ID |
| storage_key | UUID or internal object key |
| display_name | báo-cáo-quý-3.pdf |
| detected_mime | application/pdf |
| size_bytes | 245760 |
| sha256 | Content hash for integrity checks |
| created_at | Timestamp |

Access permissions are checked via `file_id` and owner/ACL in the database. Do not treat an unguessable UUID as a substitute for authorization.

### 9.2. Storing outside the web root

Place uploaded files in private storage or a non-public-by-default bucket. On download, the backend:

1. Authenticates the user.
2. Checks permissions on the file record.
3. Looks up the storage key in the database.
4. Opens the object/file using the controlled key.
5. Builds `Content-Disposition` from the sanitized display filename.
6. Returns the verified `Content-Type` and appropriate security headers.

Never concatenate request parameters directly into filesystem paths.

### 9.3. Avoiding overwrites and race conditions

Use unique storage keys and non-overwriting creation operations. On filesystems, create files using appropriate exclusive-create flags in directories writable only by trusted processes.

If two concurrent requests upload the same display filename, they must still receive separate storage keys. If the product needs file replacement, implement it via an authorized operation with explicit versioning.

### 9.4. Symlinks and untrusted directories

If an attacker can create symlinks inside the storage root, string-based path containment checks may fail to prevent writing through a symlink to another location. Keep storage directories locked against arbitrary user file creation, use safe filesystem APIs, exclusive creation, and platform-level symlink controls.

Never run upload processing under an account with broad filesystem write permissions. Separate the upload processor's privileges from application configuration and source code.

## 10. Content-Disposition on download

### 10.1. Header controlling how browsers handle responses

HTTP `Content-Disposition` can instruct the browser to display inline or download the file:

```http
Content-Disposition: attachment; filename="report.pdf"
```

`attachment` typically asks the browser to download the file. `inline` allows the browser to render content if it supports the file type.

For untrusted files, `attachment` is usually a better choice than direct preview. However, this header does not replace MIME validation or authorization.

### 10.2. UTF-8 filenames

To support accented and Unicode filenames, `Content-Disposition` can send both an ASCII fallback `filename` and `filename*` per RFC 5987/6266:

```http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
```

Modern browsers generally prioritize `filename*` when supported. The fallback `filename` maintains compatibility with older clients.

Never concatenate raw filenames into headers. CR/LF or quotes can corrupt header syntax or cause header injection if the framework does not reject them.

### 10.3. Building headers with libraries

Prefer maintained, RFC-compliant `Content-Disposition` libraries rather than writing a custom encoder. If you must build one yourself:

- Reject CR, LF, and control characters.
- Sanitize the display filename first.
- Escape quotes and backslashes in the fallback.
- Percent-encode UTF-8 for `filename*` per specification.
- Limit length.
- Never use raw paths or storage keys as the display filename.

### 10.4. Never use URL queries as filename paths

Download endpoints should accept a file ID:

```text
GET /files/8b5f2c4a-7a01-4f23-9c30-1d7f
```

The backend looks up metadata and the storage key after checking permissions. Never take a query path or use a query filename to determine which physical file to read.

## 11. Security headers for downloads

A download response usually needs headers matching the content type and threat model:

```http
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Meaning:

- `Content-Type`: server-verified content type.
- `Content-Disposition: attachment`: instructs the browser to download the file.
- `X-Content-Type-Options: nosniff`: asks the browser not to sniff MIME types under applicable sniffing rules.
- `Cache-Control: private, no-store`: restricts caching private responses per appropriate policy.

Do not use a single fixed `Content-Type` for all files. Never return `text/html` just because the client sent that MIME type. For untrusted files needing previews, consider isolated origins, sandboxing, and strict CSP.

### 11.1. Isolated origin for user uploads

If the application lets users upload HTML/SVG content or files capable of active content, serve them from a separate origin lacking the application's login cookies. This reduces the chance of uploaded content interacting with the main application's session and DOM.

Do not use a subdomain with a broad cookie `Domain` if the goal is credential separation. Design host-only cookies, do not share credentials to the upload origin, and explicitly control CORS.

### 11.2. Caching and private data

Private files should not be publicly cached by CDNs/shared proxies. Use policies aligned with authorization and cache keys. `no-store` is useful for sensitive responses, though it does not replace access control and file deletion.

## 12. Browser download APIs

### 12.1. File input

```html
<input type="file" id="upload" accept=".pdf,.png,.jpg">
```

The `accept` attribute is only a hint for the file picker, not security validation. Users or scripts can still submit other file types. The server must still validate.

### 12.2. File.name

Browsers expose the filename via `File.name`, but do not provide the full local machine path to the page. Do not rely on `File.name` to determine file location or verify provenance.

```js
const file = document.querySelector("#upload").files[0];

if (file) {
  console.log(file.name);
  console.log(file.size);
  console.log(file.type);
}
```

These three properties aid UX; the server still needs independent validation.

### 12.3. Download attribute

Example:

```html
<a href="/files/8b5f2c4a-7a01-4f23-9c30-1d7f"
   download="bao-cao.pdf">
  Download report
</a>
```

The `download` attribute hints to the browser about the downloaded filename. Browsers may ignore or handle it differently depending on origin, response headers, sandbox, and policy. Server-sent `Content-Disposition` is usually the more reliable mechanism for supplying a response filename.

Do not treat the name in the `download` attribute as server validation or proof of file safety.

### 12.4. Blob URL

An application can create a Blob URL for client-generated data:

```js
const blob = new Blob(["example"], {
  type: "text/plain"
});

const objectUrl = URL.createObjectURL(blob);

const link = document.createElement("a");
link.href = objectUrl;
link.download = "example.txt";
link.click();

URL.revokeObjectURL(objectUrl);
```

The download name remains application-supplied data and should come from safe values. Revoke the object URL after use to free resources appropriately.

## 13. Archive extraction and ZIP Slip

### 13.1. What is ZIP Slip?

ZIP Slip is a form of path traversal that happens when an application extracts an archive by concatenating the destination directory with an untrusted entry name.

Examples of entry names:

```text
../../webroot/config.js
..\..\app\settings.json
/var/app/secrets.txt
C:\Windows\Temp\payload.txt
```

If the extractor writes the entry without checking containment, files can be written outside the extraction directory.

### 13.2. Checking every entry

For each entry:

1. Parse the entry name according to the archive format, typically normalizing separators to `/` for analysis.
2. Reject absolute paths, drive prefixes, UNC paths, and `..` segments.
3. Resolve the destination path inside the extraction root.
4. Verify the resolved path remains inside the root.
5. Control symlinks/hardlinks and prevent entries from creating symlinks escaping the root.
6. Disallow overwriting existing files unless policy permits.
7. Limit entry count, depth, decompressed size, and compression ratio.

Do not merely check whether the string contains `..`; inspect every path segment and the resolved result.

### 13.3. Symlinks in archives

One entry can create a symlink pointing outside the extraction root, and a subsequent entry can write through that symlink. Therefore, checking containment of a single destination string is insufficient if the extractor allows symlinks.

If symlinks are unnecessary, reject them. If needed, use a library with audited safety mechanisms that guarantees symlinks cannot be followed outside the root.

### 13.4. Decompression bombs

Small archives can decompress into massive data or contain millions of entries. Limiting compressed size is not enough; limit total uncompressed bytes, entry count, depth, and processing time.

Process archives inside resource-limited workers/processes. Never extract untrusted files into directories containing production source code or configuration.

## 14. Logging and displaying filenames

### 14.1. Log injection

Filenames can contain CR/LF, tabs, or control characters. Writing raw filenames into line-based logs allows attackers to forge log entries or break log parsers.

Use structured logging, encode/escape values, and limit length. Keep the original filename only when required for auditing; distinguish it from the sanitized display filename.

### 14.2. HTML injection

Never insert filenames directly into HTML:

```js
// Unsafe if filename contains markup.
container.innerHTML = "<span>" + filename + "</span>";
```

Use text content:

```js
container.textContent = filename;
```

If a template engine is used, enable auto-escaping and never mark filenames as safe HTML.

### 14.3. Bidi and deceptive names in the UI

Display the filename alongside the verified file type, size, and upload source. Consider layouts that separate the extension or content type information so users do not rely solely on the name string.

Do not present a sanitized filename as if it were the unmodified original name if auditing requires distinguishing them. You can store the original name separately with restricted access alongside the sanitized display name.

### 14.4. Avoid putting PII into filenames

Filenames can appear in download history, logs, email notifications, support tickets, and audit records. Avoid auto-generating filenames from emails, account numbers, record numbers, or personal data unless necessary.

Use generic names like `statement.pdf` and separate protected metadata if the product needs to preserve account association.

## 15. Node.js example: sanitizing display names and building storage paths

The following code illustrates a small policy for display filenames. It rejects path separators and control characters, normalizes NFC, handles reserved names, limits length, and checks an extension allowlist.

This is not a file content validator. Production still requires checking MIME/content signatures, parsers, sizes, malware, and authorization.

```js
import path from "node:path";
import { randomUUID } from "node:crypto";

const ALLOWED_EXTENSIONS = new Set([
  ".pdf",
  ".png",
  ".jpg",
  ".jpeg",
  ".txt"
]);

const RESERVED_WINDOWS_NAMES =
  /^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$/i;

function truncateUtf8(value, maxBytes) {
  let result = "";

  for (const character of value) {
    const next = result + character;
    if (Buffer.byteLength(next, "utf8") > maxBytes) break;
    result = next;
  }

  return result;
}

function sanitizeDisplayFilename(input) {
  if (typeof input !== "string" || input.length === 0) {
    throw new TypeError("Filename must be a non-empty string");
  }

  let name = input.normalize("NFC");

  if (/[\/\\]/.test(name)) {
    throw new Error("Filename must not contain path separators");
  }

  if (/[\u0000-\u001F\u007F]/.test(name)) {
    throw new Error("Filename contains control characters");
  }

  if (/[\u202A-\u202E\u2066-\u2069]/.test(name)) {
    throw new Error("Filename contains bidi control characters");
  }

  name = name.replace(/[<>:"|?*]/g, "_");
  name = name.replace(/^[. ]+/, "").replace(/[. ]+$/g, "");

  if (!name) {
    name = "download";
  }

  const firstPart = name.split(".")[0];

  if (RESERVED_WINDOWS_NAMES.test(firstPart)) {
    name = "_" + name;
  }

  const dot = name.lastIndexOf(".");
  const extension = dot > 0 ? name.slice(dot) : "";
  let stem = extension ? name.slice(0, dot) : name;

  stem = truncateUtf8(stem, 140);
  name = (stem || "download") + extension;
  name = truncateUtf8(name, 180);

  if (!name || name === "." || name === "..") {
    throw new Error("Normalized filename is invalid");
  }

  return name;
}

function getExtension(filename) {
  const dot = filename.lastIndexOf(".");
  return dot > 0 ? filename.slice(dot).toLowerCase() : "";
}

function validateAllowedExtension(filename) {
  const extension = getExtension(filename);

  if (!ALLOWED_EXTENSIONS.has(extension)) {
    throw new Error("Unsupported file extension");
  }

  return extension;
}

function isInsideRoot(root, candidate) {
  const relative = path.relative(root, candidate);

  return (
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}

function createStoragePath(uploadRoot) {
  const root = path.resolve(uploadRoot);
  const storageKey = randomUUID();
  const destination = path.resolve(root, storageKey);

  if (!isInsideRoot(root, destination)) {
    throw new Error("Storage path is outside root");
  }

  return {
    storageKey,
    destination
  };
}

for (const input of [
  "report.pdf",
  "báo-cáo-quý-3.pdf",
  "invoice.pdf.exe",
  "CON.txt",
  "../../private/secret.txt",
  "report\r\nX-Injected: yes.pdf"
]) {
  try {
    const displayName = sanitizeDisplayFilename(input);
    const extension = validateAllowedExtension(displayName);

    console.log({
      input: JSON.stringify(input),
      displayName,
      extension,
      acceptedByExtensionPolicy: true
    });
  } catch (error) {
    console.log({
      input: JSON.stringify(input),
      rejected: error.message
    });
  }
}

console.log(
  "Generated storage path:",
  createStoragePath("/srv/app/private-uploads")
);
```

### 15.1. Limitations of the example

- Extension allowlisting is only one policy layer; it does not prove file content matches the format.
- `path.relative()` checks containment against the current platform's path strings; it does not by itself resolve symlink races.
- The storage directory must be server-managed, disallowing users from creating arbitrary symlinks or files.
- Use exclusive-create or object storage APIs with non-overwriting semantics.
- Display filenames must be properly encoded when placed into HTML or HTTP headers.
- Size, MIME, signatures, parsing, and upload/download permissions must also be checked.

## 16. Local lab: testing filenames

The lab runs a Node.js script without creating files on disk. It takes a list of mock filenames, applies the policy, and prints the results. The goal is to understand which inputs are rejected and why.

### 16.1. Create filename-lab.mjs

Use the code from section 15 and save it as `filename-lab.mjs`. Run:

```bash
node filename-lab.mjs
```

Observe the `displayName`, `extension`, `acceptedByExtensionPolicy`, or `rejected` fields.

### 16.2. Add test cases

Add each of the following cases to the input array:

```js
[
  "normal.txt",
  ".hidden",
  "name.",
  " name.pdf ",
  "CON.txt",
  "LPT1.csv",
  "photo.jpg.html",
  "invoice.pdf.exe",
  "folder/file.pdf",
  "folder\\file.pdf",
  "C:\\temp\\file.pdf",
  "\\\\server\\share\\file.pdf",
  "line1\nline2.pdf",
  "name\u202Efdp.exe",
  "résumé.pdf",
  "resume\u0301.pdf"
]
```

Expected results under the example policy:

- Normal names with extensions in the allowlist are accepted at the extension step.
- Dotfiles or names without extensions are rejected by the allowlist.
- `CON.txt` and `LPT1.csv` have their display names altered to avoid reserved base names; extensions still must be allowlisted.
- Double extensions whose final extension is disallowed are rejected.
- Path separators, absolute paths, and UNC paths are rejected.
- CR/LF and bidi controls are rejected.
- Two equivalent Unicode forms normalize to NFC; that does not mean they represent identical file content.

### 16.3. Testing path containment

Try replacing the storage key with an intentionally invalid value in a separate test, such as `../outside`. Verify `isInsideRoot()` returns `false`. Never use that value to write a file.

In production, never accept a storage key from a user without validating its format and checking permissions on the corresponding record.

### 16.4. Testing Content-Disposition

When implementing the download endpoint, inspect the response in DevTools Network:

- `Content-Disposition` header has `attachment`.
- Unicode filenames display properly.
- No CR/LF or quote characters break the header.
- `X-Content-Type-Options` header has `nosniff`.
- `Content-Type` matches the server-verified content type.
- Unauthorized users receive an appropriate `403`/`404` response.
- Files are not publicly cached when containing private data.

Never upload executables or malicious files to production systems for testing. Use harmless fixtures in local/test environments.

## 17. Filename handling review checklist

Before releasing upload/download functionality:

1. **Trust boundary:** Are filenames treated as untrusted input from all clients?
2. **Separation:** Are display filename, storage key, and physical path separated?
3. **Path traversal:** Are `/`, `\`, absolute paths, drive paths, UNC, and `..` rejected?
4. **Canonicalization:** Is decoding done once and validated after decoding?
5. **Unicode:** Are there policies for NFC/NFKC, bidi controls, confusables, and length limits?
6. **Platform:** Are Windows reserved names, ADS, trailing dots/spaces, and case collisions handled?
7. **Extension:** Is there a product-based allowlist checking the final extension?
8. **MIME:** Are client-declared MIME types ignored as a sole verification source?
9. **Content:** Are signatures detected, parsed, scanned, or re-encoded per file type?
10. **Storage:** Are server-generated IDs used and stored outside the web root?
11. **Overwrite:** Are collisions/overwrites avoided and race conditions controlled?
12. **Symlink:** Does the storage root prevent users from creating symlinks or escaping the root?
13. **Download auth:** Are authentication and authorization enforced on every file record?
14. **Headers:** Are safe `Content-Disposition`, verified `Content-Type`, and `nosniff` present?
15. **Active content:** Are HTML/SVG or active files isolated by origin/sandbox appropriately?
16. **Archive:** Does ZIP/TAR extraction protect against ZIP Slip, symlinks, and decompression bombs?
17. **Logging:** Are filenames escaped in logs and length-limited?
18. **UI:** Are filenames rendered via text/auto-escaping instead of `innerHTML`?
19. **Privacy:** Do filenames avoid unnecessary emails, account IDs, or sensitive data?
20. **Testing:** Have Unicode, CRLF, path traversal, double extensions, and platform edge cases been tested?

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Browsers send `File.name` so the server can trust it. | Clients craft requests and send arbitrary filenames; the server must validate. |
| `path.basename()` solves all path traversal. | Separators and semantics differ by platform; `basename` does not address Unicode, headers, or extensions. |
| Only removing `../` is enough. | Backslashes, absolute paths, drive paths, UNC, encodings, and mixed separators exist. |
| URL-encoded filenames are safe. | Encoding is neither validation nor encryption; multi-pass decoding creates bypasses. |
| A `.pdf` extension proves a file is a PDF. | Extension is sender-chosen metadata; content must be inspected. |
| MIME types in multipart are trustworthy. | Clients can declare any MIME type. |
| Unique filenames make storage safe. | Filenames can collide, overwrite, or traverse; use server-generated storage keys. |
| UUIDs replace authorization. | Unguessable IDs do not prove the user has permission to download the file. |
| NFC solves all Unicode issues. | NFC only normalizes certain representations; homoglyphs and bidi controls still need handling. |
| Replacing `/` with `_` is enough. | Backslashes, absolute paths, reserved names, control chars, and header injection remain. |
| `Content-Disposition` filenames can be string-concatenated directly. | Must reject control chars and encode filenames properly; prefer libraries. |
| `attachment` makes a file safe. | `attachment` only suggests downloading; content must still be inspected. |
| `nosniff` validates files. | `nosniff` limits MIME sniffing; it does not scan or validate content. |
| Extracting into a temp folder is enough. | Traversal entries or symlinks can still escape the temp folder. |
| Display names and storage names must match. | Display names serve users; storage keys serve storage and should be server-generated. |

## 19. Review questions

1. What stages does filename handling cover?
2. Why must original filenames not be used as physical paths?
3. How does a display filename differ from a storage key?
4. In what forms can path traversal appear on POSIX and Windows?
5. Why is checking only `../` insufficient?
6. What problems do canonicalization and path containment solve?
7. Why can decoding URLs multiple times create bypasses?
8. What are examples of Windows reserved names?
9. What does Unicode NFC help with and what problems does it not solve?
10. How can bidi controls cause users to misunderstand a filename?
11. Why are client-declared extensions and MIME types insufficient to verify a file?
12. How do file signatures and parser validation differ?
13. Why should the server generate random storage keys?
14. Why do UUIDs not replace authorization?
15. What roles do `Content-Disposition` `filename` and `filename*` play?
16. What does `X-Content-Type-Options: nosniff` protect against?
17. How does ZIP Slip happen?
18. What risks do symlinks inside archives create?
19. Why must filenames be escaped when logging and rendering HTML?
20. Which headers should be checked in a download response?

**Guided answers:** (1) Ingestion, normalization, validation, storage, display, and download. (2) It can contain traversal or absolute paths. (3) Display name is for users; storage key is a server-generated internal ID. (4) `../`, `..\`, absolute paths, drive paths, UNC, encoded traversal. (5) Other separators, encodings, and absolute paths exist. (6) Brings paths into a comparable form and verifies they stay within the root. (7) Double-encoded strings can become traversal after multiple decode passes. (8) `CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`. (9) NFC normalizes certain equivalent representations, but does not solve homoglyphs or bidi. (10) Visual order can differ from actual character order. (11) Clients control metadata; content can be spoofed. (12) Signatures match byte patterns; parsers validate format structure. (13) Prevents path injection and collisions from client-controlled names. (14) Owner/ACL must be checked before returning files. (15) `filename` is a fallback; `filename*` supports standard UTF-8. (16) Restricts browser MIME sniffing in applicable contexts. (17) Archive entries contain paths escaping the extraction root. (18) Subsequent entries can write through a symlink outside the root. (19) Prevents log injection and HTML injection. (20) `Content-Type`, `Content-Disposition`, `X-Content-Type-Options`, `Cache-Control`, and headers matching the threat model.

## 20. References

- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): Filename and disposition rules in HTTP responses.
- [RFC 5987 — Character Set and Language Encoding for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc5987): UTF-8 encoding for header parameters like `filename*`.
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578): Multipart form-data and the `filename` parameter.
- [WHATWG — File API](https://www.w3.org/TR/FileAPI/): `File` object and browser-provided metadata.
- [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Disposition): How browsers handle `inline`/`attachment` and `filename`.
- [MDN — File.name](https://developer.mozilla.org/en-US/docs/Web/API/File/name): Filenames in the browser File API.
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Content-Type-Options): Restricting MIME sniffing.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): Validation, storage, and handling file uploads.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): Forms of path traversal and defenses.
- [OWASP — Unrestricted File Upload](https://owasp.org/www-community/vulnerabilities/Unrestricted_File_Upload): Risks of uncontrolled file uploads.
- [Node.js — Path](https://nodejs.org/api/path.html): `resolve`, `relative`, `basename`, and platform-specific path handling.
- [Unicode — Normalization Forms](https://unicode.org/reports/tr15/): NFC/NFKC and Unicode normalization.
- [CWE-22 — Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html): Path traversal/Zip Slip class.
- [CWE-434 — Unrestricted Upload of File with Dangerous Type](https://cwe.mitre.org/data/definitions/434.html): Uploading files of dangerous types.

**Connection to the web security model:** A filename is untrusted metadata flowing across the browser, HTTP, server, and filesystem. Path traversal is prevented by separating storage keys from display names and checking containment; extensions must be cross-checked against MIME/signatures and parsers; `Content-Disposition` must be properly encoded to avoid header injection. When downloading or extracting, continue verifying authorization, caches, symlinks, archive entries, and active content. Never use filenames as paths or proof of access permission.
