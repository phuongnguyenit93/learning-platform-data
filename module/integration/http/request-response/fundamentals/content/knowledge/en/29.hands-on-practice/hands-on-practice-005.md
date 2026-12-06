# Sending JSON, Forms, and Multipart Requests and Observing Content-Type

Three `POST` requests all sending the name `Lan` and city `Hồ Chí Minh` can carry **three completely different body formats**: JSON, URL-encoded form, or multipart. Having the same URI and method does not guarantee the server interprets the body the same way. What decides this is the **request's `Content-Type`**, the actual bytes encoded in that format, and the contract accepted by the endpoint.

For example:

- **JSON:** `Content-Type: application/json`; body like `{"name":"Lan","city":"Hồ Chí Minh"}`.
- **Form URL-encoded:** `Content-Type: application/x-www-form-urlencoded`; body like `name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh`.
- **Multipart:** `Content-Type: multipart/form-data; boundary=...`; body made of **multiple parts**, each with `Content-Disposition` and optionally its own `Content-Type`, very convenient for sending files alongside form fields.

This lesson belongs to the **Hands-On Practice** chapter of the HTTP request–response fundamentals module. We will run a small HTTP server on loopback, send all three body types using `curl`, Java 11+ `HttpClient`, and (optionally) browser forms, then **compare raw requests, statuses, headers, body bytes, and framing**. These skills connect directly to URLs, methods, content negotiation, caching, redirects, HTTP/1.1–HTTP/3, and transport errors.

**Key takeaway right away:** `Content-Type` **describes the representation data in a request or response**, whereas `Accept` **indicates which response representation types the client accepts/prefers**. Do not set `Accept: application/json` and expect your uploaded body to turn into JSON.

## 1. Objectives, Environment, and Deliverables

After this lesson, you will be able to:

1. Send the **same logical data** via three different body formats and compare their bytes.
2. Identify the overall `Content-Type` and, for multipart, distinguish the `Content-Type` **of each part**.
3. Read `Content-Length`, the `CRLFCRLF` header/body terminator, percent-encoding, `boundary`, and `Content-Disposition` accurately.
4. Use `curl` or Java `HttpClient` to send JSON, URL-encoded forms, and multipart payloads and observe responses.
5. Understand how browsers automatically construct `multipart/form-data; boundary=...` when using `FormData` or HTML forms with `enctype`.
6. Distinguish **`400`, `405`, `413`, `415`** errors from authentication, CORS, and transport errors.
7. Explain how to choose a media type based on the API contract rather than guessing from filenames or form fields.

**Prerequisites:** JDK 11 or newer, terminal with `curl`, free local port `8095`; a browser with DevTools if testing HTML forms. No Maven, Gradle, database, or external Internet services are needed.

**Deliverables:** A trace table for all three POSTs showing method/URL/`Content-Type`/`Content-Length` header/body bytes/status; one Mermaid diagram; a comparison of multipart boundaries and part headers; exercise answers and rubric self-assessment.

**Safety:** Send only **dummy data** to `http://127.0.0.1:8095/inspect`. The lab code intentionally echoes back the body for learning, so **never send passwords, tokens, cookies, or real files with personal information**. This is not a production upload server.

## 2. Choosing a Body Format by Purpose

| Property | JSON | Form URL-encoded | Multipart form-data |
| --- | --- | --- | --- |
| Top-level `Content-Type` | `application/json` | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=...` |
| Body | JSON text | Encoded string of name/value pairs | Multiple parts separated by boundary |
| Nested structured data | Native: objects, arrays, numbers, booleans | Mostly text name/value pairs; nested conventions depend on API | Multiple fields and files; per-part structure depends on API |
| Binary files | Requires custom encoding/embedding, e.g., Base64, adding overhead | Unsuitable for typical binary file uploads | Suitable for files, including raw binary bytes |
| Browser HTML form | Not a traditional HTML form enctype | **Default** for `method="post"` | Used with `enctype="multipart/form-data"` |
| Requires boundary? | No | No | **Yes** for multipart |
| Field name | JSON property | Form name | `Content-Disposition: form-data; name="..."` in each part |
| File part MIME type | No default part concept | No parts | Can specify a per-part `Content-Type` for file parts |

**No single format is always best.** JSON fits structured data exchange APIs; URL-encoded forms fit simple text forms; multipart fits mixing files and form fields. **The server must support the chosen media type**. Changing `Content-Type` while leaving bytes in another format violates the request contract.

### 2.1. Three Requests, Same URL, Different Bodies

All three will be sent to:

```text
POST http://127.0.0.1:8095/inspect
```

| Request | Method | Request Target (HTTP/1.1 Origin-Form) | Logical Body |
| --- | --- | --- | --- |
| 1 — JSON | `POST` | `/inspect` | Name and city |
| 2 — Form | `POST` | `/inspect` | Name and city |
| 3 — Multipart | `POST` | `/inspect` | Name field and a small text file |

In this lesson, the three POSTs are **three independent experiments**; the server merely echoes received metadata and **creates no new resource**. Thus the lab's success response is **`200 OK`**, not `201 Created`. A real resource-creating API may choose `201` and `Location` upon success.

## 3. Inspecting the HTTP/1.1 Shape Before Sending a Body

A typical HTTP/1.1 request looks like:

```text
request-line\r\n
Header-Name: value\r\n
Header-Name: value\r\n
\r\n
[body bytes]
```

The `\r\n` notation in examples is **CRLF**, two bytes `0D 0A` on the wire. The blank line after headers terminates the header section; **`Content-Length`, if present, counts body bytes, excluding request-line, header fields, and CRLFCRLF**.

With method `POST`, path `/inspect`, and the loopback server:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/json
Content-Length: 38

{"name":"Lan","city":"Hồ Chí Minh"}
```

The JSON body in the example has **35 Java String UTF-16 code units** but **38 UTF-8 bytes**. The difference comes from `ồ` and `í`. In a complete HTTP/1.1 message with a body, length must be determined properly per framing rules; `curl`/`HttpClient` automatically apply suitable framing when used normally.

### 3.1. Four Things Not to Confuse

| What You Are Looking At | Concrete Example | What It Is Not |
| --- | --- | --- |
| Request line | `POST /inspect HTTP/1.1` | Full URL string with fragment |
| `Host` | `127.0.0.1:8095` | A form field or JSON property |
| `Content-Type` | `application/json` | Automatic parser name for every API |
| Body | `{"name":"Lan","city":"Hồ Chí Minh"}` | An HTTP header |

Any query in the URL remains part of the request target, **distinct from** a form body. Fragments after `#` belong on the client side and are **not** sent in the HTTP request target. An endpoint may read both query and body, but those two data sources do not automatically merge into one.

## 4. Java 11+ Lab Server: Echoing Content-Type and Received Byte Count

Create `ContentTypeLabServer.java` in **your local study directory**. The server accepts only `POST /inspect`, reads up to **8 KiB** of body, performs a basic top-level media type check, and returns **`text/plain`** with observed details. It **does not parse JSON, form fields, or multipart parts into business objects**; this is a request inspection tool, not a real application backend.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class ContentTypeLabServer {
    private static final int LIMIT = 8192;

    static void reply(HttpExchange x, int status, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, data.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(data);
        }
    }

    static boolean hasBoundaryParameter(String contentType) {
        // Basic presence check only, NOT a full MIME parser.
        for (String parameter : contentType.split(";")) {
            String item = parameter.trim();
            if (item.toLowerCase(Locale.ROOT).startsWith("boundary=")) {
                String value = item.substring("boundary=".length()).trim();
                if (value.startsWith("\"") && value.endsWith("\"")
                        && value.length() >= 2) {
                    value = value.substring(1, value.length() - 1);
                }
                return !value.isEmpty();
            }
        }
        return false;
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            if (!"/inspect".equals(x.getRequestURI().getPath())) {
                reply(x, 404, "Unknown path");
                return;
            }
            if (!"POST".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "POST");
                reply(x, 405, "Use POST");
                return;
            }

            String contentType = x.getRequestHeaders()
                    .getFirst("Content-Type");
            if (contentType == null) {
                reply(x, 415, "Content-Type required for this lab");
                return;
            }

            String mediaType = contentType.split(";", 2)[0]
                    .trim().toLowerCase(Locale.ROOT);
            boolean supported = mediaType.equals("application/json")
                    || mediaType.equals(
                            "application/x-www-form-urlencoded")
                    || mediaType.equals("multipart/form-data");
            if (!supported) {
                reply(x, 415, "Unsupported Content-Type: " + mediaType);
                return;
            }
            if (mediaType.equals("multipart/form-data")
                    && !hasBoundaryParameter(contentType)) {
                reply(x, 400, "Missing multipart boundary parameter");
                return;
            }

            byte[] bytes = x.getRequestBody().readNBytes(LIMIT + 1);
            if (bytes.length > LIMIT) {
                reply(x, 413, "Body exceeds 8 KiB lab limit");
                return;
            }

            // Illustrates text/ASCII only; binary file bytes may not
            // render properly when decoded as UTF-8.
            String preview = new String(bytes, StandardCharsets.UTF_8)
                    .replace("\r", "\\r")
                    .replace("\n", "\\n\n");
            if (preview.length() > 800) {
                preview = preview.substring(0, 800) + "...[truncated]";
            }

            String report = "method=" + x.getRequestMethod()
                    + "\npath=" + x.getRequestURI().getRawPath()
                    + "\nContent-Type=" + contentType
                    + "\nContent-Length header=" + x.getRequestHeaders()
                            .getFirst("Content-Length")
                    + "\nTransfer-Encoding header=" + x.getRequestHeaders()
                            .getFirst("Transfer-Encoding")
                    + "\nactual body bytes=" + bytes.length
                    + "\nUTF-8 preview (not a full parser):\n" + preview;
            System.out.println("POST /inspect, body bytes=" + bytes.length);
            reply(x, 200, report);
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8095), 0);
        server.createContext("/", ContentTypeLabServer::handle);
        server.start();
        System.out.println("Lab: http://127.0.0.1:8095/inspect");
    }
}
```

### 4.1. Limitations to State Explicitly

- The server only **checks the top-level media type superficially**. Invalid JSON with an `application/json` header can still get `200` because it **does not actually parse JSON**.
- For multipart, the code only checks whether a `boundary` parameter exists; it **does not verify whether that boundary matches delimiters in the body**, nor does it parse files or field names.
- The server caps total body size at **8192 bytes**, but provides no per-field/file limits, malware scanning, path traversal protection, invalid encoding checks, or sender authentication.
- The echo response can include sent request data. **Use dummy data only**—do not send secrets or real files.
- An HTTP client may use `Transfer-Encoding: chunked` instead of `Content-Length`. Even then, the server measures the byte count of the **content after the HTTP stack removes framing**.

Do not use this program as a production upload endpoint.

## 5. Starting the Server and Verifying Connectivity

In the first terminal, inside the directory containing the file:

```bash
javac --add-modules jdk.httpserver ContentTypeLabServer.java
java --add-modules jdk.httpserver ContentTypeLabServer
```

The server listens at `127.0.0.1:8095`, plaintext HTTP over TCP; **there is no TLS**, and the URL uses a loopback IP so no hostname DNS query over the network is needed.

In the second terminal, you will run `curl` commands. If the port is occupied, change `8095` **consistently** across the server, `curl` commands, and Java client. Stop the server by terminating the program in its terminal.

Try `GET` on the POST-only endpoint:

```bash
curl --http1.1 -i http://127.0.0.1:8095/inspect
```

Expect **`405 Method Not Allowed`** with `Allow: POST`, because the endpoint only handles `POST`. This verifies the server is running and is **not yet** one of the three body-sending experiments.

If you see **connection refused**, no connection was established to an appropriate listener; **do not write in your report that the server returned `503` or `415`** when no actual HTTP response arrived.

## 6. Experiment A: POST JSON and Observe application/json

First, send two properties via JSON:

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/plain' \
  --data-binary '{"name":"Lan","city":"Hồ Chí Minh"}' \
  http://127.0.0.1:8095/inspect
```

`--data-binary` preserves the argument's exact bytes (unlike some options that strip newlines). With the sample UTF-8 string, the body is **38 bytes**. `curl` automatically chooses method POST when `--data-binary` is used; `-X POST` is unnecessary.

**Illustrative HTTP/1.1 request (additional headers may be added automatically by curl):**

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/json
Accept: text/plain
Content-Length: 38

{"name":"Lan","city":"Hồ Chí Minh"}
```

**The lab response may be `200 OK`, Content-Type `text/plain; charset=utf-8`**, with a report like:

```text
method=POST
path=/inspect
Content-Type=application/json
Content-Length header=38
Transfer-Encoding header=null
actual body bytes=38
UTF-8 preview (not a full parser):
{"name":"Lan","city":"Hồ Chí Minh"}
```

This is an **expected sample output**, not results run on your machine. If your terminal or OS sends a non-UTF-8 encoding, the byte count may differ; measure from your trace/server rather than altering numbers to match the sample.

### 6.1. What Does JSON Mean to the Application?

```json
{"name":"Lan","city":"Hồ Chí Minh"}
```

JSON is an object with two string properties. When a **server actually parses JSON**, it can read the properties per the API contract, validate the schema, authenticate data, and return an appropriate status. HTTP itself only knows this is **representation data described by `Content-Type`**. HTTP does not know what geographical meaning the `city` property has.

**Standards note:** JSON exchanged between systems should be encoded in **UTF-8** per RFC 8259. `application/json` does not define an effective `charset` parameter the way many `text/*` types do. In the lab, we set `application/json` and send UTF-8; there is no need to add a charset parameter for JSON to be valid.

### 6.2. Changing Content-Type Without Changing the Body

If you send **the same JSON bytes** labeled as:

```http
Content-Type: application/x-www-form-urlencoded
```

a normal form parser will fail to interpret that JSON as the two expected name/value pairs. **Changing the media type label does not convert the data**. The lesson's echo server may still return 200 because it does not parse—this is a **demo limitation**, not proof the request has valid business meaning.

## 7. Experiment B: POST URL-Encoded Form

A URL-encoded form places **name/value pairs** in the request body, for example:

```text
name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

The raw body here **consists solely of ASCII characters**, totaling **38 bytes**; when decoded per form-urlencoded and UTF-8 rules, the `city` value is `Hồ Chí Minh`.

Send an exact verifiable string:

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-raw 'name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh' \
  http://127.0.0.1:8095/inspect
```

Illustrative raw HTTP/1.1 request:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/x-www-form-urlencoded
Content-Length: 38

name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

The server may reply:

```text
method=POST
path=/inspect
Content-Type=application/x-www-form-urlencoded
Content-Length header=38
actual body bytes=38
UTF-8 preview (not a full parser):
name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

The server **only echoes the raw body** and does not decode it to `Hồ Chí Minh`. When a framework has a form parser, it typically exposes the parameters with decoded values.

### 7.1. `+`, `%20`, and `%2B`

In `application/x-www-form-urlencoded` convention:

| Raw Form Value | After Form-Decode | Meaning |
| --- | --- | --- |
| `Ho+Chi+Minh` | `Ho Chi Minh` | `+` represents a space |
| `Ho%20Chi%20Minh` | `Ho Chi Minh` | `%20` represents a space byte |
| `A%2BB` | `A+B` | `%2B` is a literal plus sign |
| `H%E1%BB%93+Ch%C3%AD+Minh` | `Hồ Chí Minh` | Percent-encoded UTF-8 bytes alongside `+` |

**Do not apply the "`+` becomes space" rule to every URI component.** It belongs to form-urlencoded parsing; in general URI syntax, `+` can be a literal data character. Also never auto-decode `%2F` in a path before a router determines path segments.

### 7.2. Having curl Encode Unencoded Data

You can let curl encode a value:

```bash
curl --http1.1 -i \
  --data-urlencode 'name=Lan' \
  --data-urlencode 'city=Hồ Chí Minh' \
  http://127.0.0.1:8095/inspect
```

`--data-urlencode` builds a URL-encoded form body. **How spaces are encoded may differ** from the `+` example (for instance `%20`), yet when decoded under the same rules the value remains equivalent. Read actual raw bytes rather than insisting a client pick one specific escape style.

### 7.3. Form POST Differs from Query GET

```http
GET /inspect?name=Lan&city=Ho+Chi+Minh HTTP/1.1
Host: 127.0.0.1:8095

```

This is a **query in the request target**, not a form **POST body**. It may look like a form-urlencoded string, yet **both location and method differ**. In the lab, `GET /inspect` is rejected with `405`, even if the query has the same parameters as the POST.

## 8. Experiment C: multipart/form-data Containing Text and a File

Multipart splits the body into **multiple parts**. Each part has its own metadata; parts are separated by **delimiters formed from the boundary** declared in the top-level `Content-Type`.

First, in **your lab directory**, create a file containing only demo text:

```bash
printf 'HELLO' > hello.txt
```

The sample file has **5 ASCII bytes**, with no trailing newline. On PowerShell, file-creation commands may append newlines or choose another encoding; check the size yourself if using a different tool.

Send a text field and a file:

```bash
curl --http1.1 -i -v \
  -F 'name=Lan' \
  -F 'file=@hello.txt;type=text/plain' \
  http://127.0.0.1:8095/inspect
```

**Do not manually add a `Content-Type: multipart/form-data` header to this curl command.** With `-F`, curl generates a `boundary` and a matching header for the body. If you manually specify a header missing or mismatching the boundary, the server cannot locate real part boundaries.

The lab response may show:

```text
method=POST
path=/inspect
Content-Type=multipart/form-data; boundary=------------------------...
Content-Length header=...
actual body bytes=...
UTF-8 preview (not a full parser):
--------------------------...
Content-Disposition: form-data; name="name"
...
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain
...
HELLO
...
```

**The `...` ellipses represent omitted portions, not actual bytes.** The boundary generated by curl can change on every run; `Content-Length` also depends on the boundary, filename, file bytes, and actual CRLFs.

### 8.1. A Fixed Multipart Body for Exact Counting

To understand the format, inspect **a manually constructed request**, not byte-for-byte output from curl above:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: multipart/form-data; boundary=LabBoundary123
Content-Length: 210

--LabBoundary123
Content-Disposition: form-data; name="name"

Lan
--LabBoundary123
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

HELLO
--LabBoundary123--
```

**To total exactly 210 body bytes**, every line in the multipart section above must end with **CRLF**, including the closing delimiter line `--LabBoundary123--`; the file part content is **exactly the 5 bytes `HELLO`** with no internal newline. Markdown rendering only displays line breaks and is not a wire dump guaranteeing CRLF.

### 8.2. Reading the Structure of Each Part

| Part | Sample | Meaning |
| --- | --- | --- |
| Top-level Content-Type | `multipart/form-data; boundary=LabBoundary123` | Announces the boundary so the recipient can split parts |
| Opening delimiter | `--LabBoundary123` | **Two hyphens** prepended to the boundary value |
| Text part header | `Content-Disposition: form-data; name="name"` | Field name is `name` |
| Blank line inside part | CRLFCRLF | Ends part headers, starts part body |
| Text part body | `Lan` | Field value |
| File part header | `Content-Disposition: form-data; name="file"; filename="hello.txt"` | Field `file`, client-supplied filename |
| File part Content-Type | `text/plain` | Media type **for the file part only** |
| File part body | `HELLO` | The 5 bytes of the demo file |
| Closing delimiter | `--LabBoundary123--` | Two `--` **after** the boundary mark the end of multipart |

**Content-Type at the two layers is not the same:** `multipart/form-data` describes the **entire request body**, whereas `text/plain` describes **one part**. To send a JSON file part, it can have its own `Content-Type: application/json`, while the entire request remains multipart if packaged that way.

### 8.3. A 5-Byte File Does Not Mean Content-Length Is Only 5

In the fixed example:

- File part body `HELLO`: **5 bytes**.
- Text part body `Lan`: **3 bytes**.
- Total multipart message content including **delimiters, per-part headers, CRLFs, and both part bodies**: **210 bytes**.

Thus `Content-Length: 210` is the length of the **entire multipart body**, **not** the uploaded file size or form field character count.

### 8.4. Why Must the Boundary Match?

If the top-level header declares `boundary=ABC` while the body uses `--XYZ`, a proper multipart parser will fail to locate boundaries per the declared format. Parse errors such as **`400 Bad Request`** may occur depending on the API.

**This lesson's echo server only checks for the presence of the boundary parameter, without verifying actual delimiters**. Therefore it may return 200 for a malformed multipart request; that is **not** proof that a production multipart parser would accept it.

## 9. Comparing Raw Bytes Across the Three Experiments

| Item | JSON | Form URL-Encoded | Fixed Multipart |
| --- | --- | --- | --- |
| Request line | `POST /inspect HTTP/1.1` | Same | Same |
| Host | `127.0.0.1:8095` | Same | Same |
| Top-level Content-Type | `application/json` | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=LabBoundary123` |
| Readable body | JSON object | Encoded key-value pairs | Parts with delimiters and part headers |
| Example body byte count | **38** | **38** | **210** |
| Has per-part Content-Disposition? | No | No | **Yes** |
| Has filename? | Not by default | Not by default | Can be present on file parts |
| Can send raw binary directly? | Not in pure JSON syntax | Unsuitable | **Yes**, in file parts |
| Does request Content-Length count outermost headers? | **No** | **No** | **No**, counts only bytes of whole multipart body |

**The matching 38 bytes for JSON and form is a coincidence of the sample data.** Do not infer that both encodings always produce equal sizes.

### 9.1. A Single Request Does Not Have Three Formats Simultaneously

If the outermost body is `multipart/form-data`, you can put **a JSON part** inside it, yet it **remains a multipart request** with boundaries and per-part headers. Never set two incompatible top-level `Content-Type` headers expecting the server to auto-select a parser. Use **one media type matching the entire request body**.

## 10. Unicode, Content-Length, and Transfer Framing

These three numbers are not the same:

1. **Character count** displayed when reading text.
2. **Byte count** after UTF-8 encoding.
3. **Wire byte count**, which may include framing like chunk sizes, CRLFs, TLS record overhead, or HTTP/2/3 frames.

With JSON:

```json
{"name":"Lan","city":"Hồ Chí Minh"}
```

That string has **35 UTF-16 code units** but **38 UTF-8 bytes**. With URL-encoded form:

```text
name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

the entire body is ASCII at **38 bytes**. With fixed multipart, the **210-byte** body includes delimiters and part headers.

### 10.1. Verifying Bytes with Java

```java
import java.nio.charset.StandardCharsets;

String json = "{\"name\":\"Lan\",\"city\":\"Hồ Chí Minh\"}";
String form = "name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh";

System.out.println(json.length()); // 35 UTF-16 code units
System.out.println(json.getBytes(StandardCharsets.UTF_8).length); // 38
System.out.println(form.getBytes(StandardCharsets.UTF_8).length); // 38
```

**Do not use `String.length()` as `Content-Length` for Unicode text**.

### 10.2. Chunked Differs from Multipart Boundary

In HTTP/1.1:

- `Content-Length`, when present and valid, specifies the **content byte count**.
- `Transfer-Encoding: chunked` is a way to **frame a message on a connection**, using hex chunk sizes and a 0-sized terminating chunk.
- `multipart/form-data; boundary=...` is the **structure of the representation content**, not an HTTP chunk framing mechanism.

Multipart **can still be transported using chunked transfer coding**; the server decodes chunked framing to obtain the **multipart content**, and then a multipart parser uses the **boundary** to split it into parts. A sender **must not** send `Content-Length` in the same message containing `Transfer-Encoding` per HTTP/1.1 rules.

HTTP/2 and HTTP/3 **do not use Transfer-Encoding: chunked** to frame DATA frames, yet multipart **still keeps its boundary inside the representation data**.

## 11. Java 11+ HttpClient Sending Three Content-Types to the Same Endpoint

Create `ContentTypeLabClient.java` in the lab directory. The code uses `java.net.http.HttpClient`, `URLEncoder` to build the form body, and `BodyPublishers.ofByteArrays` to assemble multipart with a **fixed boundary for learning purposes**.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class ContentTypeLabClient {
    static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    static void post(HttpClient client, URI uri, String type,
            HttpRequest.BodyPublisher body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .version(HttpClient.Version.HTTP_1_1)
                .header("Content-Type", type)
                .header("Accept", "text/plain")
                .POST(body)
                .build();
        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("\n--- " + type + " ---");
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Response Content-Type: "
                + response.headers().firstValue("Content-Type")
                        .orElse("(absent)"));
        System.out.println(response.body());
    }

    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://127.0.0.1:8095/inspect");
        HttpClient client = HttpClient.newHttpClient();

        // A. JSON: Unicode data, UTF-8 body.
        String json = "{\"name\":\"Lan\",\"city\":\"Hồ Chí Minh\"}";
        System.out.println("JSON body bytes: " + utf8(json).length);
        post(client, uri, "application/json",
                HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8));

        // B. Form URL-encoded; URLEncoder uses '+' for space.
        String form = "name=" + URLEncoder.encode(
                "Lan", StandardCharsets.UTF_8)
                + "&city=" + URLEncoder.encode(
                        "Hồ Chí Minh", StandardCharsets.UTF_8);
        System.out.println("Form body: " + form);
        System.out.println("Form body bytes: " + utf8(form).length);
        post(client, uri, "application/x-www-form-urlencoded",
                HttpRequest.BodyPublishers.ofString(
                        form, StandardCharsets.UTF_8));

        // C. Multipart form-data with a text field and dummy file.
        String boundary = "LabBoundary123";
        List<byte[]> parts = List.of(
                utf8("--" + boundary + "\r\n"
                        + "Content-Disposition: form-data; name=\"name\"\r\n"
                        + "\r\nLan\r\n"),
                utf8("--" + boundary + "\r\n"
                        + "Content-Disposition: form-data; name=\"file\";"
                        + " filename=\"hello.txt\"\r\n"
                        + "Content-Type: text/plain\r\n\r\n"),
                utf8("HELLO"),
                utf8("\r\n--" + boundary + "--\r\n")
        );
        int total = parts.stream().mapToInt(p -> p.length).sum();
        System.out.println("Multipart body bytes: " + total);
        post(client, uri, "multipart/form-data; boundary=" + boundary,
                HttpRequest.BodyPublishers.ofByteArrays(parts));
    }
}
```

Compile and run in a new terminal while the server is running:

```bash
javac ContentTypeLabClient.java
java ContentTypeLabClient
```

**Expected:** The program prints **38**, **38**, and **210** body bytes respectively. The server returns `200` and echoes each request's Content-Type and byte count. Whether a `Content-Length` header appears when using an HTTP stack can be decided automatically by the library depending on the publisher; **rely on the actual measured byte count**, and do not inject a conflicting `Content-Length`.

### 11.1. Why Can the Multipart Code Use a Fixed Boundary?

In a local exercise with known contents that do not contain the delimiter string, a fixed boundary enables **byte-for-byte verification**. In production systems, multipart builders must choose a boundary meeting MIME constraints and avoiding collisions with part data, especially when file contents are unknown beforehand.

`BodyPublishers.ofByteArrays(parts)` **concatenates byte arrays in order**; it **does not automatically add part delimiters, CRLFs, or Content-Disposition**. Therefore the code must build the complete structure before publishing the body.

### 11.2. Java HttpClient Is Not a Multipart Parser

`HttpClient` sends the bytes provided. It **does not understand** manually assembled multipart content or verify whether the server can parse it. For production integration, use an appropriate multipart library and a server multipart parser with proper limit/syntax checks.

## 12. Browser: HTML Forms and FormData

### 12.1. Default HTML Forms Send URL-Encoded Data

Illustrative HTML example:

```html
<form action="http://127.0.0.1:8095/inspect" method="post">
  <input name="name" value="Lan">
  <input name="city" value="Hồ Chí Minh">
  <button type="submit">Submit form</button>
</form>
```

With `method="post"` and no other `enctype`, the browser typically uses **`application/x-www-form-urlencoded`** and encodes form fields per browser rules. Use DevTools → Network to inspect the request method, Content-Type, and actual payload.

### 12.2. HTML Forms with Files Use Multipart

```html
<form action="http://127.0.0.1:8095/inspect"
      method="post" enctype="multipart/form-data">
  <input name="name" value="Lan">
  <input name="file" type="file">
  <button type="submit">Submit file</button>
</form>
```

The browser constructs **multipart/form-data with a boundary**, sending valid form controls and the selected file's bytes. If no file is selected, the actual body and filename details may differ from the sample; inspect the Network trace instead of guessing.

### 12.3. JavaScript FormData: Do Not Set Multipart Content-Type Manually

Illustrative example **in a same-origin environment** with an `/inspect` endpoint:

```javascript
const data = new FormData();
data.append("name", "Lan");
data.append(
  "file",
  new Blob(["HELLO"], { type: "text/plain" }),
  "hello.txt"
);

const response = await fetch("/inspect", {
  method: "POST",
  body: data
  // DO NOT manually set Content-Type: multipart/form-data.
});
console.log(response.status);
```

The browser generates the boundary and matching header automatically. If you write:

```javascript
headers: { "Content-Type": "multipart/form-data" }
```

without the **exact boundary matching the body**, server-side parsers may reject the request. Do not set `Content-Length` from JavaScript; the browser handles framing.

**Execution constraint:** The local Java server only serves `/inspect` and does not serve a JavaScript page on the same origin. To run `fetch("/inspect")` directly as shown, you need **a page served from the same origin** or appropriate CORS configuration. On an HTML file opened from `file://` or a page from another origin, the browser may block reading the result under CORS policy; see the CORS section below. HTML form navigation and `fetch` do not share the same cross-origin response-reading restrictions.

## 13. Why Is the Response Still text/plain Even When the Request Is JSON?

There is no contradiction here. In the lab:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/json
Accept: text/plain
Content-Length: 38

{"name":"Lan","city":"Hồ Chí Minh"}
```

The server **does not return a JSON representation**, but rather a **plain-text diagnostic report**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store

method=POST
path=/inspect
Content-Type=application/json
...
```

This is a **response excerpt**, omitting headers like `Content-Length` and the full report body; **do not** use it as a complete raw wire message.

| Field | Direction | Description |
| --- | --- | --- |
| **Request `Content-Type: application/json`** | Client → server | Media type of the uploaded body |
| **Request `Accept: text/plain`** | Client → server | Response media type the client is ready to receive |
| **Response `Content-Type: text/plain`** | Server → client | Media type of the report the server actually sends |

A server can return `application/json` in the response if designed as a JSON API, but **response Content-Type does not have to match request Content-Type**. If an endpoint cannot provide a representation matching `Accept`, it may reject with `406 Not Acceptable` or handle representation selection per HTTP semantics and its policy.

**Another boundary:** The HTTP `Content-Type` header only **declares the content type**. It does not prove the body obeys that media type's syntax. The server must **parse and validate** the data if business processing requires it.

## 14. Multipart: Field Name, Filename, Nested Content, and Binary Data

### 14.1. Content-Disposition Must Distinguish Each Part

In `multipart/form-data`, each part needs `Content-Disposition: form-data` with a `name` parameter indicating the field name:

```text
--LabBoundary123
Content-Disposition: form-data; name="name"

Lan
```

For files, the part can also include `filename`:

```text
--LabBoundary123
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

HELLO
```

**These snippets are isolated excerpts**, not complete multipart bodies; on the wire, MIME part lines and delimiters are separated by CRLF. Parsers need the entire body, boundary, and valid closing delimiter to separate parts.

`name` identifies **which field**; `filename` is the **filename suggested by the client**. It is **not a path the server can trust**. If a client sends `filename="../../secret.txt"`, the backend must strip/sanitize dangerous path segments, generate safe storage names, and avoid arbitrary file overwrites.

### 14.2. A Multipart Payload Can Include a JSON Part

For example, an API wanting a file alongside JSON metadata:

```text
--MixedBoundary
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"Demo"}
--MixedBoundary
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

HELLO
--MixedBoundary--
```

If a client packages this validly per RFC 7578 with CRLFs, the top-level field is:

```http
Content-Type: multipart/form-data; boundary=MixedBoundary
```

**Do not** change the top-level `Content-Type` to `application/json` just because the `metadata` part is JSON. Multipart still has two parts and a boundary.

### 14.3. Binary Files Are Not UTF-8 Text

PNG, PDF, ZIP, or other binary files **may contain bytes that cannot be represented as valid UTF-8 text**. For multipart uploads, the server must read file part bytes without accidentally converting them via `new String(bytes, UTF_8)` and re-encoding.

The lab server **uses only the text file `HELLO`** because its preview decodes the entire body as UTF-8. Uploading a binary file to the lab can cause replacement characters in the preview and **not faithfully reflect the bytes**. That does not mean the multipart standard requires files to be text.

### 14.4. Do Not Trust Client-Declared MIME Type or Filename

An attacker can send:

```http
Content-Disposition: form-data; name="file"; filename="picture.png"
Content-Type: image/png
```

while the actual file body **is not a PNG**. Production backends must enforce size limits, check file signatures where appropriate, control access permissions, sanitize storage names and paths, restrict execution, scan for malicious content according to risk, and avoid reflecting unescaped uploaded bytes.

**Standards note:** RFC 7578 specifies rules for filename handling and non-ASCII filename compatibility. The RFC 5987 `filename*` parameter **is not used in multipart/form-data per RFC 7578 §4.2**, even though you may see it in other HTTP contexts. Do not mechanically apply download-response `Content-Disposition` syntax to multipart upload parts.

## 15. CORS: Why JSON Fetch Triggers Preflight While HTML Forms Differ

For **same-origin** requests, the browser sends normal requests without CORS checks. For **cross-origin fetch** (e.g., a page at `https://app.example.test` calling `http://127.0.0.1:8095`), the browser enforces CORS policy, whereas Java HttpClient and curl **do not enforce browser CORS restrictions**.

A JavaScript request:

```javascript
fetch("https://api.example.test/inspect", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ name: "Lan" })
});
```

usually **requires a CORS preflight** when cross-origin because `application/json` is not among the three CORS-safelisted Content-Type MIME types. The browser may send:

```http
OPTIONS /inspect HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type

```

For the browser to accept the cross-origin request under CORS, the response must meet requirements on `Access-Control-Allow-Origin` and, for preflight, permitted methods and headers. Simply returning `OPTIONS 200` or `OPTIONS 204` is not enough.

### 15.1. Content-Types That Typically May Not Trigger Preflight

Under CORS-safelisted request header rules for Content-Type, the applicable MIME types are:

- `application/x-www-form-urlencoded`;
- `multipart/form-data`;
- `text/plain`.

However, **a safelisted Content-Type does not guarantee the entire request is a simple request**: method, other headers, header value restrictions, and security context still matter. A custom header like `X-API-Key` can trigger preflight even when the body is a form.

### 15.2. HTML Form Navigation Differs from Reading a Fetch Response

An HTML form can submit a cross-origin request per form navigation rules, while JavaScript from another origin **cannot read the response by default** due to same-origin/CORS policies. State-changing endpoints need proper **CSRF** protection; accepting only `application/x-www-form-urlencoded` or `multipart/form-data` **does not replace** CSRF defenses.

This lesson's local server **does not configure CORS**. If a browser reports a CORS error while curl gets `200`, inspect preflight/response headers and origin instead of concluding the multipart Content-Type is wrong.

## 16. Testing Errors: 400, 405, 413, and 415

The learning server is designed to demonstrate **several reproducible errors**. Other outcomes depend on how the HTTP stack handles framing and endpoint policies.

### 16.1. 405 Method Not Allowed: Wrong Method

```bash
curl --http1.1 -i http://127.0.0.1:8095/inspect
```

The server only accepts POST, so it usually returns:

```http
HTTP/1.1 405 Method Not Allowed
Allow: POST
Content-Type: text/plain; charset=utf-8

Use POST
```

This is an **illustrative excerpt**; actual framing headers are produced by HttpServer. `Allow` is required in `405` responses per HTTP semantics to state supported methods.

### 16.2. 415 Unsupported Media Type: Request Body Marked with an Unsupported Type

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/xml' \
  --data-binary '<note/>' \
  http://127.0.0.1:8095/inspect
```

In the lab, top-level media type `application/xml` is not among the three accepted types, so the handler returns **`415`**. Another API might support XML; `415` does not mean XML is an invalid media type across the whole Internet.

### 16.3. 400 Bad Request: Multipart Missing Boundary Parameter

```bash
curl --http1.1 -i \
  -H 'Content-Type: multipart/form-data' \
  --data-binary 'not-a-valid-multipart-body' \
  http://127.0.0.1:8095/inspect
```

In the lab, the basic check detects the **missing `boundary` parameter** and returns **`400`**. If you add an arbitrary boundary whose body does not match, the lab **currently does not validate that body**, whereas a real multipart parser must validate the format and may reject it.

### 16.4. 413 Content Too Large

The server limits the body to **8 KiB**. If a request exceeds 8192 bytes, the handler is expected to return **`413 Content Too Large`**. A production HTTP server may enforce limits earlier at the proxy/transport or via `Content-Length` before reading the body, whereas the lab intentionally reads up to **8193 bytes** to detect overflow.

Do not test with large files containing personal data. Use dummy data and record the exact size you sent.

### 16.5. Business Parse Errors Are Not 415

| Scenario | Possible Appropriate Status | Reason |
| --- | --- | --- |
| Method disallowed on endpoint | **`405`** + Allow | Wrong method |
| Request media type unsupported by endpoint | **`415`** | Wrong Content-Type per contract |
| Multipart missing required boundary | **`400`** | Message lacks info needed to parse |
| Body exceeds server limit | **`413`** | Request content exceeds limit |
| Malformed JSON with right Content-Type | May be **`400`** | Requires a real JSON parser to detect syntax error |
| Valid JSON failing validation rules | May be **`422 Unprocessable Content`** | Media type/syntax understood, but instructions/content cannot be processed |
| Unauthorized to send request | **`401`/`403`** depending on case | Content-Type does not substitute for authn/authz |
| Server not listening on port | **No HTTP status** | Connection refused/timeout |

**Key limitation:** The lab **does not actually parse JSON**, so sending malformed syntax with `Content-Type: application/json` can still return `200`. A `200` from an **echo server** only proves the handler received and reported the bytes—**not that the request is valid for a production JSON API**.

## 17. Security When Uploading and Handling Forms

When moving from the lab to a real server, check:

1. **Limit total request size**, per-part size, part count, and file size, even when the client omits `Content-Length`.
2. **Never trust `filename`**: strip path segments and dangerous names; use server-controlled storage paths.
3. **Never trust client-declared `Content-Type`**: inspect file types from actual contents if business rules require it; enforce an appropriate allowlist.
4. **Never blindly decode binary bytes to String**; preserve raw file data and process according to real encoding/media type.
5. **Protect against CSRF** on browser state-changing endpoints using sessions/cookies; CORS settings do not replace authorization or CSRF defense.
6. **Do not log raw request bodies containing secrets**; apply redaction, retention, and log access controls.
7. **Validate input data**: JSON schemas, form field lengths, repeated keys, Unicode, Content-Disposition, and part count.
8. **Prevent request smuggling/framing ambiguity**: follow HTTP/1.1 rules for `Content-Length`/`Transfer-Encoding` and configure proxies consistently.

**Do not put tokens in URL queries** thinking switching to multipart makes things secure. Authentication and HTTPS are separate layers; body media type **does not provide encryption or access control**.

## 18. Caching, Redirects, and Content Negotiation in Uploads

### 18.1. Cache-Control on Test Responses

The lab returns:

```http
Cache-Control: no-store
```

to instruct caches **not to store the response** per the rules. However, `no-store` **does not prove data never entered server memory, logs, network captures, or user machine history**; it is an HTTP caching directive.

POST **is not inherently uncacheable in all cases** under HTTP semantics, though caching POST responses and reusing them is tightly constrained by specific conditions. Do not treat the lab's POST response as a stored representation interchangeable with GET.

### 18.2. Does POST Receive 201 or a Redirect?

A real endpoint may return:

```http
HTTP/1.1 201 Created
Location: /uploads/17
```

to report **resource creation**. `Location` in `201` **is not a 3xx redirect**.

Or it may return:

```http
HTTP/1.1 303 See Other
Location: /uploads/17
```

to direct the user agent to another resource typically retrieved via `GET`/`HEAD`. For `307` or `308`, if the client follows the redirect automatically, method and body must not change per those codes' rules. **Do not blindly replay a large file POST to a different origin** without reviewing redirect and privacy policies.

### 18.3. Content Negotiation Affects Response, Not Request Body

A client sending a request with:

```http
Content-Type: multipart/form-data; boundary=LabBoundary123
Accept: application/json
```

is stating **the request is multipart**, while the client **wants a JSON response**. The origin can return a JSON response if supported. When multiple selected representations exist, `Vary` with relevant request fields helps caches pick the right stored response.

**Do not treat `?format=json` query, `Accept: application/json`, and `Content-Type: application/json` as equivalent**. They sit in different places and have distinct meanings under HTTP and API contracts.

## 19. HTTP/1.1, HTTP/2, and HTTP/3: Media Types Keep Their Meaning

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/target | Request-line + `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Content-Type | HTTP field line | HTTP field in HEADERS block | HTTP field in HEADERS block |
| JSON/form/multipart body | HTTP message content | DATA frames on HTTP/2 stream | DATA frames on QUIC stream |
| Header encoding | CRLF lines | HPACK | QPACK |
| Transport | TCP | TCP | QUIC |
| Multipart boundary | In top-level Content-Type and body | **Still inside representation data** | **Still inside representation data** |
| Transfer-Encoding chunked | Can be used for HTTP/1.1 framing | **Does not use chunked** | **Does not use chunked** |

In HTTP/2 or HTTP/3, a request can be represented **logically** as:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /inspect
content-type: multipart/form-data; boundary=LabBoundary123

DATA: [multipart representation bytes]
```

This **is not an HTTP/2/3 wire dump**, only a readable illustration. Do not write `POST /inspect HTTP/1.1` as a literal raw line on HTTP/2 or HTTP/3. The semantics of request `Content-Type` and per-part headers **do not change**, even though framing and transport do.

### 19.1. Why Are Network Errors Not Content-Type Errors?

| Observation | HTTP Response Present? | What to Handle |
| --- | --- | --- |
| `HTTP/1.1 415 Unsupported Media Type` | **Yes** | Media type not accepted |
| `HTTP/1.1 400 Bad Request` | **Yes** | Request missing info or invalid syntax |
| Connection refused | **No** | Server not running / wrong port |
| TLS handshake failure | **Not necessarily** | Secure connection did not complete |
| HTTP/2 stream reset | May not have received final response | Stream/transport error; do not infer 415 |
| Timeout after POST | Server may already have processed the request | Reconcile state before retrying, especially for non-idempotent POST |

## 20. Diagram of Three Independent POSTs to the Same Endpoint

```mermaid
sequenceDiagram
    autonumber
    participant C as curl / Java HttpClient
    participant S as Lab server /inspect
    C->>S: POST application/json (38 bytes)
    Note over S: Records Content-Type and bytes only
    S-->>C: 200 text/plain, JSON request report
    C->>S: POST application/x-www-form-urlencoded (38 bytes)
    Note over S: Sees raw string name=...&city=...
    S-->>C: 200 text/plain, form request report
    C->>S: POST multipart/form-data, boundary=LabBoundary123 (210 bytes)
    Note over S: Sees delimiters and per-part headers
    S-->>C: 200 text/plain, multipart request report
```

**The diagram depicts three independent requests, not one request carrying three bodies.** The 210-byte multipart body applies only to the fixed-boundary sample; with `curl -F`, the boundary and actual byte count can differ.

### 20.1. Decision Flow for Selecting a Parser

```mermaid
flowchart TD
    A["Server receives POST /inspect"] --> B{"Top-level Content-Type?"}
    B -->|"application/json"| C["JSON parser for object/array/value"]
    B -->|"application/x-www-form-urlencoded"| D["Form decoder: key/value, percent, +"]
    B -->|"multipart/form-data"| E{"Valid boundary matching body?"}
    E -->|"Yes"| F["Multipart parser: parts, Content-Disposition, bytes"]
    E -->|"No"| G["400 or appropriate parse error"]
    B -->|"Unsupported type"| H["415 Unsupported Media Type"]
    C --> I["Business validation, authorization, processing"]
    D --> I
    F --> I
```

**The second diagram describes a real backend with parsers**. The demo Java server in Section 4 **only echoes bytes** and does not implement those parser/validation nodes. Do not read the diagram as claiming the Java demo performs all those steps.

## 21. Worksheet: Collecting Traces and Comparing

Run each command and fill in the table **using data you actually observed**, not merely copying expected values:

| Field | JSON | URL-Encoded Form | Multipart |
| --- | --- | --- | --- |
| Method | … | … | … |
| Request URL/target | … | … | … |
| Request Content-Type | … | … | … |
| Content-Length header | … / absent | … / absent | … / absent |
| Transfer-Encoding | … / absent | … / absent | … / absent |
| Actual body bytes from server | … | … | … |
| Request body preview | … | … | … |
| Has boundary? | … | … | … |
| Has per-part Content-Disposition? | … | … | … |
| Has filename? | … | … | … |
| Response status | … | … | … |
| Response Content-Type | … | … | … |
| Observation limitations | … | … | … |

Evidence sources can be `curl -v`, `curl --trace-ascii -`, Java `HttpClient`, and the lab's text response. The `>` or `<` markers in curl verbose output are **directional symbols displayed by the tool**, not literal bytes of the HTTP start-line.

### 21.1. A Sample Table (Expected Values, Not Your Measurements)

| Item | JSON (curl data-binary) | Form (curl data-raw) | Fixed Multipart (Java client) |
| --- | --- | --- | --- |
| Method | POST | POST | POST |
| Target | `/inspect` | `/inspect` | `/inspect` |
| Top-level Content-Type | `application/json` | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=LabBoundary123` |
| Body bytes | **38** | **38** | **210** |
| Part Content-Type | None | None | `text/plain` for file |
| Field name | JSON property `name` | Form key `name` | Part `name="name"` |
| File part | None | None | `hello.txt`, `HELLO` |
| Response in lab | `200 text/plain` | `200 text/plain` | `200 text/plain` |

**Note:** With Java's `ofByteArrays` publisher, HTTP/1.1 framing may use chunked encoding, so a `Content-Length` request header **may be absent** even though the lab counts **210 bytes of multipart content**. This is a valid distinction between **content length** and **how content is framed over HTTP/1.1**.

## 22. Common Mistakes and How to Diagnose Them

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| JSON body treated as a single field named after the whole JSON string | Form Content-Type set on JSON bytes | Use `application/json` and an appropriate JSON parser |
| Form value `Ho+Chi+Minh` shows literal plus signs | Form-urlencoded decoder not used properly | Decode per form rules; do not blindly replace every `+` in URIs |
| Vietnamese characters garbled | Non-UTF-8 encoding or double-decoding | Inspect raw bytes and charset rules |
| Multipart fails to split parts | Boundary header missing or mismatches delimiters | Let the tool generate boundary and inspect raw body |
| `Content-Type: multipart/form-data` with no `boundary` | Manually setting header in browser/fetch | Remove manual header; let browser generate it |
| Uploading file `HELLO` gives request body >5 bytes | Multipart includes per-part headers and delimiters | Distinguish file bytes from whole-body bytes |
| `Content-Length` differs from character count | UTF-8, percent-encoding, or multipart framing | Count actual bytes, not characters |
| Multipart request has `Transfer-Encoding: chunked` | HTTP/1.1 framing chosen by publisher | Do not confuse chunk sizes with multipart boundary |
| Echo server returns 200 for invalid JSON | Echo server does not parse JSON | Use a real JSON parser and validation |
| 415 when sending XML | Lab does not support XML media type | Read API contract; fix Content-Type/body |
| 400 when missing boundary | Multipart missing required parameter | Let curl/browser generate header |
| 405 when using GET /inspect | Lab accepts only POST | Send the right method; check Allow |
| 413 when sending large file | Exceeds 8 KiB lab limit | Reduce demo data; production must enforce policy limits |
| Curl succeeds while fetch is blocked | Browser CORS policy | Check Origin/preflight/`Access-Control-Allow-*` |
| Form submit mutates resource unexpectedly | Cross-site form or missing CSRF defense | Use CSRF protection and authorization |
| Filename contains `../` in upload | Untrusted client input | Sanitize/generate storage names and lock save paths |
| POST timeout followed by retry creates duplicate | POST is not idempotent by default | Reconcile or use an idempotency key per contract |
| H2/h3 trace has no raw HTTP/1.1 request-line | HTTP/2/3 use pseudo-headers | Read version and HEADERS/DATA instead of assuming CRLF |

## 23. Self-Directed Exercises

### Exercise 1 — Identifying Content-Type

Three requests all POST to `/inspect` with headers `application/json`, `application/x-www-form-urlencoded`, and `multipart/form-data; boundary=B123`. What does each header describe?

### Exercise 2 — JSON Bytes

The body is `{"name":"Lan","city":"Hồ Chí Minh"}` encoded as UTF-8, with no added newline. What is the framing length in `Content-Length` for an HTTP/1.1 request?

### Exercise 3 — URL-Encoded Form

How many bytes long is the raw body `name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh`, and what is `city` after form decoding?

### Exercise 4 — Plus Signs

Decode three form values: `A+B`, `A%20B`, `A%2BB`. Which values are identical after form decoding?

### Exercise 5 — Query or Body?

Compare `GET /inspect?name=Lan` with `POST /inspect` having body `name=Lan` and form-urlencoded Content-Type. Where do the two `name=Lan` strings live?

### Exercise 6 — Boundary

Why is `Content-Type: multipart/form-data` without a boundary usually insufficient to parse multipart? What do the delimiters for boundary `B123` look like?

### Exercise 7 — File Size vs. Request Size

A fixed multipart body has text field `Lan` and a 5-byte file `HELLO`, plus part headers and delimiters. Can you set `Content-Length: 8` because 3+5=8?

### Exercise 8 — Two Layers of Content-Type

A request has top-level `multipart/form-data; boundary=B123` while the file part has `Content-Type: application/pdf`. Is the whole request PDF or multipart?

### Exercise 9 — JavaScript FormData

When sending `fetch(url, { method: "POST", body: formData })`, should you manually set `Content-Type: multipart/form-data`? Why or why not?

### Exercise 10 — JSON Part

One metadata part holds JSON and a second part holds an image. What should the top-level Content-Type be, and what can the JSON part declare?

### Exercise 11 — Filename Security

A client sends `filename="../../admin.txt"`. Can the server use that raw filename directly as the disk storage path?

### Exercise 12 — 415 or 400?

The lab receives `Content-Type: application/xml` with a valid XML body. Which status does the lab return? If it receives `multipart/form-data` missing a boundary, which status does it return?

### Exercise 13 — Is the Echo Server a Parser?

Sending body `{broken-json` with `Content-Type: application/json`, the lab may return 200. Does that prove the JSON is valid?

### Exercise 14 — CORS

A web page on another origin sends a JSON fetch to the lab. Curl gets 200 while the browser blocks it. Is it guaranteed to be a multipart/JSON encoding error?

### Exercise 15 — Framing

An HTTP/1.1 POST uses `Transfer-Encoding: chunked`, and the de-framed body is multipart. Why does the server still need the boundary in Content-Type?

### Exercise 16 — Response Content-Type

The client sends `Content-Type: application/json`, `Accept: text/plain` and receives `Content-Type: text/plain`. Did the request automatically convert into `text/plain`?

### Exercise 17 — Timeout After POST

A POST upload request times out before the client receives a response. Is it certain the origin never received the file? Is an identical retry guaranteed not to create a duplicate?

### Exercise 18 — Real Traces

Run all three requests from curl or Java, fill in the worksheet, then find one difference between the **raw HTTP examples** in the lesson and your **actual traces**. State a verifiable cause.

## 24. Answers and Explanations

**Exercise 1.** JSON object/array/value → `application/json`; percent-encoded name-value pairs per form rules → `application/x-www-form-urlencoded`; a body with multiple parts/delimiters → `multipart/form-data`. All three describe **request content**, not a default response parser.

**Exercise 2.** **38 UTF-8 bytes**. Java `String.length()` for the sample is 35 code units; the byte count is higher because Vietnamese characters use multibyte UTF-8.

**Exercise 3.** **38 ASCII bytes** in the raw form body; `city` after form decoding is **`Hồ Chí Minh`**.

**Exercise 4.** `A+B` and `A%20B` both decode to **`A B`**; `A%2BB` decodes to **`A+B`** with a literal plus sign.

**Exercise 5.** With GET, `name=Lan` is **in the query of the request target**. With POST, it is **in the request body**, interpreted as `application/x-www-form-urlencoded` by an appropriate parser.

**Exercise 6.** The boundary tells the parser which delimiter to search for between parts. For `B123`, a regular delimiter is **`--B123`**, and the closing delimiter is **`--B123--`**, with valid CRLFs.

**Exercise 7.** **No.** Content-Length counts the **entire multipart body**, including boundary delimiters, part headers, CRLFs, and part content. The fixed example in Section 8 is **210 bytes**, even though the part bodies are only 3 and 5 bytes.

**Exercise 8.** The entire request is still **multipart/form-data**; `application/pdf` only describes the **file part**.

**Exercise 9.** **No.** The browser automatically sets Content-Type with the matching boundary for FormData. A manual header missing or mismatching the boundary can prevent the server from parsing it.

**Exercise 10.** Top-level **`multipart/form-data; boundary=...`**. The JSON part can declare its own **`Content-Type: application/json`** alongside the file part.

**Exercise 11.** **No.** Filename is untrusted input; you must validate/sanitize names and storage paths, potentially generating filenames server-side.

**Exercise 12.** In the lab: **`415 Unsupported Media Type`** for XML, **`400 Bad Request`** for multipart missing boundary. This is the lab server's policy/validation; not every API must follow the exact same handling path.

**Exercise 13.** **No.** The lab only echoes bytes and top-level media type **without parsing JSON**, so a 200 response does not prove a valid body.

**Exercise 14.** **No.** Browsers enforce CORS policy; cross-origin `application/json` typically triggers preflight, whereas curl does not enforce CORS. Inspect Origin, OPTIONS, and `Access-Control-Allow-*` response headers.

**Exercise 15.** Chunked only defines **HTTP/1.1 framing**. Once de-chunked, the body is still **multipart content**; the multipart parser needs its own boundary to split parts.

**Exercise 16.** **No.** The request body remains JSON because request Content-Type declared JSON and the sent bytes were JSON; the response body is `text/plain` by server choice.

**Exercise 17.** Not guaranteed that the origin didn't receive/process it. POST is not idempotent by default; **reconcile state** or use an appropriate idempotency mechanism rather than blindly retrying.

**Exercise 18.** Answers depend on the trace. For example, `curl -F` generates a long random boundary different from `LabBoundary123`, so `Content-Length` will differ from 210. Java `ofByteArrays` may use chunked framing, causing the request to omit the `Content-Length` header despite a 210-byte body.

## 25. Self-Grading Rubric (100 Points)

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Sent all 3 media types accurately | 20 | Traces for JSON, URL-encoded form, multipart |
| Understands Content-Type vs. Accept | 10 | Distinguishes request and response fields |
| Accurately reads bytes and framing | 20 | 38/38/210 bytes per sample, or actual measurements with explanation |
| Analyzes multipart part headers and boundary | 20 | Content-Disposition, name, filename, part Content-Type |
| Practiced curl/Java/Browser | 10 | One real trace source plus Java/DevTools examples if chosen |
| Distinguishes errors and CORS | 10 | 400/405/413/415, browser preflight vs. curl |
| Security and presentation | 10 | No real data uploaded; filename/file/CSRF limits noted |
| **Total** | **100** | Explanations grounded in observed data, not fabricated metadata |

## 26. Pre-Submission Checklist

- [ ] Started `ContentTypeLabServer` and verified `/inspect` is listening on loopback.
- [ ] Sent JSON with `application/json`, observing body and byte count.
- [ ] Sent URL-encoded form with `application/x-www-form-urlencoded`.
- [ ] Sent multipart with a properly constructed `multipart/form-data; boundary=...`.
- [ ] Distinguished top-level Content-Type from the file part's Content-Type.
- [ ] Identified `Content-Disposition: form-data; name="..."` and `filename` where present.
- [ ] Counted content bytes in UTF-8, not just character count.
- [ ] Explained why forms use `+`/percent-encoding and multipart uses delimiters.
- [ ] Did not manually set a boundary-less multipart Content-Type with browser FormData.
- [ ] Cross-checked `Content-Length`, `Transfer-Encoding`, and actual body bytes when observed.
- [ ] Explained why an echo server's 200 does not guarantee a valid JSON/multipart body.
- [ ] Distinguished 400/405/413/415 errors from network failures and browser CORS.
- [ ] Observed response Content-Type differing from request Content-Type where applicable.
- [ ] Did not use client-provided filenames directly to build uncontrolled storage paths.
- [ ] Did not upload personal files, passwords, cookies, tokens, or malicious payloads.
- [ ] Completed the 18 exercises (or noted what was untested), filled the worksheet, and self-graded against the rubric.

## Key Takeaways

- **JSON:** body is JSON bytes; request header is typically **`Content-Type: application/json`**.
- **Form URL-encoded:** body holds encoded name/value pairs; **`+` and percent escapes** must be decoded according to form rules.
- **Multipart:** body has **multiple parts**, requiring a top-level **`boundary`**; each part has **`Content-Disposition`** and may have its own **`Content-Type`**.
- **File bytes do not equal whole multipart body bytes.** `Content-Length` counts the entire multipart body, including delimiters and part headers.
- **Browser FormData automatically builds Content-Type with boundary**. Do not manually attach a boundary-less `multipart/form-data` header.
- **Request Content-Type differs from response Content-Type and from Accept.** A server can accept JSON and return `text/plain`.
- **HTTP/1.1 chunked differs from multipart boundary**; HTTP/2/3 change framing without changing media type semantics.
- **Status 415** relates to unsupported media type; **400** to invalid request syntax/info; **413** to too large; **405** to wrong method on target.
- **An echo server is no substitute for JSON/multipart parsers.** Validate data, enforce file limits, and control authorization, CSRF, and filenames in real applications.
- **Verify with actual traces** rather than assuming every client uses the same boundary, charset, or Content-Length header.

### Standards and Tools

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Content-Type, Accept, methods, status codes, representations, and content negotiation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/message framing, Content-Length, and Transfer-Encoding.
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578): boundary, part Content-Disposition, file fields, encoding, and filename.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON syntax and UTF-8 for system interchange.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): application/x-www-form-urlencoded parser/serializer and percent-encoding.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser requests, FormData, CORS, and CORS-safelisted request headers.
- [WHATWG HTML Standard](https://html.spec.whatwg.org/): HTML form submission and enctype.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): no-store, validation, and Vary.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams, and HTTP semantics.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback HTTP server for the lab.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): sending bodies via BodyPublisher and reading responses.
