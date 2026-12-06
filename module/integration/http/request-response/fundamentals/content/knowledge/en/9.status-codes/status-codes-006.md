# 301, 302, 303, 307, and 308: Redirect Types to Distinguish

In the HTTP request–response journey, a server sometimes does not immediately return content at the URL the client requested, and instead points the client to **another URI**. This mechanism is called an **HTTP redirect**. The five status codes **`301 Moved Permanently`**, **`302 Found`**, **`303 See Other`**, **`307 Temporary Redirect`**, and **`308 Permanent Redirect`** all commonly appear with the `Location` header, yet they **differ in permanence and how the HTTP method/body is handled when the client continues the request**.

Misunderstanding these codes can cause a `POST` form to unexpectedly turn into a `GET`, an upload body to be dropped, a client to repeat a creation operation, or caches to remember a moved URL for too long. To analyze them properly, inspect the **URL, method, status code, request headers, response headers, body, HTTP version, caching, and connection**.

> **Important rule:** Having `Location` does not mean all redirects are equivalent. Determine whether it is **permanent or temporary**, whether the **client may change the method to `GET` or must preserve it**, and whether the **original request carries a body or side effects**.

## 1. How Does a Redirect Work?

A typical redirect involves **at least two separate HTTP request/response exchanges**:

1. The client sends a request to the original URL.
2. The server returns a `3xx` code and usually includes `Location` pointing to the target URI.
3. The client decides whether to follow the redirect automatically. If it follows, it issues a **new request** to the target URI with the method and body dictated by the redirect code's semantics and client policy.
4. The destination server returns the final response, such as `200 OK`, `201 Created`, or an error code.

Example moving an old documentation page to a new URL:

```http
GET /docs/v1/introduction HTTP/1.1
Host: learn.example.test

```

```http
HTTP/1.1 301 Moved Permanently
Location: /docs/introduction
Content-Length: 0

```

Then the client **may** automatically send:

```http
GET /docs/introduction HTTP/1.1
Host: learn.example.test

```

And receive:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html lang="en"><body>New documentation</body></html>
```

The `301` and `200` responses belong to **two separate exchanges**. The server on the first request does not silently "rewrite the URL on the wire" into the new URL; the **client** is the party that decides to issue the next request, unless an HTTP client/library performs that automatically on the application's behalf.

### Reading `Location` Correctly

`Location` is a **response header** containing the URI reference of the target indicated by the server. The target URI can be:

- An origin-relative path, e.g., `Location: /docs/introduction`.
- A path relative to the current path, e.g., `Location: ../new-guide`.
- An absolute URI, e.g., `Location: https://docs.example.test/guide`.

The client resolves relative URIs against the original request's target URI per URI resolution rules. `Location` is an **instruction**, not a guarantee that the target exists, is safe, or will return `200`; the target server may still return further redirects or another code.

`Location` also appears with **`201 Created`**, where it identifies the created resource and **does not carry `3xx` auto-redirect semantics**. Therefore, never decide something is a redirect based solely on the presence of this header.

## 2. Comparison Table of the Five Key Codes

| Code | Redirection | Rule on Method When Automatically Following | Request Body | Typical Scenario |
|---|---|---|---|---|
| **`301 Moved Permanently`** | **Permanent** | For `POST`, a user agent **may** change it to `GET` for historical compatibility | If `POST` changes to `GET`, the body is not resent | Permanent move of a page/resource address |
| **`302 Found`** | **Temporary** | For `POST`, a user agent **may** change it to `GET` | If changed to `GET`, the body is not resent | Temporarily directing users to another URL |
| **`303 See Other`** | To another resource to **view the result** | Normally makes a retrieval request using **`GET`**; if original was `HEAD`, continues with `HEAD` | Does not replay the original `POST` body as `GET` | **Post/Redirect/Get** pattern |
| **`307 Temporary Redirect`** | **Temporary** | **Must not change the method** when automatically redirecting | Must preserve request content when replaying | Temporarily moving a `POST`/`PUT` endpoint to another URL |
| **`308 Permanent Redirect`** | **Permanent** | **Must not change the method** when automatically redirecting | Must preserve request content when replaying | Permanently moving an API endpoint while preserving method semantics |

**"Must not change the method"** constrains a user agent **if it decides to follow the redirect automatically**; it does not force every client to follow redirects. An application may stop, raise an error, or prompt the user under its own safety policy.

A simple mnemonic:

- **`301` and `308`**: the new home is **permanent**, while `308` guarantees **preserving method/body**.
- **`302` and `307`**: the new location is **temporary**, while `307` guarantees **preserving method/body**.
- **`303`**: view the **result via a retrieval request**, typically `GET` after a `POST` completes.

## 3. `301 Moved Permanently`: Address Permanently Relocated

`301` indicates that the resource has a **permanent** new URI. The server typically sends `Location`, and clients supporting redirects may use the new URI for future accesses. However, for `POST`, due to historical browser behavior, user agents **are permitted** to change `POST` to `GET` when automatically following `301`. Do not use `301` for an API where preserving a `POST` body is mandatory.

### Example: Changing a Documentation URL

```http
GET /manuals/http-old HTTP/1.1
Host: docs.example.test

```

```http
HTTP/1.1 301 Moved Permanently
Location: /manuals/http
Cache-Control: public, max-age=86400
Content-Length: 0

```

When following the redirect, the client can proceed with `GET /manuals/http`. `Cache-Control: public, max-age=86400` in this example allows caches to use the specified freshness lifetime if other caching conditions hold. Because this is a permanent redirect, ensure the new URL is **truly stable** before deploying.

### Caution with `POST`

Suppose a client sends `POST /api/orders` and gets `301` pointing to `/api/v2/orders`. Some user agents may send `GET /api/v2/orders`, **without the order-creation JSON body**. If the target requires `POST`, this chain breaks semantically. When you need to **preserve `POST`** for a long-term endpoint migration, `308` is explicitly designed for that.

## 4. `302 Found`: Temporary URL, No Guarantee of Preserving `POST`

`302` states that the resource can be found **temporarily** at another URI. The server does not intend to establish the new URI as the permanent location for future requests. `302` is suitable when routing a retrieval request through a temporary target and a method change would not cause issues.

```http
GET /promotions/today HTTP/1.1
Host: shop.example.test

```

```http
HTTP/1.1 302 Found
Location: /promotions/weekend
Cache-Control: no-store
Content-Length: 0

```

In this example, the client follows with `GET` to `/promotions/weekend`, and the original URL may be reused later. `Cache-Control: no-store` is just a choice of this illustrative app, not a mandatory header for `302`.

### Why Does `302` Easily Cause Confusion on Form Submissions?

Historically, many browsers convert `POST` to `GET` upon receiving `302`. HTTP permits user agents to do this for compatibility; **you cannot treat `302` as a promise to preserve the body**. Two cases:

```text
POST /checkout + JSON body
    ↓ 302 Found, Location: /checkout-next
Client A: GET /checkout-next          (allowed for POST)
Client B: POST /checkout-next + body  (may also happen)
```

If you intentionally want to turn a `POST` command into a `GET` request to fetch a result page, **`303` expresses that intent more clearly**. If you want to replay the exact request to a temporary target, use **`307`**.

## 5. `303 See Other`: View the Result at Another Resource

`303` indicates that the client can find **another useful resource to view the response to the action just performed**. After `POST`, the client normally sends **`GET`** to the URI in `Location`; if the original request was `HEAD`, it continues using `HEAD`. This is the standard code used in the **Post/Redirect/Get (PRG)** pattern.

### Example: Submitting a Form and Opening a Confirmation Page

The client submits a form:

```http
POST /orders HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded

productId=42&quantity=1
```

The server creates the order and returns:

```http
HTTP/1.1 303 See Other
Location: /orders/481/confirmation
Content-Length: 0

```

The browser follows with a **new retrieval request**:

```http
GET /orders/481/confirmation HTTP/1.1
Host: shop.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html><body>Order 481 has been created</body></html>
```

The confirmation page is loaded via `GET`, so when a user **refreshes the result page**, it normally reloads `GET` instead of automatically resubmitting the earlier `POST` body. PRG is useful for order forms, booking forms, feedback submissions, etc.

> **Important limitation:** PRG helps reduce duplicate form submissions when **refreshing the result page**; it **does not automatically prevent duplicates** if the user submits the form twice or if an earlier `POST` already finished before the client lost the response. For operations with side effects, APIs still need idempotency or business-level deduplication.

### `303` and `201 Created` Differ

- **`201 Created`** confirms that a resource **has been created**; `Location` (if present) points to the new resource. The client is not forced to make a new request to read the outcome.
- **`303 See Other`** directs the client to **fetch another resource** to see the outcome; by itself it is not a standard statement that a resource was created.

For machine-facing JSON APIs, `201` with a body and `Location` usually gives the client the result immediately. For HTML form interfaces, `303` usually fits the PRG flow. The choice depends on the desired client behavior.

## 6. `307 Temporary Redirect`: Temporary, Must Preserve Method and Body

`307` is used when the server wants a **temporary** redirect and requires the user agent **not to change the HTTP method** when automatically following it. With `POST` or `PUT`, the client must resend the **same method and request payload** to the target URI if it decides to follow the redirect.

### Example: Temporarily Moving an Upload Endpoint

The client sends:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/json

{"filename":"notes.txt","content":"hello"}
```

The server temporarily directs to another handler:

```http
HTTP/1.1 307 Temporary Redirect
Location: /api/uploads/temporary-node
Content-Length: 0

```

A client automatically following `307` must keep the method and body intact:

```http
POST /api/uploads/temporary-node HTTP/1.1
Host: files.example.test
Content-Type: application/json

{"filename":"notes.txt","content":"hello"}
```

The target server can return:

```http
HTTP/1.1 201 Created
Location: /api/uploads/950
Content-Type: application/json

{"id":950}
```

`307` does not mean the upload **has succeeded**; the real outcome lies in the final response. `307` itself also does not require the server to stay on the same hostname; this example uses the same origin to keep authentication policies clear.

### What If the Request Body Cannot Be Replayed?

Some HTTP clients send the body as a **single-read stream**. Even though `307` mandates preserving the method when automatically following, the client may **be unable to replay the body**. In that case, the library may refuse the redirect, throw an error, or ask the application to re-provide the stream. Do not read `307` as a guarantee that every library can replay a large upload.

For financial or write operations, **replaying `POST`** can still cause side effects. Servers should handle the original and target URLs so duplicates are not unintentionally created; clients need idempotency and retry policies, especially if connectivity drops between turns.

## 7. `308 Permanent Redirect`: Permanent and Preserves Method

`308` expresses a **permanent redirect** while still requiring user agents to **preserve the method** when automatically following. It is useful when changing the URL of an API that uses `POST`, `PUT`, or `DELETE` where applications must preserve request semantics.

### Example: Migrating a Settings Update URL

```http
PUT /api/v1/accounts/7/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "settings-v4"

{"locale":"vi","emails":false}
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/accounts/7/settings
Content-Length: 0

```

If the client follows the redirect, the request to the target must remain `PUT` with the original body, not turn into `GET`:

```http
PUT /api/v2/accounts/7/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "settings-v4"

{"locale":"vi","emails":false}
```

The target server can return `204 No Content` if the update succeeds and needs no body. Retaining request headers like `If-Match` is also subject to security rules when crossing origins; this illustration uses the **same origin**.

### Risks of Permanent Redirects

`301` and `308` can be **cached heuristically** under HTTP when caching conditions permit. Some clients also remember the new location under their own policies. Consequently, reverting a URL after publishing a permanent redirect can be difficult to control. Only use `308` if the target URI is truly stable, and consider whether legacy clients support or automatically follow it.

Do not choose `308` just because it sounds "stronger than `307`." It makes a different statement about the **duration of the redirect**, with consequences for caching and how clients remember the new address.

## 8. Same `POST`, What Do the Five Codes Lead To?

Suppose a client sends:

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"book-12","quantity":1}
```

The server returns `Location: /api/v2/orders`. When a user agent decides to follow, evaluate the behavior as follows:

| Returned Code | Client Behavior When Following Redirect | Original `POST` Body | Suitable to **Migrate an Order-Creation Endpoint** While Keeping the Request? |
|---|---|---|---|
| `301` | May turn `POST` into `GET` | May be dropped | **Unsafe to assume** |
| `302` | May turn `POST` into `GET` | May be dropped | **Unsafe to assume** |
| `303` | Issues a retrieval request, usually `GET` | Does not carry `POST` body into `GET` | **No**, meant for viewing a result |
| `307` | Must keep `POST` | Replayed when auto-following | **Yes**, if the move is **temporary** |
| `308` | Must keep `POST` | Replayed when auto-following | **Yes**, if the move is **permanent** |

```mermaid
flowchart TD
    A["POST /api/v1/orders + JSON body"] --> B{"Which code did the server return?"}
    B -->|"301 / 302"| C["Client may switch to GET"]
    B -->|"303"| D["Client fetches result resource via GET"]
    B -->|"307"| E["Temporary: keep POST + body"]
    B -->|"308"| F["Permanent: keep POST + body"]
    C --> G["Response from target URL"]
    D --> G
    E --> G
    F --> G
```

This diagram assumes the client **decides to follow the redirect** and uses the typical method for `303`. It does not depict every custom policy of browsers, libraries, or proxies.

### What Must Not Be Inferred from a Redirect?

- **Do not assume the request at the target URL will succeed.** The target can return `401`, `404`, `405`, `409`, `500`, or another redirect.
- **Do not assume the initial request already executed business logic.** For write endpoints, clarify what the old server processed before telling the client to replay.
- **Do not assume a `POST` whose response was lost can be safely retried.** Both redirects and retries can generate extra requests; side-effecting operations should have deduplication controls.

## 9. Redirects, Caching, and URL State

Two factors must be read independently: **redirect intent** and **cache storage permission**.

| Code | Redirect Intent | Typical Cacheability |
|---|---|---|
| `301` | Permanent | Cacheable via heuristic freshness when conditions allow; `Cache-Control`/`Expires` may adjust |
| `302` | Temporary | Not heuristically fresh by default; cacheable when explicit freshness policy allows |
| `303` | View another resource | Cacheable when explicit freshness information permits |
| `307` | Temporary, preserve method | Not heuristically fresh by default; cacheable when explicit freshness information permits |
| `308` | Permanent, preserve method | Cacheable via heuristic freshness when conditions allow |

**Not every permanent redirect stays cached forever**, and not every temporary redirect is never stored. Request method, cache directives, authentication, shared/private cache policies, and how applications use redirects all affect actual behavior.

### Example: Temporary Move, Avoiding Caching the Redirect

```http
HTTP/1.1 307 Temporary Redirect
Location: /api/processing-node-b
Cache-Control: no-store
Content-Length: 0

```

`Cache-Control: no-store` instructs caches not to store the response; useful when targets change frequently. Conversely, for planned permanent moves, servers can publish explicit freshness lifetimes to control update propagation delay.

### Is `304 Not Modified` Like These Redirect Codes?

No. `304` also belongs to class **3xx**, yet it is used in **cache revalidation** for conditional requests: the client can reuse a stored representation, **with no `Location` pointing to another URL** like the redirects discussed here. When analyzing a `3xx` response, check the **specific code** instead of concluding "3xx = change URL."

## 10. Safety When Following `Location`

A client following redirects can be directed from **origin A to origin B**. This affects authentication, cookies, data protection, and the risk of sending requests to unintended destinations.

### Authentication and Cookies Across Origins

Do not assume `Authorization` or all custom headers will be forwarded verbatim across cross-origin redirects. **HTTP clients and browsers enforce their own credential protection policies**; for instance, browsers restrict sending credentials when switching origins. Cookies are sent according to domain/path scope, `Secure`, `SameSite`, browser policies, and request context.

Especially with `307` and `308`, if the target URI is a different origin, preserving **method/body** could send sensitive payload data to the new host. Applications must therefore validate permitted targets instead of trusting every external `Location` blindly.

### Risks to Mitigate

1. **Open redirect on the server:** Never accept an arbitrary `next` parameter and return `Location` to an unvalidated URI; validate origin, scheme, and path per application policy.
2. **SSRF in server-side HTTP clients:** A client automatically following redirects could be steered toward internal addresses, loopback, or metadata services. Apply destination allow/deny checks on **every redirect hop**, not just the initial URL.
3. **Data exposure when replaying bodies:** With `307`/`308`, check before allowing retransmission of bodies containing tokens, personal data, or side-effecting operations.
4. **Redirect loops:** URL A → B → A, or overly long chains. Enforce a maximum redirect hop limit.
5. **Downgrading from HTTPS to HTTP:** Restrict downgrades to unencrypted connections, especially when carrying credentials or sensitive data.

These controls are **client/server implementation policies**; a `3xx` status code alone does not prove the target URI is safe.

## 11. Tracing Redirects with `curl`

The `example.test` URLs below are illustrative only; replace them with real endpoints. By default, `curl` usually **does not follow redirects automatically** unless `-L`/`--location` is enabled.

```bash
# Inspect only the initial redirect response.
curl -i https://docs.example.test/manuals/http-old

# Follow redirects, capped at 5 hops, printing full request/response details.
curl -v -L --max-redirs 5 \
  https://docs.example.test/manuals/http-old

# Test POST and observe the method at each step (use a test endpoint only).
curl -v -L --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data '{"sku":"book-12","quantity":1}' \
  https://api.example.test/api/v1/orders

# Inspect headers of the final response.
curl -sS -L -D - -o /dev/null \
  https://docs.example.test/manuals/http-old
```

**Note:** `curl -I` sends **`HEAD`**, not `GET`; if you want to check whether `POST` gets switched to `GET`, **do not use `-I`**. Similarly, when testing `POST` redirects with `curl`, avoid forcing `-X POST` just to "preserve the method": forcing the method can make the test misrepresent normal automatic client behavior. `curl` has specific flags for changing `POST` redirect handling; enable them only when you understand the exact policy you are testing.

For requests carrying bodies or credentials, use safe test endpoints and observe **every post-redirect request**, including target URL, method, body, and final response. `curl -v` prints full header details; some values may be sensitive, so avoid pasting raw logs into public places.

## 12. Handling Redirects in JavaScript and Java

### Browsers with `fetch()`

`fetch()` defaults to `redirect: 'follow'`, so application code often sees only the **final response**:

```js
const response = await fetch('/docs/v1/introduction');

console.log(response.status);     // E.g.: 200 after following 301.
console.log(response.url);        // Final URL.
console.log(response.redirected); // true if any redirect occurred.
```

**Do not rely on `response.status === 301` to detect a redirect when the client auto-follows**, because by the time the promise resolves, only the target's `200` may remain. In browser Fetch, `redirect: 'manual'` does not guarantee scripts can read `3xx` status and `Location`; browsers may return an **opaque redirect filtered response** (e.g., `type: "opaqueredirect"`) without exposing redirect details to JavaScript.

If you want to prevent automatic redirects in the browser:

```js
const response = await fetch('/api/report', {
  redirect: 'error'
});

// When a redirect occurs, fetch can reject instead of sending a follow-up request.
console.log(response.status);
```

This behavior fits when an application **does not want to follow redirects**. For APIs that need to inspect the target before navigating, redesign the server/client contract or use an HTTP client environment capable of **receiving the `3xx` response, inspecting the URI, and then issuing the next request**; do not treat `response.redirected` as a security boundary, because by the time you read it, the redirect has already happened.

### Java `HttpClient`: Inspecting Redirects Before Deciding to Follow

In Java 11+, you can configure `HttpClient` **not to follow redirects automatically** so the application sees `301`/`302`/`303`/`307`/`308` and inspects `Location`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class RedirectInspection {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.test/manuals/http-old"))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        String location = response.headers()
            .firstValue("Location")
            .orElse("");

        System.out.println("HTTP status: " + status);
        System.out.println("Location: " + location);

        if (status >= 300 && status < 400 && !location.isEmpty()) {
            URI target = request.uri().resolve(location);
            System.out.println("Resolved URI: " + target);
            // Only construct a new request after checking scheme/host and security policies.
        }
    }
}
```

This sample **only inspects**, intentionally omitting the follow-up request: if you handle redirects manually, add hop limits, target URI validation, credential-forwarding policies, and method/body preservation or conversion per the **exact status code**. Java `HttpClient` also offers policies like `Redirect.NORMAL` and `Redirect.ALWAYS`; configuration varies across libraries and must be verified on your actual client, especially for uploads or `POST`.

### A Single Final Response Does Not Tell the Whole Story

At the application layer, a program might only log `HTTP 200` after redirects, whereas a reverse proxy or browser Network tab records the chain `301 → 302 → 200`. When investigating latency or authentication failures, inspect the **entire redirect chain**, not just the final status.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`301`, `302`, `303`, `307`, and `308` all redirect identically." | They differ in **permanence/temporariness** and **method/body handling when followed**. |
| "`301` or `302` always preserves `POST`." | User agents **may convert `POST` to `GET`**. |
| "`303` is simply another name for `302`." | `303` intentionally points to a **retrieval request for the result**, typically `GET`. |
| "`307` and `308` mean the server finished processing the task." | They only direct the client to send a **new request**, not a final outcome. |
| "`307`/`308` force every client to follow the redirect." | Clients can choose not to follow; if they auto-follow, they **must not change the method**. |
| "`301` and `308` can be used for any temporary redirect." | They indicate **permanence** and affect caching and how clients remember URLs. |
| "Whenever `Location` is present, browsers always redirect." | Clients may decline to follow due to configuration, security, malformed URI, or implementation policy. |
| "`Location` in `201` works just like `Location` in `303`." | `201` identifies the **newly created resource**; `303` identifies **where to view the result**. |
| "Once `POST` redirects, duplicate orders cannot happen." | Lost responses/retries still require **idempotency** per business logic. |
| "Every `3xx` response asks the client to go to a new URL." | `304 Not Modified` is **cache validation**, not a URL change. |
| "Passing `-L` in curl always keeps the original body intact." | Depends on the redirect code and how the client handles `POST`; inspect actual logs. |

## 14. Practice Scenarios

**Scenario 1 — Moving a documentation path.** Page `GET /guide-v1` has permanently moved to `/guide`, and the server wants clients to record the new URL. Which code should be used?

**Answer:** `301 Moved Permanently` usually fits page retrieval requests. If preserving methods across multiple request types is required, consider `308`.

**Scenario 2 — Moving a `POST` API for 24 hours.** The order-creation endpoint temporarily moves to another path and clients **must continue sending `POST` with the body**. Choose `302` or `307`?

**Answer:** `307 Temporary Redirect`. `302` allows user agents to change `POST` to `GET`, failing the method-preservation requirement.

**Scenario 3 — Permanently renaming a `PUT` endpoint.** The profile-update URL changes permanently; method and body must remain untouched. Choose `301` or `308`?

**Answer:** `308 Permanent Redirect` is more appropriate because it signals a permanent redirect **and preserves the method** when auto-followed.

**Scenario 4 — Handling an HTML form.** A user submits `POST /checkout`, the server records the order, and wants to open a confirmation page so refreshing does not resubmit the form. Choose `303` or `307`?

**Answer:** `303 See Other` with `Location` pointing to the confirmation page; the client uses `GET` to view the result. `307` would try to keep `POST`, contradicting PRG.

**Scenario 5 — Temporarily redirecting a landing page.** A landing page temporarily redirects to `/promo` via `302`. Should `/promo` be treated as permanent and used to rewrite every link across the app?

**Answer:** Not based on `302` alone. It conveys **temporary** status, so the original URL may continue to be used later.

**Scenario 6 — Seeing a final `200` with `fetch`.** Network logs show `301 → 200`, yet `response.status` prints `200`. Is this a contradiction?

**Answer:** No. `fetch` automatically followed the redirect so the app sees the final response. Use Network tab or traces to inspect each step.

**Scenario 7 — Redirecting to an unfamiliar host.** The server returns `307` with `Location` pointing to a host outside the allowlist while the body holds payment info. What should the client do?

**Answer:** Do not automatically replay the body to that host. Enforce destination and data-sharing checks before issuing a new request.

**Scenario 8 — `POST` with a single-read body stream.** The server returns `308`. Can every client necessarily replay the stream?

**Answer:** No. `308` requires **not changing the method when auto-following**, yet a client may be unable to replay the body and may have to abort/error or ask the caller to re-supply data.

## 15. Checklist for Reading and Designing Redirects

When encountering one of the five codes, go in order:

1. **Inspect the original request:** Which URL, which method, is there a body, are there write side effects or credentials?
2. **Identify the exact code:** `301`/`308` permanent; `302`/`307` temporary; `303` to view the result via retrieval.
3. **Read `Location`:** Resolve relative URIs, verify scheme/host/origin, guard against loops and untrusted targets.
4. **Choose method/body when following:** `307`/`308` preserve; `301`/`302` may switch `POST` to `GET`; `303` points to retrieval.
5. **Consider caching:** Check `Cache-Control`, `Expires`, and redirect storage rules, especially for permanent redirects.
6. **Inspect the final response:** A redirect is an interim step; the final request's outcome shows whether retrieval or operation succeeded.
7. **Handle network failures and retries:** When no response arrives, do not assume the request went unprocessed; consider idempotency and side-effect controls.

Understanding the differences among **`301`, `302`, `303`, `307`, and `308`** helps pick the right redirect for both web pages and APIs, prevents unintended changes to HTTP methods and request bodies, and keeps client–server behavior consistent across caches, connections, and protocol versions.

### References

- [RFC 9110 — `301 Moved Permanently`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.2) and [`302 Found`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.3): permanent/temporary redirects and `POST`-to-`GET` rewriting behavior.
- [RFC 9110 — `303 See Other`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.4): retrieval request for a result resource, suitable for Post/Redirect/Get.
- [RFC 9110 — `307 Temporary Redirect`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.8) and [`308 Permanent Redirect`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.9): preserving HTTP method when auto-following redirects.
- [RFC 9110 — `Location`](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2): syntax and semantics of the `Location` header by status code.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): caching conditions, freshness, and reusing redirects.
- [MDN — Redirections in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): common scenarios and browser redirect behavior.
