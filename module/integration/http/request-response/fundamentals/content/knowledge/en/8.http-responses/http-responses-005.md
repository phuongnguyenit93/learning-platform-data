# Responses Without Content: HEAD, 204, and 304

An HTTP response can contain a **status line/status**, **response headers**, and **no response body**. This is often **protocol-compliant behavior**, not a sign of network data loss. Three key cases when reading responses are **requests using the `HEAD` method**, **status `204 No Content`**, and **status `304 Not Modified`**.

Compare these three scenarios:

- A client sends `HEAD /files/manual.pdf` to inspect resource information without downloading the file: the server may return `200 OK` with `Content-Type` and `Content-Length`, yet **send zero bytes of file content**.
- A client sends a configuration update request and the server returns `204 No Content`: the operation succeeded and **there is no content for the client to read**.
- A client stored a previous GET copy and asks the server whether it is still fresh. The server returns `304 Not Modified`: the client **reuses the cached representation** instead of expecting a new body inside `304`.

In module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, this topic connects methods, status codes, headers, caching, bodies, HTTP versions, and connection management. Reading these responses accurately prevents empty-JSON parse errors, hanging on incorrect length reads, and unnecessary resource reloads.

## 1. What Does "No Content" Mean?

In this lesson, **no response content/body** means that after the header section, **zero bytes belong to the content of the current response**. The response can still carry a status code and very useful headers.

In HTTP/1.1, a normal response is represented as:

```text
HTTP/1.1 200 OK\r\n
Content-Type: application/json\r\n
Content-Length: 11\r\n
\r\n
{"ok":true}
```

For a response without content, the message ends immediately after the blank line terminating the header section (though the connection may still be reused for another request):

```text
HTTP/1.1 204 No Content\r\n
Cache-Control: no-store\r\n
\r\n
[End of response; no body]
```

In both examples, `\r\n` illustrates the **CRLF** byte pair and the blank line between headers and content. The line `[End of response; no body]` is an annotation, **not transmitted bytes**.

**No body** differs from the following data forms:

| Case | Has content? | Meaning |
|---|---|---|
| `204 No Content` | **No** | Succeeded with no response content per status semantics |
| `200 OK` with JSON `null` | **Yes**, four ASCII bytes `null` | Response carries a JSON value of `null` |
| `200 OK` with JSON `{}` | **Yes**, two ASCII bytes `{}` | Response carries an empty JSON object |
| `200 OK` with `Content-Length: 0` | Zero content bytes, yet status is `200` | Must be interpreted per method and contract; do not silently reinterpret as `204` |
| `HEAD` returning `200` and `Content-Length: 1024` | **No** | `1024` may describe the content length of the **corresponding GET**, not bytes currently transmitted |
| `304 Not Modified` | **No** | Client uses its stored copy if a matching one exists |

Specifically, **ending a response does not mean closing the connection**. In HTTP/1.1, a connection can continue serving subsequent requests. In HTTP/2 and HTTP/3, completion is expressed via streams/frames; closing the entire connection is unnecessary as well.

## 2. Quick Comparison: HEAD, 204, and 304

These three concepts live at **two different layers**: `HEAD` is an **HTTP request method**; `204` and `304` are **response status codes**. They can combine—for example, a `HEAD` request can receive status `200` or `304`.

| Aspect | Response to `HEAD` | `204 No Content` | `304 Not Modified` |
|---|---|---|---|
| Trigger condition | Client sends `HEAD` method | Server chooses status code `204` | Conditional `GET` or `HEAD` confirms stored representation matches |
| Main message | Returns metadata as if retrieved via `GET`, without transmitting content | Request succeeded, no content to return | Client's stored representation remains valid per sent conditions |
| Response body | **None** for any status of a `HEAD` response | **None** | **None** |
| `Content-Length` | **May be present**, if equal to content length of corresponding `GET` | **Must not be sent** | **May be present**, only if equal to content length of corresponding `200` |
| Headers to watch | `Content-Type`, `Content-Length`, `ETag`, `Last-Modified` | New state metadata, `ETag`/`Cache-Control` if applicable | `ETag`, `Cache-Control`, `Date`, `Vary`, and cache update rules |
| Client action | Read metadata, **do not read body** | Confirm success, **do not parse JSON** | Update cache metadata and reuse stored copy per rules |

Never use a condition like `status == 200` to infer a body definitely exists: `HEAD` can return `200` without transmitting content. Nor should you use `Content-Length > 0` to infer a body must be read: that value has **special** meaning for `HEAD` and `304`.

## 3. HEAD: Retrieving Metadata Without Downloading the Representation

### 3.1. Semantics of the HEAD Method

`HEAD` mirrors `GET` in querying resource information, except the server **MUST NOT** send response content for a HEAD request. A successful HEAD typically returns the headers the server would send for a GET to the same URL and request conditions, excluding fields only determinable when actually generating content or governed by other rules.

Uses of HEAD include:

- Checking whether a resource exists and is accessible in the current context.
- Inspecting `Content-Type` before deciding whether to download a file.
- Reading `Content-Length` to estimate the size of the **corresponding GET representation**, if accurately provided by the server.
- Checking `ETag`/`Last-Modified` to decide whether a cached copy needs revalidation.
- Inspecting HTTP headers, redirects, or caching policies without transferring a body.

`HEAD` is **safe** and **idempotent** by HTTP definition. However, **never assume HEAD is always cheap**: the server may still have to query a database or compute metadata. Likewise, a `200` from HEAD does not guarantee a subsequent GET will return `200`, since data, permissions, headers, and network conditions can change.

### 3.2. GET and HEAD on the Same Resource

Suppose at the time of observation, the representation returned by GET `/hello` is exactly **11 ASCII bytes**: `Hello world`:

```http
GET /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11
ETag: "hello-v1"

Hello world
```

When sending the corresponding HEAD:

```http
HEAD /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11
ETag: "hello-v1"

```

The HEAD response **ends at the blank line**. There is no `Hello world` after it, even though `Content-Length: 11` appears. Here, `11` describes the length of the content the server would send in the corresponding GET, **not 11 bytes the client must keep reading in HEAD**.

If the server cannot determine the corresponding GET length, it may **omit `Content-Length`**; it must not send an inaccurate guess. Headers may also depend on content negotiation such as `Accept`, `Accept-Encoding`, language, authentication, or resource state.

### 3.3. HEAD Does Not Guarantee Status 200

HEAD can receive:

- `301`/`302`/`307`/`308` if the resource is redirected; inspect `Location` and method redirect rules.
- `404 Not Found` if the resource is not found in the request context.
- `401 Unauthorized` if valid authentication is needed; inspect `WWW-Authenticate`.
- `304 Not Modified` when a conditional HEAD confirms a cached copy matches.
- `500`/`503` when the server encounters an error.

**Regardless of status in any of these cases, a response to HEAD has no response content.** Even if an error endpoint would normally return an error body for GET, HEAD returns only the appropriate headers.

### 3.4. Do Not Use HEAD as a Guarantee for Future Operations

Suppose a client sends HEAD to check file existence before GET:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEAD /files/manual.pdf
    S-->>C: 200 OK + Content-Length (no body)
    Note over C,S: Resource may change between the two requests
    C->>S: GET /files/manual.pdf
    S-->>C: 404 Not Found (can happen)
```

HEAD does not lock state for the next request. When you need to guarantee a specific representation version, use appropriate preconditions with validators such as `ETag`, `If-Match`, or `If-None-Match` per operation and contract requirements.

## 4. 204 No Content: Success with No Body

### 4.1. When Is 204 Used?

`204 No Content` means the server successfully fulfilled the request and has no response content to send. It is well suited when the client already has the required UI/representation and only needs confirmation that the operation was applied.

Example settings-update API:

```http
PUT /v1/users/42/preferences HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 16

{"theme":"dark"}
```

The server confirms the update:

```http
HTTP/1.1 204 No Content
ETag: "preferences-v8"
Cache-Control: no-store

```

This is a **successful result**. The client can update UI state per contract without parsing JSON. `ETag` can supply a validator for the current post-update representation. The request had 16 bytes of JSON; that does **not** mean the response must have 16 bytes.

An API might alternatively return `200 OK` with the updated representation, or `202 Accepted` if it only **queued** the task for later processing. Choose the code based on **the actual outcome the endpoint commits to**.

### 4.2. Special Framing Rules for 204

For `204`:

1. **No response content/body may be sent.** The response terminates immediately after the header section.
2. **`Content-Length` must not be sent in a 204 response**, not even `Content-Length: 0`. This rule is stricter than merely having a zero value.
3. Do not use content framing like `Transfer-Encoding: chunked` for this response.
4. The server may still send valid headers such as `ETag` or `Cache-Control` when meaningful.

**Non-compliant** example:

```http
HTTP/1.1 204 No Content
Content-Length: 0

```

What makes this wrong is that **the `Content-Length` header is forbidden for 204**; it does not become valid merely because its value is 0. Likewise, a server sending JSON after `204` violates message semantics. Those extra bytes can corrupt the protocol reader and break the next response if the connection is reused.

### 4.3. 204 Does Not Automatically Mean Deleting a Resource

Many APIs return `204` after `DELETE`, but that is just one usage. A server can return `204` after `PUT` or `PATCH`, and a `DELETE` request can also return `200` with a result representation or `202` if deletion runs asynchronously.

Never infer "resource deleted" merely from seeing `204`. Read the **method, URL, and API contract**. Also, `204` does not automatically mean "uncacheable": caching policy still depends on the method and cache directives. For sensitive or rapidly changing data, configure `Cache-Control` appropriately.

### 4.4. 204 Differs from 200 with an Empty Body

`200 OK` can return 0 bytes of content. `204`, by contrast, **explicitly means there is no response content**. If an API specifies `200` with JSON for success, the client should validate format/contract rather than treating an invalid body as `204`. Conversely, on `204`, the client must never invoke a JSON parser on the response.

## 5. 304 Not Modified: Confirming Cache Without Resending Content

### 5.1. Conditional Request Mechanism

When a client caches a GET representation, the server can provide validators like `ETag` or `Last-Modified`. Next time, the client sends a conditional request to check whether its cached copy is still usable.

First request:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=0
ETag: "catalog-v5"
Vary: Accept
Connection: close

{"version":5,"items":[]}
```

The client stores the body and required metadata. When the stored copy needs revalidation, it sends:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "catalog-v5"

```

If the representation still satisfies the condition, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v5"
Cache-Control: private, max-age=120
Vary: Accept

```

**304 ends at the blank line closing the headers, with no JSON body.** The cache can reuse the stored body `{"version":5,"items":[]}` while updating metadata per HTTP caching rules. Receiving `304` is a representation validation outcome, not a redirect to a new URL.

If the version has changed, the server typically returns `200 OK` with the new content (in the context of a successful conditional GET). If the client lacks a suitable stored representation, `304` **cannot supply data on its own**; the client/cache may need to issue an unconditional GET or handle it per its policy.

```mermaid
sequenceDiagram
    participant C as Client / HTTP cache
    participant S as Server
    C->>S: GET /v1/catalog
    S-->>C: 200 OK + ETag + JSON
    Note over C: Store representation and metadata
    C->>S: GET /v1/catalog + If-None-Match
    alt Validator still matches
        S-->>C: 304 Not Modified + metadata, no body
        Note over C: Reuse cached body
    else Representation changed
        S-->>C: 200 OK + new representation
        Note over C: Update cached copy
    end
```

### 5.2. If-None-Match and If-Modified-Since

Two common mechanisms:

| Response validator | Client precondition for revalidation | Idea |
|---|---|---|
| `ETag: "catalog-v5"` | `If-None-Match: "catalog-v5"` | Compare entity tags to determine whether representation still matches |
| `Last-Modified: Sun, 29 Nov 2026 08:00:00 GMT` | `If-Modified-Since: Sun, 29 Nov 2026 08:00:00 GMT` | Validate against server-advertised modification time |

`ETag` is usually better when exact version differentiation is needed, including multiple updates close together. `Last-Modified` has limited timestamp precision and may miss sub-second or non-timestamp changes. If a request sends both `If-None-Match` and `If-Modified-Since`, the server applies HTTP precondition precedence rules, evaluating `If-None-Match` first.

`304` occurs in **conditional GET/HEAD** contexts when the condition validates a stored copy; similar preconditions on update methods lead to different codes, such as `412 Precondition Failed`. Never arbitrarily use `304` to signify "record not found in database."

### 5.3. 304 Has Headers but No Body

`304` must carry key metadata for caching to function properly. Fields that may appear include `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location`, and `Vary`, matching the corresponding GET response rules. Servers should avoid unnecessary representation metadata beyond fields supporting cache updates.

**Content-Length is a notable exception:** a server **is permitted** to send `Content-Length` in a `304` response **only if the value equals the content length the server would send in the corresponding `200` response for the same request**. Even when present, `304` still **has no response content**.

Illustrative example:

```http
HTTP/1.1 304 Not Modified
ETag: "hello-v1"
Content-Length: 11

```

The value `11` here is only valid if the corresponding `200` response would actually have **11 bytes of content**. The client must not read 11 bytes after the `304` headers. When the corresponding length cannot be determined, the server should omit this field.

### 5.4. Vary and Content Negotiation

A single URL can return JSON or HTML, gzip or uncompressed, Vietnamese or English depending on request headers. If the server uses `Vary: Accept` or `Vary: Accept-Encoding`, caches must select the matching representation/variant before revalidating.

Never use the ETag of an uncompressed JSON variant to conclude the corresponding HTML or compressed variant is unchanged. Evaluate the cache key, `Vary`, and the validator of the exact representation. Since `304` has no body, it cannot fix a wrong `Content-Type` or mismatched variant selection either.

## 6. Subtle Differences That Commonly Cause Bugs

### 6.1. Content-Length Does Not Always Mean "Read That Many Bytes"

| Situation | `Content-Length` header | Correct client behavior |
|---|---|---|
| `GET 200 OK`, 11-byte representation | Typically `11` if used by server without conflicting framing | Read full body per framing |
| `HEAD 200 OK` for same resource | May be `11` | **Do not** read body |
| `204 No Content` | **Must not be sent** | End response right after headers |
| `304 Not Modified` | May be `11` if matching hypothetical `200` content | **Do not** read body; use cache |

If a client writes its own HTTP/1.1 parser and reads bytes after `HEAD 200 Content-Length: 11`, it can **mistake the start of the next response** for the HEAD body. This is a dangerous framing bug. A parser must check the **corresponding request method** and **response status** before applying content-length rules.

In HTTP/2 and HTTP/3, body boundaries and response completion are represented via streams/frames rather than HTTP/1.1 text lines. However, the semantics that **HEAD, 204, and 304 carry no response content** remain unchanged.

### 6.2. Empty Body vs. Network Error

These situations are not equivalent:

1. Received valid `204`, headers ended, no body: response is **complete and valid**.
2. Received valid `304`, but client has no cache entry: protocol-valid response, yet client **lacks a representation to use**.
3. Sent HEAD, received status and headers: having no content is **correct** behavior; stop waiting for bytes.
4. Sent GET, received `200` with `Content-Length: 5000`, then received 2000 bytes before connection dropped: response is **incomplete**.
5. DNS/TLS/timeout before receiving an HTTP response: client has **no status code** to process.

Especially for side-effecting requests like PUT or DELETE, a network error leaves the client **unsure whether the server executed the operation**. Never synthesize `204` or assume failure without a response; when retrying, consider idempotency and the API contract.

### 6.3. Distinguishing 204 from 304

`204` belongs to `2xx`, meaning **request succeeded with no content**; it does not require a prior cached copy on the client. `304` belongs to `3xx`, meaning **the stored representation still matches the precondition**; to obtain data, the client needs the cached representation. `304` does not mean "write operation finished with no data"; `204` does not mean "reuse the old GET response."

### 6.4. HEAD and 304 Can Occur Together

Suppose a client holds a validator and only wants to check metadata:

```http
HEAD /hello HTTP/1.1
Host: api.example.test
If-None-Match: "hello-v1"

HTTP/1.1 304 Not Modified
ETag: "hello-v1"

```

Here, **both the HEAD method and status 304** dictate having no body. The client must not interpret this as two responses or expect the server to send content because the status changed.

## 7. Observing Responses in Practice with curl

The examples use the hypothetical endpoint `api.example.test`. Substitute a test service you control; these commands illustrate syntax and do not imply live URLs exist.

```bash
# True HEAD: inspect metadata without downloading body.
curl --http1.1 -I https://api.example.test/hello

# GET to compare status, headers, and content.
curl --http1.1 -i https://api.example.test/hello

# Example update; observe 204 if endpoint implements this contract.
curl --http1.1 -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"theme":"dark"}' \
  https://api.example.test/v1/users/42/preferences

# Conditional GET: returns 304 only if validator still matches.
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "catalog-v5"' \
  https://api.example.test/v1/catalog

# View full HTTP/1.1 exchange and connection headers.
curl --http1.1 -v https://api.example.test/hello
```

Tips when using curl:

- `-I`/`--head` **sends a HEAD request**. Use `-i` on GET to view headers **and** body; they are not interchangeable.
- Do not use `-X HEAD` by default to simulate HEAD unless you understand curl's body-handling options; `-I` expresses the intent cleanly.
- `-i` prints header blocks; if a request traverses a proxy, sees `1xx`, or follows redirects, multiple statuses from **different stages/requests** may appear.
- `If-None-Match` **does not force** the server to always return `304`; if the validator mismatches or the condition does not apply, the server may send another response.
- `-v` can expose tokens/cookies; do not share logs containing sensitive information.

## 8. Handling in Java and JavaScript

### 8.1. Java 11+: Check Method and Status Before Parsing Body

Example using `java.net.http.HttpClient` to read HEAD metadata and a conditional GET. The high-level API already handles framing; application code must still distinguish when body data is meaningful.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class NoContentResponses {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI uri = URI.create("https://api.example.test/hello");

        HttpRequest headRequest = HttpRequest.newBuilder(uri)
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();
        HttpResponse<byte[]> headResponse =
                client.send(headRequest, HttpResponse.BodyHandlers.ofByteArray());

        inspect("HEAD", headResponse);

        HttpRequest conditionalGet = HttpRequest.newBuilder(uri)
                .header("If-None-Match", "\"hello-v1\"")
                .GET()
                .build();
        HttpResponse<byte[]> getResponse =
                client.send(conditionalGet, HttpResponse.BodyHandlers.ofByteArray());

        inspect("GET", getResponse);
    }

    private static void inspect(String method, HttpResponse<byte[]> response) {
        int status = response.statusCode();
        System.out.println(method + " -> HTTP " + status);
        System.out.println("Content-Length header: " + response.headers()
                .firstValue("Content-Length").orElse("(none)"));

        if ("HEAD".equals(method) || status == 204 || status == 304) {
            System.out.println("No response content to parse.");
            if (status == 304) {
                System.out.println("A matching cached representation is required.");
            }
            return;
        }

        if (status >= 200 && status < 300) {
            System.out.println("Received " + response.body().length + " bytes.");
            // Validate Content-Type/schema before reading business data.
        } else {
            System.out.println("Handle HTTP status and error body per API contract.");
        }
    }
}
```

`BodyHandlers.ofByteArray()` buffers content in memory and is only suitable for examples/small resources. For large files, use streaming or a file-writing handler; in real workloads, enforce resource limits, timeouts, and I/O exception handling. This example does not configure an HTTP cache; receiving `304` does not conjure a cached entry in your app if you did not store one. Its purpose is to demonstrate **not reading a body for HEAD/204/304**, not implementing a complete cache.

### 8.2. JavaScript fetch: Avoid Parsing JSON on Bodyless Responses

```javascript
async function inspectResource(url) {
  const head = await fetch(url, { method: "HEAD" });
  console.log("HEAD status:", head.status);
  console.log("GET size estimate:", head.headers.get("content-length"));
  // Do not call head.json(): HEAD has no response content.

  const response = await fetch(url);
  if (response.status === 204) {
    return { kind: "success-no-content" };
  }
  if (response.status === 304) {
    // Only applies if the application owns and manages a corresponding cache.
    return { kind: "not-modified" };
  }
  if (!response.ok) {
    return { kind: "http-error", status: response.status };
  }

  const type = response.headers.get("content-type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) {
    return { kind: "unexpected-content-type", contentType: type };
  }
  return { kind: "data", value: await response.json() };
}
```

Note: in browsers, **the HTTP cache may handle `304` internally** and hand the stored representation to JavaScript, so `fetch` often hides `304` unlike curl inspecting raw network exchanges. The function above merely illustrates the branch if the status is observed; it does not implement a cache. Likewise, `response.ok` only indicates a `2xx` status; a `200` to `HEAD` has `ok=true` while still having **no body**.

For JSON APIs under contract, production code must also handle `Content-Type` parameters/variants, validate schemas, and handle `205`, network errors, or malformed responses. Never call `response.json()` solely because `response.ok` is true.

## 9. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| Always parsing JSON after `2xx` | `204` or `HEAD 200` throws body-read errors | Check method/status before parsing |
| Reading `Content-Length` on HEAD as bytes being downloaded | Unnecessary wait; socket parser may consume next message | Treat length as **metadata of the corresponding GET** |
| Sending `Content-Length: 0` in `204` | Violates `204` constraint | Omit `Content-Length` completely |
| Waiting for a body after `304` | Timeout or reading wrong bytes | Reuse cached representation, update metadata |
| Treating `304` as a redirect expecting `Location` | Cache goes unused | Handle `304` as conditional validation |
| Treating empty-body `200` as `204` | Loses contract and status semantics | Distinguish actual status codes |
| Ignoring `Vary` when caching | Serves wrong language/format or data | Select matching variant and validator |
| Conflating timeout with `204` | Reports success when no response arrived | Separate network exceptions from HTTP statuses |

When debugging across proxy/CDN layers, record **method, URL, HTTP version, status, headers, cache state, and how the response ended**. A client may speak HTTP/2 to a proxy while the proxy speaks HTTP/1.1 to the origin; statuses retain the same semantics despite differing encoding/framing.

## 10. Response-Reading Exercises

Examine each case and answer: is there a body, how should `Content-Length` be interpreted, and what should the client do?

**A — Metadata query:**

```http
HEAD /files/report.pdf HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 8192

```

**B — Successful update:**

```http
HTTP/1.1 204 No Content
ETag: "profile-v4"

```

**C — Cache validation:**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v5"
Cache-Control: max-age=120

```

**D — Real content truncated by network:**

```text
Request: GET /files/report.pdf
Status: 200 OK
Content-Length: 8192
Received 4000 bytes, then connection dropped.
```

**E — Invalid header:**

```http
HTTP/1.1 204 No Content
Content-Length: 0

```

**Explanations:**

1. **A:** No body due to `HEAD` method. `8192` may represent the content length of the corresponding GET; the client does not wait for 8192 bytes.
2. **B:** Status `204` indicates request success with no content to parse. `ETag` is useful metadata for the current version.
3. **C:** Status `304` has no body. If a matching cached copy exists, the client reuses the stored body per caching rules and updates metadata; otherwise, it must handle the missing representation.
4. **D:** This is a **truncated body**, not a semantically bodyless response. Status `200` arrived, yet the response is incomplete.
5. **E:** `Content-Length` is prohibited on `204`, even with value 0; the server must omit this header.

## 11. Implementation Checklist

1. **Check the request method first.** If `HEAD`, the response has no content, even though status and headers may resemble the corresponding GET.
2. **Read the actual status.** `204` reports success without a body; `304` reports that the stored representation remains usable per preconditions.
3. **Do not let Content-Length override bodyless rules.** For `HEAD` and `304`, length may describe the hypothetical GET representation; for `204`, the header is prohibited.
4. **Read headers for their intended purpose.** `ETag`, `Last-Modified`, `Cache-Control`, `Vary`, and `Content-Type` still matter when there is no body.
5. **Distinguish an empty body from a truncated body.** If a GET response promises content but fails to deliver it completely, handle it as a transport error.
6. **Follow the API contract.** `204` has no JSON; `200` with JSON `null` or `{}` is real data requiring different handling.
7. **Apply caching carefully.** `304` is only useful when a matching representation exists to reuse; verify validators and `Vary`.
8. **Check the protocol version.** HTTP/1.1 uses status lines and specific framing rules; HTTP/2/3 use `:status` and frames, without changing HEAD/204/304 semantics.

**Core principle:** `HEAD` returns **metadata without a representation**, `204` reports **an operation succeeded with no content**, and `304` directs **reusing a cached representation** under validated preconditions. Distinguishing them via **method + status + headers + cache context** ensures clients read HTTP responses accurately without mistaking "no body" for an error or data loss.
