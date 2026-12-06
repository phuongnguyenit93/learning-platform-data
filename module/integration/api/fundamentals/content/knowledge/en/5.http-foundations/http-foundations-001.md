# URI Structure and the Roles of Scheme, Authority, Path, Query, and Fragment

## 1. Why Do API Designers Need to Understand URIs?

In system integration, one party needs to point to the **resource or communication target** that the other party will access. A URI (*Uniform Resource Identifier*) provides a way to represent that identifier using a consistent syntax. For HTTP APIs, URIs appear in endpoint documentation, links between resources, client requests, routing mechanisms, caches, request signatures, and access logs.

Consider the illustrative address:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?fields=id%2Ctotal&expand=items#payment
└─┬─┘   └──────────┬─────────┘└──────────┬───────────┘└─────────┬──────────────┘└──┬───┘
scheme           authority             path                  query                 fragment
```

| Component | Value in Example | What Question Does It Answer? |
| --- | --- | --- |
| **Scheme** | `https` | Which access mechanism is used? |
| **Authority** | `api.shop.example:8443` | Which network target receives the request? |
| **Path** | `/v1/orders/ORD-1042` | Which resource/path identifier on that target? |
| **Query** | `fields=id%2Ctotal&expand=items` | Which additional parameters does the client pass? |
| **Fragment** | `payment` | Which part of the representation does the client reference? |

`api.shop.example` and `ORD-1042` are illustrative data only. In a real application, **the client sends the path and query to the API**, while the fragment is handled on the client side and **is not included in the HTTP request target**.

## 2. General Syntax: Not Every URI Looks Like a Web URL

According to RFC 3986, the generic form of a URI is:

```abnf
URI = scheme ":" hier-part [ "?" query ] [ "#" fragment ]
```

For common HTTP(S) URIs, this can be read as:

```text
scheme://[userinfo@]host[:port]/path?query#fragment
```

The characters `:`, `//`, `/`, `?`, `#`, and `@` in their appropriate positions serve as **syntax delimiters**. The example above helps read HTTP(S) URIs, but it is not a mandatory template for all URIs. `mailto:help@example.org` or `urn:isbn:9780131103627` are URIs without the `//host` structure found in HTTP(S).

Distinguish two terms often used together in technical documentation:

- **URI**: a string identifying a resource according to the generic syntax.
- **URL** (*Uniform Resource Locator*): a common term for a URI that indicates how or where to access a resource, such as `https://api.example.org/v1/orders`.

In HTTP API design, saying "endpoint URL" is often suitable for communication, while understanding **URI components** helps analyze things more precisely. A string like `/v1/orders?limit=10` is a **relative URI reference**; it needs a base URI to fully determine its scheme and authority.

## 3. Scheme: Determining How to Interpret and Access

The scheme is the part before the first `:` character. It determines the rules for interpreting the rest of the URI and is usually associated with the access method.

| Example | Integration Meaning |
| --- | --- |
| `http://api.example.org/orders` | HTTP; does not inherently provide TLS protection. |
| `https://api.example.org/orders` | HTTP over a TLS-secured connection; usually the standard choice for APIs over a network. |
| `mailto:support@example.org` | A URI with the `mailto` scheme, not an HTTP endpoint. |

For HTTP(S), the default port is usually **80** for `http` and **443** for `https`; a different port can be specified using `:port`. `https://api.example.org:8443/...` still uses HTTPS, but targets port 8443.

Point to remember: `https` does not describe whether an endpoint returns JSON, uses GET or POST, or requires authentication via a specific method. Those belong to the **API contract** and the HTTP request. At the same time, using HTTPS does not replace authorization checks or application authentication.

## 4. Authority: Identifying the Communication Target

For URI forms with `//`, the authority is the part after `//` and before the next `/`, `?`, or `#`. Generic form:

```text
[userinfo@]host[:port]
```

In HTTP(S) APIs, **host** is commonly used, optionally with **port**:

| Authority Example | Host | Port |
| --- | --- | --- |
| `api.example.org` | `api.example.org` | Default for the scheme |
| `api.example.org:8443` | `api.example.org` | `8443` |
| `[2001:db8::10]:8080` | `2001:db8::10` (IPv6) | `8080` |

Square brackets around IPv6 addresses distinguish the `:` characters inside the IPv6 address from the `:` preceding the port. The host can be a domain name, an IP address, or a name represented according to the corresponding URI/URL rules. HTTP hosts are generally case-insensitive; **paths must not automatically be assumed case-insensitive**.

`userinfo@` exists in generic URI syntax, but **usernames, passwords, or tokens should not be embedded in HTTP(S) URLs**. Beyond the risk of secret exposure, this notation can also cause confusion about the actual host:

```text
https://trusted.example@evil.example/v1/orders
        └─ userinfo ─┘└─ host ──┘
```

Here, the host is `evil.example`, not `trusted.example`. When an API receives an external URL (such as a callback URL or a URL to fetch data from), it must parse the URL using a standard library and validate the scheme, host, port, and destination policy, rather than scanning strings with `contains` or `startsWith`.

**API Design:** The authority usually identifies the environment and service (`api.example.org`, `sandbox-api.example.org`); clients should not be forced to assemble the host from untrusted data.

## 5. Path: Resource Identification and Hierarchical Structure

The path represents a location according to the service's conventions. For example:

```text
/v1/orders                 # orders collection
/v1/orders/ORD-1042        # a single order
/v1/orders/ORD-1042/items  # line items of the order
```

In REST or resource-oriented APIs, paths typically use **plural nouns** for collections and an identifier for an item. However, URI RFCs do not mandate that `/orders` must be a collection or `/orders/42` must be a single record: that is a choice of the API contract.

A few details can affect real-world behavior:

- `/v1/orders` and `/v1/orders/` are two syntactically distinct paths; a server may handle them identically, redirect, or route them differently.
- `/Orders/42` and `/orders/42` must not be assumed equivalent by default. Design a consistent convention to avoid bugs across clients, proxies, and caches.
- A path segment containing dynamic data (order code, filename, external ID) needs to be **encoded as a single segment**. If an ID contains `/`, concatenating the ID directly into the path can create an unintended extra path level.
- `.` and `..` have meaning when normalizing hierarchical paths. Gateways, applications, and proxies need to agree on how they are handled to prevent misrouting or directory traversal.

**The path does not determine the HTTP method.** The same URI `/v1/orders/ORD-1042` can accept `GET` to read, `PATCH` to update, and `DELETE` to delete if the API contract supports them and permissions allow.

## 6. Query: Additional Parameters for the Request

The query begins after the first `?` in the URI and ends before `#` (if present). In HTTP APIs, it is commonly used for **filtering, pagination, sorting, field selection, or expanding related data**.

```http
GET /v1/orders?status=paid&limit=20&sort=-createdAt HTTP/1.1
Host: api.shop.example
```

Applications typically interpret the query as `key=value` pairs separated by `&`, but **RFC 3986 does not require a query to have a key–value structure**. The service and client must agree on how parameters are parsed and interpreted.

| Query | Interpretation *if specified by the API contract* |
| --- | --- |
| `status=paid` | Filter for paid orders. |
| `limit=20&offset=40` | Pagination with page size 20 and starting offset 40. |
| `sort=-createdAt` | Sort descending by creation time. |
| `fields=id%2Ctotal` | Select only the `id,total` fields (`%2C` is an encoded comma). |
| `tag=urgent&tag=international` | Two values for the same key; handling depends on the contract. |

Do not automatically assume `?tag=a&tag=b` is equivalent to `?tag=b&tag=a`, or that repeated keys take the first/last value. Similarly, parameter order may sometimes not affect business results, but it can affect **cache keys, request signatures, or how the server interprets them**. Specify this clearly when designing an API.

In particular, **do not place passwords, access tokens, sensitive API keys, or sensitive personal data in the query**. URLs can appear in browser history, server logs, proxies, monitoring tools, and certain forwarding contexts. Access tokens should normally be passed via an appropriate authentication mechanism, such as the `Authorization` header over HTTPS.

## 7. Fragment: Client-Internal Reference

The fragment begins after `#` and runs to the end of the URI. It helps the client locate a region of a document or UI state, for example:

```text
https://docs.example.org/api/orders#authentication
https://app.example.org/orders/ORD-1042#timeline
```

In a browser, `#authentication` may point to a section with a matching ID; a single-page application may use the fragment for navigation state. **Fragments are not transmitted in the HTTP request target.** Therefore:

```text
https://api.shop.example/v1/orders?status=paid#page-2
```

the server receives the path `/v1/orders` and the query `status=paid`, and **does not receive `page-2` via the URI request target**. If you want pagination in an API, design a server-processed parameter such as `?page=2` or a cursor per the API contract. Do not use `#page=2` as a server-side filter.

## 8. Percent-Encoding: Preventing Data from Being Misinterpreted as Delimiters

In a URI, certain characters have syntactic roles. When a character needs to appear **as data** and might cause ambiguity, *percent-encoding* is used: `%` followed by two hexadecimal digits representing **one byte**. For Unicode text, it is usually converted into UTF-8 bytes and the necessary bytes are encoded.

| Data | Encoded Value | Notes |
| --- | --- | --- |
| Space | `%20` | In `application/x-www-form-urlencoded` forms, space is often represented as `+`. |
| `&` inside a query value | `%26` | Prevents splitting into a new parameter. |
| `#` inside a query value | `%23` | Prevents starting a fragment. |
| `/` inside a path segment | `%2F` | Servers/proxies may have specific policies regarding encoded slashes. |
| Letter `đ` | `%C4%91` | Two UTF-8 bytes of the Unicode character. |

For example, to search for the string `R&D #1`, a safe representation is:

```text
https://api.shop.example/v1/search?q=R%26D%20%231
```

If written directly as `?q=R&D #1`, `&` may be interpreted as a parameter separator, `#` starts a fragment, and spaces are invalid in standard URIs.

**Do not encode an entire URL as a single value** when the intent is to preserve the scheme, authority, and delimiters. Encode each component that contains data; when programming, use URL and query builder libraries instead of manual string concatenation:

```javascript
const url = new URL("https://api.shop.example/v1/search");
url.searchParams.set("q", "R&D #1");
url.searchParams.set("limit", "20");

console.log(url.toString());
// https://api.shop.example/v1/search?q=R%26D+%231&limit=20
```

The result uses `+` for space because `URLSearchParams` serializes the query according to form URL-encoded rules. At an application layer using matching rules, `+` is decoded into a space; if a system interprets queries according to different rules, **`+` may mean a literal plus sign**. For example, passing the value `C++` through `URLSearchParams` yields `C%2B%2B`.

A common bug is **double encoding or double decoding**: `%2F` becomes `%252F`, or a proxy and backend interpret a path differently after multiple decoding passes. The contract and gateway must agree on URL decoding, normalization, and signature verification. Decode only at the right layer and the exact number of times required.

## 9. How Do URIs Appear in HTTP Messages?

Users usually see full URLs in browsers or SDKs:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?expand=items#summary
```

With a direct connection to an origin server over HTTP/1.1, the request typically uses **origin-form**: the request target contains the path and query, while the authority is sent via `Host`:

```http
GET /v1/orders/ORD-1042?expand=items HTTP/1.1
Host: api.shop.example:8443
Accept: application/json
Authorization: Bearer <access-token>

```

In this example:

- `https` is determined by the target URL and the connection established by the client.
- `api.shop.example:8443` appears in the `Host` field.
- `/v1/orders/ORD-1042?expand=items` is the request target in the form commonly used for origin servers.
- `#summary` **is not present in the HTTP request**.

Some other HTTP/1.1 scenarios, such as proxies, use different request target forms; one should not assert that every HTTP/1.1 request line contains only path and query. In HTTP/2 and HTTP/3, the corresponding information is typically represented by the pseudo-headers `:scheme`, `:authority`, and `:path` (with exceptions depending on method and request type). Conceptual example:

```text
:method    GET
:scheme    https
:authority api.shop.example:8443
:path      /v1/orders/ORD-1042?expand=items
```

An HTTP endpoint is therefore not just a URL string: **method + URI + headers + body (if any)** along with processing rules and response structure form the communication contract. The URI locates the target and resource; the method, headers, and body convey the semantics of the operation.

## 10. Relative URIs and Resolution Against a Base URI

Clients or API documentation may use relative URI references. In that case, the result depends on the *base URI*:

```javascript
const base = "https://api.shop.example/v1/customers/42/profile?lang=vi";

console.log(new URL("../orders?limit=10", base).href);
// https://api.shop.example/v1/customers/orders?limit=10

console.log(new URL("/health", base).href);
// https://api.shop.example/health

console.log(new URL("#contact", base).href);
// https://api.shop.example/v1/customers/42/profile?lang=vi#contact
```

To explain the first example: `/v1/customers/42/profile` is the path of the base resource; `..` steps up one level from the directory containing `profile`, then appends `orders`. Changing the base can change the resource that the same relative URI points to. In integration documentation, publish the `base URL` clearly; when generating links or calling SDKs, use a standard URL resolution mechanism.

## 11. Applying to Integration API Design

Suppose a sales system allows partners to query an order list. A readable design is:

```http
GET /v1/orders?status=paid&createdFrom=2026-01-01&limit=50 HTTP/1.1
Host: api.shop.example
Accept: application/json
```

In the API contract, you can specify:

| Component | Conventions to Publish |
| --- | --- |
| Scheme and authority | Base URL for production/sandbox; HTTPS requirement; port if non-default. |
| Path | Collection names, item identifiers, case-sensitivity rules, trailing `/`. |
| Query | Parameter key list, value types, defaults, limits, repeated keys, encoding rules. |
| Fragment | Used only for documentation or client UI; not used as a backend parameter. |
| Additional HTTP details | Method, authentication headers, error codes, pagination, caching, timeouts, and API versioning. |

URI structure directly affects non-functional requirements in integration:

1. **Security:** validate scheme/host before the server calls external URLs to mitigate SSRF, do not trust unvalidated path/query values, and do not put secrets in URLs.
2. **Reliability:** align encoding/decoding across client, load balancer, API gateway, and backend; avoid having each layer interpret a different path.
3. **Performance and caching:** identify which query parameters affect the returned content, standardize canonical queries when using caches or signatures; do not assume all query permutations are equivalent.
4. **Compatibility:** keep path/query conventions stable, clearly document changes in `/v1` or new versions; new parameters should not unintentionally alter the meaning of old requests.

Common mistakes and how to fix them:

| Mistake | Why It Is Wrong or Risky | Appropriate Approach |
| --- | --- | --- |
| `/v1/orders#status=paid` to filter orders | The fragment does not reach the backend via the HTTP request target. | `/v1/orders?status=paid` if supported by the API. |
| Directly concatenating `?q=C++` | Form-based query parsers may turn `+` into a space. | Encode the value, e.g., `q=C%2B%2B`. |
| Checking `url.startsWith("https://api.example.org")` | Can accept spoofed hosts like `api.example.org.evil.example`. | Parse the URL, check `.protocol`, `.hostname`, `.port`, and destination policy. |
| Putting `access_token=...` in the query | URLs are easily logged or stored in history. | Use the designated authentication mechanism, typically `Authorization` over HTTPS. |
| Automatically merging `/orders` and `/orders/` | The two paths may be routed differently by the server. | Choose a canonical path and clearly define redirects/compatibility. |

## 12. Self-Check

**Exercise 1.** Break the following URI into its five components and indicate which component is not sent in the HTTP request target:

```text
https://gateway.example.org:9443/v2/payments/P-101?include=history&lang=vi#refunds
```

**Exercise 2.** A client wants to search for the exact string `M&A #2026` using the `q` parameter. Construct a query that does not break the URL structure.

**Exercise 3.** A backend only allows fetching data from `https://partner.example.org`. Why is checking whether the URL starts with that string insufficient?

<details>
<summary>Reference Answers</summary>

1. Scheme: `https`; authority: `gateway.example.org:9443`; path: `/v2/payments/P-101`; query: `include=history&lang=vi`; fragment: `refunds`. The fragment is not sent in the HTTP request target.
2. `?q=M%26A%20%232026` is a valid representation; `URLSearchParams` may produce `?q=M%26A+%232026` under form URL-encoded rules. Server and client must agree on the decoder.
3. The string `https://partner.example.org.evil.example` also starts with that prefix, yet the actual host is `partner.example.org.evil.example`. You must parse and validate host/port/scheme alongside destination access policies.

</details>

## 13. Standards References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): syntax components, relative URIs, percent-encoding, and normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `http`/`https` URI semantics, resources, methods, and header fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line syntax and request target.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL algorithms in browsers and APIs such as `URL` and `URLSearchParams`.

When designing APIs for integrated systems, always ask: **Which target does this URI identify, which resource, which parts does the server receive, and do the client and server interpret every character the same way?** That is the foundation for building an API contract that can be implemented, secured, and kept compatible.
