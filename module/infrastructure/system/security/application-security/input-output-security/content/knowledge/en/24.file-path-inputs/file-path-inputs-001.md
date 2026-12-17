# Business-Driven Filename and Extension Allowlist

## Objectives

Filenames and extensions are often used to determine which document types are permitted for upload, how files are stored, and how they are served to users. If an application only checks the name sent by the client or relies on a short blocklist, users can submit files with forged extensions, names containing multiple dots, confusing Unicode characters, or paths outside the intended directory. Accepted files may also contain content inappropriate for the business function.

A business-driven allowlist explicitly defines the exact file types that each function needs to accept. For example, an avatar feature may only accept JPEG, PNG, or WebP; a spreadsheet import feature may only accept certain spreadsheet formats; a contract attachment feature may allow PDF and selected controlled office formats. Each file type requires an appropriate content verification and storage workflow.

After this lesson, you will be able to:

- Design dedicated extension allowlists for each function and intended use.
- Parse filenames according to a consistent rule before validation.
- Detect multi-extension names, dotfiles, Unicode tricks, and anomalous path forms.
- Combine extension checks with MIME type, file signature, and appropriate parsers.
- Store files using server-generated names in non-executable storage.
- Test bypass cases and enforce file controls throughout the upload/download lifecycle.

## 1. Why a Business-Driven Allowlist Is Needed

An extension is merely part of the filename provided by the sender. It does not prove the actual content inside the file. For example, a file named `photo.jpg` might not be a JPEG image; a file named `report.pdf` might contain invalid data or active content; a file named `document.docx` might be a ZIP archive with an invalid Office structure.

A blocklist such as "block `.exe`, `.bat`, and `.php`" is generally insufficient because:

- There are many types of executable files or files that can be interpreted actively.
- Servers, frameworks, or operating systems may handle extensions according to different rules.
- Extensions can be uppercase, repeated, encoded, or combined with misleading names.
- A file may be served from elsewhere or opened by a client-side application.
- A file not on the blocklist can still harm the parser or the user opening it.

An allowlist answers a specific question: **which exact formats does this function need to accept?** If a feature only needs raster images, there is no reason to accept every file type and try to exclude a few dangerous extensions.

| Function | Illustrative Allowlist | Rationale |
| --- | --- | --- |
| Avatar | `.jpg`, `.jpeg`, `.png`, `.webp` | Only verified raster images that can be re-encoded are needed |
| Data import | `.csv` or `.xlsx` as required | Only accept formats supported by the importer |
| Document attachment | `.pdf` | PDF viewing/downloading workflow is controlled separately |
| Audio | `.mp3`, `.wav`, or product-supported formats | Decoders and size limits are well-defined |
| Configuration package | Do not accept arbitrary archives unless needed | Archives require dedicated structure and extraction controls |

These are examples, not a universal list for every system. Allow decisions must be based on business needs, processing libraries, scanning capabilities, and how files will be stored or displayed.

## 2. Define Policy Before Writing Validators

Each upload function should have its own policy rather than a single application-wide extension list. The policy must answer:

1. What content types are users allowed to upload and for what purpose?
2. Which extensions are permitted? Are compound extensions like `.tar.gz` allowed?
3. Which expected MIME types and file signatures must match?
4. Will files be viewed inline in the browser or only downloaded?
5. Is decoding, conversion, malware scanning, or parser sandboxing required?
6. What are the maximum file size, file count, and processing time limits?
7. Who has permission to view, download, replace, or delete the file?
8. Where will the file be stored and from which origin will it be served?

For example, an avatar feature may require JPEG/PNG/WebP, enforce a size limit, decode the image, and re-encode it into a standard raster format. A spreadsheet import feature may allow `.xlsx`, but must inspect the package structure, bound sheet/row/cell counts, and process it within a resource-constrained environment.

Do not expand an allowlist merely because a user requests a new format. Before adding an extension, determine the parser, content verification method, active content risks, serving mechanism, and corresponding tests.

## 3. Parse the Filename Before Checking the Extension

### 3.1. Accept Only the Name, Not a Client-Supplied Storage Path

Browsers may send the original filename in a multipart request. This name should only be treated as untrusted metadata. Do not use a full client-supplied path as the file write path on the server.

For example, a client could send a value that looks like:

```text
../../private/config.yml
```

If the application concatenates that value directly onto the upload directory, it may write outside the intended folder. For uploaded filenames, strip all path components using the appropriate API/framework, check separators according to the supported environment, and ideally store files only under a server-generated identifier.

Do not assume browsers always send a basename. Clients crafting custom requests can send arbitrary strings in the filename field.

### 3.2. Intentional Normalization

Before extracting the extension, apply a clearly defined normalization pipeline:

- Limit name length in bytes and/or characters appropriate for the storage system.
- Reject NUL characters, control characters, and disallowed separators in display names.
- Define a Unicode normalization policy, typically NFC if stable Unicode names are needed.
- Handle leading/trailing whitespace and trailing dots according to the storage platform's rules.
- Reject empty names, `.` or `..`, and reserved names of the target operating system.
- Do not decode percent-encoding multiple times or auto-correct strings using conflicting rules across layers.

Canonicalization must be consistent across the validator, storage layer, antivirus pipeline, and download handler. If one layer checks the name after NFC while another stores the name before normalization, collisions or incorrect validation may occur.

### 3.3. Unicode Characters and Confusable Names

Filenames can contain confusable characters, combining marks, or bidirectional text control characters. For example, a visible dot in a name might not be ASCII dot U+002E; certain characters can make an extension appear different from how the parser processes it.

For extensions, syntax should be restricted to a small, well-defined ASCII character set, such as an ASCII dot and case-insensitive ASCII letters. Display names may support Unicode under a separate policy, but do not use Unicode dot-like characters to determine extensions. You can store the original name for display after proper context-appropriate encoding, while generating extensions and storage keys using separate normalized rules.

Do not rely on fonts or character substitution heuristics to guess extensions. Parse the name using explicit rules and validate the ASCII extension extracted from the processed basename.

## 4. Extract and Validate Extensions Properly

### 4.1. Final Extension and Compound Extensions

A name like `report.final.pdf` has a final extension of `.pdf`. A name like `archive.tar.gz` may use the compound extension `.tar.gz` if the product supports that format. Explicitly define allowed compound extensions and match against a fixed list; do not automatically treat everything after the first dot as the extension.

Some examples requiring explicit policy:

| Name | How to Evaluate |
| --- | --- |
| `photo.jpg` | Final extension `.jpg` |
| `report.final.pdf` | Final extension `.pdf`; dots inside the basename are allowed if policy permits |
| `archive.tar.gz` | Only accept `.tar.gz` if compound format is explicitly declared |
| `invoice.pdf.exe` | Final extension `.exe`; must not be accepted as PDF |
| `photo.jpg.php` | Final extension is not in the image allowlist; reject |
| `.env` | Dotfile; has no extension under standard splitting, requires dedicated policy |
| `report.` | Name ends with a dot; should be rejected or handled under clear rules |

Do not merely check whether the name contains `.pdf` or `.jpg` anywhere in the string. `invoice.pdf.exe` is not a valid PDF file simply because the string contains `.pdf`.

### 4.2. Case-Insensitive Comparison

Storage systems or servers may treat extension casing differently. To avoid discrepancies, normalize the extension according to a unified rule—for example, converting the ASCII extension part to lowercase before comparing against the allowlist:

```text
allowedExtensions = { ".jpg", ".jpeg", ".png", ".webp" }

basename = extractBasename(untrustedFilename)
extension = extractFinalAsciiExtension(basename)
normalizedExtension = asciiLowercase(extension)

if normalizedExtension not in allowedExtensions:
    reject("unsupported_file_extension")
```

This is pseudocode. The `extractBasename` and `extractFinalAsciiExtension` functions must follow policies regarding separators, Unicode, and compound extensions; do not use a naive string split across all platforms.

### 4.3. Dotfiles and Reserved Names

Names starting with a dot such as `.env` or `.config` may be configuration files rather than standard extensions. If the business function does not need dotfiles, reject them. On Windows, device names such as `CON`, `PRN`, `AUX`, `NUL`, `COM1`, or `LPT1` have special rules; trailing dots or spaces may also be handled differently. On some filesystems, colons can open paths to alternate data streams.

If the application supports multiple operating systems, use server-generated storage keys to avoid filesystem dependency on user-provided names. If preserving the original filename is required, store it as metadata and validate it against policy before displaying or inserting it into download headers.

## 5. An Extension Allowlist Alone Is Not Enough to Verify File Type

The extension is a first signal, not proof of content. A sender can rename an executable to `.jpg`, send a forged MIME type, or craft a file whose structure differs from its extension.

Combine multiple layers:

1. **Extension allowlist:** Does the filename have an extension permitted by the function?
2. **MIME type:** What content type does the request declare? This is client-supplied information and is untrusted on its own.
3. **File signature/magic bytes:** Do the leading bytes or characteristic structure match the expected format?
4. **Parser/decoder:** Can the processing library successfully parse the file and confirm its structure?
5. **Scanning and transformation:** Is malware scanning, content disarm and reconstruction, or re-encoding needed?

For example, for avatars, the application can check the `.jpg` extension and plausible MIME type, decode with an image library, and re-encode into a new JPEG/WebP. The regenerated file will not retain arbitrary metadata or structures from the original file.

Do not trust `Content-Type` in multipart requests because the client can set arbitrary values. Do not rely solely on magic bytes because polyglot files or files with valid headers and malicious payloads can still exist. Parsers must run within resource limits and stay updated.

## 6. Business-Driven Upload Policy Examples

An avatar policy might specify:

| Attribute | Illustrative Rule |
| --- | --- |
| Extension | `.jpg`, `.jpeg`, `.png`, `.webp` |
| Expected MIME type | `image/jpeg`, `image/png`, `image/webp` |
| Content verification | Magic bytes and decoding via image library |
| Processing | Decode, verify pixel dimensions, re-encode raster |
| Size | E.g., max 5 MiB and width/height limits |
| Storage | Random server-generated storage key, outside webroot |
| Serving | Image endpoint with authorization and server-determined content type |

A PDF document policy might differ:

| Attribute | Illustrative Rule |
| --- | --- |
| Extension | `.pdf` only |
| MIME type | `application/pdf` as an advisory signal |
| Content verification | Maintained PDF parser, structure inspection, and object limits |
| Scanning | Malware scanning or CDR based on risk level |
| Storage | Server-generated name, non-executable and outside webroot |
| Serving | Prefer download with `Content-Disposition: attachment`; inline only if the viewer and policy have been evaluated |

Size values are illustrative and must reflect system requirements and capacity. Do not apply the same policy to avatars and contract documents merely because both are file uploads.

## 7. Storage Names Should Be Server-Generated

Once a file is accepted, there is no need to use the user's original name as the physical filename on the filesystem or object storage. Generate a random storage key or immutable identifier, such as a UUID, and store the original filename separately if the business needs to display it:

```text
storage key: uploads/2026/12/8f2d...c91a
original name: Bao-cao-thang-12.pdf
validated extension: .pdf
detected media type: application/pdf
owner: tenant-42 / user-108
```

Benefits:

- Prevents user-supplied names from dictating file write paths.
- Avoids path traversal and name collisions.
- Reduces the risk of servers executing files based on the original extension.
- Allows display names to be changed without moving the physical file.
- Simplifies applying authorization by file ID and owner.

Storage keys must be created using a cryptographically secure random generator or unpredictable ID appropriate to the design. Do not use the original name to create directories or concatenate into paths. When reading a file, fetch the storage key from an authorized record, then resolve it inside the configured storage root.

## 8. Secure File Storage and Serving

### 8.1. Store Outside the Webroot

Store uploaded files outside the webroot directory or in object storage without execution permissions. Do not let the web server automatically execute scripts or interpret uploaded content. If storing in a web-accessible area is unavoidable, configure it explicitly to disable execution and disallow directory listing.

### 8.2. Content-Type and Content-Disposition

When serving files, the server should determine the content type from the verified file type rather than trusting client-sent metadata. For files that may contain active content or complex formats, consider:

```http
Content-Disposition: attachment; filename="download.pdf"
X-Content-Type-Options: nosniff
```

`Content-Disposition: attachment` instructs browsers to treat the response as a download where supported. `nosniff` reduces the risk of browsers sniffing MIME types in certain contexts. Neither replaces content inspection and access control.

If Unicode names need to be supported in `Content-Disposition`, use a library/framework that builds standards-compliant headers, including `filename` fallback and `filename*` where appropriate. Do not concatenate user-supplied names directly into headers because CR/LF or special characters can cause header injection or parser errors. Display names must also be properly encoded when rendered in HTML.

### 8.3. Serve from a Separate Origin

For user-uploaded content that could contain HTML, SVG, or active formats, consider serving it from a separate origin that does not share cookies or permissions with the main application. This limits impact if a browser interprets the file as web content. Use appropriate CSP and headers for the file-serving origin while restricting access to application data.

## 9. Archives and Complex Formats

If the business allows ZIP, TAR, or other archive formats, an extension allowlist is insufficient. When extracting, inspect every entry:

- Reject absolute paths and paths containing `..` that escape the extraction root.
- Normalize separators per platform and verify the final path remains inside the target directory.
- Reject symlinks or hard links unless there is an explicit use case and policy.
- Limit entry count, total extracted size, individual entry size, and compression ratio.
- Avoid overwriting existing files or creating duplicate names after canonicalization.
- Never execute scripts or programs from an archive.

This class of risks is commonly known as path traversal in archive extraction or Zip Slip. Use a maintained archive library and inspect every entry before writing. Do not trust paths inside an archive simply because the outer file passed the extension allowlist.

## 10. Reference Upload Processing Flow

```text
Receive upload request
        |
        v
Authenticate user and function permissions
        |
        v
Limit request bytes, file count, and time
        |
        v
Extract basename, validate name, and normalize per policy
        |
        v
Check extension against function allowlist
        |
        v
Cross-check MIME type and file signature
        |
        v
Parse / decode within resource limits
        |
        v
Scan for malware or reconstruct content if needed
        |
        v
Generate server storage key and store outside webroot
        |
        v
Persist metadata, owner, verified type, and processing status
        |
        v
Serve file only after verification and authorization complete
```

If any verification or scanning step fails, the file must remain quarantined or be deleted per policy; never serve unapproved files. Avoid race conditions in which a file could be downloaded before the scanning pipeline finishes.

## 11. Extension Validation Pseudocode Example

```text
function validateUploadName(originalName, policy):
    if not isString(originalName) or byteLength(originalName) > policy.maxNameBytes:
        reject("invalid_filename")

    if containsNulOrControlCharacters(originalName):
        reject("invalid_filename")

    basename = extractBasenameUsingSupportedPathRules(originalName)
    normalizedName = normalizeUnicodeNFC(basename)

    if normalizedName is empty or normalizedName is "." or normalizedName is "..":
        reject("invalid_filename")

    if hasTrailingDotOrDisallowedWhitespace(normalizedName):
        reject("invalid_filename")

    extension = extractAllowedAsciiExtension(normalizedName, policy.compoundExtensions)
    if asciiLowercase(extension) not in policy.allowedExtensions:
        reject("unsupported_file_extension")

    return normalizedName, asciiLowercase(extension)
```

After this step, the application must still verify the MIME type, signature, and content structure. The function above only validates the name against policy; it does not prove the file matches the declared format. In real implementations, use platform path and Unicode APIs, test across all supported operating systems, and never use the `basename` result to construct storage paths.

## 12. Testing Filename and Extension Allowlists

Testing should cover valid names, ambiguous names, and content that mismatches the extension:

| Category | Test Name or Content | Expected Result |
| --- | --- | --- |
| Valid extension | `avatar.PNG` in image feature | Accept extension after case normalization and proceed to content verification |
| Unsupported extension | `payload.exe` in image feature | Reject |
| Double extension | `photo.jpg.exe`, `invoice.pdf.js` | Identify final extension and reject if not in allowlist |
| Compound extension | `backup.tar.gz` | Accept only if `.tar.gz` is explicitly declared |
| Dotfile | `.env`, `.config` | Reject if policy does not support dotfiles |
| Trailing dot/space | `photo.jpg.`, `photo.jpg ` | Reject or handle under unified platform policy |
| Path traversal | `../../outside/file.jpg`, paths with `\\` | Never use client path for writes; storage key is server-generated |
| Unicode lookalike | Names with Unicode lookalike dots or extension letters | Reject non-ASCII substitutes in extensions |
| Control/NUL | Names containing NUL, CR, LF, or control characters | Reject |
| Reserved name | `CON`, `NUL`, Windows device names or ADS | Reject/rename per policy; storage key does not depend on original name |
| MIME mismatch | `.jpg` name declaring `application/pdf` | Reject or route to appropriate inspection workflow |
| Signature mismatch | `.png` name whose leading bytes are not PNG | Reject |
| Malformed file | Valid image header but file fails to decode | Reject or quarantine |
| Polyglot/active content | Content interpretable in multiple ways | Use parser, transform, or quarantine per risk policy |
| Archive traversal | Entry with `../` or absolute path | Reject entry; do not write outside extraction root |
| Concurrent upload | Two files with the same name uploaded simultaneously | No overwrite or collision because storage key is server-generated |

Test the upload endpoint, background processing pipeline, storage layer, and download handler. Verify that unscanned files cannot be accessed, owner/tenant permissions are enforced on download, and response headers are constructed from verified metadata.

## 13. Implementation Review Checklist

- Does each function have its own extension allowlist tailored to business needs?
- Is the allowlist defined using normalized ASCII extensions and explicitly declared compound extensions?
- Is the filename treated as untrusted metadata and never used as a storage path?
- Are dotfiles, double extensions, trailing dots/spaces, Unicode, and control characters checked?
- Is client-sent MIME type treated as an untrusted standalone signal?
- Are file signatures verified and files parsed/decoded using maintained libraries?
- Are limits enforced on size, file count, pixel count, entry count, and processing time?
- Are files scanned, transformed, or quarantined based on content type?
- Are storage keys server-generated and files stored outside the webroot?
- Does the download handler enforce authorization, safe Content-Type, and Content-Disposition?
- Do archives check for path traversal, symlinks, and total decompressed size?
- Does the test suite include ambiguous names, extension-spoofed content, polyglots, and concurrent uploads?

A business-driven filename and extension allowlist ensures the application accepts only the formats it genuinely needs. When combined with name normalization, MIME/signature verification, safe parsers, server-generated storage keys, and download controls, the extension becomes part of a multi-layered policy rather than being treated as sole proof of file safety.
