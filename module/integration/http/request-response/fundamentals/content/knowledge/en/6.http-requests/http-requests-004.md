# Passing Data via Path, Query, HTTP Fields, and Content

An HTTP request can pass data to the server via the **path**, the **query string**, **HTTP fields (commonly called headers)**, and the **message content (body)**. These four locations have distinct roles. Choosing the wrong location can make an API hard to use, cause caches to return incorrect results, leak sensitive data into logs, or lead the server to misinterpret the request.

Within the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, this lesson teaches you to read and design semantically accurate requests—from URL and method to headers, body, status codes, protocol versions, and connections. This knowledge also underpins analyzing content negotiation, caching, redirects, and transport errors in the HTTP request–response journey.

After this lesson, you will be able to explain where each kind of data belongs, distinguish **resource-identifying data** from **processing-control data** and **creation/update payloads**, properly encode URIs, send properly formatted bodies, and inspect requests with `curl`.

## 1. Request structure: where does data appear?

Consider a request to update the quantity of an item in a shopping cart:

```http
PATCH /v1/carts/cart-42/items/sku-7?notify=false HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "item-v3"
Content-Length: 14

{"quantity":2}
```

| Location | Data in example | Role |
|---|---|---|
| **Method** | `PATCH` | Indicates the **operation** requested by the client; not one of the four data-carrying slots, but determines how the request is interpreted. |
| **Path** | `/v1/carts/cart-42/items/sku-7` | Identifies the **target resource**: a specific item in a specific cart. |
| **Query** | `notify=false` | Parameter adjusting how the request is processed per the API contract. |
| **HTTP fields** | `Authorization`, `Accept`, `Content-Type`, `If-Match`, `Host` | Authentication info, formats, processing preconditions, and target authority. |
| **Content/body** | `{"quantity":2}` | Data representing the requested **change**. |

`Content-Length: 14` is accurate for the ASCII JSON string `{"quantity":2}` (14 bytes). When content contains Unicode characters or is compressed, length must be calculated in **bytes on the wire**; HTTP libraries usually handle this.

In HTTP/1.1, the first line is the **request-line**, consisting of `method SP request-target SP HTTP-version`. The request-line and headers are separated by CRLF (`\r\n`); a blank line terminates the header section before the body, if any. The block above is a readable representation, not an exact encoding of line-ending bytes in this Markdown file.

```mermaid
flowchart TD
    A[What operation does the client request?] --> B[Method: PATCH]
    B --> C[Which target object? Path: cart-42/items/sku-7]
    C --> D[Additional options? Query: notify=false]
    D --> E[Conditions and metadata? Headers: If-Match, Content-Type...]
    E --> F[Change payload? Body: JSON]
    F --> G[Server reads, checks, and returns HTTP response]
```

A practical rule of thumb: **path/query are components of the target URI**, HTTP fields are **message metadata or directives**, and the body is **the content to be transmitted**. This is a common organizational principle, not a rigid rule dictating that a given business parameter must sit in only one slot across every API.

## 2. Path: identifying resources, context, and hierarchy

The path appears in the URI and in HTTP/1.1 **origin-form** request-targets:

```http
GET /v1/tenants/t-28/orders/o-149 HTTP/1.1
Host: api.example.test

```

The example above has the following path segments:

| Segment | Meaning per example API contract |
|---|---|
| `v1` | API routing version. |
| `tenants` and `t-28` | The tenant collection and the targeted tenant. |
| `orders` and `o-149` | The order collection and the specific order. |

HTTP **does not prescribe** special meaning for `tenants`, `orders`, or `v1`; those are **application conventions**. A path may be a static route, contain resource-identifying variables, or be mapped by a reverse proxy to a different internal path.

### 2.1. When should data go into the path?

Path is suited for information that participates in **the identity or logical location of a resource**:

- `/products/p-42`: a specific product.
- `/users/u-9/orders/o-149`: a specific order within a user's context.
- `/files/reports/2026/summary.pdf`: a document organized by directory path.

Distinguish **resource** from **action**: `GET /orders/o-149` typically reads the order, while `DELETE /orders/o-149` requests deleting the order's link/state per API contract. Same path with different methods expresses different intent. Some APIs provide dedicated action endpoints like `POST /orders/o-149/cancel`; that is a business design decision, not a mandatory HTTP rule.

In multi-tenant systems, `/tenants/t-28/...` helps identify the **requested** tenant, but **does not prove the sender has permission** to access that tenant. The server must authenticate and authorize independently.

### 2.2. Path encoding and consistency

The path is not a place for arbitrary string concatenation. For example, a filename `báo cáo 2026.pdf` must be **percent-encoded** according to URI syntax rather than placing raw spaces in the request-line. With UTF-8, Vietnamese diacritics are encoded into corresponding byte-level percent sequences.

Cases requiring caution:

| String in request target | Interpretation risk |
|---|---|
| `/files/a%2Fb` | `%2F` represents an encoded slash; some systems preserve it while others decode before routing, altering segment boundaries. |
| `/files/a%20b` | `%20` is a space inside path data; never use raw spaces in the request-line. |
| `/docs/Intro` and `/docs/intro` | Do not assume they refer to the same resource; case sensitivity depends on the server. |
| `/api/items` and `/api/items/` | May route differently, redirect, or be treated identically depending on configuration. |
| `/a/../admin` | Dot segments may be normalized; proxy and backend must interpret them consistently. |

To avoid bugs, **encode each path segment using a URI library** rather than concatenating unvalidated values into a path and trying to “fix” the URL with a single string replacement. Double-decoding, or letting proxies and backends normalize differently, can cause path traversal and policy bypasses.

## 3. Query: passing search parameters and options

The query starts after `?` in the URI, typically carrying parameters such as search terms, filters, pagination, and sorting:

```http
GET /v1/products?category=books&page=2&pageSize=20&sort=price HTTP/1.1
Host: api.example.test
Accept: application/json

```

Here **path** is `/v1/products` and **query** is `category=books&page=2&pageSize=20&sort=price`. By common framework convention, the query is split into name/value pairs using `&` and `=`. However, **HTTP/URI does not mandate that every query be a set of key-value pairs**; syntax and meaning are defined by the application.

| Parameter type | Example | Common meaning |
|---|---|---|
| Filter | `?status=paid` | Return only orders with the matching status. |
| Search | `?q=java%20http` | Search by text string. |
| Pagination | `?page=2&pageSize=20` | Select page and page size. |
| Sorting | `?sort=-createdAt` | Sort descending by creation date per API convention. |
| View selection | `?view=compact` | Request a display representation per API contract. |
| Additional behavior | `?dryRun=true` | Simulate processing if the endpoint supports this parameter. |

### 3.1. Do not confuse query with path or fragment

```text
https://shop.example.test/products/p-42?lang=vi&view=short#reviews
                              └─ path ─┘ └─ query ───────┘ └ fragment
```

In HTTP/1.1 origin-form, the client sends:

```http
GET /products/p-42?lang=vi&view=short HTTP/1.1
Host: shop.example.test

```

**Fragment** `#reviews` is used only client-side to jump to a section of a document; fragments **are not sent in the HTTP request-target**. If `#` is query data, it must be encoded, e.g., `%23`.

### 3.2. Percent-encoding and the plus sign

Suppose a user searches for `C++ & Java`. A proper query representation is:

```http
GET /search?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: search.example.test

```

Explanation:

- `%2B` is the percent-encoded `+` character.
- `%20` is a space.
- `%26` is a `&` character belonging to the **data**, not a separator between two parameters.

Some libraries following `application/x-www-form-urlencoded` rules interpret `+` as a space in query parameters. However, this is **not a universal rule for all URI components**. Do not assume `+` means a space in paths or in every query format.

Other cases must be handled per the **API contract**, without guessing:

| Query | Possible interpretations |
|---|---|
| `?tag=java&tag=http` | Two values for the same key, or server picks one value, or rejects the request. |
| `?flag` and `?flag=` | Server may distinguish between omitting `=` and supplying an empty value. |
| `?ids[]=1&ids[]=2` | Convention of certain frameworks; not a standard HTTP array syntax. |
| `?a=1&b=2` and `?b=2&a=1` | May mean the same in the application, but must not be assumed equivalent when signing URLs or forming cache keys. |

### 3.3. Queries live in URLs and are easily logged

Do not put **passwords, access tokens, or secret verification codes** in the query if avoidable. URLs can appear in browser history, monitoring systems, access logs, proxies, screenshots, and shared links. Use an appropriate authentication mechanism, usually the `Authorization` header, over HTTPS. Sensitive headers also require log redaction, yet keeping secrets out of URLs dramatically reduces exposure.

Queries can affect the **cache key**. Two URLs `/products?page=1` and `/products?page=2` normally must be distinguished by caches; conversely, a misconfigured cache that ignores queries can serve the wrong page. Clients should also avoid stuffing huge queries as a substitute for a body, since servers/proxies can reject overly long URIs with `414 URI Too Long`.

## 4. HTTP fields: metadata, conditions, and control information

An **HTTP field** is a name/value pair appearing in the header section of a message (or trailer section when supported). For example:

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
Accept-Language: vi
If-None-Match: "report-v5"
Cache-Control: no-cache

```

**Field names are case-insensitive** per HTTP semantics: `content-type` and `Content-Type` refer to the same field. Field values, however, have their own syntax and semantics and cannot have casing arbitrarily changed or values merged carelessly. Valid field names must obey token syntax; newlines must never be injected into values to create extra fields.

| Category | Typical fields | What are they used to pass? |
|---|---|---|
| Target identification | `Host`, or `:authority` in HTTP/2/3 | Target authority/host; not arbitrary business data. |
| Credentials and state | `Authorization`, `Cookie` | Authentication or session info, processed per authentication scheme. |
| Request content | `Content-Type`, `Content-Encoding`, `Content-Length` | Media type, content coding, and length of submitted content. |
| Response negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` | Representation type, language, and encoding accepted by client in response. |
| Conditions | `If-Match`, `If-None-Match`, `If-Modified-Since` | Process or return content only if resource state meets the condition. |
| Caching | `Cache-Control` | Directives for revalidation and cache handling of the request. |
| Partial requests | `Range`, `If-Range` | Request only a byte range of the representation, if supported by server. |
| Request correlation/tracing | `traceparent` or custom correlation ID | Trace requests across components; does not grant permissions. |
| Application-level deduplication | `Idempotency-Key` if supported by API | Helps server recognize retries of a request per API contract. |

### 4.1. `Content-Type` vs. `Accept`

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 14

{"quantity":2}
```

`Content-Type` tells the server which media type the **incoming body** uses; `Accept` tells the server which media type **the client wants in the response**. Even though both say `application/json` in this example, the two fields serve independent roles.

If the endpoint does not accept the request content's media type, the server may return `415 Unsupported Media Type`. If it cannot generate a response matching `Accept`, it may return `406 Not Acceptable` per content negotiation semantics. Do not assume that sending `Accept: application/json` implies the submitted body is JSON.

### 4.2. Update preconditions and cache reads

Conditional update example:

```http
PATCH /v1/products/p-42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "product-v7"
Content-Length: 14

{"quantity":2}
```

`If-Match` asks the server to apply the change only when the validator (typically a strong ETag) matches the current state; if the precondition fails, the server typically returns `412 Precondition Failed` without performing the requested operation. The **body** describes the change, while the **header** describes the condition under which the change is allowed to happen. ETags do not replace authentication/authorization.

For cache reads:

```http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-v7"

```

If the ETag matches, the server may return `304 Not Modified` instead of resending the representation; if it has changed, it typically returns `200 OK` with new content. This illustrates **headers controlling response behavior** even though the request-target remains the exact same resource.

### 4.3. Do not abuse headers to pass large payloads

HTTP headers are suited for metadata and control information, not large JSON documents, images, or lists of thousands of items. Many servers, proxies, and gateways enforce limits on field/header-block size; oversized fields can be rejected with `431 Request Header Fields Too Large` or policy-specific errors.

Do not repeat header names expecting every server to combine them identically: value-combining rules depend on **each individual field's definition**. Never allow unvalidated user input containing CR/LF into headers, which can cause **header injection**. When complex structures are required, use a body with an explicit media type, or an appropriate standard field if the data is truly metadata.

## 5. Content/body: sending representations and business data

**Request content** is the payload a client sends with a request, commonly called the **request body**. It is the proper location for documents or payloads such as JSON, forms, binaries, images, and files. The body **does not declare its own type**; the server relies on `Content-Type` and the endpoint contract to parse it.

| Media type | Example usage | Notes |
|---|---|---|
| `application/json` | Creating/updating orders, JSON documents | Structured objects, arrays, strings, numbers; server must validate schema. |
| `application/merge-patch+json` | Describing partial edits via JSON Merge Patch | Semantics differ from a JSON object replacing the whole resource. |
| `application/x-www-form-urlencoded` | Sending simple form fields | Form-specific encoding rules, typically `name=...&value=...`. |
| `multipart/form-data` | Forms containing files or multiple parts | Body contains parts separated by `boundary` in `Content-Type`. |
| `text/plain; charset=utf-8` | Plain text | Charset defines how bytes are decoded into characters. |
| `application/octet-stream` | Arbitrary binary data | Exact contents must be agreed upon in the API contract. |

### 5.1. JSON for creating/updating resources

Suppose an API accepts the body:

```json
{
  "sku": "p-42",
  "quantity": 2,
  "deliveryNote": "Giao giờ hành chính"
}
```

The client can send it with `curl`:

```bash
curl --http1.1 -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"p-42","quantity":2,"deliveryNote":"Giao giờ hành chính"}' \
  'http://localhost:8080/v1/orders'
```

In an actual request, the HTTP client computes framing and content length. **Do not calculate `Content-Length` by Unicode character count**; Vietnamese strings can take multiple UTF-8 bytes per character. Syntactically valid JSON still requires schema validation, numeric type checks, field limits, and access control before server processing.

### 5.2. URL-encoded forms

`application/x-www-form-urlencoded` places name/value pairs into the **body**, for example:

```text
name=Nguyen+Van+A&city=Ho+Chi+Minh
```

Under form conventions, spaces are usually encoded as `+`, while literal `+` characters in data must be percent-encoded (such as `%2B`). Non-ASCII characters are encoded per the charset in use; modern applications should use UTF-8 and standard libraries.

Example:

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'name=Nguyen Van A' \
  --data-urlencode 'city=Ho Chi Minh' \
  'http://localhost:8080/v1/registrations'
```

In this example, **`=` and `&` appear inside the form body**; they do not turn the body into a URL query. Similar key-value syntax can appear in both places, yet **the semantics of the location differ**.

### 5.3. Multipart for file uploads

When sending files and metadata in the same request, `multipart/form-data` is typically used:

```bash
curl --http1.1 -i \
  -F 'description=Bao cao hang thang' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/documents'
```

A tool like `curl` generates `Content-Type: multipart/form-data; boundary=...` and a body composed of parts separated by that boundary. The server uses the boundary to parse each part; each part can have its own headers, such as `Content-Disposition` and `Content-Type`. Do not manually specify `Content-Type: multipart/form-data` **without a boundary** when the tool can generate it properly.

Do not blindly trust filenames or media types sent by the client; the server must enforce size limits, inspect content types, and store files safely. The path `./report.pdf` in the command is merely a sample file **on the machine running the command**, not a file included in the project.

### 5.4. Body length, encoding, and framing

Three easily confused concepts:

- `Content-Type`: **what type the content is** (e.g., JSON, PDF).
- `Content-Encoding`: **how the representation is encoded/compressed** (e.g., `gzip`); client/server must know how to decode before interpreting the media type.
- `Content-Length`: **the byte count of the content in the message when this field is used**, not character count, JSON object count, or uncompressed size.

In **HTTP/1.1**, the body can be framed by `Content-Length` or by a transfer coding like `Transfer-Encoding: chunked` according to specific rules. Never send both `Content-Length` and `Transfer-Encoding` in the same HTTP/1.1 message; inconsistent configurations can cause parsing errors or even request smuggling between proxies and backends.

In **HTTP/2 and HTTP/3**, content travels inside protocol DATA frames; HTTP/1.1's `Transfer-Encoding: chunked` is not used. These protocols can still carry `Content-Length` when expressing length is appropriate, and that value must match the actual content byte count.

**Not every request has a body.** `GET` and `HEAD` have no generally defined semantics for request content. HTTP does not syntactically forbid every case of sending content with `GET`, yet many intermediaries do not support it or handle it inconsistently; only use it if there is an explicit agreement with the origin server. `DELETE` likewise has no generally defined request content semantics. For large or complex payloads, APIs typically design a `POST` operation or another suitable method rather than forcing a body into `GET`.

## 6. Choosing data locations: an API design example

Suppose a sales system needs to view, search, and create orders. Let us separate **identifiers**, **query options**, **metadata**, and **data to create**:

| Requirement | Appropriate location | Example |
|---|---|---|
| Select a specific order | Path | `GET /v1/orders/o-149` |
| Filter by status | Query | `GET /v1/orders?status=paid` |
| Pagination | Query | `GET /v1/orders?page=2&pageSize=20` |
| Specify response format | Header | `Accept: application/json` |
| Send authentication credentials | Header | `Authorization: Bearer ...` |
| Require matching current version on update | Header | `If-Match: "order-v7"` |
| Payload for creating a new order | Body | `{"customerId":"u-9","items":[...]}` |
| Send file attachment | Multipart body | `multipart/form-data` |
| Request no representation if unchanged | Header | `If-None-Match: "order-v7"` |

### 6.1. Reading orders with filtering and representation negotiation

```http
GET /v1/orders?status=paid&page=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Authorization: Bearer TOKEN_REDACTED

```

- `/v1/orders` selects the order resource collection; `status=paid&page=2` are API query parameters.
- `Accept: application/json` asks for a JSON representation; `Accept-Language: vi` states a language preference if the server supports it.
- `Authorization` sends credentials; it **does not replace** permission checks for reading those orders.
- No body is needed for this standard read operation.

If the server uses headers such as `Accept-Language` to select a cacheable variant, the response can use `Vary: Accept-Language` so caches know which request headers affect the representation. `Vary` is a **response field**, not a query parameter.

### 6.2. Conditional order modification

```http
PATCH /v1/orders/o-149?notifyCustomer=true HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "order-v7"
Content-Length: 14

{"quantity":2}
```

This is a **request structure example**: suppose the endpoint allows updating the `quantity` property using JSON Merge Patch. The path selects the order, the query selects notification behavior, `If-Match` protects against overwriting a changed version, and the body describes the modification. If the current ETag differs from `"order-v7"`, the server can return `412 Precondition Failed`. If the body violates the schema or business rules, the server returns an appropriate error instead of guessing data. How the API defines `notifyCustomer` and `quantity` is an application contract, not standard HTTP keywords.

### 6.3. Does the same parameter name in multiple locations mean the same thing?

Suppose an API receives both:

```text
PATCH /v1/orders/o-149?status=paid
Content-Type: application/json

{"status":"cancelled"}
```

**There is no universal HTTP rule** deciding whether `status=paid` in the query or `"status":"cancelled"` in the body wins. An application must clearly document accepted input sources, precedence rules, or reject conflicting values. Avoid defining the same business parameter in multiple locations if combining them creates ambiguity. The server must also validate **each input source** and never assume header data is safer than query or body data.

## 7. Do HTTP/2 and HTTP/3 change where data is carried?

**The semantics do not change**, though on-the-wire packaging differs from HTTP/1.1. A standard HTTP/2/3 request can be logically represented as:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /v1/orders?validateOnly=true
authorization: Bearer TOKEN_REDACTED
content-type: application/json
accept: application/json

DATA: {"quantity":2}
```

This **is not a wire dump**: HTTP/2 uses framing and HPACK, while HTTP/3 uses QUIC and QPACK. The pseudo-headers `:method`, `:scheme`, `:authority`, `:path` provide the components corresponding to method, scheme, authority, and path/query; content resides in DATA frames. Regular headers in HTTP/2/3 are lowercase, and connection-specific headers like `Connection` are not forwarded verbatim as in HTTP/1.1.

When diagnosing issues at an HTTP/2-to-HTTP/1.1 gateway, verify that the gateway preserves **the same method, target URI, meaningful HTTP fields, and body**. Bugs often come from choosing the wrong `:authority`/`Host`, dropping the query, altering encoding, or mis-framing the body.

## 8. Common errors when passing data

| Symptom | What to check | Possible response |
|---|---|---|
| URI too long from stuffing large data into query | Request-target size, proxy/server limits | `414 URI Too Long` |
| Headers contain oversized tokens or metadata | Header field sizes, gateway policy | `431 Request Header Fields Too Large` |
| Body lacks framing when server requires length | `Content-Length`/`Transfer-Encoding`, HTTP version | `411 Length Required` or appropriate protocol error |
| Body exceeds application limit | Content size, upload policy | `413 Content Too Large` |
| Wrong request media type | `Content-Type` and content coding | `415 Unsupported Media Type` |
| Response does not match client-accepted types | `Accept`, variants supported by server | `406 Not Acceptable` |
| Malformed JSON or invalid request | Parser, encoding, request framing | `400 Bad Request` |
| Syntactically valid body violates data rules | Schema, business constraints | `422 Unprocessable Content` or appropriate application error |
| Updating data with stale ETag | `If-Match`, current state | `412 Precondition Failed` |
| Resource does not exist at requested route | Path, authority, method, proxy rewrite | `404 Not Found` (or other routing error) |

Status codes help narrow down the cause, **not prove a single root cause**. For instance, `400` can come from Host, URI, or body framing; `404` can come from a wrong route or a policy concealing resource existence. With DNS, TLS, or timeout failures, the client may **receive no HTTP response at all**.

### 8.1. Payload format mismatch

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 14

name=An&age=20
```

The header declares JSON while the actual body looks like a URL-encoded form. The server should not silently guess the format; the client must align `Content-Type` with the actual bytes sent. The snippet illustrates **both media-type and length considerations**: the ASCII string `name=An&age=20` happens to be **14 bytes**, so `Content-Length` coincidentally matches; the primary error is that the body is not JSON.

### 8.2. Data in the right location is still untrusted

Putting `orderId` in the path, `sort` in the query, `Authorization` in a header, and JSON in the body **does not automatically ensure safety**. The server still must:

1. Validate schema, types, length limits, and allowlists for inputs.
2. Check authorization for **resource identifiers** in the path or body.
3. Avoid turning input into filesystem paths, SQL queries, or outbound service URLs without validation.
4. Redact or avoid writing access tokens, cookies, personal data, and sensitive bodies into logs.
5. Configure caching properly according to target URI, variant-selecting headers, and privacy policies.
6. Handle URI/header/body parsing consistently across proxy, WAF, and backend; discrepancies can create request smuggling or cache poisoning vulnerabilities.

## 9. Practice with `curl`

The commands below target a test API you control at `http://localhost:8080`. A running server is not required to understand the syntax; if executed against a real server, endpoints and response statuses depend on the test application.

### 9.1. Query encoded by tool library

```bash
curl --http1.1 -i -v --get \
  --data-urlencode 'q=C++ & Java' \
  --data-urlencode 'page=2' \
  'http://localhost:8080/v1/products'
```

Depending on client encoding, the request-target holds the appropriate query string for the transmitted data. Inspect the request-line in the verbose trace and verify the server receives the literal meaning `C++ & Java` rather than turning `+` into spaces or splitting on `&`.

### 9.2. JSON in the body and metadata in headers

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"p-42","quantity":2}' \
  'http://localhost:8080/v1/orders'
```

`curl` defaults to `POST` with `--data-binary` and automatically computes the necessary framing. The body is JSON; `Content-Type` describes the payload, and `Accept` specifies the desired response format. Do not specify `Content-Length` manually.

### 9.3. Conditional PATCH

```bash
curl --http1.1 -i -v \
  -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "item-v3"' \
  --data-binary '{"quantity":2}' \
  'http://localhost:8080/v1/carts/cart-42/items/sku-7?notify=false'
```

Check server logs to see the path selecting the item, query selecting notification behavior, `If-Match` acting as a precondition, and the body containing the edit. Never run commands against a production API without authorization to modify data.

### 9.4. Inspecting all four components when debugging

`curl -v` is useful for reading the method, request-target, headers, and body in the trace, though not every protocol uses a text request-line; with HTTP/2/3, the trace may display pseudo-headers in a readable format. When sharing error traces, always share a version with **tokens, cookies, personal data, and sensitive bodies removed**.

## 10. Self-check exercises

### Exercise 1 — Classify each data location

```http
POST /v1/users/u-9/avatars?replace=true HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: image/png
Accept: application/json

[binary image bytes]
```

Classify `u-9`, `replace=true`, `Authorization`, `Content-Type`, `Accept`, and the image bytes. The message above illustrates **the logical components**; for real HTTP/1.1 transmission, the client must also frame the body properly, typically using `Content-Length`.

**Answer:** `u-9` is in the path to select the user; `replace=true` is in the query to choose behavior per the API contract; `Authorization` is an authentication header; `Content-Type: image/png` describes the PNG image body; `Accept: application/json` specifies the response type the client expects; the image bytes reside in the body.

### Exercise 2 — Fixing a request with sensitive data

```http
GET /v1/accounts/a-42?access_token=secret123 HTTP/1.1
Host: api.example.test

```

What needs improvement?

**Answer:** Do not pass access tokens in the query. Using the mechanism supported by the API, pass `Authorization: Bearer TOKEN_REDACTED` over HTTPS. The path still selects the account, yet the backend must verify that the user/token is authorized to read account `a-42`. Redact sensitive URLs and headers in logs.

### Exercise 3 — Distinguishing sent and received data types

A client wants to **send JSON** and **receive PDF**. Where should each media type be placed?

**Answer:** Send `Content-Type: application/json` to describe the body and `Accept: application/pdf` to request a PDF representation in the response. The endpoint must support that combination; otherwise `415` or `406` may result depending on whether the issue is the request content type or the negotiated response.

### Exercise 4 — Query with two values for the same key

```http
GET /v1/products?tag=java&tag=http HTTP/1.1
Host: api.example.test

```

Must the server interpret this as filtering by **both tags**?

**Answer:** No. HTTP defines the query only as a component of the target URI and does not standardize how repeated keys are handled. The API must specify whether it accepts a list, picks one value, or returns an error; clients should not assume behavior based on another framework.

### Exercise 5 — Where does the ETag go?

A client read `/v1/products/p-42` with ETag `"p42-v4"`. The client wants to change the price, but only if the resource has not been modified since it was read. Where should the ETag, new price, and product ID be placed?

**Answer:** Product ID in the path (`/v1/products/p-42`), validator in the `If-Match: "p42-v4"` header, and the new price in the body with an appropriate media type (e.g., JSON Merge Patch). If the precondition fails, the server typically returns `412 Precondition Failed`.

### Exercise 6 — Content-Length and Unicode

A client sends JSON containing the name `Đà Nẵng` and computes `Content-Length` from the displayed character count. Is that approach correct?

**Answer:** No. `Content-Length` is the **byte count** of the transmitted content. With UTF-8, certain Vietnamese characters occupy multiple bytes. Let the HTTP library calculate length from the encoded data or use valid protocol framing.

## Key Takeaways

**Path** answers “which resource?”, **query** adds search parameters/options, **HTTP fields** carry metadata and processing conditions, and **body** carries the data to transmit. Method indicates “what to do?” and authority identifies “on which server?”. No location inherently makes input trustworthy; the server must always validate syntax, permissions, and the API contract.

When inspecting a failing request, read in order: **method → target URI (scheme, authority, path, query) → HTTP fields → content/body → response status**. This reading order remains the same across HTTP/1.1, HTTP/2, and HTTP/3 even though on-the-wire packaging changes.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: URI, fields, content, conditional requests, status codes); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9111 (*HTTP Caching*); RFC 3986 (*URI Generic Syntax*); RFC 7578 (*multipart/form-data*); RFC 7396 (*JSON Merge Patch*); RFC 9113 (*HTTP/2*) and RFC 9114 (*HTTP/3*).
