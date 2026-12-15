# Query parameter

Query parameters are name-value pairs passed in the query component of a URL, typically following a question mark. Web applications use them to select records, filter and sort data, paginate, search, choose a language, control rendering, or pass state between pages.

For example, the following URL contains three query parameters:

~~~text
https://shop.example.test/products?category=books&page=2&sort=price
~~~

Here, `category`, `page`, and `sort` are parameter names; `books`, `2`, and `price` are values. These parameters are usually sent to the server by browsers, mobile apps, partners, or automated systems. Because senders can modify URLs, query parameters must be treated as untrusted input.

In web attack surface management, every query parameter expands how users can influence application behavior. A parameter can affect database queries, file selection, target URLs, access permissions, response content, caching, or resource consumption. Sound protection requires explicitly defining supported parameters, data types, valid values, impact, and server-side controls.

## 1. Structure and application usage of query parameters

The query part of a URL starts after the question mark and ends before the fragment or the end of the URL. Name-value pairs are typically separated by ampersands; an equals sign separates the name from the value.

~~~text
/search?q=cloud+security&lang=vi&page=3
~~~

Key characteristics to understand:

- A URL can contain multiple query parameters.
- The same parameter name can appear multiple times.
- Values may be empty or omit the equals sign depending on parser behavior.
- Special characters can be percent-encoded.
- A plus sign can be interpreted as a space in common URL-encoded form formats; decoding behavior depends on format and parser.
- Parameter order may be preserved or normalized by frameworks, proxies, or applications.
- Parameter names may be case-sensitive or case-insensitive depending on the handling component.

Examples of common purposes:

| Purpose | Example parameters | Impact on application |
|---|---|---|
| Search | `q`, `keyword` | Builds search criteria and filters data |
| Pagination | `page`, `limit`, `cursor` | Selects the slice of data returned |
| Sorting | `sort`, `order` | Selects sort field and direction |
| Filtering | `status`, `category`, `from`, `to` | Restricts the record set |
| Identifiers | `id`, `account`, `document` | Selects an object to view or update |
| Navigation | `next`, `return`, `redirect` | Selects the destination page after an action |
| Display options | `lang`, `theme`, `format` | Changes response language or format |
| Integrations | `state`, `code`, `signature` | Exchanges state or data in integration flows |

Not all parameters carry equal risk. A parameter picking a UI theme is usually less sensitive than one selecting an account, destination URL, file path, or query expression. Even display parameters can cause issues, however, if values are placed directly into HTML or used to choose server-side resources.

## 2. Identifying query parameters in the attack surface

To inventory query parameters, understand the endpoint, HTTP method, caller, identity, permissions, and data affected by each parameter. A parameter name alone does not describe its risk.

For each endpoint, record:

- Hostname, route, and HTTP method.
- Parameter name and whether it is required.
- Data type, format, length bounds, and supported value set.
- Whether the parameter may repeat or may appear only once.
- Default value when absent or empty.
- Impact on data, permissions, queries, navigation, or outbound connections.
- Identity and permissions needed to use the parameter.
- Server-side validation, normalization, and error handling.
- Documentation sources such as OpenAPI, source code, API gateway, or logs.
- Owner and endpoint support status.

Information can be gathered from OpenAPI specifications, routers/controllers in source code, API gateways, WAF logs, telemetry, and integration documentation. Logs show parameters actually sent in observed requests; docs and source code show intended supported parameters. Both sources must be reconciled because legacy parameters may still be used by clients or endpoints may accept undocumented parameters.

Do not record values containing tokens, personal information, or secrets in the inventory. Describe only data type, purpose, sensitivity level, and handling.

## 3. Query parameters are untrusted input

Users can modify query strings using the address bar, developer tools, custom clients, or proxies. Consequently, do not rely on the UI to guarantee valid values.

For instance, the UI might present only `open` and `closed` choices for `status`. Yet a user can easily send another value. The server must re-validate values, permissions, and business state before executing.

Core principles:

1. Define permitted parameters for each endpoint.
2. Check presence and occurrence count.
3. Validate data type, format, length, bounds, and allowed value set.
4. Normalize under explicit rules before use.
5. Verify access permissions for referenced objects.
6. Use safe APIs or parameterized queries when interacting with downstream systems.
7. Bound resources and processing time.
8. Return consistent errors without leaking internal details.

Validation must occur server-side at the data-ingestion boundary. Client-side JavaScript validation improves user experience but is not a security control because it can be bypassed.

## 4. Common risks

### 4.1. Query or command injection

A parameter may be concatenated directly into SQL statements, NoSQL queries, search expressions, OS commands, or other query languages. Mixing input data with command structure lets user-controlled values alter the meaning of the operation.

Unsafe design example:

~~~text
query = "SELECT * FROM products WHERE name = '" + userInput + "'"
~~~

The safe approach is using parameterized queries or structured query APIs so data stays separate from syntax. When selecting column names or sort directions, those values usually cannot be bound as parameters; map them via a fixed allowlist.

~~~text
allowedSort = {
  "price": "price",
  "name": "display_name",
  "created": "created_at"
}

sortColumn = allowedSort.get(sortInput, "created_at")
direction = "DESC" if orderInput == "desc" else "ASC"

query = "SELECT ... ORDER BY " + sortColumn + " " + direction
~~~

This example illustrates inserting only application-defined allowlisted values into query structure. Never concatenate arbitrary request data into queries.

### 4.2. Cross-site scripting (XSS)

If a query parameter value is reflected into HTML, HTML attributes, JavaScript, or page content without context-appropriate encoding, the application can introduce XSS.

Primary defenses:

- Apply context-specific output encoding for HTML, attributes, JavaScript, or URLs.
- Use template engines with safe default escaping.
- Avoid inserting arbitrary strings into the DOM via unsafe APIs.
- Do not treat input validation as a substitute for output encoding.
- Apply Content Security Policy as an additional defensive layer, not as a fix for unsafe rendering.

A syntactically valid value can still be unsafe in another context. For instance, an ordinary search string can contain special characters requiring encoding when rendered back onto the page.

### 4.3. Server-side request forgery (SSRF) and redirect URLs

Parameters such as `url`, `target`, `callback`, `image`, or `webhook` can cause the server to access a sender-chosen address. If the application fetches URLs or connects to uncontrolled addresses, it can be abused to reach internal services or unintended targets.

For features that must access URLs:

- Prefer an allowlist of approved hostnames or target services.
- Permit only required schemes, typically HTTPS.
- Inspect DNS and resolved IP addresses, covering both IPv4 and IPv6.
- Block loopback, link-local, private, or sensitive ranges per policy.
- Handle redirects safely; do not implicitly trust redirect targets.
- Enforce timeouts, response size caps, and redirect limits.
- Use egress controls to restrict where the server can connect.

For redirect parameters such as `next` or `return`, prefer internal routes or server-mapped target identifiers. If absolute URLs are permitted, strictly validate scheme, hostname, and normalization to prevent open redirects.

### 4.4. Broken object-level authorization and IDOR

Parameters like `id`, `user`, `account`, or `document` often select an object. Being logged in does not mean the caller may access every ID.

The server must verify permissions on the exact requested object based on identity, tenant, ownership relationships, and business policies. Do not rely on IDs being unguessable or hidden from the UI.

For example, an order-read request must verify the current user has permission to view that order within the corresponding tenant. The same control must apply to update, delete, export, or file download actions.

### 4.5. Parameter pollution and inconsistent interpretation

A query string can contain the same parameter name multiple times:

~~~text
/items?role=user&role=admin
~~~

Frameworks or intermediary components may pick the first value, pick the last value, combine values into an array, or reject the request. If proxies, WAFs, caches, and applications interpret them differently, one layer may validate one value while another layer uses another.

How to handle:

- Explicitly specify which parameters may repeat.
- For single-valued parameters, reject requests containing multiple values.
- Use matching parsing rules across gateway and application where possible.
- Normalize prior to verifying signatures, cache keys, or permissions.
- Test repeated parameters, empty parameters, and varying parameter orders.

Do not silently pick one value when the API contract specifies a single-valued parameter yet the request sends multiple values.

### 4.6. Data leakage via URLs

Query parameters can appear in:

- Browser history and bookmarks.
- Access logs, proxy logs, WAF logs, and analytics.
- The `Referer` header when users navigate to another page.
- Screenshots, tickets, chat messages, or support docs.
- Browser or proxy caches depending on configuration.

Never place passwords, access tokens, session identifiers, one-time verification codes, or sensitive data in URLs. Use the `Authorization` header, cookies with appropriate protective attributes, or the request body per protocol design. If a URL contains a sensitive reference code, limit its lifetime and usage scope and avoid recording raw values in logs.

### 4.7. Denial of service and resource consumption

Parameters such as `page`, `limit`, `query`, `fields`, `expand`, `regex`, or `filter` can inflate processing costs. Oversized values, overly broad queries, complex expressions, or combined filters can drive heavy load.

Enforce:

- Caps on page size and total record counts.
- Limits on string lengths and parameter counts.
- Timeouts for queries and external calls.
- Rate limiting by identity, client, or endpoint.
- Depth and complexity limits for GraphQL or nested filters.
- Indexes and queries aligned with usage patterns.
- Caps on the number of fields or relationships expanded per request.

Do not evaluate each parameter in isolation alone. Combinations of multiple parameters can produce very expensive queries.

## 5. Designing type-based validation

Validation should be defined as an explicit contract for each endpoint. A parameter needs a type, bounds, format, and behavior when invalid.

| Parameter type | Controls to apply | Example |
|---|---|---|
| Integer | Strict parsing, min/max bounds, reject overflow | `page` from 1 to 1000 |
| Boolean | Accept only specified representations | `true` or `false` |
| Enum | Allowlist of supported values | `status` is `open`, `closed`, or `pending` |
| Date/time | Explicit format, timezone, and range validation | ISO 8601 |
| Identifier | Format validation and object-level authorization | Valid UUID and matching tenant |
| Search string | Length cap, normalization, parameterized query | `q` max 200 characters |
| Sort field | Allowlist mapping to internal columns | `price`, `name`, `created` |
| URL | Scheme, host, IP, redirect, and egress policy validation | Only approved partner hosts |
| Cursor | Structure check, signature if applicable, and cursor-bound permissions | Cursor bound to query and user |
| Field selection | Allowlist of returnable fields | `id`, `name`, `status` |

Validation must specify missing, empty, null, wrong-type, out-of-bounds, and repeated cases. Avoid overly permissive implicit type coercion when it can cause differing interpretations across components.

## 6. Encoding, decoding, and canonicalization

URL encoding represents special characters in query strings using percent-encoded forms. Servers or frameworks decode them before the application uses the values. If layers decode different numbers of times or in different orders, security checks may inspect one value while business logic receives another.

Principles:

- Use a maintained standard URL parser from the framework.
- Clearly define supported encodings and decoding rules.
- Do not decode repeatedly in multiple passes.
- Normalize Unicode and letter casing when required by the parameter contract.
- Validate values after the defined canonicalization step.
- Avoid conflicting parsing rules across proxy, WAF, and application.
- For request signatures, standardize parameter ordering, encoding, and representation before computing signatures.

Do not normalize every value arbitrarily. For example, letter casing can be significant for identifiers or search strings. Canonicalization rules must suit each parameter's semantics and be applied consistently in permission checks, caching, and signature verification.

## 7. Query parameters and caching

Caches may use the URL or part of the query string to build cache keys. If the cache ignores a parameter that influences response content, two different requests can receive the same cached entry. This can lead to wrong data or cross-user data leakage.

Determine:

- Which parameters actually affect response content.
- Which parameters are included in cache keys.
- Whether parameter ordering and encoding are normalized.
- Whether responses depend on cookies, `Authorization`, or tenant.
- Whether personal or sensitive content can be cached or requires `no-store`.
- Whether CDN, reverse proxy, and application interpret cache keys identically.

Do not cache responses containing private data under a shared key. For identity-dependent content, design caches around security context or disable caching at layers unable to guarantee isolation.

Also evaluate cache poisoning when a parameter is excluded from the cache key yet affects the response or headers. Allow caching only for well-understood parameters with explicit policies.

## 8. Designing safe query parameters

A strong parameter contract helps clients consume APIs consistently and helps the server control inputs.

Each parameter should document:

| Attribute | Question |
|---|---|
| Name | What is the parameter name and naming convention? |
| Purpose | Which behavior does the parameter control? |
| Type | What is the exact data type? |
| Required | Is it mandatory? |
| Cardinality | May it appear once or multiple times? |
| Default | What is the default value when absent? |
| Constraints | Which length, bounds, format, or enum values are accepted? |
| Sensitivity | Does it carry personal data, secrets, or sensitive identifiers? |
| Authorization impact | Does it select an object or alter data scope? |
| Side effects | Does it trigger network calls, heavy queries, or state changes? |
| Error behavior | How does the server respond when the value is invalid? |

Contract example for an orders list endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    get:
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [open, paid, cancelled]
        - name: page
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 1000
            default: 1
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: sort
          in: query
          required: false
          schema:
            type: string
            enum: [created, total]
      responses:
        '200':
          description: A page of orders
~~~

This is an abbreviated API contract example. The application must still verify order access permissions server-side. Declaring enums or bounds in OpenAPI does not enforce validation unless the framework or code enforces it.

## 9. Logging and monitoring query parameters

Logs help detect anomalous parameters, abuse, and integration errors. However, logging full query strings can expose tokens, verification codes, emails, or personal data.

Prefer logging metadata:

- Endpoint and method.
- Permitted parameter names.
- Validation result: accepted, rejected, or normalized.
- Error category and response status code.
- Client identity or request ID per policy.
- Indicators of repeated or unsupported parameters.
- Request size and processing latency.
- Risk category or triggered detection rules.

Do not log raw sensitive values. Omit, redact, or mask them according to schema. For identifiers requiring traceability, use internal IDs or controlled hashes rather than writing personal info directly unless needed.

Alerts should focus on meaningful behaviors, such as:

- High rate of requests containing unsupported parameters.
- Single-valued parameters appearing multiple times.
- Page size or search length exceeding limits.
- Redirect or target URL values outside the allowlist.
- Anomalous spikes in authorization errors on identifier parameters.
- Rising rejection rates for a client or endpoint.
- Sudden shifts in parameter value distributions or lengths.

## 10. Security testing of query parameters

Testing must occur within permitted environments and scope, prioritizing automated API contract tests and integration tests.

Test categories:

1. **Types and bounds:** strings where numbers are expected, negative numbers, oversized values, overflow, empty values, and malformed formats.
2. **Cardinality:** repeated single-valued parameters, multi-valued parameters, varying parameter order.
3. **Encoding:** percent-encoded characters, Unicode, plus signs, delimiters, and decoded inputs.
4. **Injection:** verify data flows through parameterized query APIs without altering command structure.
5. **Output encoding:** verify values reflected into HTML or DOM receive context-appropriate encoding.
6. **Authorization:** swap IDs or tenants to confirm server-side per-object permission checks.
7. **Redirects and URL fetches:** verify only approved destinations are used.
8. **Caching:** verify response-affecting parameters appear in cache keys and private data is never shared.
9. **Resource limits:** verify page size, filter complexity, field count, and timeouts are bounded.
10. **Error handling:** verify errors do not leak SQL, stack traces, internal paths, secrets, or configuration details.

Each test should record endpoint, method, parameter, preconditions, expected result, actual result, and evidence. Do not test out-of-scope systems or send payloads that could cause unintended impact.

## 11. Example review of a search endpoint

Suppose an application exposes:

~~~text
GET /api/v1/documents?q=contract&page=1&limit=20&sort=created
~~~

This endpoint carries distinct risks per parameter:

- `q` affects search queries and may be reflected in the UI.
- `page` and `limit` affect query cost and returned data volume.
- `sort` can affect query structure if concatenated directly.
- The endpoint returns documents and could pose IDOR risk if tenant scope is unchecked.

Development and security teams define the contract:

- `q` is a length-limited string passed through a safe search API.
- `page` is an integer from 1 to a defined upper bound.
- `limit` has a maximum value preventing oversized queries.
- `sort` accepts only allowlisted fields mapped to internal column names.
- Document listings are always filtered by the caller's tenant and permissions.
- Rendered `q` results use context-aware output encoding.
- Logs store only parameter names, validation outcomes, and request IDs; no sensitive data is logged.
- Caches do not share private responses across identities.

After implementation, the team tests wrong types, repeated parameters, out-of-bounds values, invalid `sort` values, and IDs from other tenants. Results are recorded alongside evidence, and the API catalog is updated if the parameter contract changes.

## 12. Common mistakes

- **Trusting browser input:** skipping server-side validation.
- **Checking syntax only:** syntactically valid values may still violate business rules or permissions.
- **Concatenating query strings:** introducing injection when parameters alter command structure.
- **Checking login only:** failing to verify permissions on the ID-selected object.
- **Permitting arbitrary redirects:** turning navigation parameters into open redirects or SSRF.
- **Ignoring repeated parameters:** proxies and applications may interpret requests differently.
- **Decoding multiple times:** creating discrepancies between validated and consumed values.
- **Logging full query strings:** exposing tokens and sensitive data in logs or analytics.
- **Omitting query bounds:** enabling excessive resource consumption.
- **Contextless caching:** potentially returning one user's content to another.
- **Relying solely on OpenAPI:** declarative docs do not replace runtime enforcement.

## 13. Practical checklist

When designing or reviewing query parameters, verify:

- [ ] Does each endpoint have an explicit list of supported parameters and purposes?
- [ ] Are type, format, length, bounds, defaults, and cardinality defined?
- [ ] Does the server perform consistent validation and canonicalization?
- [ ] Are parameters used in queries parameterized or mapped via an allowlist?
- [ ] Do values reflected into HTML or the DOM receive context-appropriate output encoding?
- [ ] Do URL, redirect, or callback parameters enforce destination limits and SSRF controls?
- [ ] Do ID-selecting parameters enforce per-object and per-tenant authorization?
- [ ] Are repeated parameters and encoding variants handled consistently across gateway and application?
- [ ] Do queries enforce page size, length, complexity, timeout, and rate limits?
- [ ] Do cache keys reflect response-affecting parameters and protect private data?
- [ ] Do logs avoid storing tokens, cookies, and sensitive data in query strings?
- [ ] Are there tests for invalid values, repeated parameters, authorization, injection, redirects, and resource limits?
- [ ] Are API contracts and the inventory updated when parameters change?

Query parameters are an important part of the web attack surface because they let clients influence application data, permissions, and execution flows. When every parameter has an explicit contract, is validated and normalized consistently, is consumed safely downstream, and is authorized in context, organizations can reduce risks of injection, XSS, SSRF, IDOR, data leakage, and excessive resource consumption.
