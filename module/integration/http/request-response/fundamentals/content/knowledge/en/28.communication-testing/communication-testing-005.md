# Testing Redirects, Method Changes, and Loop Limits

An HTTP request does not always terminate at the first URL. A server may return a **3xx** status code with a `Location` header to direct the client to another URI. Along the way, the client may need to change the method from POST to GET, preserve the request body, resend certain headers, or stop if the redirect chain loops indefinitely. If a test only checks that the final status is 200, it can miss a duplicated POST, a token leaked to another origin, or a client traversing too many redirect hops.

This lesson belongs to the **Communication Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Within the scope of fully understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, we will inspect each exchange, verify redirect semantics, caching, method changes, and loop limits so that client–server communication is accurate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `301`, `302`, `303`, `307`, and `308`; predict when the method and request body must be preserved.
2. Verify `Location` in absolute, relative, query-string, or fragment forms; resolve the target URI properly across multiple hops.
3. Design tests for **POST → 303 → GET** and **POST/PUT → 307 or 308 → same method, same content**.
4. Distinguish server-side redirect logic from automatic behaviors of HTTP clients, proxies, and browsers.
5. Enforce redirect hop limits, detect cycles, and test chains that do not repeat URLs yet extend indefinitely.
6. Detect bugs involving authentication headers, cookies, HTTPS, non-replayable bodies, and caching of permanent redirects.
7. Practice using `curl` and Java `HttpClient`/JUnit 5.

## 2. A Redirect Is a Sequence of HTTP Request–Response Exchanges

For example, when a user submits a confirmation form:

~~~http
POST /orders/42/confirm HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 2

{}

HTTP/1.1 303 See Other
Location: /orders/42
Cache-Control: no-store

GET /orders/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"status":"confirmed"}
~~~

This example illustrates **two separate exchanges**; HTTP/1.1 framing headers have been omitted for readability. The server returns `303` on the first turn, and the **client decides** whether to follow `Location`. If it follows, it issues a second request to `/orders/42` using GET. A real system may also involve proxies, host changes, cookies, and other intermediate responses.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /orders/42/confirm + body
    S-->>C: 303 See Other / Location: /orders/42
    Note over C: Switch to GET per 303 semantics
    C->>S: GET /orders/42
    S-->>C: 200 OK + representation
~~~

Two distinct observation modes:

- **Manual / no auto-follow:** the test receives the 3xx response directly; it can verify the status, `Location`, `Cache-Control`, and metadata of each step.
- **Auto-follow:** the library sends additional requests; the result seen from the client API is typically the final status, such as 200. To assert the redirect worked properly, you must inspect the **path, method, body, headers, and hop count**, not just the final status.

The server cannot force every client to follow. If `Location` is missing, malformed, or disallowed by client policy, the client may keep the 3xx response or raise an error. A redirect response can also carry a body describing the link for users; do not assume every 3xx has an empty body.

## 3. Semantics Table for 301, 302, 303, 307, and 308

| Status | Meaning | When initial request is POST | Method/body on follow | Testing notes |
| --- | --- | --- | --- | --- |
| **301 Moved Permanently** | Target URI is considered permanently moved | Client **may** change POST to GET for historical compatibility | Do not assume all clients keep POST; verify specific policy | Typically cacheable under HTTP rules unless restricted |
| **302 Found** | Resource temporarily at another URI | Client **may** change POST to GET for historical compatibility | POST behavior is not completely uniform across clients | Do not use 302 when the contract strictly requires keeping POST |
| **303 See Other** | View result at another resource | Follow using **GET** | Do not carry POST body over to GET | HEAD still continues as HEAD |
| **307 Temporary Redirect** | Temporary move **without changing method** | Keep **POST** | Preserve method and request content when replaying | Test both data/bytes and related headers |
| **308 Permanent Redirect** | Permanent move **without changing method** | Keep **POST** | Preserve method and request content when replaying | Watch caching, updating URIs in clients |

Exact explanation of method changes:

- For `301` and `302`, historical implementations allow user agents to change **POST → GET** during automatic redirection. They do not mandate that **every** client must change; testing must align with the expected client behavior and API contract.
- `303` is commonly used after POST to return a result page via GET (**Post/Redirect/Get**). When automatically following `303`, the user agent performs a retrieval request with GET, or HEAD if the original request was HEAD; it does not resend the POST body as a new POST.
- `307` and `308` were introduced to make a clear separation: the client **must not change the request method** when automatically redirecting. For POST or PUT, you must test the ability to resend the request content to the destination.
- GET is already GET, so most of the table looks identical if you only test GET. To observe the differences among 302/303/307/308, you need tests with POST and, where appropriate, PUT/PATCH.
- `HEAD` is a special case: following a redirect must never fabricate a response body for HEAD. With `303`, HEAD remains HEAD.

**Other codes:** `300 Multiple Choices` concerns representation choices and should not by default be treated like a 301/302 chain; `304 Not Modified` belongs to the 3xx class but is used for **cache revalidation**, not moving to a `Location` to fetch a new resource. `305 Use Proxy` has been deprecated from common use and `306` is unused. `308` is completely different from `304`.

## 4. Request-Level Flows That Need Testing

### 4.1. POST → 303 → GET: Result Read via Another URL

~~~http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100}

HTTP/1.1 303 See Other
Location: /payments/receipt/42

GET /payments/receipt/42 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":42,"status":"accepted"}
~~~

Key assertions:

1. The first request uses POST with the right body.
2. The first response is `303`, and `Location` resolves to the expected target URI.
3. The second request uses GET without carrying the POST JSON body over to GET; POST body-related headers are handled properly.
4. The final response has the contracted status and representation, e.g. 200 JSON.
5. Count payment-creation executions: **one POST** is processed, followed only by reading the result via GET.

Post/Redirect/Get helps prevent certain scenarios where a browser resubmits a form when the user refreshes the result page, but **it does not make POST idempotent by itself**. If the network drops after the server processes the POST yet before the client receives the 303, the client retrying POST can still duplicate the operation. Testing idempotency keys or retry policies is a separate topic.

### 4.2. POST → 307 → POST and PUT → 308 → PUT

~~~http
POST /ingest HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"event":"created"}

HTTP/1.1 307 Temporary Redirect
Location: /ingest/v2

POST /ingest/v2 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"event":"created"}
~~~

The decisive point is that the target server must see the **exact method** and **same body data**, with the same content coding if the system preserves coding. For instance, redirecting PUT via 308 must keep PUT; it must not turn PUT into GET or silently drop the body.

Some request bodies are produced from a read-once stream. When automatically following 307/308, the client needs the ability to **replay** the body. If it cannot safely replay, the client may reject the redirect or raise an error per the library's API; tests must not assume every stream can be resent. For non-idempotent operations, tests must also catch automatic following to an untrusted target or causing the server to write data twice.

### 4.3. POST → 301 or 302: A Client Policy Decision

With an initial POST request, both **GET at the target** and **POST at the target** can occur depending on the user agent under historical compatibility rules. Therefore, integration tests must state explicit expectations:

- If the contract wants clients to always switch to GET to read the result, the server should use **303**, not rely on 302.
- If the contract wants to strictly preserve the method and content, use **307** or **308**, not rely on 301/302.
- If a project must use legacy 301/302, document and lock the client's policy in tests (e.g. a library option that preserves POST); test the consequences when upgrading client versions.

## 5. Testing Location and URI Resolution

`Location` is a **URI reference**. It can be an absolute URI, a root-relative path, a relative path, a query-only reference, or a reference with a fragment. Constructing the target URL must follow URI resolution rules, not manual string concatenation.

Suppose the initial request is:

`https://api.example.test/v1/orders/42?view=short`

| `Location` from server | Resolved target URI | What to test |
| --- | --- | --- |
| `https://api.example.test/v2/orders/42` | `https://api.example.test/v2/orders/42` | Absolute URI replaces the entire address |
| `/orders/42` | `https://api.example.test/orders/42` | Path from the origin's root |
| `../receipts/42` | `https://api.example.test/v1/receipts/42` | Resolving `..` from the current directory |
| `receipt` | `https://api.example.test/v1/orders/receipt` | Replacing the last segment of the current path |
| `?view=full` | `https://api.example.test/v1/orders/42?view=full` | Keeping path, **replacing** query |
| `//cdn.example.test/report/42` | `https://cdn.example.test/report/42` | Network-path reference switches host, keeps current scheme |
| `https://other.example.test/orders/42` | `https://other.example.test/orders/42` | Moving to another origin; requires security checks |

Fragments are a special case to test separately. If the original URI has `#section-a` and `Location` **does not contain a fragment**, HTTP requires the user agent to process the redirect as if the old fragment were inherited. If `Location` contains a new fragment, use the new fragment. Fragments are not sent in the request target on the wire; they are user-agent-side navigation information.

Things to avoid:

- Using string concatenation `baseUrl + location`: can produce wrong paths, queries, fragments, or leak data to an unintended origin.
- Assuming `Location` always starts with `http://` or `https://`.
- Copying the old query into the new URI when `Location` already specifies an explicit query.
- Following redirects with unparseable/unresolvable URIs: the client needs deterministic error behavior rather than hanging or sending a request to a random URI.
- Only looking at the initial `Location` in a response; a multi-step chain must resolve **each step relative to the URI of the request that produced that response**.

A 3xx response having a valid `Location` does not yet prove the target is reachable. Tests must verify whether the target URL returns 200, 204, 404, 5xx, or another 3xx per the fixture; a protocol-valid redirect can still lead to an application error.

## 6. Auto-Following Clients vs. Manual Inspection Clients

The two modes serve different purposes:

| Mode | Best for testing | Risks to be aware of |
| --- | --- | --- |
| **Manual / no follow** | Each 3xx status, `Location`, `Cache-Control`, redirect body/metadata | Does not prove method and body behavior on the next request |
| **Auto-follow** | Final method, final body, hop count, redirect policy, and body replayability | Intermediate statuses may be hidden without accessing response history |
| **HTTP capture or server recorder** | Method, body bytes, headers, and URI of **every** request in the chain | Traces must be protected if cookies or credentials are present |

For example, a test that only writes:

~~~java
assertEquals(200, response.statusCode());
~~~

will miss a case where the initial request was POST, the server returned 302, and the client unintentionally switched to GET. Additional assertions from a server recorder may be needed:

~~~text
Hop 0: POST https://api.example.test/ingest    body=18 bytes
Hop 1: POST https://api.example.test/ingest/v2 body=18 bytes
Final:  200 OK
~~~

With Java `HttpClient`, configure redirects explicitly:

- `HttpClient.Redirect.NEVER`: do not auto-follow, ideal for reading responses per hop.
- `HttpClient.Redirect.NORMAL`: auto-follow, but do not follow redirects from HTTPS down to HTTP.
- `HttpClient.Redirect.ALWAYS`: auto-follow even HTTPS → HTTP downgrades; use only when security policy explicitly allows it.

Do not infer behavior strictly from API names alone: maximum hops, handling of non-replayable bodies, and header forwarding can depend on the library version. Verify on the actual deployed runtime.

## 7. Redirect Limits and Loops

### 7.1. Two Types of Loops

**Cycle returning to a previous URL:**

~~~text
GET /loop/a  → 302 Location: /loop/b
GET /loop/b  → 302 Location: /loop/a
GET /loop/a  → ...
~~~

**Chain that never repeats a URI yet never terminates:**

~~~text
GET /page?n=1 → 302 Location: /page?n=2
GET /page?n=2 → 302 Location: /page?n=3
GET /page?n=3 → ...
~~~

Checking only a set of visited URLs catches the first type but **misses** the second. Therefore, every client capable of auto-following needs a **hop limit**. The exact number (for example, 5 or 10 redirects) is a product/client choice, not a universal mandatory HTTP constant.

### 7.2. Designing a Bounded Redirect Algorithm

Pseudo-code for a client with a follow policy:

~~~text
current = initialRequest
visited = set()
maxRedirects = 5
redirectCount = 0

while true:
    response = sendWithoutAutoFollow(current)
    if response is not a redirect that policy permits following:
        return response

    location = response.header("Location")
    if location is missing or invalid:
        return or report error according to policy

    if redirectCount >= maxRedirects:
        raise TooManyRedirects

    nextUri = resolve(current.uri, location)
    nextRequest = applyRedirectSemantics(
        current, response.status, nextUri,
        methodAndBodyRules, credentialAndSchemePolicy)

    if cycleDetectionEnabled and signature(nextRequest) in visited:
        raise RedirectCycle

    visited.add(signature(nextRequest))
    current = nextRequest
    redirectCount += 1
~~~

`signature` can include the URI, method, and other request-affecting properties; comparing raw URL strings alone can fail if queries/paths are represented equivalently in different ways. **A hop limit remains a mandatory safeguard** even when cycle detection is enabled.

When the limit is exhausted, an HTTP client typically throws an exception or returns an intermediate response per library contract. Do not assert that the server must return **508 Loop Detected**: status 508 has specific semantics for when a server detects a loop while processing a request (defined in WebDAV), whereas a client stopping redirect following is a **client-side error**.

### 7.3. Testing Hop Counts

Prepare a fixture:

- `/chain/0` → `302 Location: /chain/1`.
- `/chain/1` → `302 Location: /chain/2`.
- ...
- `/chain/4` → `200 OK`.

If the policy allows at most 5 redirects, the chain with **4 redirects** above must complete. Build another chain with **6 redirects** and verify it stops at the threshold without issuing requests beyond the limit. Verify counts at the server recorder, as different libraries interpret "max redirects" vs "total requests" differently.

Add cases for two-URL cycles, self-redirects to the current URL, non-repeating incrementing query chains, malformed URIs, and redirects missing `Location`. Overall timeouts must also be bounded so broken fixtures do not hang the test suite forever.

## 8. Methods, Bodies, and Headers Across Multiple Hops

### 8.1. Headers to Keep, Change, or Drop

Do not blindly copy all original request headers to every new URL:

- Content-describing headers like `Content-Type` and `Content-Encoding` must match the **actual body sent on the next hop**. When POST switches to GET after 303, do not forward the POST body or old body metadata as if GET were sending content.
- `Host` or `:authority` in HTTP/2/3 must match the target authority managed by the HTTP stack; do not retain the old host after changing origins.
- `Authorization` and manually set credentials risk leaking to another server. When crossing **origins** (different scheme, host, or port), apply an explicit credential policy; do not forward tokens indiscriminately.
- `Cookie` should be re-evaluated against the cookie jar's domain/path/secure policy for the new URI; do not copy raw `Cookie` headers regardless of domain.
- Request-scoped headers like `Accept` can usually be kept where appropriate, though tests should also check cases where the destination supports a different representation.
- `Referer` and navigation metadata may change per referrer policy, especially across origins and HTTPS → HTTP.

### 8.2. HTTPS → HTTP and Cross-Origin Moves

Test at least three scenarios:

1. **Same origin:** `https://api.example.test/a` → `https://api.example.test/b`. Verify method, body, and cookie/auth policy within the same origin.
2. **Cross-origin:** `https://api.example.test/a` → `https://files.example.test/b`. Ensure credentials are not automatically forwarded to another host unintentionally.
3. **HTTPS → HTTP downgrade:** `https://api.example.test/a` → `http://api.example.test/b`. Auto-following should normally be blocked in clients sending sensitive data; Java's `Redirect.NORMAL` blocks this direction.

If a redirect originates from a user-controlled value, a backend client must validate the target before following to prevent SSRF (sending requests to unintended internal endpoints). A proper test not only observes the final 3xx but verifies **the client never sent a request** to the forbidden target.

### 8.3. Replayable and Non-Replayable Request Bodies

A `BodyPublisher` or read-once stream may already be consumed on the first hop. With `307`/`308`, the client must replay exact bytes to preserve semantics. For large uploads, file bodies, or streams, write dedicated tests for:

- Replayable streams, where both hops receive identical byte counts and hashes.
- Read-once streams, where the client stops with a clear error rather than sending an empty body to the destination.
- Timeouts/disconnects between hops; the server must not suffer unintended duplicate updates from hidden retry policies.
- Content coding (such as gzip) and `Content-Type` remaining consistent when preserving method and body.

## 9. Redirect Testing Matrix

Suppose the system has fixtures:

- `GET /redirect/301`, `/redirect/302`, `/redirect/303`, `/redirect/307`, `/redirect/308` returning their respective statuses and `Location: /inspect`.
- `/inspect` returning JSON or text containing the received method, body byte length, and SHA-256 of the received body.
- `/loop/a` ↔ `/loop/b` and `/increment?n=1` → `/increment?n=2` to create cycles or unbounded chains.
- Two independent test origins to verify headers and HTTP/HTTPS redirects.

The endpoints above are **illustrative fixture contracts**, not live real-world URLs. The matrix can be adapted to your project's API:

| ID | Request / condition | Test expectation | Target bug |
| --- | --- | --- | --- |
| RD01 | GET → 301 → GET | Target URI and final status match; intermediate 301 observed | Only checking 200, missing wrong location |
| RD02 | GET → 302 → GET | Keep GET method, follow temporary target | Incorrect URL resolution |
| RD03 | POST → 303 → /inspect | Next request is GET, carries no POST body | Resending POST |
| RD04 | HEAD → 303 → /inspect | Follow with HEAD, response has no body | HEAD changed to GET or body emitted |
| RD05 | POST → 307 → /inspect | Remains POST, body matches original bytes | POST changed to GET, body lost |
| RD06 | PUT → 308 → /inspect | Remains PUT, body matches original bytes | Method changed, content lost |
| RD07 | POST → 301/302 | Verify actual received method per published client policy | Relying on unstable default behavior |
| RD08 | `Location: /target` | Builds right path on current origin | Broken base/path string concatenation |
| RD09 | `Location: ../target?x=1` | Resolves path and query properly | Mishandling `..` or query |
| RD10 | Location lacks fragment when original URI has one | Inherits fragment per rules; fragment not sent on wire | Losing fragment navigation |
| RD11 | Cross-origin move | Does not forward credentials outside policy | Leaking `Authorization`/cookies |
| RD12 | HTTPS → HTTP | Rejected per configured security policy | Unintended protocol downgrade |
| RD13 | Chain of 3 redirects → 200 | Hop count, each status, and URIs are accurate | Skipping intermediate redirects |
| RD14 | A → B → A | Stops via cycle detection or hop limit | Infinite loop |
| RD15 | `?n=1` → `?n=2` → ... | Stops at maxRedirects despite no repeated URLs | Only checking visited URLs |
| RD16 | Missing `Location` on 302 | Returns 3xx or clear error per policy | Following to garbage URL |
| RD17 | Syntactically invalid `Location` | Does not send request to invalid URI | Parser/URL resolution bug |
| RD18 | Redirect to 404/500 | Final status reflects destination, history still traceable | Masking destination errors |
| RD19 | Redirect to 204 | Ends with 204, does not attempt to parse body | Attempting to parse JSON body on 204 |
| RD20 | Non-replayable streaming body via 307/308 | Replays exact data or fails clearly | Silently sending 0-byte body |
| RD21 | 301/308 with cache policy | Client/cache respects policy and permanent URI move | Continuing to use old redirect after update |
| RD22 | Conditional GET → 304 | Performs revalidation, does not follow like a Location redirect | Confusing 304 with 308 |
| RD23 | Request with cookies and multi-host redirects | Cookies match domain/path/secure at each hop | Wrongly copying cookies to another host |
| RD24 | Redirect from untrusted server to internal network | Backend client blocks target per allowlist/policy | SSRF via `Location` |

When building fixtures, record traces at each hop: timestamp, URL, method, body length and hash, status, `Location`, and sensitive-filtered headers. For resource-creating requests, count server-side updates to detect duplicate side effects.

## 10. Practicing with curl

Assume the test endpoints are running at `http://localhost:8080`, with `/inspect` echoing the received method and body. Commands below use POSIX shell.

~~~bash
BASE=http://localhost:8080

# 1. Inspect exact first 3xx response (curl does not auto-follow).
curl -i "$BASE/redirect/302"

# 2. Follow up to 5 redirects and show intermediate headers.
curl -sS -i --location --max-redirs 5 \
  "$BASE/redirect/301"

# 3. Follow POST -> 303 -> GET per curl's default policy.
curl -sS -i --location --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data-binary '{"amount":100}' \
  "$BASE/redirect/303"

# 4. Follow POST -> 307 -> POST, preserving body.
curl -sS -i --location --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data-binary '{"event":"created"}' \
  "$BASE/redirect/307"

# 5. View each hop and request method in trace.
curl --http1.1 -v --location --max-redirs 5 \
  "$BASE/redirect/302" -o /dev/null

# 6. Test loop limit A <-> B.
curl -i --location --max-redirs 3 \
  "$BASE/loop/a"
~~~

Practical notes:

- `-L`/`--location` enables auto-following. `--max-redirs 3` permits at most three redirects per curl's mechanism; exceeding the limit results in a curl error, **not a 508 response from the server by default**.
- `-i` prints response headers, including intermediate headers when curl follows; `-v` displays the request/response exchange so you can observe the sent method. When working with cookies/tokens, traces may contain sensitive data; use safe fixtures only and scrub logs.
- With curl, **do not pass `-X POST` together with `-L` to demonstrate automatic method switching**: forcing the method string can override default redirect policies and mislead `POST → 303` tests.
- Options `--post301`, `--post302`, `--post303` alter curl's POST-to-GET switching policy; use them only when explicitly testing a policy variant, not to "patch" an imprecise redirect contract.
- For `307`/`308` with bodies sent from stdin/streams, verify that curl can replay the content; otherwise, use a replayable fixture or expect an error rather than assuming the second request always matches the first simply because the final status is 200.

## 11. Integration Examples with Java HttpClient and JUnit 5

Suppose fixture `http://localhost:8080` provides:

| Endpoint | Fixture behavior |
| --- | --- |
| `/redirect/303` | Returns 303 and `Location: /inspect` |
| `/redirect/307` | Returns 307 and `Location: /inspect` |
| `/redirect/308` | Returns 308 and `Location: /inspect` |
| `/inspect` | Returns 200, `Content-Type: text/plain`, body formatted as `METHOD|payload`; payload is the received UTF-8 body |
| `/loop/a` | Returns 302 and `Location: /loop/b` |
| `/loop/b` | Returns 302 and `Location: /loop/a` |

Below is JUnit Jupiter 5 code using JDK 17+. Two separate clients test intermediate responses and full chains. Sample bodies use synthetic data; tests must run against a fixture matching the contract above.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RedirectCommunicationTest {
    private static final URI BASE = URI.create("http://localhost:8080/");

    private final HttpClient manual = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private final HttpClient automatic = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private static HttpRequest get(String path) {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    private static HttpRequest post(String path, String data) {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofString(
                        data, StandardCharsets.UTF_8))
                .build();
    }

    @Test
    void canInspectRedirectWithoutFollowing() throws Exception {
        var response = manual.send(get("redirect/303"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(303, response.statusCode());
        assertEquals("/inspect",
                response.headers().firstValue("Location").orElseThrow());
    }

    @Test
    void post303BecomesGetWithoutPostBody() throws Exception {
        var response = automatic.send(post("redirect/303", "payload"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("GET|", response.body());
        assertTrue(response.previousResponse().isPresent());
        assertEquals(303, response.previousResponse().orElseThrow().statusCode());
    }

    @Test
    void post307KeepsMethodAndBody() throws Exception {
        var response = automatic.send(post("redirect/307", "payload"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("POST|payload", response.body());
        assertEquals(307, response.previousResponse().orElseThrow().statusCode());
    }

    @Test
    void post308KeepsMethodAndBody() throws Exception {
        var response = automatic.send(post("redirect/308", "payload"),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("POST|payload", response.body());
        assertEquals(308, response.previousResponse().orElseThrow().statusCode());
    }

    @Test
    void manualLoopDetectionStopsAtRepeatedUri() throws Exception {
        URI current = BASE.resolve("loop/a");
        Set<URI> visited = new HashSet<>();
        boolean foundCycle = false;
        int maxRedirects = 5;

        for (int hops = 0; hops <= maxRedirects; hops++) {
            if (!visited.add(current)) {
                foundCycle = true;
                break;
            }
            var response = manual.send(
                    HttpRequest.newBuilder(current)
                            .timeout(Duration.ofSeconds(5)).GET().build(),
                    HttpResponse.BodyHandlers.discarding());
            assertEquals(302, response.statusCode());
            String location = response.headers()
                    .firstValue("Location").orElseThrow();
            current = current.resolve(location);
        }

        assertTrue(foundCycle);
        assertEquals(BASE.resolve("loop/a"), current);
    }
}
~~~

The strength of the test above is that assertions inspect the **method and body received by `/inspect`**. That proves the redirect actually preserved or switched the request better than merely seeing a 200 response. For 301/302 tests, add cases recording the exact behavior of the deployed Java runtime; since the standard allows clients to change POST to GET, do not treat one specific outcome as a mandatory rule for all HTTP clients.

To test general hop limits, especially `/increment?n=1` → `/increment?n=2` chains, you need another test counting requests received at the fixture or a wrapper following redirects with a configurable `maxRedirects`. The duplicate-URL check above only detects cycles; it does not replace a hop limit.

## 12. Caching, Proxies, and Multi-Layer Redirects

A redirect response can be cached under HTTP rules:

- `301` and `308` are statuses eligible for heuristic caching under suitable conditions, unless restricted by cache control. Consequently, if the server changes the target URL, a browser/proxy might continue using the old mapping.
- `302` and `307` can also be cached **when explicit caching conditions are present**, though you should not assume they are heuristically cached like permanent redirects.
- `Cache-Control`, authentication state, method, shared cache rules, and `Vary` affect response reusability. Do not use a non-caching test client to conclude that the entire system does not cache redirects.
- Cached redirects can prevent new requests **from reaching the original URL**; tests involving proxies/caches must verify hits/misses and invalidation mechanisms.

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/items/42
Cache-Control: public, max-age=3600
~~~

This example allows compliant clients/caches to reuse the redirect for one hour; test that once expired or invalidated, the system updates the mapping properly. Do not apply long-lived redirect caching to endpoints whose target URLs change frequently without an invalidation strategy.

Proxies/CDNs or gateways may perform redirects separate from the origin server. If a browser encounters an HTTP→HTTPS, www→apex, and `/v1`→`/v2` sequence, the hop count is the **sum of all URI changes along the path**. Therefore, test the actual client-facing path, not only direct internal origin calls.

## 13. Common Bugs and How to Diagnose Them

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| POST returns 200 yet data is not created | POST → 302 → GET and target only handles GET | Record method at each hop; consider 307/308 if POST must be kept |
| Refreshing result page re-submits POST | Not using or misusing Post/Redirect/Get | Use 303 for the result URL when contract allows |
| POST via 307 reaches target URL with empty body | Client cannot replay stream or middleware strips content | Compare bytes/hashes before and after redirect and test replayability |
| Target URL points to wrong directory | Wrong string concatenation or relative path resolution | Resolve using URI API relative to the current hop's URI |
| Lost query or unintended copy of old query | Manual handling of `Location: ?...` | Check URI reference rules per RFC 3986 |
| Authorization appears on another host | Copying all headers across origins | Check client redirection policy and destination host recorder |
| Browser hits infinite loop | Server redirects A ↔ B, conflicting cookies/sessions or HTTPS rules | Record full chain, compare URI/method, enforce hop limit |
| Limit exceeded even with no repeated URLs | Ever-incrementing query/path chain | Enforce maxRedirects even with a visited set |
| Server updated location, client still follows old URL | 301/308 was cached | Check cache headers and browser/CDN cache state |
| HEAD redirects yet final response has body | Server mishandles HEAD | Check method at every hop and HEAD no-content rules |
| Client receives 304 and tries to follow it like 308 | Confusing cache status with redirect | Distinguish 304 revalidation from 301/302/303/307/308 |
| Unclear why final request was GET | Client auto-followed and hid intermediate responses | Disable follow to see 3xx; enable traces/recorder to see methods |

An effective redirect test must separate **the server emitting 3xx properly** from **the client handling redirects properly**. Failures in these two places have distinct symptoms and need hop-by-hop testing to isolate.

## 14. Completion Checklist

- [ ] Every API redirect uses a status chosen by **semantics**: permanent/temporary and whether to preserve or switch method.
- [ ] `Location` resolves accurately for absolute URLs, relative paths, queries, and fragments.
- [ ] POST → 303 actually becomes GET; HEAD following 303 remains HEAD.
- [ ] POST/PUT via 307/308 preserves method and request content; non-replayable bodies are handled explicitly.
- [ ] POST via 301/302 is tested against the client's documented policy rather than assuming one universal user-agent behavior.
- [ ] Both no-follow tests (to inspect 3xx) and auto-follow tests (to inspect subsequent requests) exist.
- [ ] Hop limits exist for long chains, covering both duplicate-URL cycles and non-repeating chains.
- [ ] Upon exceeding limits, the client stops per contract without demanding the server return 508.
- [ ] Cross-origin, credential/cookie, HTTPS→HTTP, and forbidden-target checks exist for backend clients.
- [ ] Redirects to 404/5xx/204 are tested with appropriate final status assertions.
- [ ] 301/308 caching, expiration policies, and gateway/CDN chains are tested if used.
- [ ] Tests record method, URI, hop count, and body hashes; logs scrub tokens/cookies.
- [ ] HEAD, 204, and 304 bodies follow their dedicated no-content rules and are not misparsed as redirects with representations.

## 15. Self-Check Questions

1. A POST receives `302` and the client sends GET. Is the client violating the standard? **Not necessarily**. POST → GET is permitted for historical compatibility with 301/302.
2. To guarantee that POST stays POST at the target URI, which statuses are most appropriate? **307** when temporary or **308** when permanent.
3. When POST receives 303, which method does the client follow with? **GET**; HEAD continues with HEAD.
4. Is `Location: ../done` always `/done`? **No**. It is resolved relative to the current request's URI; the result depends on the base path.
5. Why is a visited set insufficient to stop loops? **Because the server can generate new URLs at every hop**, such as `?n=1`, `?n=2`, ...; a redirect count limit is also needed.
6. Must the server return 508 when curl reports too many redirects? **No**. A client hitting its own limit reports an error without a 508 response.
7. Should `304 Not Modified` be followed automatically via `Location` like 308? **No**. 304 is a cache validation mechanism, not a URI relocation notice.
8. When redirecting to another origin, can old `Authorization` and `Cookie` headers be sent as-is? **Not automatically**. Credential policies, cookie scopes, and target safety checks must apply.
9. Can a 308 redirect be cached? **Yes**, per HTTP caching rules; testing cache/invalidation is important because it is a permanent redirect.

**Standards references:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (3xx statuses, `Location`, method changes); [RFC 3986 – Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html) (URI reference resolution); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (redirect caching); [RFC 7538 – HTTP Status Code 308 (Permanent Redirect)](https://www.rfc-editor.org/rfc/rfc7538.html) (308 standardization history).
