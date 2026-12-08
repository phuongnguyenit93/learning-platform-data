# Query parameters: structure, encoding, and security

## 1. What is a query parameter?

A **query parameter** is a name/value pair or piece of data placed in the query section of a URL, starting after the `?` character. For example:

~~~text
https://shop.example.test/products?category=books&page=2&sort=price
~~~

In this URL:

- Scheme: `https`
- Host: `shop.example.test`
- Path: `/products`
- Query: `category=books&page=2&sort=price`
- Fragment: none

Queries are typically used to pass filters, search terms, pagination, sort order, display options, or business parameters. When a browser sends an HTTP request to that resource, the query usually appears in the request-target:

~~~http
GET /products?category=books&page=2&sort=price HTTP/1.1
Host: shop.example.test
~~~

Unlike a **fragment** starting with `#`, a query is normally sent to the server. Consequently, it can appear in access logs, proxy logs, monitoring systems, browser history, cache keys, and certain navigation headers such as `Referer` depending on policy.

This lesson belongs to the **URLs and Encoding** chapter of the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module. The goal is to understand how to read, build, encode, and validate query parameters to avoid discrepancies across browsers, proxies, frameworks, and backends; while defending against XSS, SQL injection, open redirects, SSRF, parameter pollution, and sensitive data leakage.

### Learning Objectives

After this lesson, learners will be able to:

1. Parse queries in URLs and distinguish queries from paths, fragments, and origins.
2. Use `URL` and `URLSearchParams` to create, read, modify, and encode queries properly.
3. Understand percent-encoding, `+` signs, Unicode, empty values, repeated parameters, and parameter ordering.
4. Identify parser/canonicalization discrepancies that can create parameter pollution or validation bypasses.
5. Validate query parameters on the server against schemas, data types, allowlists, length limits, and business permissions.
6. Recognize how queries can lead to XSS, SQL injection, open redirects, SSRF, cache poisoning, or secret leakage.
7. Verify behavior using DevTools, Network, URL parsers, and a test endpoint.

## 2. Query structure in a URL

Example:

~~~text
https://api.example.test/v1/products?category=books&page=2&tag=security#results
                                               └────────────────────────┘
                                                         query
~~~

A general URL can consist of:

~~~text
scheme://host[:port]/path?query#fragment
~~~

| Component | Example | Sent in normal HTTP request-target? | Role |
| --- | --- | --- | --- |
| Scheme | `https` | Not part of request-target | Selects protocol. |
| Host | `api.example.test` | Typically passed via Host/:authority | Target server. |
| Path | `/v1/products` | Yes | Selects resource/route. |
| Query | `category=books&page=2` | Yes | Parameters for the resource or application. |
| Fragment | `results` | **No** | Client-side navigation/state. |

The query starts at the first `?` before the fragment. The `#` character ends the query in URL syntax and begins the fragment. If a query contains `#` as data, that character must be percent-encoded as `%23`.

Example:

~~~text
/search?q=red%23blue
~~~

Here `%23` is data inside the `q` value, not a fragment delimiter.

### 2.1. Queries do not have a single mandatory structure for every application

Many applications use the common format:

~~~text
?name=value&name2=value2
~~~

This is the common representation of `application/x-www-form-urlencoded` and `URLSearchParams`. However, servers and frameworks may support different conventions:

~~~text
?tag=security&tag=browser
?tag[]=security&tag[]=browser
?filter[status]=active
?sort=price,desc
?ids=12,15,18
~~~

Never assume every server interprets the forms above identically. Repeated data can be parsed as an array, take the first value, take the last value, or be rejected. Define the exact API contract and test the actual parser.

## 3. Query parameters and URL encoding

A URL has a set of characters allowed to appear directly and characters with structural delimiter meaning. When a value contains special characters, it is usually represented via **percent-encoding**: a `%` sign followed by two hexadecimal digits representing the byte.

Examples:

| Data character | Common percent-encoded representation |
| --- | --- |
| Space | `%20` or `+` in form encoding |
| `&` | `%26` |
| `=` | `%3D` |
| `?` | `%3F` |
| `#` | `%23` |
| `+` | `%2B` |
| `%` | `%25` |
| `/` | `%2F` when encoding inside a component is needed |

For example, suppose a search value is `C++ & web security?`. If concatenated unencoded, `+`, `&`, and `?` can be misinterpreted under URL syntax.

Do not write custom encoding functions that replace only a few characters. A safer approach is letting standard URL APIs handle the component:

~~~js
const url = new URL("https://shop.example.test/search");
url.searchParams.set("q", "C++ & web security?");

console.log(url.href);
// https://shop.example.test/search?q=C%2B%2B+%26+web+security%3F
~~~

In the example above, `URLSearchParams` applies form URL encoding rules: spaces are represented as `+`, and literal plus characters are encoded as `%2B`.

### 3.1. Plus signs can have two meanings

This is a common source of bugs:

- In `application/x-www-form-urlencoded`, `+` represents a space when parsed.
- To pass a literal plus character, it must be encoded as `%2B`.
- In some other URL contexts, `+` can be a literal character; do not blindly apply form encoding rules to every part of a URL.

Example:

~~~js
const params = new URLSearchParams("q=C++");
console.log(params.get("q")); // "C  "
~~~

The two plus signs are parsed into two spaces per `URLSearchParams` rules. If you want the value `C++`:

~~~js
const params = new URLSearchParams();
params.set("q", "C++");
console.log(params.toString()); // "q=C%2B%2B"
~~~

### 3.2. Unicode and percent-encoding

Vietnamese values or non-ASCII characters are encoded via UTF-8 bytes and then percent-encoded:

~~~js
const params = new URLSearchParams();
params.set("q", "bảo mật trình duyệt");

console.log(params.toString());
// q=b%E1%BA%A3o+m%E1%BA%ADt+tr%C3%ACnh+duy%E1%BB%87t
~~~

When parsed with `URLSearchParams`, the data is decoded back into a Unicode string:

~~~js
const parsed = new URLSearchParams(
  "q=b%E1%BA%A3o+m%E1%BA%ADt"
);
console.log(parsed.get("q")); // "bảo mật"
~~~

Do not decode multiple times simply because data still contains `%xx`. If a valid value contains the literal string `%2F`, repeated decoding can turn it into `/` and alter its meaning.

### 3.3. Encode components, not the entire URL

`encodeURIComponent` is suitable for encoding a single value when constructing a URL manually:

~~~js
const query = "C++ & web security?";
const url = "/search?q=" + encodeURIComponent(query);

console.log(url);
// /search?q=C%2B%2B%20%26%20web%20security%3F
~~~

However, for queries with multiple parameters, `URLSearchParams` is cleaner and less error-prone:

~~~js
const url = new URL("/search", location.origin);
url.searchParams.set("q", query);
url.searchParams.set("page", "1");
~~~

Do not run `encodeURIComponent` on the **entire URL** after assembling scheme, host, path, and delimiters. Doing so encodes `:`, `/`, `?`, and `&`, breaking the intended URL structure.

## 4. Reading and building queries with standard Web APIs

### 4.1. `URL` and `URLSearchParams`

~~~js
const url = new URL(
  "https://shop.example.test/products?category=books&page=2"
);

console.log(url.origin);   // "https://shop.example.test"
console.log(url.pathname); // "/products"
console.log(url.search);   // "?category=books&page=2"

console.log(url.searchParams.get("category")); // "books"
console.log(url.searchParams.get("page"));     // "2"
~~~

Use `URL` to parse and keep URL parts separate; use `URLSearchParams` to manipulate the query.

Creating a new URL:

~~~js
const endpoint = new URL(
  "/v1/products",
  "https://api.example.test"
);

endpoint.searchParams.set("category", "books");
endpoint.searchParams.set("page", "2");
endpoint.searchParams.set("sort", "price");

console.log(endpoint.href);
// https://api.example.test/v1/products?category=books&page=2&sort=price
~~~

This avoids errors when values contain delimiters or Unicode.

### 4.2. Key methods

| API | Behavior | Example |
| --- | --- | --- |
| `get(name)` | Returns the first value with that name, or `null` if absent | `params.get("page")` |
| `getAll(name)` | Returns all values with that name in order | `params.getAll("tag")` |
| `has(name)` | Checks whether the key exists | `params.has("sort")` |
| `set(name, value)` | Sets the value; deletes any other duplicate-named entries | `params.set("page", "2")` |
| `append(name, value)` | Appends a new pair, even if the key already exists | `params.append("tag", "browser")` |
| `delete(name)` | Removes all pairs with that key | `params.delete("debug")` |
| `toString()` | Serializes the query without a leading `?` | `params.toString()` |
| `sort()` | Sorts pairs by key name in UTF-16 order | `params.sort()` |

Example:

~~~js
const params = new URLSearchParams();
params.append("tag", "security");
params.append("tag", "browser");

console.log(params.get("tag"));    // "security"
console.log(params.getAll("tag")); // ["security", "browser"]

params.set("tag", "web");
console.log(params.getAll("tag")); // ["web"]
~~~

`set` replaces all pairs with the same name with a single value; `append` adds a new pair. Picking the wrong method can drop data or accidentally create duplicate parameters.

### 4.3. Reading the current query

~~~js
const params = new URLSearchParams(window.location.search);

const searchTerm = params.get("q") ?? "";
const pageText = params.get("page") ?? "1";
~~~

`location.search` includes the leading `?` if a query is present. `URLSearchParams` accepts that string directly.

Avoid parsing with:

~~~js
// Avoid: error-prone with encoding, &, =, Unicode, and empty values.
const pairs = location.search.slice(1).split("&");
~~~

Manual string splitting typically mishandles percent-encoding, repeated keys, equals signs inside values, plus signs, and edge cases. Use standard APIs and validate the results.

## 5. Query states that must be distinguished

The following URLs do not necessarily have the same meaning:

~~~text
/search
/search?q
/search?q=
/search?q=books
/search?q=books&q=security
/search?Q=books
~~~

| Form | Common reading via `URLSearchParams` | Point to note |
| --- | --- | --- |
| No key `q` | `get("q") === null` | Parameter was not sent. |
| `?q` | `get("q") === ""` | Key is present with an empty value. |
| `?q=` | `get("q") === ""` | Empty value is written explicitly. |
| `?q=books` | `get("q") === "books"` | Single value. |
| `?q=books&q=security` | `get("q") === "books"`; `getAll` returns both | Backend parser may differ. |
| `?Q=books` | `get("q") === null` | Key names are case-sensitive in the API. |

If an API requires exactly one value for `page` or `sort`, do not call `get` and silently ignore repeated values. Define an explicit policy: reject duplicates, accept strictly one value, or explicitly define an array.

### 5.1. Repeated query parameters and HTTP Parameter Pollution

**HTTP Parameter Pollution (HPP)** occurs when the same parameter name appears multiple times and different system components interpret it differently.

Example:

~~~text
/transfer?amount=10&amount=1000
~~~

A reverse proxy might take the first value, a framework might take the last value, or a validation layer might check only the first value while business code uses the last value. An attacker can thus induce a **parser differential**: layers look at the same URL yet do not understand the same request.

Other forms:

~~~text
?role=user&role=admin
?redirect=/safe&redirect=https://outside.test
?filter[status]=active&filter[status]=all
~~~

There is no single universal way to handle duplicates. Depending on the API contract, the server can:

- Reject single-value keys if they appear multiple times.
- Explicitly declare multi-value keys and parse them into a list.
- Normalize exactly once at the input boundary and pass the validated structure downstream.
- Ensure validation, authorization, and business logic use **the exact same normalized value**.

Do not rely on parameter ordering or assume a framework always picks first/last without verifying the actual version and configuration.

## 6. Validating queries on the server

Query parameters are client-controlled data. Even if the frontend constructs URLs via forms or application code, users can modify requests via the address bar, DevTools, proxies, or other HTTP clients.

A validation workflow should include:

1. Defining the allowlist of permitted keys for the endpoint.
2. Defining which keys are single-valued and which are multi-valued; rejecting out-of-contract duplicates.
3. Checking data types, syntax, value ranges, and length limits.
4. Normalizing consistently; avoiding multiple decodes or meaning changes across layers.
5. Verifying the user's permission for the referenced resource.
6. Using query parameters as **inputs**, never as proof of privilege or identity.
7. Applying rate limits, pagination caps, and query cost limits to prevent resource abuse.

### 6.1. Pagination validation example

Do not blindly treat query values as numbers or pass them straight into a database:

~~~js
const params = new URLSearchParams(location.search);
const rawPage = params.get("page");

function parsePage(value) {
  if (value === null) return 1;
  if (!/^[1-9][0-9]{0,3}$/.test(value)) return null;

  const page = Number(value);
  if (!Number.isSafeInteger(page) || page > 1000) return null;
  return page;
}

const page = parsePage(rawPage);

if (page === null) {
  throw new Error("Invalid page parameter");
}
~~~

This example caps the maximum page number to prevent requests that retrieve excessive data. Real APIs must define defaults, consistent error responses, and separate page size limits.

### 6.2. Allowlist for sort/filter

~~~js
const allowedSorts = new Set([
  "name",
  "price",
  "createdAt"
]);

const requestedSort = params.get("sort") ?? "createdAt";
const sort = allowedSorts.has(requestedSort)
  ? requestedSort
  : "createdAt";
~~~

If a query is used to select column names or SQL expressions, **never** interpolate user-supplied strings directly into SQL statements. Parameterized queries typically bind **values**, whereas column names/order directions must be mapped from an allowlist to server-controlled constant identifiers.

### 6.3. Validation does not replace authorization

Example:

~~~text
GET /api/invoices?id=INV-1002
~~~

Checking that `id` matches a format only proves the string is well-formed. The backend must still verify whether the current user is authorized to read invoice `INV-1002`. If an API checks only the ID format without checking ownership, **Insecure Direct Object Reference (IDOR)** or broken access control can occur.

## 7. Query parameters and XSS

Queries can carry data reflected onto a page. If an application injects the value directly into HTML without context-appropriate encoding/sanitization, **reflected XSS** or DOM XSS can occur.

Example input:

~~~text
/search?q=browser
~~~

Vulnerable code:

~~~js
const q = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result").innerHTML = "You searched: " + q;
~~~

`URLSearchParams` decodes the query, but it **does not sanitize HTML**. The retrieved value remains untrusted input.

If displaying plain text only:

~~~js
const q = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result").textContent = "You searched: " + q;
~~~

Principles:

- Use `textContent` when displaying text.
- If rendering HTML, encode for the exact context or use a trusted HTML sanitizer.
- Avoid `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval`, and constructing scripts from input strings.
- CSP `script-src` helps restrict execution sources; it does not replace fixing the sink.
- Trusted Types can guard certain DOM injection sinks in supporting browsers; policies must actually sanitize, not merely label strings.

Illustrative CSP example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
~~~

Nonces must be securely generated per HTML response and granted only to legitimate scripts. Policies must be tested against real resources.

## 8. Query parameters and SQL injection

Queries often carry search, filter, and sort data. If the server concatenates query strings directly into SQL queries, data can alter statement structure.

**Dangerous pattern:**

~~~js
// Anti-pattern illustration: directly concatenating client data into SQL.
const sql =
  "SELECT * FROM products WHERE category = '" +
  request.query.category +
  "'";
~~~

The safe approach is **parameterized queries**:

~~~js
// Pseudocode API following prepared statement style.
const rows = await db.query(
  "SELECT * FROM products WHERE category = ?",
  [category]
);
~~~

Exact placeholders and syntax depend on the database driver. For column names or sort directions, use an allowlist map:

~~~js
const sortColumns = {
  name: "product_name",
  price: "price",
  createdAt: "created_at"
};

const column = sortColumns[requestedSort] ?? "created_at";
const sql = "SELECT * FROM products ORDER BY " + column;
~~~

Values are bound via parameters; identifiers come strictly from server-controlled constants. Never believe URL encoding prevents SQL injection: encoding only represents data in a URL and **does not replace parameterized queries**.

## 9. Query parameters and open redirects

Applications sometimes accept a destination URL in a query:

~~~text
/login?next=/account
~~~

This can be a valid post-login feature. However, if the server or frontend accepts arbitrary values:

~~~text
/login?next=https://outside.test/fake-login
~~~

an attacker can send a link using a trusted domain to redirect users to a phishing page. This is an **open redirect**.

Do not validate target URLs using substrings:

~~~js
// Unsafe: a malicious host can contain this string elsewhere.
if (next.includes("shop.example.test")) {
  location.assign(next);
}
~~~

Safer design when only internal navigation is needed: use route keys or path allowlists:

~~~js
const destinations = new Map([
  ["home", "/"],
  ["account", "/account"],
  ["orders", "/orders"]
]);

const key = new URLSearchParams(location.search).get("next");
const target = destinations.get(key) ?? "/";

location.assign(target);
~~~

If absolute URLs must be supported, parse with `new URL(value, base)`, validate scheme, host, and port/origin strictly against an allowlist, reject disallowed schemes, and handle relative paths explicitly. Sensitive redirects require appropriate confirmation flows; do not rely solely on client-side checks.

## 10. Query parameters and SSRF

An API might accept a URL to fetch images, import feeds, or generate previews:

~~~text
GET /preview?url=https%3A%2F%2Fcdn.example.test%2Fimage.png
~~~

If the server reads the `url` parameter and connects to that address itself, the feature can create **Server-Side Request Forgery (SSRF)**. Attackers may try to make the backend access internal services, loopback, metadata endpoints, or unauthorized networks.

A percent-encoded query parameter does not make the target URL trustworthy. Defenses belong on the server:

- Prefer accepting a **resource ID/name** mapped to a fixed URL rather than accepting arbitrary URLs.
- If the business requirement needs a URL, permit only appropriate schemes (usually `https`), allowlisted hosts/ports, and validate after parsing.
- Validate DNS and resolved IP addresses; block loopback, private, link-local, special-use, and policy-disallowed ranges.
- Mitigate DNS rebinding and redirect chains: re-validate every destination after redirects and cap redirect counts.
- Enforce egress firewalls, timeouts, size limits, and protocol restrictions; do not send internal cookies or credentials to external targets.
- Do not rely solely on frontend validation or regex on raw URLs.

If a URL is fetched by the backend, treat it as a **server network capability**, not merely a search parameter.

## 11. Query parameters and cache poisoning / cache confusion

Caches may use the URL (including the query or part of the query) as a cache key. If the cache and origin server interpret queries differently, or if the cache ignores a parameter that affects content, **cache poisoning** or **cache confusion** can happen.

Example model:

- The backend uses `?role=...` to decide response content.
- The CDN is configured to ignore the `role` key when computing the cache key.
- A response generated for one request's parameter value can be served to another request if caching conditions align.

Not every unkeyed parameter causes cache poisoning. You must understand the exact cache key, normalization rules, `Vary` headers, cacheability state, and backend logic.

Measures:

1. Explicitly identify which query keys affect the representation.
2. Ensure the cache key includes all content-affecting parameters, or do not cache sensitive responses.
3. Never use user-controlled queries to alter privileges or private content without proper cache isolation.
4. Configure caching per endpoint; use `Cache-Control: private` or `no-store` for sensitive data where appropriate.
5. Test through the actual deployed CDN/proxy, not just directly against the origin server.

## 12. Query parameters and signed URLs

Some systems use **signed URLs** to grant temporary access to resources:

~~~text
/download/report.pdf?expires=...&signature=...
~~~

The signature may depend on path, query, expiry, HTTP method, host, or other components under a custom protocol. If the signer and verifier normalize differently, authentication errors or bypasses can occur.

Points to align:

- Encode/decode rules, Unicode normalization, and parameter ordering.
- Handling duplicate parameter names: reject or sign the entire list in order.
- Which parameters belong in the canonical request and which are excluded.
- Percent-encoding case rules, plus signs, spaces, and reserved characters.
- Expiration, audience/resource, method, scope, and replay protection if needed.

Do not arbitrarily call `URLSearchParams.sort()` before verifying a signature if the signing algorithm requires a different canonicalization format. Likewise, do not decode and re-encode a signed query using rules different from the issuer's.

**Principle:** Both signer and verifier must use the exact same tested canonicalization specification. Do not invent a URL signing algorithm by concatenating strings and hashing; use security-reviewed libraries/protocols.

## 13. Query parameters and sensitive data

Queries are often stored in more places than developers expect:

- The address bar and browser history.
- Access logs of web servers, reverse proxies, CDNs, WAFs, and APMs.
- Analytics, error reporting, or session replay tools if they collect URLs.
- Links copied, sent via chat/email, or bookmarked.
- Cache keys and monitoring systems.
- `Referer` headers under certain navigation/request conditions, depending on `Referrer-Policy` and origin relationships.

Therefore, **do not put passwords, access tokens, session identifiers, API keys, payment data, or sensitive personal information in queries** when better alternatives exist.

Use HTTPS to protect data in transit, but HTTPS **does not prevent URLs from appearing in logs at either end, browser history, or analytics systems**.

Example header reducing referrer leakage:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

This policy is a common default in modern browsers, though applications may choose another policy. On cross-origin navigations, it normally sends only the origin rather than the full path/query; same-origin requests may send a fuller URL. If a URL contains sensitive data, the best approach remains **not putting that data in the URL**.

### 13.1. Why do fragments and queries have different risks?

| Property | Query | Fragment |
| --- | --- | --- |
| Starts with | `?` | `#` |
| Present in normal HTTP request-target? | **Yes** | **No** |
| Directly received by server in navigation requests? | Usually yes | No |
| Readable by JavaScript on the page? | Yes | Yes |
| Can enter browser history / shared URLs? | Yes | Yes |
| Can be written to server/proxy access logs via URL? | Yes | Not directly via request-target |
| Can be forwarded to the server by client code? | Yes | Yes |

Queries are typically received directly by servers and proxies, so logs, caches, analytics, and server-side validation matter. Fragments remain client-side, so DOM XSS, hash routing, and scripts with URL read access matter. **Neither is a safe place to store secrets.**

## 14. Size limits, performance, and denial of service

There is no single URL length limit across all browsers, proxies, and servers. Request lines, headers, CDNs, frameworks, and application servers each have their own configurable limits. Overly long queries can be rejected, truncated, or increase parse/log/cache overhead.

Measures:

- Enforce URL length and individual query value length limits at the edge and backend.
- Limit parameter counts, repeated value counts, and nesting depth if the framework supports nested queries.
- Limit page size, filter count, and search expression complexity.
- Use POST/body for large payloads or structured data when the API contract fits; bodies still require validation and protection.
- Bound database query cost and enforce rate limits.
- Return clear errors when queries exceed limits rather than silently interpreting them differently at each layer.

Do not treat moving data from query to body as an automatic security solution: body data is also untrusted input and can still be logged if the system is configured to capture it.

## 15. Example of designing a secure search endpoint

Suppose an API supports:

~~~text
GET /v1/products?q=keyboard&category=computer&page=2&sort=price
~~~

A reasonable contract might define:

| Key | Type | Rules |
| --- | --- | --- |
| `q` | Optional string | Max 100 chars; not rendered as HTML; normalized per search rules. |
| `category` | Optional enum | Accepts only server-supported categories. |
| `page` | Integer | Default 1; from 1 up to a defined limit. |
| `sort` | Enum | `name`, `price`, or `createdAt`. |
| `tag` | Multi-value | Explicitly permits repetition; caps tag count and validates each value. |

Frontend validation example to improve UX:

~~~js
const url = new URL("/v1/products", "https://api.example.test");

url.searchParams.set("q", "mechanical keyboard");
url.searchParams.set("category", "computer");
url.searchParams.set("page", "2");
url.searchParams.set("sort", "price");
url.searchParams.append("tag", "wireless");
url.searchParams.append("tag", "compact");

console.log(url.href);
~~~

However, frontend validation only improves user experience. The backend must parse the request, reject invalid keys/values, apply parameterized queries, enforce permissions if data is private, cap page sizes, and ensure proper response caching.

### 15.1. Illustrative backend pseudocode

~~~js
async function listProducts(request, currentUser) {
  const params = request.query;

  // Single-value contract: reject if parser yields multiple values.
  const pageValues = getAllQueryValues(request, "page");
  if (pageValues.length > 1) {
    throw badRequest("page must appear only once");
  }

  const page = parseBoundedInteger(pageValues[0] ?? "1", {
    min: 1,
    max: 1000
  });

  const sortInput = getSingleQueryValue(request, "sort", "createdAt");
  const sortColumn = SORT_ALLOWLIST[sortInput];
  if (!sortColumn) throw badRequest("Invalid sort");

  const category = validateCategory(
    getSingleQueryValue(request, "category", "")
  );

  // Query values are bound; identifier is mapped from allowlist.
  return database.query(
    "SELECT id, name, price FROM products WHERE category = ? ORDER BY " +
      sortColumn +
      " LIMIT ? OFFSET ?",
    [category, 20, (page - 1) * 20]
  );
}
~~~

This is illustrative pseudocode; parsing helpers and drivers must be implemented per the specific framework/database. The key point is **never using raw query strings for permission logic**, and never concatenating client values into SQL.

## 16. Hands-on A — Observing queries in Network

Use a local/staging page you control. Open DevTools → **Network**, enable Preserve log if needed, and visit:

~~~text
http://localhost:3000/search?q=browser&page=2#results
~~~

Inspect the document request:

~~~http
GET /search?q=browser&page=2 HTTP/1.1
Host: localhost:3000
~~~

Record:

1. The query appears in the request URL.
2. The fragment `#results` is not in the request-target.
3. If `q` or `page` changes, the request URL and cache key can change.
4. If only the fragment changes on the same document, the browser typically does not resend a document request.

**Conclusion:** Query and fragment serve different roles in navigation and requests.

## 17. Hands-on B — Percent-encoding and plus signs

Open Console:

~~~js
const params = new URLSearchParams();
params.set("q", "C++ & bảo mật?");
params.set("note", "a b+c");

console.log(params.toString());

const parsed = new URLSearchParams(params.toString());
console.log(parsed.get("q"));
console.log(parsed.get("note"));
~~~

Compare with:

~~~js
new URLSearchParams("q=C++").get("q");   // "C  "
new URLSearchParams("q=C%2B%2B").get("q"); // "C++"
~~~

Try entering values with `&`, `=`, `#`, spaces, `+`, and Vietnamese letters. Verify serialization/parsing returns the exact original string. Do not decode again manually if the API has already parsed it.

## 18. Hands-on C — Duplicate parameters and parser differentials

Create a test request:

~~~text
http://localhost:3000/demo?role=user&role=admin
~~~

In Console:

~~~js
const params = new URLSearchParams(location.search);

console.log(params.get("role"));
console.log(params.getAll("role"));
~~~

Then send the same URL to a local endpoint that logs how your framework parses it. Compare:

- Does the framework return a string or an array?
- Does it take the first value, the last value, or all values?
- Do validation middleware and the business handler receive the same parsed representation?
- Does a reverse proxy or cache normalize or drop duplicates?

Do not test on unauthorized systems. **Conclusion:** APIs must define duplicate keys explicitly and every layer must share the same interpretation.

## 19. Hands-on D — DOM XSS source/sink from queries

Create a test page with:

~~~html
<div id="unsafe"></div>
<div id="safe"></div>
~~~

Open the page with a query containing harmless encoded markup:

~~~text
http://localhost:3000/demo?q=%3Cb%3Ehello%3C%2Fb%3E
~~~

In Console:

~~~js
const q = new URLSearchParams(location.search).get("q") ?? "";

document.querySelector("#unsafe").innerHTML = q;
document.querySelector("#safe").textContent = q;
~~~

Inspect the Elements tab:

- The `unsafe` container creates a `<b>` node.
- The `safe` container preserves the string as text without creating elements from input.

This test demonstrates the **data → HTML parser** boundary without running script payloads. In production code, never pass untrusted input into `innerHTML`.

## 20. Hands-on E — Open redirects and allowlists

Create a demo page with a `next` query. First, simply display the value with `textContent`:

~~~js
const next = new URLSearchParams(location.search).get("next") ?? "";
document.querySelector("#next-value").textContent = next;
~~~

Test these values:

~~~text
?next=account
?next=orders
?next=https%3A%2F%2Foutside.test
?next=%2F%2Foutside.test
~~~

Then implement a route-key allowlist:

~~~js
const allowed = {
  account: "/account",
  orders: "/orders"
};

const key = new URLSearchParams(location.search).get("next");
const target = allowed[key] ?? "/";

console.log(target);
~~~

Do not navigate to arbitrary URLs during the exercise. Note that valid route keys map to fixed paths; all other values fall back to the default page.

## 21. Query parameter review checklist

- [ ] Use `URL` and `URLSearchParams` instead of manual string splitting.
- [ ] Define the schema: allowed keys, types, required/optional, default values, and maximum lengths.
- [ ] Define duplicate key policies per endpoint; verify how proxy, middleware, and handler parsers behave.
- [ ] Distinguish absent keys, empty keys, repeated keys, and key name casing.
- [ ] Handle percent-encoding, UTF-8, and `+` consistently; avoid double-decoding.
- [ ] Validate on the server; frontend validation only aids UX.
- [ ] Use parameterized queries for SQL values and allowlists for identifiers/sort columns.
- [ ] Do not insert queries into HTML via dangerous sinks; use text sinks, context-aware encoding/sanitization, CSP, and Trusted Types where appropriate.
- [ ] For `redirect` or `next`, use route allowlists or strict target URL checks.
- [ ] For queries containing URLs fetched by the server, evaluate SSRF and restrict egress/redirects/DNS.
- [ ] Verify cache keys include all response-affecting parameters; do not cache sensitive data out of scope.
- [ ] Never put secrets in queries; audit history, logs, analytics, referrers, and shared URLs.
- [ ] Cap total URL length, key counts, duplicate value counts, page sizes, and query cost.
- [ ] For signed URLs, align canonicalization and duplicate/encoding handling between signer and verifier.
- [ ] Enforce authorization/ownership independently of query values.

## 22. Common misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| “Query parameters are not sent to the server.” | **False** | Queries are normally included in the HTTP request-target. |
| “Queries and fragments are the same.” | **False** | Queries are normally sent to the server; fragments are not part of a normal request-target. |
| “Percent-encoding prevents XSS or SQL injection.” | **False** | Encoding represents data; it does not replace validation, output encoding, or parameterized queries. |
| “`URLSearchParams.get` returns all values.” | **False** | It returns the first value; use `getAll` to retrieve the list. |
| “Repeated keys always take the last value.” | **False** | Behavior depends on the parser/framework; it must be verified. |
| “`+` is always a literal plus sign.” | **False** | In form URL encoding, `+` usually decodes to a space. |
| “If validated on the frontend, the backend can trust it.” | **False** | Clients can be modified or bypassed completely. |
| “A valid query ID means the user has access.” | **False** | Authorization and ownership checks are required. |
| “Using queries for redirects is harmless.” | **False** | Can create open redirects and phishing. |
| “HTTPS keeps queries out of logs.” | **False** | HTTPS protects data in transit; endpoints/proxies can still log URLs. |
| “Putting a target URL in a query and encoding it stops SSRF.” | **False** | The backend still needs allowlists, IP/DNS checks, redirect checks, and egress rules. |
| “Sorting query params before signing is always right.” | **False** | Canonicalization must follow the exact signature specification. |

## 23. Summary

Query parameters are a part of URLs commonly used to pass data from client to server. Because queries usually appear in the HTTP request-target, they can traverse many layers: browser, proxy, CDN, web server, framework, application, and database. Each layer may parse, normalize, cache, or log them differently.

Keep three principles in mind:

1. **Use standard parsers and encoders:** `URL` and `URLSearchParams` handle structure, percent-encoding, and duplicate keys far more cleanly than string concatenation. However, parsing successfully does not mean the data is valid.
2. **Validate and authorize on the server:** define schemas, limits, duplicate policies, parameterized queries, redirect allowlists, and SSRF defenses. Queries are not proof of identity or access rights.
3. **Evaluate the full data lifecycle:** queries can flow into the DOM, SQL, URL fetches, caches, logs, history, and referrers. Use safe sinks, keep secrets out of URLs, and test that all layers share the same interpretation.

When reviewing an endpoint, ask yourself: **who generates this query, how many layers parse it, what type and value range does each key have, what resources or permissions does it affect, and where might it be logged or forwarded?** Answering these questions helps applications handle URLs correctly and greatly reduces security bugs caused by encoding and untrusted input.
