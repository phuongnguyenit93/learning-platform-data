# International Filenames, Unsafe Names, and Validation Responsibilities

A user uploads a file named `Báo cáo quý IV – 東京.pdf`. The application needs to preserve Vietnamese diacritics and Japanese characters so users recognize the document, yet it must never turn that string into an arbitrary file write path on the server. Meanwhile, another client might try sending `../../config.yml`, `CON.txt`, `report.pdf.exe`, or a string containing a newline to break storage, logs, or download response headers.

The core lesson: **a caller-supplied filename is untrusted data**, even if it has a plausible extension, originates from a browser, or arrives inside `Content-Disposition`. Systems must separate the **declared original name**, **validated display name**, **server-generated storage key**, and **server-suggested download filename**. Each has its own encoding rules, limits, and validation responsibilities.

This lesson belongs to the **Files and Ranges** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to give a complete understanding of the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while practicing cache, redirect, content negotiation, and transport-error analysis. Filenames are a clear example of data flowing from the **request body** through parsers, storage, and API metadata back into **response headers**.

After this lesson, you will be able to:

- Distinguish `name` and `filename` in **`multipart/form-data`** from `filename`/`filename*` in **download responses**.
- Explain Unicode, UTF-8, percent-encoding, NFC/NFD, byte limits, and why the same visible name can have multiple representations.
- Recognize path traversal, control characters, CRLF/header injection, Windows reserved names, invisible characters, and confusable names.
- Design an **input validation → server-ID storage → safe download header** workflow.
- State the responsibilities of browsers/SDKs, proxies, multipart parsers, business services, storage, and download clients.
- Practice with `curl`, `FormData`, and Spring Boot alongside file limits, HTTP status codes, and multi-hop failure observation.

## 1. A File Has at Least Four Different "Names"

Suppose a browser uploads a file named `Báo cáo quý IV.pdf`. Once received by the API, four distinct values may exist:

| Value | Example | Who decides it? | What is it used for? |
|---|---|---|---|
| **Original filename / caller claim** | `Báo cáo quý IV.pdf` | **Declared** by the browser or HTTP client | Input metadata, not yet trusted. |
| **Validated display name** | `Báo cáo quý IV.pdf` | Backend applying normalization/validation policy | Display in lists, UI auditing, metadata. |
| **Storage key** | `objects/2026/11/0db4c8...` | **Server-generated** | Locating file bytes in filesystem/object storage. |
| **Download filename** | `Bao-cao-quy-IV.pdf` or sanitized Unicode | Backend chosen for response | Suggested name when client saves to device. |

They **do not have to be identical**. If two customers both upload `report.pdf`, they must still have separate storage keys and separate ownership. A name can be changed in the UI without renaming the physical object. Above all, **never use a filename as an identity or authorization key**.

```mermaid
flowchart LR
    C["Caller selects file and declares filename"] --> M["HTTP multipart body"]
    M --> P["Multipart parser"]
    P --> V["Filename policy + validate file bytes"]
    V --> I["Server-generated object ID"]
    I --> S["Object store / storage area"]
    V --> D["Validated display name"]
    S --> R["GET by object ID + authorization"]
    D --> R
    R --> H["Content-Type and Content-Disposition response"]
    H --> B["Browser / download client"]
```

**Layering rule:** a caller-sent name is **input to evaluate**, never an instruction telling the server which file to open, where to write, which tenant to pick, what permissions to grant, or how to build an HTTP header verbatim.

### 1.1. Do Not Confuse Form Field Names with Filenames

A multipart part may declare:

```text
Content-Disposition: form-data; name="attachment"; filename="Báo cáo.pdf"
Content-Type: application/pdf
```

`attachment` is the **form field name** so the parser/controller can bind it to a parameter. `Báo cáo.pdf` is the **caller-declared** filename. `application/pdf` is the **caller-declared** media type for the part. None of these values proves ownership or actual byte type.

Setting `name="admin"` does not make the caller an administrator. Setting `filename="avatar.png"` does not make the content a PNG image.

## 2. International Filenames Are Unicode Data, Not Just ASCII

Filenames can contain Vietnamese, Japanese, Arabic, emojis, or combining marks:

```text
Báo cáo tháng 11.pdf
東京レポート.pdf
ملف-التقرير.pdf
Résumé final.txt
Ảnh đại diện 🐦.png
```

Unicode can represent vast writing systems, yet moving from a **character string** to **wire bytes** and **filesystem names** introduces differences that must be controlled.

### 2.1. Characters, Code Points, Bytes, and Visual Glyphs Are Not the Same

Consider the letter `á`:

- In UTF-8 after NFC normalization, it is typically represented by **two bytes `C3 A1`**.
- When percent-encoded, those two bytes appear as **`%C3%A1`**.
- In decomposed Unicode NFD, it can be represented by `a` plus a **combining acute accent** (`U+0301`), which is two code points instead of one.
- Both forms can **look identical on screen**, yet their strings and bytes differ.

Therefore, never treat Java's `String.length()` as **UTF-8 byte count**, and never assume code-point count always equals the number of characters perceived by human eyes. An emoji can comprise multiple code points, variation selectors, or zero-width joiners.

| Measurement | Meaning | When is it needed? |
|---|---|---|
| Java `String.length()` | Number of **UTF-16 code units** | Java technical string length, not visible character count. |
| `codePointCount(...)` | Number of Unicode code points | Part of a filename length policy. |
| Bytes of `getBytes(UTF_8)` | **UTF-8** byte size | Metadata/network/storage byte limits. |
| Grapheme clusters | Units users usually perceive as one character | UI design/friendly truncation; requires an appropriate library. |

When specifying "name up to 100 characters," an API must state what is being counted. Most systems need **at least a byte limit** plus a UI policy for display length.

### 2.2. NFC, NFD, NFKC: Normalization Is a Policy Choice

Unicode defines normalization forms:

- **NFC:** composes canonically equivalent sequences into standard composed forms.
- **NFD:** decomposes into canonically decomposed sequences.
- **NFKC/NFKD:** **compatibility** normalization, which can collapse distinctions that matter to users.

For instance, `é` and `e` + combining acute normalize to the same NFC representation. Yet normalization does **not** make every visually similar name identical: Latin `a` and a lookalike character from another script do not become equivalent automatically.

A generally sensible policy for display names is **NFC**, optionally storing original raw metadata if business auditing needs it. Never apply NFKC indiscriminately to legal documents, identifiers with specific semantics, or multilingual names without assessing the impact.

### 2.3. Case Folding and Platform Filename Collisions

One filesystem distinguishes `Report.pdf` from `report.pdf`, while another is configured case-insensitively. Filesystems also vary in Unicode normalization handling.

**Never use a filename as a primary key**, because names that look different or have different bytes can collide once saved or synced to another platform. If an application requires uniqueness by display name, it must explicitly define **comparison rules, normalization, case folding, and tenant scope**, while handling concurrent write races.

### 2.4. Invisible Characters and Text Direction

Certain Unicode code points alter visual rendering, such as:

- **Bidirectional formatting controls** that can visually reverse parts of a filename.
- **Zero-width characters** that can make two distinct names look nearly identical.
- **Combining marks** that can stack excessively and obscure readability.
- **Confusable characters** across scripts that mimic known filenames.

For example, a name containing bidirectional control characters can appear to end in `.pdf` while its actual extension differs. A document-management app can proactively **reject or warn** on such misleading names, while still respecting valid right-to-left scripts. Never claim "stripping all non-ASCII characters" is the only or best solution for international users.

## 3. `filename` in **`multipart/form-data` Uploads** per RFC 7578

When uploading a file via an HTML form or `FormData`, the request normally uses `Content-Type: multipart/form-data; boundary=...`. Each part uses `Content-Disposition: form-data` with `name`; a file part usually adds `filename`.

**Request headers:**

```http
POST /v1/documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=ExampleBoundary42

```

**Body shown to illustrate structure:**

```text
--ExampleBoundary42
Content-Disposition: form-data; name="title"
Content-Type: text/plain; charset=UTF-8

Monthly report
--ExampleBoundary42
Content-Disposition: form-data; name="file"; filename="Báo cáo.pdf"
Content-Type: application/pdf

[actual PDF bytes]
--ExampleBoundary42--
```

This example **omits HTTP message framing** (such as `Content-Length`). On the wire, multipart uses CRLFs and real PDF bytes, not bracketed notes. Do not compute `Content-Length` from the characters displayed in the snippet.

### 3.1. `name` Is Required; `filename` Is Not a Path

| Value | Purpose | Trust level |
|---|---|---|
| `name="file"` | Maps the part to the API-defined parameter/field. | Caller-declared data; governed by API contract. |
| `filename="Báo cáo.pdf"` | Filename declared for the part. | **Untrusted** for storage or ACLs. |
| `Content-Type: application/pdf` | Media type declared by the caller for the part. | Only a **claim**; actual bytes must be verified. |
| Part content | File bytes or text/JSON of the part. | Requires size limits, parsing, validation, and authorization. |

Some browsers omit the user's real local directory path, and the API's goal is **not** to learn that local path anyway. Even if typical browsers only declare a basename, an arbitrary HTTP client can send any `filename` string accepted by the parser.

### 3.2. Quoted-Strings: Semicolons Do Not Always Split Parameters

Example:

```text
Content-Disposition: form-data; name="file"; filename="báo cáo; cuối.pdf"
```

The `;` inside quotes belongs to the `filename` value. Never parse with `String.split(";")` or a simplistic regex. Quotes `"` and backslashes `\` also have specific escaping rules. Use a maintained, tested multipart parser to interpret syntax.

### 3.3. Upload `filename*` **Does Not** Follow the Same Rules as Download

Per RFC 7578, **RFC 5987 `filename*` must not be used in `multipart/form-data`**. A commonly misunderstood example:

```text
Content-Disposition: form-data; name="file"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
```

Do not define an upload API that expects all clients to emit this `filename*` parameter. That extended-parameter syntax belongs to **download responses under RFC 6266**, not RFC 7578's requirements for form-data request parts.

### 3.4. Unicode Filenames in Multipart Requests Have Complex Interoperability

RFC 7578 mentions the possibility of **percent-encoding UTF-8 bytes** inside `filename`. Illustrative example:

```text
Content-Disposition: form-data; name="file"; filename="b%C3%A1o-c%C3%A1o.pdf"
```

In practice, however, browsers and libraries may emit raw non-ASCII bytes or handle them differently. **Do not assume every `%HH` in `filename` must be decoded**: `%` may also be a literal character in the filename. Arbitrarily decoding twice can turn `%252e%252e%252f` into `../` and create a path-traversal hazard if concatenated into paths.

An integration system should:

1. Choose a multipart parser aligned with standards and supported client behavior.
2. Define a clear policy for interpreting the parser's filename output without multi-layer decoding.
3. Log anomalies using **sanitized/redacted** logging rather than storing raw malicious headers.
4. Normalize Unicode **only after** knowing how bytes were decoded.
5. Even when properly decoded, **never** use the name to locate files on the server.

### 3.5. Filenames Can Be Empty or Absent

| Part form | What is in the request? | What must the application do? |
|---|---|---|
| No `file` part | Field is absent. | Report missing part if required. |
| `file` part with `filename=""` | Caller declared an empty name. | Per contract: reject, generate a display name, or use other metadata. |
| `file` part with a filename and **0 bytes** | Empty file part present. | Distinguish from missing part; check whether 0-byte files are allowed. |
| Part with no `filename` yet containing bytes | Part declares no filename. | Do not assume content is plain text; inspect media type and contract. |
| Two parts both with `name="files"` | Repeated file field. | Bind list/array if allowed and enforce part-count limits. |

Never assume "a file always has a filename" or "an empty filename means the client sent no body." Part presence and content bytes must be evaluated independently.

## 4. Filenames in **Download Responses** per RFC 6266 and RFC 8187

When serving a file, the server may send:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"

[actual PDF bytes]
```

This is a **logical response omitting framing**, not a real PDF. `attachment` suggests the client handle the response as an attachment; `filename` suggests a save name. `inline` can also be used to suggest direct rendering when supported by the client.

**Same `Content-Disposition` name, different contexts:**

- In a **multipart request**, it is a header **on a part inside the body**, requiring `form-data; name="..."`.
- In an **HTTP response**, it is a **response header** for the entire representation, typically with `attachment`/`inline`.

### 4.1. Unicode Names in Responses: `filename*`

RFC 6266 permits `filename*` using extended parameter syntax (RFC 5987, updated by RFC 8187):

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

Here:

- `filename="bao-cao.pdf"` is the **ASCII fallback**.
- `filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf` suggests **`báo-cáo.pdf`** via percent-encoded UTF-8 bytes.
- Clients supporting both **should prefer `filename*`** per RFC 6266.
- `UTF-8''` specifies the charset and an empty language field; `%C3%A1` encodes the two UTF-8 bytes of `á`.

**The actual name saved on the client machine remains under the user agent's and user's control.** HTTP cannot force every OS to save under the exact suggested name.

### 4.2. When to Use an ASCII Fallback

For `Báo cáo cuối năm 2026.pdf`, a server can choose a friendly fallback such as `bao-cao-2026.pdf` alongside UTF-8 `filename*` for the full name. Transliteration **can strip accents or lose semantic distinctions**, so maintain an explicit UX/locale policy and never treat the fallback as the immutable original.

Example header value:

```http
Content-Disposition: attachment; filename="bao-cao-2026.pdf"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o%20cu%E1%BB%91i%20n%C4%83m%202026.pdf
```

Never build the header by inserting raw user Unicode and quotes without a proper header builder; also verify the library's exact output against your **Spring/server version and target clients**.

### 4.3. Standard `filename` Does Not Percent-Decode `%HH` by Default

```http
Content-Disposition: attachment; filename="sales%20Q4.pdf"

```

Some user agents keep `%20` literally, while others decode historically. Therefore, **do not rely on percent-encoding inside standard `filename`** to convey Unicode or spaces in responses. Use standard `filename*` when needed alongside a suitable fallback.

### 4.4. Names with Quotes, Semicolons, and Backslashes

```http
Content-Disposition: attachment; filename="quarter;final.pdf"

```

A `;` inside a quoted-string is data, not a new parameter separator. A field with multiple **duplicate parameter names** such as `filename="a.pdf"; filename="b.pdf"` is invalid per RFC 6266; clients may recover inconsistently. Servers must emit a **single, valid header free of CRLF injection**.

### 4.5. `Content-Type` Is Independent of `Content-Disposition`

| Response header | Interpretation |
|---|---|
| `Content-Type: image/png` | Server declares the bytes are a PNG image. |
| `Content-Disposition: inline` | Suggests rendering in the current context. |
| `Content-Disposition: attachment` | Suggests downloading as a file. |
| `filename="avatar.png"` | Suggested filename; **does not prove format**. |
| `X-Content-Type-Options: nosniff` | Extra defense signal against certain browser content-sniffing behaviors. |

If a client uploads an HTML file named `filename="photo.png"`, the backend must never rely on the name to return `Content-Type: image/png`. Verify bytes, allowed media types, and safe serving policies for untrusted content.

## 5. Unsafe Names: From Paths to Control Characters

### 5.1. Path Traversal with `../` and `..\`

Examples:

```text
filename="../../config.yml"
filename="..\..\secrets.txt"
filename="/etc/passwd"
filename="C:\Windows\system.ini"
filename="\\server\share\private.txt"
```

These strings are **illustrative malicious inputs**, not paths to access. If a backend writes:

```java
// WRONG: never use client-sent names as a target path.
Path target = uploadRoot.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

the resolved path can escape the intended directory or behave unexpectedly across Windows/Linux. Defense must not rely merely on stripping `../`, because backslashes, absolute paths, UNC/network paths, symlinks, and encodings also exist.

**Safe design:** generate a **server-side** `objectId` or storage key and use it for all storage access; keep the user's filename solely as validated metadata.

### 5.2. Percent-Encoding, Double-Decoding, and Unicode Slash-Likes

A request might contain strings looking like:

```text
filename="%2E%2E%2Fsecret.txt"
filename="%252e%252e%252fsecret.txt"
filename="..／secret.txt"
```

Do not assume such strings are safe or dangerous based on a single `replace` call. Danger arises when **layers decode or normalize differently**: one layer sees literal `%2F`, and a later layer decodes it to `/`; visually similar slash characters can transform under compatibility normalization.

Defenses:

1. Specify **how many times and at which layer decoding occurs**; never "decode until no percent signs remain."
2. Never use `filename` to locate files, so even decoding bugs cannot create path traversal.
3. Enforce limits and re-validate **after normalization** if normalized values are used for comparison or display.
4. Never let a WAF and backend interpret two different values while trusting the WAF check as final validation.

### 5.3. NUL, CR/LF, and Header Injection

Names can contain control characters:

```text
report.pdf<CR><LF>X-Fake-Header: yes
hidden<NUL>.exe
```

`<CR>`, `<LF>`, and `<NUL>` here are **illustrative notations**, not characters to copy as valid filenames. Concatenating a raw filename into response `Content-Disposition` risks breaking header syntax; vulnerable stacks risk response splitting or log injection.

Do not write:

```java
// WRONG if filename comes from an unvalidated and unescaped caller.
response.setHeader("Content-Disposition",
        "attachment; filename=\"" + filename + "\"");
```

Instead, **validate inputs**, cap lengths, reject control characters, and use an **HTTP header builder** that handles quoting/encoding. Escape/redact logs as well so a malicious name cannot forge log lines.

### 5.4. Windows Reserved Filenames

Certain device names are **reserved** in Windows contexts, even with an extension:

```text
CON
CON.txt
PRN.pdf
AUX
NUL
COM1.txt
LPT1.log
```

Additionally, Windows restricts `< > : " / \ | ? *`, control characters, trailing dots/spaces, and other API/filesystem rules. Linux and macOS have their own rules; a name valid on one OS is not guaranteed safe or portable across all others.

Do not assume the list above is exhaustive for every Windows version or storage backend; normalizing display names and generating independent storage keys eliminates reliance on these platform-specific rules.

### 5.5. Hidden Files, `.`/`..`, and Double Extensions

```text
.
..
.env
.gitignore
invoice.pdf.exe
photo.jpg.html
report.final.backup
```

A leading dot can denote a hidden file on Unix; `.` and `..` have special directory meanings. `invoice.pdf.exe` **is not a PDF just because `.pdf` appears in the middle**. Verify formats from bytes/parsers, enforce a media-type allowlist, and control download extensions appropriately. No rule that "only looks after the last dot" can replace content inspection.

### 5.6. Extreme Lengths and Unicode Overload

Senders can declare filenames tens of kilobytes long or packed with thousands of combining marks. Consequences include:

- Exceeding **multipart part header** limits at the parser/body layer, often yielding parse or size errors such as `400` or `413`. **`431` applies to HTTP request header fields**, not by default to part headers inside the body.
- Excessive RAM/CPU usage during normalization, rendering, or logging.
- Filesystem/API failures due to path-component length limits.
- UI overflow or legibility problems, increasing spoofing risks.

Set **UTF-8 byte limits**, code-point limits, part counts, part-header limits, and display-name length limits. Specific thresholds depend on the product; HTTP defines no universal filename length limit for all environments.

## 6. Who Is Responsible for Checking? Layer-by-Layer Split

Security cannot be outsourced entirely to the browser or CDN. Each hop sees different data and enforces different checks:

| Component | Can / should do | Must NOT be considered sufficient |
|---|---|---|
| **Browser / UI** | Show filename, run early size/extension checks for UX, use `FormData` cleanly. | Not a security boundary; callers can use `curl` or custom SDKs. |
| **SDK / HTTP client** | Encode form-data/`Content-Disposition`, generate boundaries, handle Unicode via library. | Cannot certify content or enforce server-side authorization. |
| **CDN / WAF / Ingress** | Bound request/part headers/body, block traffic floods, filter routes/hosts. | Insufficient for business logic or true file-type verification. |
| **Multipart parser** | Split boundaries/parts, decode `name`/`filename`, enforce parser limits, report syntax errors. | Does not verify filename safety or object ownership. |
| **API controller / validation** | Enforce field contract, validate name, permissions, size, media type, metadata, and quota. | Must never use filename as a path or identity. |
| **Storage service** | Generate storage key, restrict filesystem/bucket permissions, stage safely, commit atomically. | Never assume the controller sanitized every input. |
| **Download endpoint** | Select verified media type, safe filename, header builder, auth/cache/Range. | Never reflect raw filenames into response headers. |
| **Browser / download client** | Treat suggested filenames as untrusted data; choose safe save paths. | Never treat `Content-Disposition` as an instruction to overwrite paths. |

### 6.1. The Security Boundary Lives on the Backend, Not in Header Names

A multipart request with `Content-Disposition: form-data; name="file"; filename="safe.pdf"` can still contain malware, an oversized payload, or another tenant's data. A compliant parser merely **reads data structure**; it does not confirm the data is authorized for processing.

Even when a gateway validates a token, the service must still check permissions on the **specific object** and quota. A `userId` or `tenantId` form field in multipart is caller-claimed data and confers no privilege.

### 6.2. Validation vs. Sanitization

Two distinct operations:

- **Validation (check/reject):** if a name violates policy, reject with an error—for example, containing `/`, `\`, CRLF, excessive length, or a reserved device name.
- **Sanitization (deliberate transformation):** construct a safe display name from input, such as normalizing to NFC, replacing unusual characters with `_`, or substituting a default name.

For critical operations, **rejecting dangerous names** is often clearer and easier to audit than silently "fixing" them and altering meaning. For multilingual UX, a policy might retain valid Unicode and generate an **ASCII fallback only when building download responses**. You do not need to strip every Unicode name down to ASCII on upload.

### 6.3. Separating **Raw Input**, **Canonical Display Name**, and **Storage Key**

If original names must be kept for lookup or auditing, separate fields and guard access:

```json
{
  "id": "f-42",
  "displayName": "Báo cáo tháng 11.pdf",
  "mediaType": "application/pdf",
  "sizeBytes": 184320
}
```

`id` must be server-managed; `displayName` is validated; `mediaType`, when exposed, is the policy-verified type; `sizeBytes` is the actual stored object byte count. **Never return internal storage keys, raw paths, tokens, or sensitive logs** as public metadata.

## 7. Filename Validation Workflow from Upload to Download

A reference pipeline:

```mermaid
flowchart TD
    A["Receive multipart request"] --> B["Limit request/part headers/body"]
    B --> C["Multipart parser yields filename claim + byte stream"]
    C --> D{"Filename present and matches field contract?"}
    D -- "No" --> E["400/422 per contract"]
    D -- "Yes" --> F["Decode per chosen parser, no double decoding"]
    F --> G["Unicode normalization + control/path/length checks"]
    G --> H{"Name valid?"}
    H -- "No" --> E
    H -- "Yes" --> I["Authenticate + authorize + quota"]
    I --> J["Stream file to staging under size limit"]
    J --> K["Verify content type / scan per policy"]
    K --> L{"Content valid?"}
    L -- "No" --> M["Delete staging, return 400/413/415/422 ..."]
    L -- "Yes" --> N["Server generates storage key + publishes"]
    N --> O["Store validated displayName/metadata"]
    O --> P["GET by ID with authorization"]
    P --> Q["Safe Content-Type + Content-Disposition response"]
```

This diagram is a **design suggestion**, not a mandatory order for all software. Authorization can occur before reading the body to save resources; streaming still requires quota tracking and cleanup. Checks such as malware scanning may run asynchronously, in which case `202 Accepted` does not mean the file is published yet.

### 7.1. Explicit Policies to Publish

A clear API contract specifies:

1. Which field holds the file: `name="file"` or `name="files"`?
2. Is `filename` required or optional, and is empty allowed?
3. Which Unicode characters and normalization form are permitted, and what are the max lengths in **bytes** and **code points**?
4. For invalid names: **reject** or **transform**? Which error codes are returned?
5. May multiple files share the same display name within a tenant?
6. Which file types, sizes, part counts, and archive depths are allowed?
7. On download, where does the display name come from and is an ASCII fallback generated?
8. When a file is renamed in the UI, how do object ID, ETag, and cache policy change?

Never infer these rules from the quirks of a single browser or filesystem.

### 7.2. Make Limit Units Explicit

Example **hypothetical policy**:

| Limit | Illustrative value | Reason |
|---|---|---|
| Display filename | 120 Unicode code points | Prevent overly long UI/metadata strings. |
| UTF-8 display filename | 180 bytes | Stay within configured storage/HTTP metadata limits. |
| Single file part | 10 MiB | Bound large files. |
| Total multipart body | 12 MiB | Account for boundaries and part headers. |
| Number of file parts | 5 | Defend against many-tiny-file floods. |
| Archive entries | 1,000 | Bound decompression cost. |
| Archive decoded bytes | 50 MiB | Prevent decompression bombs. |

These are **not** mandatory HTTP, Spring Boot, or filesystem standards. Set limits to fit real requirements, test below/at/above boundaries, and document units in your contract.

## 8. Spring Boot: Validating Filenames in the Service Layer

In Spring MVC, `MultipartFile.getOriginalFilename()` returns the **caller-supplied** filename, which can be `null`, empty, or contain paths/unusual characters. `MultipartFile.getContentType()` likewise reflects only the **request's declaration**.

### 8.1. A Conservative Display-Name Validation Function

The example below actively **rejects dangerous characters** while keeping Unicode letters/marks and a few readable punctuation characters. It is **one intentional reference policy**, not the only rule set for every language or application:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

final class FileNamePolicy {
    private static final Set<String> WINDOWS_RESERVED = Set.of(
            "CON", "PRN", "AUX", "NUL",
            "COM1", "COM2", "COM3", "COM4", "COM5",
            "COM6", "COM7", "COM8", "COM9",
            "LPT1", "LPT2", "LPT3", "LPT4", "LPT5",
            "LPT6", "LPT7", "LPT8", "LPT9");

    private FileNamePolicy() {}

    static String validatedDisplayName(String supplied) {
        if (supplied == null || supplied.isBlank()) {
            throw new IllegalArgumentException("Filename is required");
        }

        String name = Normalizer.normalize(
                supplied, Normalizer.Form.NFC);

        if (name.codePointCount(0, name.length()) > 120
                || name.getBytes(StandardCharsets.UTF_8).length > 180) {
            throw new IllegalArgumentException("Filename is too long");
        }

        if (name.equals(".") || name.equals("..")
                || name.startsWith(".")
                || name.endsWith(".") || name.endsWith(" ")) {
            throw new IllegalArgumentException("Unsafe filename");
        }

        for (int i = 0; i < name.length();) {
            int cp = name.codePointAt(i);
            int type = Character.getType(cp);
            boolean safeMark = type == Character.NON_SPACING_MARK
                    || type == Character.COMBINING_SPACING_MARK;
            boolean safeSeparator = cp == ' ' || cp == '-'
                    || cp == '_' || cp == '.'
                    || cp == '(' || cp == ')';

            if (!(Character.isLetterOrDigit(cp)
                    || safeMark || safeSeparator)) {
                throw new IllegalArgumentException(
                        "Unsupported filename character");
            }
            i += Character.charCount(cp);
        }

        String stem = name.split("\\.", 2)[0]
                .toUpperCase(Locale.ROOT);
        if (WINDOWS_RESERVED.contains(stem)) {
            throw new IllegalArgumentException(
                    "Reserved filename");
        }
        return name;
    }
}
```

**Limitations and caveats of this illustrative policy:**

- Disallows `/`, `\`, colons, CR/LF, control/format characters, emojis, and many punctuation marks. That simplifies security policy, yet **may also reject legitimate names in certain languages or with emojis**; do not copy blindly into international products.
- Allowing combining marks may require additional limits on consecutive marks to prevent rendering abuse.
- The reserved-name list covers common cases, **not an exhaustive check for every Windows API/filesystem**.
- This method produces a **policy-compliant display name**; it does **not** make it a safe storage path or proof of file type.
- In production, use domain error types with clear machine codes; map caller errors to `400`/`422` appropriately rather than leaking Java stack traces.

### 8.2. Controller Receives Data, Service Generates the Storage Key

Spring Boot 3 / Spring MVC example:

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record FileInfo(String id, String displayName) {}

@RestController
@RequestMapping("/v1/files")
class FileUploadController {
    private final FileService service;

    FileUploadController(FileService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileInfo> upload(
            @RequestPart("file") MultipartFile file)
            throws IOException {

        String displayName = FileNamePolicy.validatedDisplayName(
                file.getOriginalFilename());

        // Service must handle auth/permissions, quota, actual bytes,
        // content type, temp staging/commit, and server ID generation.
        FileInfo saved = service.store(
                displayName, file.getInputStream());

        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`FileService` is a **hypothetical component to implement yourself**, not a built-in Spring class. `store` **must not** use `displayName` to choose a write path; it must generate a server-side ID/storage key, cap bytes, handle mid-stream aborts, and clean up temp files on error.

In a real application, security filters/services authenticate the principal and check tenant authorization; filenames play no role in authorization. If additional metadata such as `folderId` is supplied, check permissions on the folder before saving.

### 8.3. Store Files Under an ID, Not Under a Filename

A storage layout can separate:

```text
caller filename  : Báo cáo tháng 11.pdf
validated display: Báo cáo tháng 11.pdf
server object id : 4cf3d2d8-0c5d-4d67-9e4e-7b6a3ab8cb50
storage key      : objects/4cf3d2d8-0c5d-4d67-9e4e-7b6a3ab8cb50
content metadata : application/pdf, sizeBytes=...
```

`displayName` and `objectId` are two distinct fields; media-type metadata must rely on validation, not filename. On filesystems, also enforce symlink checks, directory permissions, atomic moves, quotas, and concurrency controls. On object storage, buckets/keys and IAM policies must also be server-controlled.

### 8.4. Multipart Size Configuration Does Not Mitigate Filename Risks

Illustrative Spring Boot configuration:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

This enforces multipart size bounds per container/framework mechanisms; it **does not validate Unicode names, path traversal, part counts, archive contents, resource permissions, or file types**. CDN/ingress hops may impose their own limits and reject files before the controller runs. Verify exact property names and behavior against your Spring Boot version and servlet container.

## 9. Spring Boot: Generating Safe `Content-Disposition` on Download

When a client GETs by object ID, the server should derive the download name from **validated display metadata**, never from the raw multipart header.

### 9.1. Using a Header Builder

Example:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.core.io.Resource;

// "file" is resource metadata already authorized by the service.
String displayName = file.validatedDisplayName();

ContentDisposition cd = ContentDisposition.attachment()
        .filename(displayName, StandardCharsets.UTF_8)
        .build();

ResponseEntity<Resource> response = ResponseEntity.ok()
        .header(HttpHeaders.CONTENT_DISPOSITION, cd.toString())
        .body(file.resource());
```

This is a **snippet** inside a Java method given a service-returned `file`, not a standalone compilable class. Add verified `Content-Type`, `Cache-Control`, length/streaming, and Range/ETag if supported by the API.

**Important:** different Spring versions may generate `filename`/`filename*` with slightly different details. If an API needs backward compatibility with older clients via an ASCII fallback alongside UTF-8 `filename*`, inspect the **actual generated header**, check RFC 6266/8187, and test on target clients. Never take a builder configured for upload `multipart/form-data` and assume identical `filename*` rules apply.

### 9.2. Complete Unicode Response Metadata Example

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
Cache-Control: private, max-age=0
X-Content-Type-Options: nosniff

[actual PDF bytes]
```

The bracketed note is a comment, not real file bytes; the example omits `Content-Length` because body/framing are abbreviated. `attachment` suggests downloading and **does not force browsers to use that exact name**; `private` allows private caches under HTTP rules, unlike `no-store`.

### 9.3. Never Reflect Raw Filenames into Responses

If input contains:

```text
foo.pdf"<CR><LF>Set-Cookie: session=attacker
```

the server must reject or sanitize per policy **before** building the header. Never concatenate literal `Content-Disposition: attachment; filename="...raw..."`; use a standard builder, length limits, escaping, and validation. **Never use the fact that a header builder escapes characters as an excuse to skip input validation.**

### 9.4. CORS When JavaScript Needs to Read the Filename

With cross-origin `fetch`, `Content-Disposition` is not readable by JavaScript by default. The server may need:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Content-Disposition
Content-Disposition: attachment; filename="bao-cao.pdf"

```

This is only an illustrative response header snippet. Configure CORS per actual origins/credentials; **CORS is not authorization**. The API must check file permissions before returning bytes.

Frontends should also avoid parsing `filename` using `split("filename=")` because of quoted-strings, semicolons, and `filename*`. Use a parser or a dedicated JSON metadata API.

## 10. `curl`, `FormData`, and Filename Practice

Practice against a test endpoint you control, such as `http://localhost:8080/v1/files`. Use dummy files; never send sensitive data or attack unauthorized environments.

### 10.1. Uploading with a Unicode Name

```bash
curl --http1.1 -i -v \
  -F 'file=@./sample.pdf;filename=Báo-cáo.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`--form/-F` constructs `multipart/form-data` and an appropriate boundary. `./sample.pdf` is the filename **on the client machine**; `filename=Báo-cáo.pdf` is the name declared **in the part**. Actual non-ASCII representation on the wire depends on terminal, locale, curl/libcurl, and server parser; verify in your test environment.

### 10.2. Demonstrating `filename` Is Caller-Chosen

```bash
curl --http1.1 -i \
  -F 'file=@./report.pdf;filename=other-name.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

The actual file on disk may be `report.pdf`, while the part declares `other-name.pdf`. Thus `getOriginalFilename()` on the backend cannot prove the "true disk name" or ownership.

### 10.3. Testing a Filename Containing a Semicolon (Test Server Only)

```bash
curl --http1.1 -i \
  -F 'file=@./report.pdf;filename="quarter;final.pdf";type=application/pdf' \
  'http://localhost:8080/v1/files'
```

Verify whether the backend receives **one filename** preserving the `;` and whether your validation policy allows it. Do not write a homemade `String.split(";")` parser to work around unexpected framework behavior; inspect curl's quoting rules and your multipart parser.

### 10.4. Testing Dangerous Names Without Writing Dangerous Files

Rather than firing live attack requests across the Internet, write **unit tests for `FileNamePolicy`**:

```java
// Illustrating assertions to verify (pseudocode).
assertAccepted("Báo cáo 2026.pdf");
assertRejected("../../config.yml");
assertRejected("..\\private.txt");
assertRejected("CON.txt");
assertRejected("file\nX-Fake: yes");
// If extension policy forbids double extensions, write a dedicated test for
// "avatar.png.html" in the file-type/extension validation layer.
```

`assertAccepted`/`assertRejected` are **hypothetical test helpers**, not built-in JUnit functions. Notice that `validatedDisplayName` in Section 8.1 **does not reject `avatar.png.html` solely for having two dots**; if your business policy forbids double extensions, enforce and test that in your **media-type/extension policy**. Do not mistake pseudocode expectations for default behavior of the sample code.

### 10.5. Browser `FormData`

```javascript
const fileInput = document.querySelector("#document");
const file = fileInput.files?.[0];
if (!file) throw new Error("No file selected");

const form = new FormData();
form.append("file", file, "Báo cáo tháng 11.pdf");

const response = await fetch("/v1/files", {
  method: "POST",
  body: form
});

if (!response.ok) {
  throw new Error("Upload failed: " + response.status);
}
```

The browser generates the multipart boundary and request-level `Content-Type`. When using `FormData`, **never manually attach `Content-Type: multipart/form-data` without a boundary**. The UI can perform early filename/type checks for UX, yet the backend must validate identically as for any client.

### 10.6. Downloading with a Client-Chosen Filename

```bash
curl --http1.1 -D - \
  --output ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-D -` displays response headers; `--output` selects a **client-managed path**, avoiding reliance on response filenames. If the server returns a `403` or `404` JSON error, do not treat a file saved with a `.pdf` suffix as a valid PDF; always check the HTTP status.

## 11. Archive Files: Names Inside a ZIP Are Also Untrusted Data

When a server lets users upload `report.zip` and extracts it, **entry names inside the archive** can also contain:

```text
docs/report.txt
../../outside.txt
..\..\outside.txt
/absolute/path.txt
folder/symlink-to-outside
```

This is **Zip Slip / path traversal during extraction**, distinct from the outer multipart `filename`. Validating the outer ZIP filename **does not mean its internal entry paths are safe**.

Safe archive extraction requires:

1. Never arbitrarily extracting archives disallowed by policy.
2. Limiting **entry count**, decompressed size, compression ratio, directory depth, and CPU time.
3. Normalizing each entry path for the target OS and verifying it remains inside the **designated extraction root**.
4. Handling symlinks, hard links, and special entry types per policy so they cannot escape the root.
5. Never overwriting application files or another tenant's files.
6. Using a staging/quarantine directory and publishing only once every entry validates.

A common check is `root.resolve(entryName).normalize()` followed by `startsWith(root)` **on properly canonicalized paths**, though lexical path checks alone are **insufficient** against symlink races and certain filesystem behaviors. Enforce symlink handling and strict filesystem permissions.

**A safe download name `report.zip` does not make the archive's internal entry names safe.**

## 12. HTTP Status Codes and Errors Should Reflect Root Causes

| Scenario | Typically appropriate status | Explanation for client |
|---|---|---|
| Missing required file part | `400 Bad Request` or `422` per contract | `file` field is required. |
| Filename violates published rules | `400` or `422 Unprocessable Content` | Name contains disallowed characters or is too long, with a stable error code. |
| Bad multipart boundary, unparseable part header | `400 Bad Request` | Request content is malformed. |
| Request-level `Content-Type` unsupported | `415 Unsupported Media Type` | Endpoint only supports raw/multipart per contract. |
| File exceeds size limit | `413 Content Too Large` | Reduce file size or use a supported upload session. |
| Request headers too large at gateway | `431 Request Header Fields Too Large` or implementation error | Do not assume this is a part filename error in the body. |
| Unauthenticated | `401 Unauthorized` | Valid credentials required. |
| Insufficient permissions for folder/tenant/file | `403 Forbidden` | Filenames do not grant access. |
| Duplicate display name when API requires uniqueness | `409 Conflict` may be appropriate | Refresh state or rename per contract. |
| Server creates file successfully | `201 Created` | May return `Location` and metadata. |
| Server accepts file for async processing | `202 Accepted` | Does not mean scanning/commit has finished. |
| GET file succeeds | `200 OK`, or `206` for byte range | Read `Content-Type` and `Content-Disposition` in response. |

`400`, `422`, and `409` have no single universal mapping for all "bad names": APIs must publish rules, stay consistent across endpoints, and never expose raw Java errors.

### 12.1. Problem Details for Filename Errors

Example `application/problem+json` per RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-filename",
  "title": "Invalid uploaded filename",
  "status": 422,
  "detail": "The filename contains unsupported characters.",
  "code": "INVALID_FILE_NAME"
}
```

This is an **illustrative logical response** omitting framing. `code` is an API-defined extension, not a mandatory RFC 9457 member. Never reflect raw filenames containing CRLFs or sensitive data into error JSON, logs, or HTML without escaping and bounds.

### 12.2. Receiving No Response Does Not Mean the Name Was Invalid

If a request is reset, fails TLS, or times out, the client may **receive no HTTP status**. Inspect client, CDN, proxy, web server, and backend logs. If a proxy rejects multipart before the controller runs, the failure may be due to proxy body/parser/quota limits rather than `FileNamePolicy`.

### 12.3. Retries and Idempotency

If a POST upload drops after sending the body, the backend may have finished saving the file even if the client never saw `201`. **Do not blindly retry indefinitely**, as that risks creating duplicate files. Use an idempotency key (if supported by the API), a client-chosen URI with PUT per contract, or an upload-status endpoint. Identical filenames **are not** an idempotency mechanism.

## 13. Caching, Redirects, and Security When Downloading

### 13.1. `Content-Disposition` Does Not Prevent Caching

A response carrying `Content-Disposition: attachment` can still be cached per `Cache-Control`, ETags, and HTTP rules. For personal files:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"
Cache-Control: no-store

```

`no-store` suits cases where caches must not retain responses; `private` has different semantics and permits private caching. Never treat `attachment` or hard-to-guess filenames as security for sensitive documents.

### 13.2. Redirect Responses to Object Storage

An API may return `302 Found`/`307 Temporary Redirect` to a short-lived signed download URL. The **final response** serving the file bytes must supply valid `Content-Type` and `Content-Disposition`; filename headers on the redirect response do not automatically carry over to the final response.

Never automatically forward bearer tokens or cookies to a different origin without verifying policy and destination safety. Signed URLs must be protected from leaking via logs, browser history, referrers, and overly long lifetimes.

### 13.3. Partial Downloads Do Not Depend on Filenames

A client can request:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

A range-capable server can return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"
Content-Range: bytes 0-99/1000
Content-Length: 100

[exact 100 bytes]
```

The bracketed text is not 100 wire bytes. `Content-Range` indicates byte offsets; `Content-Disposition` only hints the name/handling. Never splice bytes from two different file versions merely because they share a filename: use validators like ETag/`If-Range` matching the selected representation.

## 14. Diagnostic Matrix for Filenames in Real Systems

| Symptom | What to check first | What NOT to conclude |
|---|---|---|
| Vietnamese name turns into garbled characters | Multipart encoding, terminal/client, parser, Unicode normalization | "HTTP does not support Unicode." |
| Download keeps only accent-free name | `filename*`, ASCII fallback, browser/curl support | "The file was renamed in storage." |
| `filename` shows `%20` instead of spaces in UI | Was standard `filename` or extended `filename*` used? | "Every client must percent-decode `filename`." |
| Server saves file outside upload directory | Backend used caller filename as path or extracted ZIP entry unsafe | "The browser checked the name so it's safe." |
| Two identical-looking files create two entries | NFC/NFD, confusables, case sensitivity, uniqueness policy | "The filename byte hashes must be identical." |
| Windows refuses to save `CON.txt` | OS-reserved device name | "The PDF file is corrupted." |
| Name with a semicolon gets truncated | Parser split header incorrectly on quoted-string | "The MIME boundary is wrong." |
| Spring receives empty `getOriginalFilename()` | Empty file input, client omitted filename, parser behavior | "There is definitely no file part." |
| Server returns `400` immediately during multipart parse | Boundary/part headers, sizes, parser config | "Unicode names are banned." |
| Backend has no logs yet client gets `413` | CDN/ingress/web server blocked it upstream | "The controller ran and rejected the filename." |
| Downloaded name differs from uploaded name | Download display name/fallback/server policy | "Object storage holds the wrong bytes." |
| File stored fine, yet download name breaks browser | Response header encoding/quoting, `filename*`, CRLF, client support | "Multipart upload must be broken." |
| `invoice.pdf.exe` accepted when API allows only PDF | Extension/verified content-type policy flawed | "Having `.pdf` in the name is enough." |
| Application accepts two files with the same name | Storage key / uniqueness logic, not a parser bug | "Two files must overwrite each other." |
| ZIP file creates files outside target folder | Archive entry path/symlinks, decompression policy | "The outer ZIP filename was clean so all entries are clean." |

### 14.1. Structured Debugging Sequence

1. **Determine transfer direction:** does the filename come from an upload multipart part or a download response?
2. If upload, inspect **request `Content-Type` and boundary**, part `name`, `filename`, and part media type.
3. Inspect the value yielded by the **multipart parser** rather than guessing from raw logs.
4. Check **normalization/encoding** at every layer and ensure there is no double decoding.
5. Compare the **filename policy** with the object storage key; they must be independent.
6. Verify **verified content type**, size, quota, authentication, and object-level authorization.
7. If download, inspect `Content-Disposition`/`filename*`, `Content-Type`, CORS exposure, and browser/curl version.
8. Identify whether status came from **proxy, container, parser, or service**; if no status exists, investigate transport.
9. Escape/redact logs so they never contain tokens, sensitive raw paths, or payloads.

## 15. Practice Scenarios with Answers

### Exercise 1 — Is Filename a Storage Key?

Two users both upload `report.pdf`. The server writes files to `/uploads/report.pdf` using the original name. What is wrong?

**Answer:** Risks overwrites, cross-tenant access, and path traversal. Generate a **server-controlled storage key**, enforce object-level permissions, and keep the validated filename as metadata.

### Exercise 2 — UTF-8 and Character Counts

How many bytes does `á` in NFC UTF-8 typically occupy? When percent-encoded to `%C3%A1`, how many ASCII characters is the resulting string?

**Answer:** NFC `á` is typically **2 UTF-8 bytes `C3 A1`**; `%C3%A1` is **6 ASCII characters**. Never substitute visible character counts for byte lengths.

### Exercise 3 — NFC and NFD

Two names both look like `café.txt`, yet one uses `é` and the other uses `e` + combining acute. Can their bytes differ?

**Answer:** Yes. Unicode permits canonically equivalent sequences with different byte representations. NFC normalization can unify them for comparison/display, though you still need an explicit policy and must never use names as primary keys.

### Exercise 4 — `name` vs. `filename`

Part `Content-Disposition: form-data; name="avatar"; filename="user.png"`. Which field does Spring `@RequestPart("avatar")` match?

**Answer:** `name="avatar"`. `filename="user.png"` is only the caller-declared filename.

### Exercise 5 — Upload `filename*`

An SDK sends `filename*=UTF-8''...` and claims it is mandatory by spec for every multipart file part. True or false?

**Answer:** False. RFC 7578 states **not to use RFC 5987 `filename*`** in `multipart/form-data`. Handle Unicode upload names per parser compatibility and rules rather than blindly copying download headers onto uploads.

### Exercise 6 — Response `filename*`

A response has `Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf`. Which name should an RFC 6266-compliant client prefer?

**Answer:** **`báo-cáo.pdf`** from `filename*`; `bao-cao.pdf` is the ASCII fallback. Clients must still sanitize the local save path.

### Exercise 7 — Semicolon in Filename

A part declares `filename="Q1;final.pdf"`. Can it be parsed with `split(";")`?

**Answer:** No. The semicolon inside a quoted-string is part of the value; use a parser that understands quoting and escaping.

### Exercise 8 — Name Containing `../`

A client uploads `filename="../../config.yml"`. What is the safest handling?

**Answer:** Reject per policy or generate a controlled display name, **never using this string to build a storage path**; generate a server-side key and confine writes.

### Exercise 9 — Double Decoding

A system decodes `%252e%252e%252f` twice before joining it to a path. What is the risk?

**Answer:** Multiple decodes can produce `../`, causing path traversal. Define decoding at a single controlled layer and decouple filenames from storage keys.

### Exercise 10 — `CON.txt`

An API running on Windows fails when saving a file named `CON.txt`. Why is checking the `.txt` extension insufficient?

**Answer:** `CON` is a reserved device name in Windows contexts even with an extension. Apply a display-name policy and never use filenames to locate physical files.

### Exercise 11 — Unicode Bidi Controls

A filename contains bidirectional formatting control characters making its apparent extension misleading. Should the UI-visible extension be trusted to determine file format?

**Answer:** No. Check for unwanted code points, enforce naming policy, and verify media types from actual bytes/format rather than visible extensions.

### Exercise 12 — MIME Header vs. File Bytes

A part declares `Content-Type: image/png` and `filename="photo.png"` yet its bytes are HTML. Can it be served back as PNG without checking?

**Answer:** No. Both media type and filename are caller claims. The backend needs content validation and safe serving policies for untrusted files, including `attachment`/`nosniff` where appropriate.

### Exercise 13 — CORS and Download Filenames

A cross-origin response includes `Content-Disposition`, yet JavaScript `fetch` reads `null`. What could cause this?

**Answer:** The response does not expose the header via CORS; check `Access-Control-Expose-Headers: Content-Disposition` and origin/credentials settings. Exposing headers does not replace authentication.

### Exercise 14 — Empty Filename vs. Missing Part

Client A omits the `file` part; client B sends a part with `filename=""` and 0 bytes. Are they the same?

**Answer:** No. A is **missing the part**; B **has a part with empty name/content**. Contracts and parsers must distinguish them and check required/empty-file rules.

### Exercise 15 — Filename Containing CRLF

A filename containing CRLF is concatenated directly into response `Content-Disposition`. What is the risk?

**Answer:** Header syntax can break, causing header injection or response splitting on vulnerable stacks. Validate inputs, strip control characters, and use a properly quoting/encoding builder.

### Exercise 16 — ZIP File with Entry `../../x`

An archive's upload filename is `safe.zip`, yet inside is entry `../../outside.txt`. Does validating `safe.zip` suffice?

**Answer:** No. Validate **every archive entry path**, bound decompression, defend against symlinks/path traversal, and use safe temporary staging.

### Exercise 17 — Two Names Differing Only in Case

An app receives `Report.pdf` and `report.pdf` across multiple operating systems. Can both files be saved directly under their filenames as keys?

**Answer:** No. Filesystems differ in case sensitivity and normalization. Use separate object IDs, and define display-name uniqueness explicitly.

### Exercise 18 — `422` or `413`?

One filename contains forbidden characters in a 1 KiB body; another request has a valid name yet exceeds 10 MiB. Are these the same error?

**Answer:** No. Contract-violating names may map to **`400`/`422`**, while oversized request content maps to **`413 Content Too Large`**. Identify which part of the request is invalid.

### Exercise 19 — Is `getOriginalFilename()` Ground Truth on the Client Machine?

A client runs `curl -F 'file=@./source.pdf;filename=public.pdf'`. What might `getOriginalFilename()` return on the server?

**Answer:** Usually `public.pdf`, because that is the name **declared in the multipart part**. The server never knows the true local path/name on the client machine and must never treat it as proof of identity.

### Exercise 20 — Retrying POST After Disconnect

A client uploads `report.pdf`, loses connection before `201`, and POSTs the same name again. Is that guaranteed not to create a duplicate?

**Answer:** No. Identical filenames are not an idempotency key. Use an idempotency mechanism, check upload status, or use a known URI with PUT per contract before retrying.

## 16. End-to-End HTTP Filename Checklist

| Question | Desired outcome |
|---|---|
| Separated original filename, display name, storage key, and download filename? | Four clear roles; never use caller filename as path/identity. |
| Upload uses valid `multipart/form-data`? | Boundary matches body, part `name` matches contract, file bytes intact. |
| Understood parser Unicode/encoding behavior? | No double decoding or assuming `filename*` in uploads. |
| Defined a Unicode normalization policy? | NFC or documented choice, considering case and confusables. |
| Explicit byte and code-point limits on names? | Yes, aligned with UI and infrastructure limits. |
| Disallowed dangerous control/format characters? | Policies for CRLF, NUL, bidi/zero-width, and forbidden characters. |
| Defended against traversal and reserved names? | Never use caller paths; account for Windows/Unix, symlinks, absolute paths. |
| Handled duplicate names clearly? | Separate object IDs and per-tenant uniqueness rules. |
| Verified file content? | Size limits, byte/format-verified media type, scanning when needed. |
| Storage safe against incomplete files? | Staging area, atomic commit, cleanup, quotas, and permissions. |
| Validated archive entry names? | Zip Slip, decompression bomb, symlink, and path-escape protections. |
| Built download headers with an appropriate builder? | No raw string concatenation; proper `attachment`/`inline` and quoting. |
| Unicode download names have fallback when needed? | Response `filename*` per RFC 6266/8187 tested on real clients. |
| Response has accurate `Content-Type`/cache policy? | Yes; never rely on extensions or disposition to replace auth/cache rules. |
| CORS exposes header when frontend needs it? | Yes, with independent server-side file authorization. |
| Distinguished filename errors from 413/415/parser/transport errors? | Accurate status and error codes, multi-hop logging. |
| Tested byte boundaries, multi-part, and duplicate names? | Unit/integration tests across supported browsers, curl, and OSes. |
| Logging is safe? | Never log raw malicious names/headers, tokens, paths, or sensitive data. |
| Defined retry/idempotency policy? | Never rely on filename to deduplicate uploads. |

## Summary

**International filenames can use Unicode, yet receiving them over HTTP never makes them trustworthy.** The name in `Content-Disposition: form-data; name="file"; filename="..."` of a **multipart upload** is a **caller claim**. The name in `Content-Disposition: attachment; filename="..."; filename*=UTF-8''...` of a **download response** is a **server-to-client suggestion**; the two contexts follow different Unicode rules (RFC 7578 vs. RFC 6266/RFC 8187).

A secure system must **separate caller filename, validated display name, server-generated storage key, and download filename**, enforce deliberate normalization, length, and character policies, validate file bytes and access permissions, guard against path traversal, CRLF injection, and decoding mismatches, and inspect archive entry names during extraction. Browsers, proxies, and multipart parsers are helpful layers, yet the **backend and storage must guard the untrusted-data boundary**.

**Reference standards:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 6266 (*Use of the Content-Disposition Header Field in HTTP*); RFC 8187 (*Indicating Character Encoding and Language for HTTP Header Field Parameters*); RFC 9110 (*HTTP Semantics*: content, status, and request/response fields); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*); Unicode Standard Annex #15 (*Unicode Normalization Forms*). Verify behavior against the **exact deployed versions** of Spring Boot, browser `FormData`/Fetch, `curl`, filesystems, and object storage.
