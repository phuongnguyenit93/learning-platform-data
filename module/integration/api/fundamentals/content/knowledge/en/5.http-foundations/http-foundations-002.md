# Distinguishing URL, URI, Endpoint, and Base URL

## 1. Four Concepts That Often Appear in the Same API Call

In system integration, we often hear phrases like "get the API URL", "call the create-order endpoint", "switch the base URL to the test environment", or "write the URI in the documentation". These phrases are related, but **they do not refer to the same concept**. Distinguishing them properly helps two engineering teams align on the access target, resource, operation, relative paths, and multi-environment deployment.

Consider an order management system:

```text
Base URL:        https://api.shop.example/v1
Path:            /orders/ORD-1042
Full URL:        https://api.shop.example/v1/orders/ORD-1042
Read endpoint:   GET    /orders/{orderId}
Update endpoint: PATCH  /orders/{orderId}
```

The read and update endpoints can share **the same resource URL**, yet have different **HTTP methods** and processing contracts. `https://api.shop.example/v1` is the prefix used to construct endpoint URLs in this example. The full URL is also a URI under the common classification of RFC 3986.

| Term | Primary Role | Example | Helpful Identifying Question |
| --- | --- | --- | --- |
| **URI** (*Uniform Resource Identifier*) | Identifies a resource according to standard syntax. | `https://api.shop.example/v1/orders/ORD-1042`, `urn:isbn:9780131103627` | "How is this resource identifier represented?" |
| **URL** (*Uniform Resource Locator*) | A URI that specifies the location/means to access a resource, typically via a scheme like HTTPS. | `https://api.shop.example/v1/orders/ORD-1042` | "Which address is used to access it?" |
| **Endpoint** | A communication point/capability exposed by a service; in HTTP API docs, typically identified by **method + path** within a server's scope. | `GET /orders/{orderId}` on server `/v1` | "Which operation does the client invoke under the API contract?" |
| **Base URL** | A base address/common prefix used to construct concrete URLs or resolve relative URLs. | `https://api.shop.example/v1` | "Where do API calls start from?" |

**Note on terminology:** "endpoint" is sometimes used to refer to a full URL, such as "payment webhook endpoint URL". In API design documentation, explicitly state **method, path, base URL, and behavior description** to avoid arguing over a single word.

## 2. URI: The Broadest Concept

According to [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986), a URI is a sequence of characters used to identify a resource. The generic syntax is:

```text
scheme ":" hier-part [ "?" query ] [ "#" fragment ]
```

A typical HTTP(S) URI looks like:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?expand=items#details
└─┬─┘   └──────────┬─────────┘└──────────┬─────────┘└──────┬──────┘└──┬──┘
scheme           authority             path             query       fragment
```

The components have distinct roles:

- **Scheme** (`https`): specifies the access mechanism/interpretation of the URI.
- **Authority** (`api.shop.example:8443`): contains the host and port (if specified), identifying the network target.
- **Path** (`/v1/orders/ORD-1042`): path according to server conventions, usually identifying a resource or group of resources.
- **Query** (`expand=items`): passes additional parameters according to rules published by the service.
- **Fragment** (`details`): references a part of the representation on the client side; the fragment **is not sent in the HTTP request target**.

Not every URI is a web-accessible URL:

```text
urn:isbn:9780131103627
mailto:support@example.org
https://api.shop.example/v1/orders
```

`urn:` primarily identifies within a namespace; `mailto:` is used differently from HTTPS. They still belong to the URI syntax family. A URI can identify a resource without pointing directly to an HTTP server to which requests can be sent.

A common point of confusion: `/v1/orders/ORD-1042` is a **relative URI reference**, not an absolute URI with a scheme. It needs a base URI to resolve into an absolute address. Docs that list only paths implicitly rely on a published server or base URL.

## 3. URL: An Address Indicating Where and How to Access

URL is the term commonly used for a resource address that can be accessed by a specific mechanism, such as HTTPS:

```text
https://api.shop.example/v1/orders/ORD-1042?expand=items
```

Here, the scheme and authority tell the client to use HTTPS to reach a specific host, while the path and query indicate the resource and request parameters. In common RFC 3986 usage, a URL is a subset of URIs; **not every URI is an HTTP URL**.

In web applications, the `URL` and `URLSearchParams` APIs follow the [WHATWG URL Standard](https://url.spec.whatwg.org/), which defines browser-specific parsing and normalization rules. Therefore, in practice, delegate URL parsing to your runtime's **standard URL library**, rather than splitting strings manually on `:` or `/`.

For instance, the following URLs should not be treated as having the same effect without understanding the server contract:

```text
https://api.shop.example/v1/orders
https://api.shop.example/v1/orders/
https://api.shop.example/v1/Orders
https://api.shop.example/v1/orders?status=paid
```

Paths with a trailing slash or different casing can be routed differently; queries can change representation content, filter results, or cache keys. Conversely, a URL may include a fragment such as `#overview`, but the fragment does not become a backend processing parameter.

**A URL alone is not enough to describe a complete API call.** The client also needs to know the method, headers, request body, authentication mechanism, response type, and error handling.

## 4. Endpoint: An Operation or Communication Point in the API Contract

In HTTP APIs, a useful and accurate way to describe an endpoint in documentation is **HTTP method + path template**, understood within the scope of a server or base URL. For example:

| Endpoint in Docs | Example URL | Meaning Under Assumed Contract |
| --- | --- | --- |
| `GET /orders` | `https://api.shop.example/v1/orders` | List orders, potentially supporting filtering/pagination. |
| `POST /orders` | `https://api.shop.example/v1/orders` | Create an order. |
| `GET /orders/{orderId}` | `https://api.shop.example/v1/orders/ORD-1042` | Read a single order. |
| `PATCH /orders/{orderId}` | `https://api.shop.example/v1/orders/ORD-1042` | Partially update an order. |
| `DELETE /orders/{orderId}` | `https://api.shop.example/v1/orders/ORD-1042` | Request deletion of an order, if business rules allow. |

The `{orderId}` segment is a **path parameter in a documentation template**, not a literal string sent during an actual call. The client replaces it with an appropriately encoded value, such as `ORD-1042`.

An example request and response for the read endpoint:

```http
GET /v1/orders/ORD-1042?expand=items HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
```

On the same path, if the API supports `PATCH`, the request will have a different method and potentially a different body and headers. Same URL does not mean same **behavior**.

An endpoint can be described more completely by:

1. Method, path template, and business purpose.
2. Path/query parameters, headers, and authentication requirements.
3. Request body schema, HTTP statuses, and response schemas.
4. Error rules, idempotency, rate limits, pagination, or timeouts when relevant.

**Endpoint and resource** are also not strictly synonymous: `/orders/ORD-1042` may identify the order resource; `GET` and `PATCH` are the operations permitted on that resource. An RPC-style application over HTTP might have an endpoint like `POST /payments/authorize`; this design requires clearly documenting the semantics of the operation, not just the path name.

## 5. Base URL: The Base Address for Joining or Resolving Paths

The base URL usually groups the parts repeated across many endpoints: **scheme + authority**, and sometimes an API **path prefix**, such as `/v1`.

```text
Production base URL:  https://api.shop.example/v1
Sandbox base URL:     https://sandbox-api.shop.example/v1

Endpoint:             GET /orders/{orderId}
Actual URL:           https://api.shop.example/v1/orders/ORD-1042
```

In API documentation, this notation means **joining the base URL and the endpoint path template according to the published convention**. The base URL enables switching environments without redefining every endpoint. A base URL can also vary by region (`https://eu-api...`), version (`/v2`), or gateway.

The base URL is not necessarily a standalone business endpoint: sending `GET https://api.shop.example/v1` might return service info, redirect, or return `404`, depending on the server. Do not infer that having a base URL implies a `GET /v1` operation exists.

### 5.1. Contract-Based Path Joining Differs from Relative URL Resolution

This is an important programming pitfall. Consider the base URL:

```text
https://api.shop.example/v1
```

The following JavaScript expressions do **not** yield the same result:

```javascript
new URL("orders", "https://api.shop.example/v1").href;
// https://api.shop.example/orders

new URL("orders", "https://api.shop.example/v1/").href;
// https://api.shop.example/v1/orders

new URL("/orders", "https://api.shop.example/v1/").href;
// https://api.shop.example/orders

new URL("../orders", "https://api.shop.example/v1/").href;
// https://api.shop.example/orders
```

Explanation:

- A base URL **without a trailing `/`** is treated as having a final segment like a resource/file name. The relative URI `orders` **replaces** `v1`.
- A base URL **with a trailing `/`** is treated as a base directory. The relative URI `orders` is appended after `/v1/`.
- A URI reference starting with `/` points to the **root path of the host**, so it drops the `/v1/` prefix.
- `..` moves up one path level, also dropping `/v1/` in this example.

Specifications such as OpenAPI express endpoint paths using **OpenAPI's own concatenation rules**, whereas `new URL(relative, base)` follows the relative URI/URL resolution algorithm. Know which mechanism you are using; do not mix the two and assume `/v1` will always be preserved.

### 5.2. A More Reliable Way to Build URLs in Clients

When an application chooses a base URL with a trailing `/` and uses relative paths without a leading `/`, it can safely construct URLs using the URL object:

```javascript
const baseUrl = "https://api.shop.example/v1/";
const orderId = "ORD-1042";

const url = new URL(`orders/${encodeURIComponent(orderId)}`, baseUrl);
url.searchParams.set("expand", "items");

console.log(url.href);
// https://api.shop.example/v1/orders/ORD-1042?expand=items
```

If the ID comes from an external source, you must know which characters the path contract accepts. `encodeURIComponent` encodes data for a single segment, but some proxies/backends have special policies for encoded slashes (`%2F`). For IDs that might contain delimiter characters, it is sometimes better to choose a path-safe identifier or design the API so ambiguity cannot occur.

Avoid building queries via string concatenation because `&`, `#`, `+`, spaces, and Unicode characters can alter parsing. `URLSearchParams` encodes according to form URL-encoded rules; for example, spaces may become `+` and literal `+` signs in values become `%2B`.

## 6. Putting the Four Concepts on One Request Map

```mermaid
flowchart TB
    B[Base URL: https://api.shop.example/v1] --> U[Full URL: https://api.shop.example/v1/orders/ORD-1042]
    P[Path: /orders/ORD-1042] --> U
    U --> I[URI: resource identifier in URI syntax]
    E1[Endpoint: GET /orders/{orderId}] --> U
    E2[Endpoint: PATCH /orders/{orderId}] --> U
    E1 --> R1[Read order]
    E2 --> R2[Update order]
```

The diagram illustrates **one resource URL used by multiple endpoint operations**. Operations are defined in the API contract of the same service; knowing a URL does not mean you can arbitrarily call any HTTP method on it.

One more point: queries are added to the URL when making a specific call, such as:

```text
GET https://api.shop.example/v1/orders?status=paid&page=2
```

This is still a call to the `GET /orders` endpoint with query parameters. Whether `status` and `page` values are valid, what their defaults are, and how they affect results and caching must be defined by the **endpoint contract**. A fragment like `#page=2` does not replace a query because fragments are not sent to the server in the HTTP request target.

## 7. How OpenAPI Documentation Represents Servers and Endpoints

Minimal OpenAPI 3.1 example (illustrative data):

```yaml
openapi: 3.1.0
info:
  title: Shop Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
    description: Production
  - url: https://sandbox-api.shop.example/v1
    description: Sandbox
paths:
  /orders:
    get:
      summary: List orders
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [paid, pending]
      responses:
        '200':
          description: List of orders
    post:
      summary: Create order
      responses:
        '201':
          description: Order created
  /orders/{orderId}:
    get:
      summary: Read order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order details
        '404':
          description: Order not found
```

In the example above:

- `servers[].url` describes the **server URL**, commonly used by teams as the base URL.
- `paths` defines path templates following the server prefix; `get` and `post` define individual HTTP **operations**.
- `parameters` specifies whether a parameter lives in `path` or `query`; parameter names and types are part of the contract.
- `responses` specifies expected outcomes, helping the client understand how to handle them.

With `servers[].url = https://api.shop.example/v1`, the path `/orders/{orderId}` is resolved under OpenAPI rules to the endpoint URL `https://api.shop.example/v1/orders/{orderId}` before substituting `orderId`. Distinguish interpreting an OpenAPI specification from running `new URL('/orders/...', base)` in JavaScript; the latter resolves from the host root and drops `/v1`.

If a company uses an API gateway to map `/v1/orders` to an internal service at `/orders`, that mapping belongs to **routing configuration**. External partners should still see a consistent base URL and endpoints matching the published contract.

## 8. Typical Integration Scenarios

### 8.1. Switching from Sandbox to Production

```text
Sandbox:     https://sandbox-api.shop.example/v1/orders
Production:  https://api.shop.example/v1/orders
```

The two URLs share the same path but have **different authorities** and may lead to different datasets, accounts, authentication keys, or network policies. Configure the base URL per environment alongside the corresponding credentials. Do not assume that changing only the host guarantees identical behavior and data across both environments.

### 8.2. API Versioning

```text
https://api.shop.example/v1/orders
https://api.shop.example/v2/orders
```

Here, the version sits in the **path prefix** of the base URL, not as a new scheme. This is one approach to versioning, not a mandatory requirement of URIs or HTTP. Some APIs choose headers or other methods; what matters is that documentation clearly states compatibility conditions and support timelines.

### 8.3. Webhook Callback URL

```text
Callback URL: https://partner.example.org/webhooks/order-status
```

The partner provides the URL where they receive events. To describe a **webhook endpoint** completely, the contract also needs the method used (e.g., `POST`), payload schema, verification signature, response expectations, retry rules, and idempotency requirements. The callback URL alone does not specify how the server will authenticate events.

### 8.4. Same Host, Multiple APIs

```text
https://api.example.org/catalog/v1/products
https://api.example.org/billing/v1/invoices
```

Two APIs share the same host yet have **different base URLs**: `/catalog/v1` and `/billing/v1`. Knowing only the domain `api.example.org` is insufficient to construct the right URL. If an SDK prepends the wrong prefix, requests may hit a different route or return `404`.

## 9. Common Confusions and How to Prevent Them

| Scenario | Cause | Prevention |
| --- | --- | --- |
| Calling `new URL('/orders', 'https://api.example.org/v1/')` and losing `/v1` | Paths starting with `/` always resolve from the host root in relative URL resolution. | Use `'orders'` with a trailing-slash base URL, or follow the SDK's joining mechanism. |
| Treating `GET /orders` and `POST /orders` as the same operation | Comparing only the URL and ignoring the HTTP method. | Document each operation clearly with method, parameters, body, and responses. |
| Putting `#page=2` in the URL expecting backend pagination | Fragments are not sent in the HTTP request target. | Use `?page=2` or a cursor per the contract. |
| Appending an access token as `?token=...` | URLs easily leak into browser history, access logs, proxy logs, or telemetry. | Use an appropriate authentication header over HTTPS; keep secrets out of URLs. |
| Concatenating `base + path` creating `//` or missing `/` | Failing to specify prefixes, leading/trailing `/`, and joining rules clearly. | Use a consistent URI resolver or SDK; validate generated URLs. |
| Allowing the server to fetch any arbitrary client-supplied URL | External URLs can target internal IPs, metadata services, or unsafe redirects (SSRF). | Parse URLs, restrict scheme/host/port and target addresses; validate redirects and DNS per policy. |
| Changing `/v1` to `/v2` without checking clients | Changing the version in the base URL can alter endpoints and schemas. | Manage compatibility, migration guides, and contract tests between parties. |

These rules directly relate to the **security, reliability, performance, and compatibility** of an integrated system. A wrong base URL can send requests to the wrong environment; wrong path joining causes routing errors; wrong queries affect filter results and caching; wrong endpoint invocation can create or modify data unintentionally.

### 9.1. Safe URL Parsing Instead of String Prefix Matching

Suppose a server is only allowed to fetch partner resources at `partner.example.org`. The following code is **not safe enough**:

```javascript
const allowed = rawUrl.startsWith("https://partner.example.org");
// Might accept https://partner.example.org.evil.example/path
```

The proper approach is to parse the URL and compare components:

```javascript
const target = new URL(rawUrl);
const validOrigin = target.protocol === "https:" &&
  target.hostname === "partner.example.org" &&
  (target.port === "" || target.port === "443");

if (!validOrigin) {
  throw new Error("URL target is not allowed");
}
```

This is only an **origin validation example**, not a complete SSRF defense mechanism. When a server actually fetches externally supplied URLs, it must also handle DNS resolution, internal IPs, redirects, and network policies. A URL indicates an address; the system must still check whether that destination is **permitted to be accessed**.

## 10. API Documentation Conventions to Agree On Early

When writing a contract for integration partners, include complete information as follows:

| Documentation Item | Published Example |
| --- | --- |
| Production Base URL | `https://api.shop.example/v1` |
| Sandbox Base URL | `https://sandbox-api.shop.example/v1` |
| Endpoint | `GET /orders/{orderId}` |
| Path parameter | `orderId`: string, required, e.g., `ORD-1042` |
| Query parameter | `expand`: optional, value `items` |
| Authentication | `Authorization: Bearer <token>` over HTTPS |
| Request/response | HTTP method, headers, JSON schema, HTTP statuses, and business error codes |
| Compatibility | Versioning conventions, breaking-change rules, support windows |

Beyond the items above, specify **URL construction rules** in SDKs or code samples: whether the base URL has a trailing `/`, whether endpoint paths have a leading `/`, and which layer handles path/query encoding. These seemingly minor details frequently cause bugs across different reverse proxies, load balancers, API gateways, and HTTP libraries.

## 11. Practice Exercises

**Exercise 1.** A system provides `https://api.shop.example/v1`, `GET /customers/{customerId}`, and `POST /customers`. Identify the base URL, the two endpoints, and the actual URL to read customer `C-07`. Do the two endpoints necessarily have to use two different hosts?

**Exercise 2.** A developer runs the following code and gets a URL missing `/v1`. Explain why and fix it:

```javascript
new URL("/orders/ORD-1042", "https://api.shop.example/v1/").href;
```

**Exercise 3.** Is the following statement true? "When sending `GET https://api.shop.example/v1/orders?status=paid#section`, the server receives the `section` fragment and uses it to filter data."

**Exercise 4.** Why is publishing only `https://api.shop.example/v1/orders` without specifying the HTTP method, query parameters, authentication headers, and response schema insufficient as an API contract?

<details>
<summary>Reference Answers</summary>

1. The base URL is `https://api.shop.example/v1`. The two endpoints are `GET /customers/{customerId}` and `POST /customers`. The URL to read `C-07` is `https://api.shop.example/v1/customers/C-07`. They can share the same host and the same base URL.
2. `'/orders/ORD-1042'` is a host-root-relative path, so it discards `/v1/`. With a base URL ending in `/`, use `new URL('orders/ORD-1042', 'https://api.shop.example/v1/')` to preserve the `/v1/` prefix.
3. False. The `section` fragment is not sent in the HTTP request target. The server receives the path `/v1/orders` and query `status=paid`.
4. One URL can serve multiple operations; without a method, it is unclear which actions are supported; without schemas and error/auth rules, clients cannot call the API or handle responses safely and reliably.

</details>

## 12. References and Key Takeaways

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI definition, components, and relative reference resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): resource semantics, HTTP methods, target URI, and HTTPS.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, request target, and HTTP/1.1 message syntax.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and normalization algorithms, `URL`, and `URLSearchParams`.
- [OpenAPI Specification 3.1 — Server Object and Paths Object](https://spec.openapis.org/oas/v3.1.0.html): how servers, paths, and operations are described in an API contract.

When reading documentation or debugging an integration, clearly identify: **which URI/URL identifies and accesses the resource, which base URL applies, and which endpoint is being called according to its specific method and contract**. Answering these three points accurately is the foundation for designing and implementing consistent inter-system API communication.
