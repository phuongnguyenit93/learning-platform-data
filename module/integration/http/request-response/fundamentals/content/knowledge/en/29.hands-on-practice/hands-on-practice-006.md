# Experimenting with 200, 201, 202, 204, and Input Error Responses

A valid HTTP request does not always receive `200 OK`. When a server creates a new resource, `201 Created` usually conveys the outcome more clearly. When a server **accepts a task for processing without completing it yet**, `202 Accepted` is more accurate than promising the work is finished. If an operation succeeds and the response **carries no content**, `204 No Content` is an appropriate choice. Conversely, errors in input data, media type, resource state, or method can produce various `4xx` codes.

This hands-on practice belongs to the **Hands-On Practice** chapter of the **HTTP request–response fundamentals** module. You will **send real requests to a local Java server**, analyze method/URL/header/body, observe `200`, `201`, `202`, `204` and errors reproducible via `curl`, then repeat with Java 11+ `HttpClient`. Beyond reading statuses, we also distinguish **`Location`, `Retry-After`, `Content-Type`, `Content-Length`, response content, idempotency, caching, redirects, CORS, and transport errors**.

## 1. Objectives and Completion Criteria

After this lesson, you will be able to:

1. Explain the **semantic differences** among `200 OK`, `201 Created`, `202 Accepted`, and `204 No Content`, instead of merely memorizing numbers.
2. Execute the flow **POST → 201 → GET → 200 → PUT → 204 → GET → 200** and read the resource state.
3. Send a **task POST → 202**, read the monitoring endpoint's `Location`, and distinguish a **pending job** from a **completed job**.
4. Reproduce and analyze at least five input error scenarios: `400`, `409`, `413`, `415`, `422`; and understand `404`, `405`, `401`, `403`, `412`, `429`.
5. Properly read request bodies, response bodies, and **bodyless** responses (`204`); count `Content-Length` in **bytes**.
6. Distinguish an **actual HTTP error response** from DNS/connection/TLS/timeout failures where **no HTTP status exists**.
7. Submit a trace table, sequence diagrams, experiment outputs, and self-check answers with explanations.

**Deliverables:** A table recording method, target URI, request `Content-Type` and body bytes, status, response headers, response body, and before/after state for requests; a creation/update flow diagram; a 202 job diagram; and analysis of at least three data errors.

**Note:** The statuses in the lab are **API design choices illustrating semantics**. A real application may choose other valid handling and responses; read the **endpoint contract** and HTTP semantics before drawing conclusions.

## 2. Four Success Codes to Distinguish

| Status | Practical Interpretation | Response Content | Metadata to Inspect |
| --- | --- | --- | --- |
| **`200 OK`** | Request succeeded; for `GET`, usually the resource representation | May be present; sample GET includes JSON | `Content-Type`, `Content-Length`, cache/validators if any |
| **`201 Created`** | Request completed and **created one or more new resources** | May have body describing outcome or new resource | `Location` if origin provides primary created resource URI |
| **`202 Accepted`** | Request **accepted for processing**, but **not yet complete**; final outcome may succeed or fail | May have status and tracking link | Status monitor endpoint (if API designs one), `Location`, `Retry-After` as contract hints |
| **`204 No Content`** | Request succeeded, and server **sends no response content** | **None** | Applicable metadata if sent; no `Content-Length` per RFC |

**Do not judge by body alone:** A `200 OK` with a 0-byte body is still **different** from `204 No Content`; `201`/`202` may or may not have a representation body depending on the API. Status is the semantic signal; body is the response data when permitted.

### 2.1. Choosing Status by Asking the Right Questions

```mermaid
flowchart TD
    A["Origin processed a valid request?"] --> B{"Created a new resource and finished?"}
    B -->|"Yes"| C["201 Created"]
    B -->|"No"| D{"Only accepted, not yet finished?"}
    D -->|"Yes"| E["202 Accepted + description/tracking link"]
    D -->|"No"| F{"Succeeded and returning no response content?"}
    F -->|"Yes"| G["204 No Content"]
    F -->|"No"| H["200 OK or other suitable success status"]
```

This is an **illustrative decision tree**, not a replacement for all HTTP status semantics: `206 Partial Content`, `203 Non-Authoritative Information`, and other special cases also exist. For input errors, status moves into the `4xx` branch (or another status when the actual cause lies elsewhere).

### 2.2. 201 Is Not 302, and 202 Is Not 200 "Completed"

- `201 Created` with `Location: /records/1` means the server confirms creating a resource at that URI; **it is not a redirect command**.
- `202 Accepted` with `Location: /jobs/1` in **this lab** means the client has a **URL to poll task status**. This Location is **an API contract**, not a mandatory rule for all `202` responses.
- `204 No Content` confirms the operation succeeded without **including new JSON**; do not take an empty body as meaning the resource was deleted.

## 3. Lab Endpoint Map and Initial State

This lesson's Java server listens only at:

```text
http://127.0.0.1:8096
```

| Method / Target | Purpose | Lab Success Status | When Errors Occur |
| --- | --- | --- | --- |
| `POST /records` | Create record with text title from body | **`201`** + `Location` + JSON | 400/413/415/422/409 |
| `GET /records/{id}` | Read current representation | **`200`** + JSON | 404 if not found |
| `HEAD /records/{id}` | Read metadata like GET, no content | **`200`**, no body | 404 if not found |
| `PUT /records/{id}` | Replace title of existing record | **`204`**, no content | 400/413/415/422/404/409 |
| `POST /jobs` | Submit a simulated slow job | **`202`** + `Location` + queued state | 400/413/415/422 |
| `GET /jobs/{id}` | Read job status | **`200`** + JSON | 404 if id does not exist |
| Other method on known route | Disallowed by endpoint | — | **`405`** + `Allow` |
| Undeclared path | Not found | — | **`404`** |

**Request bodies** for `POST /records`, `PUT /records/{id}`, and `POST /jobs` use **`text/plain`, UTF-8 encoded** for easy observation. **Response bodies**, when present, use **JSON**.

Lab-specific data rules:

- Body must contain at least one useful non-whitespace character; if missing → **`400`**.
- Request content maximum **512 bytes**; larger → **`413`**.
- Accepts only `Content-Type: text/plain` or `text/plain; charset=utf-8` (case-insensitive per standard) → other types receive **`415`**.
- Valid title has **3–40 characters** from Unicode letters, digits, spaces, underscores, or hyphens; invalid business format → **`422`**.
- Two records cannot have the same title (case-insensitive comparison) → duplicate on create/update → **`409 Conflict`**.
- `PUT` in the lab **only updates existing records**; nonexistent URI → `404`. HTTP PUT in general may still be allowed by other APIs to **create resources** and return `201`.

**Initial state:** RAM is empty. After each server restart, record id and job id start at 1. Examples assume you execute them sequentially without another client concurrently creating or updating data.

### 3.1. Why Use text/plain to Test Statuses?

Java SE 11 has a simple HTTP server but **does not bundle a full application JSON parser**. Using `text/plain` helps the lab clearly separate:

1. **Syntax/encoding/length** at the request layer;
2. **Valid data rules** at the application layer;
3. **Conflicts with current state**;
4. **Accurate HTTP status semantics**.

Do not pretend checking `Content-Type: application/json` alone validates valid JSON. When building a real JSON API, include an actual JSON parser and schema validation.

## 4. Reading the HTTP/1.1 Message of a POST Before Running

Example creating a record titled `Alpha`:

```http
POST /records HTTP/1.1
Host: 127.0.0.1:8096
Content-Type: text/plain; charset=utf-8
Accept: application/json
Content-Length: 5

Alpha
```

Assuming no duplicate title exists, the server may return:

```http
HTTP/1.1 201 Created
Location: /records/1
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 24

{"id":1,"title":"Alpha"}
```

Body `Alpha` is **5 UTF-8 bytes**; JSON response `{"id":1,"title":"Alpha"}` is **24 ASCII bytes**. Request and response `Content-Length` values are independent because they measure **two different contents**.

**Notes**:

- Request start-line is method + request target + HTTP version; `Host` is a request header.
- Request `Content-Type` **text/plain** differs from response `Content-Type` **application/json**.
- `Accept` states which response type the client **wants**, not a description of the request body.
- The blank line between headers and body represents HTTP/1.1 **CRLFCRLF**.
- `Cache-Control: no-store` in the lab prevents storing the response under HTTP caching rules; it **does not prevent the server from using RAM to store the record**.

## 5. Creating the Java 11+ Server: Synchronous Operations and Pending Jobs

Create `HttpStatusPracticeServer.java` in **the learner's lab directory**, not as an extra file inside this lesson's repository.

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
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class HttpStatusPracticeServer {
    private static final Object LOCK = new Object();
    private static final Map<Integer, String> RECORDS = new HashMap<>();
    private static final Map<Integer, String> JOBS = new HashMap<>();
    private static int nextRecordId = 1;
    private static int nextJobId = 1;
    private static final int MAX_BODY_BYTES = 512;
    private static final ScheduledExecutorService SCHEDULER =
            Executors.newSingleThreadScheduledExecutor();

    static void json(HttpExchange x, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }

    static void noBody(HttpExchange x, int status) throws IOException {
        x.getResponseHeaders().set("Cache-Control", "no-store");
        // Transfer no response content, do not set Content-Length manually.
        x.sendResponseHeaders(status, -1);
    }

    static void error(HttpExchange x, int status, String code)
            throws IOException {
        // Error codes are hardcoded by the server and ASCII-safe only.
        json(x, status, "{\"error\":\"" + code + "\"}");
    }

    static void wrongMethod(HttpExchange x, String allow)
            throws IOException {
        x.getResponseHeaders().set("Allow", allow);
        // HEAD must not carry response content, even on error statuses.
        if ("HEAD".equals(x.getRequestMethod())) noBody(x, 405);
        else error(x, 405, "method_not_allowed");
    }

    static String parseTitle(HttpExchange x) throws IOException {
        String type = x.getRequestHeaders().getFirst("Content-Type");
        boolean accepted = type != null && type.matches(
                "(?i)\\s*text/plain\\s*(;\\s*charset\\s*=\\s*utf-8\\s*)?");
        if (!accepted) {
            error(x, 415, "unsupported_media_type");
            return null;
        }

        // Read up to limit + 1 to detect oversized bodies.
        byte[] data = x.getRequestBody().readNBytes(MAX_BODY_BYTES + 1);
        if (data.length > MAX_BODY_BYTES) {
            error(x, 413, "content_too_large");
            return null;
        }
        if (data.length == 0) {
            error(x, 400, "missing_body");
            return null;
        }

        String title;
        try {
            title = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(data)).toString().trim();
        } catch (CharacterCodingException malformed) {
            error(x, 400, "invalid_utf8");
            return null;
        }
        if (title.isEmpty()) {
            error(x, 400, "missing_title");
            return null;
        }
        if (!title.matches("[\\p{L}\\p{N} _-]{3,40}")) {
            error(x, 422, "invalid_title");
            return null;
        }
        return title;
    }

    static String representation(int id, String title) {
        // title passed regex: no quotes or backslashes.
        return "{\"id\":" + id + ",\"title\":\"" + title + "\"}";
    }

    static boolean duplicateTitle(String title, Integer excludeId) {
        for (Map.Entry<Integer, String> entry : RECORDS.entrySet()) {
            if ((excludeId == null || !excludeId.equals(entry.getKey()))
                    && entry.getValue().equalsIgnoreCase(title)) {
                return true;
            }
        }
        return false;
    }

    static int positiveId(String path, String prefix) {
        try {
            int id = Integer.parseInt(path.substring(prefix.length()));
            return id > 0 ? id : -1;
        } catch (NumberFormatException e) {
            return -1;
        }
    }

    static void route(HttpExchange x) throws IOException {
        String method = x.getRequestMethod();
        String path = x.getRequestURI().getPath();
        System.out.println(method + " " + x.getRequestURI());

        if (path.equals("/records")) {
            if (!method.equals("POST")) {
                wrongMethod(x, "POST");
                return;
            }
            String title = parseTitle(x);
            if (title == null) return; // Error response already sent.

            int id;
            synchronized (LOCK) {
                if (duplicateTitle(title, null)) {
                    id = -1;
                } else {
                    id = nextRecordId++;
                    RECORDS.put(id, title);
                }
            }
            if (id < 0) {
                error(x, 409, "duplicate_title");
                return;
            }
            x.getResponseHeaders().set("Location", "/records/" + id);
            json(x, 201, representation(id, title));
            return;
        }

        if (path.matches("/records/[0-9]+")) {
            int id = positiveId(path, "/records/");
            if (id < 0) {
                error(x, 404, "not_found");
                return;
            }
            if (method.equals("GET") || method.equals("HEAD")) {
                String title;
                synchronized (LOCK) {
                    title = RECORDS.get(id);
                }
                if (title == null) {
                    if (method.equals("HEAD")) noBody(x, 404);
                    else error(x, 404, "not_found");
                } else if (method.equals("HEAD")) {
                    x.getResponseHeaders().set(
                            "Content-Type", "application/json; charset=utf-8");
                    noBody(x, 200);
                } else {
                    json(x, 200, representation(id, title));
                }
                return;
            }
            if (method.equals("PUT")) {
                String title = parseTitle(x);
                if (title == null) return;

                int outcome;
                synchronized (LOCK) {
                    if (!RECORDS.containsKey(id)) {
                        outcome = 404;
                    } else if (duplicateTitle(title, id)) {
                        outcome = 409;
                    } else {
                        RECORDS.put(id, title); // Replace entire title.
                        outcome = 204;
                    }
                }
                if (outcome == 204) noBody(x, 204);
                else error(x, outcome, outcome == 409
                        ? "duplicate_title" : "not_found");
                return;
            }
            wrongMethod(x, "GET, HEAD, PUT");
            return;
        }

        if (path.equals("/jobs")) {
            if (!method.equals("POST")) {
                wrongMethod(x, "POST");
                return;
            }
            String title = parseTitle(x);
            if (title == null) return;

            int id;
            synchronized (LOCK) {
                id = nextJobId++;
                JOBS.put(id, "queued");
            }

            // Simulate background work outside HTTP request, finishing after 3s.
            SCHEDULER.schedule(() -> {
                synchronized (LOCK) {
                    JOBS.put(id, "done");
                }
            }, 3, TimeUnit.SECONDS);

            x.getResponseHeaders().set("Location", "/jobs/" + id);
            // Hint per lab contract, not mandatory for every 202.
            x.getResponseHeaders().set("Retry-After", "2");
            json(x, 202, "{\"jobId\":" + id + ",\"state\":\"queued\"}");
            return;
        }

        if (path.matches("/jobs/[0-9]+")) {
            if (!method.equals("GET")) {
                wrongMethod(x, "GET");
                return;
            }
            int id = positiveId(path, "/jobs/");
            String state;
            synchronized (LOCK) {
                state = JOBS.get(id);
            }
            if (state == null) error(x, 404, "not_found");
            else json(x, 200,
                    "{\"jobId\":" + id + ",\"state\":\"" + state + "\"}");
            return;
        }

        if (method.equals("HEAD")) noBody(x, 404);
        else error(x, 404, "not_found");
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
                new InetSocketAddress("127.0.0.1", 8096), 0);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.createContext("/", HttpStatusPracticeServer::handle);
        server.start();
        System.out.println("Listening on http://127.0.0.1:8096");
    }
}
```

### 5.1. Scope of the Sample Code

This server is **not a production application**:

- Records and jobs exist only **in RAM**; restarting loses data and resets IDs. The job executor is a **simulation**, always transitioning `queued → done` after roughly three seconds while the process stays alive; real systems must handle failure/retry/cancel.
- Only one request format `text/plain; charset=utf-8`, one title regex, and server-built JSON responses from filtered input exist; **do not use this as a JSON parser**.
- Rules for `422`/`409`, PUT creation support, paths, media types, and `Location` are **lab API policies**, not requirements that all APIs behave identically.
- There is no authentication, authorization, durable queue, database transaction, rate limiting, idempotency key, CORS, or full RFC conditional request support.
- Duplicate/update checks are synchronized within one process, **not multi-server transactional guarantees**.
- Request body reading is bounded, yet **does not implement comprehensive DoS/malicious upload protections**; it binds only to IPv4 loopback.

**Do not send personal data or secrets into the lab**. A `200` status from a demo does not prove a real system protects users or data per production requirements.

### 5.2. Starting Up

In the learner directory containing `HttpStatusPracticeServer.java`:

```bash
javac --add-modules jdk.httpserver HttpStatusPracticeServer.java
java --add-modules jdk.httpserver HttpStatusPracticeServer
```

Keep the server terminal running and use a second terminal for `curl`. If port `8096` is busy, update the port number across the server, URLs, and Java client examples. To restart from ID 1, **stop and restart the server**.

### 5.3. Preparing Observation Methods

| Tool | Information Obtained | Limitations |
| --- | --- | --- |
| `curl -i` | Status line, response headers, and response body | Formatted for readability, not necessarily raw packet bytes |
| `curl -v` | Adds request line/headers and connection details | The `>`/`<` markers are trace annotations only |
| `curl --trace-ascii -` | Detailed send/receive info at tool level | Does not substitute for HTTPS packet decryption or raw HTTP/2 frames |
| Java `HttpClient` | Status, headers, body, and HTTP version | Library handles framing; does not auto-expose full wire bytes |
| DevTools Network | Browser request/response/timing/protocol | Includes cache, CORS, subrequests; UI may reinterpret fields |

With `http://127.0.0.1:8096`, transport is plaintext HTTP over loopback TCP, **with no TLS**. The URL already uses an IP so no hostname DNS query is needed. Connections may be reused; do not assume every request opens a new TCP handshake.

## 6. Experiment 201 Created: POST Creating a Record

**Start a fresh server** and send:

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'Accept: application/json' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8096/records
```

You should see a response similar to:

```http
HTTP/1.1 201 Created
Location: /records/1
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 24

{"id":1,"title":"Alpha"}
```

**Meaning:**

- `POST` sends data to the `/records` collection; the server chooses a new ID.
- `201` confirms **successful creation**, not merely "request received."
- `Location: /records/1` indicates the URI of the primary created resource per the API contract.
- The JSON body reflects the newly created record. **`201` does not require every API to return a JSON body**, though this lab does.
- `Location` in `201` is not `301`/`302`; clients do not follow a redirect automatically just because the response has Location.

**Do not send a second time if you want to keep id=1 without duplicates**. If you POST `Beta` next, the server creates id=2. If you POST `Alpha` again, the lab returns **409** due to the unique title rule; that is lab policy, not POST being idempotent by default.

### 6.1. Do Not Assume Every POST Returns 201

An API may use POST to:

- create a record immediately → **201**;
- start a long-running task → **202**;
- perform an operation successfully and return a representation → **200**;
- succeed without needing response content → **204**.

**HTTP method states intent; status describes the actual outcome at response time.** Do not build a rigid rule like "POST is always 201, PUT is always 204."

## 7. Experiment 200 OK: GET the Created Record

After POST `Alpha` succeeds:

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  http://127.0.0.1:8096/records/1
```

Typical response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24
Cache-Control: no-store

{"id":1,"title":"Alpha"}
```

Verification:

| Component | Value | Meaning |
| --- | --- | --- |
| Request method | `GET` | Retrieve representation; safe and idempotent |
| Request target | `/records/1` | URI of resource ID 1 |
| Request body | **None** | This GET sends no content |
| Response status | **200** | GET succeeded |
| Response Content-Type | `application/json; charset=utf-8` | Body is UTF-8 JSON |
| Body | `{"id":1,"title":"Alpha"}` | **24 ASCII bytes** |

If you call `GET /records/99` before ID 99 is created, the lab returns **404 Not Found**, not `200` with a `null` body. This is the lesson's endpoint policy.

## 8. Experiment 204 No Content: PUT Updating the Record

Try changing record 1's title:

```bash
curl --http1.1 -i -X PUT \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Beta' \
  http://127.0.0.1:8096/records/1
```

Illustrative raw request:

```http
PUT /records/1 HTTP/1.1
Host: 127.0.0.1:8096
Content-Type: text/plain; charset=utf-8
Content-Length: 4

Beta
```

Response:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**Important:**

- PUT **changed the record's state**, yet the response **has no content**.
- With `204`, a server **must not send `Content-Length`**, not even `Content-Length: 0`, per RFC 9110.
- `204` **does not** mean the record is empty or deleted; it only means **the response has no body**.
- Another API might return **200 + representation** on successful update, or **201** if PUT is permitted to create new resources.

Verify after PUT:

```bash
curl --http1.1 -i http://127.0.0.1:8096/records/1
```

The body is now:

```json
{"id":1,"title":"Beta"}
```

This body is **23 ASCII bytes**. This is a **different** GET request returning `200` to read the new state, not a JSON body hidden inside the earlier `204` response.

When the server returns the full GET response with that body, the content length is **`Content-Length: 23`**; the earlier `204` response still **has no Content-Length**.

### 8.1. Try Another PUT and Understand Idempotency

If you send **the same PUT Beta request** again, the record's final state remains **Beta**. HTTP PUT has **idempotent** semantics for its intended effect. This **does not require** every server to return byte-for-byte identical statuses/headers in all situations.

Conversely, a resource-creating POST is not idempotent by default. After a POST timeout, **do not retry blindly** without an idempotency key or appropriate reconciliation.

## 9. Experiment 202 Accepted: Submitting an Unfinished Task

A simulated job may take time, so the endpoint returns **202 Accepted** once the server has **received and queued the task**, while **not yet finished**.

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Generate report' \
  http://127.0.0.1:8096/jobs
```

With a fresh server and this being the first job, expected response:

```http
HTTP/1.1 202 Accepted
Location: /jobs/1
Retry-After: 2
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Content-Length: 28

{"jobId":1,"state":"queued"}
```

Meaning of each part:

| Field/Status | What Is Confirmed | What Is **Not Yet** Guaranteed |
| --- | --- | --- |
| **202 Accepted** | Origin accepted request for further processing | Job completed successfully |
| `Location: /jobs/1` | **This API** provides a status polling endpoint | Browser must redirect automatically, or all APIs must send Location |
| `Retry-After: 2` | **Lab suggests** waiting ~2 seconds before polling again | Result is guaranteed ready after exactly 2 seconds |
| Body `{"jobId":1,"state":"queued"}` | A representation of state when `202` was returned | State stays queued forever or is guaranteed to become done |

**RFC 9110 describes `202` as intentionally non-committal regarding the final outcome.** Work may later fail, be rejected downstream, or never finish. In this lab, the scheduler **simulation always transitions to `done` after about three seconds if the process keeps running**, which is not an HTTP standard guarantee.

### 9.1. Tracking the Job with GET

```bash
curl --http1.1 -i http://127.0.0.1:8096/jobs/1
```

Immediately after POST, the `200` response of the **status GET** may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 28

{"jobId":1,"state":"queued"}
```

After a few seconds:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 26

{"jobId":1,"state":"done"}
```

**Why does the tracking GET return 200 even though the job initially got 202?** `200` says the **GET /jobs/1 request succeeded and returned the job's representation**, not whether the business job itself finished. To know the business outcome, the client must read the `state` field per the API contract.

### 9.2. Diagram of 202 and Polling

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as HTTP origin
    participant W as Job worker (simulated)
    C->>O: POST /jobs, body Generate report
    O-->>C: 202 Accepted + Location /jobs/1 + queued
    O->>W: Hand off task for background processing
    C->>O: GET /jobs/1
    O-->>C: 200 OK + state queued
    W-->>O: Update state done (lab)
    C->>O: GET /jobs/1
    O-->>C: 200 OK + state done
```

**You cannot send a second HTTP response to mutate the original POST's status from `202` to `200`** once the work completes. The initial HTTP exchange has already ended; the client issues **new requests** to check status, or the system must design a separate notification channel.

### 9.3. Responsible Polling

Avoid firing endless requests every few milliseconds. Design:

- A sensible initial interval (a few seconds in the lab);
- Limits on attempt count and total duration;
- Backoff on `429` or `503`, respecting applicable guidance;
- Handling for failed, canceled, expired, or not-found jobs;
- Authentication and authorization: never allow anyone to guess an ID and read someone else's job.

`Retry-After` on the lab's `202` response is an **application hint**, not HTTP defining an entire job-polling protocol.

## 10. Error 400 Bad Request: Missing Data or Invalid UTF-8

In the lab, `POST /records` requires a `text/plain` body containing a title. Try sending POST with a 0-byte body:

```bash
curl --http1.1 -i -X POST \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary '' \
  http://127.0.0.1:8096/records
```

Typical response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"error":"missing_body"}
```

This is a **response omitting framing fields**: the Java server automatically computes `Content-Length` for the JSON body. `{"error":"missing_body"}` is **24 ASCII bytes**.

If the body contains only spaces:

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain' \
  --data-binary '   ' \
  http://127.0.0.1:8096/records
```

the lab parser calls `trim()`, finds an empty title, and returns `400` with `error: missing_title`.

### 10.1. 400 Is Not Every Business Error

In the lab, `400` is used for a **body missing required content** or **bytes failing strict UTF-8 decoding**. Do not assume every invalid input must return `400`: an API can distinguish **syntax** it could not understand from **syntactically valid content violating business rules**, using `422` for the latter.

**HTTP 400 has broader scope than lab policy**: an origin can also use `400` when a request cannot be processed due to malformed syntax, invalid framing, or other request-side conditions per RFC. What matters is understanding **which error actually occurred** instead of collapsing everything into one generic code.

## 11. Error 415 Unsupported Media Type: Wrong Request Content Type

The server requires a **`text/plain`** title; send JSON bytes with `Content-Type: application/json`:

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"title":"Gamma"}' \
  http://127.0.0.1:8096/records
```

Lab result:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json; charset=utf-8

{"error":"unsupported_media_type"}
```

**Do not think JSON is an invalid HTTP format.** JSON is a valid media type, yet **this endpoint does not accept JSON in the request body**. A real JSON API might accept `application/json` and reject `text/plain`—always read the API contract.

### 11.1. Content-Type and Accept Point in Different Directions

| Field | Example | Refers To |
| --- | --- | --- |
| **Request `Content-Type`** | `text/plain; charset=utf-8` | Type of bytes the client uploads |
| **Request `Accept`** | `application/json` | Type of response the client wants/prefers |
| **Response `Content-Type`** | `application/json; charset=utf-8` | Type of bytes the server actually returns |

A client sending `Accept: application/json` **cannot substitute for** `Content-Type: text/plain`. If the endpoint cannot provide a response of a type the client accepts, `406 Not Acceptable` may apply per negotiation semantics/policy; it **differs** from `415` on request body media type.

### 11.2. Charset Is Also Part of the API Contract

In the lab, the client can send:

```http
Content-Type: text/plain; charset=utf-8
```

or parameterless `text/plain`; the lab decodes both as **UTF-8**. Declaring another charset while still sending UTF-8 can misinterpret data. This simple server accepts only the two defined forms; **not every `text/plain` server on the Internet enforces the exact same charset policy**.

## 12. Error 422 Unprocessable Content: Understood Body Violating Rules

Body `Hi` is **valid UTF-8**, has the right media type, and stays under 512 bytes. However, the lab requires titles to be **3–40 characters** from allowed character groups. Try:

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Hi' \
  http://127.0.0.1:8096/records
```

Server returns:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json; charset=utf-8

{"error":"invalid_title"}
```

**Distinguishing from 400:** Body `Hi` is **not malformed**; the server recognized it as text and read its contents. The issue is a **domain data rule** (too short). In an API with a JSON schema, a field with an invalid type or character count after JSON parsing can likewise yield `422` under appropriate policy.

**Do not claim `422` is mandatory for all validation errors.** Some APIs choose `400` for validation errors too and explain specifics via problem details, as long as the API communicates cleanly per its contract and semantics.

## 13. Error 413 Content Too Large: Exceeding the Byte Limit

The server limit is **512 bytes of request content**. In Bash, generate 513 dummy `A` characters without creating a file:

```bash
printf 'A%.0s' {1..513} | curl --http1.1 -i \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @- \
  http://127.0.0.1:8096/records
```

`--data-binary @-` reads raw bytes from stdin. The sample uses Bash brace expansion `{1..513}`; in another shell, generate 513 ASCII bytes using an equivalent command. Do not send real files containing private data.

Expected result:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/json; charset=utf-8

{"error":"content_too_large"}
```

In the code, `readNBytes(513)` detects **one byte over the 512 limit** without trying to read an entire giant file. Production servers need additional limits at the reverse proxy, connection/timeouts, request rate, and memory layers—not just a single bounded read inside a handler.

**413 differs from 422:** 413 says the request content is **too large** for the endpoint to process within its limit; 422 says the content was understood yet **failed processing rules**. A 50-character ASCII title (under 512 bytes but over 40 characters) receives **422** in the lab, not 413.

### 13.1. Count Bytes, Not Characters

| Request Body Text | Displayed Characters | UTF-8 Bytes | Lab Reaction |
| --- | ---: | ---: | --- |
| `Alpha` | 5 | 5 | Valid if not duplicate |
| `Beta` | 4 | 4 | Valid |
| `Hi` | 2 | 2 | **422** too short |
| `Cà phê` | 6 | **8** | Valid |
| 513 `A`s | 513 | 513 | **413** exceeds limit |

A valid UTF-8 title must still pass **character count/domain rules**, independent of the **byte** limit. In Java, use `getBytes(StandardCharsets.UTF_8).length` for byte-length checks; `String.length()` returns **UTF-16 code units**, not always Unicode code points.

## 14. Error 409 Conflict: Data Conflicts with Current State

After creating record 1 `Alpha` and PUT-updating it to `Beta`, try creating another record also titled `Beta`:

```bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain' \
  --data-binary 'Beta' \
  http://127.0.0.1:8096/records
```

The server sees the title **already exists** and returns:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json; charset=utf-8

{"error":"duplicate_title"}
```

**409 differs from 422 and 412:**

- **422:** The body parsed cleanly, yet **violates processing rules** on its own, such as a too-short title in the lab API.
- **409:** The request is valid in isolation, yet **conflicts with the current resource state** (here, title already exists).
- **412 Precondition Failed:** An HTTP precondition such as `If-Match` evaluated to **false** per HTTP rules; it is not an automatic substitute for every duplicate-title business rule.

If you did not PUT `Alpha → Beta` or create a record titled `Beta` beforehand, the request above **can succeed and return 201**. Record the **precondition state** in your report rather than copying a curl command and assuming 409.

### 14.1. Concurrency in Real Applications

In the lab code, uniqueness checks and map writes run inside `synchronized (LOCK)`, so two concurrent POSTs in the same process cannot both pass the check and create duplicate titles. In production, uniqueness usually requires a **unique constraint/database transaction** or an equivalent atomic mechanism to prevent race conditions across multiple nodes.

**Do not** keep resending POST after 409 without changing the data or resolving the conflict; inspect the current record and pick a new name or adjust the operation accordingly.

## 15. 404, 405, and Errors Not Caused by Body Content

### 15.1. 404 Not Found: URI Does Not Exist

```bash
curl --http1.1 -i http://127.0.0.1:8096/records/999
```

If ID 999 has not been created, the server returns **404** with an error-describing body. New resources can only be accessed at the URI indicated by `Location` after a successful POST.

In the lab, `PUT /records/999` with valid `text/plain` also returns **404** because the endpoint **does not allow PUT creation**. However, RFC 9110 allows origins to let PUT create new resources and return **201**, so do not turn this policy into a universal law.

### 15.2. 405 Method Not Allowed: Route Exists, Method Not Permitted

```bash
curl --http1.1 -i -X DELETE \
  http://127.0.0.1:8096/records/1
```

The lab server recognizes `/records/{id}` routes but does not support DELETE, so it returns:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Type: application/json; charset=utf-8

{"error":"method_not_allowed"}
```

**Per RFC 9110, a `405` response must include `Allow`** indicating the methods currently supported on the target. The lab also returns `405` when trying `GET /records` (with `Allow: POST`) or `PUT /jobs` (with `Allow: POST`).

**Note the difference:** 404 says the resource is missing or hidden; 405 says the method is unsupported on a recognized target. A server may use 404 to avoid disclosing resource existence in certain security designs, whereas the lab uses fixed routes for easy observation.

### 15.3. 401, 403, 429, 5xx: Do Not Collapse into Validation Errors

| Status | Typical Scenario | What to Do |
| --- | --- | --- |
| **401 Unauthorized** | Request lacks valid authentication credentials when required | Check challenge/`WWW-Authenticate` and authentication scheme |
| **403 Forbidden** | Origin understood the request but refuses authorization | Check permissions and access policy |
| **429 Too Many Requests** | Client exceeded rate limit per policy | Slow down; read `Retry-After` if present |
| **500 Internal Server Error** | Server hit an unexpected error and could not fulfill request | Check server logs/tracing; do not automatically blame invalid input |
| **503 Service Unavailable** | Server temporarily unavailable, overloaded, or under maintenance | Backoff/respect `Retry-After` if present |
| **502 Bad Gateway** | Gateway/proxy received an invalid response from upstream | Distinguish proxy error from origin error |
| **504 Gateway Timeout** | Gateway did not receive an upstream response in time | Check upstream/timing; do not assume client validation failed |

**The lab does not implement authentication, quotas, or gateways**, so these statuses are presented for recognition in real traces—**not as a promise that lab curl commands will trigger them**.

## 16. Reading the Comparison Table of Reproducible Errors

| Request or Initial State | Lab HTTP Status | Why? | Suggested Fix |
| --- | --- | --- | --- |
| POST /records, right Content-Type, empty body | **400** | Missing required body | Supply a title |
| POST /records, whitespace only | **400** | Empty title after trim | Supply a meaningful title |
| POST /records, `application/json` | **415** | API only accepts `text/plain` | Change **both media type and bytes** accordingly |
| POST /records, title `Hi` | **422** | Title fails 3–40 character length rule | Fix data per rules |
| POST /records, 513-byte body | **413** | Exceeds 512-byte limit | Reduce size |
| POST /records, title `Beta` when Beta exists | **409** | Conflicts with current state | Re-read/resolve conflict |
| GET /records/999 | **404** | ID does not exist | Check URI/Location |
| DELETE /records/1 | **405** + Allow | Method unsupported for route | Use an API-advertised method |
| PUT /records/999, valid body | **404** | Lab disallows PUT-create | Follow API contract |
| POST /jobs, valid body | **202** | Job only accepted so far | Poll `GET /jobs/{id}` |

**Check order in the lab code:** For requests with a body, the endpoint checks `Content-Type` first, then byte limit, body/UTF-8 and title rules, and finally resource state. A request with **multiple problems at once** may receive the **first error the server checks**. Do not infer from one error status that all other fields in the request are valid.

## 17. Practicing Java HttpClient: Looking Beyond statusCode()

Create `HttpStatusPracticeClient.java` in the lab directory. The program executes the main requests, **reads the URI from Location**, reads response bodies when present, and polls the job a bounded number of times.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpStatusPracticeClient {
    static HttpResponse<String> send(HttpClient client, String method,
            URI uri, String body, String requestType) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json");
        if (requestType != null) {
            builder.header("Content-Type", requestType);
        }

        HttpRequest.BodyPublisher publisher = body == null
                ? HttpRequest.BodyPublishers.noBody()
                : HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8);
        HttpRequest request = builder.method(method, publisher).build();
        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println(method + " " + uri
                + " -> HTTP " + response.statusCode());
        System.out.println("  Location: " + response.headers()
                .firstValue("Location").orElse("(none)"));
        System.out.println("  Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(none)"));
        System.out.println("  Retry-After: " + response.headers()
                .firstValue("Retry-After").orElse("(none)"));
        System.out.println("  Body: [" + response.body() + "]");
        return response;
    }

    public static void main(String[] args) throws Exception {
        URI base = URI.create("http://127.0.0.1:8096/");
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpResponse<String> created = send(
                client, "POST", base.resolve("records"),
                "Alpha", "text/plain; charset=utf-8");
        if (created.statusCode() != 201) {
            throw new IllegalStateException("Expected 201 in fresh lab");
        }
        URI record = base.resolve(created.headers()
                .firstValue("Location").orElseThrow());

        send(client, "GET", record, null, null);
        send(client, "PUT", record, "Beta",
                "text/plain; charset=utf-8");
        send(client, "GET", record, null, null);

        // After PUT Beta, creating Beta again conflicts per lab rules.
        send(client, "POST", base.resolve("records"),
                "Beta", "text/plain");
        send(client, "POST", base.resolve("records"),
                "Hi", "text/plain"); // 422
        send(client, "POST", base.resolve("records"),
                "{\"title\":\"Gamma\"}", "application/json"); // 415
        send(client, "POST", base.resolve("records"),
                "", "text/plain"); // 400

        HttpResponse<String> accepted = send(
                client, "POST", base.resolve("jobs"),
                "Generate report", "text/plain");
        if (accepted.statusCode() != 202) {
            throw new IllegalStateException("Expected 202 from lab job");
        }
        URI job = base.resolve(accepted.headers()
                .firstValue("Location").orElseThrow());

        for (int attempt = 1; attempt <= 5; attempt++) {
            Thread.sleep(1000); // Bounded lab polling.
            HttpResponse<String> state = send(
                    client, "GET", job, null, null);
            if (state.body().contains("\"state\":\"done\"")) {
                break;
            }
        }
    }
}
```

Run while the server is still active:

```bash
javac HttpStatusPracticeClient.java
java HttpStatusPracticeClient
```

**Code analysis:**

- `response.statusCode()` distinguishes the HTTP outcome; **do not inspect an empty body to guess the status**.
- `firstValue("Location")` lets the client fetch the ID chosen by the server, instead of hardcoding id=1 on a server that already has data.
- `URI.resolve(...)` builds a valid URI from a relative Location; if Location points to another origin in a real product, strictly **control redirects, uploads, and authentication**.
- `HttpRequest.BodyPublishers.ofString(...)` encodes request text as UTF-8; do not manually set `Content-Length` when the library manages body/framing.
- With `204`, `response.body()` has no new content; the client must GET if it wants to view the current representation.
- With `202`, the code polls the status URL up to 5 times; this **does not establish a universal Internet job protocol**, and `contains(...)` is only suitable for the lab's fixed tiny JSON, not a replacement for a JSON parser.

**Do not run multiple clients concurrently if you want a deterministic result table.** The code intentionally assumes POST `Alpha` will succeed. If `Alpha` was already created in the same server session, the request can return `409`; restart the server or change the title for another run.

## 18. 200 with Body, 201 with Location, 202 with Status Monitor, 204 Without Body

Read these four messages **side by side**:

**A. Completed GET returning a representation:**

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24

{"id":1,"title":"Alpha"}
```

**B. POST creating a new resource:**

```http
HTTP/1.1 201 Created
Location: /records/1
Content-Type: application/json; charset=utf-8
Content-Length: 24

{"id":1,"title":"Alpha"}
```

**C. POST accepted a job that is not yet complete:**

```http
HTTP/1.1 202 Accepted
Location: /jobs/1
Retry-After: 2
Content-Type: application/json; charset=utf-8
Content-Length: 28

{"jobId":1,"state":"queued"}
```

**D. Successful PUT returning no content:**

```http
HTTP/1.1 204 No Content

```

**These examples are minimal messages**, omitting `Date`/`Cache-Control` generated by the runtime or added by the lab server. The JSON body lengths are **24, 24, and 28 ASCII bytes** respectively; the `204` example has **no response content whatsoever**.

### 18.1. 204 Differs from 200 Content-Length: 0 and HEAD

| Scenario | Response Status | Content Actually Transferred | What to Watch |
| --- | --- | --- | --- |
| GET returns an empty representation | May be `200` | May be **0 bytes** | May have `Content-Length: 0` |
| Successful PUT, no body | `204` | **None** | **Do not send Content-Length** in `204` |
| HEAD retrieving metadata | Usually `200` | **None** | `Content-Length`, if present, is the corresponding GET's content length per standard rules |
| Conditional GET, unchanged | `304` | **None** | Use matching stored representation; `304` carries no new body |
| GET full record | `200` | JSON body | Read `Content-Type`, framing, and actual content |

**Do not confuse `204` with `404`:** `204` is **success** without a body; `404` reports the target was not found or hidden. Also do not assume "no JSON body" means an error occurred.

### 18.2. 202 Does Not Morph into 201 Over Time

When a POST receives `202` and the job later finishes, there is no default HTTP mechanism that "changes" the **old response** into `201`. If the job created a new resource, **the API must design** how to expose the result in the job representation or another endpoint; clients must not assume the status monitor's Location is the final created resource's URI.

If a job fails, GET on the status resource can still return **`200`** with a `failed` state JSON—because the request **to read the job status succeeded**. The lab only has `queued`/`done`, so `failed` is an **extended scenario**, not emitted by the demo server.

## 19. Cache, Redirects, Content Negotiation, and How HTTP Layers Connect

### 19.1. Cache-Control: no-store in All Lab Responses

The lab uses:

```http
Cache-Control: no-store
```

to instruct caches **not to store the response** per HTTP caching rules. This does not stop the origin from keeping records/jobs in RAM, does not erase logs, and does not replace communication security.

With a different real API, `GET 200` may be cached when eligible. A cache holding a stored response with an ETag can revalidate via `If-None-Match`, receive `304 Not Modified`, and reuse the matching representation. **The lab server does not implement ETag/304** because its goal is practicing the four `2xx` statuses and input errors.

### 19.2. 201 Location Differs from Redirect Location

```http
HTTP/1.1 201 Created
Location: /records/1
```

means **creation confirmation**, not a redirect.

Whereas:

```http
HTTP/1.1 303 See Other
Location: /records/1
```

allows the user agent **to issue a new request** to the target per redirect semantics (typically GET or HEAD). `301`, `302`, `303`, `307`, and `308` have different redirect-following rules; for a POST with a body, pay special attention to which statuses **preserve method/body** and whether sending data to a new origin is allowed.

### 19.3. Accept Does Not Decide Request Content-Type

```http
POST /records HTTP/1.1
Host: 127.0.0.1:8096
Content-Type: text/plain; charset=utf-8
Accept: application/json
Content-Length: 5

Alpha
```

The request body is still **`text/plain`**, even though `Accept` says the client prefers **JSON**. The lab server always returns JSON when there is a body, rather than implementing dynamic negotiation on `Accept`. In real systems where multiple selected representations exist, `Vary` helps caches identify which request fields affect stored response selection.

### 19.4. Do Not Turn Input Errors into Redirects to "Retry"

A `422` due to a too-short title requires the client to fix the **data**, not redirect to another URL. A `409` due to a duplicate title requires handling the **conflict**. A `413` requires reducing size or splitting the upload per contract. Redirects are only appropriate when semantics genuinely ask the client to **access a different URI**.

## 20. HTTP/1.1, HTTP/2, and HTTP/3 Preserve Status Meanings

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method and URI | Request-line + `Host` | `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Status | `HTTP/1.1 201 Created` | `:status: 201` | `:status: 201` |
| Request/response headers | Field lines + CRLF | HEADERS blocks, HPACK | HEADERS blocks, QPACK |
| Body | HTTP/1.1 message content | DATA frames on HTTP/2 streams | DATA frames on QUIC streams |
| Typical transport | TCP | TCP | QUIC |
| Does `204` have response content? | **No** | **No** | **No** |
| Does `202` guarantee work completed? | **No** | **No** | **No** |
| Does `201` mean a resource was created? | **Yes** | **Yes** | **Yes** |

Statuses and methods belong to **HTTP Semantics (RFC 9110)**, so their meanings do not change when moving to HTTP/2 or HTTP/3. Differences lie in **header encoding, framing, and transport**. HTTP/2/3 **do not send literal HTTP/1.1 start-lines** and **do not use chunked transfer coding to frame DATA frames**.

### 20.1. CRLF and Content-Length in HTTP/1.1

Symbolic representation of the PUT request:

```text
PUT /records/1 HTTP/1.1\r\n
Host: 127.0.0.1:8096\r\n
Content-Type: text/plain; charset=utf-8\r\n
Content-Length: 4\r\n
\r\n
Beta
```

Each `\r\n` corresponds to **CR LF = two bytes 0D 0A**. Two consecutive CRLFs terminate headers. `Content-Length: 4` counts only the **4 bytes of `Beta`**, excluding start-line and header section. With Unicode bodies, UTF-8 byte count can exceed displayed character count.

An HTTP/1.1 client may also use `Transfer-Encoding: chunked` when appropriate. **A sender must not transmit both Content-Length and Transfer-Encoding** in the same message. Parsers must follow RFC 9112 to prevent framing ambiguity. The lab server uses the JDK's HTTP stack and reads only the **request content exposed by the stack**, without parsing chunk sizes manually.

### 20.2. Connections Do Not Substitute for Statuses

- Connection refused before an HTTP response → **no status** like 400 or 503.
- TLS handshake failure → **not necessarily an HTTP request** reaching the origin.
- HTTP/2 stream reset or HTTP/3 QUIC failure → **framing/transport error**, do not infer a `412`/`500` response.
- Response already returned `201`, then connection drops before client reads the full body → client must treat the transaction state as **potentially uncertain** rather than blindly resending POST.

## 21. Worksheet: Recording Every Experiment Step

Run sequentially on a fresh server with a single client:

| Step | Request | Expected HTTP Status | Response Content? | Relevant State After Step |
| --- | --- | --- | --- | --- |
| 1 | POST /records, body `Alpha` | **201** | JSON id=1 | Record 1 = Alpha |
| 2 | GET /records/1 | **200** | JSON Alpha | Record 1 = Alpha |
| 3 | HEAD /records/1 | **200** | **No** | Unchanged |
| 4 | PUT /records/1, body `Beta` | **204** | **No** | Record 1 = Beta |
| 5 | GET /records/1 | **200** | JSON Beta | Record 1 = Beta |
| 6 | POST /records, body `Beta` | **409** | JSON error | No duplicate Beta created |
| 7 | POST /records, empty body | **400** | JSON error | Unchanged |
| 8 | POST /records, JSON Content-Type | **415** | JSON error | Unchanged |
| 9 | POST /records, body `Hi` | **422** | JSON error | Unchanged |
| 10 | POST /records, 513 bytes of `A` | **413** | JSON error | Unchanged |
| 11 | GET /records/999 | **404** | JSON error | Unchanged |
| 12 | DELETE /records/1 | **405** + Allow | JSON error | Record still Beta |
| 13 | POST /jobs, body `Generate report` | **202** | JSON queued | Job 1 queued |
| 14 | GET /jobs/1 right after | **200** | JSON queued or done | Depends on timing |
| 15 | GET /jobs/1 after a few seconds | **200** | JSON done (if server still running) | Job 1 done |

This is the **lab expectation table**, not a measured log. Response statuses can differ if you ran prior POSTs, created other IDs, or had a concurrent client.

### 21.1. Trace Table Template for Reports

| Field | Record Using Observed Data |
| --- | --- |
| Method / target URI | … |
| Request Content-Type | … or absent |
| Request body | … and UTF-8 byte count |
| Response status | … |
| Response Content-Type | … or absent |
| Response Content-Length | … or absent |
| Response Location | … or absent |
| Response Retry-After | … or absent |
| Response Allow | … or absent |
| Response body | … or **no content** |
| State before/after | … |
| Evidence source | curl verbose / Java client / server log |
| Assumptions note | … |

**Do not alter experimental numbers to match the documentation**. Adding a newline via `--data-binary` changes request body bytes; restarting the server changes IDs. Record differences and their reasons based on the trace.

## 22. Quick Troubleshooting Table When Results Differ from Expectations

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| POST Alpha returns `409` instead of 201 | Alpha already in RAM | GET current record; restart if clean state wanted |
| POST missing body returns `415` | No Content-Type sent; server checks media type first | Add `text/plain` header to test the 400 branch properly |
| POST JSON returns `415` | Lab endpoint accepts only `text/plain` | Don't just change the header; send text per contract |
| Title `Hi` returns `422` | Title too short | Check 3–40 character rule |
| 513 `A`s return `413` | Exceeds 512-byte body limit | Count client bytes, not JSON item count |
| POST Beta returns 201 instead of 409 | No record named Beta exists yet | Check earlier PUT step/state |
| PUT /records/999 returns 404 | Lab disallows PUT-create | Distinguish API limitation from PUT semantics |
| PUT returns 204, client fails parsing JSON | `204` has no response content | Branch on status; do not parse body |
| Job POST returns 202 then status GET returns 200 queued | Status resource GET succeeded, job not done yet | Read `state` and poll with bounds |
| Job GET immediately returns done | Timing offset after job ran | Do not assume timing is absolute |
| 202 lacks Location in another API | Monitor Location is not mandatory on all 202s | Read API docs/response representation |
| Browser fails CORS while curl POST succeeds | Browser policy differs from curl's HTTP stack | Check Origin/preflight and `Access-Control-Allow-*` |
| HTTP 405 has Allow but DevTools hides it | Tool filtering/presentation | Inspect response headers or `curl -i` |
| Connection refused interpreted as 500 | No HTTP response received | Check server/port/listener |
| Java client gets different JSON byte length | Unicode/encoding or different ID | Count UTF-8 and read actual body |
| POST retry after timeout creates duplicate | POST is not idempotent by default | Reconcile or use idempotency key if API supports it |

## 23. Scenario-Based Self-Practice Exercises

### Exercise 1 — From Method to Status

A successful GET returns JSON for an existing resource. Is the appropriate status usually 200, 201, 202, or 204? Why?

### Exercise 2 — 201 and Location

A client POSTs a new record; the origin finishes creating it and returns `Location: /records/7`. Which status fits? Is this a redirect?

### Exercise 3 — 202 and Task Completion

The server queued a job for later execution with no final result yet. Should it return 202 or 201? Can the client assume the job is done?

### Exercise 4 — GET Status Resource

A client calls GET `/jobs/7` and receives `200 OK` with `{"jobId":7,"state":"queued"}`. Why doesn't `200` mean the job has finished?

### Exercise 5 — 204 and Content-Length

A successful PUT returns `204 No Content`. Can `Content-Length: 0` be sent in a 204 response? Should the client parse a JSON body?

### Exercise 6 — Comparing Response Bodies

How many ASCII bytes long are `{"id":1,"title":"Alpha"}` and `{"id":1,"title":"Beta"}` respectively?

### Exercise 7 — Wrong Media Type

An endpoint accepts only `text/plain`, yet the client sends `application/json` with a valid JSON body. Does `415` or `422` match lab policy?

### Exercise 8 — Empty Body

A client POSTs `text/plain` with an empty body. What does the lab return? If `Content-Type` is also omitted, why might a different code come back first?

### Exercise 9 — Syntactically Valid Data Failing Domain Rules

Body `Hi` is valid UTF-8, yet a lab title must have at least three characters. What does the lab respond with?

### Exercise 10 — Size

A body is 513 ASCII bytes on an endpoint capped at 512 bytes. Which status? What status for a 50-character title that is only 50 bytes (under the byte limit)?

### Exercise 11 — Duplicate Title

Record 1 is already `Beta`. Another POST creating a record with body `Beta` encounters what situation? Why is it not considered a media type error?

### Exercise 12 — 404 vs. 405

Distinguish `GET /records/999` when nonexistent from `DELETE /records/1` when the record route only supports GET/HEAD/PUT. Which response must include `Allow`?

### Exercise 13 — Is PUT Always 204?

An API allows PUT to create resources at nonexistent URIs. When creation actually succeeds, which status is expected under HTTP semantics?

### Exercise 14 — Idempotency

Do two PUTs with identical content and two POSTs creating records always have the same state effect? Why or why not?

### Exercise 15 — Connection Error

A client cannot open a TCP connection to port 8096; there is no HTTP response. Can you log "HTTP/1.1 503" in the trace?

### Exercise 16 — 202 and Retry-After

A job is created with `202 + Retry-After: 2`. Is the client guaranteed the job is done in exactly 2 seconds? How should it poll?

### Exercise 17 — Cache

A `200` response has `Cache-Control: no-store` in the lab. Does that mean the server is forbidden from storing the record in RAM?

### Exercise 18 — Content-Type vs. Accept

A client sends POST body `Alpha` with `Content-Type: text/plain` and `Accept: application/json`. The `201` response has a JSON body. Explain these three distinct roles.

### Exercise 19 — HEAD and 204

HEAD /records/1 returns `200` with no response content; PUT /records/1 returns `204` also with no content. Do the two statuses mean the same thing?

### Exercise 20 — Multi-Error Case Study

A `POST /records` request **has no Content-Type**, has a 600-byte body, and its title also violates the regex. Based on the **lab code's check order**, which status returns first? Does that prove the other errors do not exist?

### Exercise 21 — Completing a Trace Table

Execute in sequence: POST Alpha, GET, PUT Beta, GET, POST Beta, POST job, and GET job. Record method, URI, status, response body (if any), Location, and record/job state after each step.

### Exercise 22 — HTTP/2 Diagram

DevTools reports protocol `h2`, response `:status: 202`. Can you conclude the wire bytes contain literal `HTTP/1.1 202 Accepted\r\n`? Does the meaning of 202 change?

## 24. Answers and Explanations

**Exercise 1.** **200 OK**: the GET request succeeded and returned the representation. 201 means created, 202 means not yet finished, and 204 means no response content.

**Exercise 2.** **201 Created**. `Location` identifies the primary created resource URI in the example contract; this is **not a 3xx redirect status**.

**Exercise 3.** **202 Accepted**. It only states the origin **accepted the request for processing**, without promising final success. The client needs an API-designed polling/result mechanism.

**Exercise 4.** **200** confirms the GET on the status resource succeeded. The JSON `state=queued` tells you the **business job is not yet finished**.

**Exercise 5.** **No.** A `204` response **must not include `Content-Length`** per RFC 9110 and **has no response content** to parse as JSON.

**Exercise 6.** `{"id":1,"title":"Alpha"}` is **24 ASCII bytes**; `{"id":1,"title":"Beta"}` is **23 ASCII bytes**.

**Exercise 7.** **415 Unsupported Media Type** because the lab endpoint does not accept JSON as the request body media type. Do not infer JSON is an invalid HTTP media type globally.

**Exercise 8.** With the right Content-Type, a 0-byte body → **400 Bad Request** (`missing_body`). If Content-Type is missing, the code checks media type **first** and returns **415**.

**Exercise 9.** **422 Unprocessable Content** because the text input is readable yet fails the 3–40 character title rule.

**Exercise 10.** **413 Content Too Large** for the 513-byte body. A 50-character/50-byte title stays under 512 bytes yet violates the 40-character limit, yielding **422**.

**Exercise 11.** **409 Conflict** per the unique title rule and existing state. The `text/plain` request media type is still valid; the problem is a data conflict.

**Exercise 12.** GET on nonexistent ID → **404 Not Found**. Unsupported DELETE on record route → **405 Method Not Allowed** with `Allow: GET, HEAD, PUT`. A **405 response must include Allow**.

**Exercise 13.** If PUT **successfully creates a new resource**, the expected response per HTTP semantics is **201 Created**. The lab chooses not to allow PUT creation, though it does not speak for every API.

**Exercise 14.** PUT is **idempotent** in intended effect; repeating PUT with the same representation keeps the final state identical to one call. Creating via POST is not idempotent by default, so retries can create extra records or fail depending on policy.

**Exercise 15.** **No.** Connection refused is a connection error when there is no response from the HTTP origin; do not fabricate status `503`.

**Exercise 16.** **No.** `Retry-After: 2` in the lab is a hint for when to poll next. Clients should use sensible intervals, cap attempts/total time, and apply backoff when appropriate.

**Exercise 17.** **No.** `no-store` controls **HTTP caching**, not prohibiting the origin from holding records/jobs in RAM for business processing.

**Exercise 18.** Request `Content-Type: text/plain` describes the client-sent body; request `Accept: application/json` describes the response preference; response `Content-Type: application/json` describes the JSON the server returns.

**Exercise 19.** **Different.** HEAD 200 is a metadata-retrieval request with GET semantics **without transferring a body**; PUT 204 is a mutation that **succeeded with the server returning no content**.

**Exercise 20.** The lab code checks Content-Type first, so it returns **415** before reading 600 bytes or evaluating the regex. Status 415 **does not prove** the other errors are absent.

**Exercise 21.** POST Alpha → **201**, record 1 Alpha; GET → **200**, body Alpha; PUT Beta → **204**, record Beta; GET → **200**, body Beta; POST Beta → **409**; POST job → **202**, queued; GET job → **200** with queued or done depending on timing. Assumes a fresh server with no concurrent requests.

**Exercise 22.** **No.** HTTP/2 uses `:status: 202` in HEADERS frames rather than sending a raw HTTP/1.1 status line. **The meaning of 202 does not change**.

## 25. Self-Grading Rubric (100 Points)

| Component | Points | Evidence Required |
| --- | ---: | --- |
| Accurately distinguish `200`/`201`/`202`/`204` | 20 | Semantics table, body/Location/job monitor |
| Experiment 201 → 200 → 204 → 200 | 15 | Accurate traces and record state |
| Experiment 202 and polling | 15 | POST 202, Location, status GET, not claiming done prematurely |
| Reproduce input errors | 20 | At least 400/409/413/415/422 with root causes |
| Read headers/body/framing accurately | 10 | Content-Type, Content-Length, bodyless 204 |
| Handle secondary and transport statuses | 10 | 404/405, 401/403/429, timeouts, and CORS where relevant |
| Reporting and safety | 10 | Dummy data, trace sources, no fabricated values |
| **Total** | **100** | Actual results may differ from sample if state is no longer initial |

## 26. Pre-Submission Checklist

- [ ] Ran the local server and recorded the exact host/port.
- [ ] Tested **POST /records → 201 Created** and identified `Location`.
- [ ] Tested **GET → 200 OK**, reading JSON content and byte count.
- [ ] Tested **PUT → 204 No Content** without looking for a JSON body.
- [ ] Sent GET after PUT to verify the new data.
- [ ] Sent **POST /jobs → 202 Accepted** and read the `queued` state.
- [ ] Called GET on the status resource, understanding `200` does not mean the job finished.
- [ ] Distinguished `201 Location` from 3xx redirects.
- [ ] Tested `400` with an empty body and valid Content-Type.
- [ ] Tested `415` with the wrong Content-Type.
- [ ] Tested `422` with a too-short title.
- [ ] Tested `413` with over 512 bytes of request content.
- [ ] Tested `409` with a duplicate title after create/update.
- [ ] Tested `404` on a nonexistent URI and `405` with the wrong method.
- [ ] Read `Allow` on `405` and `Retry-After` on the job response if present.
- [ ] Distinguished request Content-Type, request Accept, and response Content-Type.
- [ ] Distinguished body bytes from header bytes/CRLFCRLF.
- [ ] Marked statuses not reproduced in the lab as **reference**, rather than faking traces.
- [ ] Did not send sensitive data or run destructive tests against real servers.
- [ ] Filled the worksheet, answered exercises, and self-graded against the rubric.

## Key Takeaways

- **200:** request succeeded; for GET, typically returns representation. **201:** **created** resource. **202:** **accepted** but not yet finished. **204:** succeeded **with no response content**.
- **201 Location** gives the URI of the primary newly created resource, **not an automatic redirect**. **202 Location** in this lesson is a monitor endpoint per the lab contract, **not mandatory for every 202**.
- **202 does not guarantee the job will complete**. GET on the status resource can return 200 with `state=queued` or `state=failed` (in real APIs), because **a successful status GET** does not mean the business job succeeded.
- **204 has no body and must not send Content-Length**, not even Content-Length 0.
- **400** can indicate an invalid/malformed request; **415** unsupported media type; **413** content too large; **422** understood content failing rules; **409** conflict with current state.
- **404** target not found; **405** method disallowed on target and needs `Allow`. 401/403 involve security, 429 involves quotas/rate limits, and 5xx reflects server/gateway issues.
- **Content-Length counts content bytes**. JSON `{"id":1,"title":"Alpha"}` is 24 ASCII bytes; `{"id":1,"title":"Beta"}` is 23 bytes.
- **Content-Type describes a message's content**, whereas **Accept** expresses response preferences; these two fields do not substitute for each other.
- HTTP/1.1, HTTP/2, and HTTP/3 **preserve status semantics**, even though field encoding, framing, and transport differ.
- Always consider **initial state, request order, and trace evidence**. When a POST times out, never assume a resource was or wasn't created without reconciling.

### Normative References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §9 methods, §15 status codes, 200/201/202/204, 400/404/405/409/413/415/422, Content-Type/Accept/Location/Retry-After.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, no-store, stored responses, and conditional revalidation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, status-line, CRLF, Content-Length, Transfer-Encoding, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, HEADERS/DATA frames, streams, and HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC, streams, and QPACK.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 428 Precondition Required and 429 Too Many Requests.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured API error representation; the lab uses simple JSON for easy observation.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): API for building a loopback HTTP server for practice.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): API for sending requests, reading status/headers/body, and handling redirect policies.
