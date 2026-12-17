# Do Not Blindly Encode the Entire URL

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **URL context** chapter. It explains how to safely build and handle URLs by parsing the structure first, encoding each component properly, and validating the target according to policy. A URL is a structure with meaningful delimiters: scheme, authority, path, query, and fragment. Each part has its own rules. Encoding an entire URL string with a function intended for a single component can break the structure; using a general URI encoding function on a user-controlled value can let delimiters slip through and change the URL's meaning.

The security goal is to maintain the boundary between data and URL syntax. Parse the URL with an appropriate parser, insert data into the right component using dedicated APIs, validate scheme/host/path against business rules, avoid repeated encoding/decoding, and apply additional encoding for the final output context such as an HTML attribute or JSON.

## 1. A URL Is a Structure, Not an Arbitrary Text String

An absolute URL typically takes the form:

~~~text
scheme://authority/path?query#fragment
~~~

Example:

~~~text
https://shop.example.test/products/blue-shirt?color=navy&size=m#details
~~~

The components have distinct roles:

| Component | Meaning | Example |
|---|---|---|
| Scheme | Protocol or how the resource is handled. | `https` |
| Authority | Host, optionally accompanied by port and user information. | `shop.example.test` |
| Path | Path to the resource or route. | `/products/blue-shirt` |
| Query | Additional parameters after the question mark. | `color=navy&size=m` |
| Fragment | Client-side position or state after the hash sign. | `details` |

Characters such as `:`, `/`, `?`, `#`, `&`, and `=` carry structural meaning in specific positions. Characters like spaces, Vietnamese diacritics, or quotes may require percent-encoding when appearing in a component. However, not every delimiter needs to be encoded in every position.

For example, `&` in a query normally separates key/value pairs; if it is data inside a parameter's value, it must be encoded so it does not create an extra parameter. `/` separates path segments; if it is part of a single ID, it must be treated as segment data. Proper encoding depends on where the data will be placed.

Therefore, before encoding, answer two questions:

1. Is this string a complete URL controlled by the application, or just a value to be inserted into a URL?
2. Will the value reside in a path segment, query key, query value, fragment, or another component?

Without identifying the target component, you cannot choose the right encoding method.

## 2. Percent-Encoding and Character Groups

Percent-encoding represents a byte with a percent sign followed by two hexadecimal digits. For modern URLs, Unicode text is typically converted into UTF-8 bytes first, and then each byte needing encoding is represented by a percent escape and a pair of hex digits.

For example, a Vietnamese character can occupy multiple UTF-8 bytes; thus one character does not necessarily correspond to a single escape. When testing, inspect the byte sequence or the post-parse value, not just the displayed string.

Three conceptual groups can be distinguished:

- **Unreserved characters:** ASCII letters, digits, hyphens, periods, underscores, and tildes can appear directly in many components under URI rules.
- **Reserved characters:** characters such as `:`, `/`, `?`, `#`, `[`, `]`, `@`, `!`, `&`, `'`, `(`, `)`, `*`, `+`, `,`, `;`, `=` have delimiter or syntactic meaning in certain components.
- **Characters requiring component-specific encoding:** spaces, control characters, non-ASCII characters, and reserved characters when used as data rather than delimiters.

Do not write your own encoding table by replacing a few common characters. An encoder must handle UTF-8 bytes, invalid characters, and exact component rules. Also remember that percent-encoding is not secret encryption; URLs can still appear in history, logs, referrers, proxies, or monitoring systems.

## 3. Why Not Blindly Encode the Entire URL?

There are two common opposing mistakes.

### Using encodeURIComponent for the Entire URL

`encodeURIComponent` is intended for a single component, such as a query value or path segment. It encodes even the delimiters required for the URL to function as a structure.

~~~js
const rawUrl = "https://shop.example.test/search?q=áo xanh&sort=price";
const wrong = encodeURIComponent(rawUrl);
~~~

As a result, `:`, `/`, `?`, `=`, `&`, and many structural characters are encoded. The resulting string is no longer a URL with the original components; it is an encoded value. If passed where a URL is expected, a browser may treat it as a relative URL or a string without a valid scheme.

The fix is not arbitrary decoding afterward. Parse the URL or construct a new URL, and only encode the component containing data.

### Using encodeURI for a Whole URL Containing Untrusted Data

`encodeURI` preserves many URL delimiters such as `?`, `&`, `=`, `#`, and `/` because it assumes the input is already a structured URI. If untrusted data is concatenated into the URL before calling this function, delimiters in the data can retain their syntactic meaning.

~~~js
const userSearch = "áo xanh&admin=true";
const rawUrl = "https://shop.example.test/search?q=" + userSearch;
const encoded = encodeURI(rawUrl);
~~~

In this example, the `&` belongs to the search value but can still be interpreted as a query delimiter. The result may contain an unintended extra parameter. This is a boundary failure between data and syntax.

### Selection Rules

| API/approach | Appropriate scope | Do not use when |
|---|---|---|
| `encodeURI` | Encoding an already-structured URI where delimiters must be preserved. | Building a URL from untrusted values or encoding an individual query value/path segment. |
| `encodeURIComponent` | Encoding a single component value, such as a path segment or manually assembled query value. | Encoding an entire URL or a string already containing delimiters that must be preserved. |
| `URL` | Parsing, normalizing structure, and manipulating absolute URLs or relative URLs with an explicit base. | Replacing a scheme/host allowlist policy; a parser does not automatically decide which URLs are allowed. |
| `URLSearchParams` | Creating, reading, and updating query parameters under form URL encoding rules. | Handling paths, schemes, hosts, or fragments as if they were queries. |
| Framework URL APIs | Building routes according to the framework's contract. | Bypassing route checks, access permissions, or redirect rules. |

No single encoding function fits every position. Choose the API based on the component and the semantics of the data.

## 4. Using URL and URLSearchParams to Build URLs

When you have a trusted base URL and need to add query parameters, use `URL` and `URLSearchParams` instead of string concatenation:

~~~js
const url = new URL("/search", "https://shop.example.test");

url.searchParams.set("q", userSearch);
url.searchParams.set("sort", "price");
url.searchParams.set("page", String(pageNumber));

const requestUrl = url.href;
~~~

`URLSearchParams` handles key/value serialization automatically. Do not call `encodeURIComponent` before passing values to `searchParams.set`; pre-encoding causes the API to encode the percent sign again and create double-encoding.

Incorrect example:

~~~js
const params = new URLSearchParams();
params.set("q", encodeURIComponent(userSearch));
~~~

Correct example:

~~~js
const params = new URLSearchParams();
params.set("q", userSearch);
~~~

`URLSearchParams` typically serializes spaces as `+`, following application/x-www-form-urlencoded rules. When parsing queries under the same rules, `+` is interpreted as a space. If an actual plus sign needs to be represented in the value, the serializer encodes it appropriately. Do not manually swap `+` and `%20` on the serialized string without confirming the endpoint's contract.

When there are multiple values with the same name, clearly decide whether to use `set` or `append`:

- `set(name, value)` replaces existing values for the key with a single value.
- `append(name, value)` adds another value for the same key.
- `get(name)` returns the first value.
- `getAll(name)` returns all values.

Backend and frontend must agree on how repeated query keys are handled. If one layer uses the first value and another uses the last value, requests can be interpreted differently across gateway, framework, and application. For sensitive parameters like redirect targets, tenants, roles, or formats, repeated keys should be rejected if the contract does not allow them.

## 5. Encode Path Segments, Do Not Encode the Entire Path

Paths are divided into segments by `/`. If an ID or resource name is a single piece of data, encode it as an individual segment. Do not encode the entire path because that encodes the structural `/` delimiters; also do not let `/` in data create new segments.

Example:

~~~js
function buildProductUrl(productId) {
  const url = new URL("/products/", "https://shop.example.test");
  const segment = encodeURIComponent(productId);

  url.pathname = "/products/" + segment;
  return url;
}
~~~

If `productId` contains `/`, `encodeURIComponent` encodes that slash within the component. However, you must test the actual behavior of the URL parser, reverse proxy, and framework router, because some layers may decode `%2F` before routing. For identifiers that must not contain slashes, a better policy is to reject slashes and disallowed separators at the validation layer; percent-encoding should not be used to bypass identifier contracts.

If multiple segments need to be joined, encode each segment and join them with fixed `/` delimiters:

~~~js
const segments = ["users", userId, "documents", documentId];
const path = "/" + segments.map(encodeURIComponent).join("/");
~~~

Here, the `/` characters are generated by the application to separate segments. Each individual value is encoded before being placed in the path. Do not pass an entire user-supplied path into this concatenation.

For routes with complex structures, prefer the framework's router or URL builder. Path segment encoding does not replace resource access control, path traversal prevention, or verifying that an ID exists.

## 6. Query Keys, Query Values, and Fragments

A query can contain multiple key/value pairs. Each key and value must be encoded according to query rules, while defining policies for repeated keys, ordering, and disallowed parameters.

Example using `URLSearchParams`:

~~~js
const url = new URL("/reports", "https://portal.example.test");

url.searchParams.set("filter", userFilter);
url.searchParams.set("owner", selectedOwner);
url.searchParams.set("page", "2");
~~~

Do not assemble queries via unencoded string concatenation:

~~~js
// Unsafe: userFilter can alter the query structure.
const url = "/reports?filter=" + userFilter + "&page=2";
~~~

If you must process a raw query string provided by a specialized protocol, use a format-appropriate parser. Do not manually split on `&` and `=` if the parser must handle percent-encoding, equals signs inside values, repeated keys, or Unicode characters.

Fragments start with `#` and are typically handled client-side by the browser; they are not sent to the server in standard HTTP requests. When placing data into a fragment, encode the component appropriately and do not use fragments to store secrets because URLs can be recorded in history, client-side logs, screenshots, or shares. If a fragment controls client-side routing, parse and validate the route/state against an allowlist.

## 7. Parsing and Validating Complete User-Supplied URLs

Sometimes a product allows users to enter complete URLs, such as profile links, webhook callbacks, or redirects. This case differs from adding a value to a query. Do not encode the entire input to turn it into a URL; parse it into its components and validate against policy.

Example accepting only HTTPS links to approved hosts:

~~~js
const allowedHosts = new Set([
  "docs.example.test",
  "support.example.test"
]);

function validateExternalUrl(rawValue) {
  let parsed;

  try {
    parsed = new URL(rawValue);
  } catch {
    return null;
  }

  if (parsed.protocol !== "https:") return null;
  if (!allowedHosts.has(parsed.hostname)) return null;
  if (parsed.username || parsed.password) return null;

  return parsed;
}
~~~

Validate after parsing, because the URL parser handles details like host, port, IDN, and URL representation forms. Compare hostnames on exact boundaries. If subdomains must be allowed, use a dot-boundary rule; checking strings with only `endsWith("example.test")` can accept a different hostname that merely happens to end with the same string.

If a feature only permits internal URLs, parse against a trusted base origin and check the resulting `origin`:

~~~js
function validateInternalUrl(rawValue) {
  let parsed;

  try {
    parsed = new URL(rawValue, window.location.origin);
  } catch {
    return null;
  }

  if (parsed.origin !== window.location.origin) return null;
  if (parsed.username || parsed.password) return null;

  return parsed;
}
~~~

A URL of the form `//other-host/...` can resolve to an off-origin absolute URL when a base is provided. Therefore, checking that the raw string starts with `/` is insufficient. Inspect the parsed URL and allow only necessary routes.

A parser does not by itself determine whether a URL is safe. A URL that parses successfully may still use a disallowed scheme, host, or route. You must explicitly define the redirect policy, host allowlist, port, path, credentials, and fragment handling.

## 8. Open Redirects and Navigation URLs

A redirect endpoint typically receives parameters such as `next`, `returnTo`, or `redirect`. If the application accepts an arbitrary absolute URL and redirects to it, an attacker can leverage a trusted domain to send users to a phishing site.

Mitigations:

- Prefer receiving a route ID or allowlisted internal path rather than a full URL.
- If accepting a URL, parse it with the URL API and verify origin/host against policy.
- Reject unsupported schemes, credentials in the URL, and off-list hosts.
- Do not encode the entire URL to obscure the real destination; encoding does not replace validation.
- Explicitly handle relative, absolute, and protocol-relative URLs.
- Test multi-step redirects, including cases where the target endpoint also has a redirect parameter.

Route allowlist example:

~~~js
const redirectRoutes = {
  dashboard: "/dashboard",
  settings: "/account/settings",
  help: "/help"
};

function chooseRedirect(routeKey) {
  return redirectRoutes[routeKey] || "/dashboard";
}
~~~

Client-side checks do not replace server-side checks. If the server performs an HTTP redirect, the server itself must enforce the target policy; do not trust a value already checked by the frontend.

## 9. URL Encoding Is Not HTML Attribute Encoding

A valid URL may still need additional encoding when placed into HTML. Percent-encoding handles data inside URL components. HTML attribute encoding keeps the URL value within the boundaries of the HTML attribute.

Server template example:

~~~html
<a href="{{ url }}">Open link</a>
~~~

The template engine must auto-escape for the HTML attribute context. The `url` value must have already been constructed and validated under URL policy beforehand. These two steps protect two different boundaries:

1. Parse/build the URL and encode each URL component.
2. When rendering into HTML, use HTML attribute encoding or appropriate auto-escaping.

Do not use HTML entities like `&amp;` in place of query encoding when constructing a URL. When rendering HTML, `&` inside an attribute may be serialized as `&amp;`; the browser decodes HTML entities when reading the attribute, and then the URL parser processes the query. Do not manually HTML-encode before passing values into `URLSearchParams`, otherwise the URL value will contain literal entities.

Similarly, when returning a URL in JSON, use a JSON serializer. URL percent-encoding does not replace JSON serialization. If setting a URL via DOM APIs, you must still validate the URL before assigning it to `href` or `src`.

## 10. Double-Encoding and Double-Decoding

A common mistake is encoding a value multiple times across different layers. For example, a `%` sign is already encoded as `%25`; if encoded again, the `%` of the previous escape becomes `%25` and the string is no longer interpreted as intended. When decoding multiple times, data can mutate after validation has already run.

Operational rules:

- Define which layer is responsible for encoding each component.
- Encode raw values only once at the boundary where they are placed into a URL component.
- Do not re-encode values already processed by a URL serializer.
- Parse the URL before reading components; do not decode the entire URL and re-parse it.
- Decode according to protocol rules exactly once at the appropriate boundary.
- If data is invalid or contains malformed escapes, reject it rather than trying multiple decoding passes.
- Do not validate one form and then use a different form after decoding/normalizing.

`decodeURIComponent` can throw `URIError` if the string contains invalid percent escapes or invalid UTF-8 byte sequences. Handle errors explicitly and do not proceed with an unexpected fallback value.

Example wrapper with error handling:

~~~js
function decodeComponentOnce(rawValue) {
  try {
    return decodeURIComponent(rawValue);
  } catch {
    throw new Error("INVALID_URL_ENCODING");
  }
}
~~~

This function only illustrates decoding a single component under a specific contract. Do not apply it to an entire URL. When using `URLSearchParams`, the parser already handles query encoding; manual decoding again is usually unnecessary.

## 11. Canonicalization and Path Traversal

URLs can have multiple representations for a path or component. Parsers may normalize dot segments, hosts, or encodings according to URL rules. Proxies, web servers, frameworks, and applications may differ on when they decode. If layers interpret them differently, security checks may be applied to one value while the router or file handler uses another.

For security-sensitive paths:

- Parse using the same library or rules as the routing component whenever possible.
- Canonicalize before checking allowlists/path policies, following the framework's exact order.
- Do not decode once at the gateway and decode again in the application unless explicitly specified by the contract.
- Define how encoded slashes, backslashes, dot segments, trailing dots, and OS separators are handled.
- Use safe filesystem APIs, resolve paths under a fixed root directory, and verify the result; do not rely on path string concatenation.
- Check symlinks and filesystem permissions if the application opens files.
- Prefer internal identifiers rather than letting clients send filesystem paths.

Percent-encoding is not a path traversal defense. An encoded path segment can still be decoded at a downstream layer. If business rules require an ID without separators or dot segments, validate and reject such values per policy; do not try to make them valid by encoding them.

Also do not blindly decode every `%xx` sequence to "see the real URL." Let the URL parser and framework do this exactly once per protocol, then apply policy to the canonical value that the route handler actually uses.

## 12. URLs in Server-Side Fetch Features

If the backend accepts a URL to fetch images, previews, webhooks, or import content, this is a different boundary from URLs used for browser navigation. Risks include server-side request forgery (SSRF), internal address access, redirects to disallowed hosts, and DNS rebinding.

Encoding the URL alone does not address these risks. A fetch workflow needs:

1. Parse the URL and allow only necessary schemes, typically HTTPS.
2. Check the hostname against an allowlist or explicit business policy.
3. Resolve DNS and check the destination IP address against network policy; reject loopback, private, link-local, and sensitive ranges if not needed by the feature.
4. Re-validate after every redirect or disable automatic redirects.
5. Limit ports, timeouts, redirect counts, response sizes, and content types.
6. Prevent user-submitted URLs from accessing metadata services or internal administrative endpoints.
7. Enforce network egress policies at the infrastructure layer as an additional defense.

A simple hostname allowlist may be insufficient if the hostname resolves to a disallowed address or changes between check time and connection time. Target validation must be bound to the actual connected IP address and how the HTTP client handles DNS/redirects.

## 13. Testing URL Encoding by Component

A test suite should cover each component and verify post-parse values, not just compare serialized strings.

| Component | Test data | What to verify |
|---|---|---|
| Path segment | Spaces, Vietnamese text, `/`, `%`, `?`, `#`, `.`, and `..`. | A single value does not create extra segments or unintended delimiters; the route receives the exact ID. |
| Query value | `&`, `=`, `+`, spaces, `%`, `#`, Unicode, and empty strings. | The value is preserved after serialize/parse; no new parameters are introduced. |
| Query key | Unicode characters, delimiters, repeated keys. | Keys are parsed consistently; duplicate key policies are enforced. |
| Fragment | `#`, spaces, Unicode, and route state. | Fragments do not alter query/path; client parses against an allowlist. |
| Full URL | Unusual schemes, unusual hosts, ports, credentials, protocol-relative, and relative URLs. | Successful URL parsing is insufficient; scheme/origin/host/route policies are enforced. |
| HTML output | URLs containing `&`, quotes, and special characters. | URL encoding and HTML attribute encoding occur at the right layers. |
| Encoding edge | Malformed percent escapes, invalid UTF-8, double encode/decode. | Parser rejects malformed input; no double-decoding or layer discrepancy. |

Specific tests should include:

- Supplying a query value containing `&` and `=`; verifying that after parsing there is only one value for the expected key.
- Supplying a path ID containing a slash; verifying the application rejects it or handles it as a single segment per policy.
- Supplying a string with a literal `%`; verifying it is not unintentionally encoded/decoded multiple times.
- Sending repeated keys for a sensitive parameter; verifying the API rejects them or applies a consistent rule.
- Comparing the URL before and after passing through the proxy, framework router, and application handler.
- Attempting a redirect to an off-allowlist host; verifying the server rejects it.
- Attempting a URL with an allowed host that redirects to a disallowed address in a server-side fetch flow.
- Verifying a URL rendered in HTML does not break attribute structure and still navigates to the validated destination.

## 14. Comprehensive Example: Building a Search URL

Suppose a search page receives a search phrase, filter, and current page from the user. The URL should be built with a fixed path and query values added via API:

~~~js
function buildSearchUrl(queryText, category, page) {
  const url = new URL("/search", "https://shop.example.test");

  url.searchParams.set("q", queryText);
  url.searchParams.set("category", category);
  url.searchParams.set("page", String(page));

  return url;
}

const searchUrl = buildSearchUrl(
  "áo xanh&sort=admin",
  "clothing",
  2
);
~~~

The `&sort=admin` part is data inside the `q` value. `URLSearchParams` encodes it inside the value instead of creating a new `sort` parameter. The application must still validate category and page against a schema, limit query length, rate-limit searches, and check authorization if results contain private data.

If the URL is rendered as an HTML link, the template must auto-escape the attribute. If returned in JSON, use a JSON serializer. If sent to a backend fetch, apply a separate SSRF policy. A properly component-built URL only solves structure; it does not by itself prove that the target or action is permitted.

## 15. Implementation Checklist

- [ ] Identified which URL component the data belongs in: path segment, query key/value, or fragment.
- [ ] Not using `encodeURIComponent` on the entire URL.
- [ ] Not relying on `encodeURI` to protect untrusted data concatenated into a URL.
- [ ] Using `URL` to parse/build structure and `URLSearchParams` for queries.
- [ ] Encoding each path segment independently; `/` separators are generated by the application.
- [ ] Not pre-encoding values passed to `URLSearchParams`; avoiding double-encoding.
- [ ] Repeated query keys handled under a unified policy across gateway, framework, and backend.
- [ ] Complete user-supplied URLs parsed and checked for scheme, origin, host, port, credentials, and route.
- [ ] Redirects limited to permitted routes/hosts; enforced on the server.
- [ ] Paths canonicalized per router rules; no multiple decodes and path traversal controls in place.
- [ ] URL percent-encoding kept separate from HTML attribute encoding and JSON serialization.
- [ ] Server-side fetches enforce SSRF, DNS, destination IP, redirect, port, timeout, and response size controls.
- [ ] Tests cover Unicode, delimiters, `%`, `+`, spaces, repeated keys, malformed escapes, and proxy/router layers.
- [ ] URLs containing tokens or sensitive data are not logged unnecessarily; query secrets are redacted.

## 16. Conclusion

Do not blindly encode the entire URL because a URL consists of multiple components with distinct delimiters and rules. `encodeURIComponent` is suitable for a single component value; `encodeURI` preserves URI delimiters and does not protect untrusted data concatenated into a URL. Use a URL parser and `URLSearchParams` to build the structure, encode each path segment or query value in its right place, validate complete URLs against policy, and avoid repeated decoding. Finally, handle HTML attributes, JSON, and server-side fetches separately: URL encoding preserves URL structure, while other layers have their own security boundaries.
