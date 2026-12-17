# Consistent Parsing of Method, Path, Query, and Headers

## Objectives

An HTTP request typically passes through multiple components before reaching business logic: CDN, reverse proxy, load balancer, API gateway, web server, and application framework. If each component interprets the method, request path, query string, or headers differently, the same request can lead to different routing, authentication, or authorization decisions at each layer. This inconsistency creates security vulnerabilities such as request smuggling, access control bypass, cache poisoning, route confusion, and inaccurate logging.

After this lesson, you can:

- Describe the components of an HTTP request and the forms of request-target.
- Establish consistent parsing and normalization rules for method, path, query, and headers.
- Identify risks from percent-encoding, duplicate parameters, duplicate headers, and ambiguous header framing.
- Understand why proxies, gateways, and origin servers must agree on how request boundaries are determined.
- Design end-to-end tests for the request path across the entire system.

## 1. Why Inconsistent Parsing Is a Security Issue

A request may be inspected at the gateway and then parsed again in the application. If the gateway and the application disagree on which method, path, query, or header is in effect, a caller can cause the protection layer to inspect one meaning while the execution layer uses another.

Examples of interpretation mismatches:

- The gateway decodes the path once, while the application decodes it a second time.
- The gateway uses the first query parameter value, while the backend uses the last value.
- The proxy merges two duplicate headers, while the server behind it picks a different header.
- The CDN routes based on a normalized path, while the application authorizes based on an unnormalized path.
- The proxy and origin server disagree on body length due to different interpretations of `Content-Length` and `Transfer-Encoding`.

These differences can allow a request to pass checks at one layer and be processed differently at the next layer. This is the underlying cause of many forms of request smuggling and parser differentials.

**Principle:** define one canonical interpretation for every request and ensure every component in the processing chain follows the same contract. If a request is ambiguous or syntactically invalid, reject it early rather than trying to guess the sender's intent.

## 2. Components Requiring Consistent Parsing

In HTTP/1.1, a request typically consists of a request line, header fields, an empty line, and optionally a message body. High-level example:

```http
GET /products?category=books HTTP/1.1
Host: shop.example
Accept: application/json
```

The application needs to handle at least four components consistently:

| Component | Security Question to Answer |
| --- | --- |
| Method | Which operation is the request asking for? Is the method recognized and allowed on this route? |
| Path / request-target | Which resource is being requested after parsing and normalization? |
| Query | What value does each parameter have, and are there duplicates or differing interpretations across layers? |
| Headers | Which headers are in effect, how are duplicate headers handled, and which information is trusted only from a proxy? |

The body must also be parsed according to the declared `Content-Type`, charset, and size limits. However, this lesson focuses on ensuring all layers have the same understanding of the method, path, query, and headers before passing the request to application logic.

## 3. Consistent Method Parsing

### 3.1. Methods Are Tokens with Explicit Rules

The HTTP method defines the operation's semantics. Common methods include `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`, and `CONNECT`. Method names are case-sensitive tokens under the HTTP standard; standard methods are conventionally uppercase.

Do not arbitrarily lowercase all methods and treat them as equivalent. Let the HTTP parser identify the token, then compare it exactly against the list of methods supported by the application. If a framework normalizes methods, the gateway and backend must follow the exact same rule.

### 3.2. Distinguishing Recognized Methods from Allowed Methods

Two distinct decisions:

- **Recognized method:** whether the server knows what the method means or has a corresponding handler implementation.
- **Allowed method on a route:** whether the endpoint permits that method for the specific resource.

For example, a profile route may support `GET` and `PATCH`, while disallowing `DELETE`. Permission checks must be bound to the route-method pair and the specific object, not just the path.

| Situation | Common Response |
| --- | --- |
| Method not supported by the server | `501 Not Implemented` may be appropriate |
| Method recognized but not allowed on the route | `405 Method Not Allowed` with an appropriate `Allow` header |
| User lacks permission to execute the method | `403 Forbidden` or a non-disclosing response per policy |

Do not let a proxy allow a method that the backend handles with different semantics. Rate limiting, caching, and authorization controls must also rely on the same parsed method.

### 3.3. Method Override

Some applications support method override via a query parameter or header such as `X-HTTP-Method-Override` for legacy client compatibility. This mechanism can cause a gateway to check `POST` while the framework converts it to `DELETE` or `PATCH`.

Only enable method override when there is a clear requirement. If used:

- Only allow overrides on designated endpoints and for identified clients.
- Use a single override source; do not allow both query parameters and headers to hold decision power simultaneously.
- Authenticate and authorize based on the final effective method after override.
- Ensure the proxy, gateway, audit logs, and backend record the same effective method.
- Do not allow an override to turn a safe/non-mutating check into a state-changing operation that bypasses CSRF protection.

## 4. Parsing Request-Target and Path

### 4.1. Understanding Request-Target Forms

HTTP defines multiple request-target forms depending on the request type and client role:

| Form | Example | Typical Context |
| --- | --- | --- |
| Origin-form | `/items/42?view=full` | Standard request to an origin server |
| Absolute-form | `https://shop.example/items/42` | Client sending a request through a forward proxy |
| Authority-form | `shop.example:443` | Request using the `CONNECT` method |
| Asterisk-form | `*` | `OPTIONS` request applying to the server itself |

The gateway and origin server must handle only the forms permitted for their respective roles. Do not apply the same string-slicing logic to every request-target. For typical web applications, the framework usually provides the parsed path; avoid re-parsing the raw request line with ad-hoc string operations.

### 4.2. Normalize the Path Once and Consistently

A path can contain percent-encoding, dot segments, repeated slashes, backslashes, or Unicode characters. Different layers may normalize these forms differently. For instance, one layer might treat `%2F` as an encoded slash character, while another decodes it into a delimiter between segments.

Clearly specify:

- At which layer and how many times the path is decoded.
- Whether encoded slashes (`%2F`) or encoded backslashes (`%5C`) are accepted.
- Whether repeated slashes are collapsed or dot segments (`.` and `..`) are resolved.
- How invalid percent-encoding is handled.
- How malformed UTF-8 and Unicode normalization are handled if required by the application.
- Which canonical path representation is shared by the router, authorization, cache, and logging.

Do not decode repeatedly across multiple layers. Do not let the gateway check permissions on one path form while the backend routes on another. If encoded separators are unnecessary, explicitly reject them at the edge. If support is required, every component must agree on how decoding and segment splitting work.

### 4.3. Canonicalization Before Routing and Authorization

A sound processing flow is:

1. Parse the request-target using an appropriate HTTP/URL parser.
2. Reject malformed syntax, invalid percent-encoding, and forms not supported by the contract.
3. Apply well-defined canonicalization exactly once.
4. Perform routing and authorization checks on the same canonical path representation.
5. Use the same route identity for cache keys, audit logs, and related security decisions.

For example, if an administrative endpoint is only accessible via the `/admin` route, the gateway must not perform a prefix check on the undecoded path while the backend router decodes before routing. Access control decisions must apply to the exact same path that the application actually uses.

### 4.4. Do Not Fix Paths in Ambiguous Ways

Avoid custom transformations such as replacing all `\` with `/`, decoding all `%xx` multiple times, or stripping every `..` segment using regex. These transformations can cause two layers to produce different results. Use a standard parser and a clear policy; if input cannot be interpreted unambiguously, reject it rather than guessing.

## 5. Consistent Query String Parsing

### 5.1. Define Decoding Rules

The query string is the portion following `?`. Parameters are typically separated by `&`, and `=` separates the name from the first value. Specify how to handle:

- Percent-encoding and UTF-8 characters.
- The `+` character: in `application/x-www-form-urlencoded`, `+` usually represents a space; in general URI query interpretation, do not automatically apply form rules unless specified by the contract.
- Parameters without an `=` sign.
- Empty values and missing parameters.
- Duplicate parameter names.
- Parameter order and count/size limits.

Do not let the gateway and backend use two query parsers with different rules. For example, if the gateway inspects the first value of `role` while the backend uses the last value, a request with duplicate parameters can pass inspection and be processed with a different value.

### 5.2. Explicitly Specify Duplicate Parameter Handling

For each parameter, choose one policy:

- **Reject on duplicate:** suitable for single-valued fields such as `role`, `accountId`, `redirect`, or `pageSize`.
- **Accept as a list:** suitable for multi-valued fields such as `tag`, `filter`, or `id` when the API explicitly documents list semantics.
- **Select one value by a fixed rule:** use only if the contract explicitly states first-wins or last-wins and every layer enforces it identically.

Example schema:

| Parameter | Cardinality | Policy |
| --- | --- | --- |
| `page` | `0..1` | Reject if it appears multiple times; default per API if omitted |
| `sort` | `0..1` | Reject duplicates and accept only allowed enum values |
| `tag` | `0..N` | Preserve list order if ordering matters in the contract |
| `redirect` | `0..1` | Reject duplicates; parse URL and validate origin |

Do not apply a single blanket rule to every query parameter. What matters is that the gateway, application, cache, and middleware all observe the exact same set of values with the exact same semantics.

### 5.3. Query Limits

Set limits on total request-target length, parameter count, name and value lengths, number of occurrences per parameter, and decoded size. Reject malformed percent-encoding and invalid UTF-8 per policy. Limits must be enforced before allocating large data structures or running expensive queries.

Do not concatenate raw query strings into logs or HTML. Log structured fields, enforce length limits, and mask sensitive data. If query values are reflected into a page, context-appropriate output encoding for HTML/attribute/URL is still required.

## 6. Consistent Header Field Parsing

### 6.1. Header Names Are Case-Insensitive

HTTP header names are case-insensitive. `Content-Type`, `content-type`, and `CONTENT-TYPE` represent the same field name. Applications should use the server or framework's standard header API instead of performing raw string searches on headers.

Header values have field-specific rules. You cannot apply a generic merging or trimming rule without considering the grammar of that specific header. The parser must reject invalid control characters, especially CR and LF in values, to prevent header injection and response splitting.

### 6.2. Duplicate Headers

Some headers may appear multiple times or be combined according to list rules; other headers must not have multiple values. Policies must be based on each field's definition.

| Header | Handling Considerations |
| --- | --- |
| `Accept` | Has list grammar; use a media range parser rather than simple string comparison |
| `Cache-Control` | May contain multiple directives; do not arbitrarily pick a single line |
| `Cookie` | Syntax and joining depend on protocol; use the server/framework cookie API |
| `Authorization` | Do not automatically merge multiple values; reject ambiguous cases per server policy |
| `Host` / `:authority` | Must be consistent with routing and virtual hosts; ambiguous requests must be rejected |
| `Content-Length` | Multiple or conflicting values can cause message framing discrepancies; handle strictly per standard |
| `Transfer-Encoding` | Must be handled by the HTTP parser with exact grammar and ordering; do not parse via substrings |
| `Forwarded`, `X-Forwarded-*` | Trust only values generated or overwritten by proxies configured as trusted |

For single-valued or sensitive headers, rejecting duplicates is the safe choice when supported by the protocol and framework. For list-based headers, use a dedicated parser to combine values according to specification. Do not let a proxy pick the first value while the backend picks the last.

### 6.3. Host and Authority

In HTTP/1.1, `Host` identifies the request authority. HTTP/2 uses the `:authority` pseudo-header. When a gateway translates between HTTP/2 and HTTP/1.1, it must produce an equivalent representation and handle conflicts between fields per standard.

The host can affect virtual hosting, absolute URL generation, password reset links, redirects, cache keys, and origin checks. Do not use `Host` or `X-Forwarded-Host` arbitrarily to build sensitive links. If the system sits behind a proxy, trust forwarded headers only from authenticated/network-restricted proxies and configure the proxy to overwrite client-supplied values.

## 7. Message Framing and Request Smuggling

### 7.1. Request Boundaries Must Match at Every Layer

HTTP/1.1 uses framing rules to determine the request body. `Content-Length` and `Transfer-Encoding` determine body length and transfer encoding. If a proxy and an origin server interpret these headers differently, one layer may think the request ends at a different byte offset than the other. This boundary discrepancy is the foundation of request smuggling.

Do not attempt to handle message framing in application code. Use maintained, patched HTTP servers and proxies, configure strict parsers, and avoid ambiguous compatibility modes. Requests with invalid or unclear framing should be rejected, and the connection handled according to platform recommendations.

### 7.2. `Content-Length` and `Transfer-Encoding`

All layers must agree on how body-length headers are handled. Specifically:

- Reject invalid `Content-Length` values, negative numbers, integer overflows, or formats not supported by the standard.
- Reject conflicting duplicate `Content-Length` values.
- Process `Transfer-Encoding` with a standard HTTP parser, not with regex or substring searches for `chunked`.
- Do not let one layer ignore a header that another layer uses to determine body boundaries.
- Configure the proxy and origin to behave consistently for requests containing both `Content-Length` and `Transfer-Encoding`; the safe option is usually to reject ambiguous requests at the edge.

Do not write a custom framing parser in application middleware. Message framing is the responsibility of the HTTP stack. Middleware should only receive requests whose boundaries have already been determined by a standard parser.

### 7.3. HTTP/2 and Protocol Translation

HTTP/2 uses pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` instead of an HTTP/1.1 request line. When a proxy translates HTTP/2 to HTTP/1.1, the mapping of pseudo-headers to the request line and headers must be consistent. HTTP/1.x connection-specific headers must not be used arbitrarily in HTTP/2.

Verify whether the gateway rejects missing, duplicate, out-of-order, or conflicting pseudo-headers per specification. In particular, `:authority` and `Host` must not yield two different hostnames for the same request. Prevent clients from sending hop-by-hop control headers across proxy boundaries in ways that alter framing.

## 8. Forwarded Headers and Trusted Proxy Boundaries

Headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` typically carry original client and protocol information when a request traverses a proxy. However, external clients can also send headers with the exact same names.

You should:

- Trust forwarded headers only from proxies included in the trust configuration.
- Configure the proxy to strip or overwrite client-supplied values before appending canonical values.
- Define the exact order and number of trusted hops; do not pick the first or last element arbitrarily.
- Use the same verified data source for rate limiting, auditing, redirects, and absolute URLs.
- Do not expose the backend directly to the Internet if the design requires accepting requests only from a trusted proxy.

If the backend trusts a client-supplied `X-Forwarded-Host`, the application may generate password reset links or redirects pointing to a spoofed hostname. If the rate limiter trusts the wrong `X-Forwarded-For`, callers can forge the recorded client address. Trust boundaries must be enforced in network and proxy configuration, not merely by header names.

## 9. Consistent Request Processing Pipeline

A reference flow for a system with a proxy and backend:

1. **Edge receives the request:** an up-to-date HTTP parser determines valid framing, method, request-target, and headers.
2. **Syntax and limit validation:** reject malformed request lines/request-targets, invalid headers, oversized inputs, sensitive duplicates, or ambiguous framing.
3. **Single canonicalization pass:** produce the contract-defined method, path, query, and header representation; do not decode again at downstream layers.
4. **Routing:** select the route using the normalized method and path.
5. **Authentication and authorization:** enforce checks on the exact route identity, effective method, and target object the backend will act upon.
6. **Caching and rate limiting:** use the same method, authority, path, and query semantics as the execution layer.
7. **Logging:** record the request ID and parsed fields; retain raw data only when an approved investigation requires it, while bounding and sanitizing the data.
8. **Backend processing:** receive the request forwarded by the proxy under a single clear framing rule; no middleware step re-interprets it differently.

If both the proxy and backend parse the request, configure and test both. Never assume that because the gateway validated a request, the backend can skip contract validation or authorization.

## 10. Example Parsing Contract for an API

Suppose an order management API exposes `GET /orders` and `POST /orders`:

| Component | Example Contract | Rule |
| --- | --- | --- |
| Method | `GET`, `POST` | Exact match; other methods on the route return `405` |
| Path | `/orders` | Accept only the canonical path form; reject encoded separators if unnecessary |
| Query `page` | `0..1` value | Positive integer within bounds; duplicates rejected |
| Query `status` | `0..N` values | Each value must belong to the enum; list semantics documented |
| `Host` / `:authority` | Single valid authority | Matches configured virtual host |
| `Authorization` | Single value matching supported scheme | Duplicates or ambiguous formats rejected |
| Forwarded headers | Trusted proxies only | Proxy overwrites client-supplied data |
| Body framing | Standard HTTP parser | Reject malformed or conflicting framing |

This contract must be implemented consistently at the edge, gateway, and backend. If the cache key ignores `status` while the backend uses it to filter results, or if the gateway picks the first `page` while the backend picks the last, cache inconsistency or policy bypass can occur.

## 11. Testing for Parser Differentials and End-to-End Paths

Do not only unit test the parser inside the application. Test requests across the actual deployed component chain, because discrepancies often lie between the proxy and the origin.

| Category | Test Case | Expected Outcome |
| --- | --- | --- |
| Method | Standard method, unsupported method, wrong casing | All layers apply the same recognition rules and route policy |
| Method override | Header and query override present simultaneously | Reject or apply strictly one documented mechanism |
| Path encoding | Valid/invalid percent-encoding, encoded slash, dot segments | Identical canonical path at gateway and backend, or request rejected |
| Path form | Origin-form, absolute-form, authority-form, asterisk-form | Accept only forms appropriate for the server/proxy role |
| Query duplicate | Single-valued parameter appears twice | Reject or apply defined semantics consistently |
| Query decoding | `+`, `%2B`, malformed UTF-8, and double percent-encoding | All layers use the same decoding rule; no double decoding |
| Header name | Header names with mixed casing | Treated as the same field name |
| Duplicate header | Single-valued and list-based headers appearing multiple times | Handled per field grammar; layers do not select different values |
| Host/authority | Conflicting `Host` and `:authority` | Ambiguous request rejected |
| Message framing | Invalid/duplicate `Content-Length` and conflict with `Transfer-Encoding` | Edge parser rejects per safe configuration; no request boundary mismatch |
| Forwarded header | Client sends `X-Forwarded-Host` or `X-Forwarded-For` | Proxy strips/overwrites; backend trusts only configured sources |
| HTTP/2 translation | Duplicate, missing, or conflicting pseudo-headers | Gateway rejects or maps per standard |
| Cache and auth | Same request observed across cache, gateway, and backend | Route, key, and authorization share the same semantics |

Request framing and request smuggling tests must only be executed in authorized environments, using appropriate security testing tools and without impacting production systems. Observe the request ID, per-layer logs, and final response to identify which component interpreted the request differently.

## 12. Logging and Error Handling

Logs should capture the parsed request representation to support investigation, without logging unbounded full headers or queries. Fields such as `Authorization`, cookies, tokens, queries containing personal data, and sensitive body payloads must be masked or omitted per policy.

Recommended log fields:

- Request ID / correlation ID generated or verified at the trusted edge.
- Normalized method and route template.
- Status code, processing duration, and selected upstream.
- Rejection reason codes such as `invalid_request_target`, `duplicate_singleton_header`, or `ambiguous_framing`.
- Proxy/client metadata only after applying trust configuration.

Do not reflect raw request lines or headers into error pages. When logging untrusted values, use structured logging, enforce length limits, and sanitize control characters to prevent log injection.

## 13. Deployment Review Checklist

- Do the edge, gateway, and backend use maintained HTTP parsers with identical framing rules?
- Are methods recognized accurately and authorized against the final effective method?
- Is method override restricted and logged consistently?
- Is the request-target parsed in the expected form and the path canonicalized exactly once?
- Do the router, authorization, cache, and logs all use the same canonical path?
- Do query duplicates, `+`, percent-encoding, and UTF-8 have unambiguous semantics?
- Are duplicate headers handled according to each field's grammar?
- Are `Host` and `:authority` consistent, and are forwarded headers trusted only from configured proxies?
- Are `Content-Length` and `Transfer-Encoding` handled by the standard HTTP stack with ambiguous framing rejected?
- Does HTTP/2-to-HTTP/1.1 translation validate pseudo-headers and hop-by-hop headers?
- Does the end-to-end test suite verify that the cache, gateway, and backend interpret the same request identically?
- Do logs record canonicalized metadata while redacting tokens, cookies, and sensitive data?

Consistent parsing of method, path, query, and headers is foundational so that routing, authentication, authorization, caching, and logging all share one meaning for a request. Using standard parsers, rejecting ambiguous inputs, normalizing once, and testing across the entire proxy-to-origin chain reduces parser differentials, request smuggling, and control bypasses at the HTTP boundary.
