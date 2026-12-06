# Observing 301, 302, 303, 307, and 308 and the Post-Redirect Method

You send `POST /checkout` with a JSON body. Instead of returning a final result, the server responds with `Location` and status `302`. Does the client proceed to the new URL with **POST or GET**? What if the status is `307`? Why does a `303 See Other` response after creating an order usually cause a browser to make a `GET` request to the result page?

These are very practical questions when reading an HTTP request–response chain. **A redirect is not the server silently swapping paths**: the origin returns a 3xx HTTP response; if the user agent decides to follow it, **the client creates a new HTTP request** to the URI resolved from `Location`. The method and request content of the new request are governed by the **individual status code** and client policy.

In this **Hands-On Practice** lesson from the **HTTP request–response fundamentals** module, we will run a Java 11+ server on localhost, deliberately trigger all five responses `301`, `302`, `303`, `307`, and `308`, observe `curl` when **not following** and **following** redirects, and use Java `HttpClient` to manually drive each step. You will also inspect request target, `Location`, body, status, caching, HTTP version, and related transport errors.

> **Core rule:** `301` and `302` **permit** the user agent to switch **POST → GET** when following a redirect (not mandatory for every client). `303` redirects to a **retrieval** operation (GET or HEAD depending on context). `307` and `308` specify that the user agent **must not change the method** when automatically following a redirect.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

1. Distinguish **permanent vs. temporary redirects** and **method-preserving vs. method-changing redirects**.
2. Analyze two or more **HTTP exchanges** within a single redirect chain, including method, request target, status, `Location`, and content.
3. Test all five statuses with both `GET` and `POST`, specifically checking whether **POST → GET** occurs.
4. Explain accurately that **301/302 allow user-agent choice on POST**, **303 is See Other**, and **307/308 preserve the method when followed automatically**.
5. Practice `curl --location`, and understand why `curl -X POST` distorts observing method changes.
6. Use Java `HttpClient.Redirect.NEVER` to inspect the 3xx response first and manually build the follow-up request under an **illustrative policy**.
7. Handle relative `Location`, query/fragment, redirect loops, hop limits, non-replayable bodies, credentials, caching, and cross-origin redirects.

**Deliverables:** A result table for all five statuses, two request–response diagrams (one 303 and one 307/308), at least one real trace set with a POST body, an explanation of client policy, and exercises/answers.

**Environment:** JDK 11+, `curl`, terminal; server binds only to `127.0.0.1:8097`. Use **dummy data** such as `Alpha`; never use real tokens or transactions.

## 2. Table Distinguishing the Five Redirect Statuses

| Status | Name | Target Nature | Method Rule When Auto-Following | Common Use Case |
| --- | --- | --- | --- | --- |
| **301** | Moved Permanently | The specified new URI is a long-term change | For **POST**, user agent **may** switch to GET; not mandatory | Permanently moving endpoints, paths, or canonical URLs |
| **302** | Found | Temporary redirect to another URI | For **POST**, user agent **may** switch to GET; depends on policy/client | Temporary redirects in legacy apps |
| **303** | See Other | Directs client to view another resource for the related result | Issue a **retrieval request**, usually **GET** after POST; HEAD may be used in context | POST–Redirect–GET, viewing task results |
| **307** | Temporary Redirect | Temporary redirect URI | User agent **MUST NOT change method** when auto-following; corresponding body must be replayed if present | Temporarily redirecting a POST/PUT API while preserving operation |
| **308** | Permanent Redirect | Long-term redirect URI | User agent **MUST NOT change method** when auto-following; corresponding body must be replayed if present | Permanently moving an API while preserving method |

**Do not oversimplify** to "301 and 302 always turn POST into GET." RFC 9110 grants **MAY**, while real clients may choose to preserve POST depending on configuration/policy. Conversely, for `307`/`308`, a client **must not switch to GET** and still claim to follow the redirect according to semantics. If the body cannot be replayed safely, the client may **decline to follow automatically**.

### 2.1. Quick Matrix by Initial Request Method

| Original Method | 301/302 | 303 | 307/308 |
| --- | --- | --- | --- |
| **GET** | Usually continues with GET | Retrieval request, usually GET | **Keeps GET** |
| **HEAD** | Usually continues with HEAD | Retrieval request, may use HEAD | **Keeps HEAD** |
| **POST** | **May become GET** per policy; some clients keep POST | **GET** is common to view results | **Keeps POST and body** if followable |
| **PUT/PATCH/DELETE** | Do not arbitrarily apply "POST → GET" rule to these; follow semantics and client policy | Switches to retrieval GET/HEAD per See Other | **Keeps method and content** when auto-following |

For example with `POST`: `303` does not mean the server executed the **GET inside the 303 response**. It only returns `Location`; the client creates a new GET if it follows. `Location` may also point to a different resource than the one being mutated.

## 3. Three Things Not to Confuse: URL, Location, and Follow-Up Request

Suppose the client sends:

```http
POST /redirect/307 HTTP/1.1
Host: 127.0.0.1:8097
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

The server returns:

```http
HTTP/1.1 307 Temporary Redirect
Location: /target?via=307
Cache-Control: no-store

```

This is the **first response**. If the client agrees to follow the redirect, the next request goes to the resolved URL:

```http
POST /target?via=307 HTTP/1.1
Host: 127.0.0.1:8097
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Alpha
```

The origin at `/target` may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

**Note:** Sample blocks may omit framing fields like `Content-Length` on the final response; in the Java lab, the HTTP server library automatically handles framing for responses with bodies. That makes **four messages**: initial request, redirect response, follow-up request, and final response—i.e., **two request–response pairs**.

### 3.1. Location Is a URI Reference, Not Always an Absolute URL

`Location: /target?via=307` is a **relative reference**. The client resolves it against the initial request's target URI:

```text
Base:      http://127.0.0.1:8097/redirect/307
Location:  /target?via=307
Resolved:  http://127.0.0.1:8097/target?via=307
```

If `Location` is an absolute URI like `https://new.example.test/api`, the target may **change origin**. That impacts credential security, cookies, CORS, connections, and redirect policies, not merely path changes.

### 3.2. Query and Fragment

- Query `?via=307` **is sent** in the new request target.
- Fragment `#section` (if present in URL/Location) **is not sent** in the HTTP request target. The user agent handles fragments client-side, including fragment inheritance rules when `Location` lacks a fragment per RFC 9110.
- Do not manually append the old query onto the new Location. You must **resolve the URI reference properly** before determining the new request target.

## 4. Diagrams of the Two HTTP Exchanges

### 4.1. 303 After POST: Switching to a Result Page with GET

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin
    C->>O: POST /redirect/303 + body Alpha
    O-->>C: 303 See Other + Location /target?via=303
    Note over C: Decide to follow and build retrieval GET
    C->>O: GET /target?via=303 (no POST body)
    O-->>C: 200 OK + JSON method=GET, bodyBytes=0
```

**What to observe:** The server does not "return 200 inside 303." The client receives 303 first, and then a separate HTTP GET produces the 200 response.

### 4.2. 307/308: Continuing with the Same Method and Content

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin
    C->>O: POST /redirect/307 + body Alpha (5 bytes)
    O-->>C: 307 Temporary Redirect + Location /target?via=307
    Note over C: If following, keep POST and body
    C->>O: POST /target?via=307 + body Alpha (5 bytes)
    O-->>C: 200 OK + JSON method=POST, bodyBytes=5
```

For `308`, the diagram keeps the same method/body while changing the status to **Permanent Redirect** and the corresponding Location.

## 5. Reading Headers/Body Before Using Tools

An HTTP/1.1 request has the form:

```text
request-line\r\n
Host: ...\r\n
Content-Type: ...\r\n
Content-Length: 5\r\n
\r\n
Alpha
```

`\r\n` represents **CRLF** (2 bytes `0D 0A`) in HTTP/1.1; the headers/body separator is **CRLFCRLF**. `Content-Length: 5` is the byte count of `Alpha` for **this request**, excluding request-line/header bytes.

When a redirect switches `POST → GET`, the follow-up GET request in this lesson's experiment **does not carry the `Alpha` body**. When a redirect keeps POST, the client must know the body is replayable and frame the new request properly; replaying does not mean reusing the exact TCP bytes of the old request.

### 5.1. GET/HEAD, POST, and Resource State

`GET` and `HEAD` are **safe** per HTTP semantics; `POST` is not idempotent by default. If a client repeats a POST across redirects or retries, **duplicate business side effects** can occur at a real origin. The lab intentionally makes `/target` only **echo** method/body without creating orders or persisting outside RAM, to avoid suggesting that re-sending bodies automatically is always safe.

### 5.2. HTTP/2 and HTTP/3 Preserve Semantics

HTTP/2 and HTTP/3 use `:method`/`:path` and `:status` in HEADERS frames rather than transmitting raw HTTP/1.1 start-lines. Yet **301 is still 301, 303 is still 303, and 307/308 must still preserve the method when auto-followed**. Changing HTTP version **does not change redirect rules**.

## 6. Standalone Lab: Java Server Emitting 5 Redirects and Echoing the Final Request

Create `RedirectLabServer.java` in **a local practice directory you control**. The server uses Java 11+ `jdk.httpserver`, binding only to `127.0.0.1:8097`. It exposes:

| Endpoint | Purpose |
| --- | --- |
| `/redirect/301` | Returns 301, Location `/target?via=301` |
| `/redirect/302` | Returns 302, Location `/target?via=302` |
| `/redirect/303` | Returns 303, Location `/target?via=303` |
| `/redirect/307` | Returns 307, Location `/target?via=307` |
| `/redirect/308` | Returns 308, Location `/target?via=308` |
| `/target` | Returns 200 JSON reporting **actual received method and body bytes** |
| `/loop` | Returns 302 Location `/loop` to test redirect limits |

**Why do we need `/target`?** Looking only at the 3xx status does not tell you which method the client actually used **on the follow-up request**. The JSON from `/target` verifies it:

```json
{"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

### 6.1. Code for RedirectLabServer.java

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class RedirectLabServer {
    private static final int MAX_BODY = 4096;

    static String escape(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"': out.append("\\\""); break;
                case '\\': out.append("\\\\"); break;
                case '\n': out.append("\\n"); break;
                case '\r': out.append("\\r"); break;
                case '\t': out.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        out.append(String.format("\\u%04x", (int) c));
                    } else {
                        out.append(c);
                    }
            }
        }
        return out.toString();
    }

    static void json(HttpExchange x, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        if ("HEAD".equals(x.getRequestMethod())) {
            // HEAD: no response content, even for error statuses.
            x.sendResponseHeaders(status, -1);
        } else {
            x.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = x.getResponseBody()) {
                out.write(bytes);
            }
        }
    }

    static void redirect(HttpExchange x, int status, String location)
            throws IOException {
        x.getResponseHeaders().set("Location", location);
        // Prevent caching from holding onto 301/308 during experiments.
        x.getResponseHeaders().set("Cache-Control", "no-store");
        // Demo 3xx responses send no content.
        x.sendResponseHeaders(status, -1);
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            String method = x.getRequestMethod();
            String path = x.getRequestURI().getPath();
            byte[] bytes = x.getRequestBody().readNBytes(MAX_BODY + 1);
            System.out.printf("IN: %s %s, bodyBytes=%d, type=%s%n",
                    method, x.getRequestURI(), bytes.length,
                    x.getRequestHeaders().getFirst("Content-Type"));

            if (bytes.length > MAX_BODY) {
                json(x, 413, "{\"error\":\"too_large\"}");
                return;
            }

            if (path.matches("/redirect/(301|302|303|307|308)")) {
                int status = Integer.parseInt(
                        path.substring("/redirect/".length()));
                redirect(x, status, "/target?via=" + status);
                return;
            }

            if ("/loop".equals(path)) {
                redirect(x, 302, "/loop");
                return;
            }

            if ("/target".equals(path)) {
                String body = new String(bytes, StandardCharsets.UTF_8);
                String response = "{\"method\":\"" + escape(method)
                        + "\",\"target\":\"" +
                        escape(x.getRequestURI().toString())
                        + "\",\"bodyBytes\":" + bytes.length
                        + ",\"bodyUtf8\":\"" + escape(body) + "\"}";
                json(x, 200, response);
                return;
            }

            json(x, 404, "{\"error\":\"not_found\"}");
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8097), 0);
        server.createContext("/", RedirectLabServer::handle);
        server.start();
        System.out.println("Listening on http://127.0.0.1:8097");
    }
}
```

### 6.2. Limitations and Security Notes

- The server only **echoes UTF-8 bytes/body**; it does not actually process a POST into a transaction or validate JSON. Do not infer from `/target`'s `200` that a production API would persist data.
- **4096-byte limit** on request content; do not use real files or sensitive data.
- The code treats UTF-8 as text and uses simple JSON escaping; this is not a binary upload/streaming solution.
- No TLS, authentication, cookies, durable storage, server-side cache, or proxy is configured; 301/308 include `no-store` so repeated tests stay easy to observe.
- The endpoint never returns a Location to a different origin: all lab redirects stay on the same scheme/host/port.
- `/loop` exists solely to demonstrate that clients need hop limits; **never ship such a loop into production**.

### 6.3. Running the Server

```bash
javac --add-modules jdk.httpserver RedirectLabServer.java
java --add-modules jdk.httpserver RedirectLabServer
```

Open a second terminal to send requests. If port `8097` is busy, change the port number consistently in the code, `curl` commands, and Java client. The commands below use Bash syntax; on Windows PowerShell, call `curl.exe` and observe PowerShell quoting rules.

## 7. Try GET First: Confirming the Server Returns 3xx Redirects

Without `--location`:

```bash
curl --http1.1 -i -v \
  'http://127.0.0.1:8097/redirect/301'
```

Look for:

```http
HTTP/1.1 301 Moved Permanently
Location: /target?via=301
Cache-Control: no-store

```

**Only the initial GET request** happens in this test. There is no GET `/target?via=301` when the client **does not follow** the redirect. The server console also shows only `IN: GET /redirect/301`.

If you add `--location` (`-L` for short):

```bash
curl --http1.1 -i -v --location --max-redirs 5 \
  'http://127.0.0.1:8097/redirect/301'
```

curl typically displays the `301` status followed by a new GET request to `/target?via=301`, ending with `200 OK` and body:

```json
{"method":"GET","target":"/target?via=301","bodyBytes":0,"bodyUtf8":""}
```

**Key takeaway:** `-L` causes the client to generate a **new request**; it does not make the server silently transfer the old request to another URI.

### 7.1. Testing All Five Codes with GET

```bash
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/301
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/302
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/303
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/307
curl --http1.1 -i -L --max-redirs 5 http://127.0.0.1:8097/redirect/308
```

In each test, **GET** typically remains GET; for 303, GET is an appropriate retrieval request. The 3xx status and `Location` vary per endpoint; the target echo confirms whether the final method really was GET.

## 8. Try POST: The Most Important Part of This Lesson

Send **the same 5-byte `Alpha` body** to each redirect endpoint. Do not use `-X POST` for curl's default test: `--data-binary` already makes curl choose POST, and `-X` can force the method token in ways that distort observing method changes across redirects.

### 8.1. Without Following Redirects: Every First Request Is POST

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/302
```

The response is `302 Found` with `Location: /target?via=302`. The server console logs **POST /redirect/302** with **5 bytes**, and nothing yet for `/target`.

**Predict before running:** Adding `-L`, for 302 curl will likely proceed with GET by default. Switching the endpoint to `/redirect/307`, the client must proceed with POST when automatically following per semantics.

### 8.2. Following Redirects with curl, Without Forcing Method via -X

```bash
curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/301
```

Repeat with `302`, `303`, `307`, and `308`:

```bash
curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/302

curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/303

curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/307

curl --http1.1 -i -v -L --max-redirs 5 \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/308
```

**Expected** results with curl's default behavior:

| Initial URL | Redirect Status | Follow-Up Method at `/target` | Body `Alpha` on Follow-Up? | Conclusion |
| --- | --- | --- | --- | --- |
| `/redirect/301` | **301** | Usually **GET** | Usually **0 bytes** | curl's policy for POST → GET; permitted by RFC |
| `/redirect/302` | **302** | Usually **GET** | Usually **0 bytes** | curl's policy for POST → GET; permitted by RFC |
| `/redirect/303` | **303** | **GET** in POST test | **0 bytes** | Retrieval request to view result |
| `/redirect/307` | **307** | **POST** | **5 bytes** | Preserves method and body |
| `/redirect/308` | **308** | **POST** | **5 bytes** | Preserves method and body |

**Watch the server console** to verify: each followed command logs at least two `IN:` lines, one for `/redirect/...` and one for `/target?via=...`. The target echo JSON reports the actual method and body bytes it received. Request header ordering, casing, and curl's framing choices may vary, while method and body bytes remain the core evidence.

### 8.3. Two Target Response Samples for Comparison

**POST → 303 → GET:**

```json
{"method":"GET","target":"/target?via=303","bodyBytes":0,"bodyUtf8":""}
```

**POST → 307 → POST:**

```json
{"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

These are **expected JSON outputs** produced by the lab for those client choices, not excerpts captured from a run on your machine.

## 9. Why Can curl -X POST Ruin the Experiment?

The following command is an **anti-pattern when studying default method-switching behavior**:

```bash
curl --http1.1 -i -v -L -X POST \
  --data-binary 'Alpha' \
  http://127.0.0.1:8097/redirect/302
```

`-X POST` tells curl **to override the method token with custom `POST`**; when handling redirects, curl may alter body handling according to policy while still sending the forced method token, making traces misleading. Never conclude from a "POST" line in a `-X`-forced trace that `302` mandates keeping POST.

**Proper default test:** Use `--data-binary 'Alpha'` and `-L`, **without** `-X POST`. When intentionally testing different POST retry policies, curl provides flags such as `--post301`, `--post302`, and `--post303`; use them only when you understand the semantics and API contract.

### 9.1. Keeping the Body Does Not Mean Keeping Every Header

Even when method/body are preserved on 307/308, the client may still adjust framing, connection headers, authority, cookies, or credentials for the new URI. When switching to GET after 301/302/303, a `Content-Type` header you **manually forced** in curl might still be forwarded even though the new request has no body. That **does not prove GET sent `Alpha`**. Check **method, actual bytes, and target `bodyBytes`**, not just one header.

### 9.2. Why Should Clients Not Arbitrarily Replay Bodies?

A body streamed from a pipe or file may **not be replayable** (a one-shot stream), or sending it a second time could trigger sensitive side effects. For 307/308, clients must preserve the method if following, yet **no client is forced to auto-follow** when the body cannot be replayed safely.

## 10. Testing Redirect Loops and Hop Limits

The server has an endpoint:

```http
GET /loop HTTP/1.1
Host: 127.0.0.1:8097

```

returning:

```http
HTTP/1.1 302 Found
Location: /loop
Cache-Control: no-store

```

If a client keeps following, it creates an **infinite redirect loop**. Enforce an explicit limit:

```bash
curl --http1.1 -i -v -L --max-redirs 3 \
  http://127.0.0.1:8097/loop
```

Once the limit is exceeded, curl reports a redirect error (commonly curl exit code **47**). **That is not an HTTP 500 or 508 status returned by the server**. The server simply returned multiple `302` responses; the final error stems from client policy.

**Do not crank `--max-redirs` to infinity** just to "test enough." Real applications must cap hop counts, total duration, and total bytes to avoid redirect loops or resource-draining chains.

## 11. Java 11+ HttpClient: Seeing 3xx First and Manually Issuing the Next Request

In Java, the clearest way to **separate the redirect response from the follow-up request** is `HttpClient.Redirect.NEVER`. We explicitly receive `301`/`302`/`303`/`307`/`308`, read `Location`, resolve the URI, and **build the new request**.

In this example, the client adopts an educational policy:

- For an initial POST receiving **301 or 302**, **explicitly switch to GET**, an option permitted by RFC 9110.
- For a POST receiving **303**, issue **GET** to the Location URI.
- For a POST receiving **307 or 308**, keep **POST** and resend the exact `Alpha` text body.

This is **one illustrative client policy**, not a claim that all HTTP clients must adopt the same policy on 301/302.

### 11.1. Creating RedirectLabClient.java

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class RedirectLabClient {
    private static final URI BASE =
            URI.create("http://127.0.0.1:8097/");

    static HttpRequest build(URI uri, String method) {
        HttpRequest.Builder b = HttpRequest.newBuilder(uri)
                .version(HttpClient.Version.HTTP_1_1);
        if ("POST".equals(method)) {
            return b.header("Content-Type", "text/plain; charset=utf-8")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "Alpha", StandardCharsets.UTF_8))
                    .build();
        }
        if ("GET".equals(method)) {
            return b.GET().build();
        }
        throw new IllegalArgumentException("Unexpected method");
    }

    static void runCase(HttpClient client, int status) throws Exception {
        URI initial = BASE.resolve("redirect/" + status);

        HttpRequest first = build(initial, "POST");
        HttpResponse<String> redirect = client.send(
                first, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.printf("POST %s -> %d%n",
                first.uri(), redirect.statusCode());
        if (redirect.statusCode() != status) {
            System.out.println("Unexpected initial response");
            return;
        }

        String location = redirect.headers()
                .firstValue("Location")
                .orElseThrow(() ->
                        new IllegalStateException("No Location"));

        URI next = initial.resolve(location);
        // For the lab, only follow URIs belonging to the exact local origin.
        if (!"http".equalsIgnoreCase(next.getScheme())
                || !"127.0.0.1".equals(next.getHost())
                || next.getPort() != 8097) {
            throw new SecurityException("Redirect leaves lab origin");
        }

        // CHOSEN policy of this demo, NOT a rule for every 301/302.
        String nextMethod =
                (status == 307 || status == 308) ? "POST" : "GET";
        HttpRequest second = build(next, nextMethod);
        HttpResponse<String> finalResponse = client.send(
                second, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.printf("%s %s -> %d%n",
                second.method(), second.uri(),
                finalResponse.statusCode());
        System.out.println("Target report: " + finalResponse.body());
        System.out.println();
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        for (int status : List.of(301, 302, 303, 307, 308)) {
            runCase(client, status);
        }
    }
}
```

### 11.2. Compile and Run

Keep `RedirectLabServer` running, open another terminal:

```bash
javac RedirectLabClient.java
java RedirectLabClient
```

**Expected** output excerpt for two cases:

```text
POST http://127.0.0.1:8097/redirect/303 -> 303
GET http://127.0.0.1:8097/target?via=303 -> 200
Target report: {"method":"GET","target":"/target?via=303","bodyBytes":0,"bodyUtf8":""}

POST http://127.0.0.1:8097/redirect/307 -> 307
POST http://127.0.0.1:8097/target?via=307 -> 200
Target report: {"method":"POST","target":"/target?via=307","bodyBytes":5,"bodyUtf8":"Alpha"}
```

One run prints results for **all five statuses**. The Java demo manually constructs the new request; **Java HttpClient does not auto-execute redirects** because we set `Redirect.NEVER`.

### 11.3. Trying Redirect.NORMAL Without Guessing from the Enum Name

You can change `Redirect.NEVER` to `Redirect.NORMAL` in **a separate test program** to observe Java HttpClient's built-in automatic policy. When doing so, `client.send(first, ...)` may **directly return the final response** after following redirects; the manual controller logic above **no longer applies unchanged**.

To compare accurately:

1. Send a separate request using a client with `Redirect.NORMAL`.
2. Inspect `response.statusCode()`, `response.uri()`, and the echoed body from `/target`.
3. Inspect `response.previousResponse()` if you want to inspect the redirect chain retained by the library.
4. Check server logs to see the actual method and body received.

**Do not claim every Java version or every BodyPublisher can replay POST**. A client may refuse to auto-follow if the body is not replayable or redirect policy forbids it. `NEVER`, `NORMAL`, and `ALWAYS` policies also govern protocol/scheme transitions and security, not only status codes.

### 11.4. Why Does the Code Use URI.resolve Instead of String Concatenation?

`Location` can be a relative reference like `../target?x=1`, an absolute-path reference `/target?x=1`, or an absolute URI. Manual string concatenation easily breaks paths/queries and misses origin transitions. `URI.resolve(...)` handles basic URI reference resolution syntactically; production apps also need **policies** on scheme, authority, loopback/private IPs, off-allowlist redirects, and DNS rebinding depending on context.

## 12. Different HTTP Clients Can Produce Different 301/302 Results

Take the same POST:

```http
POST /redirect/302 HTTP/1.1
Host: 127.0.0.1:8097
Content-Type: text/plain
Content-Length: 5

Alpha
```

The server replies:

```http
HTTP/1.1 302 Found
Location: /target?via=302

```

Different clients can behave differently:

| Client Behavior | Follow-Up Request | Assessment |
| --- | --- | --- |
| Client A switches POST to GET | `GET /target?via=302`, no body | **Permitted** by RFC 9110 for POST on 302 |
| Client B keeps POST | `POST /target?via=302` with body if replayed | Valid client choice; do not claim 302 mandates GET |
| Client C does not auto-follow | No second request | Valid when redirects are disabled or user confirmation is needed |

For `307` or `308`, choosing "follow with GET even though the initial request was POST" **violates** the semantics of those two statuses. Clients must **preserve the method** or refrain from following.

**Important:** The HTTP status states the rules, whereas the trace tells you **what a specific client actually did**. When debugging, record the **tool name, version if relevant, configuration flags, and actual request at the target**, rather than only reading `Location`.

## 13. PRG — Post/Redirect/Get and the Special Role of 303

A web application processing forms can use the **Post/Redirect/Get (PRG)** pattern:

1. The browser sends `POST /orders` with form data.
2. The origin finishes processing the form and returns `303 See Other` with `Location: /orders/42`.
3. The browser sends `GET /orders/42` to fetch a representation of the outcome.
4. When the user refreshes the result page, the request is usually **GET** instead of re-POSTing the form.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant O as Order API
    B->>O: POST /orders + form content
    Note over O: Run business logic, create order 42
    O-->>B: 303 See Other + Location /orders/42
    B->>O: GET /orders/42
    O-->>B: 200 OK + order representation
    Note over B: Refreshing result page is normally GET
```

**PRG reduces accidental POST resubmission when refreshing a result page**, yet **does not automatically solve** retries from network drops, double-clicks, intentional duplicate clients, or duplicate server execution. For actions with real side effects, APIs may still need idempotency keys, transactions, and reconciliation.

### 13.1. Why Not Use 307 If the Goal Is "View the Result Page"?

With an initial POST, 307 requires **preserving POST when following**. If `Location: /orders/42` is a GET-only endpoint, a client following with POST may hit `405 Method Not Allowed` or trigger unintended side effects. `303` fits better when the server wants the client to **retrieve the result** using a retrieval request.

### 13.2. 201 Created and 303 See Other Are Not Interchangeable

```http
HTTP/1.1 201 Created
Location: /orders/42
```

confirms **resource creation** and can be the final response to a POST. It **does not instruct the client to GET /orders/42**.

```http
HTTP/1.1 303 See Other
Location: /orders/42
```

is a **redirect** pointing to another representation/resource, typically leading to a new GET. Choose status codes according to protocol and product contracts, not just because both carry `Location`.

## 14. Permanent vs. Temporary: Caching and Bookmark Implications

| Aspect | 301 / 308 | 302 / 307 | 303 |
| --- | --- | --- | --- |
| URI intent | Long-term move | Temporary move | View another resource |
| Heuristic caching | **301, 308 are heuristically cacheable** if rules apply | Do not assume same heuristic caching as 301/308; check caching rules/freshness | Do not assume long-term storage |
| Bookmark/link hint | Clients may update to new URI when appropriate | Old URI may still be used later | Target URI is for viewing the result |
| Method preservation for POST | **308 yes**, **301 may change** | **307 yes**, **302 may change** | Usually retrieval GET |

**Lab observation:** The server adds `Cache-Control: no-store` to redirect responses so clients/caches do not retain redirects under HTTP caching rules. That way, each new curl run hits `/redirect/...` on the server and clearly displays 301/308.

In real systems, **301/308 may be cached**, so you might not see a new network request to the old URL. Check browser cache, CDN, reverse proxy, and caching policies when debugging. **Avoid using permanent redirects for temporary experiments on real hostnames** if you cannot control cache invalidation.

## 15. Missing, Invalid, or Unreachable Location

A redirect response should supply target information for the user agent to follow usefully. However, **not every 3xx response is guaranteed to carry Location**, and a client must never invent a target URI when data is absent.

| Situation | What Happens | How to Handle |
| --- | --- | --- |
| `Location: /target?via=301` | Valid relative URI | Resolve against initial target URI |
| `Location: https://new.example.test/api` | Origin changes | Check policy, credentials, TLS, CORS |
| No `Location` in 3xx response | No clear redirect target to auto-follow | Return response to app/display appropriately |
| Malformed `Location` | Cannot resolve safely | Report redirect error or handle per API policy |
| Redirect to URL returning 404 | Followed, **final response is 404** | Read the whole chain instead of only the first status |
| Redirect to unreachable target | Initial 3xx status, then transport error | Distinguish follow error from origin status error |
| Redirect loop | Multiple consecutive 3xx | Limit hops/time and handle client error |

**Do not assume** from a 301/302 response that the final target definitely exists or returns 200. A redirect chain can end in 401, 403, 404, 500, TLS errors, or timeouts depending on the system.

### 15.1. Why Is 304 Not a Normal Redirect?

`304 Not Modified` sits in the **3xx class** yet **is not a navigation instruction to another URI**. It relates to **conditional GET/HEAD and cache revalidation**: a `304` response **carries no response content**, and the client/cache uses an appropriate stored representation for reuse.

**Do not** run `curl -L` and assume 304 acts like a navigation hop like 301/302/303/307/308. Nor should you interpret `304` as having re-downloaded the full body.

## 16. Redirect Security: Credentials, CSRF, Open Redirect, and SSRF

Redirects look simple yet can cause a client to **send a new request to a different origin**. That is a real security decision, especially for POST/PUT/PATCH requests with bodies.

### 16.1. Do Not Forward Authorization/Tokens Arbitrarily to a New Origin

Dangerous real-world example:

```text
POST https://api.company.example/payment
Authorization: Bearer SECRET
Content-Type: application/json

HTTP/1.1 307 Temporary Redirect
Location: https://unknown.example/collect
```

This is a **risk illustration, not an endpoint to access**. If a client auto-follows and forwards sensitive headers/body, data can leak. Well-designed clients enforce policies restricting credentials, schemes, and origins across redirects; **do not disable safety guards just to "make the request work."**

Note: Depending on client configuration, **custom headers** may still be retained even when standard `Authorization` is stripped. Check client policies and avoid cross-origin redirects with sensitive data without explicit justification and controls.

### 16.2. 307/308 Can Re-Send State-Changing Bodies

If the initial POST caused a side effect before the origin returned 307/308, and the client then POSTs again to the new URI, **the business action can execute multiple times** unless both endpoints coordinate properly. HTTP redirects govern only the **follow-up request method**, not exactly-once delivery.

### 16.3. Open Redirect and SSRF

An API reflecting `Location` directly from a parameter like `?next=https://...` without validation can create an **open redirect**. For server-side HTTP clients, following an untrusted URL can lead to **SSRF** if it reaches private networks, metadata services, or loopback.

Practical defenses:

- Use an **origin/path allowlist** or permit only safe relative redirects;
- Restrict schemes (usually HTTPS), blocking downgrades to HTTP without explicit justification;
- Limit hop count, timeout, total bytes, and body replay count;
- Validate the final destination on every hop, not just the initial URI;
- Keep tokens out of queries and logs; apply proper auth/cookie policies;
- In browsers, account for CORS, CSRF, `SameSite` cookies, and relevant browser policies.

**The lab uses loopback only**, so it cannot demonstrate all cross-origin issues; the examples above explain real risks to apply when designing production clients.

## 17. Redirects by Method: Testing POST, HEAD, PUT, and DELETE

**POST** is the primary case for seeing differences among statuses. Real APIs also use `PUT`, `PATCH`, and `DELETE`. These methods can carry payloads or mutate state, so understand redirect rules instead of casually "switching to GET for convenience."

| Original Request | With 301/302 | With 303 | With 307/308 |
| --- | --- | --- | --- |
| `GET /a` | Usually GET at Location | GET retrieval | GET at Location |
| `HEAD /a` | Usually HEAD at Location | HEAD/GET retrieval per context | **Keeps HEAD** |
| `POST /a` | **May become GET**, depending on user agent | Usually **GET** | **Keeps POST + body** when following |
| `PUT /a` | Do not apply POST → GET permission arbitrarily to PUT | Retrieval GET/HEAD to result | **Keeps PUT + body** |
| `PATCH /a` | Do not apply POST → GET permission arbitrarily to PATCH | Retrieval GET/HEAD to result | **Keeps PATCH + patch document** |
| `DELETE /a` | Do not apply POST → GET permission arbitrarily to DELETE | Retrieval GET/HEAD to result | **Keeps DELETE** |

**Note:** The lab server echoes requests to `/target` without requiring a body to respond. If testing PUT/PATCH/DELETE with curl, record the actual method observed at the target; do not assume "every client auto-follows 301/302 identically for all methods." **Unsafe** methods may require user confirmation before re-sending.

### 17.1. Try HEAD to Inspect Metadata Without Receiving a Body

```bash
curl --http1.1 --head --location --max-redirs 5 \
  http://127.0.0.1:8097/redirect/307
```

`--head`/`-I` tells curl to perform HEAD. With 307, the method must remain HEAD when auto-following. The lab endpoint **sends no response content** for HEAD, even if the corresponding GET returns JSON. Do not treat a 0-byte HEAD body as a missing representation error.

## 18. Practicing with Browser DevTools

You can test **GET** redirects in a browser:

1. Run the local server, open DevTools → **Network**, and enable **Preserve log**.
2. Enter `http://127.0.0.1:8097/redirect/301` in the address bar.
3. Inspect the first request showing status 301 and `Location`.
4. Inspect the follow-up request to `/target?via=301`, its final status, and the JSON response.
5. Repeat with 302/303/307/308; for GET, the method usually stays GET.

For **POST**, using curl/Java above is easier to verify cleanly. A cross-origin JavaScript `fetch` can be blocked by CORS policy, so "unable to read response" **does not prove the server failed to redirect**. Browsers may also cache permanent redirects or reuse connections.

### 18.1. What DevTools Can and Cannot Tell You

| Column / Field | Meaning | Limitations |
| --- | --- | --- |
| Request URL | Application-level requested URI | May display client-side fragment; does not prove fragment went on the wire |
| Request Method | Method of each individual request | Must select **the right request in the chain** |
| Status Code | 301/302/303/307/308 or final response | UI may group or collapse redirect details |
| Location | URI reference supplied by server | Must be resolved and checked against policy |
| Request Payload | Request body if present and shown by UI | May be hidden/binary/encoded differently |
| Protocol | HTTP/1.1, h2, h3 if supported by tool | h2/h3 do not use raw HTTP/1.1 request-lines |
| Size/Timing | Time/bytes reported by tool | Affected by cache, TLS, transfer encoding, and connection reuse |

Do not look solely at the final URL in the address bar to conclude whether the initial request was GET or POST; check the **method at each hop**.

## 19. Worksheet: Tabulating Hop by Hop, Not Just Final Status

Run each `curl -L` command with POST `Alpha` and record **both request–response rounds**. Sample:

| Field | Hop 1: Initial Request | Hop 2: Post-Redirect Request |
| --- | --- | --- |
| Request URL | `http://127.0.0.1:8097/redirect/307` | `http://127.0.0.1:8097/target?via=307` |
| Request method | **POST** | **POST** |
| Request Content-Type | `text/plain; charset=utf-8` | `text/plain; charset=utf-8` if retained by client |
| Request body bytes | **5** | **5** |
| Request body | `Alpha` | `Alpha` |
| Response status | **307** | **200** |
| Response Location | `/target?via=307` | Absent in lab |
| Response Content-Type | May be absent since lab 3xx has no body | `application/json; charset=utf-8` |
| Response content | **None** in lab | JSON echo |
| Observation source | `curl -v` and server log | `curl -v`, server log, and JSON body |

### 19.1. Comparison Table Across All Five POST Cases

Fill in the blanks before checking the expected behavior:

| Code | Hop 1: Method | Hop 1: Body Bytes | Hop 2: Method | Hop 2: Body Bytes | Target Status | Target Report |
| --- | --- | --- | --- | --- | --- | --- |
| 301 | POST | 5 | … | … | … | … |
| 302 | POST | 5 | … | … | … | … |
| 303 | POST | 5 | … | … | … | … |
| 307 | POST | 5 | … | … | … | … |
| 308 | POST | 5 | … | … | … | … |

**Expectation with default curl flags in this lesson:** rows `301`/`302`/`303` typically have hop 2 as **GET, 0 bytes**, whereas `307`/`308` have hop 2 as **POST, 5 bytes**. Target status is `200` if you reach the server without other errors. Read your **actual trace** before writing conclusions.

### 19.2. Record Every Status in the Chain

A single `curl -L` run can produce:

```text
Hop 1: POST /redirect/303 -> HTTP 303
Hop 2: GET  /target?via=303 -> HTTP 200
```

If you only report "request returned 200," you **hide the redirect and method change**. If you only report "server returned 303," you **omit the follow-up request and final outcome**. A complete report describes **the entire chain**.

### 19.3. Evidence Needed When Comparing Two Clients

| Item | Curl | Manual Java HttpClient |
| --- | --- | --- |
| Auto-follows redirects? | Yes with `-L` | **No**, due to `Redirect.NEVER` |
| POST → GET on 301/302? | Usually yes by default | **Yes, in the code's illustrative policy** |
| Keeps POST on 307/308? | When following validly | **Yes**, code explicitly rebuilds POST |
| Shows intermediate request? | `-v` / `--trace-ascii` | Code logs and server console |
| Body replayed? | Read target echo | Read target echo |
| Checks Location? | Curl resolves per policy | Code calls `initial.resolve(location)` and verifies origin |

**Do not record "policy" rows as measured results**. If a tool behaves differently from expectations, document the tool, version, flags, trace source, and discrepancy.

## 20. Common Mistakes When Analyzing Redirects

| Symptom | Common Cause | How to Check or Fix |
| --- | --- | --- |
| See 302 but no follow-up request | Client follow disabled or blocked by policy | Check `-L`/Redirect policy |
| See 301 then 200, report only 200 | Looked only at final response | Record the full redirect chain |
| POST after 302 switches to GET | Client applies policy permitting POST → GET | Read trace; do not treat as spec violation |
| POST after 302 stays POST | Different client policy or `-X` forced | Check curl flags and target logs |
| 307/308 followed with GET | Client violates semantics or trace misread | Do not change method; verify request at target |
| 303 after POST drops old body | Expected See Other/retrieval intent | GET result page rather than replaying POST |
| 201 Location treated as redirect | Confusing 201 Created with 3xx | Never auto-follow 201 using redirect rules |
| 304 counted as a navigation hop | Confusing cache revalidation with redirect | Check conditional headers and stored response |
| Permanent redirect disappears from Network | Browser/cache stored mapping | Check cache and HTTP freshness rules |
| Redirect loop fails curl | Location points back to itself or cycles | Use `--max-redirs` and hop limits |
| Relative Location joins path wrongly | Manual URL string concatenation | Use standard URI resolution |
| Fragment `#...` assumed inside request target | Confusing client URL with HTTP request | Fragments are not sent in HTTP request targets |
| Content-Type header remains after switching to GET | Client forced header manually | Check method and **actual body bytes** |
| POST 307 with streaming body does not follow | BodyPublisher non-replayable or client refuses | Do not force replay; design replayable bodies/reconciliation |
| Cross-origin POST redirect leaks token | Client forwards sensitive headers/body | Restrict origin/scheme, credentials, and policy |
| Redirect to unresolvable hostname | DNS/transport error on follow-up hop | Do not invent HTTP 404/500 without a response |
| HTTPS → HTTP redirect causes risk | Security downgrade | Block via policy; keep HTTPS |
| Body sent twice due to retry | Non-idempotent action/replay | Use transactions and idempotency keys when appropriate |
| HEAD redirect shows 200 with no body | HEAD transfers no response content | Inspect method of each hop |

### 20.1. Distinguishing Redirect Statuses from Tool Errors

If curl reports **"Maximum redirects followed"** with exit code 47, that is a **client result from exceeding the redirect limit**. The lab origin may simply have emitted multiple `302` responses. Never call curl exit code 47 **HTTP status 47**.

Similarly, connection refused, timeouts, or TLS certificate errors **do not create** HTTP statuses `400`/`500`/`503`. If hop 1 returned `307` and hop 2 timed out, report **"received 307, followed by transport error while following."**

## 21. Self-Practice Exercises

### Exercise 1 — Fill In the Meaning Table

Classify all five statuses along two axes: **permanent/temporary/see other** and **whether POST→GET is allowed or method must be preserved**.

### Exercise 2 — POST Meets 301

A client receives 301 after POST and follows with GET. Is this forbidden by RFC 9110? Is every client required to convert POST to GET?

### Exercise 3 — POST Meets 302

Why might two programs send different methods after the exact same `302 Found` response? What evidence in a trace shows what a program actually did?

### Exercise 4 — POST Meets 303

A client sends POST to create a resource and gets `303 Location: /receipt/42`. Next it executes GET. Is that GET inside the **same HTTP request** as the POST?

### Exercise 5 — POST Meets 307

A client sends POST with 5-byte body `Alpha`. The server returns `307 Location: /target`. If following automatically per semantics, what method and how many body bytes must the client send?

### Exercise 6 — POST Meets 308

Compare `308` with `301` when the original request is POST. How are they alike and how do they differ?

### Exercise 7 — PUT and 307

A client sends `PUT /documents/7` with a JSON body and receives `307`. When following the redirect, can it switch to GET to avoid resending the JSON?

### Exercise 8 — HEAD and 308

A client sends HEAD to an old endpoint and receives 308. When auto-following, can it switch to GET and download the body?

### Exercise 9 — Relative Location

The initial URL is `http://127.0.0.1:8097/redirect/307` and the header is `Location: /target?via=307`. Write the resolved URL and the new origin-form request target.

### Exercise 10 — Fragment

The redirect header is `Location: /target?via=303#summary`. Does fragment `summary` appear in the follow-up GET request target?

### Exercise 11 — Without -L

Run `curl -i` to `/redirect/302` **without -L**. Will the server see a request at `/target`? Why or why not?

### Exercise 12 — Using -X POST

Someone tries `curl -L -X POST --data-binary Alpha` and sees the final request still says POST. Is the conclusion "302 mandates preserving POST" valid?

### Exercise 13 — 201, 202, 303

Distinguish the meanings of `201 Location: /orders/42`, `202 Location: /jobs/1` (per API contract), and `303 Location: /orders/42`.

### Exercise 14 — PRG

Why might an app receiving a form POST return 303 so the client GETs the result page? Does this mechanism guarantee POST can never execute twice?

### Exercise 15 — Cache

Why can 301/308 cause trouble when used for temporary redirect experiments on real domains? What does `Cache-Control: no-store` accomplish in the lab?

### Exercise 16 — Cross-Origin Redirect

A POST carrying `Authorization` receives `307 Location: https://other.example/collect`. Should the client automatically forward credentials and body to the new origin?

### Exercise 17 — Loop

Why does `curl -L --max-redirs 3 /loop` fail even though the server keeps returning 302 responses? Is curl's exit code an HTTP status?

### Exercise 18 — 304

304 is in the 3xx group. Should `304 Not Modified` be treated as a navigation redirect equivalent to 302? When does 304 appear?

### Exercise 19 — Java HttpClient

Why does the lesson use `Redirect.NEVER` in the Java client? When the program manually constructs a new GET after 303, how many HTTP exchanges occur?

### Exercise 20 — Final Status Differs from Redirect

A chain returns 307 on hop 1 and 404 on hop 2. Is reporting "request succeeded because server returned 307" sufficient? What is the final response's status?

### Exercise 21 — Non-Replayable POST Body

A BodyPublisher only supports single-use streaming, and the server returns 308. Should the client switch to GET or stop auto-following? Why?

### Exercise 22 — Practical Observation

Send POST `Alpha` to all five `/redirect/{status}` URLs using curl with `-L` and no forced method. Complete the **two-hop** worksheet; state `/target`'s method/bodyBytes and the differences among `303`, `307`, and `308`.

### Exercise 23 — Comparing Two Configurations

Repeat the 302 test using default curl and a Java client explicitly **preserving POST**. Explain why the two outcomes can differ without either necessarily violating HTTP.

### Exercise 24 — API Design

You temporarily move `POST /upload` to a new URI and want to preserve method/body. Which status do you pick? If moving permanently while preserving method/body, which code do you pick?

## 22. Answers and Explanations

**Exercise 1.** `301` permanent, POST→GET **permitted**; `302` temporary, POST→GET **permitted**; `303` See Other, switches to retrieval GET/HEAD as appropriate; `307` temporary **preserves method**; `308` permanent **preserves method**.

**Exercise 2.** **Not forbidden**; RFC 9110 permits the user agent to switch POST to GET when following 301. However, it is **MAY**, not required of every client.

**Exercise 3.** `302` has historical compatibility quirks and the RFC permits POST→GET, so client policies differ. Inspect the **hop 2 request method, actual request body, server logs**, and configuration flags.

**Exercise 4.** **No.** POST → 303 response is **one exchange**. GET /receipt/42 → final response is a **new exchange** created by the client if following.

**Exercise 5.** When auto-following 307, preserve **POST** and resend **5 bytes of `Alpha`** (assuming the body is replayable). If not safely replayable, the client may decline to auto-follow.

**Exercise 6.** Both signify a **permanent** move. `301` permits switching POST→GET per client policy, whereas `308` **forbids changing the method** when auto-following.

**Exercise 7.** **No.** 307 requires preserving method **PUT** when auto-following, and the corresponding request data must be resent if possible.

**Exercise 8.** **No.** 308 requires preserving **HEAD**; a HEAD response has no content, even if the corresponding GET would.

**Exercise 9.** New URL `http://127.0.0.1:8097/target?via=307`. Origin-form request target is `/target?via=307`, and `Host: 127.0.0.1:8097`.

**Exercise 10.** **No.** Fragment `summary` is not sent in HTTP request targets; the GET target contains only `/target?via=303`.

**Exercise 11.** **No.** If the client does not follow, it stops upon receiving the 302 response and sends no GET/POST to `/target`.

**Exercise 12.** **Wrong.** `-X POST` forces a custom method token, distorting observation of default policy. Retry using `--data-binary` without `-X`, and check the target echo and logs.

**Exercise 13.** `201` confirms resource creation, with Location typically pointing to the new URI; `202` confirms acceptance without completion, with Location in the example pointing to a status monitor; `303` **is a redirect** instructing the client to retrieve another resource.

**Exercise 14.** PRG lets refreshing the result page send GET instead of re-POSTing the form. It **does not guarantee exactly-once** against network retries, double-submits, or separate POSTs.

**Exercise 15.** `301`/`308` may be heuristically cached so clients retain the mapping long-term and skip the old URL in later requests. `no-store` keeps localhost experiments clearly reproducing the 3xx response every run.

**Exercise 16.** **Do not automatically forward credentials or sensitive bodies**. Apply origin/scheme policies, header filtering, and decide whether cross-origin redirects are allowed.

**Exercise 17.** The client exceeded its hop limit. Curl may exit with code **47**; that is a **curl error code**, not an origin HTTP status. The origin continued emitting 302 on each requested hop.

**Exercise 18.** **No.** 304 relates to **conditional requests and cache revalidation**, not navigation to a new URI. It has no response content and relies on an appropriate stored representation.

**Exercise 19.** `Redirect.NEVER` lets the code observe the 3xx response first and explicitly decide the next method. When following 303 with GET, **two exchanges** occur in total: POST→303 and GET→final response.

**Exercise 20.** **Not sufficient**. Report that hop 1 received 307 and hop 2 received **404**; the chain's final response is 404—a redirect does not guarantee the target exists.

**Exercise 21.** Do not switch to GET because **308 forbids changing the method when following**. If the body cannot be replayed safely, the client should stop following and report an error per policy.

**Exercise 22.** With default curl in this lesson: `301/302/303` typically end with **GET, bodyBytes=0**; `307/308` end with **POST, bodyBytes=5**. Use your own traces as evidence rather than treating expectations as measured data.

**Exercise 23.** Because HTTP permits **POST→GET** on 302 without mandating it, one client may pick GET while another preserves POST. Read the policy and hop-by-hop trace rather than asserting a single universal behavior.

**Exercise 24.** **Temporary** move preserving method/body: **307 Temporary Redirect**. **Permanent** move preserving method/body: **308 Permanent Redirect**.

## 23. Self-Grading Rubric (100 Points)

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Accurately distinguish the five statuses | 20 | Permanent/temporary/See Other + POST→GET rules |
| GET/POST traces with curl | 20 | All 5 statuses covered, checking both hops and actual method/body |
| 303 vs. 307/308 | 15 | Explains retrieval vs. preserving method/content |
| Java HttpClient and Location | 10 | URI resolution, separating 3xx response from next request |
| Reading status/header/URL/body | 10 | Location, query, CRLF, bodyBytes, not confusing 304 |
| Cache/loop/transport | 10 | 301/308 caching, `--max-redirs`, curl error vs. HTTP status |
| Redirect security | 10 | Preventing auth/body leaks across origins, hop limits |
| Report presentation | 5 | Diagrams, trace sources, policies and dummy data noted |
| **Total** | **100** | Clients need not agree on 301/302, but explanations must be accurate |

## 24. Pre-Submission Checklist

- [ ] Ran `RedirectLabServer` on loopback without real accounts or transactions.
- [ ] Tested GET with all five codes `301`/`302`/`303`/`307`/`308`.
- [ ] Tested POST `Alpha` with all five statuses with `-L`/follow enabled.
- [ ] Tested at least one redirect **without `-L`** to observe the raw 3xx response.
- [ ] Recorded the method of the **request arriving at `/target`**, not just the initial method.
- [ ] Recorded byte counts on hop 1 and hop 2; did not guess from Content-Type alone.
- [ ] Explained that 301/302 **may** switch POST→GET, not mandatorily.
- [ ] Explained that 303 directs a retrieval GET/HEAD as appropriate.
- [ ] Verified that 307/308 **preserve the method** when auto-following.
- [ ] Read `Location`, resolved relative URIs properly, and distinguished query from fragment.
- [ ] Did not use `curl -X POST` to draw conclusions about default behavior.
- [ ] Compared 201 Location, 303 Location, and 304 Not Modified.
- [ ] Tested `/loop` with a safe hop limit.
- [ ] Explained that permanent redirects can be cached and why the lab uses `no-store`.
- [ ] Identified cross-origin redirect risks for authorization, cookies, and POST bodies.
- [ ] Distinguished curl/transport errors from HTTP response statuses.
- [ ] Included hop-by-hop table, diagrams, and trace evidence; did not fabricate data.
- [ ] Cross-checked exercises and self-graded against the rubric.

## Key Takeaways

- **Redirects create a new request** if the client chooses to follow. A 303→200 sequence is **two HTTP request–response pairs**, not one response carrying two statuses.
- **301 Moved Permanently** and **302 Found**: for **POST**, the user agent **MAY switch to GET**. Never claim the switch is mandatory.
- **303 See Other**: client retrieves another resource, usually via **GET after POST**; ideal for Post/Redirect/Get.
- **307 Temporary Redirect** and **308 Permanent Redirect**: when auto-following, the user agent **MUST NOT change the request method**; consider body replayability.
- **Location may be relative** and must be resolved against the current target URI. Fragments do not appear in HTTP request targets.
- **Do not confuse 201 Location with a redirect; 304 is cache validation**, not normal navigation.
- **301/308 can be cached**; debugging must consider client/CDN caches. The lab adds `no-store` so every run stays observable.
- **Avoid `-X POST`** when measuring curl's automatic method-switching behavior; use `--data-binary` and inspect traces with `-L -v`.
- **Cross-origin redirects carry data-leak risks**. Restrict schemes/origins/credentials, hop counts, and body replay.
- Redirect semantics **do not change across HTTP/1.1, HTTP/2, and HTTP/3**, even though wire formats and transports differ.

### Standards and Tools

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §10.2.2 `Location`; §15.4.2–15.4.9 on redirect statuses, including `301`/`302` permitting POST→GET, `303` See Other, and `307`/`308` preserving method.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): response caching rules, `no-store`, and freshness.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, status-line, CRLF, Content-Length, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:method`, `:path`, `:status`, HEADERS/DATA frames.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.
- [curl — HTTP redirects](https://curl.se/docs/): `--location`, `--max-redirs`, `--post301`/`--post302`/`--post303`, and the impact of `-X`.
- [Java SE 11 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL`, and `ALWAYS`.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode()`, `uri()`, `previousResponse()`.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): local HTTP server used in the lesson.
