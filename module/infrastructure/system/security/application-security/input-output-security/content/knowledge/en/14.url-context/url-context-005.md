# Distinguishing Path, Query, Fragment, and Authority

A URL is a structure composed of multiple components, each with its own meaning and security rules. When an application accepts URLs from users, constructs links, redirects, loads resources, or calls other services, it must distinguish **authority**, **path**, **query**, and **fragment** before checking policy. Treating a URL as a single string and processing it with regex or string concatenation makes it easy to check the wrong host, misidentify the path, or overlook parameters that affect behavior.

An HTTPS URL typically takes the form:

~~~text
https://user@example.com:8443/products/item?id=42&view=full#details
\___/   \____________________/ \____________/ \____________/ \_____/
scheme        authority            path           query      fragment
~~~

Where:

- **Authority** identifies the network destination at the host and port level, optionally including user information.
- **Path** identifies the resource path within the origin or routing system.
- **Query** carries parameters associated with the resource or operation.
- **Fragment** identifies a portion of a resource or client-side state; in HTTP(S), fragments are not sent in requests to the server.

Components may contain characters that need percent-encoding, but how to encode and how to compare depend on position. Parse the URL with a standard library, inspect each component against policy, and only then use the URL.

## Learning Outcomes

After this lesson, you will be able to:

- Identify scheme, authority, path, query, and fragment in a URL.
- Explain the roles of host, port, userinfo, path segment, query parameter, and fragment identifier.
- Avoid confusing authority with a hostname string appearing elsewhere in a URL.
- Build policies for redirects, SSRF, routing, query parameters, and client-side routing.
- Encode each URL component using the appropriate API instead of encoding or concatenating the entire string.
- Distinguish data sent to the server from data processed solely by the browser.
- Test relative URLs, repeated fields, percent-encoding, IPv6, userinfo, and parser differential cases.

## 1. Overall URL Structure

A URL can have the general structure:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

Not every URL contains every component. A relative URL might contain only a path, query, or fragment. Some URIs have schemes that do not use an authority of the form //host. Therefore, do not split URLs by searching for :, /, ?, or # on the raw string.

Examples:

| URL | Authority | Path | Query | Fragment |
|---|---|---|---|---|
| https://shop.example/products/7?color=blue#reviews | shop.example | /products/7 | color=blue | reviews |
| https://api.example:8443/v1/items | api.example:8443 | /v1/items | None | None |
| https://example.com/search?q=security | example.com | /search | q=security | None |
| /account/settings?tab=privacy#password | Not present in this relative URL | /account/settings | tab=privacy | password |
| ?sort=recent#top | Inherited from base URL | Inherited from base URL | sort=recent | top |
| #section-2 | Inherited from base URL | Inherited from base URL | Inherited from base URL | section-2 |

A URL parser can return parsed and normalized properties. Use those properties instead of manually slicing strings. For relative URLs, resolve them against a trusted base URL before applying policies requiring an origin or authority.

## 2. Authority: Identifying Host and Port

Authority sits after // in a hierarchical URL and before the path, query, or fragment. Common form:

~~~text
[userinfo@]host[:port]
~~~

Main parts:

- **Userinfo:** optional user information, usually formatted as username:password@. Do not use userinfo in user-entered or displayed URLs, as it causes confusion and can expose secrets.
- **Host:** domain name, IPv4 address, or IPv6 address.
- **Port:** optional service port. If omitted, the URL parser and protocol can determine the default port.

Example:

~~~text
https://alice:secret@api.example.com:8443/v1/users
        \____________/ \_____________/ \__/
           userinfo          host      port
~~~

### Do Not Check Host by Searching for Substrings in the URL

A common mistake is checking whether a URL contains trusted.example. A hostname string can appear in userinfo, path, or query without being the real host.

Example:

~~~text
https://trusted.example@evil.example/path
~~~

In this URL, trusted.example is userinfo; the actual host is evil.example. A check like includes("trusted.example") or a regex searching for a domain string can reach the wrong conclusion.

Parse the URL and compare the hostname property against a normalized allowlist. If policy allows subdomains, check DNS label boundaries:

~~~javascript
function isAllowedHost(hostname, allowedDomain) {
  return hostname === allowedDomain ||
    hostname.endsWith("." + allowedDomain);
}
~~~

This illustrative function should only be used after the hostname has been parsed and canonicalized under the same rules. Do not compare suffixes on raw URL strings. Do not allow example.com.attacker.invalid simply because the string contains example.com.

### Hostname, IDNA, and Trailing Dots

Hostnames are case-insensitive under DNS rules. Internationalized domain names can be represented in Unicode or IDNA-compatible ASCII form. Before policy comparison, use a URL parser and consistent IDNA rules, typically comparing hostnames in canonical ASCII form.

A hostname may have a trailing dot, such as example.com. DNS may treat this as a fully qualified domain equivalent to example.com, but the application must define how to canonicalize and compare it. Do not strip trailing dots or normalize by guesswork; apply the same rule to both the allowlist and requests.

### IPv6 and Square Brackets

IPv6 literals in authority must be enclosed in square brackets:

~~~text
https://[2001:db8::10]:8443/status
~~~

Colons inside an IPv6 address are not port delimiters. A standard URL parser distinguishes the address part from the port. Do not split authority by taking the substring after the last colon or using a naive hostname regex.

### Userinfo and Displaying URLs

Userinfo in a URL can mislead viewers about the real host. Interfaces should display the parsed host rather than merely displaying the client-supplied URL string. Best practice is to reject userinfo if the feature does not need it.

Do not put username/password in a URL to transmit credentials. URLs can appear in browser history, access logs, telemetry, referrers, or screenshots. Use appropriate headers or dedicated authentication mechanisms.

### Authority and the HTTP Host Header

A URL's authority is a component within the URL identifier. HTTP requests typically carry corresponding host/port information via the Host or :authority header depending on the protocol version. Reverse proxies may forward or rewrite this information.

Applications should not trust an arbitrary Host header from the client to construct absolute URLs, identify tenants, or generate security links. Use only hosts from configuration or explicitly configured trusted proxies. If the application supports multiple hostnames, validate them against an allowlist and server-side tenant mapping.

## 3. Path: Resource Path

Path is the part after authority (if present) and before query or fragment. Example:

~~~text
https://files.example.com/downloads/2026/report.pdf?inline=false
                         \________________________/
                                    path
~~~

Path is typically used by routers to identify an endpoint or resource. It can consist of multiple segments separated by /. A path can be empty, start with /, or be a relative path depending on the URL type.

### Path Segments Are Not Query Parameters

In the URL:

~~~text
/users/42/settings?tab=security
~~~

The path is /users/42/settings; the query is tab=security. Routers typically use path to select routes and identify resources, while queries are used by the application for filtering, sorting, pagination, or presentation control.

Do not move query parameters into path or vice versa without an explicit contract. These components can have different encoding, delimiter, and authorization rules.

### Percent-Encoding in Path

A path segment can contain percent-encoded characters, such as spaces or Unicode characters. `/` is a segment separator in many URLs and may be represented as %2F in some requests. Proxies, routers, and frameworks do not always handle encoded slashes identically.

Practical rules:

- Let the URL parser/router handle the protocol-level encoding layer.
- Do not decode the path a second time in business logic.
- Do not assume %2F and / are handled identically at every layer.
- Verify dot segment rules such as . and .. using an appropriate parser.
- If an ID resides in a path segment, encode the segment individually using a standard URL API.
- Do not use a raw path string as a filesystem path.

### Path Traversal and Filesystem

URL paths and filesystem paths are two distinct concepts. A path parsed in a URL is not automatically a safe operating system path. If an endpoint accepts a filename or path, map it to a server-managed storage key instead of concatenating the URL path directly into the filesystem.

If business logic must accept relative paths, resolve against a fixed root directory, canonicalize according to filesystem semantics, and verify the resolved path lies within the root. Account for symbolic links and race conditions between check and file open operations.

Example URL:

~~~text
https://files.example.com/download/../private/secret.txt
~~~

A URL parser may normalize dot segments according to URL rules before the request is sent. Proxies or backends may also have different rules. Test the entire routing stack and ensure authorization is enforced on the final resource that the handler actually opens.

### Paths Can Be Case-Sensitive

URL paths are typically handled by the server according to application configuration and the target filesystem. Do not assume all paths are case-insensitive. /Admin and /admin may be two distinct routes, or may be mapped by the framework to the same resource.

Path canonicalization must match the actual router and backend. Do not automatically lowercase paths if the application or filesystem treats case as distinct.

## 4. Query: Parameters After the Question Mark

Query begins with ? and ends before # if a fragment exists. Example:

~~~text
https://shop.example/search?q=keyboard&page=2&sort=price
                         \____________________________/
                                      query
~~~

Queries typically contain key/value pairs, though exact syntax and interpretation depend on the application. In form URL-encoded queries, parameters are separated by &, and keys and values are typically separated by =.

### Parse Queries with Dedicated APIs

Do not manually split queries using split("&") and split("=") unless fully handling percent-encoding, plus signs, empty values, repeated fields, and special characters. Use APIs like URLSearchParams or the framework's corresponding parser.

~~~javascript
const url = new URL(requestUrl);
const params = url.searchParams;

const pageValues = params.getAll("page");

if (pageValues.length !== 1) {
  throw new Error("Expected exactly one page parameter");
}

const pageText = pageValues[0];

if (!/^[1-9][0-9]*$/.test(pageText)) {
  throw new Error("Invalid page");
}

const page = Number(pageText);

if (!Number.isSafeInteger(page) || page > 1000) {
  throw new Error("Page out of range");
}
~~~

This example specifies that page must appear exactly once, be a positive integer string, and not exceed the limit. If an API allows a default value when missing, handle missing separately rather than treating it as an empty string.

### Repeated Fields and Parameter Pollution

A query may contain the same key multiple times:

~~~text
?role=user&role=admin
~~~

One parser might take the first value, another the last value, or return an array. If gateway, cache, and application interpret them differently, policy might be checked on one value while the handler uses another. This is a source of HTTP parameter pollution.

For sensitive parameters such as redirect, tenant, role, accountId, or signature, explicitly define the allowed occurrence count. If only one value is allowed, reject when more than one is present. For list-type parameters, use an API that retrieves all values and validate each element.

### Plus Signs and Percent-Encoding

In application/x-www-form-urlencoded, `+` is typically interpreted as a space. In other URL contexts, a plus sign can be a literal character depending on the component and parser. Do not automatically replace all plus signs with spaces or manually decode a query already parsed by the framework.

Use URLSearchParams to build queries:

~~~javascript
const url = new URL("https://shop.example/search");
url.searchParams.set("q", userSearchText);
url.searchParams.set("page", "1");
~~~

The API encodes query values according to the corresponding query rules. Do not encode the entire URL after constructing it because doing so can break structural delimiters.

### Queries Are Not Inherently Harmless Data

Queries frequently appear in access logs, analytics, browser history, monitoring, and cache keys. Do not place tokens, passwords, or sensitive personal data in queries when safer transmission mechanisms exist. Queries can also affect cache behavior and authorization; clearly identify which parameters alter content or access permissions.

## 5. Fragment: The Client-Side Part After the Hash Sign

Fragment starts with # and extends to the end of the URL. Example:

~~~text
https://docs.example/guide/security#input-validation
                                      \_______________/
                                          fragment
~~~

Fragments typically identify a location within a document or client-side navigation state. In HTTP(S), fragments are **not sent in the HTTP request to the server**. The browser processes it after receiving the resource, or client-side JavaScript reads location.hash.

For example, the request to the server for the URL above essentially requests path /guide/security; the fragment input-validation is not in the request target.

### Fragments Are Still Untrusted Input

Although not sent in normal HTTP requests, fragments can be read by JavaScript:

~~~javascript
const fragment = window.location.hash;
~~~

If an application passes the fragment into innerHTML, selectors, templates, or navigation commands without validation, it can still cause DOM XSS, selector errors, or unintended client-side behavior.

Use a URL/hash parser and validate according to intent:

- If the fragment is a section ID, validate it against an identifier grammar and find the element using safe DOM APIs.
- If the fragment is an SPA route, map it to registered routes; do not use it to load modules or execute arbitrary code.
- If the fragment carries state, deserialize only under a restricted schema and never trust role/permission fields.
- When displaying fragments, use textContent; do not use innerHTML.

### Fragments Are Not a Secret Location

Fragments are typically not sent to the destination server in HTTP requests, but they can still appear in browser history, bookmarks, clipboards, screenshots, extensions, or client-side telemetry. Scripts on the page can read them. Do not place access tokens, session secrets, or sensitive data in fragments merely because the server does not receive them directly.

Some historical OAuth flows used fragments to return tokens to clients; newer designs should prefer standardized modern flows and token delivery mechanisms with PKCE, state, and proper redirect controls. Regardless of mechanism, tokens must be protected from untrusted scripts and must not be logged.

## 6. Relative URLs and Resolving Against a Base URL

URLs can be absolute or relative:

| Form | Example | How it resolves |
|---|---|---|
| Absolute URL | https://api.example/v1/items | Already has scheme and authority |
| Network-path reference | //cdn.example/assets/app.css | Inherits scheme from base URL |
| Absolute-path reference | /account/settings | Inherits scheme/authority from base URL |
| Relative-path reference | images/logo.svg | Resolves relative to base URL's path |
| Query-only reference | ?page=2 | Keeps base URL's scheme/authority/path |
| Fragment-only reference | #section | Keeps other components, replaces fragment |

If an application accepts relative URLs, it must resolve them using a base URL controlled by the server or application:

~~~javascript
const baseUrl = new URL("https://app.example/account/");
const target = new URL(userProvidedReference, baseUrl);
~~~

After resolving, check the origin or authority against policy. Do not use a client-supplied base URL, as resolution could lead to another host. For internal redirects, a safe option is to allow only same-origin relative paths and reject client-supplied schemes/authorities.

## 7. Applying Policies Per Component

No single URL check fits every purpose. Identify what the application will do with the URL.

| Purpose | Components to check | Key controls |
|---|---|---|
| Redirect | Scheme, authority/origin, path | Origin allowlist or allow only relative paths; reject userinfo |
| Server fetch/SSRF | Scheme, host, port, DNS/IP, redirect chain | Destination allowlist, block disallowed IPs, re-check after redirects, and control proxies |
| Application routing | Path and path segments | Standard router, ID parsing, authorization on final resource |
| Search/filter | Query | Per-parameter schema, repeated fields, length and value domain limits |
| SPA navigation | Fragment or client-side path | Route allowlist, do not execute content from hash |
| Link display | Authority and full URL | Display parsed host, HTML attribute encoding, and scheme policy |
| Cache key creation | Scheme, authority, path, query per cache contract | Consistent canonicalization, avoid omitting parameters affecting content |

### Redirect

Do not check only whether a URL contains an internal domain name. Parse the URL, resolve relative references with a trusted base, and compare origin or host/port against policy. If only internal redirects are allowed, confirm the final origin equals the application's origin.

~~~javascript
const base = new URL("https://app.example/");
const target = new URL(userReturnPath, base);

if (target.origin !== base.origin || target.username || target.password) {
  throw new Error("Redirect target is not allowed");
}

return redirect(target.href);
~~~

This example is only suitable when the policy is same-origin. If partner redirects are required, use an exact origin allowlist and control scheme/port.

### SSRF and Server-Side URL Fetching

When a server fetches a user-supplied URL, checking authority is an important step but insufficient. The host can resolve to loopback, private network, link-local, or internal addresses. DNS can change between check time and connection time; redirects can switch to another host.

The design must:

- Allow only necessary schemes, typically HTTPS.
- Parse hostnames with a standard URL library and canonicalize IDNA.
- Resolve DNS via a controlled resolver and verify all returned addresses against network policy.
- Block loopback, private, link-local, multicast, and special ranges unless explicitly required.
- Re-check destination addresses at connection time and after every redirect; limit redirect counts.
- Control proxies, DNS rebinding, and response timeouts/sizes.
- Do not send credentials or internal headers to untrusted hosts.

Do not merely check the hostname string and assume the request necessarily goes to that IP. Ensure the actual connection obeys the policy decision.

### Path and Authorization

Paths can contain resource IDs, but a valid ID does not prove the actor has access rights. After the router parses path segments, validate the ID type and check permissions on the resource within the correct tenant/owner scope. Do not rely on hard-to-guess paths or signed URLs to bypass required policies.

### Query and Business Rules

Query parameters can control filtering, sorting, pagination, or state. Map sort names to fixed columns:

~~~javascript
const sortColumns = Object.freeze({
  newest: "created_at",
  name: "display_name",
  price: "price"
});

const sortKey = params.get("sort") || "newest";

if (!Object.hasOwn(sortColumns, sortKey)) {
  throw new Error("Unsupported sort");
}

const orderBy = sortColumns[sortKey];
~~~

The mapped orderBy value is a server-defined identifier. When querying the database, continue using parameterized queries for values; do not concatenate raw query input into SQL.

## 8. Encode Each Component, Do Not Encode the Entire URL

URL encoding is not a single transformation applied to the entire string. Use the right API in the right place:

- Use the URL constructor to parse and resolve URLs.
- Use URLSearchParams to build query parameters.
- Use encodeURIComponent or an equivalent path-segment API for an individual path segment.
- Use the framework's URL-building APIs to avoid manual string concatenation.
- When placing a URL into HTML href or src, continue using template auto-escaping or HTML attribute encoding.
- When displaying a URL as text, use text nodes/textContent.

Example building a URL from path segment and query:

~~~javascript
const itemId = "item 42";
const url = new URL("https://shop.example");
url.pathname = "/items/" + encodeURIComponent(itemId);
url.searchParams.set("view", "full");
url.searchParams.set("q", "blue keyboard");
~~~

This example assumes itemId has been validated against the endpoint's ID schema. encodeURIComponent encodes characters belonging to the segment, but does not replace validation and does not make every string a valid ID; in particular, dots in some values can carry dot-segment meaning when a URL parser processes paths.

Do not encode an entire URL with encodeURIComponent because it encodes :, /, ?, &, and # which are structural delimiters. Conversely, do not encode an untrusted string and concatenate it into a URL without determining whether it belongs in path, query, or fragment.

### Encoding Is Not Validation

Percent-encoding only represents characters within a URL component. It does not confirm whether the scheme, host, or value is allowed. For instance, encoding a URL with a disallowed scheme does not make that target safe. Parse and check policy before use.

Similarly, a syntactically valid URL can still be an open redirect or SSRF target. Validation/policy and encoding have distinct roles.

## 9. URLs in HTML, JavaScript, and JSON

A URL can pass through multiple contexts. After parsing and checking policy, the output point must still be protected:

- **HTML attribute:** Place URLs into href or src via template auto-escaping. Do not concatenate HTML strings manually.
- **HTML text:** If only displaying the URL as text, use textContent; do not use innerHTML.
- **JavaScript:** Avoid embedding URLs into inline scripts. Pass data via JSON and use the URL API on the client.
- **JSON:** Use a standard JSON serializer. The client must still validate the URL before navigating or fetching.
- **CSS url():** Use only validated, source-restricted URLs; CSS URLs are not safe sinks by default.

Example rendering a link:

~~~javascript
const link = document.createElement("a");
link.href = validatedUrl.href;
link.textContent = "Open document";
container.appendChild(link);
~~~

Here validatedUrl must be a URL already parsed and accepted by policy. Assigning href does not replace scheme/host checks. When displaying authority to users, display validatedUrl.hostname to avoid confusing userinfo.

## 10. Example: Reviewing an Open Redirect Bug

Suppose an endpoint receives a returnUrl query parameter:

~~~text
/login?returnUrl=https://partner.example/complete
~~~

An unsafe implementation checks whether the string contains partner.example, then redirects to the original value. The URL could contain the real host in another component or use userinfo to mislead reviewers.

Fix:

1. Extract exactly one returnUrl value; reject if the parameter is repeated.
2. Parse and resolve relative URLs against a trusted base URL.
3. Reject userinfo if not required.
4. Check for HTTPS scheme.
5. Compare origin or host/port against a canonical allowlist.
6. Redirect only to the parsed and validated URL, never reverting to the raw string.

If the feature only needs internal redirects, a same-origin restriction is simpler and reduces policy surface. Error messages should not disclose internal host configurations.

## 11. Common Mistakes and Fixes

| Mistake | Why it is unsafe | Fix |
|---|---|---|
| Finding hostname with includes() | The host can reside in userinfo, path, or query | Parse URL and compare hostname/origin |
| Using regex to split authority | IPv6, userinfo, and port have dedicated grammars | Use a standard URL parser |
| Trusting userinfo or looking only before @ | The actual host may sit after @ | Reject userinfo or display parsed host |
| Comparing domains with raw suffixes | Can accept example.com.attacker.invalid | Compare exact hostname or label boundaries |
| Decoding paths multiple times | Value can change after validation | Single layer responsible per encoding layer |
| Concatenating paths into filesystem | URL paths are not safe filesystem paths | Storage keys or filesystem resolve/canonicalize |
| Parsing queries with split() | Misses repeated fields, encoding, and empty values | URLSearchParams/framework parser |
| Not defining repeated field policies | Proxies and backends may choose different values | Reject duplicates for sensitive fields |
| Assuming fragments are server-checked | Fragments are not sent in HTTP requests | Validate client-side if JavaScript uses fragments |
| Placing tokens in query/fragment | Can leak via history, logs, telemetry, or scripts | Use secure token/header mechanisms and minimize trails |
| Encoding the entire URL | Breaks structural delimiters | Encode each component with the matching API |
| Using valid URLs while skipping authorization | Valid ID/path does not grant access permissions | Check permissions on the specific resource |

## 12. Design and Code Review Checklist

- [ ] URLs are parsed with standard libraries, not split via regex or substrings.
- [ ] Schemes are checked according to usage purpose.
- [ ] Authority is properly parsed into userinfo, hostname, and port.
- [ ] Userinfo is rejected if unnecessary; the UI displays the parsed host.
- [ ] Hostnames are canonicalized per IDNA/case rules and compared with an allowlist under the same rules.
- [ ] Subdomain allowlists check DNS label boundaries, not arbitrary suffixes.
- [ ] IPv6 literals and ports are handled by a URL parser.
- [ ] Paths are handled consistently by router/parser; no second decode.
- [ ] URL paths are never used directly as filesystem paths.
- [ ] Queries are parsed with dedicated APIs; repeated fields, empty values, and data types have clear policies.
- [ ] Fragments are treated as untrusted input if read by JavaScript; no secrets placed in fragments.
- [ ] Relative URLs are resolved against a trusted base URL and checked for origin.
- [ ] Redirects and SSRF have dedicated policies for scheme, host, port, DNS/IP, and redirect chains.
- [ ] Each path segment/query value is encoded individually; entire URLs are not encoded.
- [ ] URLs output into HTML/JavaScript/JSON/CSS receive additional handling matching the sink.
- [ ] Authorization is checked on the final resource, not relying on IDs or hard-to-guess URLs.
- [ ] Tests cover userinfo, domain suffixes, IPv6, encoded slashes, dot segments, duplicate queries, fragments, and relative URLs.

## Conclusion

Authority, path, query, and fragment have distinct roles in a URL and must be parsed and checked under separate policies. Authority determines host/port; path routes resources; query passes parameters; fragment is usually processed client-side and does not travel in HTTP requests. Use a standard URL parser, canonicalize host and path according to exact semantics, define repeated field handling, validate redirects/SSRF against actual destinations, and encode each component with the corresponding API. A syntactically valid URL does not prove a safe destination or that the caller has access permissions; authorization and output encoding at each sink must still be enforced separately.
