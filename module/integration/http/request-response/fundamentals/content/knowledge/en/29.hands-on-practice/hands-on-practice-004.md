# Experimenting with GET, HEAD, POST, PUT, PATCH, DELETE, and OPTIONS

In HTTP, the **method** indicates what kind of operation the client wants to perform on the **target resource**. The same URI, such as `/notes/1`, can accept `GET` to read, `HEAD` to retrieve metadata, `PUT` to replace entirely, `PATCH` to modify partially, `DELETE` to request deletion, and `OPTIONS` to query communication capabilities. `POST` typically sends data to a processing resource, such as `/notes` to create a note.

However, knowing method names is only the first step. In practice, you also need to **read the URL, request headers, request body, response status, ETag, Location, Allow, and response content accurately**; distinguish which methods are *safe* and which are *idempotent*; and understand why repeating `POST` can create two resources whereas repeating `DELETE` may receive a different status while remaining idempotent.

This lesson belongs to the **Hands-On Practice** chapter of the HTTP request–response fundamentals module. We will use a **Java 11+ server on loopback**, exercise all seven methods with `curl` and Java `HttpClient`, observe state changes, and cross-reference with raw HTTP/1.1 messages, caching, redirects, content negotiation, conditional requests, connections, and HTTP/2/3.

**Expected outcomes:** Run the lab, build a trace table for all seven methods, understand the exact meaning of each request–response pair, identify which request bodies are full representations versus patch documents, and explain safe/idempotent semantics along with statuses `200`, `201`, `204`, `304`, `404`, `405`, `412`, and `415`.

## 1. Map of the Seven HTTP Methods Before Experimenting

| Method | Primary Intent | Safe? | Idempotent per Semantics? | Common Statuses |
| --- | --- | --- | --- | --- |
| **`GET`** | Retrieve current representation of the target | **Yes** | **Yes** | `200`, `206`, `304`, `404` |
| **`HEAD`** | Retrieve metadata like GET without receiving response content | **Yes** | **Yes** | `200`, `304`, `404` |
| **`POST`** | Send representation for target to process per its semantics | No | **Not by default** | `200`, `201`, `202`, `204` |
| **`PUT`** | Create or replace target state with the sent representation | No | **Yes** | `200`, `201`, `204` |
| **`PATCH`** | Apply a set of changes according to a patch document format | No | **Not by default** | `200`, `204`; errors `409`/`412` |
| **`DELETE`** | Request removal of the target's association/state | No | **Yes** | `200`, `202`, `204`, `404` |
| **`OPTIONS`** | Query communication options/capabilities for target or server | **Yes** | **Yes** | `200`, `204` |

**Safe** means the client **does not request a state change** when using the method. The server may still write logs, increment statistics, or perform side effects not requested by the client. **Idempotent** means the **intended effect on the server of multiple identical requests is equivalent to a single request**, which does not mean every response must be identical.

**Note:** This table describes **standard semantics**; it does not promise every API supports all methods or that every endpoint returns the same status. For example, our lab endpoint allows `PUT` **only when the resource already exists**, even though HTTP `PUT` in general **can also create** new resources.

## 2. Lab Design: One Collection and Multiple Note Resources

Hypothetical server:

```text
Base URL: http://127.0.0.1:8094

POST     /notes       -> create a new note
OPTIONS  /notes       -> list methods supported by the collection

GET      /notes/{id}  -> read content
HEAD     /notes/{id}  -> view metadata, no body
PUT      /notes/{id}  -> replace entire content
PATCH    /notes/{id}  -> append text per lab contract
DELETE   /notes/{id}  -> delete note
OPTIONS  /notes/{id}  -> view supported methods and patch media type
```

We use **UTF-8 plain text** as the entire representation. A note can contain `Alpha`, `Beta`, or `Beta!`. This makes it easy to see the **exact number of content bytes** without adding external JSON libraries.

| Component | Lab Convention |
| --- | --- |
| Collection URI | `/notes` |
| Item URI | `/notes/1`, `/notes/2`, ... |
| Item representation | `text/plain; charset=utf-8` |
| POST body | Text content of the new note |
| PUT body | Full **replacement** text content |
| PATCH body | Text string to **append**, not a full representation |
| PATCH content type | `application/vnd.example.append-text` — **a custom illustrative format for this lab** |
| ETag | Hypothetical strong tag, shaped like `"note-1-v1"` |
| Cache | GET has `Cache-Control: private, no-cache`; other operations use `no-store` |
| Storage | Stored in RAM; restarting the server resets data |

**Warning about PATCH:** `application/vnd.example.append-text` is a **custom illustrative media type for this test API, not a standard registered patch document format for production**. It is defined here as "append the decoded UTF-8 bytes to the end of the current content." In real APIs, you may encounter **`application/json-patch+json`** (RFC 6902) or **`application/merge-patch+json`** (RFC 7396); they have **completely different** syntax and processing rules.

**Security scope:** The server listens only on `127.0.0.1`, with no accounts or personal data. Use only on a practice machine; do not expose the demo code to the Internet or use it instead of a production database.

## 3. Preparing Tools and Reading Results

You need **JDK 11+**, a terminal, and `curl`. The Java HttpClient track is an optional addition if you only want to use `curl`. A browser with **Developer Tools → Network** can help inspect traffic, though it is not the most convenient tool for sending every method without writing JavaScript.

Open a terminal to check:

```bash
java -version
javac -version
curl --version
```

These are only **commands for the learner to run**, not results measured on your machine. In Windows PowerShell, call `curl.exe` if `curl` is aliased to `Invoke-WebRequest`. The sample commands below use Bash shell syntax; PowerShell may require adjusting quoting.

### 3.1. Rules for Reading Traces

In the examples:

```http
POST /notes HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

**Method + request target + protocol** live in the HTTP/1.1 request-line; `Host` identifies the authority; `Content-Type` describes the request content; `Content-Length: 5` is the **5 ASCII bytes** of `Alpha`. The blank line between headers and body represents **CRLFCRLF** on the wire.

The server may return:

```http
HTTP/1.1 201 Created
Location: /notes/1
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Here `201` reports successful creation, `Location` points to the newly created resource, and the body reflects the stored text. **The client can send a new GET to Location** to inspect the resource, though `201` is not an automatic redirect.

## 4. State Model of the Operations

Assume the server has just restarted and has no notes yet:

```mermaid
stateDiagram-v2
    [*] --> Empty: server starts
    Empty --> Alpha: POST /notes with body Alpha
    Alpha --> Beta: PUT /notes/1 with body Beta
    Beta --> BetaBang: PATCH /notes/1 with body !
    BetaBang --> Deleted: DELETE /notes/1
    Deleted --> [*]
    note right of Alpha
      GET reads Alpha
      HEAD receives metadata only
      OPTIONS does not modify content
    end note
```

These states describe **note id=1 during a single lab run**. `GET`, `HEAD`, and `OPTIONS` do not request content modification; `POST` creates an item; `PUT` replaces it; `PATCH` applies an append operation; `DELETE` removes the item from the collection.

## 5. Writing a Java 11+ Server Supporting All Seven Methods

Create **your own practice file** `HttpMethodsLab.java` in a local directory you control, not inside a production project. The code below uses the `jdk.httpserver` module built into the JDK.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public class HttpMethodsLab {
    private static final Object LOCK = new Object();
    private static final Map<Integer, Note> NOTES = new HashMap<>();
    private static int nextId = 1;
    private static final int MAX_BODY_BYTES = 1024;
    private static final String PATCH_TYPE =
            "application/vnd.example.append-text";

    static final class Note {
        String text;
        int version = 1;
        Note(String text) { this.text = text; }
    }

    static String etag(int id, Note note) {
        return "\"note-" + id + "-v" + note.version + "\"";
    }

    static boolean hasMediaType(HttpExchange x, String expected) {
        String value = x.getRequestHeaders().getFirst("Content-Type");
        return value != null
                && value.split(";", 2)[0].trim().equalsIgnoreCase(expected);
    }

    static byte[] readLimited(HttpExchange x) throws IOException {
        // 1025 bytes signals that the request exceeds the lab limit.
        byte[] bytes = x.getRequestBody().readNBytes(MAX_BODY_BYTES + 1);
        return bytes.length > MAX_BODY_BYTES ? null : bytes;
    }

    static void cacheControl(HttpExchange x, String value) {
        x.getResponseHeaders().set("Cache-Control", value);
    }

    static void sendText(HttpExchange x, int status, String content)
            throws IOException {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        if (x.getResponseHeaders().getFirst("Cache-Control") == null) {
            cacheControl(x, "no-store");
        }
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }

    static void sendEmpty(HttpExchange x, int status) throws IOException {
        if (x.getResponseHeaders().getFirst("Cache-Control") == null) {
            cacheControl(x, "no-store");
        }
        // -1: send no response content (HEAD/204/304).
        x.sendResponseHeaders(status, -1);
    }

    static void setAllow(HttpExchange x, boolean collection) {
        if (collection) {
            x.getResponseHeaders().set("Allow", "POST, OPTIONS");
        } else {
            x.getResponseHeaders().set(
                    "Allow", "GET, HEAD, PUT, PATCH, DELETE, OPTIONS");
            x.getResponseHeaders().set("Accept-Patch", PATCH_TYPE);
        }
    }

    // Lab supports only one strong ETag or wildcard in If-Match.
    static boolean ifMatchFails(HttpExchange x, String currentTag) {
        String value = x.getRequestHeaders().getFirst("If-Match");
        return value != null
                && !value.equals(currentTag)
                && !value.equals("*");
    }

    // Lab supports only one tag or wildcard for conditional GET/HEAD.
    static boolean ifNoneMatchFails(HttpExchange x, String currentTag) {
        String value = x.getRequestHeaders().getFirst("If-None-Match");
        return value != null && (value.equals("*")
                || value.equals(currentTag)
                || value.equals("W/" + currentTag));
    }

    static void route(HttpExchange x) throws IOException {
        String method = x.getRequestMethod();
        String path = x.getRequestURI().getPath();
        System.out.println(method + " " + x.getRequestURI());

        if ("/notes".equals(path)) {
            if ("OPTIONS".equals(method)) {
                setAllow(x, true);
                sendEmpty(x, 204);
                return;
            }
            if (!"POST".equals(method)) {
                setAllow(x, true);
                sendText(x, 405, "Method Not Allowed");
                return;
            }
            if (!hasMediaType(x, "text/plain")) {
                sendText(x, 415, "Expected text/plain");
                return;
            }
            byte[] bytes = readLimited(x);
            if (bytes == null) {
                sendText(x, 413, "Body too large");
                return;
            }
            if (bytes.length == 0) {
                sendText(x, 400, "Body required");
                return;
            }
            String content = new String(bytes, StandardCharsets.UTF_8);
            int id = nextId++;
            NOTES.put(id, new Note(content));
            x.getResponseHeaders().set("Location", "/notes/" + id);
            sendText(x, 201, content);
            return;
        }

        if (!path.matches("/notes/[0-9]+")) {
            sendText(x, 404, "Not Found");
            return;
        }
        int id;
        try {
            id = Integer.parseInt(path.substring("/notes/".length()));
        } catch (NumberFormatException invalidId) {
            sendText(x, 404, "Not Found");
            return;
        }

        if ("OPTIONS".equals(method)) {
            setAllow(x, false);
            sendEmpty(x, 204);
            return;
        }
        if (!("GET".equals(method) || "HEAD".equals(method)
                || "PUT".equals(method) || "PATCH".equals(method)
                || "DELETE".equals(method))) {
            setAllow(x, false);
            sendText(x, 405, "Method Not Allowed");
            return;
        }

        Note note = NOTES.get(id);
        if (note == null) {
            sendText(x, 404, "Not Found");
            return;
        }

        String currentTag = etag(id, note);
        if ("GET".equals(method) || "HEAD".equals(method)) {
            x.getResponseHeaders().set("ETag", currentTag);
            cacheControl(x, "private, no-cache");
            if (ifMatchFails(x, currentTag)) {
                sendText(x, 412, "Precondition Failed");
                return;
            }
            if (ifNoneMatchFails(x, currentTag)) {
                sendEmpty(x, 304);
                return;
            }
            if ("HEAD".equals(method)) {
                x.getResponseHeaders().set(
                        "Content-Type", "text/plain; charset=utf-8");
                sendEmpty(x, 200);
            } else {
                sendText(x, 200, note.text);
            }
            return;
        }

        if ("PUT".equals(method) || "PATCH".equals(method)) {
            String requiredType = "PUT".equals(method)
                    ? "text/plain" : PATCH_TYPE;
            if (!hasMediaType(x, requiredType)) {
                sendText(x, 415, "Unsupported Media Type");
                return;
            }
            byte[] bytes = readLimited(x);
            if (bytes == null) {
                sendText(x, 413, "Body too large");
                return;
            }
            if (bytes.length == 0) {
                sendText(x, 400, "Body required");
                return;
            }
            if (ifMatchFails(x, currentTag)) {
                sendText(x, 412, "Precondition Failed");
                return;
            }
            String content = new String(bytes, StandardCharsets.UTF_8);
            if ("PUT".equals(method)) {
                note.text = content;        // Replace entire representation
            } else {
                note.text += content;       // Custom patch format: append
            }
            note.version++;
            sendEmpty(x, 204);
            return;
        }

        // Only DELETE remains; item existence already verified.
        if (ifMatchFails(x, currentTag)) {
            sendText(x, 412, "Precondition Failed");
            return;
        }
        NOTES.remove(id);
        sendEmpty(x, 204);
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            // Validator check and write happen inside the same critical section.
            synchronized (LOCK) {
                route(x);
            }
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8094), 0);
        server.createContext("/", HttpMethodsLab::handle);
        server.start();
        System.out.println("Lab at http://127.0.0.1:8094");
    }
}
```

### 5.1. What Can This Lab Do and What Does It Intentionally Omit?

The server **can execute all seven methods**, store notes in RAM, issue validators on reads, enforce a single strong `If-Match` or `*` on updates/deletes, and support single-tag `If-None-Match` for `GET`/`HEAD`. The `synchronized (LOCK)` block keeps **state checks and writes consistent** within this lab's scope.

This is **not a production HTTP server**. Specifically:

- It does not implement full ETag list syntax, date-based conditional fields, full RFC 9110 precedence, byte ranges, authentication, authorization, or JSON parsing.
- It only accepts an **append-text** patch document, without supporting standard JSON Patch or JSON Merge Patch.
- It has no database, multi-resource transactions, optimal concurrency scaling, or comprehensive encoding validation.
- It serves localhost only; the library's responses may automatically add `Date` or adjust certain fields.
- State in RAM **is lost on restart**. The examples using id=1 assume a freshly started server that has received no prior creation requests.

Do not conclude from this simple model that every API must use these exact paths, media types, or status codes.

### 5.2. Compile and Run

In the directory containing `HttpMethodsLab.java`:

```bash
javac --add-modules jdk.httpserver HttpMethodsLab.java
java --add-modules jdk.httpserver HttpMethodsLab
```

Keep the server running in the first terminal. Open a second terminal to send requests. If port `8094` is already occupied, change the port consistently across the server, Java client, and `curl` URLs. Stop the server by terminating the terminal process, then start it again to **reset state**.

## 6. Try OPTIONS First: Inspecting Advertised Capabilities

For the collection:

```bash
curl --http1.1 -i -X OPTIONS \
  'http://127.0.0.1:8094/notes'
```

Typical response:

```http
HTTP/1.1 204 No Content
Allow: POST, OPTIONS
Cache-Control: no-store

```

For an item route:

```bash
curl --http1.1 -i -X OPTIONS \
  'http://127.0.0.1:8094/notes/1'
```

Typical response:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PUT, PATCH, DELETE, OPTIONS
Accept-Patch: application/vnd.example.append-text
Cache-Control: no-store

```

**Reading the result:**

- `OPTIONS` is **safe and idempotent** per semantics.
- `Allow` lists the methods the resource advertises as supported; in the lab, it reflects the **route pattern**, even if item id=1 has not been created yet.
- `Accept-Patch` per RFC 5789 advertises supported patch document formats; it does **not** mean PATCH always accepts arbitrary JSON.
- `204 No Content` **has no response content**, so do not look for a body below that status.

**Do not confuse normal OPTIONS with CORS preflight.** A browser can send a preflight `OPTIONS` request with `Origin` and `Access-Control-Request-Method` to ask for CORS permission. A preflight response also needs appropriate fields such as `Access-Control-Allow-Origin` and `Access-Control-Allow-Methods`. This lab **does not grant CORS permissions**, so `OPTIONS 204 + Allow` alone **will not make a cross-origin browser fetch succeed**.

## 7. Try POST: Creating a Resource from the Collection

**Starting from a freshly restarted server**, the `/notes` collection has no notes yet. Send:

```bash
curl --http1.1 -i -X POST \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  'http://127.0.0.1:8094/notes'
```

Semantic HTTP/1.1 request:

```http
POST /notes HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

Illustrative response:

```http
HTTP/1.1 201 Created
Location: /notes/1
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

This is **one request** to the collection. The origin assigns id=1, stores `Alpha`, and returns `Location` pointing to the new resource. `Location` **is not an automatic redirect instruction** merely because it contains a URI; `201` differs from `302`.

### 7.1. Why Is POST Usually Not Idempotent?

If you send **the exact same POST request again** while the server is running:

```bash
curl --http1.1 -i -X POST \
  -H 'Content-Type: text/plain' \
  --data-binary 'Alpha' \
  'http://127.0.0.1:8094/notes'
```

The server may create **`/notes/2`**: resulting in **two notes** even though the client sent the same body. This illustrates that POST is **not idempotent by default**. A real API may offer an idempotency key mechanism to handle retries, but that is an **additional application contract**, not guaranteed by HTTP POST itself.

To keep id=1 for the next steps, do not run the second POST (or remember the id returned in the response). If restarting from the beginning, **restart the server** for a deterministic state.

## 8. Try GET: Reading the Note's Representation and ETag

```bash
curl --http1.1 -i \
  -H 'Accept: text/plain' \
  'http://127.0.0.1:8094/notes/1'
```

Typical response after the first POST:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
ETag: "note-1-v1"
Cache-Control: private, no-cache

Alpha
```

**Matching each part:**

| Component | In GET | In Response |
| --- | --- | --- |
| Method | `GET` | `200 OK` if resource exists |
| Request target | `/notes/1` | Server uses URI to locate the note |
| `Accept` | `text/plain` | Client prefers a text representation |
| `Content-Type` | No request content | `text/plain; charset=utf-8` |
| Body | **None** in this GET | `Alpha`, **5 bytes** |
| Validator | No `If-*` sent yet | Server issues `ETag: "note-1-v1"` |
| Cache | May send relevant request fields | `private, no-cache` allows storage in a private cache but requires revalidation before reuse |

`GET` is **safe and idempotent**. If two GETs return different resource states, check for an intervening write request, state change, caching, or content negotiation; do not conclude GET's job is to modify data.

### 8.1. With an ETag, You Can Try Conditional GET

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "note-1-v1"' \
  'http://127.0.0.1:8094/notes/1'
```

The lab server supports **a single tag**, so when the tag matches it returns:

```http
HTTP/1.1 304 Not Modified
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

**`304` has no response content**. If the client holds a valid stored `Alpha` representation, it can reuse it and update metadata accordingly. Do not parse a `304` body as new JSON or text. If you send a different ETag, the server returns the normal GET response, usually `200`.

## 9. Try HEAD: Retrieving Metadata Without Content

```bash
curl --http1.1 --head \
  'http://127.0.0.1:8094/notes/1'
```

Because `--head` sends the `HEAD` method, it displays only response headers. Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
ETag: "note-1-v1"
Cache-Control: private, no-cache

```

`HEAD` has **the same metadata-retrieval semantics as GET**, except the response **has no content**. A server **may** send `Content-Length` indicating the content length that a corresponding GET would have; however, this lab intentionally **does not** set `Content-Length` manually on HEAD responses.

| Question | GET | HEAD |
| --- | --- | --- |
| Safe? | Yes | Yes |
| Idempotent? | Yes | Yes |
| Returns metadata such as ETag? | May | May |
| Returns representation body? | Yes, if response contains content | **No** |
| Can use conditional validators? | Yes | Yes |

**Do not arbitrarily use `curl -X HEAD` instead of `curl --head`**: forcing the method with `-X` does not always adjust curl's body-handling behavior the way proper HEAD mode does. Use `--head`/`-I` when testing HEAD.

## 10. Try PUT: Replacing the Resource's Entire Representation

Ensure note 1 still has text `Alpha` and ETag `"note-1-v1"` from the previous GET. Then send:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Beta' \
  'http://127.0.0.1:8094/notes/1'
```

Illustrative request:

```http
PUT /notes/1 HTTP/1.1
Host: 127.0.0.1:8094
If-Match: "note-1-v1"
Content-Type: text/plain; charset=utf-8
Content-Length: 4

Beta
```

Typical response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

In the lab, the server verifies the current strong ETag and then **replaces the entire** text `Alpha` with `Beta` inside the same synchronized block. The `204` response **has no body** and **must not send `Content-Length` per HTTP rules**.

Send GET again:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8094/notes/1'
```

Expected:

```http
HTTP/1.1 200 OK
ETag: "note-1-v2"
Content-Type: text/plain; charset=utf-8
Content-Length: 4

Beta
```

**ETag `"note-1-v2"` is generated by the server**; clients are not allowed to increment v1 themselves. If a `PUT` response includes a validator, the origin must satisfy RFC 9110 conditions regarding stored representation data and validators; therefore, the lab **does not send an ETag in the `204` PUT response**, guiding learners to GET again.

### 10.1. Can PUT Create a Resource?

Per HTTP semantics, **yes**. If the origin allows clients to place a representation at a previously nonexistent URI, a successful creation via PUT must report **`201 Created`**. When replacing an existing representation, success is usually **`200` or `204`**.

**Lab-specific contract:** `PUT /notes/999` when item 999 does not exist returns **`404`**, because this endpoint specifies creating items via `POST /notes`. Do not treat the lab's `404` as a rule for every HTTP PUT.

### 10.2. PUT Being Idempotent Does Not Mean Identical Responses

Two `PUT`s with the same body `Beta`, absent concurrent modifications, yield the same **final state**. However, the second response may differ (for example, because the old `If-Match` no longer matches). Idempotency evaluates the **intended effect**, not requiring identical response bytes or ETags every time.

## 11. Try PATCH: Partial Modification via a Patch Document Format

We now have `Beta`, with current ETag `"note-1-v2"`. In the lab, `PATCH` with the custom media type `application/vnd.example.append-text` means **append the request body content to the end of the current note**.

```bash
curl --http1.1 -i -X PATCH \
  -H 'Content-Type: application/vnd.example.append-text' \
  -H 'If-Match: "note-1-v2"' \
  --data-binary '!' \
  'http://127.0.0.1:8094/notes/1'
```

Request:

```http
PATCH /notes/1 HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: application/vnd.example.append-text
If-Match: "note-1-v2"
Content-Length: 1

!
```

The server returns `204 No Content` if accepted, with no body. Send GET again:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
ETag: "note-1-v3"

Beta!
```

**Why is PATCH different from PUT in the lab?** If you `PUT` with body `!`, the final text becomes **only `!`**; whereas `PATCH` with body `!` changes **part** of the state by appending, preserving `Beta`. This is a **custom patch document contract**—not every PATCH means "append."

### 11.1. PATCH Is Not Idempotent by Default

Sending two **unconditional** append-`!` PATCHes turns `Beta` → `Beta!` → `Beta!!`. Two executions do not have the same effect as one. With `If-Match: "note-1-v2"`, the first can succeed while a repeat with the old validator usually gets **`412`**; that helps guard against stale-version writes, though it **does not replace every retry/reconciliation mechanism**.

### 11.2. JSON Patch and JSON Merge Patch Differ

Do not take this append-text example and arbitrarily write:

```http
Content-Type: application/json-patch+json
```

with body `!`. JSON Patch (RFC 6902) requires an **array of JSON Patch operations**, such as a path replace operation on a JSON document; JSON Merge Patch (RFC 7396) has different merge rules. The server must support the chosen media type and format. This lab **does not** implement those two JSON patch types.

## 12. Try a Stale If-Match: Receiving 412 Instead of Silently Overwriting

After PATCH, the current ETag of note 1 is `"note-1-v3"`. Try sending a PUT based on the old v1:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain' \
  -H 'If-Match: "note-1-v1"' \
  --data-binary 'Gamma' \
  'http://127.0.0.1:8094/notes/1'
```

The server sees the current strong ETag `"note-1-v3"`, which does not match `"note-1-v1"`, so it returns **`412 Precondition Failed`**. A follow-up GET will show the content is still **`Beta!`**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Lab origin
    A->>S: GET /notes/1
    S-->>A: 200 + ETag "note-1-v2"
    B->>S: GET /notes/1
    S-->>B: 200 + ETag "note-1-v2"
    A->>S: PATCH + If-Match v2 + !
    S-->>A: 204, version becomes v3
    B->>S: PUT + If-Match v2 + New text
    S-->>B: 412 Precondition Failed
    Note over B: Must re-read and resolve conflict
```

**Distinguish:** `412` means a precondition failed; `428 Precondition Required` applies when **origin policy requires a conditional request** that the client failed to provide. This lab currently **does not require `If-Match` on every write request**, so omitting this header **does not automatically yield `428`**. A production API preventing lost updates may require a strong `If-Match` and return `428` when missing.

**Do not automatically drop `If-Match` and retry the old PUT**: doing so can cause lost updates. After `412`, read the current state and decide how to merge or overwrite according to business rules.

## 13. Try DELETE: Deleting the Resource and Observing the Second Call

While note 1 is at v3, send:

```bash
curl --http1.1 -i -X DELETE \
  -H 'If-Match: "note-1-v3"' \
  'http://127.0.0.1:8094/notes/1'
```

Typical response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Verify with GET:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8094/notes/1'
```

Now the lab returns **`404 Not Found`** because the item was removed from RAM.

If you send **DELETE to the same URI again**:

```bash
curl --http1.1 -i -X DELETE \
  'http://127.0.0.1:8094/notes/1'
```

the second call also returns **`404`**. That **does not make DELETE non-idempotent**: after the first call, the resource already ceased to exist and no further deletion effect occurs. HTTP does not require repeated DELETE responses to return the same status code.

**HTTP DELETE does not guarantee physical data destruction in every system.** An origin may unlink the resource, soft-delete it, process deletion asynchronously, or keep its own storage lifecycle. Do not confuse request semantics with a guarantee that backups or disk blocks are wiped.

## 14. Try a Disallowed Method: 405 and Allow

The `/notes` collection in the lab only accepts `POST` and `OPTIONS`. Try:

```bash
curl --http1.1 -i \
  'http://127.0.0.1:8094/notes'
```

The response may be:

```http
HTTP/1.1 405 Method Not Allowed
Allow: POST, OPTIONS
Content-Type: text/plain; charset=utf-8

Method Not Allowed
```

**`405` differs from `404`**:

- **`405 Method Not Allowed`:** The server recognizes the target, but that method **is not supported** on the resource per its rules; a `405` response **must carry `Allow`** listing the currently supported methods.
- **`404 Not Found`:** The target resource was not found or the server chooses not to disclose it; in the lab after DELETE, GET on item 1 returns `404`.
- **`501 Not Implemented`:** The server does not recognize or support the method's functionality server-wide, unlike a known method that is disallowed on a specific target.

Do not conclude `405` proves the request body is invalid. When the body/media type is invalid on an accepted method, an API can return `400`, `413`, `415`, or another appropriate status.

## 15. Try the Wrong Content-Type: Receiving 415 Instead of Confusing PUT/PATCH

If the server recently restarted and a note was created, you can try PATCH while sending `text/plain`, violating the contract:

```bash
curl --http1.1 -i -X PATCH \
  -H 'Content-Type: text/plain' \
  --data-binary '!' \
  'http://127.0.0.1:8094/notes/1'
```

The lab returns **`415 Unsupported Media Type`**. Fix it by using:

```http
Content-Type: application/vnd.example.append-text
```

with a valid patch document matching the **append contract**.

**Do not confuse:**

- `Content-Type` in a **request** describes the **request content**.
- `Accept` in a request states the **response media types the client prefers**.
- `Content-Type` in a **response** describes the actual response content.
- `Accept-Patch` in a response advertises the **patch document media types** the resource supports.

Setting `Accept: application/vnd.example.append-text` **does not substitute for** PATCH's `Content-Type`: you must declare the right media type for the **uploaded body**.

## 16. Expected State Table After a Sequential Run

Assuming a freshly restarted server and executing these requests in order with no other client updating state:

| Step | Request | Primary Response | Note 1 Content After Step | Current ETag |
| --- | --- | --- | --- | --- |
| 1 | `OPTIONS /notes/1` | `204` + `Allow` | Does not exist yet | None yet |
| 2 | `POST /notes` body `Alpha` | **`201`**, `Location: /notes/1` | `Alpha` | `"note-1-v1"` |
| 3 | `GET /notes/1` | **`200`**, body `Alpha` | `Alpha` | `"note-1-v1"` |
| 4 | `HEAD /notes/1` | **`200`**, no body | `Alpha` | `"note-1-v1"` |
| 5 | `PUT /notes/1`, If-Match v1, body `Beta` | **`204`** | `Beta` | `"note-1-v2"` |
| 6 | `GET /notes/1` | **`200`**, body `Beta` | `Beta` | `"note-1-v2"` |
| 7 | `PATCH /notes/1`, If-Match v2, body `!` | **`204`** | `Beta!` | `"note-1-v3"` |
| 8 | `GET /notes/1` | **`200`**, body `Beta!` | `Beta!` | `"note-1-v3"` |
| 9 | `PUT /notes/1`, If-Match v1, body `Gamma` | **`412`** | Still `Beta!` | Still `"note-1-v3"` |
| 10 | `DELETE /notes/1`, If-Match v3 | **`204`** | Does not exist | Does not exist |
| 11 | `GET /notes/1` | **`404`** | Does not exist | Does not exist |
| 12 | `DELETE /notes/1` again | **`404`** | Does not exist | Does not exist |

**Do not equate resource state with status code.** After a successful `PUT`/`PATCH`, the server returns `204` **with no body**, yet the resource state **has changed**. Conversely, GET returns `200` with a representation while the method itself requests no change to the note.

## 17. Reading Bytes and Framing in HTTP/1.1

Every HTTP/1.1 request/response above has a **start-line, headers, a blank line, and a body (if any)**.

Here is a PUT request showing line endings symbolically:

```text
PUT /notes/1 HTTP/1.1\r\n
Host: 127.0.0.1:8094\r\n
If-Match: "note-1-v1"\r\n
Content-Type: text/plain; charset=utf-8\r\n
Content-Length: 4\r\n
\r\n
Beta
```

Each `\r\n` in the symbolic listing represents **two bytes CR and LF (0D 0A)** on the wire; the blank line ends headers. `Content-Length: 4` counts the **4 bytes of `Beta`**, excluding request-line, header bytes, and CRLFCRLF.

| Example Body | ASCII Character Count | UTF-8 Bytes | Correct Content-Length |
| --- | ---: | ---: | --- |
| `Alpha` | 5 | 5 | 5 |
| `Beta` | 4 | 4 | 4 |
| `!` | 1 | 1 | 1 |
| `Beta!` | 5 | 5 | 5 |
| `Cà phê` | Not purely ASCII | **8** | 8 |

**Be careful with Unicode:** `Cà phê` has 6 displayed characters (including the space), yet `à` and `ê` use multiple bytes in UTF-8, making the whole string **8 bytes**. In Java, use `str.getBytes(StandardCharsets.UTF_8).length` to count, rather than using `String.length()` as Content-Length.

Java `HttpClient` and `curl` handle framing automatically when sending normal bodies. When analyzing traces, still distinguish content bytes from HTTP/1.1's **`Transfer-Encoding: chunked`**. HTTP/2 and HTTP/3 **do not** use chunked to frame DATA frames.

### 17.1. HEAD and 204 Have No Response Content

`HEAD` and `204` responses **have no response body**; do not parse an empty JSON/text payload as if it were a new representation. In HTTP/1.1, a server **must not send `Content-Length` in a `204` response**. For HEAD, `Content-Length` if present can describe the content length of the corresponding `GET` response; it does not mean a body accompanies HEAD.

## 18. Practicing Java HttpClient Automatically Testing All Seven Methods

Besides `curl`, you can write a Java 11+ program to run the same scenario sequentially. Create `HttpMethodsClient.java` in your study directory; the server from Section 5 must be running with **no notes yet** if you want id=1.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpMethodsClient {
    static HttpRequest request(String method, URI uri,
            String contentType, String content, String ifMatch) {
        HttpRequest.Builder b = HttpRequest.newBuilder(uri);
        if (contentType != null) b.header("Content-Type", contentType);
        if (ifMatch != null) b.header("If-Match", ifMatch);
        HttpRequest.BodyPublisher body = content == null
                ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(
                        content, StandardCharsets.UTF_8);
        return b.method(method, body).build();
    }

    static HttpResponse<String> send(HttpClient client, HttpRequest req)
            throws Exception {
        HttpResponse<String> r = client.send(
                req, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        System.out.printf("%s %s -> %d%n",
                req.method(), req.uri(), r.statusCode());
        System.out.println("  ETag: " +
                r.headers().firstValue("ETag").orElse("(none)"));
        System.out.println("  Location: " +
                r.headers().firstValue("Location").orElse("(none)"));
        System.out.println("  Allow: " +
                r.headers().firstValue("Allow").orElse("(none)"));
        System.out.println("  Body: [" + r.body() + "]");
        return r;
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        URI collection = URI.create("http://127.0.0.1:8094/notes");
        URI optionsItem = URI.create("http://127.0.0.1:8094/notes/1");

        // OPTIONS on item route does not create a note.
        send(client, request("OPTIONS", optionsItem,
                null, null, null));

        HttpResponse<String> created = send(client,
                request("POST", collection, "text/plain", "Alpha", null));
        if (created.statusCode() != 201) {
            throw new IllegalStateException("POST did not create note");
        }
        String location = created.headers().firstValue("Location")
                .orElseThrow();
        URI item = collection.resolve(location);

        HttpResponse<String> first = send(client,
                request("GET", item, null, null, null));
        String v1 = first.headers().firstValue("ETag").orElseThrow();

        send(client, request("HEAD", item, null, null, null));
        send(client, request("PUT", item, "text/plain", "Beta", v1));

        HttpResponse<String> afterPut = send(client,
                request("GET", item, null, null, null));
        String v2 = afterPut.headers().firstValue("ETag")
                .orElseThrow();

        send(client, request("PATCH", item,
                "application/vnd.example.append-text", "!", v2));

        HttpResponse<String> afterPatch = send(client,
                request("GET", item, null, null, null));
        String v3 = afterPatch.headers().firstValue("ETag")
                .orElseThrow();

        // Intentionally use stale validator to observe 412.
        send(client, request("PUT", item, "text/plain", "Gamma", v1));
        send(client, request("DELETE", item, null, null, v3));
        send(client, request("GET", item, null, null, null));  // 404
    }
}
```

Compile and run while the server is still running:

```bash
javac HttpMethodsClient.java
java HttpMethodsClient
```

**Reading the output:** The program uses `HttpRequest.Builder.method(...)` to choose the appropriate method and BodyPublisher. For `HEAD`/`OPTIONS`/`GET`/`DELETE` here, the body publisher is `noBody()`. For `POST`/`PUT`/`PATCH`, the body is UTF-8 encoded. After each write, it **re-GETs the real ETag** instead of fabricating versions. Results for `204`/`304` have no response content.

**Limitations:** This is a client demo, not an HTTP cache or transaction coordinator. If run again without **restarting the server**, `POST` creates a new id; because the client reads the actual `Location`, subsequent steps still target the returned URI. The lab server enforces versioning only within its in-memory lock.

## 19. OPTIONS Is Not the Same as Browser CORS Preflight

A browser can generate a **CORS preflight** request such as:

```http
OPTIONS /notes/1 HTTP/1.1
Host: 127.0.0.1:8094
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, if-match

```

A valid CORS response permitting the subsequent cross-origin request must satisfy the browser's **CORS policy**, such as appropriate `Access-Control-Allow-*` headers matching origin/method/request headers. `Allow` or `Accept-Patch` **do not replace** those CORS response fields.

| Field | Meaning |
| --- | --- |
| `Allow` | Methods supported on the target per HTTP semantics |
| `Accept-Patch` | Patch document media types advertised by the origin |
| `Origin` | Origin making the request in a CORS context |
| `Access-Control-Request-Method` | Method the script wants to use after preflight |
| `Access-Control-Allow-Origin` | Origin permitted by CORS policy |
| `Access-Control-Allow-Methods` | Methods permitted by policy in CORS context |
| `Access-Control-Allow-Headers` | Request headers permitted by policy |

**The lab does not configure CORS.** Therefore, a browser page on another origin may see preflight `OPTIONS 204` and **still be blocked by the browser** due to missing CORS fields. `curl` and Java HttpClient **do not enforce browser CORS policy**, so they can send the same PATCH successfully.

## 20. Cache, Redirects, and Content Negotiation Across the Seven Methods

### 20.1. GET/HEAD and Cache

`GET` and `HEAD` commonly interact with caching. GET responses with `Cache-Control: private, no-cache` in the lab allow private caches to store them when appropriate, provided they **revalidate before reuse**. Clients can send `If-None-Match` and receive `304` if the ETag still matches.

`HEAD` can supply metadata to update or validate stored response information per caching rules. Do not assume a body was transferred in a HEAD response just because you see ETag/Content-Type.

### 20.2. POST/PUT/PATCH/DELETE and Invalidation

**Unsafe** methods can alter resource state. A shared cache must obey **cache invalidation rules after a successful response to an unsafe method** per RFC 9111. A `204` success at the origin **does not mean** every cache instantaneously holds the new body without invalidation/revalidation.

In the lab, responses to unsafe methods use `Cache-Control: no-store`. This **differs** from GET's `private, no-cache`.

### 20.3. Do Redirects Preserve or Change the Method?

If a request receives a redirect response such as `301`, `302`, `303`, `307`, or `308`, client behavior depends on the **specific status, method, and policy**. For instance, `307 Temporary Redirect` and `308 Permanent Redirect` require **not changing the method** when automatically following; `303 See Other` typically leads the client to GET/HEAD another resource.

**The lab server does not implement redirects.** Do not misinterpret a `201 Location` after POST as a `302`; `Location` in `201` describes the newly created resource, unlike a redirect status.

### 20.4. Accept Is Not Content-Type

A request may send:

```http
POST /notes HTTP/1.1
Host: 127.0.0.1:8094
Content-Type: text/plain
Accept: text/plain
Content-Length: 5

Alpha
```

`Content-Type` describes the **request content**; `Accept` states the client's preferred **response representation**. The lab server statically responds with `text/plain` and does not implement a full content negotiation system. With real servers supporting multiple representations (JSON, HTML, languages, or gzip), `Accept`/`Accept-Language`/`Accept-Encoding` and `Vary` can affect the selected representation and caching.

## 21. HTTP/1.1, HTTP/2, and HTTP/3: Methods Keep Their Meaning

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method | Request-line, e.g., `PATCH /notes/1 HTTP/1.1` | Pseudo-header `:method: PATCH` | Pseudo-header `:method: PATCH` |
| Authority | `Host` | `:authority` | `:authority` |
| Path/query | Origin-form request-target | `:path` | `:path` |
| Headers | CRLF-terminated text | HEADERS + HPACK | HEADERS + QPACK |
| Request/response content | Body per HTTP/1.1 framing | DATA frames on streams | DATA frames on QUIC streams |
| Transport | TCP | TCP | QUIC |
| Safe/idempotent method meaning | RFC 9110/5789 | **Unchanged** | **Unchanged** |

If DevTools reports `h2` or `h3`, do not treat the header lines shown by the UI as **raw HTTP/1.1 request-line bytes**. HTTP/2 and HTTP/3 use different framing, yet **GET is still GET, PUT is still PUT**, and statuses 201/204/412 keep their HTTP semantics.

Not every HTTP/1.1 request opens a new TCP connection; connections can be reused. With HTTP/2/3, multiple streams can share a single connection. HTTP/3 **does not use a TCP handshake** because it runs over QUIC.

## 22. Diagnostic Checklist When Method Tests Behave Unexpectedly

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| `POST` does not return `201` | Wrong URI, media type, body, or policy | Check request line, `Location`, and response |
| Repeated `POST` creates two notes | POST is not idempotent by default | Compare `Location` from each call |
| `GET` returns `404` | Item not created yet or already deleted | Check id from Location and operation order |
| `HEAD` returns `200` with empty body | **Expected HEAD semantics** | Inspect response headers; do not parse body |
| `PUT` body `!` wipes out `Beta` | PUT replaces the entire representation | Use PATCH with the right format for partial updates |
| `PATCH` returns `415` | Media type does not match contract | Check `Accept-Patch` and `Content-Type` |
| Repeated `PATCH` yields `!!` | Append patch is not idempotent | Use a precondition or reconciliation mechanism |
| `PUT`/`PATCH` with old If-Match returns `412` | Strong ETag changed | Re-GET and resolve conflict |
| Second `DELETE` returns `404` | Already deleted on first call | Idempotent does not imply identical status |
| `OPTIONS` returns `204` yet browser reports CORS | Missing CORS response fields | Check `Access-Control-Allow-*` |
| `GET /notes` returns `405` | Collection route only supports POST/OPTIONS | Read `Allow` |
| `PUT /notes/999` returns `404` | Lab does not support PUT-create | Check API contract; do not assume PUT is always 404 |
| Vietnamese body has wrong length | Counting characters instead of UTF-8 bytes | Count `getBytes(UTF_8).length` |
| Lost response after timeout | Server may already have written successfully | Re-read state before retrying |
| Connection refused on localhost | Server not running/wrong port | Check process and URL |
| HTTP/2 stream reset | Transport error, not status 412 | Verify whether a real `:status` response arrived |

**Safety note:** Never use `GET` to delete data. Safe methods may be triggered automatically by browsers, crawlers, caches, or prefetches. If an endpoint performs dangerous business mutations on GET, that design needs fixing.

## 23. Scenario-Based Exercises

### Exercise 1 — Safe and Idempotent

Fill in **safe** and **idempotent** columns for all seven methods; explain why a DELETE returning 204 and then 404 can still be idempotent.

### Exercise 2 — POST or PUT?

You have a `/notes` collection where the server is responsible for choosing the id. Which method fits creating a new note? If the client already knows the target URI and the origin permits creation via PUT, what should the success status be on creation?

### Exercise 3 — HEAD with Content-Length

A server responds to `HEAD /notes/1` with status 200 and `Content-Length: 5`, sending no body. Is this a transport error?

### Exercise 4 — PUT and PATCH

The note is currently `Beta`. Compare the final state if you send `PUT` with body `!` versus `PATCH` append-text with body `!` under the lab contract.

### Exercise 5 — Non-Idempotent PATCH

If you send two identical append-text PATCH requests with `!` and no precondition, what does `Beta` become? Why?

### Exercise 6 — CORS OPTIONS

A browser sends a preflight `OPTIONS` for PATCH from another origin, receiving `204 + Allow` without `Access-Control-Allow-Origin`. Will the browser allow the PATCH request by default?

### Exercise 7 — 405 and 404

Explain the meaning of `GET /notes` returning 405 and `GET /notes/1` returning 404 after DELETE. Which response must include `Allow`?

### Exercise 8 — Stale If-Match

Client B has `"note-1-v2"`, but the server was PATCHed to `"note-1-v3"`. B sends PUT with If-Match v2. What should the server do?

### Exercise 9 — Content-Length

For body `Alpha` and body `Cà phê` (UTF-8 without newline), what is `Content-Length` for each?

### Exercise 10 — 201 Location

A `201 Created` response has `Location: /notes/3`. Does that mean the client automatically received a redirect to `/notes/3`?

### Exercise 11 — Wrong Update Format

The server advertises `Accept-Patch: application/vnd.example.append-text`. The client sends `PATCH` with `Content-Type: application/json-patch+json` and body `!`. What problems occur?

### Exercise 12 — Retry After Timeout

A client sends POST to create a note, but loses the connection before receiving a status. Should it resend the exact same POST assuming no duplicate will be created?

### Exercise 13 — Cache

Why can a GET with `Cache-Control: private, no-cache` still have a stored representation? When does the client receive `304`?

### Exercise 14 — OPTIONS and Accept-Patch

What different questions do the two response fields `Allow` and `Accept-Patch` answer?

### Exercise 15 — Methods in HTTP/2

A request has `:method: DELETE` and `:path: /notes/1`. Can you call that a raw HTTP/1.1 request-line? Does DELETE's semantics change?

### Exercise 16 — API Design Differing from the Lab

An API allows `PUT /notes/999` to create a new resource and returns `201`. Does that violate HTTP semantics because our lab returns 404 for the same URI?

### Exercise 17 — State After a Sequence of Operations

On a freshly restarted lab: POST `Alpha`, PUT `Beta`, PATCH `!`, GET, DELETE, GET. Record the expected status and note content after each step.

### Exercise 18 — Extended Practice

Run the server and capture at least **seven HTTP traces**, one per method. Build a table with method, URI, request content type, body byte count, response status, `Location`/`ETag`/`Allow` if any, and note state before/after. Mark which values you **observed** and which are only lab expectations.

## 24. Answers and Explanations

**Exercise 1.** Safe: **GET, HEAD, OPTIONS**. Idempotent: **GET, HEAD, PUT, DELETE, OPTIONS**. POST/PATCH are not idempotent by default. DELETE returning 204 then 404 is still idempotent because the final state after repeating does not change further.

**Exercise 2.** For a collection where the server picks the id, use **POST /notes**, typically returning **201 Created** + Location on creation. If the origin allows PUT to create at a known URI, successful creation via PUT also reports **201 Created**.

**Exercise 3.** **Not necessarily an error.** HEAD has no response content; `Content-Length`, if present, can describe the content size of the corresponding GET.

**Exercise 4.** `PUT` with body `!` replaces the entire note with **`!`**. Append-text `PATCH` with body `!` turns `Beta` into **`Beta!`** per the lab contract.

**Exercise 5.** `Beta!!`, because each PATCH appends one `!`. This is an example of a **non-idempotent** PATCH by specific design.

**Exercise 6.** **No.** Standard `Allow` does not substitute for `Access-Control-Allow-Origin` and required CORS preflight fields.

**Exercise 7.** `405` means the method is not allowed on a recognized target; the response **must include `Allow`**. `404` after DELETE means the item no longer exists in the lab.

**Exercise 8.** If the server evaluates `If-Match` using strong comparison and current is v3, a request based on v2 typically receives **412 Precondition Failed** without writing. The client re-reads and resolves the conflict.

**Exercise 9.** `Alpha` is **5 bytes**; `Cà phê` is **8 UTF-8 bytes**. Do not add a newline when counting.

**Exercise 10.** **No.** `201` confirms creation and `Location` gives the URI of the new resource. It is **different** from 3xx redirect statuses.

**Exercise 11.** The lab server does not support JSON Patch, so it returns **415 Unsupported Media Type** per contract. Furthermore, `!` is not a valid JSON Patch document.

**Exercise 12.** **Not by default.** The POST may already have created a note before the response was lost; retrying can create a duplicate item. Reconcile or use an appropriate idempotency key mechanism if offered by the API.

**Exercise 13.** `no-cache` allows storage when valid but requires **revalidation before reuse**. A conditional GET with a matching ETag can receive **304 Not Modified** with no body and use an appropriate stored representation.

**Exercise 14.** `Allow` answers "which **HTTP methods** does the target support?" `Accept-Patch` answers "which **patch document media types** does the target accept?"

**Exercise 15.** No. HTTP/2 conveys the method via a pseudo-header in HEADERS frames, with no raw HTTP/1.1 request-line. **DELETE semantics do not change**.

**Exercise 16.** **Not a spec violation.** HTTP PUT can create or replace. An API may restrict which URIs permit creation; the lab chooses to update only existing items.

**Exercise 17.** POST → **201**, note `Alpha`; PUT → **204**, note `Beta`; PATCH → **204**, note `Beta!`; GET → **200**, body `Beta!`; DELETE → **204**, note gone; GET → **404**. Assumes all requests are valid, use the right media types, and pass preconditions.

**Exercise 18.** Answers depend on observed experimental results. All seven methods should be covered, comparing real request/response traces and state transitions. If the server automatically emits fields like `Date`, record the observed value rather than editing it to match illustrative examples.

## 25. Self-Grading Rubric (100 Points)

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Tested all 7 methods accurately | 20 | Traces for GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS |
| Understands safe/idempotent | 15 | Classification table and explanation for POST/PATCH/DELETE |
| Accurately reads request and response | 20 | URI, method, fields, status, body, and Content-Length |
| Manages resource state | 15 | Proves Alpha → Beta → Beta! → deleted |
| Conditions, media types, and errors | 10 | If-Match/412, Accept-Patch/415, Allow/405 |
| Distinguishes OPTIONS/CORS, cache, redirect | 10 | Does not mistake 201 for redirect or Allow for CORS |
| Clear reporting and safety | 10 | Trace sources, actual values, no secrets exposed |
| **Total** | **100** | Runtimes need not emit headers in the exact same order |

## 26. Pre-Submission Checklist

- [ ] Started the lab server on loopback and recorded the URL/port used.
- [ ] Tested at least one request for **each of the 7 methods**.
- [ ] Recorded method, request target, headers, body, status, and response fields.
- [ ] Distinguished `GET` and `HEAD` given the lack of response content in HEAD.
- [ ] Created a resource with `POST` and read the new item's `Location`.
- [ ] Replaced the **entire** representation using `PUT`.
- [ ] Executed `PATCH` with the **exact media type defined by the lab**.
- [ ] Verified the strong ETag after GET and sent an appropriate `If-Match` on writes.
- [ ] Intentionally observed `412` with a stale validator.
- [ ] Deleted with `DELETE` and explained why DELETE stays idempotent despite `404` on the second call.
- [ ] Read `Allow`/`Accept-Patch` from `OPTIONS`.
- [ ] Did not confuse `Allow` with CORS's `Access-Control-Allow-Methods`.
- [ ] Knows `405` differs from `404`, and `415` differs from `412`.
- [ ] Counted UTF-8 bytes properly in request content and did not parse bodies on `204`/`304`.
- [ ] Did not send production data or real credentials in practice commands.
- [ ] Cross-checked exercises/answers and graded against the rubric.

## Key Takeaways

- **GET/HEAD/OPTIONS are safe**; **GET/HEAD/PUT/DELETE/OPTIONS are idempotent** per HTTP semantics. POST/PATCH are not idempotent by default.
- **POST** typically sends data to a collection for server-side resource creation; **PUT** replaces target state or creates if permitted; **PATCH** applies a specifically formatted patch document; **DELETE** requests target removal.
- **GET returns a representation**, whereas **HEAD has no response content**. `204` and `304` also have no response content.
- **201 Created** may include the new resource's `Location`; it is **not a redirect**.
- **OPTIONS** may advertise `Allow` and `Accept-Patch`; **CORS preflight** additionally requires `Access-Control-Allow-*` rules/fields.
- **405** means method not supported on target and must include `Allow`; **415** means unsupported request media type; **412** means an evaluated precondition failed.
- **Idempotent does not mean every call returns the same status or bytes.** DELETE returning 204 then 404 is a concrete example.
- **Content-Type describes request/response content**, `Accept` proposes response types; `Content-Length` counts **bytes**, not Unicode characters.
- HTTP/1.1, HTTP/2, and HTTP/3 **preserve method/status semantics**, even though request-line/pseudo-headers, framing, and TCP/QUIC differ.
- Reading **actual traces** and **state after each request** matters far more than memorizing one fixed status code for every API.

### Normative References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §9 on methods, safe/idempotent, GET, HEAD, POST, PUT, DELETE, OPTIONS; status codes, conditional requests, and validators.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics, `Accept-Patch`, and considerations for partial updates.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `application/json-patch+json`, array of operations on a JSON document.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): `application/merge-patch+json` and merge patch semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` when origin requires conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, revalidation, 304, invalidation after unsafe methods.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/status lines, Content-Length, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): pseudo-headers, frames, and streams.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): creating a minimal HTTP server for the lab.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): building requests with method/body and reading response status/fields.
