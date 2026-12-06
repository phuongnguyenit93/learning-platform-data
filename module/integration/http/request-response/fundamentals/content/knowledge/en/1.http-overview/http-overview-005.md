# Resources, Representations, and Access Addresses

## 1. The Big Picture: Same Product, Why Are There Multiple Views?

A retail app displays a product with code `P-42`. The mobile app needs JSON to render the UI; a browser may receive HTML; a reporting system needs data filtered by currency; an admin system wants to update product information. All parties are talking about **one product**, yet they do not necessarily receive the same byte stream or the same format.

HTTP helps separate three concepts:

1. **Resource:** the object or concept an application wants to identify and interact with, such as product `P-42`, order `O-900`, a collection of products, or the status of a job.
2. **Representation:** the information transferred over HTTP to describe the state of a resource, such as product JSON at a given time, the HTML of a product page, or an illustration image.
3. **URI/URL (identifying or access address):** the way to identify the target resource and how to access it; HTTP uses URIs and their corresponding components to build requests.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, mastering these three concepts helps you accurately read URLs, methods, headers, and bodies, while explaining why caching, redirects, content negotiation, and status codes affect what data the client sees.

> A resource is not a JSON file. JSON is only **one representation** of a resource at a specific point in time and context. Similarly, a URL is a way to identify or access; the URL string itself is not the resource's content.

### One Resource, Multiple Representations

```mermaid
flowchart LR
    U["URI: /v1/products/P-42"] --> R["Resource: product P-42"]
    R --> J["JSON: data for apps"]
    R --> H["HTML: display page"]
    R --> L["Language / currency variants"]
    R --> M["Metadata: ETag, modification time"]
```

The diagram is a mental model: the server does not necessarily store one JSON copy, one HTML copy, and one copy per language. The server can **generate representations upon receiving a request** from a database or another system. The same URI can carry different representations according to protocol negotiation and the API contract.

## 2. What Is a Resource and What Is It Not?

A resource is anything that can be identified in the system's resource model. It is not required to be a database row, a file on disk, or a Java object.

| Resource | Illustrative URI | What the URI identifies |
|---|---|---|
| A single product | `/v1/products/P-42` | Product with code `P-42` |
| Collection of products | `/v1/products` | Queryable list/collection |
| A single order | `/v1/orders/O-900` | Specific order |
| Customer's collection of orders | `/v1/customers/C-7/orders` | Order relationship belonging to customer `C-7` |
| Generated report file | `/v1/reports/R-8/download` | Downloadable content resource per contract |
| Long-running job status | `/v1/jobs/J-11` | Resource representing job progress |

In the product example, business state may include item code, name, price, stock, category, attributes, and update date. The server may compute the final price by calling a promotions or currency service. **A resource is a concept in the contract**, not enforcing any specific storage implementation.

On the other hand, an API URL like `/v1/search` can also identify a resource serving queries; not every endpoint represents "a single record". Path naming and methods should reflect the semantics published by the API.

### Distinguishing a Resource from a Storage Object

Suppose the server stores products in a `product` table and stock in an `inventory` table. An HTTP client should not depend on how many tables the server has, what the table names are, or whether the service uses Java or another language. The server can change its internal data structures while still returning a compatible representation:

```json
{
  "id": "P-42",
  "name": "Notebook A5",
  "price": 120000,
  "currency": "VND",
  "available": 5
}
```

The JSON above is only **a selective state snapshot**. It does not necessarily expose everything the server knows about the product; sensitive or internal-only fields should not appear in representations returned to clients.

## 3. Representation: State, Format, and Metadata

A representation is commonly understood as consisting of **representation data** and **metadata** explaining how to interpret that content. In HTTP, the body carries the representation data; headers such as `Content-Type`, `Content-Language`, and `Content-Encoding` describe how to decode and understand those bytes.

For example, the same resource `/v1/products/P-42` can be returned in two forms if the server supports it:

**JSON form for applications:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi

{"id":"P-42","name":"So tay A5","price":120000,"currency":"VND"}
```

**HTML form for browsers:**

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi

<!doctype html>
<html lang="vi">
  <body><h1>Sổ tay A5</h1><p>120.000 VND</p></body>
</html>
```

These are **two illustrative representations**, not two resources simply because the bodies differ. Whether the server returns both forms at the same URI or uses separate URIs is an API design choice; the client must rely on the contract and actual responses.

**Note on bytes and characters:** HTML containing Vietnamese text is usually UTF-8 encoded; an accented character can occupy multiple bytes. When `Content-Length` is present, its value is measured in **bytes**, not displayed characters. In the abbreviated HTTP examples in this lesson, body-framing headers may be omitted to focus on semantics.

### Representations Are Not Necessarily JSON

| Media type | Common content | Client handling needed |
|---|---|---|
| `application/json` | API object/list data | Parse JSON and validate schema |
| `text/html; charset=utf-8` | HTML page | Render or parse HTML appropriately |
| `image/png` | Product image | Read as binary data |
| `application/pdf` | Invoice/document | View or download PDF file |
| `text/csv` | Data export table | Parse CSV per format contract |
| `application/problem+json` | Structured error representation per Problem Details | Read HTTP code along with error-description fields |

You cannot conclude the body is JSON merely because the URL starts with `/api/` or the HTTP status is `200`. Read `Content-Type`, the API contract, and the schema.

## 4. URI, URL, and the Parts of an Address

**URI (Uniform Resource Identifier)** is the general concept for identifying a resource. **URL (Uniform Resource Locator)** is a way of using a URI to describe the location/access mechanism for a resource. In web and API practice, people commonly refer to HTTPS addresses as URLs. In HTTP, both concepts are useful: URI is the identifier, URL is the address clients typically use to access it.

Consider the hypothetical URL:

```text
https://api.shop.example:443/v1/products/P-42?currency=VND&include=stock#specs
```

| Part | Value | Meaning |
|---|---|---|
| **Scheme** | `https` | Protocol/access mechanism via HTTPS |
| **Authority** | `api.shop.example:443` | Host and port information |
| **Host** | `api.shop.example` | Domain name of the server/gateway |
| **Port** | `443` | Connection port, default for HTTPS |
| **Path** | `/v1/products/P-42` | Target identifier portion in the API |
| **Query** | `currency=VND&include=stock` | Query parameters per endpoint convention |
| **Fragment** | `specs` | Client-side reference to a portion of the resource |

**The fragment `#specs` is not sent in the HTTP request.** Browsers use fragments, for instance to scroll to a specifications section; the server receives the target URI **without the fragment**. Also note that `?` and `#` are structural delimiters; the ordering and character encoding in path/query can alter the URI's meaning.

The client can send an HTTP/1.1 request to origin with:

```http
GET /v1/products/P-42?currency=VND&include=stock HTTP/1.1
Host: api.shop.example
Accept: application/json

```

The absolute URI is used to select the origin and connect, but the **request target** in the HTTP/1.1 origin-form example contains only the path and query; the host sits in `Host`. When using a forward proxy, `CONNECT`, or HTTP/2/3, how target info is represented differs. In HTTP/2/3, pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` take the place of the text request line.

### Relative URIs and Absolute URIs

Paths like `/v1/products/P-42` are **relative URI references** against the appropriate base URL/origin. The `Location` header can also contain a relative URI:

```http
HTTP/1.1 201 Created
Location: /v1/orders/O-900
```

The client resolves this reference based on the URI of the request that produced the response. Do not manually concatenate strings by arbitrarily trimming prefixes; use a URI library that supports relative resolution and normalization per the proper rules.

## 5. Path, Query, and Resource Identification: Designing for Clarity

Both URIs can be valid, yet usually serve different roles:

- `/v1/products/P-42`: path to **a single product** with a specific identifier.
- `/v1/products?category=notebook&page=2`: querying a **collection of products** with filters and pagination.

These are useful API design conventions, **not rigid HTTP rules**. HTTP does not inherently understand that `P-42` is an ID or `page=2` is pagination; the server and API contract decide that.

| URI pattern | Example | Note |
|---|---|---|
| Specific resource | `/v1/products/P-42` | Use stable identifiers where possible |
| Resource collection | `/v1/products` | Can `GET` to list, `POST` to submit a creation request per API |
| Filtering/search | `/v1/products?category=books` | Clear parameter names and meanings |
| Pagination | `/v1/products?page=3&size=20` | Page number/size rules defined by API |
| Sorting | `/v1/products?sort=price&order=asc` | Can affect data ordering |
| Related resources | `/v1/products/P-42/reviews` | Meaningful relationship in the resource model |

Keeping URIs stable so they can be saved and shared simplifies linking, caching, logging, monitoring, and clients. Avoid requiring clients to derive URIs from display names: product names can change, contain special characters, or collide.

### Encoding Special Characters (Percent-Encoding)

When dynamic data goes into a URI, characters must be encoded according to **where they are used**. For example, a space in a path may appear as `%20`. Characters `&`, `?`, `#`, and `/` act as delimiters in URI regions; if they are part of a data value, they must be properly encoded.

Do not use:

```text
/v1/products/Brand A/Notebook #2
```

as a directly concatenated path. Spaces, `/`, and `#` can alter how the URI is parsed. Use a URI builder library and encode **each path segment or each query parameter individually** rather than encoding the entire URI as one string. At the same time, avoid decoding multiple times, as that can create routing ambiguity.

Query parameters can have repeated values (e.g., `tag=blue&tag=large`) or ordering that carries meaning per the API. Do not assume every server interprets queries identically or treats every URI after sorting parameters as equivalent.

### Never Put Secrets in URLs

URIs can be stored in browser history, proxy logs, monitoring tools, analytics, or shared links. Therefore, avoid putting passwords, access tokens, card numbers, or sensitive data in the path/query. Use authentication headers and appropriate body/security design while controlling logs and access permissions.

## 6. Methods Tell What the Client Wants to Do with the Resource

The URL/URI identifies the **target**; the method describes the **intent** of the request. The same URI can support multiple methods:

| Method | Example | Typical semantics |
|---|---|---|
| `GET` | `GET /v1/products/P-42` | Retrieve a current representation of the product |
| `HEAD` | `HEAD /v1/products/P-42` | Retrieve response metadata like `GET` without receiving a body |
| `POST` | `POST /v1/products` | Submit data for the collection to process, commonly creating a new resource |
| `PUT` | `PUT /v1/products/P-42` | Create/replace the target resource's state per contract |
| `PATCH` | `PATCH /v1/products/P-42` | Request partial state modification; patch format defined by media type/contract |
| `DELETE` | `DELETE /v1/products/P-42` | Request removal of resource association/state |

**Safe** is a property of `GET` and `HEAD`: they do not request a business state-changing effect. **Idempotent** is a property of `GET`, `HEAD`, `PUT`, and `DELETE`: sending the same request repeatedly has an intended effect equivalent to sending it once. `POST` and `PATCH` are not idempotent by default.

For example, the first `DELETE` may return `204`, and the next may return `404` when the resource no longer exists: **different statuses can still be idempotent**. Never assume any `POST` call is safe to retry without a deduplication mechanism.

The server must decide which methods are supported for a specific URI; calling a disallowed method may return `405 Method Not Allowed` with an `Allow` header listing available methods.

## 7. Content Negotiation: Same Resource, Choosing a Suitable Representation

HTTP provides **content negotiation** so the client can indicate its desired representation type. Example:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Meaning:

- `Accept`: the client prefers a representation with media type `application/json`.
- `Accept-Language`: the client prefers Vietnamese content; this is usually a **preference**, not a guarantee the server must fulfill.
- `Accept-Encoding`: the client accepts content encodings such as `gzip` and `br`.

The response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

[gzip-compressed JSON body]
```

The actual body when `Content-Encoding: gzip` is used is **binary compressed data**, not the literal placeholder text on the wire. HTTP clients usually decompress it automatically before handing data to the application, depending on configuration. `Content-Type` still describes the media type of the content after decoding the corresponding content coding.

`Vary` tells caches which request headers can influence the chosen representation. If a response includes `Vary: Accept-Language`, caches must check a request's `Accept-Language` value before reusing a cached response for another request. Do not add `Vary` arbitrarily if the server does not actually vary representation selection by that header, as doing so reduces cache effectiveness.

### Format Support and Negotiation Errors

| Scenario | Possible outcome |
|---|---|
| Client wants JSON and server supports it | `200 OK` with `Content-Type: application/json` |
| Client wants XML but server has no acceptable representation | `406 Not Acceptable` may be appropriate |
| Client sends a `text/plain` body, server only accepts `application/json` | `415 Unsupported Media Type` |
| Client omits `Accept` | Server chooses a representation per contract/default |
| Resource does not exist | `404 Not Found`, not directly related to media type selection |

Key distinction: **`Accept` describes the desired response type**, whereas **`Content-Type` describes the body of the message currently being sent**. A `POST` request can send an `image/png` image and receive an `application/json` response.

## 8. Representations Change Over Time: ETag and Cache Revalidation

The product `P-42` resource may keep the same URI for years, yet its representation changes whenever price, name, or stock changes. If clients keep re-downloading the entire JSON, the system wastes bandwidth and processing.

HTTP lets the server send a **validator** representing a selected representation, typically `ETag` or `Last-Modified`. Example:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "p42-json-v7"

{"id":"P-42","price":120000,"available":5}
```

The client/cache stores the body along with metadata. When needing to revalidate, it sends:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-json-v7"

```

If the selected representation still corresponds to the stored ETag, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-json-v7"
Cache-Control: private, max-age=60

```

**`304 Not Modified` has no response body.** The client/cache reuses the stored body while updating appropriate cache metadata from the `304` response. If the resource or representation changed, the server may return `200 OK` with the new JSON.

### How Do Cache Policies Differ?

| Header/directive | Correct understanding |
|---|---|
| `Cache-Control: max-age=60` | Indicates how long the representation may be considered fresh under caching rules |
| `private` | Only private caches may store; shared caches must not store the response |
| `public` | Allows shared caches to store the response when other cache conditions are met |
| `no-cache` | May be stored, but must revalidate with origin before reuse |
| `no-store` | Instructs caches not to store request/response per policy |
| `ETag` | Validator for the representation |
| `If-None-Match` | Condition sent by the client to potentially receive `304` or an appropriate response |

Do not confuse "read `available: 5`" with "5 items are guaranteed held". Stock quantity can change immediately after the response. Caching makes queries efficient, **and does not replace checking state at order-creation time**.

### Strong and Weak ETags

An ETag like `"p42-json-v7"` is syntactically a **strong validator**. A form like `W/"p42-json-v7"` is a **weak validator**, asserting semantic equivalence in appropriate contexts even though representation bytes may differ. Do not mechanically reuse a custom price/stock version as an ETag if it does not accurately reflect the representation and response variants.

## 9. Updating Resources Safely: Avoiding Overwriting Others' Changes

ETag is not only for caching. In a multi-editor system, clients can apply **conditional requests** to avoid overwriting a version that someone else modified.

For example, an admin reads the product representation and receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-json-v7"

{"id":"P-42","name":"Notebook A5","price":120000}
```

Then the client wants to update the entire representation under the `PUT` contract:

```http
PUT /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "p42-json-v7"

{"id":"P-42","name":"Notebook A5","price":125000}
```

`If-Match` asks the server to execute the operation only if the target representation still satisfies the validator condition. If someone else modified the product so the ETag no longer matches, the server may return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Precondition Failed","status":412,"detail":"Resource has changed"}
```

The application should fetch the new version, show the user the differences, and decide how to proceed. An API requiring all update calls to be conditional may also return `428 Precondition Required` when the client omits `If-Match`.

**Key distinction:** `If-None-Match` on `GET` typically helps revalidate a cache; `If-Match` on write operations helps protect against *lost updates*. Both mechanisms rely on representation validators, yet serve different goals. With `If-Match`, the server applies **strong comparison** per HTTP rules; a weak ETag does not substitute for a strong validator for this check.

## 10. Status Codes Indicate the Result of Interacting with a Resource

An HTTP status belongs to **a request's response**, not as a fixed property of the resource.

| Status | When it typically appears | What the client should infer |
|---|---|---|
| `200 OK` | `GET` succeeds, response has representation | Read metadata and body |
| `201 Created` | Resource created successfully | Check `Location` if returned by server |
| `202 Accepted` | Work accepted, not necessarily finished | Track job status |
| `204 No Content` | Success with no body | Do not try to parse JSON |
| `301` / `308` | Permanent URI move | Note new address and redirect policy |
| `302` / `307` | Temporary URI move | Handle redirection with proper method |
| `304 Not Modified` | Cache validator still matches | Reuse stored representation |
| `400 Bad Request` | Invalid request | Fix request |
| `401 Unauthorized` / `403 Forbidden` | Missing valid auth / lacking permission | Handle login and access rights |
| `404 Not Found` | Resource not found per server policy | Do not assume resource always exists |
| `405 Method Not Allowed` | Resource disallows the method | Check `Allow` and contract |
| `406 Not Acceptable` | Cannot select a representation client accepts | Adjust `Accept` |
| `409 Conflict` | Business state conflict | Refresh data, resolve conflict |
| `412 Precondition Failed` | Request condition not met | Fetch new representation before editing |
| `415 Unsupported Media Type` | Submitted body type not accepted | Fix `Content-Type`/payload |
| `429 Too Many Requests` | Rate limit exceeded | Slow down, respect `Retry-After` if present |
| `500` / `502` / `503` / `504` | Server or intermediary error | Log, consider safe retry |

A request can fail **before receiving an HTTP response**, e.g., DNS failure, failed TLS handshake, or network loss. Then the client has **no HTTP status** to interpret; a library's "timeout" message is not automatically equivalent to `504 Gateway Timeout`. If a write request reached the server but the response was lost, the business outcome may be unknown; lookup capability or idempotency is required instead of blind retries.

## 11. Redirects: Did the Resource Move Address or Just Access Location?

Suppose the old product address is `/v1/items/P-42` and the server announces the new URI `/v1/products/P-42`:

```http
GET /v1/items/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v1/products/P-42

```

A `308` response announces a permanent redirect where the client **preserves method and body** when following. Other codes have different semantics:

- `301 Moved Permanently`: permanent move; some clients following historical behavior may change `POST` to `GET`.
- `302 Found`: temporary move; some clients may also change `POST` to `GET`.
- `303 See Other`: fetch another resource using `GET` (or `HEAD` when appropriate); often seen after a completed request.
- `307 Temporary Redirect`: temporary move that **preserves method and body**.
- `308 Permanent Redirect`: permanent move that **preserves method and body**.

`304 Not Modified` is also in `3xx` yet **is not a redirect to another URI**.

### Location vs. Content-Location

- **`Location`** typically points to the new URI in a redirect or the URI of a newly created resource (e.g., `201` response).
- **`Content-Location`** identifies the URI corresponding to the **representation contained in the response**, when provided by the server. It **is not an instruction telling the client to navigate** and does not mean the same thing as `Location`.

Never automatically forward `Authorization` or sensitive cookies to a new host simply because the server returned `Location`. For write requests such as `POST`, the client must know whether the library automatically follows redirects, preserves method/body, and risks executing the request multiple times.

## 12. Links Between Resources: URIs Do Not Always Need to Be Guessed by Clients

In many APIs, responses can return URIs of related resources. For example, when creating an order:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-900
Cache-Control: no-store

{"id":"O-900","status":"pending_payment","links":{"self":"/v1/orders/O-900","payment":"/v1/orders/O-900/payment"}}
```

Here, `links` is an **illustrative schema convention** of the API, not a field automatically added by HTTP. Clients can use server-returned links instead of manually assembling every URL from IDs. This approach reduces coupling to path structures as the API evolves, provided the API contract defines the meaning and usage of those links.

A resource can also change state without changing its URI—for example, order `status` transitioning from `pending_payment` to `paid`. Typically the client re-reads `GET /v1/orders/O-900` to obtain the new representation; you cannot deduce state solely from an ID or URL.

### Pagination and Collections

The result of `GET /v1/products?page=2&size=20` typically represents **a representation of a collection page**, not all products themselves. The API may provide a link to the next page per schema:

```json
{
  "items": [{"id": "P-42"}, {"id": "P-43"}],
  "next": "/v1/products?page=3&size=20"
}
```

Clients should follow the published pagination rules (or `next` URI) and note that data can change between reads. Some APIs use cursors instead of page numbers; HTTP does not mandate a specific pagination style.

## 13. How Do URLs and Representations Relate to Security?

API design risks frequently appear right at the boundary of identification and representation:

| Issue | Bad example | Appropriate handling |
|---|---|---|
| Treating the URL as proof of access authorization | Anyone who knows `/orders/O-900` can view the order | Server must authenticate and check authorization **per resource** |
| Putting secrets in path/query | `/profile?token=secret` | Send credentials via designed mechanisms and control logs |
| Leaking internal data via JSON | Response contains cost price, unrelated user info | Return only scoped fields per authorization |
| Accidentally storing personal responses in shared caches | `public` on order details | Specify `private`/`no-store` and isolate caches properly |
| Trusting client-submitted values | Client tampers with `price=1` when ordering | Server recalculates price and validates state |
| Assembling paths from unsanitized input | Characters `/`, `?`, `#` alter the URI | Encode components by context and validate input |
| Redirecting to untrusted targets | Sending Bearer token to an unknown host | Restrict redirects and avoid credential leakage |

Even when a URI identifies a valid resource, the server may still return `401`, `403`, or `404` depending on authentication and information-hiding policies. **HTTPS protects transport**, but does not replace business authorization checks or output representation control.

## 14. Practice: Tracing URI, Representation, Caching, and Redirects

The following commands use the example domain `api.shop.example`. This is an **illustrative address with no real API**; to run them, replace it with an authorized test API.

### 14.1. Read the URI and Actual Response Received

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi'
```

`-i` shows the status line, response headers, and body. Record: the URI called, status, `Content-Type`, `Content-Language`, `ETag`, `Cache-Control`, data fields, and the received representation variant.

### 14.2. Request a Representation in Another Media Type

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: text/html'
```

If the API supports HTML, the response may be `200` with `Content-Type: text/html`. If the API supports only JSON, the server may choose a `406` response per contract. Distinguish **which representation the server chooses** from **what the client wants**.

### 14.3. Revalidate a Stored ETag

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "p42-json-v7"'
```

`304` means the corresponding cached copy is still suitable. It carries no new body. If the server returns `200` with a new ETag, update the stored representation per caching policy.

### 14.4. Observe a Redirect

```bash
curl -i 'https://api.shop.example/v1/items/P-42'
```

The command above usually lets you see the `3xx` response and `Location` without following the redirect yet. You can add `-L` when you want to follow redirects, but check hop limits, new origin, and method/body preservation rules for state-changing requests.

### 14.5. Read Connection Details

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` helps observe header exchange, connection handshake, and HTTP version depending on the environment. When sharing logs, redact `Authorization`, cookies, and personal data. If DNS/TLS fails or the connection drops, no HTTP response may be received; the tool may report a connection error instead of a status code.

## 15. Java Practice: Building Safe URIs and Reading Representation Metadata

Since Java 11, `java.net.http.HttpClient` lets you make HTTP calls and read status, headers, and body. The snippet below demonstrates **how to build a URI with dynamic query parameters**, avoiding direct concatenation of values containing special characters. The example is illustrative only; host `api.shop.example` has no real service.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ResourceRepresentationDemo {
    public static void main(String[] args) throws Exception {
        String currency = "VND";
        String encodedCurrency =
            URLEncoder.encode(currency, StandardCharsets.UTF_8);

        // Fixed path; encode only query values per contract.
        URI uri = URI.create(
            "https://api.shop.example/v1/products/P-42?currency="
                + encodedCurrency);

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(5))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("URI: " + uri);
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: "
            + response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("ETag: "
            + response.headers().firstValue("ETag").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println("Representation: " + response.body());
        } else if (response.statusCode() == 304) {
            System.out.println("Reuse cached representation if available");
        } else {
            System.out.println("Read status and error schema per API contract");
        }
    }
}
```

Note that `URLEncoder` uses **form encoding** rules, suitable when encoding a form-style query value; it is **not a general-purpose encoder for whole URIs or path segments**. For complex URIs, use the URI builder of your HTTP library/framework and avoid double encoding.

If DNS or TLS fails, `client.send` may throw an exception rather than returning an `HttpResponse`. Production code must catch errors properly, validate JSON schemas on success statuses, handle retries/redirects/caching as required, and avoid logging sensitive data.

## 16. Exercises: Distinguishing Resource, URI, and Representation

**Exercise 1.** A client calls `GET /v1/products/P-42` with `Accept: application/json`, and next time calls the same URI with `Accept: text/html`. If the server supports both, how many resources are there?

**Suggested answer:** It can be **one resource** with **two representations**. Different `Accept` values can lead to different bodies and `Content-Type` headers. Caches need to check `Vary` if the server selects representations based on that header.

**Exercise 2.** In URI `https://api.shop.example/v1/products/P-42?currency=VND#details`, which part is not sent to the server?

**Answer:** The fragment `#details` is not sent in the HTTP request. Scheme/authority are used to determine connection and destination; in HTTP/1.1 origin-form, the request target is path + query.

**Exercise 3.** `GET` returns `200 OK` with `ETag: "v3"`. The client sends `If-None-Match: "v3"` and receives `304`. Where is the new JSON body?

**Answer:** `304` has no new body. The client/cache uses the previously stored representation and updates metadata per HTTP rules.

**Exercise 4.** Two admins simultaneously open product version `"v3"`. The first updates it to `"v4"`; the second sends `PUT` with `If-Match: "v3"`. What is the appropriate status if the server checks the precondition?

**Answer:** `412 Precondition Failed` because the ETag no longer matches. The client should fetch the new version before deciding how to edit further.

**Exercise 5.** How do `Location: /v1/orders/O-900` in `201 Created` and `Content-Location` differ?

**Answer:** `Location` identifies the newly created resource in this scenario; `Content-Location` relates to the URI of the representation in the response, and does not imply a redirect directive.

**Exercise 6.** The server receives an order `POST`, creates the order, but the response is lost; the client times out. Can we conclude the order resource does not exist?

**Answer:** No. Look up the result by ID/correlation key or use a deduplication mechanism provided by the API; a timeout does not tell you for sure whether the write operation completed.

**Exercise 7.** In `GET /v1/products?category=books&page=2`, does HTTP enforce that `page=2` means the second page?

**Answer:** No. HTTP only transfers the request target; the meaning of query parameters and pagination behavior are defined by the API contract.

## 17. Checklist When Integrating Resource-Based APIs

Before finalizing a client or endpoint, verify:

1. **Resource:** Are the resources and business states identified by the URIs clearly described?
2. **URI/URL:** Are scheme, host, path, and query correct; are dynamic characters properly encoded; are secrets kept out of URLs?
3. **Method:** Is the client reading, creating, replacing, partially modifying, or deleting? Does the method match the contract and retry properties?
4. **Representation:** Are `Content-Type`, charset, content coding, schema, data version, and error format clear?
5. **Content negotiation:** Does the client send appropriate `Accept`/`Accept-Language`; does the server declare `Vary` when needed?
6. **Cache/conditional requests:** Is the data cacheable, are `ETag`/`Last-Modified` present, are `304` and conditional `If-Match` updates handled?
7. **Redirects:** Does the client handle `Location` safely, preserve method/body properly, and avoid leaking credentials?
8. **Status and errors:** Are `2xx/3xx/4xx/5xx` responses and errors without an HTTP response handled separately?
9. **Security:** Does the server enforce per-resource authorization, avoid over-returning data, and configure caching and logging properly?

**Key takeaway:** a **resource** is what is identified and interacted with, a **representation** is the content/metadata exchanged to describe the resource's state, and a **URI/URL** is how it is identified and accessed. HTTP connects these three concepts via request targets, methods, headers, statuses, and bodies. Mastering these boundaries helps you design clean APIs, understand caching and redirects accurately, choose appropriate representations, perform conditional updates, and handle transport errors without confusing "called the right URL", "received JSON", and "business task succeeded".
