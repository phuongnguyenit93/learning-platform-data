# Experimenting with ETag, 304, and Conditional Updates with If-Match

Two clients read a resource at 10:00 and both receive `Alpha`. Client A updates it to `Beta`; immediately afterward, client B submits its stale version to overwrite it with `Gamma`. If the server blindly accepts every write, A's change is **silently overwritten** (*lost update*). At the same time, if a client already holds `Alpha` and the server has not modified it, re-downloading the entire body over the network may be **unnecessary**.

HTTP provides **conditional requests** to solve these two distinct problems:

- **Conditional reads:** The server emits an `ETag` when returning a representation. A client holding a stored copy sends `If-None-Match` to revalidate; if the representation still matches the condition, `GET` can receive **`304 Not Modified`** **with no response content**, and reuse its stored copy.
- **Conditional writes:** The client reads a **strong ETag**, then sends `If-Match` when updating via `PUT`, `PATCH`, or another appropriate unsafe method. If the validator no longer matches, the origin typically returns **`412 Precondition Failed`**, preventing overwrites based on stale versions.

This **Hands-On Practice** lesson is part of the **HTTP request–response fundamentals** module. You will run a **Java HTTP server on loopback**, observe `GET 200 → GET 304 → PUT 204 → GET 200 → PUT 412` using `curl` and Java 11+ `HttpClient`, and build a table proving what data actually crosses HTTP.

> **Note:** `ETag` is a **validator of the selected representation**, not a password, standardized version number, or proof of encrypted content. **`If-None-Match` and `If-Match` use two different comparison rules**. Never use a weak ETag to protect updates via `If-Match`.

## 1. Objectives and Deliverables

Completing this lesson, you will be able to:

1. Read `ETag`, `Cache-Control`, `Content-Type`, and `Content-Length` in an HTTP response and know which headers relate to **representation**, caching, and framing.
2. Use `GET` to retrieve a **strong ETag**, send `If-None-Match`, and explain when the server returns **200** vs. **304**.
3. Distinguish **weak comparison** in `If-None-Match` from **strong comparison** in `If-Match`.
4. Send `PUT` with `If-Match`, observing **204 No Content** on successful update and **412 Precondition Failed** when the prior version is stale.
5. Understand **428 Precondition Required** when an API requires clients to supply a write precondition, and distinguish it from `412`.
6. Demonstrate with two clients A/B that ETag validation and state mutation must be **atomic or consistently synchronized** to prevent lost updates.
7. Analyze retries after timeouts, cache revalidation, selected representations, content negotiation, and differences across HTTP/1.1, HTTP/2, and HTTP/3.
8. Complete the worksheet, sequence diagrams, exercises/answers, and verification rubric.

**Deliverables:** A trace table of at least seven requests recording method/target, request condition, response status, response ETag, body byte count, and resource content after each step. Include at least two diagrams (GET/304 and A/B PUT conflict) and an explanation of why you must not overwrite after receiving `412`.

**Environment:** Java 11+, `curl`, one terminal for the server and another for requests. No Spring, Gradle, database, or Internet needed. Use only `http://127.0.0.1:8098` and dummy values `Alpha`/`Beta`/`Gamma`.

## 2. HTTP Status Reference Table

| Status | When Encountered in Lesson | Response Body? | What Should the Client Do? |
| --- | --- | --- | --- |
| **200 OK** | GET resource and send full representation | **Yes** in lab; `Alpha` or `Beta` | Store representation with ETag if using caching |
| **304 Not Modified** | Conditional GET/HEAD with validator matching condition | **No** | Use **matching stored representation** if available; update cache metadata per rules |
| **204 No Content** | PUT with valid precondition succeeded | **No** | Do not parse body; GET again if you need the new ETag |
| **412 Precondition Failed** | `If-Match` mismatched, or another condition failed | May have error body | **Do not overwrite automatically**; re-GET and resolve conflict |
| **428 Precondition Required** | API requires write condition but PUT omitted `If-Match` | May have error body | Read resource first, obtain validator, then send conditional request |
| **404 Not Found** | URI/resource does not exist in API | May have error body | Verify URI; do not invent an ETag for an absent resource |
| **400 Bad Request** | Request has syntax issue or lacks info required by policy | May have error body | Fix request; do not arbitrarily switch methods |
| **413 Content Too Large** | Request body exceeds endpoint limit | May have error body | Shrink body per contract |
| **415 Unsupported Media Type** | Request body media type not accepted by API | May have error body | Send matching `Content-Type` and body |

**Common confusion:** `304` is in the **3xx class** yet **is not a navigation redirect** like `301`/`302`. It does not point the client to a new Location; it means **no need to retransmit the existing representation** when reuse conditions hold.

## 3. Core Concepts: Selected Representation and Validator

Suppose URI:

```text
http://127.0.0.1:8098/notes/1
```

has only **one UTF-8 text representation**. An initial GET receives:

```http
GET /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
Accept: text/plain

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
ETag: "note-1-v1"
Cache-Control: private, no-cache

Alpha
```

**Reading each field:**

| Component | Value | Meaning |
| --- | --- | --- |
| Request method | `GET` | Retrieve selected representation; safe and idempotent |
| Request target | `/notes/1` | Resource path |
| `Accept` | `text/plain` | Client prefers text response |
| Response status | `200` | GET succeeded; lab server sends body |
| `Content-Type` | `text/plain; charset=utf-8` | Representation data interpreted as UTF-8 text |
| `Content-Length` | `5` | Body `Alpha` is **5 ASCII/UTF-8 bytes** |
| `ETag` | `"note-1-v1"` | **Strong validator** issued by origin for selected representation |
| `Cache-Control` | `private, no-cache` | Allows private caches to store if appropriate; **must revalidate before reuse** |

**Note:** A strong ETag is not necessarily a hash or encryption of `Alpha`. The server can generate an **opaque value** from a version, hash, or other scheme, as long as it satisfies strong validator semantics. The client must keep the value intact and **never fabricate** `"note-1-v2"` by incrementing numbers itself.

### 3.1. ETag Applies to a Representation, Not Every Possible Format

One URI may return **JSON**, **HTML**, **text**, or **gzip-compressed** content depending on negotiation. Different selected representations have different bytes and may require different validators. A strong ETag must match the exact byte sequence of the selected representation; never reuse the same strong validator across two representations with different bytes and apply strong comparison.

The lab is intentionally simple: **only one `text/plain` selected representation, no gzip, no Vary**. Thus in the lab, strong `"note-1-v1"` corresponds directly to the current note state.

### 3.2. Weak vs. Strong ETag

| On Response | Validator Type | Usable for `If-Match` Strong Comparison? |
| --- | --- | --- |
| `ETag: "note-1-v1"` | **Strong** | **Yes**, if matching current validator |
| `ETag: W/"note-1-v1"` | **Weak** | **No**; weak comparison is insufficient for If-Match |
| `ETag: "other"` | Strong, different value | Does not match current ETag in example |

A weak validator can be suitable for checking **semantic equivalence for cache revalidation** without guaranteeing byte-for-byte identity. However, for **lost-update protection**, use a strong ETag when provided by the origin.

## 4. Conditional GET: If-None-Match Leading to 304

The client already holds `Alpha` with `ETag: "note-1-v1"`. To check whether the resource changed, it sends:

```http
GET /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
If-None-Match: "note-1-v1"

```

When the current selected representation has a validator equivalent under `If-None-Match`'s **weak comparison**, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

**There is no `Alpha` body in 304.** A client holding an **appropriate stored representation for the matching variant** can reuse its saved content per caching rules while updating metadata from 304 per RFC 9111. If the client **does not already hold a stored representation**, a `304` response alone **is not enough** to display content—it must fetch the full representation via an appropriate request.

### 4.1. Weak Comparison of If-None-Match

In this example, the current response has strong ETag `"note-1-v1"`:

| Request Header | Compared Against Current Strong ETag | Conditional GET |
| --- | --- | --- |
| `If-None-Match: "note-1-v1"` | Match | **304** |
| `If-None-Match: W/"note-1-v1"` | **Matches under weak comparison** | **304** |
| `If-None-Match: "note-1-v0"` | No match | **200** with new/current body |
| `If-None-Match: *` | Current representation exists | **304** for GET/HEAD in example |

For an unsafe method where `If-None-Match` **matches**, the appropriate response is usually **412**, not 304. The intent is to block the write operation when the condition is unmet.

### 4.2. Cache-Control: no-cache Does Not Mean "Do Not Store"

`Cache-Control: private, no-cache` means two things:

- **private:** Shared caches must not normally store this response under this directive; a user agent's private cache may store it when valid.
- **no-cache:** The stored response must not be used to satisfy another request **without first successfully revalidating** with the origin or an appropriate validator check.

Do not confuse with `Cache-Control: no-store`, which forbids storing in cache. `max-age` or `Age` can influence freshness in other systems; this lab uses `no-cache` to **force conditional requests to appear**.

### 4.3. Illustrating Two GETs and Two Data States

```mermaid
sequenceDiagram
    autonumber
    participant C as Caching client
    participant O as Origin note/1
    C->>O: GET /notes/1
    O-->>C: 200 + body Alpha + ETag "note-1-v1"
    Note over C: Store Alpha and matching ETag
    C->>O: GET + If-None-Match "note-1-v1"
    O-->>C: 304 Not Modified + metadata, no body
    Note over C: Reuse stored Alpha
```

## 5. Conditional PUT: If-Match Protects Concurrent Updates

When the client wants to **replace** `Alpha` with `Beta`, it sends the strong validator in `If-Match`:

```http
PUT /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
Content-Type: text/plain; charset=utf-8
If-Match: "note-1-v1"
Content-Length: 4

Beta
```

The server checks that the **current ETag** is still `"note-1-v1"` and updates if it matches. Lab response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**There is no body and no Content-Length in a 204 response.** Success does not always return new content. The client re-GETs:

```http
HTTP/1.1 200 OK
ETag: "note-1-v2"
Content-Type: text/plain; charset=utf-8
Content-Length: 4
Cache-Control: private, no-cache

Beta
```

**Do not assume** a PUT `204` response must carry the new ETag. RFC 9110 imposes specific conditions when a server returns a validator on a successful PUT response; the lab server **does not send an ETag on PUT `204`**. To learn the current ETag, re-GET and read the field from the actual response.

### 5.1. Strong Comparison of If-Match

After the update, the current ETag is `"note-1-v2"`:

| Client-Sent If-Match | Evaluation | PUT Result in Lab |
| --- | --- | --- |
| `If-Match: "note-1-v2"` | Strong match | **204** if body valid and replaceable |
| `If-Match: "note-1-v1"` | Stale validator | **412**, no write |
| `If-Match: W/"note-1-v2"` | **Not a strong match**, despite identical opaque tag | **412**, no write |
| `If-Match: *` | Resource currently exists | May return **204**, yet **no version control** |
| No `If-Match` | Rejected by lab policy | **428 Precondition Required** |

**`If-Match: *` is not a per-version optimistic concurrency lock.** It only requires the current representation to **exist** when evaluating the precondition, so it can still overwrite a recent update. APIs preventing lost updates need a **specific strong ETag** or another atomic mechanism.

### 5.2. Why Does a Stale If-Match Receive 412?

Client B read `"note-1-v1"` before A updated. B sends:

```http
PUT /notes/1 HTTP/1.1
Host: 127.0.0.1:8098
Content-Type: text/plain; charset=utf-8
If-Match: "note-1-v1"
Content-Length: 5

Gamma
```

The current ETag is now `"note-1-v2"`. The origin **does not perform the update** because strong comparison fails:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"error":"precondition_failed"}
```

**The error JSON body is only the lab contract; RFC does not require every 412 to use this exact schema.** After 412, another GET will still show `Beta`, not `Gamma`. Client B must read the new state and **decide how to merge/resolve the conflict** per business rules, rather than dropping `If-Match` and retrying blindly.

## 6. Lost Update with Two Clients: One Winner, One Rejected

| Time | Client A | Client B | Server State |
| --- | --- | --- | --- |
| t0 | GET → Alpha, ETag v1 | GET → Alpha, ETag v1 | Alpha / v1 |
| t1 | PUT Beta with If-Match v1 | Not sent yet | **Beta / v2**, A gets 204 |
| t2 | — | PUT Gamma with If-Match **v1** | **Unchanged**, B gets 412 |
| t3 | GET → Beta, v2 | GET → Beta, v2 | Beta / v2 |

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant B as Client B
    participant O as Origin note/1
    A->>O: GET /notes/1
    O-->>A: 200 Alpha, ETag "note-1-v1"
    B->>O: GET /notes/1
    O-->>B: 200 Alpha, ETag "note-1-v1"
    A->>O: PUT Beta, If-Match "note-1-v1"
    O-->>A: 204 No Content
    Note over O: State Beta, ETag becomes v2
    B->>O: PUT Gamma, If-Match "note-1-v1"
    O-->>B: 412 Precondition Failed
    Note over B,O: Gamma does not overwrite Beta
    B->>O: GET /notes/1
    O-->>B: 200 Beta, ETag "note-1-v2"
```

### 6.1. Atomicity Problem: Do Not Just Read ETag and Compare

A **broken** implementation:

```text
A reads version v1
B reads version v1
A sees If-Match v1 matches
B sees If-Match v1 matches
A writes Beta
B writes Gamma   <- lost update
```

Even with `If-Match`, if the server splits **read → check → write** into unprotected operations, two concurrent requests can still both pass the check.

With a database, an atomic **optimistic locking** pattern is:

```sql
UPDATE notes
SET content = :new_content, version = version + 1
WHERE id = :note_id
  AND version = :expected_version;
```

If **0 rows affected** in the appropriate context, the resource may have changed or been deleted; the server must inspect and return the right status (e.g., 412 for stale `If-Match`), never silently returning success. Ensure the ETag accurately reflects the representation's version and that transactions/constraints protect against races across all instances.

**In the lab:** We wrap the entire **check and mutation** inside `synchronized (LOCK)`, demonstrating race-free execution within a single JVM. This is **not** a distributed transaction solution across multiple nodes.

### 6.2. Idempotent PUT Still Needs If-Match

**PUT is idempotent** per HTTP semantics because the intended effect of repeating identical requests equals a single request. However, if two clients send **different content** to update the **same URI**, PUT's idempotency **does not prevent lost updates**. That is the purpose of strong validators and conditional requests.

## 7. Lab Server Design and Initial State

Local API:

```text
Base: http://127.0.0.1:8098

GET  /notes/1     -> 200 + text + ETag, or 304 with If-None-Match
HEAD /notes/1     -> 200/304, no content
PUT  /notes/1     -> 204 when If-Match valid, 412 when stale, 428 when missing
Other methods     -> 405 + Allow on /notes/1
Unknown URI       -> 404
```

| Lab Rule | Detail |
| --- | --- |
| Initial resource | `/notes/1` has text `Alpha` |
| Initial ETag | Strong `"note-1-v1"` |
| After valid PUT Beta | Text `Beta`, strong ETag `"note-1-v2"` |
| Representation media type | `text/plain; charset=utf-8` |
| GET cache directive | `Cache-Control: private, no-cache` |
| PUT response/error cache directive | `Cache-Control: no-store` |
| PUT body | Non-empty UTF-8 text, max 1024 bytes |
| PUT precondition | **Requires** `If-Match` per lab policy |
| ETag comparison | Single tag or `*`; lab does not implement tag lists |
| Storage | In-memory; restart resets to `Alpha`/v1 |

**HTTP limitations of this demo:** RFC 9110 allows **entity-tag lists** in conditional headers, multiple conditions, and detailed precedence rules. The lab code only supports **one tag or `*`** to test weak vs. strong comparison; it is not a complete implementation for production deployment.

## 8. Java 11+ HttpServer: ETag, If-None-Match, and If-Match

Create `EtagConditionalLabServer.java` **in your practice directory**. No Spring or database needed.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class EtagConditionalLabServer {
    private static final Object LOCK = new Object();
    private static final int MAX_BYTES = 1024;
    private static String note = "Alpha";
    private static int version = 1;

    static String etag() {
        return "\"note-1-v" + version + "\"";
    }

    static void sendJson(HttpExchange x, int status, String error)
            throws IOException {
        String json = "{\"error\":\"" + error + "\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set("Content-Type", "application/json");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }

    static void sendNoContent(HttpExchange x, int status)
            throws IOException {
        // Use -1: 204 and 304 have no body; do not auto-add CL.
        x.sendResponseHeaders(status, -1);
    }

    static void sendCurrent(HttpExchange x, boolean head)
            throws IOException {
        x.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        x.getResponseHeaders().set("ETag", etag());
        x.getResponseHeaders().set(
                "Cache-Control", "private, no-cache");
        if (head) {
            // HEAD has metadata, but sends NO representation content.
            sendNoContent(x, 200);
            return;
        }
        byte[] bytes = note.getBytes(StandardCharsets.UTF_8);
        x.sendResponseHeaders(200, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }

    static boolean isSupportedCondition(String raw) {
        // Demo supports only one tag or '*', not lists.
        return raw == null || !raw.contains(",");
    }

    static boolean strongIfMatch(String raw, String current) {
        if (raw == null) return false;
        String value = raw.trim();
        // '*' only requires representation existence: lab always has /notes/1.
        return value.equals("*") || value.equals(current);
    }

    static boolean weakIfNoneMatch(String raw, String current) {
        if (raw == null) return false;
        String value = raw.trim();
        if (value.equals("*")) return true;
        if (value.startsWith("W/")) {
            value = value.substring(2);
        }
        return value.equals(current);
    }

    static boolean allowedPlainText(String value) {
        return value != null && value.trim().matches(
                "(?i)text/plain(?:\\s*;\\s*charset\\s*=\\s*utf-8)?");
    }

    static String decodeUtf8(byte[] bytes) throws IOException {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException error) {
            return null;
        }
    }

    static void route(HttpExchange x) throws IOException {
        String method = x.getRequestMethod();
        String path = x.getRequestURI().getPath();
        System.out.println(method + " " + x.getRequestURI());

        if (!"/notes/1".equals(path)) {
            if ("HEAD".equals(method)) {
                sendNoContent(x, 404);
            } else {
                sendJson(x, 404, "not_found");
            }
            return;
        }
        if (!("GET".equals(method) || "HEAD".equals(method)
                || "PUT".equals(method))) {
            x.getResponseHeaders().set("Allow", "GET, HEAD, PUT");
            sendJson(x, 405, "method_not_allowed");
            return;
        }

        String ifMatch = x.getRequestHeaders().getFirst("If-Match");
        String ifNoneMatch = x.getRequestHeaders()
                .getFirst("If-None-Match");
        if (!isSupportedCondition(ifMatch)
                || !isSupportedCondition(ifNoneMatch)) {
            sendJson(x, 400, "lab_supports_one_etag_only");
            return;
        }

        synchronized (LOCK) {
            String current = etag();
            if ("GET".equals(method) || "HEAD".equals(method)) {
                // Precondition order matters: If-Match first.
                if (ifMatch != null && !strongIfMatch(ifMatch, current)) {
                    if ("HEAD".equals(method)) sendNoContent(x, 412);
                    else sendJson(x, 412, "precondition_failed");
                    return;
                }
                if (weakIfNoneMatch(ifNoneMatch, current)) {
                    x.getResponseHeaders().set("ETag", current);
                    x.getResponseHeaders().set(
                            "Cache-Control", "private, no-cache");
                    sendNoContent(x, 304);
                    return;
                }
                sendCurrent(x, "HEAD".equals(method));
                return;
            }

            // PUT: lab policy demands specific If-Match or '*'.
            if (!allowedPlainText(
                    x.getRequestHeaders().getFirst("Content-Type"))) {
                sendJson(x, 415, "unsupported_media_type");
                return;
            }
            byte[] bytes = x.getRequestBody().readNBytes(MAX_BYTES + 1);
            if (bytes.length > MAX_BYTES) {
                sendJson(x, 413, "too_large");
                return;
            }
            if (bytes.length == 0) {
                sendJson(x, 400, "body_required");
                return;
            }
            String replacement = decodeUtf8(bytes);
            if (replacement == null || replacement.trim().isEmpty()) {
                sendJson(x, 400, "invalid_or_blank_utf8");
                return;
            }
            if (ifMatch == null) {
                sendJson(x, 428, "if_match_required");
                return;
            }
            if (!strongIfMatch(ifMatch, current)) {
                sendJson(x, 412, "precondition_failed");
                return;
            }
            // If If-None-Match is also present, evaluate it for unsafe method:
            // match => 412 (NOT 304).
            if (weakIfNoneMatch(ifNoneMatch, current)) {
                sendJson(x, 412, "if_none_match_failed");
                return;
            }

            // Version check and mutation inside the same critical section.
            // PUT with identical text preserves ETag in the lab.
            if (!note.equals(replacement)) {
                note = replacement;
                version++;
            }
            x.getResponseHeaders().set("Cache-Control", "no-store");
            // Do not send new ETag in PUT response; client re-GETs.
            sendNoContent(x, 204);
        }
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            route(x);
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8098), 0);
        server.createContext("/", EtagConditionalLabServer::handle);
        server.start();
        System.out.println("Listening at http://127.0.0.1:8098");
        System.out.println("Initial /notes/1 = Alpha, ETag = "
                + etag());
    }
}
```

### 8.1. Limitations to Understand Before Using

- There is only **one existing resource** and one text selected representation. No database, file upload, auth, gzip, Vary, or multiple encoding variants.
- `If-Match`/`If-None-Match` syntax supports **one tag or wildcard**; it does not parse lists, entity-tags containing commas, or the full RFC 9110 grammar. Production use requires a compliant HTTP parser/validator.
- The lab **does not implement `If-Modified-Since`, `If-Unmodified-Since`, `If-Range`, Range responses**, or complex multiple-precondition combinations.
- PUT in the lab **requires `If-Match`** as a lost-update protection policy. In HTTP generally, `If-Match` is not mandatory on every PUT.
- `synchronized (LOCK)` protects **comparison and mutation** inside a single JVM, but does not resolve clustered/distributed write conflicts.
- Body size is limited to 1024 bytes and requires valid UTF-8; the code is purely a demo, lacking full quota, DoS, credential, CSP, CSRF, or full method-semantics controls.
- Error responses use simple JSON for readability, not RFC 9457 Problem Details. Error statuses/bodies should follow your API contract.

### 8.2. Running the Server

In terminal 1, inside the directory containing the file:

```bash
javac --add-modules jdk.httpserver EtagConditionalLabServer.java
java --add-modules jdk.httpserver EtagConditionalLabServer
```

Open terminal 2 to run `curl`. **Restart the server** whenever you want to reset to `Alpha`, ETag `"note-1-v1"`. If port 8098 is occupied, update it consistently across the server and all client URLs.

In Bash, the `curl` commands below use single quotes to preserve ETag quotes and UTF-8 bodies. In Windows PowerShell, call `curl.exe` if `curl` is aliased to `Invoke-WebRequest`; quoting may need adjustment.

## 9. Experiment A: GET 200 and Retrieving the Initial Strong ETag

**Start a fresh server** and run:

```bash
curl --http1.1 -i -v \
  -H 'Accept: text/plain' \
  'http://127.0.0.1:8098/notes/1'
```

Expect a response with fields similar to:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
ETag: "note-1-v1"
Cache-Control: private, no-cache
Content-Length: 5

Alpha
```

**Note-taking:** Record `ETag` **verbatim including the quotation marks**. `"note-1-v1"` is a strong entity-tag; the `"` quotes are part of the validator's syntax. Do not strip them and send `If-None-Match: note-1-v1`.

### 9.1. Separating Request and Response in Verbose Output

When using `curl -v`:

- Lines starting with `>` typically show **client → origin**.
- Lines starting with `<` typically show **origin → client**.
- The `>`/`<` markers are **how curl formats traces**, not bytes of the HTTP message.
- Curl may add `User-Agent`, `Accept`, or other fields; header order may differ from the sample.

Do not confuse curl's `Connected to...` notice with an HTTP status. The TCP connection may have been established before the HTTP request was sent, and a finished request may leave a persistent connection open for reuse.

### 9.2. An ETag Does Not Contain the Content Itself

Seeing:

```http
ETag: "note-1-v1"
```

does not mean the client can compute `Alpha` from the tag. An ETag **is not the content**, nor is it a cryptographic signature proving server authenticity. When a response has no body, the ETag alone cannot reconstruct the representation.

## 10. Experiment B: Matching If-None-Match Leads to 304

Holding the ETag from the previous GET, send:

```bash
curl --http1.1 -i -v \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

Lab server result:

```http
HTTP/1.1 304 Not Modified
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

**There is no response content in 304.** If `curl -i` shows no `Alpha`, that is **semantically correct**, not a server bug truncating the body.

Here curl is only issuing requests and printing responses; it **does not maintain a stored representation across separate invocations**. Thus curl's `304` output looks empty even though a real browser cache would display the stored `Alpha`.

### 10.1. Testing a Weak ETag with If-None-Match

```bash
curl --http1.1 -i \
  -H 'If-None-Match: W/"note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

The lab returns **304** because `If-None-Match` uses **weak comparison**. The `W/` prefix in the **request condition** does not require the original response ETag to be weak; what matters is the comparison rule and matching opaque-tag.

### 10.2. Testing an Old/Different ETag

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v0"' \
  'http://127.0.0.1:8098/notes/1'
```

Does not match the current validator, so the server returns **200** with body `Alpha` and `ETag: "note-1-v1"`.

**Self-check:** Two GETs to the exact same URI/method can receive different responses because their **request headers differ**. A conditional GET is not a new method: it is still GET.

## 11. Experiment C: PUT Missing Precondition Receives 428

The lab server requires the client to **prove which version it is updating**. Send a PUT with a valid body but no `If-Match`:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8098/notes/1'
```

Result:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/json
Cache-Control: no-store

{"error":"if_match_required"}
```

**428 does not say the tag was wrong**; it says the server requires **an appropriate conditional request that the client omitted**. In the lab, the specific policy is `If-Match`. If the client supplies an old or mismatched tag, the result is **412**, not 428.

### 11.1. Why Is Requiring If-Match an API Choice Rather Than a PUT Law?

HTTP does not mandate `If-Match` on every PUT across the Internet. An origin can accept unconditional PUTs, though on resources edited by multiple actors that risks lost updates. The lab API **deliberately requires** a write precondition and returns `428` so you see the distinction.

To fix the request:

1. GET the current resource and obtain its **strong ETag**.
2. Edit the representation the client wants to send.
3. PUT with `If-Match` carrying the **exact strong ETag received**.
4. If `412` returns, **re-read** and resolve the conflict; do not drop the condition to force the write.

## 12. Experiment D: PUT with Matching If-Match Receives 204

With a freshly restarted server or still at v1 (the GETs/428 above **did not mutate the resource**):

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8098/notes/1'
```

Expected:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**You cannot learn the new ETag from the PUT response above alone.** Re-GET:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8098/notes/1'
```

Expected response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
ETag: "note-1-v2"
Cache-Control: private, no-cache
Content-Length: 4

Beta
```

**If you re-run PUT Beta with `If-Match: "note-1-v1"`** after the tag moved to v2, the lab returns 412. This **does not contradict PUT's idempotency**: semantic idempotency does not mean a second conditional request with a stale validator must return success. RFC 9110 also allows a narrow exception where an origin can return 2xx if it verifies the requested change was already applied; the lab intentionally returns 412 for stale conditions to make them easy to observe.

### 12.1. 304 After Update Uses the New Tag

Try next:

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v2"' \
  'http://127.0.0.1:8098/notes/1'
```

Response **304**, no body. Conversely:

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

Response **200**, body `Beta` because v1 is stale. **304 does not mean "the resource never changed"**; it only says the evaluated condition **matches the current selected representation**.

## 13. Experiment E: Stale If-Match and Weak If-Match Receive 412

The current ETag is now `"note-1-v2"`, body `Beta`.

### 13.1. Client B Holds the Stale Tag

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

The origin returns **412** and does not write `Gamma`. Verify:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8098/notes/1'
```

It must still be `Beta` and `"note-1-v2"`.

### 13.2. Weak Tags Are Unsuitable for Conditional Writes

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: W/"note-1-v2"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

**412**, even though the inner `"note-1-v2"` matches the current strong tag. `If-Match` must use **strong comparison** and cannot ignore the `W/` prefix to treat them as equal.

### 13.3. Both If-Match and If-None-Match

If a PUT sends both:

```http
If-Match: "note-1-v2"
If-None-Match: "note-1-v2"
```

then `If-Match` **passes**, yet `If-None-Match` **fails** (because the current representation matches the "none" condition). On the unsafe method PUT, the lab responds with **412**, **not 304**.

**Other HTTP conditions:** When both `If-Match` and `If-Unmodified-Since` are present, RFC 9110 specifies evaluating `If-Match` and ignoring the corresponding date condition; `If-None-Match` likewise has precedence rules over `If-Modified-Since`. The lab does not implement date fields; do not extend logic yourself by arbitrarily substituting `Last-Modified` for a strong ETag.

## 14. Two Clients A/B: Running a Reproducible Race

**Restart the server** to return to `Alpha`/v1, then imagine terminals A and B as two independent clients.

**Step 1 — A reads:**

```bash
curl --http1.1 -i 'http://127.0.0.1:8098/notes/1'
```

**Step 2 — B also reads before anyone updates:**

```bash
curl --http1.1 -i 'http://127.0.0.1:8098/notes/1'
```

Both hold `"note-1-v1"`.

**Step 3 — A updates to Beta with v1:**

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8098/notes/1'
```

A receives **204**; server transitions to `Beta`/v2.

**Step 4 — B still uses v1 to update to Gamma:**

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

B receives **412**, no write.

**Step 5 — Both verify:**

```bash
curl --http1.1 -i 'http://127.0.0.1:8098/notes/1'
```

Result is **Beta/v2**, not Gamma. This **simulates two clients reading the same snapshot and submitting two writes sequentially**; it reproduces stale-validator conflicts without launching two threads. On a real concurrent server, the check-and-update step must remain **atomic**.

### 14.1. What If B Still Wants to Edit After Receiving 412?

B should not merely change the header to `If-Match: "note-1-v2"` and blindly resend its old body without understanding what changed. A proper workflow:

1. GET the latest copy, reading `Beta` and `"note-1-v2"`.
2. Compare A's edit with B's intended edit.
3. Decide to discard B's change, merge contents, or **intentionally** overwrite per business rules.
4. Only after that decision, build a new request with the **new ETag**.

**Merely doing a GET to grab the new tag and resending `Gamma` is not "conflict resolution"**. That still overwrites A's data—the only difference is whether the client did so intentionally.

## 15. Additional Experiments: Wildcards and UTF-8 Bytes

**This section is a separate advanced exercise**. If you want to keep the worksheet state sequence at v2, restart the server before/after trying these.

### 15.1. If-Match: * Only Requires the Resource to Exist

Since `/notes/1` always exists in the lab:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: *' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8098/notes/1'
```

With a valid body, the lab returns **204**. However, `*` **does not check a specific v1/v2/v3 version**, so it is **not an option for preventing lost updates**. In real APIs, `*` may be rejected or restricted to existence checks depending on the contract.

### 15.2. If-None-Match: * Is for "Does Not Exist Yet" Conditions

On GET/HEAD to an existing resource, `If-None-Match: *` matches and can yield **304**. For an unsafe method when the resource already exists, this condition **fails**, usually returning **412**.

In APIs supporting create-if-absent, `If-None-Match: *` is commonly used on a **resource-creating PUT** to prevent overwriting an existing item. The lab server **has no create/delete endpoints**, so do not mistakenly try to create `/notes/2` with `If-None-Match: *` here.

### 15.3. ETag and Content-Length When Sending Unicode

If updating with the valid body:

```text
Cà phê
```

the body has **6 displayed characters**, yet **8 UTF-8 bytes**. For HTTP/1.1 framing with `Content-Length`, the correct value is `Content-Length: 8`. The Java code uses `getBytes(StandardCharsets.UTF_8)` when sending responses, not character counts.

When the body changes from `Beta` to `Cà phê`, the lab increments the version and issues a **new strong ETag** on the next GET. Unicode content does not mean ETag syntax uses Unicode; ETag is an opaque header field chosen by the origin.

## 16. Java 11+ HttpClient: Fetching Real ETags and Verifying 304/428/204/412

The `curl` section illustrated concrete tag values, whereas a real Java client **should not hardcode** `"note-1-v1"`. The client must extract the ETag from the **actual response** and pass it verbatim in conditional requests.

Create `EtagConditionalLabClient.java` in your practice directory:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class EtagConditionalLabClient {
    private static final URI NOTE =
            URI.create("http://127.0.0.1:8098/notes/1");

    static HttpRequest get(String ifNoneMatch) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(NOTE)
                .version(HttpClient.Version.HTTP_1_1)
                .GET();
        if (ifNoneMatch != null) {
            builder.header("If-None-Match", ifNoneMatch);
        }
        return builder.build();
    }

    static HttpRequest put(String replacement, String ifMatch) {
        HttpRequest.Builder builder = HttpRequest.newBuilder(NOTE)
                .version(HttpClient.Version.HTTP_1_1)
                .header("Content-Type", "text/plain; charset=utf-8");
        if (ifMatch != null) {
            builder.header("If-Match", ifMatch);
        }
        return builder.PUT(HttpRequest.BodyPublishers.ofString(
                replacement, StandardCharsets.UTF_8)).build();
    }

    static HttpResponse<byte[]> send(HttpClient client,
            HttpRequest request) throws Exception {
        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());
        System.out.printf("%s %s -> %d%n",
                request.method(), request.uri(), response.statusCode());
        System.out.println("  ETag: " + response.headers()
                .firstValue("ETag").orElse("(absent)"));
        System.out.println("  Body bytes: " + response.body().length);
        if (response.body().length > 0) {
            System.out.println("  Body UTF-8: " + new String(
                    response.body(), StandardCharsets.UTF_8));
        }
        return response;
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // A. Fetch full representation and real validator.
        HttpResponse<byte[]> first = send(client, get(null));
        if (first.statusCode() != 200) {
            throw new IllegalStateException("Initial GET must be 200");
        }
        String firstEtag = first.headers()
                .firstValue("ETag").orElseThrow();
        if (firstEtag.startsWith("W/")) {
            throw new IllegalStateException(
                    "Weak ETag is not suitable for If-Match");
        }
        String original = new String(
                first.body(), StandardCharsets.UTF_8);
        // Always choose content differing from current, even if lab ran before.
        String replacement = original.equals("Beta") ? "Gamma" : "Beta";

        // B. Matching ETag -> conditional GET gets 304, 0 body bytes.
        HttpResponse<byte[]> unchanged =
                send(client, get(firstEtag));
        if (unchanged.statusCode() != 304
                || unchanged.body().length != 0) {
            throw new IllegalStateException("Expected bodyless 304");
        }
        // A real cache keeps original from first and reuses it.
        System.out.println("Stored body still: " + original);

        // C. PUT missing If-Match: lab policy returns 428.
        HttpResponse<byte[]> missing =
                send(client, put(replacement, null));
        if (missing.statusCode() != 428) {
            throw new IllegalStateException("Expected 428");
        }

        // D. PUT with strong ETag: update succeeds, 204 response.
        HttpResponse<byte[]> updated =
                send(client, put(replacement, firstEtag));
        if (updated.statusCode() != 204
                || updated.body().length != 0) {
            throw new IllegalStateException("Expected bodyless 204");
        }

        // E. Stale ETag with different body: must not overwrite.
        String staleReplacement =
                replacement.equals("Gamma") ? "Beta" : "Gamma";
        HttpResponse<byte[]> stale =
                send(client, put(staleReplacement, firstEtag));
        if (stale.statusCode() != 412) {
            throw new IllegalStateException("Expected 412");
        }

        // F. Re-read new strong ETag issued by origin.
        HttpResponse<byte[]> afterUpdate = send(client, get(null));
        if (afterUpdate.statusCode() != 200) {
            throw new IllegalStateException("Expected 200");
        }
        String currentBody = new String(
                afterUpdate.body(), StandardCharsets.UTF_8);
        String currentEtag = afterUpdate.headers()
                .firstValue("ETag").orElseThrow();
        if (!currentBody.equals(replacement)
                || currentEtag.equals(firstEtag)) {
            throw new IllegalStateException("Lost update or stale ETag");
        }

        // G. Revalidate new version -> 304 with new validator.
        HttpResponse<byte[]> fresh =
                send(client, get(currentEtag));
        if (fresh.statusCode() != 304) {
            throw new IllegalStateException("Expected 304");
        }
        System.out.println("PASS: no lost update in local scenario");
    }
}
```

### 16.1. Running the Java Client

Keep the server from Section 8 running, open a terminal:

```bash
javac EtagConditionalLabClient.java
java EtagConditionalLabClient
```

On a freshly restarted server, the main statuses in sequence will be:

```text
GET /notes/1 -> 200 (Alpha, ETag v1)
GET /notes/1, If-None-Match v1 -> 304 (0 body bytes)
PUT /notes/1, no If-Match -> 428
PUT /notes/1, If-Match v1 -> 204 (0 body bytes)
PUT /notes/1, stale If-Match v1 -> 412
GET /notes/1 -> 200 (Beta, ETag v2)
GET /notes/1, If-None-Match v2 -> 304 (0 body bytes)
```

**This table summarizes expected outcomes, not verbatim program output**. The code prints full URLs, ETags, and body bytes. If re-run while the note is `Beta`, the client picks `Gamma` as the replacement to ensure a new version is produced.

### 16.2. Why Use BodyHandlers.ofByteArray()?

A `304`/`204` response **has no content**; checking `byte[].length` lets learners verify it is truly **0 body bytes**, not a JSON string `null` or `{}`. On GET `200`, the UTF-8 bytes are decoded into a String for display.

**Java HttpClient manages HTTP framing**. Do not inject `Content-Length` using `String.length()` for Unicode. To observe actual bytes or headers like `Content-Length`, use `curl -v`, appropriate packet inspection, or response headers; the Java API handles transport/framing automatically.

### 16.3. Why Does the Code Not Auto-Follow Redirects?

Because this lesson focuses on **conditional requests**. The lab server does not redirect, yet `Redirect.NEVER` ensures results are not silently altered if a reverse proxy/middleware later introduces redirects. In real applications, when an unsafe request redirects to another origin, clients need strict policies on credentials, body replay, and targets.

## 17. 304 and Cache: The Stored Response Does Not Live Inside 304 Itself

Look at a cache flow:

```mermaid
flowchart TD
    A["Client has stored response for URI/variant?"] --> B{"Has matching stored ETag?"}
    B -->|"No"| C["Normal GET"]
    B -->|"Yes"| D["GET + If-None-Match"]
    D --> E{"Origin returns status?"}
    E -->|"304"| F["Update cache metadata and use valid stored body"]
    E -->|"200"| G["Store/display new representation if permitted"]
    E -->|"Other error"| H["Handle error per cache/API policy"]
    C --> G
```

**Key condition:** Only when **an appropriate stored representation exists** and caching/revalidation rules are satisfied does the client reuse the old body. A standalone `curl` command receiving `304` **does not magically have `Alpha` in its output body**.

### 17.1. 304 Metadata Updates the Cached Response

A `304` response can carry metadata such as `Date`, `ETag`, `Cache-Control`, `Vary`, `Expires`, and `Content-Location` when applicable. Caches follow RFC 9111 rules to identify the stored response(s) being updated and merge metadata; **never append a 304 body onto an old body**.

**Do not turn 304 into 200 by blindly attaching a body without checking the cached variant**, as you might serve the wrong response when content negotiation produces different representations.

### 17.2. Vary and Content Negotiation

A real API may return:

```http
Vary: Accept-Language
ETag: "article-vi-v3"
Content-Type: text/html; charset=utf-8
```

for a Vietnamese request, and a different representation for English. Here the cache must pick the right variant per `Vary` before using a stored response or conditional metadata.

Similarly, `Content-Encoding: gzip` makes the **encoded representation bytes** differ from identity. If two selected representations have different bytes, **do not reuse the exact same strong ETag for both** as if they were byte-for-byte identical. The lab omits `Vary`/gzip to keep comparisons straightforward.

### 17.3. Last-Modified and If-Modified-Since

Besides ETags, HTTP has time-based validators:

```http
Last-Modified: Sun, 29 Nov 2026 09:30:00 GMT
If-Modified-Since: Sun, 29 Nov 2026 09:30:00 GMT
```

These timestamps are **illustrative examples**, not runtime server timestamps. Date-based validators may lack sufficient resolution to guard against concurrent updates occurring close together. `If-None-Match` takes precedence over `If-Modified-Since` per RFC 9110 conditions when both appear. For version-safe writes, **strong ETag + If-Match** is generally more suitable than relying solely on timestamps.

## 18. HTTP Statuses 412, 428, 409, and Retries: How Do They Differ?

| Scenario | Usually Appropriate Status | Reason |
| --- | --- | --- |
| Client PUT omits condition, origin requires If-Match | **428** | Missing policy-required precondition |
| PUT has If-Match with stale validator | **412** | HTTP precondition failed |
| GET has If-None-Match matching current | **304** | No need to resend selected representation |
| GET has If-None-Match not matching | **200** | Return current representation |
| PUT has matching If-Match and updates | **204** in lab | Success, no response content |
| Syntactically valid request has non-precondition business conflict | May be **409** | E.g., unique business rule on resource |
| Client write sends wrong media type | **415** in lab | Body type unsupported by endpoint |
| Client requests nonexistent URI | **404** | Target resource does not exist |

**412 does not mean "the server is broken."** It is typically the desired signal of optimistic concurrency: the server **protected data** by rejecting an update based on an old copy.

### 18.1. Timeout After PUT: Losing the Response Does Not Mean the Update Failed

Suppose a client sends PUT with `If-Match: "note-1-v1"`, the origin **writes Beta/v2**, and the connection drops **before the client receives 204**.

- The client cannot know from the timeout alone whether the request was applied.
- If it **retries the same PUT with If-Match v1**, the origin may return **412** because the current tag is now v2.
- The `412` response **does not prove the first PUT failed**; the first attempt may have succeeded.
- The client should re-GET and reconcile state before deciding the next step.

HTTP PUT is idempotent in intended effect, yet **lacks exactly-once delivery**. For complex operations or non-idempotent methods like POST, an API may need idempotency keys, operation IDs, or dedicated transactions.

### 18.2. Exception Returning 2xx When Change Was Already Applied

RFC 9110 notes a special case: an origin **may** return a success response when it verifies the requested state change was already applied previously, rather than strictly returning 412 on a stale condition, subject to validator constraints. **The lab does not implement this exception**; it always returns 412 when `If-Match` mismatches so the exercise stays reproducible.

Do not build client logic that says "treat 412 as update succeeded"—always **GET and verify**.

### 18.3. What If There Is No ETag?

Not every resource or server emits strong ETags. Clients must check which alternative validators the API provides and what conditional write policy it supports. You can use a version field in the representation with atomic compare-and-set per the contract, or date-based conditional headers where suitable, yet **never invent an ETag** or pretend a weak ETag has strong semantics.

## 19. Reading Raw HTTP/1.1, Content-Length, and Bodyless Responses

The PUT request from Section 12 shown with symbolic CRLF markers:

```text
PUT /notes/1 HTTP/1.1\r\n
Host: 127.0.0.1:8098\r\n
Content-Type: text/plain; charset=utf-8\r\n
If-Match: "note-1-v1"\r\n
Content-Length: 4\r\n
\r\n
Beta
```

On the HTTP/1.1 wire, each `\r\n` corresponds to **2 bytes** `0D 0A`; `\r\n\r\n` separates headers from content. `Content-Length: 4` counts only the `Beta` body, **excluding request-line, headers, and CRLFCRLF**.

**304 and 204 have no response content.** The lab server sends no `Content-Length` on either status. Note the differing RFC rules: `204` **must not contain Content-Length**, whereas `304` **may** carry Content-Length when obeying rules about the corresponding GET's length, yet **still has no response content**. Do not mistake length metadata for the server actually transmitting a 304 body.

### 19.1. HEAD Also Has No Response Content

Try:

```bash
curl --http1.1 --head \
  'http://127.0.0.1:8098/notes/1'
```

The lab returns status `200` and metadata like ETag, Content-Type, and Cache-Control, **with no body**. With conditional HEAD:

```bash
curl --http1.1 --head \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8098/notes/1'
```

If the current tag is v1, the response is **304**, also with no content. If you already updated to v2, the result is **200** with v2 metadata. Do not arbitrarily substitute `curl -X HEAD` for `--head`, because forcing the method token does not always put curl into proper HEAD response-reading mode.

### 19.2. Chunked and Persistent Connections

In HTTP/1.1, framing can rely on `Content-Length`, `Transfer-Encoding: chunked`, or special status/method rules. **A sender must not send Content-Length in a message containing Transfer-Encoding**. HTTP/1.1 parsers must distinguish message boundaries to prevent incomplete responses and request smuggling.

TCP connections can be **reused** across multiple HTTP exchanges. A bodyless `304` response does not mean the client must close the connection; status-based framing marks the end of the message.

## 20. HTTP/2 and HTTP/3: Unchanged Semantics for ETag/304/412

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Request | `GET /notes/1 HTTP/1.1` + `Host` | `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Response status | `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| Request validators | `If-None-Match` / `If-Match` header lines | HTTP fields in HEADERS blocks | HTTP fields in HEADERS blocks |
| Response ETag | HTTP field line | HTTP field | HTTP field |
| Representation body | HTTP/1.1 content framing | DATA frames/streams, HPACK for headers | QUIC streams, QPACK for headers |
| Connection | TCP | TCP | QUIC |
| Strong/weak comparison rules | RFC 9110 | **Unchanged** | **Unchanged** |
| Does 304 have response content? | **No** | **No** | **No** |

**Do not treat DevTools showing `ETag: "..."` in HTTP/2 as a literal HTTP/1.1 header line on the wire**. HTTP/2 and HTTP/3 use frames and compressed header blocks; applications still observe the fields with the same HTTP semantics.

## 21. Security and Reliability of ETags

- **ETag is not an authentication/authorization mechanism.** Holding the right ETag does not prove permission to edit a resource; production APIs still require authentication and authorization.
- **ETags can become tracking identifiers** if a server assigns user-specific persistent values and shared/private caches are misconfigured. Never use validators as secret user identifiers.
- **Private responses and Vary:** If a representation varies by session, language, or content encoding, validators/caches must align with the selected representation. Shared caches must never serve one user's private content to another.
- **Do not forward credentials indiscriminately across redirects**. If a PUT redirects to another origin, clients must enforce policies on body replay and keeping `Authorization`/cookies.
- **Do not retry after 412 by stripping the precondition**. That defeats lost-update protection.
- **Do not hold a global lock for the entire response duration in production** as the demo server does. With databases, use atomic transactions/compare-and-set and handle races across multiple nodes.
- **Do not assume 304 has a body** and parse empty data as a new representation; use an appropriate stored representation.
- **Do not log tokens or sensitive content alongside ETags** in study reports. Use only test data and localhost.

## 22. Worksheet Table: Recording the State Sequence Yourself

For deterministic results, **restart the server** and execute these steps in order with no concurrent PUTs from other clients:

| # | Request | Request Conditional Header | Expected Status | Response Body | State and Current ETag After Step |
| --- | --- | --- | --- | --- | --- |
| 1 | GET /notes/1 | None | **200** | `Alpha`, 5 bytes | Alpha / v1 |
| 2 | GET /notes/1 | `If-None-Match: "note-1-v1"` | **304** | **None** | Alpha / v1 |
| 3 | GET /notes/1 | `If-None-Match: W/"note-1-v1"` | **304** | **None** | Alpha / v1 |
| 4 | GET /notes/1 | `If-None-Match: "note-1-v0"` | **200** | `Alpha` | Alpha / v1 |
| 5 | PUT /notes/1, `Beta` | No If-Match | **428** | Error JSON | Alpha / v1 |
| 6 | PUT /notes/1, `Beta` | `If-Match: "note-1-v1"` | **204** | **None** | Beta / v2 |
| 7 | GET /notes/1 | None | **200** | `Beta`, 4 bytes | Beta / v2 |
| 8 | GET /notes/1 | `If-None-Match: "note-1-v1"` | **200** | `Beta` | Beta / v2 |
| 9 | GET /notes/1 | `If-None-Match: "note-1-v2"` | **304** | **None** | Beta / v2 |
| 10 | PUT /notes/1, `Gamma` | `If-Match: "note-1-v1"` | **412** | Error JSON | Beta / v2 |
| 11 | PUT /notes/1, `Gamma` | `If-Match: W/"note-1-v2"` | **412** | Error JSON | Beta / v2 |
| 12 | GET /notes/1 | None | **200** | `Beta` | Beta / v2 |

**Note:** This table shows **lab expectations**, not your measurements. Fields like `Date` or header ordering vary by runtime. Record observed values, even if they differ from the sample because the server was already running or another request intervened.

### 22.1. Trace Table Template for Submission

| Field to Record | Actual Value from curl/Java |
| --- | --- |
| Request method and URI | … |
| `If-None-Match` or `If-Match` | … / absent |
| Request `Content-Type` | … / absent |
| Request body UTF-8 bytes | … |
| Response status | … |
| Response `ETag` | … / absent |
| Response `Cache-Control` | … |
| Response `Content-Length` | … / absent |
| Response body bytes | … |
| Client-side stored representation (if any) | … |
| Actual origin state after request | … |
| Tool evidence | `curl -v` / Java / logs |
| Concurrency conflict? | … |

### 22.2. Four Mandatory Questions in the Report

1. Why did request #2 not receive the `Alpha` body while request #4 did?
2. Why did request #5 receive 428, whereas requests #10 and #11 received 412?
3. Why was ETag v1 **no longer valid for PUT** after A updated to v2?
4. Why must `If-Match: *` not be used instead of a specific strong ETag when the goal is preventing lost updates?

## 23. Troubleshooting Table for Experiments

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| GET returns v2 at the very start | Server had a prior PUT | Restart server if v1/Alpha desired |
| 304 with no text visible | **Expected:** 304 has no body | Use stored representation; do not parse 304 body |
| 304 occurs even with `W/"..."` | **Expected:** If-None-Match uses weak comparison | Contrast with If-Match |
| PUT with weak tag gets 412 | **Expected:** If-Match uses strong comparison | GET to obtain a strong validator |
| PUT without If-Match gets 428 | API policy demands precondition | Send specific strong ETag |
| Stale PUT gets 412 | Client copy outdated due to concurrent update | Re-GET, merge, or resolve conflict |
| `If-Match: *` updates even when tag changed | Wildcard only checks existence | Use strong ETag to lock version |
| PUT with same text `Beta` keeps same ETag | Lab increments version only when content bytes change | Do not assume every PUT generates a new ETag |
| PUT 204 lacks ETag | Lab intentionally omits validator on successful PUT response | Re-GET to obtain current ETag |
| Empty 204 fails JSON parsing | 204 has no content | Never invoke JSON parser when body does not exist |
| `Content-Length` differs from Vietnamese char count | UTF-8 uses multibyte characters | Count `getBytes(UTF_8).length` |
| `Cache-Control: no-cache` read as forbidding storage | Confused with `no-store` | Revalidate before reusing stored response |
| Curl gets 304 without displaying cached copy | Standalone curl invocations do not keep stored representations | Use browser cache or client-side storage |
| ETag differs between gzip and identity | Selected representation data differs | Check Content-Encoding, Vary |
| GET gets 400 when sending a list of ETags | Lab supports only one tag or `*` | Use single-tag demo; production must parse properly |
| PUT returns 415 | Content-Type is not `text/plain` per lab | Send matching media type and content |
| PUT returns 413 | Body exceeds 1024 bytes | Shrink demo body |
| Body updated despite client timeout | Response lost after server already wrote | Re-GET; do not retry blindly |
| Connection refused | Server not listening / wrong port | Check listener; **never invent HTTP 503** |
| Proxy returns 412/428 differently from origin | Conditional policy differs at server vs. gateway | Check logs, headers, and response ownership |
| HTTP/2 DevTools lacks raw HTTP/1.1 start-line | H2 transmits HEADERS/DATA frames | Check protocol; do not infer raw bytes from UI |

## 24. Self-Practice Exercises

### Exercise 1 — Which Response Emits the ETag?

A GET returns `200 OK`, body `Alpha`, and `ETag: "note-1-v1"`. Is ETag a request header or response header? Can the client compute `Alpha` from the ETag itself?

### Exercise 2 — Basic Conditional GET

A client holds body `Alpha` and ETag v1. It sends `If-None-Match: "note-1-v1"` while the current tag is still v1. Which status fits? Does the new response include body `Alpha`?

### Exercise 3 — No Cached Body

A client has never stored a representation, yet manually sends `If-None-Match` and gets 304. Does it have enough data from 304 alone to display the resource content?

### Exercise 4 — Strong vs. Weak Comparison

Current ETag is `"note-1-v2"`. Compare the outcome of `If-None-Match: W/"note-1-v2"` on GET with `If-Match: W/"note-1-v2"` on PUT.

### Exercise 5 — 304 After Resource Changes

The resource moved from v1 to v2. Does conditional GET with `If-None-Match: "note-1-v1"` return 200 or 304? What about `If-None-Match: "note-1-v2"`?

### Exercise 6 — 428

The lab requires every PUT to carry `If-Match`. A client sends PUT Beta with the right Content-Type but omits the header. Which status? Is this a "mismatched ETag"?

### Exercise 7 — 204

A client PUTs Beta with strong `If-Match: "note-1-v1"` while the current tag is v1. What status does the lab return? Does it have content or `Content-Length`?

### Exercise 8 — 412

After A successfully PUTs Beta, client B still uses tag v1 to PUT Gamma. How should the server respond when using strong comparison?

### Exercise 9 — Lost Update

If a server checks the tag, releases the lock, and then writes in a separate step, two clients can both pass the check and cause what problem?

### Exercise 10 — PUT and Idempotency

Because PUT is idempotent, can we drop `If-Match` in every multi-user application and still avoid lost updates?

### Exercise 11 — If-Match Wildcard

A current representation exists. `If-Match: *` allows PUT in the lab. Does that prove the client read the exact current version?

### Exercise 12 — If-None-Match Wildcard

Explain the difference between `GET + If-None-Match: *` when the resource exists and the intent of `PUT + If-None-Match: *` to create-if-absent in another API.

### Exercise 13 — Unsafe Method + If-None-Match

A client sends a PUT with both a matching strong `If-Match` and an `If-None-Match` that also matches the current ETag. Does the server return 304 or 412? Why?

### Exercise 14 — Status 409 or 412?

A PUT request has a stale ETag and could also conflict with a business rule. Which status directly reflects an HTTP precondition failure? What kind of problem does 409 fit?

### Exercise 15 — Unicode Content-Length

A PUT body is UTF-8 `Cà phê` with no trailing newline. How many bytes long is the body, and why can't you use displayed character count?

### Exercise 16 — HEAD

HEAD carries `If-None-Match` matching the current representation. Can the response be 304? Can it send a representation body?

### Exercise 17 — Cache-Control: private, no-cache

A student claims: "`no-cache` forbids browsers from storing the body, so ETag is useless." Is that statement true or false?

### Exercise 18 — 304 and 204

Both statuses have no response content. Do they share the same semantics? Can `Content-Length` be sent in `304` and `204` under the exact same rule?

### Exercise 19 — Content Negotiation

The same URI serves JSON and HTML, or gzip and identity, with different byte sequences. Can you arbitrarily share one **identical strong ETag** across all of them for client caching/`If-Match`?

### Exercise 20 — Lost Response

A client PUTs Beta with If-Match v1; the connection drops before receiving a status. Retrying with the same condition gets 412. Can you conclude the first attempt definitely failed to write? What should you do?

### Exercise 21 — If-Match on DELETE

A real API supports DELETE with `If-Match`. Why should a client wanting to delete only the exact version it reviewed send a strong validator? Which status typically reflects a stale precondition?

### Exercise 22 — Lab Server Rules

The lab supports only a single ETag per conditional header and returns 400 if a list is sent. Does that mean ETag lists are invalid per the HTTP standard?

### Exercise 23 — No ETag

An API emits no ETag for a resource. Can the client invent `"note-1-v1"` and send it in `If-Match`? What other write-protection options exist?

### Exercise 24 — HTTP/2

DevTools reports a response over `h2`, status 304, and an ETag header. Can you conclude the wire contains literal `HTTP/1.1 304 Not Modified\r\n`? Does the meaning of 304 change?

### Exercise 25 — Two-Client Case Study

Using two terminals A and B, both GET Alpha/v1; A PUTs Beta/v1 and receives 204; B PUTs Gamma/v1 and receives 412. Build a state table after each step and explain why Gamma was not written.

### Exercise 26 — Full Experiment

Run a fresh server and collect at least **seven traces**:

1. Initial GET 200.
2. GET + If-None-Match v1 → 304.
3. PUT missing If-Match → 428.
4. PUT If-Match v1 → 204.
5. GET 200 new version v2.
6. PUT stale If-Match v1 → 412.
7. GET + If-None-Match v2 → 304.

Record method, request target, ETag condition, response status, body bytes, origin state, and evidence source.

## 25. Answers and Explanations

**Exercise 1.** `ETag` is a **response validator header field** in the example. The client cannot decode `Alpha` from `"note-1-v1"`; the tag is an opaque identifier for the selected representation.

**Exercise 2.** **304 Not Modified**; the response **carries no Alpha body**. If an appropriate cached representation exists, the client can reuse it after updating metadata per the rules.

**Exercise 3.** **No.** 304 contains no fresh representation body. A client with no stored representation must GET the appropriate full copy rather than reconstructing content from the tag.

**Exercise 4.** `If-None-Match: W/"note-1-v2"` on GET **weak-matches**, yielding **304** in the lab. `If-Match: W/"note-1-v2"` on PUT **fails strong comparison**, yielding **412**.

**Exercise 5.** With current v2, `If-None-Match` v1 **does not match → 200** with the new body; `If-None-Match` v2 **matches → 304** with no body.

**Exercise 6.** **428 Precondition Required** per lab policy. The header is missing, rather than a sent validator failing to match.

**Exercise 7.** **204 No Content**. No response content; a `204` response **must not send Content-Length** per RFC 9110.

**Exercise 8.** With current v2, stale `If-Match` v1 **fails → 412**, and the server does not write Gamma. B should re-GET and resolve the conflict.

**Exercise 9.** Both clients can read v1 and pass the check, then the later write **silently overwrites the earlier update**. Atomic compare-and-set/transactions or equivalent synchronization is required.

**Exercise 10.** **No.** PUT idempotency addresses repeating **the same request**; two clients writing **different values** can still cause lost updates without version control.

**Exercise 11.** **No.** Wildcard only checks that the current representation **exists**, not that the client knows its version. Use a specific strong ETag when guarding concurrent updates.

**Exercise 12.** GET with `If-None-Match: *` on an existing resource can return **304**. In create-if-absent PUT in another API, `If-None-Match: *` succeeds when **no current representation exists**; if one exists, the unsafe update is rejected, usually with **412**.

**Exercise 13.** **412**, because a matching `If-None-Match` causes the precondition to fail for an unsafe method. **304** applies to GET/HEAD when `If-None-Match` matches in the appropriate context.

**Exercise 14.** **412 Precondition Failed** directly reflects an unmet HTTP conditional precondition. **409 Conflict** fits business/resource-state conflicts not necessarily tied to an ETag precondition.

**Exercise 15.** `Cà phê` is **8 UTF-8 bytes**, not 6 displayed characters; `à` and `ê` encode across multiple bytes.

**Exercise 16.** **Yes**, a conditional HEAD can receive **304** when applicable; a HEAD response **has no content** whether status is 200 or 304.

**Exercise 17.** **False.** `no-cache` does not forbid storage; it requires **revalidation before reuse**; `private` restricts shared caches. It differs from `no-store`.

**Exercise 18.** **Different.** 304 is the outcome of conditional cache validation; 204 is a successful operation with no response content. `204` **MUST NOT send Content-Length**; `304` has an exception **allowing Content-Length** per rules for the corresponding body, while still having **no response content**.

**Exercise 19.** **No, not arbitrarily.** A strong ETag must reflect the selected representation with strong fidelity; representations with different bytes generally require distinct strong validators. Check `Vary` and `Content-Encoding` when caching/validating.

**Exercise 20.** **You cannot conclude the first attempt failed.** The origin may have updated to Beta/v2 before the client lost the response. Re-GET, inspect body/ETag, and reconcile before retrying or merging.

**Exercise 21.** Conditional DELETE with strong `If-Match` ensures deletion happens only if the selected representation still matches the version the client saw. Stale preconditions usually return **412**; DELETE also requires authentication/authorization.

**Exercise 22.** **No.** RFC 9110 allows valid ETag lists; the lab **intentionally supports only single tags** for study and does not represent a production parser.

**Exercise 23.** **Do not invent ETags.** Look for server-provided strong validators, use a version field + atomic compare-and-set per the API contract, or use supported date-based conditions. Without protection, accept or mitigate lost-update risk per business needs.

**Exercise 24.** **No.** HTTP/2 sends `:status: 304` and headers in HEADERS frames rather than a raw HTTP/1.1 status-line. Semantics of **304 still mean no response content**.

**Exercise 25.** A and B both hold Alpha/v1; A PUTs Beta with v1 → server becomes Beta/v2 and A receives 204; B PUTs Gamma with v1 → 412, server remains Beta/v2. Synchronized strong ETag checks and mutations prevented B from overwriting.

**Exercise 26.** Expected statuses on a fresh server: **200, 304, 428, 204, 200, 412, 304**. Initial GET/body Alpha is 5 bytes; after PUT/body Beta is 4 bytes; 304/204 have no content; 428/412 have lab error JSON. Do not copy expectations as measurements if your actual trace differs.

## 26. Self-Grading Rubric (100 Points)

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Understands strong/weak ETag and selected representation | 15 | Accurately compares If-None-Match/If-Match semantics |
| GET 200 and conditional GET 304 | 20 | Traces for 200 with body / 304 without body, stored representation |
| PUT 204, stale PUT 412, and missing precondition 428 | 20 | Request bodies, If-Match, statuses, and state verification |
| Two clients and atomic updates | 15 | A/B table, explains lost update and atomic comparison |
| Accurately reads headers/body/framing | 10 | Content-Type, Content-Length, Cache-Control, ETag |
| Java/curl practice | 10 | Submitted traces or outputs and stated demo limits |
| Cache, retry, and security | 5 | 304 metadata, timeouts, no secrets exposed |
| Presentation and verification sources | 5 | Answers, diagrams, and real data vs. assumptions |
| **Total** | **100** | Do not equate "it runs" with production QA readiness |

## 27. Pre-Submission Checklist

- [ ] Started the Java server on `127.0.0.1:8098` with dummy data.
- [ ] Tested initial GET and recorded the strong ETag **including quotation marks**.
- [ ] Distinguished `Content-Type`, `Content-Length`, `ETag`, and `Cache-Control`.
- [ ] Sent `GET + If-None-Match` matching and received **bodyless `304`**.
- [ ] Tested a weak tag with `If-None-Match` and explained weak comparison.
- [ ] Tested GET with a different ETag and received `200` with representation.
- [ ] Tested PUT missing `If-Match` and explained `428` per lab policy.
- [ ] Executed PUT with matching strong ETag and received **bodyless `204`**.
- [ ] Re-GET to read the new current ETag; did not increment v1 to v2 manually.
- [ ] Tested PUT with stale strong ETag and received `412` **without overwriting**.
- [ ] Tested weak `If-Match` and understood why it **did not match**.
- [ ] Verified `If-Match: *` **does not** prevent per-version lost updates.
- [ ] Explained the differences among `412`, `428`, `409`, and `304`.
- [ ] Simulated two clients A and B reading v1 and submitting conflicting writes.
- [ ] Verified the server retained the right content after 412 instead of trusting status alone.
- [ ] Stated the requirement for **atomic compare-and-set** across threads/nodes.
- [ ] Counted UTF-8 body bytes and distinguished start-line/headers/CRLFCRLF.
- [ ] Understood `304` requires a matching stored representation to reuse the old body.
- [ ] Understood `no-cache` differs from `no-store` and strong ETags bind to selected representations.
- [ ] Noted retry risks after timeouts and the need to re-read state.
- [ ] Sent no private data, real tokens, or credentials into the lab.
- [ ] Completed the worksheet, exercises, and rubric self-assessment.

## Key Takeaways

- **`ETag` is an opaque validator of a selected representation.** Strong ETags can guard writes; weak ETags suit weaker comparisons like cache revalidation.
- **`If-None-Match` uses weak comparison.** Matching conditional GET/HEAD typically gets **`304 Not Modified` with no body**; non-matching typically gets `200` with the current representation.
- **`If-Match` uses strong comparison.** Unsafe updates with a matching strong tag can proceed; stale tags typically get **`412 Precondition Failed`**.
- **`428 Precondition Required`** applies when an API requires a write precondition that the client omitted; this is **policy**, not mandatory on every PUT.
- **`If-Match: *` only requires the current representation to exist**, without verifying version. To prevent lost updates, use a **specific strong ETag** or an equivalent atomic mechanism.
- **The server must check the validator and mutate state consistently/atomically**, without leaving a race window between check and write.
- **`204` and `304` have no response content.** `204` must not send `Content-Length`; `304` has distinct rules for length metadata while still having no body.
- **`Cache-Control: no-cache` does not forbid storage**; it requires revalidation before reusing a stored response, unlike `no-store`.
- **Idempotent PUT does not automatically prevent two clients from writing different values**; `If-Match` guards an update against the state that was read.
- On timeout or 412, **re-GET/reconcile** before retrying; never drop preconditions just to force an overwrite.
- HTTP/1.1, HTTP/2, and HTTP/3 use different framing while **preserving the semantics of ETags, conditional requests, and status codes**.

### Standards and References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 validators (ETag/Last-Modified); §13 conditional requests, strong/weak comparison, If-Match, If-None-Match, precondition precedence; §15 statuses 200/204/304/412.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, revalidation, metadata updates from 304, Cache-Control, and Vary.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): CRLF, request/response framing, Content-Length, and Transfer-Encoding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, HEADERS/DATA frames, and streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP over QUIC and QPACK.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured API error format; the lab uses simple error JSON instead of full implementation.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback HTTP server for this lesson.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): sending conditional requests and reading status/headers/body.
