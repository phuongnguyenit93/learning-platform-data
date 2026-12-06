# 406 Response When No Representation Matches Server Policy

## Lesson Objectives

After this lesson, you will be able to:

1. Explain accurately what **`406 Not Acceptable`** means during HTTP **content negotiation**.
2. Distinguish between **a server having no representation satisfying client preferences** and **a server being able to pick a default representation per policy**.
3. Analyze `Accept`, `Accept-Language`, `Accept-Encoding`, `q` values, wildcards, and matching rules to find the cause of a `406`.
4. Read a complete `406` request–response, including the `Content-Type` of the **error body**, `Vary`, and information about alternative representations.
5. Distinguish `406` from `415 Unsupported Media Type`, `400 Bad Request`, `404 Not Found`, and other HTTP errors.
6. Build a test matrix and error-handling strategy so client and server communicate with accurate semantics.

This article belongs to the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. The module covers the HTTP request–response journey across URI, method, status, headers, body, protocol version, and connections; here we focus on the moment **the server must decide whether it can send a suitable representation or needs to report not acceptable**.

> **Main point:** `406` occurs when the target resource has no **available representation** considered acceptable against the proactive negotiation information in the request **and the server is unwilling to serve a default representation**. Therefore, `406` also depends on **server policy**, not solely on an unusual header in the request.

---

## 1. Context: Resource Exists, but No Suitable Content Format Exists

Suppose the server provides the resource:

```text
https://learn.example.test/lessons/42
```

Lesson 42's content is available in two **representations**:

| Representation | Media type | Language | Usage Example |
| --- | --- | --- | --- |
| A | `application/json` | `vi` | API client reads lesson data structure |
| B | `text/html` | `vi` | Browser renders lesson page |

Client sends:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

The client only declares accepting XML in `Accept`. The server has JSON and HTML, but **does not have XML**. If the server's policy is to **strictly honor the `Accept` requirement**, the server can return:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{
  "type": "about:blank",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "Không có biểu diễn application/xml cho tài nguyên này.",
  "availableMediaTypes": ["application/json", "text/html"]
}
```

Interpretation:

- `GET` and the URI identify the resource; this is **not** a resource-not-found error.
- `Accept: application/xml` describes the **format the client wants to receive**.
- The server only has JSON/HTML; no representation matches that requirement.
- Server policy decides **not to return a default version** in another format than requested, hence using `406`.
- `Content-Type: application/problem+json` describes the **error message body**; it does not mean the server generated an XML version of the lesson.
- `availableMediaTypes` is a **custom extension field defined by the example API**; it is not an HTTP header or a mandatory field in every `406` response.

HTTP does not require a server to auto-generate XML or convert content just because the client asked for XML. The server is also **not required to always return `406`** when `Accept` does not match: if the application permits ignoring preferences and returning a default representation, behavior can differ.

## 2. When Does `406 Not Acceptable` Make Sense?

In *proactive negotiation*, the client sends preference info upfront. The server can choose a representation based on fields such as:

- `Accept`: media type, e.g., JSON, HTML, XML.
- `Accept-Language`: intended reader language, e.g., `vi`, `en`.
- `Accept-Encoding`: content coding, e.g., `gzip`, `br`, or uncompressed representation (`identity`).

A `406` response indicates that **the target resource's representations do not meet the conditions the server considers acceptable**, and the server **will not supply a default version** to continue processing that request.

Distinguish three questions:

| Question | Meaning | Example |
| --- | --- | --- |
| **Does the resource exist?** | Examines URI and resource state | Lesson 42 exists |
| **Which representations does the server have?** | Examines content/formats/languages/codings actually servable | JSON and HTML, no XML |
| **Will any representation be served to the client?** | Examines client preferences **and server policy** | Return `406` instead of switching to HTML automatically |

Do not turn `406` into a generic message for every "unsupported" error. It has **specific semantics regarding response representation selection**.

### Two Simultaneous Factors Leading to `406`

For the request in section 1:

1. The server **has no representation matching** the declared preferences.
2. The server **does not want to provide an alternative default representation**.

If you look only at factor (1) and overlook factor (2), you might predict the wrong status code. For instance, a web page aimed at general readers may serve a default language version even when `Accept-Language` does not match, whereas a machine-to-machine API may demand an exact media type and choose `406`.

## 3. Server Policy: Strict or Fallback?

HTTP defines the meaning of `406`, yet **does not force every origin server to share the same representation selection policy**. Two common policies:

| Criterion | **Strict** Policy | **Fallback/Default** Policy |
| --- | --- | --- |
| Typical condition | Only returns a representation matching published criteria | Prefers matching representation; if none exists, can return default |
| When client only accepts XML but server only has JSON | Usually `406` | Can be `200` and `Content-Type: application/json` |
| Advantage | Clear API contract, avoids client receiving unparseable body | User interface gets a chance to display content |
| Trade-off | May reject requests even when another version exists | Client must handle responses differing from preferences |
| Best used when | Machine clients/SDKs depend tightly on format | User-facing content with fallback language or format |

These are **illustrative design choices**, not two official mandatory HTTP modes.

Example with the same request:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Server with a **strict policy**:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

Không có biểu diễn XML khả dụng.
```

Server with a **fallback policy**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

In the fallback case, the client **must not infer** JSON merely because the request succeeded or XML because it requested XML; always check `Content-Type` and parse according to the actual format.

### Policy Elements to Publish

When developing an API, agree on:

- **List of supported media types/languages/codings** per endpoint.
- Whether **fallback** exists, along which dimension, and when it is permitted.
- Whether `q=0` is honored as a signal rejecting a representation.
- When preferences cannot be satisfied, whether **`406` or another error** is returned per contract.
- Which media type error responses use; whether a list of options or links to available representations is included.
- If representations are chosen by request headers, how **`Vary` and cache configuration** are declared.

A sound decision about `406` needs to be documented in the API contract and tested across both request and response.

## 4. Analyzing `Accept`: The Most Common Cause of `406`

`Accept` contains **media ranges** the client can receive. Example:

```http
Accept: application/json;q=1, text/html;q=0.5, */*;q=0.1
```

Meaning:

- `application/json;q=1`: prefers JSON.
- `text/html;q=0.5`: accepts HTML with lower priority.
- `*/*;q=0.1`: accepts other media types with low priority.

If the server has JSON and HTML, both are acceptable; JSON is the natural choice unless other factors apply. **There is no reason to return `406` merely because the server also has additional representations the client did not prioritize.**

### Weight `q=0` Is an Exclusion Signal

Suppose the server **only** has JSON, and the client sends:

```http
Accept: application/json;q=0, */*;q=1
```

Even with `*/*;q=1`, JSON is still excluded. In `Accept`, the **more specific media range** determines the effective weight for a representation: `application/json;q=0` is more specific than `*/*;q=1`.

| Variant Server Has | Most Specific Matching Item | Applicable `q` | Acceptable Under `Accept`? |
| --- | --- | --- | --- |
| `application/json` | `application/json;q=0` | `0` | No |
| `application/xml` | `*/*;q=1` | `1` | Yes, if server actually has XML |
| `text/html` | `*/*;q=1` | `1` | Yes, if server actually has HTML |

If the server only has JSON, **there is no suitable representation**. Under a strict policy, `406` is a reasonable outcome. Do not assume wildcard `*/*` always erases a `q=0` exception.

### Three Requests That Look Similar Yet Can Produce Different Results

Suppose the server only has `application/json`:

| Request | Analysis per `Accept` | Reasonable Result if Server Is Strict |
| --- | --- | --- |
| No `Accept` | Declares no media type restriction via this field | Return JSON |
| `Accept: */*` | Accepts all media types | Return JSON |
| `Accept: application/json` | JSON is accepted | Return JSON |
| `Accept: application/xml` | Only XML declared acceptable | Possibly `406` |
| `Accept: application/json;q=0` | JSON is excluded | Possibly `406` |
| `Accept: application/xml, application/json;q=0.1` | JSON is still accepted with `q=0.1` | Can return JSON |

**`q` is not a probability.** `q=0.1` is still positive, meaning the option remains acceptable. When `q` is omitted from an item, its default weight is `1`.

### Do Not Assume `406` from an Unfamiliar `Accept`

Example:

```http
Accept: application/vnd.example.lesson+json
```

This is a custom media type; the server must support it if it wants to return that exact type. It is **not automatically** equivalent to `application/json` just because of the `+json` suffix. `406` can be returned if no suitable representation exists and the server does not fall back.

Also do not alter the `Content-Type` of an ordinary JSON body into another media type just to "match `Accept`." Metadata must reflect the format/semantics of the actual representation.

## 5. `Accept-Language`: Why `406` Is Usually Not the First Choice

A client might send:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja, en;q=0.8
```

The server only has the Vietnamese article. According to the client's declared list, neither Japanese nor English is available. Reasonable ways to handle this depending on the product:

- **Fallback**: return the Vietnamese version with `200 OK` and `Content-Language: vi`.
- **Strict negotiation**: return `406` because the server decides not to serve versions outside the desired list.
- **Offer explicit choice**: return a page or information listing available versions for the user to choose, depending on the contract.

For human-readable content, HTTP **recommends against readily denying access just because `Accept-Language` does not match**, as a user may understand a language not declared in their browser settings. Therefore, consider fallback rather than defaulting to `406` for every missing translation.

Fallback response example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language

<!doctype html>
<html lang="vi">
  <body><h1>Bài học về HTTP</h1></body>
</html>
```

**`Content-Language: vi` describes the actual intended reader language**; it does not create a translation by itself. `Accept-Language` only states preference, not an automatic translation command.

Note that language tag matching has its own rules and fallback policies. `Accept-Language: vi-VN` does not necessarily force the server to have a separate `vi-VN` version; the application can match or fall back to `vi` per configured rules.

## 6. `Accept-Encoding`: `identity` Helps Avoid Unnecessary `406`

For response compression, distinguish these cases:

| Request | Core Meaning |
| --- | --- |
| No `Accept-Encoding` | Client declares no content coding restriction via this field |
| `Accept-Encoding: gzip` | Accepts gzip; **uncompressed** (`identity`) is usually still accepted |
| `Accept-Encoding: gzip;q=0` | Gzip rejected; does not implicitly reject `identity` |
| `Accept-Encoding: identity` | Accepts uncompressed representation |
| `Accept-Encoding: gzip;q=1, identity;q=0, *;q=0` | Only gzip accepted among listed codings |
| `Accept-Encoding: br;q=1, identity;q=0, *;q=0` | Only Brotli (`br`) accepted; uncompressed excluded |
| Empty `Accept-Encoding:` | Client does not want a response with content coding |

**Important rule:** When `identity` remains acceptable, the server **must not return `406` just because it cannot pick a suitable compressed content coding**. It can send an uncompressed representation. This does not prevent the server from returning `406` due to **another negotiation dimension** such as an unsatisfiable media type under a no-fallback policy.

Example:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Encoding: br
```

If the server does not support Brotli, it can still send **uncompressed** JSON or HTML if no other constraint applies. `Accept-Encoding: br` **does not mean "Brotli mandatory."**

Conversely:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Encoding: br;q=1, identity;q=0, *;q=0
```

If the server does not support `br`, no response encoding is acceptable under the request. A `406` response can be appropriate here:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

Không có content coding đáp ứng yêu cầu.
```

When enforcing a strict compression policy, do not confuse `406` with `415`: `406` relates to the **response coding** accepted by the client; `415` can be used when the server **cannot handle the coding of the request body** sent up by the client.

## 7. In What Sequence Might a Server Decide `406`?

A general workflow for an endpoint returning a resource with multiple representations:

```mermaid
flowchart TD
    A[Receive request] --> B{Resource exists and method valid?}
    B -- No --> C[Handle URI or method error]
    B -- Yes --> D[List available representations]
    D --> E[Read Accept and negotiation headers]
    E --> F{Acceptable variant exists?}
    F -- Yes --> G[Select suitable variant]
    G --> H[Return success with accurate metadata]
    F -- No --> I{Policy allows default representation?}
    I -- Yes --> J[Return default, state actual Content-Type]
    I -- No --> K[Return 406 and describe available options]
```

The diagram is a **decision model**, not a mandatory standard algorithm and does not depict the full ordering of authentication, authorization, input validation, conditional requests, or caching checks for every server.

### Server Policy Pseudocode

```text
resource = lookup(request.method, request.uri)
if resource is missing:
    return 404

available = listRepresentations(resource)
acceptable = applyNegotiationRules(
    available,
    request.Accept,
    request.Accept-Language,
    request.Accept-Encoding,
    policy
)

if acceptable is not empty:
    chosen = selectPreferred(acceptable, policy)
    return response(
        status=200,
        contentType=chosen.mediaType,
        contentLanguage=chosen.language,
        contentEncoding=chosen.coding,
        vary=chosen.selectionInputs,
        body=chosen.data
    )

if policy.allowDefaultRepresentation:
    chosen = chooseDefault(available, policy)
    if chosen is compatible with mandatory constraints:
        return response(status=200, metadata=chosen.metadata, body=chosen.data)

return response(
    status=406,
    body=describeAvailableRepresentations(available)
)
```

`applyNegotiationRules`, `selectPreferred`, and `chooseDefault` are **conceptual functions**, not built-in HTTP or Java APIs. If an application genuinely falls back, it must separately verify **mandatory constraints** and the client's ability to decode content coding; for example, it must not try to send gzip to a client that rejected gzip and has no alternative decoder.

### When Multiple Negotiation Dimensions Exist

Suppose the server has:

| Variant | Media type | Language | Available Encodings |
| --- | --- | --- | --- |
| A | JSON | `vi` | `identity`, `gzip` |
| B | HTML | `en` | `identity` |
| C | HTML | `vi` | `identity`, `br` |

Client sends:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
Accept-Language: ja
Accept-Encoding: gzip
```

The server must examine:

- **Media type:** no XML.
- **Language:** no Japanese.
- **Compression:** gzip is accepted; `identity` is also accepted since not excluded.

If the server has a strict policy on media type, `406` can happen **even though compression still has valid options**. If the server allows HTML/JSON fallback, it can return the corresponding default version and declare accurate `Content-Type`, `Content-Language`, and `Content-Encoding`.

**There is no mandatory HTTP standard formula "multiply `q` weights of all headers and pick the highest score."** Servers need a consistent, clearly published, and tested selection policy.

## 8. A `406` Response Should Help the Client Pick a Path Forward

A helpful `406` response should answer:

1. Why could an acceptable representation not be provided?
2. Which representations/formats/languages does the server currently have?
3. Can the client **adjust the request** or **choose another URI** to proceed?

HTTP semantics recommend that the server return content describing **characteristics of available representations** and **corresponding resource identifiers** (if any) so the user or user agent can select an alternative. There is no single mandatory JSON structure across all APIs.

Illustrative example for an API that only has JSON and HTML:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{
  "type": "about:blank",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "Endpoint không có biểu diễn XML.",
  "availableRepresentations": [
    {
      "mediaType": "application/json",
      "href": "/lessons/42?format=json"
    },
    {
      "mediaType": "text/html",
      "href": "/lessons/42?format=html"
    }
  ]
}
```

In this **hypothetical system**, URIs with the `format` query parameter are defined to explicitly select a format. In a real application, **only return URIs that actually exist and are supported**; if the system only supports negotiation via `Accept`, the API can describe media types so the client can retry without inventing conversion URLs.

### Why Can an Error Response Use a Media Type Outside `Accept`?

Client requested:

```http
Accept: application/xml
```

Yet the `406` response above uses:

```http
Content-Type: application/problem+json
```

This is an **error information representation** explaining that the server could not fulfill the request for the target resource, not an XML representation of the lesson. In API design, a uniform error format can be used even when the request's `Accept` only wanted XML.

This has a practical consequence: the client **must not attempt to parse every response according to the `Accept` it sent**, especially for error responses. Check the status first, then read the actual `Content-Type`; it may be necessary to handle the error body as text, JSON, or an empty body.

### Headers on Errors

Some helpful headers:

| Header | Role in a `406` Response |
| --- | --- |
| `Content-Type` | Describes the **format of the error body**, if present |
| `Vary` | Tells caches which request headers influenced response/variant selection, if cached for reuse |
| `Cache-Control` | Specifies storage policy; e.g., `no-store` when error content should not be stored |
| `Content-Language` | Describes the language of the error body, if any |
| `Link` | Can point to documentation or alternative representations when real URIs and proper link relations exist |

`406` is **not among status codes heuristically cacheable by default** like certain others; if caching is needed, applicable caching rules and metadata must be followed. `Vary` does not by itself allow a cache to store a response. In the example, `Cache-Control: no-store` is an illustrative choice to avoid storing error responses, **not a mandatory header for every `406`**.

## 9. Be Careful with `Vary` and Caching When Representation Selection Fails

Scenario:

1. Client A calls `GET /lessons/42` with `Accept: application/xml`.
2. Server has a strict policy and returns `406`.
3. Client B calls the **same URI** with `Accept: application/json`.
4. Server has JSON so it must be able to return `200 OK` with JSON.

If a cache reuses A's `406` response for B without checking `Accept`, B will erroneously receive an error. For responses that can be cached and whose selection depends on `Accept`, the server should consider:

```http
Vary: Accept
```

If language and compression are also used to choose representations, `Vary` can include:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Only list request headers that **actually affect selection**. If the error response is not stored thanks to `Cache-Control: no-store`, caches will not reuse it; even so, setting `Vary` consistently across responses serving multiple variants clarifies design behavior.

**Do not use `Content-Type` instead of `Vary`:** `Content-Type` describes the body the server sent, whereas `Vary` describes which **request headers** a cache must inspect before reusing a response.

## 10. Distinguishing `406` from Easily Confused Statuses

| Status | When Does It Occur? | Example |
| --- | --- | --- |
| **`406 Not Acceptable`** | No response representation matches proactive negotiation and server serves no default | Client demands XML, server only has JSON, strict policy |
| **`415 Unsupported Media Type`** | Request content has a media type or content coding unsupported by the server | `POST` sends XML but endpoint only processes JSON |
| **`400 Bad Request`** | Request is invalid at syntax/content level as checked by server | Declares JSON but JSON body has syntax error |
| **`404 Not Found`** | Target resource not found at URI | `GET /lessons/999999` has no lesson |
| **`405 Method Not Allowed`** | Method not permitted on target resource | `DELETE` to an endpoint only supporting `GET` |
| **`300 Multiple Choices`** | Multiple representation/target options exist for receiver to pick per response design | Server presents alternative choice paths |
| **`401 Unauthorized` / `403 Forbidden`** | Authentication/authorization issue | Client lacks credentials or permission to view resource |
| **`503 Service Unavailable`** | Server temporarily unable to serve | Backend unavailable due to overload/maintenance |

### Most Important Distinction: `406` and `415`

**`406` = receiver's **response** preference cannot be satisfied; `415` = server does not accept the **request body**'s media type or content coding.**

`406` example:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

`415` example:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

If the `POST` endpoint only supports JSON request bodies, `Content-Type: application/xml` causes `415`, **even though the client requested JSON for the response**.

Furthermore, if a request has both an input format error and an unsatisfiable `Accept`, **error return order depends on server pipeline and contract**. Do not infer status by checking only a single header when multiple conditions are simultaneously wrong.

## 11. How Should Clients Handle `406`?

A robust client implementation should:

1. **Check status before parsing as success.** Only process a success body per expected schema when status and media type fit.
2. **Read the error response's `Content-Type`**, since a `406` body can be text, HTML, Problem Details JSON, or empty.
3. **Read information about available variants**, if advertised by the server.
4. **Only retry with another `Accept` if the application can actually handle that format.** Do not pick a data type without a parser just to avoid the error.
5. **Do not auto-retry infinitely** with the exact same `Accept` request that produced `406`; change the request or inform the user of alternative options.
6. **Log sufficient context** (URI, method, `Accept`, status, `Content-Type`) to aid diagnostics; avoid logging unnecessary sensitive data.

Java `HttpClient` example reading status and response body type:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ReadLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons/42"))
            .header("Accept", "application/xml")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        int status = response.statusCode();
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("(không khai báo)");

        System.out.println("Status: " + status);
        System.out.println("Content-Type: " + contentType);

        if (status == 406) {
            System.out.println("Server không có biểu diễn đáp ứng yêu cầu.");
            System.out.println("Chi tiết: " + response.body());
        } else if (status >= 200 && status < 300) {
            System.out.println("Body thành công: " + response.body());
        } else {
            System.out.println("HTTP error: " + status);
        }
    }
}
```

Illustrative code uses a **self-deployed** endpoint at `localhost`, and does not assert that endpoint is running. `BodyHandlers.ofString()` only retrieves the body as a string; real code needs parsers matching `Content-Type`, handling charset, binary bodies, compression, and error schemas if any.

## 12. Practice with `curl`: Reproducing a `406` Scenario

The commands below apply to a test server you deploy yourself at `http://localhost:8080/lessons/42`. For testing `406` meaningfully, assume the endpoint **has JSON/HTML but no XML**, and the server is configured **strictly on `Accept`**.

### Case 1: Client Requests Unavailable XML

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/lessons/42
```

**Expected per hypothetical policy:** `406 Not Acceptable`. Check whether the error body explains supported media types.

### Case 2: Client Requests Available JSON

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

**Expected:** if the endpoint works normally, usually `200 OK` with `Content-Type: application/json`. Same URI, different `Accept` leads to a different result.

### Case 3: Exclude JSON Using `q=0`

```bash
curl -i \
  -H 'Accept: application/json;q=0, */*;q=1' \
  http://localhost:8080/lessons/42
```

If the endpoint has **HTML** as assumed, HTML is still accepted by the wildcard so the server can return HTML; **do not automatically guess `406` just because JSON is excluded**. If the endpoint only has JSON and does not fall back, `406` is a reasonable outcome.

### Case 4: Omit `Accept` or Accept Any Media Type

```bash
curl -i \
  -H 'Accept: */*' \
  http://localhost:8080/lessons/42
```

This request accepts all media types. Add `curl -v` if you need to confirm which headers the client actually sent. Many versions of curl may send `Accept: */*` automatically when not configured otherwise.

### Case 5: Missing Translation

```bash
curl -i \
  -H 'Accept-Language: ja' \
  http://localhost:8080/lessons/42
```

**Observation:** if the server uses Vietnamese fallback, you may receive `200` and `Content-Language: vi`; if the server is strict on language, you may receive `406`. The right outcome depends on the **published policy**, with no single mandatory status across all applications.

### Case 6: `identity` Is Accepted

```bash
curl -i \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons/42
```

If the server does not support gzip yet can send uncompressed, the request does not need to fail because `identity` remains accepted by default. Do not predict `406` from this header alone.

### Suggested Test Matrix

| Test | Server Condition | Notable Request | Expectation |
| --- | --- | --- | --- |
| T1 | JSON only, strict policy | `Accept: application/xml` | `406` |
| T2 | JSON only, strict policy | `Accept: application/json` | Success with JSON |
| T3 | JSON only, strict policy | `Accept: application/json;q=0, */*;q=1` | `406` because JSON is excluded |
| T4 | JSON and HTML | `Accept: text/html` | Can succeed with HTML |
| T5 | JSON only, has fallback | `Accept: application/xml` | Can succeed with default JSON |
| T6 | `vi` content only, language fallback | `Accept-Language: ja` | Can be `200`, `Content-Language: vi` |
| T7 | No Brotli support, allows `identity` | `Accept-Encoding: br` | Can return uncompressed; no `406` due to coding alone |
| T8 | Identity only, client excludes identity | `Accept-Encoding: br;q=1, identity;q=0, *;q=0` | Possibly `406` if no acceptable coding exists |
| T9 | Endpoint only accepts JSON input | `POST` with `Content-Type: application/xml` | `415`, not `406` due to request body |

When testing, record **status, request `Accept*`, response `Content-Type`, `Content-Language`, `Content-Encoding`, `Vary`, and body**. If the API sits behind a gateway/CDN, check whether it alters headers or variants before reaching the client.

## 13. Common Misconceptions About `406`

| Misconception | Correct Understanding |
| --- | --- |
| "`406` means the URI does not exist." | The URI may exist; the issue is no matching response representation and server provides no default |
| "Sending an unfamiliar `Accept` always forces `406`." | Server may use a default representation per policy |
| "`Accept: application/json` means error responses must also be JSON." | Read actual `Content-Type`; error body may use a separate media type |
| "`q=0` is just low priority." | `q=0` excludes the matching item under negotiation rules |
| "`*/*;q=1` overrides all specific `q=0`." | More specific media ranges determine applicable weight when matching `Accept` |
| "No `Accept-Language` means only English is accepted." | An absent header declares no language restriction |
| "Not supporting gzip must return `406`." | If `identity` remains acceptable, the server can send uncompressed and must not `406` solely for lacking compressed coding |
| "`415` and `406` are both upload data errors." | `415` usually speaks about **request body** format/coding; `406` speaks about **response representation** |
| "`406` needs no body." | HTTP recommends information on available representations/related identifiers where appropriate, helping the client pick again |
| "`Vary` is only for `200` responses." | Responses chosen by request headers may need `Vary` when cached, depending on storability and reuse |
| "Once you get `406`, retrying identically will fix it." | If conditions and policy do not change, alter preferences or handle the error instead of retrying endlessly |

## 14. Self-Check Questions

**Question 1.** The resource exists and the server only has JSON. The client sends `Accept: application/xml`. What two conditions make `406` an appropriate response?

**Question 2.** Why might a web server return `200` with HTML in the same situation, while a strict API returns `406`?

**Question 3.** With `Accept: application/json;q=0, */*;q=1`, the server only has JSON. Is JSON considered acceptable? Why?

**Question 4.** Server only has Vietnamese version, client sends `Accept-Language: ja`. Is returning `406` mandatory?

**Question 5.** Client sends `Accept-Encoding: gzip` but server cannot compress. When **must** the server **not** return `406` solely for compression reasons?

**Question 6.** If the server sends `406` with `Content-Type: application/problem+json` while the request had `Accept: application/xml`, how should the client parse the body?

**Question 7.** Endpoint only accepts JSON request bodies; client sends XML with `Accept: application/json`. Which status describes the input issue? Why is it not `406`?

**Question 8.** What bug does `Vary: Accept` prevent when the same URI can return JSON or HTML, or return `406` depending on desired media type?

**Question 9.** Server has JSON and HTML. Client sends `Accept: application/json;q=0, */*;q=1`. Can it return HTML? Is `406` needed?

**Question 10.** When the server returns `406`, what information can a helpful error body provide so the client can pick a different request?

### Answer Hints

1. No representation is acceptable **and** server policy does not provide a default version.
2. Different contracts: fallback server accepts sending a default; strict server requires matching preferences.
3. JSON is excluded by the specific media range `application/json;q=0`, not overridden by the wildcard.
4. No. The server can fall back to Vietnamese or use `406` per policy; for human-facing content, fallback is usually friendlier.
5. When `identity` remains acceptable, the server can send uncompressed; no `406` solely for lacking gzip.
6. Read status first, then actual `Content-Type`; if Problem Details JSON is understood, parse as that format rather than assuming an XML body.
7. `415` because the **request body**'s media type is unsupported by the endpoint.
8. Prevents caches from returning the wrong variant or a `406` error created for a request with a different `Accept`.
9. It can return HTML since the wildcard accepts HTML; no reason for `406` if policy and other dimensions allow.
10. Reason it could not be satisfied, available media types/languages/codings, and alternative URIs that **actually exist** if supported by the server.

## Key Takeaways

- **`406 Not Acceptable` = no response representation matches proactive negotiation and the server does not provide a default.**
- **Server policy is part of the decision**: the same request can get `406` from a strict API or a default version from a fallback-enabled app.
- Must read `Accept` with `q`, wildcards, and **specificity**; a specific `q=0` can exclude a media type even when a wildcard accepts it.
- `Accept-Language` is a **preference**, not guaranteeing translations exist; `Accept-Encoding` has the `identity` exception that must be handled properly.
- **`406` relates to responses**, whereas `415` is usually an unsupported request media type or content coding.
- A `406` response should help the client **understand why and know how to re-select**; clients read **actual status and `Content-Type`**, not parsing on assumptions from `Accept` alone.
- When multiple variants or preference-based errors exist, check `Vary` and caching so wrong responses are not served.

In the HTTP journey, always connect **URI/method → negotiation request headers → server-available representations → selection/fallback policy → status + response metadata → body → cache**. Only by viewing that entire chain can you determine why the server returned `406` and how to fix the request properly.
