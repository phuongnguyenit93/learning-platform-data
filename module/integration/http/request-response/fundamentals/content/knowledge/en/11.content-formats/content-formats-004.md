# Binary Data and Choosing application/octet-stream

In HTTP communication, **every body is transmitted as bytes**, including JSON, HTML, and plain text. However, when developers say “binary data,” they usually mean that those bytes **are not interpreted directly as a text string**, but instead belong to a file or a byte-level structured format: images, audio, video, PDF documents, compressed archives, or an application-specific format.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. It focuses on how to identify, send, receive, and store binary data across the HTTP request–response journey; when to choose a specific media type versus `application/octet-stream`; and how headers such as `Content-Type`, `Content-Disposition`, `Content-Encoding`, `Content-Length`, `Range`, and `Accept` affect client–server handling.

## 1. What Does “Binary” Actually Mean in HTTP?

Example of a request sending JSON:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"quantity":2}
```

A JSON body sent over the network is also bytes—for example, `{` has ASCII/UTF-8 byte value `7B` (hex). The difference lies in **semantics**: `application/json` tells the receiver to decode text according to JSON rules and then run a JSON parser.

For a PNG image file, the byte sequence might start with:

```text
89 50 4E 47 0D 0A 1A 0A ...
```

That is **a hexadecimal representation of the bytes**, not the character string `"89 50 4E ..."` stored inside the file. Trying to decode a PNG image as UTF-8 and process it as text can corrupt data or lose bytes. The byte sequence must be preserved intact and handed to an appropriate image decoder.

In HTTP, the media type specifies how to interpret the representation:

| `Content-Type` header | How to interpret the body |
|---|---|
| `text/plain; charset=utf-8` | Decode bytes into plain text |
| `application/json` | Read JSON according to JSON encoding and syntax rules |
| `image/png` | Read as a PNG image |
| `application/pdf` | Read as a PDF document |
| `application/zip` | Read as a ZIP archive |
| `application/octet-stream` | Generic byte stream, **providing no specialized format** |

There is no separate “binary flag” in HTTP syntax to replace `Content-Type`. The media type and application contract tell how to interpret the bytes.

## 2. What Does `application/octet-stream` Mean?

`application/octet-stream` is a media type in the `application` group. The word **octet** denotes a group of eight bits—in this context, a **byte**. This media type indicates **arbitrary byte data** rather than asserting a specialized structure such as PNG, JSON, or PDF.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream

...arbitrary bytes...
```

The line `...arbitrary bytes...` is only an illustrative comment, **not an actual body**. The body can contain `00`, `FF`, non-printable bytes, or any sequence of bytes.

Understand precisely:

- `application/octet-stream` **does not mean the data has been encrypted, compressed, or protected**.
- It **does not reveal** whether the body is an image, PDF, ZIP, executable, or internal format.
- It **does not guarantee** that browsers will force a download instead of displaying; handling also depends on context, `Content-Disposition`, and client policy.
- It can be used when the format is **unknown**, has no registered specific media type yet, or the system intentionally exchanges bytes as opaque data.
- To understand the internal contents, the receiver still needs another contract, additional metadata, or verified recognition rules.

You can think of `application/octet-stream` as saying: **“This is a sequence of bytes; do not assume it parses as JSON, HTML, or a text format.”**

## 3. Choose a Specific Media Type or `application/octet-stream`?

The choice should first reflect **the actual format** of the representation. When known and a suitable media type exists, use the specific type.

| Case | Media type to consider | Why? |
|---|---|---|
| PNG file | `image/png` | Client knows to use a PNG decoder |
| JPEG file | `image/jpeg` | Uses JPEG image format |
| PDF document | `application/pdf` | Supports PDF viewers and processors |
| ZIP file | `application/zip` | Identifies ZIP archive format |
| MP4 file | `video/mp4` | Client knows this is MP4 video media |
| UTF-8 plain text | `text/plain; charset=utf-8` | Can be accurately decoded into characters |
| JSON data | `application/json` | Can be parsed into JSON values |
| Proprietary binary file with no agreed media type | `application/octet-stream` | Avoids assuming a standard parser |
| File of unknown type after metadata checks | `application/octet-stream` | Keeps data as generic bytes |

### Decision Flowchart

```mermaid
flowchart TD
    A["Preparing to send HTTP body"] --> B{"Is actual byte format known?"}
    B -->|Yes| C{"Is there a suitable media type?"}
    C -->|Yes| D["Use specific media type: image/png, application/pdf, ..."]
    C -->|Not yet| E["Use application/octet-stream and document contract"]
    B -->|No| F["Use application/octet-stream if sending opaque bytes"]
    D --> G["Send matching Content-Type and actual bytes"]
    E --> G
    F --> G
```

If an API intentionally designs an endpoint that accepts **an opaque blob regardless of internal format**, `application/octet-stream` is a reasonable choice even if the caller knows what the file is. However, if the system needs preview, validation, or per-file parser selection, **reliable metadata** about the format or a specialized media type is needed where appropriate.

**Do not use `application/octet-stream` merely because a body “looks complex.”** XML, JSON, PDF, and ZIP each have their own formats and media types. A JSON request with the wrong header may cause the server to return `415 Unsupported Media Type` even if the body has valid JSON syntax.

## 4. `Content-Type` Describes the Body, Not the File Extension

Consider the URL:

```http
GET /downloads/report.pdf HTTP/1.1
Host: files.example.test
Accept: application/pdf
```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf

...PDF bytes...
```

Clients should not rely **solely** on the `.pdf` extension. Common scenarios:

- A URL `/files/1234` can return `application/pdf` completely normally.
- A URL ending in `.pdf` can redirect to an HTML login page.
- A reverse proxy can return a `text/html` error body when a file does not exist.
- A file named `photo.png` might contain non-PNG bytes—a filename does not prove format.

Filename, path, and media type are three different sources of information. **Headers do not replace inspecting the actual bytes**, and byte signatures (“magic bytes”) are only one identification signal, not proof by themselves that a file is safe or valid.

### Is Using `application/octet-stream` for a PDF Wrong?

It is a generic declaration, which may be appropriate if the server intentionally returns an opaque blob for the client to download without caring about format. However, if the goal is for the client to recognize and open the PDF, `application/pdf` **communicates more accurately**. Changing the media type does not alter the file's bytes; it changes the information the receiver uses to decide how to handle them.

## 5. File Downloads: `Content-Type` and `Content-Disposition`

A file download response can use:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 1024

...1024 bytes of the PDF file...
```

Each component has a distinct role:

| Component | Meaning |
|---|---|
| `Content-Type: application/pdf` | Bytes carry PDF format |
| `Content-Disposition: attachment` | Suggests the client handle it as an attachment/download |
| `filename="report.pdf"` | Suggested filename |
| `Content-Length: 1024` | Reported content length is 1024 bytes (in this case) |

`Content-Disposition` also has an `inline` form, suggesting the content can be displayed within the current context if supported by the client. Whether a browser renders the PDF on the page or downloads it also depends on browser settings, security policies, and access context.

For an opaque blob, the response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="backup.bin"

...backup bytes...
```

When a filename contains non-ASCII characters, `Content-Disposition` can use the extended parameter syntax `filename*` per RFC 6266/RFC 5987, for example:

```http
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
```

Here `filename*` represents `báo-cáo.pdf` using UTF-8 percent-encoding; `filename` is the ASCII fallback. `filename*` is not the charset of the body.

**Security note:** filenames from responses are untrusted data. An application saving to disk must validate/sanitize the name to prevent path traversal, special device names, and overwrites outside the intended directory. The client must never let the `filename` value dictate an absolute path for writing the file.

## 6. Sending Binary Bytes in a Request

A raw byte sequence can be sent directly as the request body, for example to an API supporting uploads at a resource-identifying URI:

```http
PUT /files/abc123 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 4

[body with hex bytes: 00 FF 10 7F]
```

This is a **human-readable** illustration, not literal raw HTTP: the bracketed text describes four bytes, not characters sent over the wire. `Content-Length: 4` accurately counts the **bytes** in the body.

The server can reply:

```http
HTTP/1.1 201 Created
Location: /files/abc123
Content-Length: 0
```

This example illustrates a hypothetical API contract: the client sends four unstructured bytes that the server stores; the server creates a storage resource. `PUT` expresses the semantics of setting resource state at the URI, whereas `application/octet-stream` expresses the body format—**two distinct layers of meaning**. An application may choose `POST` or another design depending on its contract.

### Sending a File with `curl`

Assuming a file `payload.bin` exists locally:

```bash
curl -i -X PUT 'https://api.example.test/files/abc123' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload.bin
```

- `--data-binary @payload.bin` reads and sends the **raw bytes** of the file.
- `Content-Type` informs the server that the body is a generic byte stream.
- `-X PUT` selects the PUT method for the illustrative endpoint.
- `-i` shows the response headers and status.

Do not use `--data-urlencode` or turn a binary file's contents into a character string appended to the URL; such steps can alter bytes and are incompatible with a raw binary contract.

### Downloading Bytes to a File with `curl`

```bash
curl -L \
  -D response-headers.txt \
  -o downloaded.bin \
  'https://api.example.test/files/abc123'
```

`-o` writes the body to a file, avoiding printing binary bytes to the terminal. `-D` saves response headers for inspection; `-L` follows redirects if the server returns any. With real URLs, inspect the final status/headers to avoid mistakenly saving an HTML error page as `downloaded.bin`. `curl` offers additional flags to treat HTTP error statuses as failures, yet saving the file alone does not prove the data is in the right format.

The `example.test` hosts in this lesson are placeholder names, not real services to call.

## 7. How Does Raw Binary Differ from `multipart/form-data`?

If an API accepts **a body consisting of the bytes of exactly one file**, you can choose `application/octet-stream` or a specific media type for the whole body. If the client sends a form with multiple fields or multiple files in one request, `multipart/form-data` is typically used.

Concise example:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=demo123

--demo123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=utf-8

Bản sao lưu
--demo123
Content-Disposition: form-data; name="file"; filename="backup.bin"
Content-Type: application/octet-stream

[bytes of backup.bin]
--demo123--
```

The `[bytes of backup.bin]` part is still only a **placeholder**, not text to send. A real multipart message uses boundaries and CRLF line breaks per MIME formatting.

Distinguish carefully:

- `Content-Type: multipart/form-data; boundary=demo123` on the **entire request** specifies how the body is split into parts.
- `Content-Type: application/octet-stream` inside **the file part** describes that part's data.
- `Content-Disposition: form-data; name="file"; filename="backup.bin"` provides the field name and filename per multipart syntax; it is not response-level `Content-Disposition: attachment`.
- If the part is known to contain a PNG, `Content-Type: image/png` can be declared **inside that part** instead of `application/octet-stream`.
- When using a browser's `FormData` or an HTTP library, usually let the library generate `boundary`; manually setting a header with the wrong `boundary` will cause server parsing to fail.

`multipart/form-data` is **a multi-part container structure**, while `application/octet-stream` is **a media type for a generic byte sequence**. Both concepts can appear together at two different levels.

## 8. Raw Bytes, Charset, and `Content-Encoding`

Do not attach `charset=utf-8` to arbitrary binary data and force bytes into a string. `charset` is meaningful only for media types/formats that support character decoding. `application/octet-stream` defines no way to turn bytes into Unicode characters.

Consider the response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Encoding: gzip

...gzip-encoded PDF bytes...
```

`Content-Type: application/pdf` states that **the representation after content decoding** is PDF. `Content-Encoding: gzip` says the representation bytes were compressed with gzip when sent. The client must gunzip properly before processing the PDF bytes.

Conversely:

```http
Content-Type: application/gzip
```

describes **a file in gzip format** that the application may want to save as-is. These two headers have different semantics: `application/gzip` is a media type; `gzip` in `Content-Encoding` is a content coding.

| Concept | Header/example | What it indicates |
|---|---|---|
| Format | `Content-Type: application/octet-stream` | Bytes without a specialized subtype |
| Representation compression | `Content-Encoding: gzip` | Decode content coding to obtain original content bytes |
| Character encoding | `charset=utf-8` on an applicable media type | How to decode bytes to characters, not for parsing arbitrary binary |
| Content language | `Content-Language: vi` | Natural language, not encoding |
| Body length | `Content-Length` | Length in bytes per HTTP semantics, not character count |
| HTTP/1.1 framing | `Transfer-Encoding: chunked` | Transport delimiting mechanism, not a file format |

**Practical point:** `Content-Length`, when present, must match the actual bytes transmitted within the message; if `Content-Encoding` compresses the content, its size can differ from the decompressed file size. In HTTP/2 and HTTP/3, frames are handled differently from HTTP/1.1, yet body bytes and media types retain the same meaning.

## 9. When `Content-Length` Is Absent or Bytes Stream

A large file does not have to be loaded entirely into RAM before sending. The server can **stream data** incrementally. In that case:

- `Content-Length` may be known in advance and sent, or omitted depending on the protocol/transport method.
- HTTP/1.1 can use `Transfer-Encoding: chunked` when appropriate; HTTP/2 and HTTP/3 use their own framing mechanisms, not HTTP/1.1 chunked transfer coding.
- Transport “chunks” are **not** logical segments of a file or business objects; parsers/decoders must not assume each chunk is a complete record.
- The receiver must receive and assemble the byte stream accurately and handle mid-stream errors; do not read binary files using line-oriented text APIs if the contract specifies raw bytes.

Downloading a 2 GB file by buffering it all into a single `byte[]` can consume excessive memory and fail. Streaming via `InputStream` or writing directly to a file is better suited, especially when all bytes do not need simultaneous access.

Choosing streaming also separates **network errors** from **content parsing errors**: a request may receive status `200` and then drop mid-connection; successfully reading headers does not guarantee the entire file was downloaded.

## 10. Byte-Range Requests: Downloading Only Part of the Data

HTTP supports **range requests** for a client to request a byte slice of a representation, useful for resumable downloads, media players, or accessing large files.

Suppose a representation consists of eight bytes:

```text
Byte offset:  0  1  2  3  4  5  6  7
Hex value:    00 FF 10 7F 20 21 22 23
```

The client requests the first four bytes:

```http
GET /files/sample.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-3
Accept: application/octet-stream
```

The server, **if it supports and accepts the range**, can return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-3/8
Content-Length: 4

[body: bytes 00 FF 10 7F]
```

The bracketed body merely describes the four actual bytes, not a text string. How to read it:

- `Range: bytes=0-3` requests bytes at offsets 0 through 3, **inclusive on both ends**.
- `206 Partial Content` indicates the response contains only the selected part.
- `Content-Range: bytes 0-3/8` reports the returned range and the 8-byte total size of the representation.
- `Content-Length: 4` indicates the body length in the example.

A server may ignore `Range` and return **`200 OK` with the full representation**. If a range is not satisfiable, the server may return `416 Range Not Satisfiable`, accompanied by `Content-Range: bytes */8` where appropriate.

When resuming downloads or assembling segments, verify the status, `Content-Range`, byte order, and **the same resource version**. `ETag` or `If-Range` can help determine whether the resource changed between reads. Do not blindly see `206` and write the slice at offset 0 as a complete file.

If the representation has `Content-Encoding`, byte ranges apply to the **content-encoded** representation per HTTP semantics; do not arbitrarily use offsets on the decompressed file to deduce transport byte ranges.

### Caching and Re-Downloading

Binary files can also be cached using `Cache-Control`, `ETag`, and HTTP caching rules. A conditional request such as `If-None-Match` can receive `304 Not Modified`; this response **has no body** and allows reusing the cached representation when conditions hold.

Do not mistake `ETag` for a security checksum: an ETag is a server-chosen **validator**, and should not be assumed to be SHA-256 or proof that the file was not maliciously altered.

## 11. Status Codes When Sending or Receiving Binary Data

| Status | Typical context | What the client should do |
|---|---|---|
| `200 OK` | Full representation download | Check `Content-Type`, body, and saving rules |
| `201 Created` | New file created via upload | Read `Location`/metadata if present, per contract |
| `204 No Content` | Update succeeded with no returned body | Do not try to write a file or parse JSON from an empty body |
| `206 Partial Content` | Returns a byte slice per Range | Verify `Content-Range` before assembling file |
| `302 Found`, `307 Temporary Redirect`, `308 Permanent Redirect` | Redirects to another URL | Check redirect, method, and body-resending policy |
| `304 Not Modified` | Cache validator confirms held copy | Do not expect a new file body |
| `400 Bad Request` | Malformed upload request or other invalid condition | Read actual error body format |
| `406 Not Acceptable` | Server cannot provide a representation matching `Accept` and chooses to return 406 | Check media types supported by the server |
| `413 Content Too Large` | Request payload exceeds server acceptance limit | Reduce size or use an appropriate upload mechanism |
| `415 Unsupported Media Type` | Server does not support the request's media type/content coding | Check `Content-Type` and upload body |
| `416 Range Not Satisfiable` | Byte range is not satisfiable | Check valid size and range |
| `5xx` | Server/proxy error | Inspect status and error body, which may be HTML/JSON instead of binary |

An error response can return a body in **a different media type** than the file the application expected. For instance, a server returns `502 Bad Gateway` with `text/html`. If the client blindly saves the body to `download.pdf` and ignores the status, the user ends up with a “PDF file” that actually contains an HTML error page.

Redirects during uploads must be handled carefully: some redirect codes have rules that change the client's method; `307` and `308` are defined to preserve the method during automatic redirects. Re-uploading a large body also requires a replayable data source and an appropriate authentication policy.

## 12. Using Java HTTP Client to Receive Binary Files

Java 11+ example downloading a blob to a file. This intentionally uses `BodyHandlers.ofInputStream()` to keep data as bytes and check the status before writing the file:

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Locale;

public class BinaryDownload {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/files/abc123"))
            .header("Accept", "application/octet-stream")
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream()
        );

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                    "Unexpected HTTP status: " + response.statusCode()
                );
            }

            String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .toLowerCase(Locale.ROOT);

            if (!contentType.split(";", 2)[0].trim()
                    .equals("application/octet-stream")) {
                throw new IllegalStateException(
                    "Unexpected Content-Type: " + contentType
                );
            }

            Path destination = Path.of("downloaded.bin");
            long bytesWritten = Files.copy(
                body,
                destination,
                StandardCopyOption.REPLACE_EXISTING
            );

            System.out.println("Downloaded bytes: " + bytesWritten);
        }
    }
}
```

The example checks for status `200` because the program expects **the complete file**. A `206` response requires separate byte-range handling logic; a `204` response has no data to download. `api.example.test` is illustrative; replace it with a real endpoint and adjust the media type per the contract.

This handles bytes much more safely than:

```java
// DO NOT do this with arbitrary binary data:
String text = new String(binaryBytes, java.nio.charset.StandardCharsets.UTF_8);
byte[] changed = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

Bytes that are not valid UTF-8 text can be replaced with the Unicode replacement character and re-encoded, making the resulting bytes differ from the original. For binary files, keep `byte[]`, `InputStream`, `OutputStream`, or appropriate file APIs instead of forcing them into a string.

### Sending a File with Java

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

public class BinaryUpload {
    public static void main(String[] args) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/files/abc123"))
            .header("Content-Type", "application/octet-stream")
            .PUT(HttpRequest.BodyPublishers.ofFile(Path.of("payload.bin")))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Upload HTTP status: " + response.statusCode());
    }
}
```

`BodyPublishers.ofFile` sends the raw bytes from the file; `Content-Type` must be declared explicitly per the endpoint. `BodyHandlers.discarding()` discards the response body, suitable for an example needing only the status; real applications must handle errors and returned metadata per the contract.

### When to Use `ofByteArray`?

`BodyHandlers.ofByteArray()` is simple when the file is small and all bytes need to be processed in memory. For large files, `ofInputStream()` or `ofFile(...)` reduces the need to hold all data in RAM. Factor in maximum allowed size, storage limits, transfer timeouts, and system retry policies.

## 13. Validating File Format and Security

**Never unconditionally trust the `Content-Type` declared by an uploading client.** A sender can intentionally or accidentally set:

```http
Content-Type: image/png
```

yet send non-PNG bytes. Nor does the filename `image.png` prove the contents are PNG. To accept files safely:

1. **Limit sizes** of requests and files, multipart part counts, transfer durations, and storage quotas.
2. **Allowlist file types** suited to business needs; check declared media type, format markers, and actually parse with a safe parser/library if needed.
3. **Do not rely solely on “magic bytes.”** A matching prefix does not prove the entire file is valid, and files can be crafted to admit multiple interpretations.
4. **Store files in a controlled directory** and generate server-managed filenames; do not concatenate user-provided `filename` values directly into storage paths.
5. **Never auto-execute** newly uploaded or downloaded content. For file types capable of running code or containing active content, apply system security policies.
6. **Verify integrity** when required by the application, such as comparing SHA-256 against an expected value from a trusted source; do not treat `Content-Length` or `ETag` as a cryptographic checksum.
7. **Configure responses properly** when serving user-uploaded content: accurate media type, `Content-Disposition` when downloading is intended, and `X-Content-Type-Options: nosniff` in browser contexts to limit content-type sniffing.

`application/octet-stream` can help clients avoid immediately interpreting data as a known text format, yet it **does not neutralize content risks on its own** and does not replace upload/download controls.

## 14. Troubleshooting Scenarios

### Scenario A: Download Produces a Corrupted File

The client calls `GET /reports/42`, saves it as `report.pdf`, but the PDF viewer reports an error. The actual response was:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"authentication required"}
```

**Resolution:** check status and `Content-Type` before writing the file. The server returned JSON error details; naming the file `.pdf` does not turn the content into a PDF.

### Scenario B: Server Rejects Upload

```http
PUT /images/17 HTTP/1.1
Content-Type: application/octet-stream

...PNG bytes...
```

The endpoint only accepts `image/png` and returns `415 Unsupported Media Type`. The fix is to **declare the right media type if the actual bytes are PNG and the contract requires PNG**. Do not change the header to `image/png` if the actual data is not PNG.

### Scenario C: Saved File Has the Wrong Size

The server reports a 500,000-byte body; the client uses an API that reads the file as UTF-8 text and writes it back out. The new file has a different byte count and cannot be opened.

**Possible cause:** binary data went through character decoding and re-encoding, altering bytes that were invalid UTF-8. Fix by using a byte stream, then verify size and checksum if a trusted value is available.

### Scenario D: Resumed Download Loses the Beginning

The client sends `Range: bytes=1000-` and receives `206 Partial Content`, then overwrites the existing file with the new body instead of appending at the right position.

**Resolution:** check `Content-Range` and validators, write at the right offset, track which ranges are already present, and only combine segments belonging to the same representation version.

### Scenario E: Browser Does Not Download the File as Expected

The server returns `Content-Type: application/octet-stream`, yet a browser or app still displays or sniffs it in its own way.

**Resolution:** inspect how the resource is used, `Content-Disposition: attachment`, browser policies, and security requirements. Setting `octet-stream` alone is not an absolute guarantee of download behavior.

## 15. Self-Check Exercises

**Question 1.** An endpoint returns PNG file bytes and can declare `image/png`. Should it default to `application/octet-stream` because PNG is binary?

**Answer:** No need. `image/png` communicates the format more accurately if it truly is a PNG and clients need to identify it. `application/octet-stream` is for generic bytes or contracts that intentionally treat data as opaque.

**Question 2.** Does `Content-Type: application/octet-stream; charset=utf-8` make an arbitrary body become UTF-8 text?

**Answer:** No. `octet-stream` has no charset semantics for decoding arbitrary bytes; adding a parameter cannot convert the content.

**Question 3.** A response has `Content-Type: application/pdf` and `Content-Encoding: gzip`. What should the receiver do before passing data to a PDF viewer?

**Answer:** Decode the gzip content coding (if the HTTP layer has not already decoded it) to obtain the PDF bytes, then process them per the PDF media type.

**Question 4.** A `multipart/form-data` request has a file part with `Content-Type: application/octet-stream`. What is the media type of **the entire request**?

**Answer:** `multipart/form-data` with the `boundary` parameter. `application/octet-stream` describes only the file part's content.

**Question 5.** A response to `Range: bytes=0-3` has status `206` and `Content-Range: bytes 0-3/8`. Can the body be treated as a complete file?

**Answer:** No. The body contains only four bytes of an eight-byte representation; the remaining ranges must be fetched if the complete file is needed.

**Question 6.** The server sends `Content-Disposition: attachment; filename="report.pdf"` but `Content-Type: text/html` and the body is an error page. Should it be saved as a PDF?

**Answer:** No. Check the status, media type, and actual body first. The suggested filename does not prove the body is a PDF.

## Key Takeaways

- **All HTTP bodies are bytes**; “binary” emphasizes preserving bytes and processing them with the proper parser, without forcing every body into a text string.
- **`application/octet-stream`** describes generic bytes, suited when the format is unknown or you do not want to commit to a specialized format. When you clearly know it is PNG, PDF, ZIP, JSON…, prefer the accurate media type when the contract needs that information.
- **`Content-Type`** describes the content type; **`Content-Disposition`** suggests display/download handling and filename; **`Content-Encoding`** describes content coding; **`Content-Length`** measures bytes, not character count.
- When uploading or downloading, inspect **status code, headers, and actual bytes**; distinguish a full file `200` from a partial file `206`, and do not confuse `204`/`304` with responses that carry a body.
- Use **byte streams** for large binary data, and check size, integrity, and file safety according to the application contract.

### References

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Range, Content-Range, and status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: validators and caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 2046 — Multipurpose Internet Mail Extensions (MIME) Part Two: Media Types, `4.5.1 application/octet-stream](https://www.rfc-editor.org/rfc/rfc2046.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 6266 — Use of the Content-Disposition Header Field in HTTP](https://www.rfc-editor.org/rfc/rfc6266.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml)
