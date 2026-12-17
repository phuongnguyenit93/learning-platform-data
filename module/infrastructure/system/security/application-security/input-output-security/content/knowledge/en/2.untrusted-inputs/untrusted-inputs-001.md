# Query parameters, path parameters, and fragments

A URL can carry data controlled by a user or an external system. That data commonly appears in query parameters, path parameters, or fragments. All three can be modified directly in the address bar, in a shared link, through browser developer tools, or via a custom HTTP client. Therefore, an application must treat them as untrusted data until they have been parsed, validated, and checked against appropriate permissions.

The goal of this lesson is to accurately identify where data appears, understand which component receives that data, and choose safe handling approaches before using it to query resources, navigate, render in the UI, or call other systems.

## 1. Distinguishing the three URL components

Consider the following URL:

~~~text
https://shop.example/orders/ORD-2026-004?tab=history&page=2#event-17
~~~

| Component | Location | Example | Common meaning |
|---|---|---|---|
| Path | After the hostname and before `?` or `#` | /orders/ORD-2026-004 | Identifies the route or resource to access |
| Path parameter | A dynamic segment within the path according to route conventions | ORD-2026-004 in /orders/{orderId} | Indicates an order ID, user ID, or resource identifier |
| Query parameter | The part after `?`, consisting of name-value pairs | tab=history&page=2 | Passes filters, pagination, sorting order, or query options |
| Fragment | The part after `#` | event-17 | Indicates a position in the document or client-side routing state |

Path parameter is a common term in application route design. It is not a separate region in URL syntax: the value still resides in the path. For example, the route **/orders/{orderId}** can map the segment **ORD-2026-004** to the variable **orderId**.

When a browser sends an HTTP request for the URL above, the request target is typically:

~~~http
GET /orders/ORD-2026-004?tab=history&page=2 HTTP/1.1
Host: shop.example
~~~

The fragment **#event-17** is not sent in the HTTP request. The browser retains the fragment for client-side handling, such as scrolling to the element with the corresponding id or providing state to a single-page application (SPA) router. JavaScript on the page can still read the fragment via **window.location.hash**.

This distinction is important when designing security: the backend can inspect the path and query as soon as it receives the request, whereas the fragment is typically handled by code running in the browser. If an SPA reads the fragment and sends that value to an API, that data becomes untrusted API input just like any other data.

## 2. Core rules when handling data from URLs

No component in a URL proves identity, ownership, or access rights. A user can change an order ID in the path, alter **userId** in the query, or modify the fragment without special privileges.

Apply the following principles at the trust boundary:

1. **Parse using standard libraries or frameworks.** Let the framework handle URL structure and documented decoding rules. Avoid manual string splitting with **split**, decoding multiple times, or manually concatenating URL parts.
2. **Validate on the server side.** Client-side validation is useful for user experience, but it can be bypassed completely by sending requests directly.
3. **Define a schema for each parameter.** Specify the name, type, length, value domain, occurrence count, and how unsupported parameters are handled.
4. **Separate validation from authorization.** A properly formatted order ID can still belong to someone else. After finding the resource, you must check whether the current user is authorized to perform the action on that resource.
5. **Encode at the output sink.** A value that is valid upon input can still cause XSS, syntax errors, or injection if placed into HTML, JavaScript, URLs, JSON, SQL statements, or shells improperly.
6. **Enforce limits and log safely.** Limit parameter length and count; do not log tokens, session IDs, or sensitive data into URLs/logs. Log data should be structured, length-limited, and handle newline characters to prevent log forging.

Passwords, access tokens, session IDs, or sensitive data should not be placed in queries, paths, or fragments. Queries and paths can appear in browser history, server logs, proxies, monitoring systems, and shared URLs. Fragments are not sent to the server in standard HTTP requests, but they can still appear in browser history, copied links, and data collected by JavaScript or client-side analytics tools.

## 3. Query parameters: filtering data and query options

Query parameters are commonly used for search, filters, pagination, sorting, and display options. For example:

~~~text
GET /products?category=books&page=2&sort=price
~~~

An application can use these values to build database queries or change returned content. Because users control the query string, its values must not be treated as commands or verified facts.

### Defining types, value domains, and occurrence counts

Each parameter should have a clear contract:

- **page:** a positive integer within a reasonable limit.
- **sort:** accepts only one of the values such as **name**, **price**, or **createdAt**.
- **category:** a valid category code according to application rules.
- **limit:** an integer within an allowed range, such as 1 to 100.

A single-valued parameter needs a clear policy when it appears multiple times. For example:

~~~text
/products?page=2&page=999
~~~

Libraries may return the first value, the last value, or the entire list. If a proxy, a security filter, and the application interpret the request in different ways, an attacker can exploit that inconsistency. For a parameter defined as single-valued, reject requests with more than one value rather than silently picking one.

Example of query validation in server-side JavaScript:

~~~javascript
const url = new URL(request.url);
const pageValues = url.searchParams.getAll("page");

if (pageValues.length > 1) {
  throw new BadRequestError("page must appear once");
}

const rawPage = pageValues[0] ?? "1";

// Accept only decimal digits; reject signs, exponents, or mixed strings.
if (!/^[1-9][0-9]{0,3}$/.test(rawPage)) {
  throw new BadRequestError("invalid page");
}

const page = Number(rawPage);
~~~

This example both checks the occurrence count and restricts the format and length before converting to a number. The application still needs to validate business limits after parsing, such as the maximum page number or records per page.

Do not use query values to make authorization decisions. Requests like **?userId=42**, **?role=admin**, or **?price=1** do not prove the sender is user 42, is an administrator, or has the right to purchase goods at that price. Obtain identity from an authenticated session or access token, retrieve prices and permissions from trusted data sources, and check authorization on each resource.

### Avoiding injection when using queries

Do not concatenate query parameters into SQL, shell commands, or query expressions. Use prepared statements or parameterized query APIs:

~~~javascript
const rows = await db.query(
  "SELECT id, name FROM products WHERE category_id = ? LIMIT ?",
  [categoryId, pageSize]
);
~~~

Parameterization ensures data is treated as values rather than SQL syntax. For column names or sort directions that cannot be passed as bind values, map the input to a fixed list:

~~~javascript
const sortColumns = {
  name: "name",
  price: "price",
  createdAt: "created_at"
};

const sortColumn = sortColumns[requestedSort] ?? "created_at";
~~~

If a query contains a target URL such as **next**, **returnUrl**, or **redirect**, validate the destination using a URL parser and an allowlist policy. A safe approach is typically to allow only internal relative paths or preconfigured hosts. URL encoding does not make a malicious URL trustworthy. If the server uses a URL parameter to fetch remote content, add SSRF controls such as restricting schemes/hosts/destination addresses and blocking internal network access according to the deployment architecture.

## 4. Path parameters: resource identifiers and access risks

Path parameters typically identify a specific resource:

~~~text
GET /accounts/ACCT-1042
GET /orders/ORD-2026-004
~~~

Frameworks can map path segments into route variables, such as **accountId** or **orderId**. Validate format, length, and value domain according to the application's identifier rules. If an identifier consists only of uppercase letters, digits, and hyphens, reject characters outside that set instead of trying to sanitize the input into another code.

After parsing the identifier, query the resource using a parameterized API and check permissions on the retrieved resource itself:

~~~javascript
const orderId = routeParams.orderId;

if (!/^[A-Z0-9-]{1,32}$/.test(orderId)) {
  throw new BadRequestError("invalid order id");
}

const order = await orders.findById(orderId);

if (!order || !canViewOrder(currentUser, order)) {
  throw new NotFoundOrForbiddenError();
}
~~~

Whether to return **404** or **403** depends on product policy and requirements to avoid disclosing the existence of resources. Regardless of the choice, the application must still perform an authorization check. Do not rely on identifiers being hard to guess or not appearing in the UI.

### Path traversal and path decoding

Risk increases when path parameters are used to select files or directories. Sequences such as **../**, encoded separators (**%2f**, **%5c**), encoded dot characters, or multi-layer encoding can cause a path to escape the intended directory. Separator handling and decoding behavior can differ across browsers, reverse proxies, web servers, and frameworks.

If a feature needs to access files:

- Prefer accepting a server-issued file identifier, then looking up the storage path from the database.
- If you must accept a name or path, canonicalize it using the appropriate OS API, resolve the absolute path, and verify that the result still lies inside the allowed root directory.
- Do not URL-decode a second time after the framework has already decoded the route parameter.
- Do not use simple string checks like "does not contain ../" as the sole defense.
- Use an allowlist for file types, enforce size limits, and inspect actual file content when accepting uploads; client-declared extensions or MIME types are insufficient to confirm a file is safe.

Example of the containment principle: after resolving the candidate path, compare the canonical path against the canonical root directory using the platform's path API, handling directory boundaries and case sensitivity. Do not compare using a naive **startsWith** check: the directory **/data/files-evil** starts with the string **/data/files** but is not inside that directory.

Understand the normalization behavior of the routing infrastructure. If the proxy and the application interpret **%2f**, repeated slashes, dots, or casing differently, front-layer access controls may not match the resource handled by the backend layer. Standardize normalization rules, decode only at the responsible layer, and test equivalent encoded forms.

## 5. Fragments: browser-only data

A fragment starts after `#`, for example:

~~~text
https://app.example/help#reset-password
https://app.example/search#q=books
~~~

Browsers do not send fragments in standard HTTP requests. Therefore:

- The backend cannot use the fragment to authenticate users, check permissions, or make direct access decisions.
- An SPA router can read the fragment to select a screen or view state.
- JavaScript code must treat the fragment as user-controlled data. Users can craft links containing arbitrary fragments and send them to victims to open.

A common mistake is inserting the fragment directly into HTML:

~~~javascript
const message = window.location.hash.slice(1);
document.querySelector("#message").innerHTML = message;
~~~

If the fragment contains markup or malicious event attributes, this assignment can lead to DOM-based XSS. When only text needs to be displayed, use a safe sink:

~~~javascript
const message = window.location.hash.slice(1);
document.querySelector("#message").textContent = message;
~~~

If the fragment represents structured parameters, use an appropriate parser and validate the schema:

~~~javascript
const hashParams = new URLSearchParams(window.location.hash.slice(1));
const section = hashParams.get("section") ?? "";

const allowedSections = new Set(["overview", "billing", "history"]);
if (allowedSections.has(section)) {
  showSection(section);
}
~~~

When rich user-supplied HTML needs to be rendered, you must use a maintained HTML sanitization library with an appropriate allowlist of elements and attributes. Do not write custom regex filters. Even after sanitization, place the content into the appropriate sink and adhere to the application's Content Security Policy (CSP).

Do not place tokens or secrets in the fragment merely because fragments are not sent to the server. JavaScript on the page can read it; XSS, browser extensions, client-side analytics scripts, or third-party scripts can expose the value. For modern OAuth flows, prefer Authorization Code Flow with PKCE and store sensitive information using appropriate secure session mechanisms rather than relying on tokens in the URL.

## 6. Validation, canonicalization, sanitization, and output encoding

These four operations solve different problems and do not replace one another.

| Technique | Purpose | Example with URL data | Limitations to remember |
|---|---|---|---|
| Input validation | Determines whether data conforms to the schema and business rules | `page` is a positive integer; `orderId` matches the order ID format | A valid value may still be unauthorized to access |
| Canonicalization | Converts equivalent representations into a canonical form before comparison or policy enforcement | Decoding/normalizing paths according to one rule; normalizing file paths before containment checks | Repeated decoding can produce dangerous characters; processing order must be consistent |
| Sanitization | Removes or transforms disallowed structures when intentionally accepting formatted content | Cleaning rich-text HTML using a parser and allowlist | Not a universal solution for all input types; regex is not an HTML sanitizer |
| Output encoding | Represents data safely according to the target context | HTML text/attribute encoding; JSON serialization; encoding individual URL components | Must choose the right context; URL encoding does not replace scheme/host validation |

A string can be valid according to a schema yet still be dangerous where it is used. For example, **search=<img ...>** may be a valid search string in terms of data type, but it creates risk if concatenated directly into HTML. Similarly, a URL-encoded string is not automatically safe when placed into JavaScript or a shell.

Choose measures according to the target sink:

- **HTML:** use a template engine with auto-escaping for text and attributes. Do not disable escaping or insert raw HTML from URL parameters.
- **JavaScript:** avoid concatenating untrusted data into inline JavaScript code. Pass data via safe JSON mechanisms or read from the DOM; do not use **eval** or **new Function**.
- **URL:** use **URL** and **URLSearchParams** to construct URLs, or encode each path segment with the appropriate API. Also validate the scheme, host, and destination before redirecting or fetching resources. **encodeURIComponent** only encodes a single component; it does not verify that the target URL is safe.
- **JSON:** use the platform's JSON serializer instead of string concatenation. When JSON is embedded inside HTML or scripts, additional safety rules of the outer context must also be followed.
- **SQL and shell:** use query parameters for SQL. When invoking processes, prefer APIs that accept an executable and a separate argument list; avoid concatenating input into command strings executed through a shell.
- **Log:** use a structured logger, enforce length limits, handle CR/LF, and mask secret data. Do not log the full URL if the query might contain sensitive information.

Canonicalization must happen before the validation checks that depend on it. For example, validating a path string before decoding while using the decoded string to open a file creates a protection gap. Conversely, do not decode repeatedly without control: **%252e%252e** can become **%2e%2e** after the first decode and **..** after the second. Explicitly define which layer decodes, which canonical form is validated, and which form is forwarded.

## 7. Safe processing workflow

A practical processing flow can follow this order:

1. **Receive the request and parse the URL** using a standard framework; enforce request size and parameter count limits.
2. **Canonicalize using a consistent rule** at the designated layer. Do not decode repeatedly and do not let the proxy and application interpret the same value in two different ways.
3. **Validate the schema**: is the parameter allowed, and does it have the right occurrence count, type, length, format, and value domain.
4. **Look up the resource and check authorization** using the authenticated identity; do not treat client-sent IDs as proof of ownership.
5. **Use safe APIs for subsequent operations**: parameterized queries, file access with containment checks, allowlist-based redirects, and process invocation with argument lists.
6. **Encode or sanitize at the sink** according to the exact HTML, JavaScript, URL, JSON, or rich-text context.
7. **Log selectively** to support investigation without storing secrets or allowing input data to forge log structure.

## 8. Scenarios to test

| Scenario | What to verify |
|---|---|
| Duplicate query: `?page=1&page=2` | Does the application reject repeated single-valued parameters or apply a consistent policy |
| Wrong query type: `?page=1e9` or `?page=-1` | Does the parser reject out-of-schema formats and range violations |
| Query containing `returnUrl` pointing to an external host | Is redirection restricted by an allowlist |
| Changing path `/orders/A` to `/orders/B` | Does the server check authorization on order B |
| Path containing `%2e%2e`, `%2f`, or double encoding | Do proxy, server, and application layers normalize consistently; is file access restricted to the allowed directory |
| Fragment containing HTML tags or event attributes | Does the SPA render using a text sink or an appropriate sanitizer |
| URL containing tokens or personal data | Is data exposed via history, logs, telemetry, or shared links |
| URL values placed into HTML, JSON, SQL, or shell | Does each sink use context-appropriate encoding/parameterization |

When testing, send requests directly outside the browser UI to ensure the server enforces validation and authorization itself. For fragments, test in the browser because the backend does not receive this part in normal requests. Test encoded inputs, repeated parameters, oversized values, Unicode characters, and cases where parsers in different infrastructure layers might interpret values differently.

## 9. Implementation checklist

- [ ] Every query/path parameter has a schema, length limit, and occurrence count policy.
- [ ] The server validates input; client-side validation serves only user experience.
- [ ] Identity and permissions are obtained from the authenticated context, then checked on each resource.
- [ ] URL data is never concatenated directly into SQL, shell, HTML, or JavaScript.
- [ ] Paths used for file access are canonicalized and verified to reside within the allowed root directory.
- [ ] Redirect URLs or remote-fetch URLs are validated against an allowlist and network policy.
- [ ] Fragments are treated as untrusted input in SPAs and are never passed directly into `innerHTML`.
- [ ] Output is encoded according to the exact context; rich text is sanitized using a dedicated library.
- [ ] Secrets are not placed in URLs; logs and telemetry mask sensitive data.
- [ ] Testing covers repeated parameters, unusual encodings, path traversal, cross-resource access, and DOM-based XSS.

Query parameters, path parameters, and fragments are three distinct locations for passing state or identifiers, but all can carry user-controlled data. Proper structural parsing, consistent canonicalization, schema and authorization checks, and handling at the right sink reduce the risk of injection, XSS, path traversal, and data leakage.
