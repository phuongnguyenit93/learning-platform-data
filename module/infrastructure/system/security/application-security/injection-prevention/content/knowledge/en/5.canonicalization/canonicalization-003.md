# URL Decoding: Decoding Correctly at Trust Boundaries for Injection Prevention

## Learning Objectives

After this lesson, learners can:

1. Explain **percent-encoding** and **URL decoding**, distinguishing character decoding from URL structural parsing.
2. Describe differences when decoding paths, query strings, and `application/x-www-form-urlencoded` form values.
3. Identify **double decoding**, multi-layer encoded strings, and inconsistent interpretation flaws across CDNs, reverse proxies, frameworks, and applications.
4. Design the processing order **parse → decode the right component → canonicalize per contract → validate/authorize → use safe APIs**.
5. Analyze data flows from URL inputs to path traversal, filter bypasses, SQL/NoSQL injection, XSS, OS command injection, and other sinks.
6. Build test cases confirming the same input is interpreted consistently across layers and rejected when violating the contract.

## 1. What Is URL Decoding?

A URL contains different components: scheme, authority/host, path, query, and fragment. Within certain components, **percent-encoding** represents a byte using the notation `%HH`, where `HH` are two hexadecimal digits. For example:

- `%20` represents the space byte `0x20`.
- `%2F` represents the forward slash byte `/`.
- `%3F` represents the question mark byte `?`.
- `%25` represents the percent sign byte `%`.
- `%C3%A9` represents the two UTF-8 bytes forming the character `é`.

**URL decoding** is the process of recovering percent-encoded data according to the rules of the corresponding component and character encoding. In web applications, it typically occurs when the framework decodes path parameters, the parser reads the query string, or a library processes form data.

For example, consider the request:

```http
GET /search?q=hello%20world&file=a%2Fb HTTP/1.1
Host: api.example.test
```

When a query parser decodes the **values**, `q` can become the string `hello world`, and `file` becomes `a/b`. The resulting `/` is **data inside a query parameter**, not automatically a path segment separator. Conversely, if a system decodes `%2F` inside the path before delineating path segments, it can alter route matching. Thus, **the timing and context of decoding** are critical parts of application security.

URL decoding itself is not a vulnerability. Risk arises when a value is decoded **multiple times, in the wrong component, in the wrong order**, or when layers validate and consume two different representations.

## 2. Parse the URL Before Decoding Values

Consider the URL:

```text
https://shop.example.test/products/a%2Fb?q=red%26blue#details
\___/   \_______________/ \_____________/  \___________/ \_____/
scheme       authority           path           query       fragment
```

Examples illustrating the meaning of structural boundaries:

| Location | Initial Representation | When Decoded as **Component Data** | Key Considerations |
| --- | --- | --- | --- |
| Query value `q` | `red%26blue` | `red&blue` | `&` is data inside the parsed value; do not re-parse into two parameters |
| Path segment | `a%2Fb` | `a/b` | `/` may be treated as a segment separator if a layer re-decodes the whole path |
| Query value `next` | `%2Fdashboard%3Fx%3D1` | `/dashboard?x=1` | If used as a redirect target, validate against target URL policy |
| Query value `name` | `A%20B` | `A B` | Validate type and length after decoding |
| Literal percent character | `%25` | `%` | Must not implicitly treat that `%` as a new decode instruction |

**Do not decode the entire URL string before identifying `?`, `&`, `=`, and `/`:** encoded delimiters in data could be converted into real syntactic separators. Instead, use a compliant URL parser, extract the right component, and apply that component's validation rules.

The `#fragment` portion is normally **not sent by the browser to the server in an HTTP request**. However, client-side JavaScript can read the fragment and pass its value into the DOM, AJAX, or other APIs; in that case, it remains an untrusted data source.

### Paths Differ from Query Strings and Form Encoding

In query/form formats following `application/x-www-form-urlencoded` rules, `+` represents a space, while `%2B` represents a literal plus sign. However, general percent-decoding functions such as `decodeURIComponent` do **not** automatically convert `+` to a space.

```js
decodeURIComponent("a+b");        // "a+b"
decodeURIComponent("a%2Bb");      // "a+b"

new URLSearchParams("q=a+b").get("q");    // "a b"
new URLSearchParams("q=a%2Bb").get("q");  // "a+b"
```

This matters for email addresses, signatures, search queries, and tokens containing `+`. Do not use an arbitrary decode function for every URL component. Identify whether the data **comes from a URL path, query/form, or another format** and rely on the appropriate parser.

## 3. Canonicalization and the Intentional Single-Decode Principle

**Canonicalization** converts allowed representations of the same value into a unified form so validation, comparison, and usage decisions all rest on the same meaning. URL decoding may be one step in that process, but it is **not synonymous with all of canonicalization**: a system may also enforce policies for Unicode, casing, paths, or resource identifiers.

For example, `admin` and `%61dmin` can become the same value `admin` after percent-decoding. If one layer checks `%61dmin` while a later layer uses `admin`, policies for reserved values may be applied inconsistently.

A safe processing model:

```mermaid
flowchart TD
    A["External request URL"] --> B["Standard HTTP/URL parser: identify structure"]
    B --> C["Decode the right component per contract"]
    C --> D["Apply needed normalization with consistent rules"]
    D --> E["Validate type, format, length, bounds"]
    E --> F["Authenticate, authorize, enforce business checks"]
    F --> G["Use safe APIs: SQL parameters, path IDs, DOM text..."]
    G --> H["Apply contextual output encoding when needed"]
```

This diagram illustrates the logical flow of data. In practice, authentication middleware may run before or alongside validation; what is decisive is that **every layer knows what state the data is in**.

A boundary contract should answer:

1. Which component is being decoded: path segment, query value, a header containing a URL, or a full URL string?
2. Which parser owns decoding? Does the framework **already** decode route or query parameters?
3. Are encoded delimiters such as `%2F`, `%3F`, or `%` accepted?
4. Is Unicode decoded under strict UTF-8 or another declared rule?
5. Does the application check permissions on the **consistently interpreted value** or on the raw representation?
6. Once validated, which sink will the data reach and what protections are required?

**Do not call `decodeURIComponent` multiple times just to “make it cleaner.”** A query parser may already have decoded the value; calling it again alters user content and enables filter bypasses. When preserving audit trails, keep the raw representation separately for safe observability alongside the parser-processed value with a clear contract.

## 4. Double Decoding: A Classic Data-Control Flaw

A string can be encoded in two layers. For example:

```text
Input             : %252e%252e%252f
1st decode        : %2e%2e%2f
2nd decode        : ../
```

In the first step, `%25` becomes `%`; in the second step, `%2e` and `%2f` become dots and slashes. If a gateway filter checks after one decode while a downstream service decodes again, the value the service **uses** can differ completely from what the gateway **accepted**.

Useful strings for understanding the mechanism:

| Input | After One Percent-Decode | After Two Passes | Significance |
| --- | --- | --- | --- |
| `%2e%2e%2f` | `../` | `../` | Contains parent directory traversal characters |
| `%252e%252e%252f` | `%2e%2e%2f` | `../` | Delimiter appears on the second pass |
| `%2f` | `/` | `/` | Can affect path segmentation |
| `%252f` | `%2f` | `/` | Slash hidden by an outer encoding layer |
| `%2527` | `%27` | `'` | Quote can appear after the second pass |
| `%253Cscript%253E` | `%3Cscript%3E` | `<script>` | Markup appears after further decoding |

You cannot conclude data is safe simply because “`../` or `<` was not seen” in the initial representation. The validator and the consumer must operate on **the same contract-decoded value**, and then handle it safely according to context.

Example of vulnerable code:

```js
// ASSUMES req.query.name has already been parsed and decoded by the framework.
const name = req.query.name;

if (typeof name === "string" && !name.includes("../")) {
  const decodedAgain = decodeURIComponent(name); // WRONG: decoding a second time
  // Uses decodedAgain as a file path or query expression.
}
```

With double-encoded input, `name` can be `%2e%2e%2f`. The check sees no `../`, yet `decodedAgain` becomes `../`. The fix is to **remove repeated decoding**, validate the value provided by the parser directly, and use a resource access strategy that does not rely on client-chosen paths.

This does not mean encountering `%` requires rejecting all inputs. For instance, `50% discount` is a normal text string. Whether `%` is allowed or rejected depends on the contract and sink; the core rule is **never silently reinterpret data**.

## 5. Path Traversal: When Decoding Changes Path Interpretation

Consider a document download API using a filename parameter:

```http
GET /download?file=%2e%2e%2fprivate%2fconfig.yml HTTP/1.1
Host: api.example.test
```

After the query parser decodes it, `file` is `../private/config.yml`. If the backend appends this string to a public directory path, path normalization can resolve the target **outside the allowed directory**.

```js
// UNSAFE: fileName is client-controlled.
const fileName = req.query.file;
const fullPath = "/srv/public/" + fileName;
// Then calls a file library to read fullPath.
```

Defenses needed:

- Separate **resource identifiers** (document IDs) from **storage paths**. Clients select an ID; the server looks up metadata and a server-managed storage key.
- Verify the caller's permissions on the document before reading.
- If the business case truly requires path handling, explicitly define decoding and normalization, and verify the resulting path stays within the allowed directory using appropriate filesystem APIs.
- Do not rely solely on `startsWith("/srv/public")`: `/srv/publicity` shares the same string prefix. Check path segment boundaries, symlinks, absolute paths, and platform differences.
- Symlinks and concurrent filesystem changes can render string-only path checks insufficient. In sensitive environments, use directory-root-confined file-opening APIs or ID-based storage designs.

Example routing by ID instead of pathname:

```js
// Express + PostgreSQL example; requireAuth has verified the session.
app.get("/files/:id/download", requireAuth, async (req, res, next) => {
  const id = req.params.id;
  if (typeof id !== "string" || !/^[a-fA-F0-9]{32}$/.test(id)) {
    return res.status(400).json({ code: "INVALID_FILE_ID" });
  }

  try {
    const result = await db.query(
      "SELECT storage_key FROM files WHERE id = $1 AND owner_id = $2",
      [id, req.auth.userId]
    );
    if (result.rowCount === 0) return res.sendStatus(404);

    // storage_key is generated and managed by the system, not taken from the request URL.
    const file = await fileStore.openByKey(result.rows[0].storage_key);
    return file.pipe(res);
  } catch (error) {
    return next(error);
  }
});
```

`requireAuth`, `db`, and `fileStore` are illustrative components. The example focuses on the boundary between the input URL and the stored filename: the ID must be validated, the query parameterized, and access tied to a verified session. Production systems also need stream error handling, response metadata, and appropriate storage controls.

### Encoded Paths and Segments

Encoded slashes `%2F`, encoded backslashes `%5C`, and dot segments `%2E` may be handled differently by each web server or framework. For instance, a gateway might keep `%2F` intact for routing, while the framework decodes it to `/` in a route variable. If a gateway policy applies to a different route than the backend resolves, path-based access controls can fail.

Therefore, test **the value observed at each layer**, not just the URL string in the browser. For APIs with no need for encoded segment delimiters inside identifiers, rejecting ambiguous path forms at the network edge helps reduce risk surface.

## 6. Query Parameter Pollution and Inconsistent Parsing

Percent signs are not the only source of ambiguity. A URL can contain the same parameter multiple times:

```http
GET /search?role=user&role=admin HTTP/1.1
Host: api.example.test
```

Depending on the parser, the value may be the first item, the last item, an array, or a list. If a gateway checks only `role=user` while the backend picks the last value `admin`, the two layers enforce different policies. This is **HTTP parameter pollution**, which can combine with percent-encoded strings to complicate parser behavior.

For parameters designed to take **a single value**, enforce a consistent policy:

```js
const url = new URL(req.url, "https://api.example.test");
const roles = url.searchParams.getAll("role");

if (roles.length !== 1 || !["user", "viewer"].includes(roles[0])) {
  return res.status(400).json({ code: "INVALID_ROLE" });
}
```

The snippet above only illustrates **single query value** enforcement. A `role` field in a real system **must not grant privileges on its own**: roles must come from a verified session/token and server-side authorization. If a parameter allows multiple values, the contract must specify parsing behavior, count limits, types, and order semantics.

When forwarding a URL or part of a URL across services, do not rebuild query strings manually after decoding. Use a URL builder to construct the new URL so data stays data:

```js
const target = new URL("/search", "https://app.example.test");
target.searchParams.set("q", "red&blue");
target.searchParams.set("page", "2");
// target.search automatically encodes the & inside q's value.
```

Concatenating `"q=" + decodedValue` into a URL allows `&`, `=`, or `#` inside the value to alter the new URL's structure.

## 7. Unicode, Character Encodings, and URL Decoding

URL percent-encoding operates on **bytes**. To turn bytes into characters, the system must also decode according to a character encoding, normally UTF-8. For example:

```js
decodeURIComponent("%C3%A9"); // "é"
decodeURIComponent("%E9");    // throws URIError: this byte does not form valid UTF-8
```

Situations requiring attention:

- Malformed percent-encoding sequences such as `%2`, `%GG`, or invalid UTF-8 bytes must be **rejected in a controlled manner** per parser policy. Do not silently drop bytes and forward a different value.
- Two Unicode strings can look identical while having different representations, such as precomposed `é` vs `e` + combining acute accent. If business rules require canonical comparison, standardize on Unicode normalization, usually NFC, **after obtaining a valid Unicode string**.
- NFKC can transform many compatibility characters into other representations, so use it only when business requirements are explicitly defined; do not apply it by default to passwords, tokens, signatures, or identifiers.
- URL case conversion is component-dependent: hostnames are case-insensitive under DNS, whereas paths and query values may be case-sensitive. Do not call `toLowerCase()` on the entire URL before making security decisions.
- Length checks must specify whether they count bytes, code units, code points, or visual characters. A value can be short in character count yet long in UTF-8 bytes.

In particular, **tokens, digital signatures, OAuth state, and secrets** often follow strict byte-level or ASCII rules. Altering representation, Unicode-normalizing, or repeatedly decoding before comparison can break verification or create discrepancies across services.

## 8. From URL Decoding to Injection Families

URL decoding sits **upstream** of many sinks with distinct grammars. A properly decoded value can still contain characters with special meaning at the sink:

| Sink | Example After Decoding | Risk If Concatenated as Syntax | Primary Defense |
| --- | --- | --- | --- |
| SQL | Strings containing quotes and operators | SQL injection if concatenated into SQL | Prepared statements, value parameterization |
| NoSQL | JSON/text controlling filter structure | NoSQL operator injection when passing arbitrary objects into queries | Type/schema validation, server-built filters |
| OS shell | Strings containing command-control characters | Command injection if concatenated into shell strings | Library APIs or `shell: false` process calls, argument allowlists |
| LDAP/XPath | Special characters in filters/expressions | Injecting new conditions into filters/expressions | Grammar-safe builders/escaping at the exact context |
| Template | Expressions matching template engine syntax | Server-side template injection | Fixed template names, data as variables, autoescaping |
| HTML/DOM | `%3Cscript%3E` becomes markup | XSS if inserted into HTML as code | `textContent`, contextual output encoding |
| Redirect/URL fetch | URL pointing to unintended host | Open redirect or SSRF depending on sink | Parse URL and enforce target/host/IP policy |
| LLM/agent | Encoded prose turned into instructions | Prompt injection if data is treated as privileged commands | Separate data from instructions, restrict tool privileges |

Example from query to SQL:

```js
// url.searchParams.get() already returns the decoded query value.
const url = new URL(req.url, "https://api.example.test");
const values = url.searchParams.getAll("q");
if (values.length !== 1 || values[0].length > 100) {
  return res.status(400).json({ code: "INVALID_QUERY" });
}

const q = values[0];
const rows = await db.query(
  "SELECT id FROM products WHERE name ILIKE $1",
  ["%" + q + "%"]
);
```

If the query contains `%27`, `q` may contain a single quote `'`; it remains strictly an **SQL parameter value**. If business rules require matching literal `%` and `_` characters, add wildcard escaping for `LIKE`, though that concerns **search semantics** rather than replacing SQL parameterization.

Similarly, `%3Cscript%3E` becomes `<script>` when decoded by the parser; if `q` is displayed via DOM `textContent`, it renders as plain text. Never concatenate this value directly into `innerHTML`.

**URL encoding is not a general injection-neutralization mechanism.** URI encoding only protects transport representation inside URLs. When data flows to SQL, HTML, shells, or templates, apply protections specific to **that sink**. You cannot “encode once to be safe everywhere.”

## 9. Infrastructure Layers Must Agree on Request Interpretation

A real request may traverse multiple components:

```mermaid
flowchart LR
    U["Client"] --> C["CDN/WAF"]
    C --> P["Reverse proxy/API gateway"]
    P --> R["Router/framework"]
    R --> A["Business logic"]
    A --> S["Filesystem/SQL/HTML/AI"]
```

Each component may have different parsers, decode modes, slash rules, dot-segment normalization, and route-matching behavior. Common problems:

1. The CDN inspects a decoded path, while the proxy forwards the raw path or decodes further.
2. The gateway enforces an authorization policy on `/api/user/%2Fadmin`, while the framework receives a path with a real `/` and matches a different route.
3. A caching layer computes a cache key differently from how the backend identifies the resource, causing cache poisoning or serving data to the wrong user.
4. A service forwards a decoded query value into another URL via string concatenation, turning `&` or `#` into new delimiters.
5. A logger or security monitor sees only the raw URL while business logic uses a repeatedly decoded value; telemetry no longer reflects real behavior.

Organizational controls:

- Clearly assign **which layer parses/normalizes routes** and ensure routing and authorization use the same representation.
- Configure policies for encoded slashes, backslashes, dot segments, malformed escape sequences, and ambiguous forms according to your stack's actual behavior.
- Avoid extra decoding in services when the framework already provides parsed data; minimize forwarding raw URL strings across layers.
- If proxies or caches key policies by URL, test representation consistency across layers with allowed encoding variants.
- Log structured request identifiers and resolved routes/paths; avoid logging tokens or sensitive data, and never render raw inputs into unescaped HTML.

In high-security APIs, you may choose to **reject ambiguous representations** rather than trying to interpret them flexibly. However, decide based on an explicit contract so you do not inadvertently block valid inputs such as strings containing `%` or accented characters.

## 10. Designing a Concrete Parse and Validation Contract

Suppose a product search API supports `GET /search?q=...&page=...`. Rules could be:

1. The backend uses a standard URL parser to obtain exactly one `q` value and exactly one `page` value.
2. The parser handles percent-decoding and form-query `+` rules when extracting query values; the backend **does not decode again**.
3. `q` is a valid non-empty Unicode string of at most 100 code points; normalized to NFC if the search contract specifies it.
4. `page` is parsed from a positive decimal string with explicit bounds; arrays, objects, or ambiguous strings are rejected.
5. The search query uses SQL parameters with result limits; the API authenticates/authorizes if required by the data.

Node.js example:

```js
function parseSearchRequest(rawRequestUrl) {
  const url = new URL(rawRequestUrl, "https://api.example.test");
  const queryValues = url.searchParams.getAll("q");
  const pageValues = url.searchParams.getAll("page");

  if (queryValues.length !== 1 || pageValues.length !== 1) {
    throw new Error("q and page must each appear exactly once");
  }

  // URLSearchParams has already handled query percent-decoding.
  // Do not call decodeURIComponent(queryValues[0]) a second time.
  const q = queryValues[0].normalize("NFC");
  if (q.length === 0 || [...q].length > 100) {
    throw new Error("Invalid q");
  }

  const rawPage = pageValues[0];
  if (!/^[1-9][0-9]{0,4}$/.test(rawPage)) {
    throw new Error("Invalid page");
  }

  const page = Number(rawPage);
  if (!Number.isSafeInteger(page) || page > 1000) {
    throw new Error("page out of bounds");
  }
  return { q, page };
}
```

This is an **input contract** example; it does not directly guarantee that the URL parser and HTTP server share identical policies for every malformed escape sequence. During implementation, verify actual library/parser behavior, configure rejection of ambiguous requests, cap total URL length, and standardize error handling to 4xx responses. In the example, `normalize("NFC")` is used solely because search business logic allows this normalization; do not apply it to tokens or signatures.

If an API accepts a URL as data, such as `?target=https%3A%2F%2Fexample.com`, the pipeline adds a step: obtain the decoded query value, use a URL parser to parse **the URL value as a separate object**, and then validate scheme, host, port, network access permissions, redirects, and final destination under SSRF/open-redirect policies. That is **parsing a nested URL per business requirement**, not an arbitrary second percent-decode.

## 11. URL Decoding and Canonicalization Test Suite

Use only authorized test environments and endpoints. Observe **post-parser backend values**, matched routes, authorization decisions, and final side effects, not just HTTP status codes. Scenarios to test:

| Test Case | Example Input | Expected Outcome |
| --- | --- | --- |
| Basic characters | `q=hello%20world` | Parser returns `hello world`; no extra decode step |
| Plus sign in query | `q=a+b`, `q=a%2Bb` | `a b` and `a+b` respectively under form-query rules |
| Encoded `&` | `q=red%26blue` | Only one `q` parameter with value `red&blue` |
| Encoded slash | `/items/a%2Fb` | Consistent routing rules; not routed to an unintended handler |
| Encoded dot segment | `file=%2e%2e%2fsecret` | Does not read outside authorized resource scope |
| Double encoding | `file=%252e%252e%252fsecret` | Not decoded a second time to bypass checks |
| Quotes in query | `q=%27` or `q=%2527` | Does not cause SQL injection; query uses parameters |
| Encoded HTML | `q=%3Cscript%3E` | Displayed strictly as text via output encoding/DOM text |
| Malformed escapes | `q=%GG`, `q=%2` | Rejected or handled by consistent parser policy; never decoded repeatedly |
| UTF-8 | `q=%C3%A9` | Properly decoded Unicode; explicit normalization policy |
| Invalid UTF-8 | `q=%E9` | Not silently turned into another string to bypass checks |
| Duplicate query keys | `?page=1&page=2` | Rejected when contract permits only a single value |
| Path/raw discrepancies | `/a/../b`, `/a/%2e%2e/b` | Consistent routing and authorization across gateway/backend |
| Nested URLs | URL passed as `target` value | Parsed and checked against destination URL policy; not concatenated or fetched blindly |

When writing tests, capture **raw request target, parser output, and selected route/resource identifier** via internal observability (redacting sensitive info). For paths, some HTTP clients automatically collapse `.` or `..` segments; ensure the test client actually sends the exact variant described.

Example API test calls with curl:

```bash
# A percent-encoded single quote in query.
curl -i "https://api.example.test/search?q=%27&page=1"

# Double encoding example in path; use only in test environments.
# --path-as-is prevents curl from normalizing dot segments itself.
curl --path-as-is -i "https://api.example.test/files/%252e%252e%252fsecret"
```

Deeper test suites should include property-based testing/fuzzing across `%` combinations, UTF-8 bytes, delimiters, duplicate query parameters, oversized URLs, and multiple redirect hops. An HTTP 400 alone is inconclusive if another path reaches the same resource; verify actual access paths and intermediate layers.

## 12. Scenario Exercise: Gateway and File Download Service

A system consists of a gateway and a `GET /download?name=...` service. The gateway decodes the query once and blocks values containing `../`. The service takes the forwarded value and calls `decodeURIComponent(name)` before appending to `/srv/public/`.

A test request contains the parameter:

```text
name=%252e%252e%252fprivate%252fsecrets.txt
```

**Questions:** What values might the gateway and service observe? Why is the gateway filter insufficient? Propose a safer design, including the case where paths contain symlinks.

**Suggested answers:**

1. After one decode, the value is `%2e%2e%2fprivate%2fsecrets.txt`; checking for `../` fails to detect the traversal path.
2. When the service decodes again, the value becomes `../private/secrets.txt`. When appended to a path, a filesystem handler can traverse outside `/srv/public/`.
3. Clearly define what has already been decoded at the gateway/framework, eliminate repeated decoding, and align policies before routing/authorization.
4. Use backend-managed document IDs or storage keys; look up ownership by ID and open only authorized files. Never turn client-supplied raw paths into system file paths.
5. If path access is mandatory, canonicalize/resolve using filesystem APIs, verify true confinement, and address symlinks, race conditions, and OS policies; simple string prefix checks are insufficient.
6. Add tests for single-encoded, double-encoded, encoded slashes, duplicate query keys, malformed UTF-8, and parsing discrepancies between gateway and backend.

## Key Takeaways

URL decoding is a data-interpretation step for URL transport, **not a security filter or injection sanitizer**. What matters is that the application knows precisely **which component is decoded, by whom, and how many times**, so the validator and consumer see the same consistent value. Routing, validation, authorization, and sink handling must rest on that contract; SQL parameterization, output encoding, safe filesystem APIs, and context-specific controls remain mandatory protective layers.
