# Multipart/form-data Forms and Multi-Part Data

When a form contains only text names and values, a client can usually send `application/x-www-form-urlencoded`. However, if a user selects an image file, a PDF document, or sends multiple pieces of data in different formats within **a single HTTP request**, the form typically uses **`multipart/form-data`**. This format splits the body into multiple **parts**, each with its own headers and content, separated by a **boundary** string.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The goal is to accurately read a multipart message along the HTTP request–response journey, recognize the roles of URL, method, status code, headers, and body; practice sending forms/files with HTML, JavaScript, `curl`, and Java; and diagnose boundary, character encoding, size, connection, and security issues when transferring multi-part data.

## 1. Why Is `multipart/form-data` Needed?

Imagine an endpoint `POST /uploads` that needs to receive simultaneously:

- A `description` field containing Vietnamese text: `Ảnh đại diện`.
- Two `tag` values: `profile` and `work`.
- A file `avatar.png` consisting of PNG image bytes.

With `application/x-www-form-urlencoded`, data is represented as `name=value` pairs, best suited for text values. Stuffing image bytes into it requires converting them to a text representation, which adds overhead and is no longer a raw file byte stream.

`multipart/form-data` lets each field become **a separate part**, with headers describing that part. A text part can use `text/plain`; an image part can use `image/png`; image bytes are transferred as raw bytes rather than a JSON string or percent-encoded sequence.

| Requirement | `application/x-www-form-urlencoded` | `multipart/form-data` |
|---|---|---|
| A few text fields | Well suited | Supported |
| Repeated field names | Can be represented | Can be represented with multiple parts |
| Files keeping raw bytes | Not the typical form choice | Purpose-built |
| Per-field media types | No separate parts | Each part can have its own `Content-Type` |
| Overhead | Usually lower | Adds delimiters and per-part headers |
| Overall body header | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=...` |

**Multipart does not mean sending multiple HTTP requests.** It is still one single request with one body, except the body is divided into multiple parts at the **content format** layer.

## 2. The Big Picture: From HTTP Request to Individual Parts

A request might look like this (shown as text for study; a binary file body will contain non-printable bytes):

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=DemoB7
Accept: application/json

--DemoB7
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Ảnh đại diện
--DemoB7
Content-Disposition: form-data; name="tag"

profile
--DemoB7
Content-Disposition: form-data; name="tag"

work
--DemoB7
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

[raw PNG bytes, not the bracketed text]
--DemoB7--
```

**Reading note:** lines are shown with regular line breaks for readability. Real multipart data uses **CRLF** (`0D 0A` bytes) at separator positions per MIME syntax. The `[raw PNG bytes, ...]` portion is only a placeholder; a real request must contain the file's bytes, not that descriptive sentence.

One way to visualize the structure:

```text
HTTP request
├── Request line: POST /uploads HTTP/1.1
├── Request-wide headers
│   ├── Content-Type: multipart/form-data; boundary=DemoB7
│   └── Accept: application/json
└── Multipart body
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="description"
    │   ├── Content-Type: text/plain; charset=UTF-8
    │   └── Body: "Ảnh đại diện"
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="tag"
    │   └── Body: "profile"
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="tag"
    │   └── Body: "work"
    ├── --DemoB7
    │   ├── Content-Disposition: form-data; name="file"; filename="avatar.png"
    │   ├── Content-Type: image/png
    │   └── Body: raw image bytes
    └── --DemoB7-- (closes multipart)
```

`Content-Type` on the **whole request** indicates the body is multipart. `Content-Type` **inside each part** describes only that part's data. Do not read `image/png` from the file part as the media type of the entire request.

## 3. What Is a Boundary and How Is It Used?

The **boundary** is the string that separates parts. In the top-level header:

```http
Content-Type: multipart/form-data; boundary=DemoB7
```

`DemoB7` is the boundary parameter value. Inside the body, each delimiter starts with **two hyphens** followed by that exact value:

```text
--DemoB7           opens a part
...headers...
...content...
--DemoB7           opens the next part
...headers...
...content...
--DemoB7--         closes the entire multipart
```

Rules to remember:

1. `boundary` is a **required parameter** of `multipart/form-data` and must match the delimiters in the body, case-sensitively.
2. The two leading `--` on a **delimiter line** are part of the body syntax; ordinarily **do not prepend them to the boundary value in the header** just because the delimiter starts with them. If the generated boundary itself starts with `-`, those hyphens remain part of the boundary value.
3. The closing line `--DemoB7--` adds `--` **at the end** to signal no more parts follow.
4. A CRLF precedes part-separating delimiters per multipart rules; a blank CRLF line follows each part's headers to begin its content.
5. The boundary should be distinct enough that the delimiter sequence does not appear as a boundary inside the content. Libraries normally generate unlikely-to-collide boundaries and align them accurately with the body.
6. Boundaries have MIME parameter limits and syntax rules; special characters may require a **quoted-string**. Do not manually invent overly long boundaries or ones with invalid characters.

A header with the value enclosed in double quotes is also valid:

```http
Content-Type: multipart/form-data; boundary="DemoB7"
```

In the body, the delimiter is still `--DemoB7`: the quotes in the header are **not** part of the matching value.

### Exact CRLF Illustration

Example of a text part and closing marker; `\r\n` below represents the two CRLF bytes:

```text
--DemoB7\r\n
Content-Disposition: form-data; name="description"\r\n
Content-Type: text/plain; charset=UTF-8\r\n
\r\n
Hello\r\n
--DemoB7--\r\n
```

This is a **byte/escape illustration**; do not put the six characters `\`, `r`, `\`, `n` into a real body. When an HTTP library writes multipart, it emits real CRLF bytes.

A proper parser detects delimiters using **boundary syntax**, not by running `split("--DemoB7")` on a decoded string. Files can contain arbitrary bytes, including `00`, invalid UTF-8 sequences, and substrings resembling a delimiter. Writing a naive string-splitting parser easily corrupts data or splits in the wrong place.

## 4. Part Headers: `Content-Disposition`, `name`, and `filename`

In `multipart/form-data`, every part must have a `Content-Disposition` header of type `form-data` with a `name` parameter identifying the field name:

```http
Content-Disposition: form-data; name="description"
```

For a file part, `filename` is usually also included:

```http
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png
```

Distinction:

| Attribute | Meaning |
|---|---|
| `form-data` | Indicates the part is a form item |
| `name="file"` | Field name for the server to bind data to the right input |
| `filename="avatar.png"` | Filename suggested by the sender; **untrusted** |
| `Content-Type: image/png` | Media type declared for **this part** |
| Part content | Actual bytes of the value/file; not the filename string |

`filename` is metadata, not a substitute for the file body. Receiving `filename="avatar.png"` with an empty body is still a part with no file data, regardless of the name.

**`Content-Disposition: attachment` in an HTTP response** (suggesting a file download) is different from **`Content-Disposition: form-data` in an upload part**. They share the same header name but belong to different contexts and roles.

### Filenames with Vietnamese Diacritics

Names like `báo-cáo.pdf` must be handled according to `multipart/form-data` rules and client/server compatibility. RFC 7578 describes ways to represent non-ASCII filename bytes, including percent-encoding, though real-world implementations vary. For `multipart/form-data`, **do not use the `filename*` parameter per RFC 5987 syntax**, because RFC 7578 specifies that form is not used in this format.

Do not take the `filename*` rule from **HTTP response `Content-Disposition`** and apply it directly to upload parts. When integrating systems with Unicode filenames, check actual bytes and filename decoding rules on both sides; for minimal protocol examples, ASCII filenames avoid discrepancies.

The receiver must always **strip directory paths** and validate the name if used. Client-supplied strings like `../important.txt`, special device names, or names with directory separators must never be used directly as a file storage path.

## 5. Part `Content-Type` and How to Read the Data

Example with two parts:

```http
--DemoB7
Content-Disposition: form-data; name="comment"
Content-Type: text/plain; charset=UTF-8

Xin chào
--DemoB7
Content-Disposition: form-data; name="document"; filename="manual.pdf"
Content-Type: application/pdf

[raw PDF bytes]
--DemoB7--
```

The server should read:

- `comment` as **plain text** with UTF-8 bytes if the sender actually used UTF-8.
- `document` as **PDF data**; receive it as bytes or a stream to process with an appropriate PDF library.
- `multipart/form-data` remains **the media type of the request body**, never turning into `text/plain` or `application/pdf`.

A part's `Content-Type` may be omitted. Per RFC 7578, a part defaults to `text/plain` if unspecified; however, **do not arbitrarily decode file bytes as UTF-8 because of that**. Practical interpretation of a part also depends on whether it has a `filename`, the endpoint contract, and agreed metadata.

For an unknown binary file type, the client can use `application/octet-stream` on the file part:

```http
Content-Disposition: form-data; name="file"; filename="backup.bin"
Content-Type: application/octet-stream
```

If the file is known to be PNG or PDF, declaring `image/png` or `application/pdf` is more informative. Even so, **the server must never unconditionally trust the media type declared by an uploading client**.

### Should Files Be Base64-Encoded?

**No.** In HTTP `multipart/form-data`, file parts can contain binary bytes directly. The `Content-Transfer-Encoding` header is a MIME legacy meant for certain character-restricted transports; RFC 7578 considers it **unnecessary and deprecated** for `multipart/form-data` over HTTP. Do not manually add `Content-Transfer-Encoding: base64` to a standard form upload.

If an API specifically requires Base64, that is a **custom contract** that must be documented explicitly, not a standard `multipart/form-data` rule.

## 6. Character Encoding of Text Parts

Text parts can declare their own charset:

```http
--DemoB7
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Đây là ảnh đại diện
```

`charset=UTF-8` indicates how to decode the bytes of **this part** into characters. It does not claim that the bytes of file parts are also UTF-8.

Some HTML forms emit text parts without a `charset` parameter. In that environment, encoding determination may come from form submission rules, page encoding, an agreed default parameter, or the `_charset_` mechanism described in RFC 7578. For instance, a form with a hidden field:

```html
<input type="hidden" name="_charset_">
```

In appropriate HTML form contexts, the browser can populate that field with the encoding name used. **Not every multipart request has `_charset_`**, and `_charset_` is merely a form-level field mechanism, not a header replacing each part's `Content-Type`.

To avoid Vietnamese character corruption:

1. Standardize on UTF-8 when designing new APIs.
2. Use a form library suited to the sending environment.
3. Check the text part's charset if present and the contract's default rules.
4. Never decode file parts as text when the bytes are non-textual.
5. If invalid bytes are received for the expected encoding, raise a clear error instead of silently storing replacement characters.

## 7. A Single Field Name Can Have Multiple Parts

Suppose a user selects two files in a `photos` input:

```http
--DemoB7
Content-Disposition: form-data; name="photos"; filename="a.png"
Content-Type: image/png

[bytes of a.png]
--DemoB7
Content-Disposition: form-data; name="photos"; filename="b.png"
Content-Type: image/png

[bytes of b.png]
--DemoB7--
```

Two parts sharing `name="photos"` are valid. In modern `multipart/form-data`, files for **the same field** are sent as **parts with the same name**, rather than nesting `multipart/mixed` inside; the older `multipart/mixed` nesting approach is no longer recommended per RFC 7578.

This also applies to checkboxes sharing a name:

```text
tag = http
tag = java
```

They can become two `name="tag"` parts containing two text values. Some frameworks return only **one value** when calling a single-value getter API, so the backend must use the corresponding API to retrieve **the full list** if the contract allows repeated names.

**Part order may matter.** The format preserves the sequence of parts in the body; do not lose ordering or merge repeated fields arbitrarily if the application relies on that order.

## 8. How Do HTML Forms Create `multipart/form-data`?

Example HTML page with a file input:

```html
<form action="/uploads"
      method="post"
      enctype="multipart/form-data"
      accept-charset="UTF-8">
  <label>
    Mô tả
    <input type="text" name="description" value="Ảnh đại diện">
  </label>
  <label>
    Ảnh
    <input type="file" name="photos" accept="image/png,image/jpeg" multiple>
  </label>
  <label>
    <input type="checkbox" name="tag" value="profile" checked>
    Profile
  </label>
  <label>
    <input type="checkbox" name="tag" value="work" checked>
    Work
  </label>
  <button type="submit">Tải lên</button>
</form>
```

Breakdown:

- `method="post"` tells the browser to submit the form via POST in the standard way.
- `enctype="multipart/form-data"` selects the multi-part body format.
- `name` creates the field name; `id` cannot substitute for `name`.
- `type="file"` enables file selection; `multiple` allows one input to produce multiple files under the same field name.
- `accept="image/png,image/jpeg"` only guides file selection in the UI; **it is not a server-side security validation mechanism**.
- Unchecked checkboxes normally do not appear in form data; in the example, both checkboxes are checked, so two `tag` values are sent.
- The browser automatically generates the boundary and the appropriate request `Content-Type` header.

If a form uses `method="get"`, the browser does not send binary files as a POST multipart body; data is handled under GET form/query rules. Real file uploads should use a method and endpoint supported by the server, typically POST.

**Do not attach `multipart/form-data` to the HTML response just because the page contains a form.** The response serving the page is still normally `Content-Type: text/html; charset=utf-8`; only the submission request carries `Content-Type: multipart/form-data; boundary=...`.

## 9. JavaScript: Using `FormData` and `fetch`

Browsers provide `FormData` to construct a multipart body without manually assembling CRLFs and boundaries.

### Reading Data from a Form

Suppose there is a form element with `id="upload-form"`:

```javascript
const form = document.querySelector("#upload-form");
const data = new FormData(form);

// Append a text field:
data.append("source", "web");

// Send the exact multipart body created by the browser:
const response = await fetch(form.action, {
  method: "POST",
  headers: {
    Accept: "application/json"
  },
  body: data
});

console.log("HTTP status:", response.status);
console.log("Response type:", response.headers.get("Content-Type"));
```

**Do not set manually:**

```javascript
// WRONG when using FormData: missing the browser-generated boundary.
headers: {
  "Content-Type": "multipart/form-data"
}
```

If you override `Content-Type` to that string, the browser still serializes the body with its boundary, yet the header lacks the required `boundary` parameter. The server may respond with `400 Bad Request` or a multipart parse error.

The right choice is to **let Fetch set `Content-Type` automatically** when `body` is a `FormData` object, unless you are deliberately building both the header and body bytes according to a specific protocol.

### Adding a File from an Input

```javascript
const fileInput = document.querySelector("#avatar-input");
const file = fileInput.files?.[0];

if (!file) {
  throw new Error("No file selected");
}

const data = new FormData();
data.append("description", "Ảnh đại diện");
data.append("tag", "profile");
data.append("tag", "work");
data.append("file", file, file.name);

const response = await fetch("/uploads", {
  method: "POST",
  body: data
});

if (!response.ok) {
  throw new Error("Upload failed: HTTP " + response.status);
}
```

Calling `append("tag", ...)` twice keeps **two values under the same name**. Using `set("tag", ...)` multiple times replaces earlier values. To inspect existing entries before sending, you can use:

```javascript
console.log(data.getAll("tag")); // ["profile", "work"]

for (const [name, value] of data.entries()) {
  console.log(name, value);
}
```

`FormData` can hold strings and `Blob`/`File` objects. When calling `append` with a `Blob` that is not a `File`, you can supply the third filename argument so the server receives the desired name.

**Note:** `console.log(data)` does not always display the actual multipart bytes; use the **Network → Payload** tab in Developer Tools to inspect the structure, or inspect the request on the server side. Browsers may show decoded form entries rather than raw bytes.

## 10. Practicing with `curl`

Assume the working directory contains `avatar.png`. Example command:

```bash
curl -i 'https://api.example.test/uploads' \
  -H 'Accept: application/json' \
  -F 'description=Ảnh đại diện' \
  -F 'tag=profile' \
  -F 'tag=work' \
  -F 'file=@avatar.png;type=image/png'
```

Meaning:

- `-F`/`--form` creates a `multipart/form-data` request body.
- `-F 'description=Ảnh đại diện'` creates a text part.
- Two `-F 'tag=...'` options create two parts with the same name.
- The `@` prefix in `-F` syntax tells curl to read the file from a local path.
- `;type=image/png` specifies the suggested media type of the file part.
- curl automatically generates the `boundary` and `Content-Type: multipart/form-data; boundary=...` header on the request.
- `-i` displays response headers with the body; `example.test` URLs in this lesson are illustrative examples.

When a text value starts with `@` or contains characters that `-F` syntax may interpret specially, use `--form-string`:

```bash
curl -i 'https://api.example.test/uploads' \
  --form-string 'note=@not-a-filename' \
  -F 'file=@avatar.png;type=image/png'
```

`--form-string` sends the value literally as a string, avoiding interpreting `@...` as a file-read directive. Also verify your terminal encoding: Vietnamese characters must be passed as bytes that the server decodes properly.

### Inspecting Headers and Body in Practice

To observe the outgoing request in a test environment, use `curl --verbose`:

```bash
curl --verbose 'https://api.example.test/uploads' \
  -F 'description=Hello' \
  -F 'file=@avatar.png'
```

Verbose output shows request/response headers; do not expect an entire binary body to print readably. Avoid saving or sharing traces containing tokens, cookies, and personal data. Use non-sensitive sample files when learning.

### `-F` vs `--data-binary`

```bash
# Single file as the entire request body; endpoint must support raw binary.
curl -i 'https://api.example.test/raw-files/123' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @avatar.png
```

With this command, the body is **only the file bytes**: there are no multipart delimiters, `name`, or `filename`. If the server expects `multipart/form-data`, this raw binary request is not equivalent and may be rejected, e.g. with `415 Unsupported Media Type`.

## 11. Java 11: Manually Assembling Multipart for Small Files to Understand Bytes

Java `HttpClient` in JDK 11 lacks a high-level `multipart/form-data` builder like the browser's `FormData`. The following example intentionally **builds a multipart body manually for a small PNG file** to examine exact CRLFs, boundaries, and file bytes. In production applications, choose a reliable multipart library that supports streaming and resource limits.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

public class MultipartUploadExample {
    static void writeAscii(ByteArrayOutputStream out, String value)
            throws IOException {
        out.write(value.getBytes(StandardCharsets.US_ASCII));
    }

    public static void main(String[] args) throws Exception {
        String boundary = "JavaDemo" + UUID.randomUUID()
            .toString().replace("-", "");

        ByteArrayOutputStream out = new ByteArrayOutputStream();

        // Text part.
        writeAscii(out, "--" + boundary + "\r\n");
        writeAscii(out,
            "Content-Disposition: form-data; name=\"description\"\r\n");
        writeAscii(out, "Content-Type: text/plain; charset=UTF-8\r\n");
        writeAscii(out, "\r\n");
        out.write("Ảnh đại diện".getBytes(StandardCharsets.UTF_8));
        writeAscii(out, "\r\n");

        // File part, writing raw bytes intact.
        writeAscii(out, "--" + boundary + "\r\n");
        writeAscii(out,
            "Content-Disposition: form-data; name=\"file\"; "
            + "filename=\"avatar.png\"\r\n");
        writeAscii(out, "Content-Type: image/png\r\n");
        writeAscii(out, "\r\n");
        out.write(Files.readAllBytes(Path.of("avatar.png")));
        writeAscii(out, "\r\n");

        // Closing multipart delimiter.
        writeAscii(out, "--" + boundary + "--\r\n");

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/uploads"))
            .header("Content-Type",
                "multipart/form-data; boundary=" + boundary)
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(out.toByteArray()))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response Content-Type: " + response.headers()
            .firstValue("Content-Type").orElse("(none)"));
        System.out.println(response.body());
    }
}
```

Key points in this example:

- The boundary is generated once and used **identically** in both the header and body.
- Part headers are written in ASCII; text content is encoded to UTF-8 bytes.
- The file is read via `Files.readAllBytes` **only to illustrate with a small file**; it is never converted through `String`.
- `BodyPublishers.ofByteArray` sends the constructed body bytes; the library handles message framing/length.
- Running the code requires `avatar.png` to exist and a valid endpoint. `api.example.test` is a placeholder with no live service.
- In an application that parses the response with a JSON parser, check the response status and `Content-Type` first; `ofString(UTF_8)` here is solely for illustrative printing.

For large files, `Files.readAllBytes` and `ByteArrayOutputStream` can consume large amounts of RAM. Use a library supporting **streaming multipart** or a body publisher that concatenates byte streams without buffering the entire file in memory.

## 12. How Should a Server Parse Multipart?

An HTTP server receiving multipart needs multiple processing layers, not just reading text line by line:

```text
Incoming HTTP request
    │
    ├─ Check method, route, authentication, request limits
    │
    ├─ Read top-level Content-Type
    │    └─ multipart/form-data; boundary=...
    │
    ├─ HTTP layer receives body per HTTP/1.1, HTTP/2, HTTP/3 framing
    │
    ├─ Multipart parser reads delimiters, headers, and each part's bytes
    │    ├─ name="description" → decode text appropriately
    │    ├─ name="tag"         → first value
    │    ├─ name="tag"         → second value
    │    └─ name="file"        → stream file bytes
    │
    ├─ Validate data and apply business logic
    │
    └─ Return response status + Content-Type per contract
```

Do not try to parse file bytes using `String.split(...)` or regex over the entire decoded body. If a file part contains bytes that are not valid UTF-8, turning them into a string can alter bytes and corrupt the file.

Servers and frameworks typically support:

- Reading **text values** by field name;
- Retrieving **all values** for a repeated field name;
- Receiving **files as streams or temporary files** instead of holding the whole file in RAM;
- Accessing `filename` and the part's declared media type;
- Enforcing request/part size limits and cleaning up temporary files.

### Example HTTP Response Handling

An upload that creates a new resource may return:

```http
HTTP/1.1 201 Created
Location: /files/abc123
Content-Type: application/json

{"id":"abc123","filename":"avatar.png"}
```

This is a **JSON response**, even though the request sent multipart. Request and response `Content-Type` are independent: the server parses multipart and then can return JSON, HTML, text, or no body depending on the contract.

A web form flow might use `303 See Other` with `Location` to send the user to a results page after POST (**Post/Redirect/Get**). Status `303` affects how the client follows the redirect; it does not change the multipart syntax already sent.

## 13. Content-Length, Streaming, and Connections During Uploads

With multipart, **`Content-Length` if sent describes the length of the entire request body**, including all delimiters, part headers, CRLFs, and content bytes. It is **not** simply the sum of the uploaded file sizes.

For example, if `avatar.png` is 10,000 bytes, the multipart body is guaranteed to be **larger than 10,000 bytes** because of headers, the text part, and delimiters.

An HTTP client may know the total body bytes upfront and send `Content-Length`, or it may stream unknown-length data in ways supported by the protocol:

- HTTP/1.1 can use `Transfer-Encoding: chunked`; transport chunks and **multipart parts** belong to two different layers.
- HTTP/2 and HTTP/3 use DATA frames and their own framing mechanisms, not HTTP/1.1 `Transfer-Encoding: chunked`.
- `Content-Encoding: gzip`, if used at the representation level, is **content coding**, not a boundary or charset. The parser must receive the right bytes after appropriate content coding steps.
- Having received interim headers/status does not mean the full upload reached the server: the connection can drop while transferring a file part.

For large uploads, clients sometimes use `Expect: 100-continue` in HTTP/1.1: the server can return `100 Continue` as an interim response before the client sends the body. `100` is **not confirmation that the upload succeeded**; the client must still wait for the final response (e.g., `201`, `400`, `413`).

When a transport error leaves the body missing the closing delimiter, the server must handle the incomplete multipart payload, clean up temporary files, and return an error if a response can still be sent. The client must never assume the server saved the file just because part of the body was sent.

## 14. Distinguishing from Other Multipart Media Types

`multipart` is a family of media types; the **subtype** defines the specific semantics:

| Media type | Typical purpose | Similar to form upload? |
|---|---|---|
| `multipart/form-data` | Forms with multiple fields and files | Yes |
| `multipart/byteranges` | Multi-range byte responses, often paired with `206 Partial Content` | No |
| `multipart/mixed` | Multiple content parts without form-data semantics | Not quite |
| `application/octet-stream` | Single body or part containing generic bytes | Does not define multi-part structure |
| `application/x-www-form-urlencoded` | Form-encoded list of name–value pairs | No separate file parts |

For example, a `206 Partial Content` response for multiple ranges may use `Content-Type: multipart/byteranges; boundary=...`. Even though it also has delimiters, each part carries `Content-Range` info; **do not parse it like `multipart/form-data` with `name` and `filename`**.

Nor should you assume any header starting with `multipart/` is a file upload. Read the **full `type/subtype`**, parameters, and HTTP context.

## 15. Common Integration Errors

| Symptom | Possible cause | How to inspect/resolve |
|---|---|---|
| Server reports missing boundary | Client manually set `Content-Type: multipart/form-data` without `boundary` parameter | Let FormData/curl generate the header, or match header and body bytes |
| Parse fails on the first part | Boundary in body differs from header, or wrong CRLF/delimiter | Inspect raw request, leading `--` on delimiters, and trailing `--` on closing delimiter |
| `400 Bad Request` | Malformed multipart syntax, missing required part, truncated body | Inspect raw request, parser logs, and validation |
| `413 Content Too Large` | Total body or file exceeds server/proxy limits | Check request, part, and reverse proxy limits, and streaming setup |
| `415 Unsupported Media Type` | Endpoint expects JSON/raw binary but client sent multipart, or vice versa | Check media types supported by endpoint and actual body sent |
| `401 Unauthorized`/`403 Forbidden` | Missing authentication, missing permission, or CSRF policy | Check auth flow, session, CSRF, upload permissions |
| File saves but cannot be opened | File passed through text decoder, got truncated, or misparsed delimiter | Keep bytes intact; check size/checksum if trusted source exists |
| One of multiple files vanishes | Server reads only the first part or overwrites under same name | Read list of parts; generate distinct storage names |
| Vietnamese filename is garbled | Both sides interpret filename bytes differently | Check actual encoding and multipart header rules |
| Response is HTML instead of JSON | Proxy returned error or redirected to login page | Check status, final URL, response `Content-Type` before `JSON.parse` |
| Upload interrupted mid-way | Network drop, timeout, or exceeded limit | Clean up temp data, retry per design, and verify outcome |
| Empty file has a name | File input had no contents or 0-byte file | Distinguish absent part, empty part, and 0-byte file per contract |

**`406 Not Acceptable` and `415 Unsupported Media Type` do not mean the same thing.** `415` concerns the **request** media type/content coding unsupported by the server; `406` concerns the **response** representation requested via `Accept` if the server chooses to reject because it cannot satisfy it.

### Step-by-Step Debugging Workflow

1. Check **URL, method, and status** of the request–response.
2. Check if the **request** `Content-Type` header is `multipart/form-data; boundary=...`.
3. Verify the boundary in the header and body delimiters **match exactly**.
4. Verify each part has `Content-Disposition: form-data; name="..."`; file parts have `filename` and an appropriate media type if known.
5. Verify files are sent/saved as **bytes**, not passed through a charset decoder.
6. Check repeated part names, empty fields, size limits, reverse proxy, and multipart parser.
7. Inspect **response `Content-Type`** and redirects before decoding the response as JSON/HTML.
8. On network errors, verify whether the server completed the upload or only created a temp file; avoid unintentionally replaying resource creation.

## 16. Security When Receiving Multipart Uploads

Multipart uploads can contain fully user-controlled data: filenames, declared media types, text fields, and file bytes. Servers should apply these principles:

1. **Limit scale:** total request bytes, per-file/part size, part count, field name length, timeouts, and temp storage quota. Limits may be needed at both the proxy and application layers.
2. **Do not trust `filename`:** strip path separators, check special names, and prefer server-generated storage filenames. Never concatenate client names directly into paths outside allowed directories.
3. **Do not trust client-sent `Content-Type`:** if only PNG/JPEG are allowed, verify both byte format and actual parseability with an appropriate library; HTML `accept` is only a UI hint.
4. **Never auto-execute uploaded files:** process untrusted content with safe tools; consider content scanning, storing outside executable web roots, and configuring safe download responses.
5. **Check duplicate names and permissions:** two parts `role=user`/`role=admin` or two files with the same name can cause conflicts if the framework and business code pick different values. Enforce single vs. multiple values per field name.
6. **Protect auth and CSRF** as appropriate: multipart forms submitted by browsers with cookies may require CSRF protection if they mutate state.
7. **Clean up resources on failure:** remove temp files/incomplete streams; avoid leaving database records claiming upload success when the file was not fully written.
8. **Protect sensitive data:** use HTTPS; avoid logging full form contents, tokens, or private images into unnecessary logs/traces.

A standard multipart parser handles boundaries; **it does not replace business validation or security controls**.

## 17. Self-Check on Reading Multipart

**Scenario A.** The request header is:

```http
Content-Type: multipart/form-data; boundary=abc123
```

What are the exact part-opening delimiter and closing delimiter?

**Answer:** The opening delimiter is `--abc123`; the final delimiter is `--abc123--` (with an extra `--` at the end). The header value itself remains `abc123`.

**Scenario B.** JavaScript uses `fetch` with body `new FormData(form)` but manually adds `Content-Type: multipart/form-data`. Why might the server report an error?

**Answer:** The header lacks the actual browser-generated boundary; the server does not know how to delimit the parts. Remove the manual header and let Fetch generate it.

**Scenario C.** Two parts share `Content-Disposition: form-data; name="photos"` with two different filenames. Is the request invalid?

**Answer:** No. Multiple files for the same field can be represented as parts with the same name; the server must read a list rather than just a single file.

**Scenario D.** The overall request is `multipart/form-data`, and the file part has `Content-Type: application/pdf`. Must the **response** `Content-Type` be PDF?

**Answer:** No. The server can return `application/json` with metadata or a bodyless status, depending on the API contract.

**Scenario E.** The uploaded file is 10,000 bytes long. Can `Content-Length: 10000` be set on a multipart request that also includes a description part?

**Answer:** No. `Content-Length` must account for all bytes of the multipart body, including part headers, delimiters, CRLFs, and all parts' contents. Let the HTTP library calculate it or use proper streaming.

**Scenario F.** A part has `filename="report.pdf"` and `Content-Type: application/pdf`. Can the server treat it as a safe PDF without checking?

**Answer:** No. Both the filename and Content-Type of an upload are client-declared; the server must verify format, enforce size limits, and run business safety checks.

**Scenario G.** Why shouldn't you convert the whole multipart body to a UTF-8 `String` and find delimiters with `split`?

**Answer:** The body can contain binary bytes that are invalid UTF-8; converting to a String can corrupt bytes. Moreover, a parser must obey delimiter/CRLF syntax and resource limits, not merely search substrings.

## Key Takeaways

- **`multipart/form-data`** is the media type for **a single body made of multiple parts**, typically used to send text fields and files in the same HTTP request.
- **Boundary is required**: the value in the header must match `--boundary` delimiters in the body; the closing delimiter appends `--`.
- Each part has **`Content-Disposition: form-data; name="..."`**; file parts usually include `filename` and their own `Content-Type`.
- **The request `Content-Type`** is `multipart/form-data`, while **individual parts** and the **response** can have different media types. `Accept` only states the desired response format.
- Browser `FormData`, `fetch`, and `curl -F` should **auto-generate boundaries/headers**; avoid manual assembly unless studying the protocol or using a suitable library.
- Keep **file bytes intact**, support streaming, enforce size limits, and check filenames, media types, authentication, and potential transport errors.

### References

- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [RFC 2046 — MIME Part Two: Media Types, multipart section](https://www.rfc-editor.org/rfc/rfc2046.html)
- [RFC 9110 — HTTP Semantics: Content-Type, Content-Length, and response statuses](https://www.rfc-editor.org/rfc/rfc9110.html)
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [MDN — Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects)
- [MDN — FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData)
- [Oracle Java HTTP Client](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
