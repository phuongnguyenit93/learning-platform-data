# URL Encoder: Context-Accurate Component Encoding to Protect Data Boundaries

> **Chapter:** Output encoding  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Direct topic:** URL encoder — how to convert untrusted data into the representation appropriate for **each URL component** (query parameter, path segment, fragment, form field), preventing data characters from becoming URL structural delimiters. The lesson also examines its limits: URL encoding **does not replace** URL allowlists, authorization, or protections against SSRF, path traversal, XSS, or SQL/command injection.

## Learning Objectives

After completing this lesson, you can:

1. Explain URL encoding/percent-encoding and how UTF-8 bytes are represented as `%HH`; distinguish it from HTML escaping, JavaScript string escaping, Base64, and encryption.
2. Distinguish **scheme**, **authority/host**, **path**, **path segment**, **query string**, **query parameter name/value**, and **fragment**; pick the exact encoder for each position.
3. Know when to use `encodeURIComponent`, `encodeURI`, `URL`, `URLSearchParams`, `urllib.parse.quote`, `urlencode`, Java `URLEncoder`, and Go `net/url`.
4. Avoid concatenating raw input into queries/paths, encoding an entire URL instead of a component, double encoding, double decoding, using form encoding for paths, or treating encoding as authorization.
5. Distinguish URL paths from filesystem paths, percent-encoded separators, dot-segments, normalization, and proxy/router decoding differences.
6. Control **full user-supplied URLs** using URL parsing, scheme/host/port policies, redirect validation, and SSRF restrictions; never try to "sanitize" with `encodeURIComponent(fullURL)`.
7. Understand that an encoded URL can still cause XSS if inserted into an HTML attribute, JavaScript source, or click handler without **outer-context output encoding** and scheme validation.
8. Build unit/integration tests for Unicode, `&`, `=`, `?`, `#`, `+`, `%`, `/`, `..`, query duplicates, redirects, and URL transformations across reverse proxies.
9. Review a real-world flow and write a checklist for applying URL encoders in injection prevention.

## 1. What Is a URL Encoder?

A **URL encoder** is a mechanism that represents characters or bytes in a URL according to the rules of the **exact URL component** being populated. The most common form is **percent-encoding**: a byte is written as `%` followed by two hexadecimal digits.

Illustrative example when encoding a **query parameter value**:

```text
Input text:       cà phê & trà
UTF-8 bytes:      ... C3 A0 ... C3 AA ... 26 ...
Encoded value:    c%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Here `&` is data belonging to the product name, no longer interpreted as a separator between two query parameters.

The resulting URL may look like:

```text
https://shop.example/search?q=c%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

This is an illustrative domain only. An encoder **does not make a value "trusted"**: it only keeps data characters from being interpreted as URL syntax at that specific position.

### 1.1. Why Does This Topic Belong in Injection Prevention?

Injection occurs when untrusted data enters a language or protocol with its own syntax. URLs have structural characters such as `?`, `&`, `=`, `#`, `/`, and `:`. Concatenating data into a URL without separating **values** from **syntax** lets input alter the meaning of the request.

Unsafe example:

```js
// AVOID: user data alters query string structure.
const url = "/search?q=" + userSearch;
```

If `userSearch` is:

```text
notebook&sort=price
```

the concatenated URL becomes:

```text
/search?q=notebook&sort=price
```

Now `sort=price` has become a **new query parameter**, even though the application only intended to accept a single search value.

By using a query parameter serializer:

```js
const params = new URLSearchParams();
params.set("q", userSearch);

const url = "/search?" + params.toString();
```

the value stays data inside `q`, without creating a `sort` key.

### 1.2. Harm Caused by Improper URL Handling

- **Parameter pollution/query injection:** input adds, modifies, or duplicates query keys.
- **Redirect manipulation:** user strings influence `Location`, target routes, or external URLs.
- **Path traversal via URL routes:** path characters/dot-segments and multi-layer decoding affect path resolution.
- **SSRF:** the backend fetches a URL pointing to an out-of-policy host, IP, or internal resource.
- **XSS in HTML/JS contexts:** a URL placed directly into an HTML attribute or JavaScript without proper handling.
- **Broken authorization:** the backend trusts a query parameter/URL path without verifying object/tenant permissions.
- **URL/HMAC signature mismatches:** signer and verifier canonicalize/encode differently.

**Not every risk is solved by a URL encoder.** URL encoding handles **preserving data inside a URL component**. Choices of **target destination, scheme, permissions, and actions** must be enforced by separate policies.

## 2. Break Down URL Structure Before Picking an Encoder

A full URL can be represented as:

```text
https://user:pass@api.example.com:8443/orders/42?sort=price&view=full#details
^^^^^  ^^^^^^^^^ ^^^^^^^^^^^^^^^ ^^^^^^^^^^ ^^^^^^^^^^^^^^^^^ ^^^^^^^
scheme  userinfo  authority/host   path        query             fragment
```

Reading it clearly:

| Component | Example | Role |
|---|---|---|
| Scheme | `https` | Protocol governing URL handling |
| Userinfo | `user:pass@` | User credentials in authority; avoid in modern web URLs unless needed |
| Host | `api.example.com` | Target server/destination |
| Port | `8443` | Network port |
| Path | `/orders/42` | Path to the resource |
| Path segment | `42` | A single component between slashes |
| Query | `sort=price&view=full` | Sequence of name/value pairs per app convention |
| Parameter value | `price` | Data for the key `sort` |
| Fragment | `details` | Portion after `#`, normally not sent to the server in HTTP requests |

URLs may have scheme-specific structures; never treat every URL as an HTTP URL. This lesson focuses on HTTP/HTTPS web APIs and browser URL contexts.

### 2.1. Characters with Structural Functions

| Character | Common Meaning in URLs | What Goes Wrong on Raw Concatenation |
|---|---|---|
| `?` | Begins the query | A value in the path may be parsed as a query |
| `&` | Separates query pairs by convention | A query value creates a new parameter |
| `=` | Separates name/value by convention | Changes parameter shape |
| `#` | Begins the fragment | Remainder is dropped from query/path |
| `/` | Separates path segments | One segment value splits into multiple segments |
| `%` | Starts a percent-encoded octet | Unintended decoding or malformed sequence |
| `+` | In `form-urlencoded`, commonly represents space | Literal plus signs become spaces |
| `:` | Scheme/port and other syntax | Data interpreted as a scheme in the wrong slot |
| `@` | Separates userinfo from host | Host parsing confusion if handling raw URLs |

This table illustrates common interpretations. **Which characters require encoding depends on the component, serializer, and specification used**; there is no universal "escape all dangerous characters" rule across every part of a URL.

### 2.2. A Full URL Differs from a Query Value

This is a **full URL**:

```text
https://example.test/search?q=hello%20world
```

This is a **query value** before encoding:

```text
hello world
```

If you pass the entire URL to `encodeURIComponent`:

```js
const full = "https://example.test/search?q=hello world";
const broken = encodeURIComponent(full);
// https%3A%2F%2Fexample.test%2Fsearch%3Fq%3Dhello%20world
```

the resulting string is no longer a structured HTTP URL: `:`, `/`, `?`, and `=` have all been encoded into data. **A component encoder must not be used to encode an already-structured full URL.**

### 2.3. Reserved and Unreserved Characters

Under common URI models, ASCII letters, digits, `-`, `.`, `_`, and `~` belong to the **unreserved** set; other characters can carry special meaning in specific components.

However, **"unreserved" does not mean safe in every context**. For example, `..` consists of two dots that need no percent-encoding under some encoders, yet it can act as a **parent path segment** once the URL/path is normalized.

**Invariant:** URL encoding preserves *the syntactic boundary of a single component*, whereas validation and authorization preserve *resource and action boundaries*.

## 3. Percent-Encoding Operates on UTF-8 Bytes

### 3.1. Conceptual Process

For Unicode text needing percent-encoding:

1. Represent the text as UTF-8 bytes.
2. For bytes requiring encoding per component policy, write `%HH`.
3. Keep characters permitted at that position.
4. Assemble **the encoded components** into the application-built URL structure.

For example, `&` is hexadecimal byte `26`, so its percent-encoded form is `%26`. A single Unicode character can span multiple UTF-8 bytes, each encoded individually.

```text
Text:          Hà Nội
Query value:   H%C3%A0%20N%E1%BB%99i
```

It is not "one `%HH` per Unicode character": non-ASCII code points commonly require **multiple** bytes.

### 3.2. Percent-Encoding Is Not Encryption

Any party receiving the URL can decode `%26` back to `&`. It is a **representation**, not security, secret encryption, PII masking, or access control.

Never place tokens, passwords, session IDs, or personal data in query strings thinking URL encoding hides them. URLs can appear in logs, browser history, referrers, or analytics.

### 3.3. Percent-Encoding Is Not Base64

Base64 encodes binary data into a different character alphabet; URL-safe Base64 swaps a couple of characters to suit URLs. Even so, placing a Base64 string into a query or path still requires understanding **the position's semantics**, `=` padding, normalization, and parsers.

Using Base64 or URL-safe Base64 does not prevent open redirects, SSRF, authorization bypasses, or downstream command injection.

### 3.4. The `%` Character and Already-Encoded Data

Suppose the user types:

```text
100% free
```

The query value under `encodeURIComponent`:

```text
100%25%20free
```

If input already contains raw encoded text `%25` and the application mistakes it for plaintext and encodes it again, you can get `%2525`. This is **double encoding**—not necessarily wrong in every pipeline, yet broken if caller and server disagree on whether "the value is already encoded."

**Design rule:** API functions should accept **raw component values** and perform **one intentional serialization**. Never pass strings that "might already be encoded" across layers without an explicit contract.

## 4. Encode at the Boundary of Use, Do Not Mutate Original Data

Data such as:

```text
Search term: "sách & phim"
```

may flow to:

- A JSON API response.
- An HTML text node.
- An HTML attribute.
- A URL query value.
- A SQL query parameter.
- A log event field.

Each destination has its own rules. Never store a "URL-encoded" version in the database and feed it straight into HTML, SQL, or clipboards.

### 4.1. Data-First and Sink-Specific Transformation

```mermaid
flowchart TD
    A["Original data: sách & phim"] --> B["URL query serializer"]
    A --> C["HTML text/attribute encoder"]
    A --> D["SQL bound parameter"]
    A --> E["JSON serializer"]
    B --> F["Query q=s%C3%A1ch%20%26%20phim"]
    C --> G["Context-appropriate HTML"]
    D --> H["DB query using bind"]
    E --> I["JSON response"]
```

**Never use B's output to replace all of C/D/E.** URL encoding is only a tool for URL components.

### 4.2. Which Strings Count as Untrusted?

Not only HTTP query input. URL components can originate from:

- Form fields, JSON request bodies, route params.
- Database records holding user data.
- Webhooks, queues, CSV imports, CMS content.
- Uploaded filenames, display names, search strings.
- External API responses or AI-generated text.

**Stored data remains untrusted** when routed into a new URL sink. Never treat the fact that a string lived in the DB or was URL-encoded by the frontend as proof of safety.

## 5. JavaScript: `encodeURIComponent` and `encodeURI` Have Different Purposes

### 5.1. `encodeURIComponent` Is for a Single URL Component Value

```js
const input = "book & film? giá=100%";

console.log(encodeURIComponent(input));
// book%20%26%20film%3F%20gi%C3%A1%3D100%25
```

`&`, `?`, `=`, and `%` are encoded so they cannot alter query structure when placed into a **query parameter value**.

### 5.2. `encodeURI` Preserves Many Structural Delimiters

```js
const input = "https://shop.example/search?q=book & film";
console.log(encodeURI(input));
// Preserves https://, ?q=, and &.
```

`encodeURI` can suit representing an already-structured URI, yet **is unsuitable for isolating data inside a query value**:

```js
// AVOID: & inside userSearch remains unencoded.
const url = "/search?q=" + encodeURI(userSearch);
```

| Input | `encodeURIComponent` | `encodeURI` |
|---|---|---|
| `a b` | `a%20b` | `a%20b` |
| `a&b` | `a%26b` | `a&b` |
| `a=b` | `a%3Db` | `a=b` |
| `a?b` | `a%3Fb` | `a?b` |
| `a#b` | `a%23b` | `a#b` |
| `a/b` | `a%2Fb` | `a/b` |
| `a%b` | `a%25b` | `a%25b` |
| `a+b` | `a%2Bb` | `a+b` |

**Conclusion:** the encoder must match the URL component. An API called "URL encoder" does not by itself guarantee proper usage.

### 5.3. When Is `decodeURIComponent` Needed?

```js
const encoded = "s%C3%A1ch%20%26%20phim";
const decoded = decodeURIComponent(encoded);
// sách & phim
```

Decode **exactly one component** per contract. `decodeURIComponent` can throw `URIError` on invalid percent sequences or malformed UTF-8. Never call it in a loop "to clean up" and never re-decode values already decoded by a framework query parser.

### 5.4. Invalid Unicode Strings

`encodeURIComponent` can throw `URIError` when a JavaScript string contains a **lone surrogate**. Some APIs convert text to Unicode scalar values and substitute malformed input with a replacement character; therefore, never assume all encoders behave identically on invalid Unicode. If byte-for-byte preservation is needed, define an explicit bytes/encoding contract and test on the real runtime.

## 6. Modern JavaScript: `URL` and `URLSearchParams`

Instead of manually concatenating `?`, `&`, and `=`, use a serializer that understands query structure.

### 6.1. A Query Value Containing Separators

```js
const url = new URL("https://shop.example/search");
const userInput = "sách & phim? giá=100%";

url.searchParams.set("q", userInput);
console.log(url.toString());
// https://shop.example/search?q=s%C3%A1ch+%26+phim%3F+gi%C3%A1%3D100%25
```

`URLSearchParams` applies `application/x-www-form-urlencoded` rules: spaces are typically represented as `+`. Meanwhile `encodeURIComponent` encodes spaces as `%20`. Both restore the text if the receiver uses the matching parser, yet they are **not byte-for-byte identical**.

### 6.2. Pass Raw Values, Not Pre-Encoded Strings

```js
const params = new URLSearchParams();

params.set("q", encodeURIComponent("a&b"));
console.log(params.toString());
// q=a%2526b (double-encoded)

params.set("q", "a&b");
console.log(params.toString());
// q=a%26b
```

`URLSearchParams` encodes automatically. Never encode manually before calling `set`/`append`.

### 6.3. `append` and `set` with Duplicate Query Keys

```js
const params = new URLSearchParams();
params.append("tag", "red");
params.append("tag", "blue");
console.log(params.toString());
// tag=red&tag=blue

params.set("tag", "green");
console.log(params.toString());
// tag=green
```

`append` permits multiple values per key, while `set` replaces existing values for that key. A tag filter API may permit duplicates; sensitive keys like `redirect_uri`, `role`, or `signature` usually need stricter rules. **URL encoding does not prevent query parameter pollution** when backend and gateway pick first vs. last value differently.

### 6.4. Query Keys Also Need Structure and Allowlists

```js
const params = new URLSearchParams();
params.set("q", userText);
params.set("sort", allowlistedSort); 
```

Here key names are constants. If clients can choose query keys freely, the serializer still encodes syntax validly yet can emit **unintended business keys**. Use enums/allowlists for query keys and sensitive values; never hand request design to untrusted input.

### 6.5. Base URL Must Belong to Policy

```js
const url = new URL("/search", "https://shop.example");
url.searchParams.set("q", userText);
```

`shop.example` is a trusted base. If users control the full base URL, `URLSearchParams` will not stop the URL from pointing at a malicious host. **Destination selection** requires separate validation to prevent SSRF and open redirects.

### 6.6. Signed URLs and Canonicalization

A signed URL may bind its signature to specific encoding, parameter order, and canonical query strings. `URLSearchParams.sort()` or setting a parameter can alter representation (such as space to `+`) and break the signature, even though logical data looks unchanged.

When handling signed URLs, use the exact serialization/canonicalization specified by the provider protocol; never parse and re-serialize a signed URL assuming its signature stays valid. When signing user-controlled data, specify exact signed bytes and prevent gateway/backend normalization mismatches.

## 7. Plus Signs `+` and Spaces in Query/Form Encoding

`application/x-www-form-urlencoded` has distinct rules for spaces. Example:

```text
Original value:    a+b c
Form encoded:      a%2Bb+c
Decoded value:     a+b c
```

- Literal `+` is **data** and gets encoded as `%2B`.
- Spaces in data are normally serialized as `+`.
- Form/query parsers following this spec decode `+` back to space.

### 7.1. Two Ways to Encode Spaces

```js
const value = "a b+c";
console.log(encodeURIComponent(value));
// a%20b%2Bc

console.log(new URLSearchParams({ q: value }).toString());
// q=a+b%2Bc
```

Both forms recover the original value on a compatible receiver. However, an HMAC signature over the raw query string will **differ** if `%20` is changed to `+` without applying the same canonicalization specification.

### 7.2. Parser Differentials Lead to Request Confusion

One parser may preserve vs. merge duplicate keys differently from another; some libraries treat `;` as a query separator while others do not; some decode malformed `%` permissively. Therefore:

- Apply the same canonicalization rules between **permission/signature checks** and **data consumption**.
- For critical query names (e.g., `redirect_uri`), specify zero/one/multiple occurrence rules explicitly.
- Never assume URL-encoded text is "a single query value" if the entire URL is parsed and input is decoded again.
- If a security check inspects the raw query while the business handler reads the parsed query, test for parser differentials.

### 7.3. `#` Inside a Query Value

```js
const text = "document#chapter-2";

const wrong = "/search?q=" + text;
// #chapter-2 becomes a fragment, no longer part of q.

const right = "/search?" +
  new URLSearchParams({ q: text }).toString();
// /search?q=document%23chapter-2
```

Fragments are normally **not sent** in HTTP request targets. An unencoded `#` can cause the server to receive a truncated search value.

## 8. URL Path Segments Differ from Query Parameters

Path:

```text
/files/{folderId}/{fileId}
/users/{userId}/invoices/{invoiceId}
```

Each braced part should be a **path segment** with a clear grammar, not an arbitrary relative path. Slashes `/` and dot segments carry routing semantics.

### 8.1. Encode One Segment, Not the Whole Path

```js
const id = "user/42";
const segment = encodeURIComponent(id);
// user%2F42

const url = new URL("/users/" + segment, "https://api.example");
console.log(url.pathname);
// /users/user%2F42
```

At serialization time, `%2F` keeps the slash as data inside the segment. However, a proxy/router/framework **may decode encoded slashes before routing** or reject routes containing them. Therefore, **never assume `encodeURIComponent` guarantees an arbitrary slash remains inside one segment across every backend**. If an ID does not need slashes, **validate ID grammar** (UUID, opaque token, allowed characters) to reject slashes upfront.

### 8.2. `..` Is Unreserved Yet Carries Path Semantics

```js
console.log(encodeURIComponent(".."));
// ..

const url = new URL("/files/../private", "https://api.example");
console.log(url.pathname);
// /private
```

`..` consists of two unreserved dots and passes unchanged through component encoding. Later, a URL parser/path resolver can turn it into **parent navigation**. Some URL parsers also process percent-encoded dot segments under specific rules.

**Never use URL encoding to "prevent path traversal."** If a feature needs a file, accept a file ID and check authorization; if relative paths are needed, validate segments, normalize/canonicalize under a root, and address symlinks/TOCTOU per threat model.

### 8.3. Encoded Slashes Do Not Behave Identically Across Layers

```text
User input:           a/b
URL-encoded segment:  a%2Fb
Proxy decoded once:   a/b
Router splits:        "a", "b" (depending on configuration)
```

When gateway/edge and app apply different decoding rules, an encoded field can turn into **route structure** at a downstream layer. Test the real HTTP path and avoid slashes in identifiers when unneeded.

### 8.4. Do Not Use `URL.pathname` to "Stuff Raw Paths"

WHATWG `URL` has specific rules for special URLs, dot segments, Unicode, percent escapes, and separators. Simply assigning `url.pathname = rawInput` does not validate `rawInput` as a single segment; `pathname` describes the **entire path**, not a parameter value.

Better approach:

1. Design a fixed route structure.
2. Validate each variable segment against business grammar.
3. Encode each segment per contract.
4. Test how proxies/routers decode.
5. On the server, verify object ID/authorization rather than trusting route text.

### 8.5. URL Paths Differ from Filesystem Paths

If a server concatenates a raw HTTP path into a filesystem path, **path traversal** can occur even if the URL was percent-encoded earlier. A file path inside a tenant's folder also does not prove the user is authorized to download it. Use opaque file ID → metadata → tenant/owner permission → server-managed storage key.

## 9. Path Segments, Relative Paths, and Fragments: Context-Specific Usage

### 9.1. One Segment Is Safer Than an Arbitrary Path

Endpoint example:

```http
GET /api/files/{fileId}
```

If `fileId` is a server-issued UUID, validate it:

```js
const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function requireFileId(value) {
  if (typeof value !== "string" || !UUID_RE.test(value)) {
    throw new Error("INVALID_FILE_ID");
  }
  return value;
}
```

This is a generic UUID grammar for illustration; real systems must validate their exact ID format and **still check authorization** on the object. Looking like a UUID does not make an ID an authorization capability.

### 9.2. If Multiple Segments Are Needed, Split Data First

```js
const trustedSegments = ["reports", "2026"];
const fileId = requireFileId(inputId);

const encodedPath = "/" +
  [...trustedSegments, fileId]
    .map((part) => encodeURIComponent(part))
    .join("/");
```

The slashes in the path are inserted by application code **between segments**, not taken from user input. When accepting arbitrary segments, validate empty strings, `.`/`..`, separators, reserved names, and depth.

### 9.3. Fragments Do Not Provide Authorization

```js
const url = new URL("https://docs.example/article");
url.hash = "section-" + sectionId;
```

URL fragments serve navigation/client-side semantics and are normally not sent to the HTTP server. Never put tokens or authorization-proving data in a fragment expecting the backend to inspect it; if the frontend uses the fragment to decide actions, enforce separate validation/DOM safety.

`URL.hash` is a setter for the whole fragment, not an access-control or XSS sanitizer. If the frontend turns the fragment into a selector or HTML injection sink, still use DOM-safe APIs and validate grammar.

### 9.4. Some Libraries Handle Fragments Differently from Queries

Do not apply `URLSearchParams` rules to fragments indiscriminately if the product uses a custom fragment grammar (e.g., an SPA hash router). A hash route can be its own **routing language** with `?`/`/`/`&`/`=` delimiters; use a dedicated parser/serializer and test frontend code.

## 10. Python: `urllib.parse` and `requests`

Python provides multiple percent-encoding APIs, each with distinct semantics.

### 10.1. `quote` for Path Segments

```python
from urllib.parse import quote

raw = "báo cáo & giá/2026.pdf"

print(quote(raw, safe=""))
# b%C3%A1o%20c%C3%A1o%20%26%20gi%C3%A1%2F2026.pdf
```

**Important point:** `urllib.parse.quote` defaults to `safe="/"`, which suits keeping path separators in a full path string, yet **is wrong when isolating a segment that may contain slashes**.

```python
from urllib.parse import quote

assert quote("a/b") == "a/b"        # Default preserves slash.
assert quote("a/b", safe="") == "a%2Fb"
```

To encode a single path segment value, pass `safe=""` and still validate that the value is not `.`/`..` and contains no separators if the business ID forbids them.

### 10.2. `urlencode` for Query Parameters

```python
from urllib.parse import urlencode

params = {
    "q": "sách & phim",
    "sort": "relevance",
}
query = urlencode(params)

print(query)
# q=s%C3%A1ch+%26+phim&sort=relevance
```

`urlencode` uses `quote_plus` for form encoding by default, turning space → `+`. When repeating keys such as tag filters:

```python
from urllib.parse import urlencode

pairs = [("tag", "red"), ("tag", "blue")]
print(urlencode(pairs))
# tag=red&tag=blue

params = {"tag": ["red", "blue"]}
print(urlencode(params, doseq=True))
# tag=red&tag=blue
```

Never pass an already URL-encoded query string into `urlencode` as a **raw value**; doing so double-encodes percent signs.

### 10.3. `quote_plus` vs. `quote`

```python
from urllib.parse import quote, quote_plus

value = "a b+c"
print(quote(value, safe=""))
# a%20b%2Bc
print(quote_plus(value))
# a+b%2Bc
```

Choose the function matching the contract: URL path segments normally do not use form-space `+`, whereas HTML form-encoded query values may use `quote_plus`.

### 10.4. `requests`: Use the `params` Argument

```python
import requests

# Only use a host/URL that passed trust policy.
response = requests.get(
    "https://api.example/search",
    params={"q": "sách & phim", "page": 2},
    timeout=5,
)
```

`requests` builds the query string from `params` rather than concatenating raw values. However, if the user controls the **base URL**, `params` does not prevent SSRF. If the app sends requests to partners, enforce redirect, DNS/IP/host policies, and network access controls.

### 10.5. `urljoin` Must Not Be Used to Control Untrusted Relative Targets

```python
from urllib.parse import urljoin

base = "https://trusted.example/app/"
assert urljoin(base, "profile") == \
       "https://trusted.example/app/profile"

# A user-controlled absolute URL can replace the entire target.
print(urljoin(base, "https://other.example/path"))
# https://other.example/path
```

`urljoin` performs URL resolution, not origin allowlisting. If the second argument is untrusted, **never assume the result stays on the base host**. Validate the relative target's grammar, reject absolute/scheme-relative URLs if disallowed by policy, and verify the parsed origin of the result.

## 11. Java: `URLEncoder` Is a Form Encoder, Not a Path Encoder

`java.net.URLEncoder` uses `application/x-www-form-urlencoded` rules, not a general encoder for every URL slot.

### 11.1. Query Values with UTF-8

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String value = "sách & phim";
String encoded = URLEncoder.encode(
    value, StandardCharsets.UTF_8
);
// s%C3%A1ch+%26+phim
String url = "https://shop.example/search?q=" + encoded;
```

Spaces are encoded as `+` per form encoding. **Never encode an entire URL** with `URLEncoder` expecting scheme, host, path, and query separators to remain intact.

### 11.2. Why Not Use It Directly for Path Segments?

```java
String encoded = URLEncoder.encode(
    "my report.pdf", StandardCharsets.UTF_8
);
// my+report.pdf
```

In a path, `+` is normally a literal plus; servers/routers do not automatically decode `+` into space as form query parsers do. Thus it is a **context-wrong representation** if you need a path segment containing a space.

Prefer the framework's URI builder with dedicated APIs for encoding path segments. Do not manually replace `+` with `%20` via a simple regex thinking you handled every edge case of percent escapes, dot segments, or encoded slashes.

### 11.3. Spring `UriComponentsBuilder`

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

String userId = "user-1001"; // Validated ID grammar.

URI uri = UriComponentsBuilder
    .fromUriString("https://api.example")
    .path("/users/{id}")
    .encode()
    .buildAndExpand(userId)
    .toUri();
```

`UriComponentsBuilder` constructs URLs by components, though behavior for template expansion, reserved characters, `encode()`, `build()`, and `buildAndExpand()` can vary across versions and call sequences. **Test `/`, `?`, `#`, `%`, Unicode, and `..` on the actual deployed library**; never pass an already-encoded value into a builder and encode it again.

### 11.4. Successful `java.net.URI` Parsing Does Not Imply Safety

A `URI` object exposes `getScheme()`, `getHost()`, `getPath()`, and `getRawQuery()`. However, parsing successfully **does not prove the URL belongs to an allowed host** or does not point to a private IP, redirect, or SSRF target. Full destination URLs need a separate policy; URI builders are serialization tools, not access-control layers.

## 12. Go: `url.QueryEscape` and `url.PathEscape`

Go's `net/url` standard library distinguishes query and path encoding.

### 12.1. `url.Values.Encode` for Query Parameters

```go
package main

import (
    "fmt"
    "net/url"
)

func main() {
    q := url.Values{}
    q.Set("search", "sách & phim")
    q.Set("page", "2")

    fmt.Println(q.Encode())
    // page=2&search=s%C3%A1ch+%26+phim
}
```

`Values.Encode` serializes query keys/values per Go's rules. If a URL is signed, key ordering and encoding rules must match the signing protocol; never re-encode a signed query string without verifying canonicalization.

### 12.2. Query and Path Differ

```go
package main

import (
    "fmt"
    "net/url"
)

func main() {
    fmt.Println(url.QueryEscape("a b+c"))
    // a+b%2Bc

    fmt.Println(url.PathEscape("a b/c"))
    // a%20b%2Fc
}
```

`PathEscape` encodes a segment differently from `QueryEscape`. Still, servers/proxies may handle encoded slashes differently, and `..` still requires validation. Encoding APIs do not replace authorization or SSRF prevention.

## 13. HTML Attributes Containing URLs: Two Contexts to Protect

### 13.1. Query URL Embedded in `href`

A link:

```html
<a href="/search?q=...">Tìm kiếm</a>
```

has two syntactic layers:

1. `q` is a URL query value, requiring URL component serialization.
2. The URL sits inside an **HTML attribute**, requiring HTML attribute encoding or a DOM/template API that renders attributes safely.

Never concatenate raw user text into HTML source thinking `encodeURIComponent` suffices for HTML as well, especially when users can select a **full URL**.

### 13.2. Prefer DOM-Safe APIs

```js
const link = document.createElement("a");

const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userText);

link.href = url.toString();
link.textContent = "Tìm kiếm";
container.append(link);
```

Here the base origin/path is app-chosen; `URLSearchParams` keeps the query value as data, while `textContent` sets the label as text. **Assigning `href` does not automatically strip `javascript:` if the input is a user-supplied full URL**; this example is safer because the full destination is not chosen by the user.

### 13.3. Template Autoescaping and URI Builders

```jinja2
<a href="{{ search_url }}">Tìm kiếm</a>
```

`search_url` should be built on the server via a URL builder/query serializer; template autoescaping handles the **HTML attribute context**. Never mark a raw user URL as `safe` just to skip HTML escaping.

A properly HTML-escaped URL can still hold a dangerous scheme or host. **Attribute output encoding and URL destination validation are two independent layers.**

### 13.4. URLs in JavaScript or CSS Are Different Contexts

```html
<script>
  const url = "USER_INPUT";
</script>
```

Putting text into JavaScript source requires **JavaScript string/JSON serialization** and HTML script embedding protections, not just URL encoding. Placing a URL inside CSS `url(...)` has its own quoting grammar and scheme policy.

Prefer avoiding inline JavaScript, passing data via DOM APIs or JSON responses. When embedding JSON inside `<script>`, HTML-safe serialization is required; never assume `JSON.stringify` alone covers every HTML embedding context.

### 13.5. Block Malicious Schemes and Off-Policy URLs

In `href`, `src`, iframes, or resource-loading contexts, user-submitted full URLs can use `javascript:`, `data:`, `file:`, or other schemes. If business logic permits only external HTTPS links, parse and allowlist `https:`, validating host/port as needed. Resource loads also rely on CSP, sandboxing, and trusted origins.

## 14. User-Chosen URLs: Validate Destination, Do Not Encode the Whole URL

Two distinct problems:

| Requirement | Input | Defense |
|---|---|---|
| Search on app's own domain | Raw `q` | Trusted base + `URLSearchParams` |
| Profile resource path | `userId` | Validate ID grammar + path segment encoding |
| Redirect to partner | Full URL | Parse + allowlist scheme/host/port |
| Server fetches user URL | Full URL | SSRF controls over DNS/IP/redirects/egress |
| File download | File ID | Authorization + server-managed storage key |
| HTML links | URL/text | Scheme validation + HTML attribute encoding |

### 14.1. Do Not Use `encodeURIComponent(fullURL)` to Validate Hosts

```js
const candidate = "https://other.example/path";
const encoded = encodeURIComponent(candidate);
// This is a URL component, not a validated destination.
```

Use a URL parser and destination policy instead:

```js
function approvedRedirect(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const u = new URL(raw);
  if (u.protocol !== "https:" ||
      u.username || u.password || u.port !== "") {
    throw new Error("UNAPPROVED_DESTINATION");
  }

  const allowed = new Set([
    "partner.example",
    "checkout.partner.example"
  ]);

  if (!allowed.has(u.hostname.toLowerCase())) {
    throw new Error("UNAPPROVED_DESTINATION");
  }
  return u.toString();
}
```

**Scope:** this pattern is for a **redirect destination allowlist**; it is insufficient for **server-side fetches**. SSRF requires separate DNS/IP/redirect and network egress controls. With WHATWG `URL`, default ports may be normalized; test your concrete policy on implementation.

### 14.2. Scheme-Relative URLs

```text
//other.example/path
```

A URL beginning with `//` can switch hosts even without `https:` in the string. If redirects permit only **internal relative paths**, reject scheme-relative and absolute targets; after resolution, verify the parsed origin remains permitted.

### 14.3. `@` and Userinfo

```text
https://trusted.example@other.example/path
```

In this URL, `trusted.example` can be userinfo while the actual host is `other.example`. Checking `startsWith("https://trusted.example")` on the raw string can be fooled. **Compare the parsed hostname/origin**, never a raw URL prefix.

### 14.4. IDNA, Unicode Domains, and Trailing Dots

Hostnames can be normalized via IDNA/punycode, case folding, trailing dots, or URL parser rules. Use a standard parser and allowlist **exact normalized hosts** or dot-bounded subdomain matches, never an unbounded `endsWith("partner.example")` (which matches `notpartner.example`).

### 14.5. Evaluate Open Redirects Against Business Logic

An application may intentionally redirect to an external partner. The risk is letting **callers pick off-policy destinations** or abusing a trusted domain's redirect link to send recipients to untrusted websites. When only internal redirects are needed, prefer **server-defined route names/tokens** over letting clients supply full URLs.

## 15. SSRF: URL Encoders Do Not Restrict Network Destinations

**SSRF** occurs when a server is tricked into sending HTTP/network requests to destinations outside permitted scope. A URL with properly encoded query values can still point to loopback, private IPs, metadata services, or internal systems.

```text
User input URL
  -> parse
  -> validate scheme/host
  -> DNS resolve
  -> connect IP
  -> optional redirect(s)
  -> fetch response
```

### 15.1. Defense Layers When the Backend Fetches URLs

- **Design preference:** accept a provider ID/resource ID and let the server select the trusted base URL.
- **Scheme/host/port:** allowlist as needed; usually HTTP(S) and specific hosts only.
- **DNS and IP:** verify resolved addresses belong to allowed ranges; block loopback/private/link-local/metadata and disallowed ranges.
- **Rebinding:** prevent the HTTP client from re-resolving to a different IP after preflight without applying the same policy near connection time.
- **Redirects:** disable auto-follow or **revalidate every redirect target** under the same DNS/IP policy.
- **Network egress:** enforce outbound proxies/firewalls/service-level network isolation, not just application checks.
- **Quotas:** timeouts, max redirects, response bytes, concurrency, and rate limits.
- **Credentials:** never forward `Authorization`/`Cookie` headers to redirected external hosts automatically.

Never cite a URL encoder, raw string regex, or `startsWith("https://")` as SSRF protection.

### 15.2. Example That Looks Safe Yet Crosses the Wrong Boundary

```js
// AVOID: user selects the entire host/destination.
const url = new URL(req.body.targetUrl);
url.searchParams.set("size", "small");
const response = await fetch(url);
```

`searchParams` encodes `size` properly, yet never verifies the destination. An image-resizing endpoint should accept an **image ID** and construct a trusted provider URL, or use an SSRF-safe fetch architecture if arbitrary URLs must be accepted.

### 15.3. Signed URLs Do Not Guarantee SSRF Safety

A URL carrying a valid provider signature does not prove the host/IP is permitted for a server-side fetch. URL signing, authorization, network destination, and resource quotas are distinct boundaries.

## 16. Canonicalization, Double Encoding, and Multi-Layer Decoding

```mermaid
flowchart LR
    A["Client URL"] --> B["Proxy/CDN"]
    B --> C["HTTP router"]
    C --> D["App validation"]
    D --> E["Filesystem/HTTP client"]
    E --> F["Destination"]
```

### 16.1. Double Encoding

```text
Raw text:                    ../private
Encoded slash:              ..%2Fprivate
Encoded twice:              ..%252Fprivate
One decode of double:       ..%2Fprivate
Second decode:              ../private
```

If validation inspects the representation at layer C while the real sink decodes again at layer E, data can turn into **path structure** after validation has completed.

**The solution is not encoding more times.** Define clearly which layer decodes, validate the exact value that will be used, and avoid passing strings of unclear "raw vs. encoded" status across parsers.

### 16.2. Canonicalization and Authorization Are Different

URL parsers may normalize hostnames, default ports, dot segments, percent escapes, and Unicode. That assists comparison, yet does not make the URL authorized for business purposes. Check **resource ID, origin, host, permissions, and destination IP** after appropriate normalization.

### 16.3. Percent-Escape Case, Plus Signs, and Signatures

`%2f` and `%2F` decode to the same byte yet **differ as raw strings**; `+` and `%20` can both represent space in form parsers yet differ in bytes. When building signed URL/HMAC schemes, apply identical canonicalization rules for:

1. Percent encoding and hex capitalization.
2. Query ordering and duplicate keys.
3. Space/plus behavior.
4. Unicode text normalization.
5. Resource ID, expiry, permissions, and issuer.
6. Never re-serializing a signed URL with a different serializer after signing.

Use the provider's signing library if an API defines the algorithm; manual query string concatenation risks inconsistent signatures and authorization.

### 16.4. Query Parameter Pollution

```text
/action?role=user&role=admin
```

If one layer picks the first value and another picks the last, they interpret the request differently. URL encoding only stops a value from accidentally injecting extra parameters; if the client **can already pass a raw query** or supply multiple values, you still need a duplicate-key policy and authorization enforced on the **exact parsed representation** used for execution.

### 16.5. Header/Redirect Sinks Must Not Be Treated Like Query Sinks

```js
// AVOID: user chooses the full redirect destination.
res.redirect(req.query.next);
```

Use route IDs or allowed destinations via the framework's response header API, never concatenating raw CR/LF into `Location` headers. URL encoding **does not replace HTTP header safety or open-redirect validation**.

## 17. Distinguishing URL Encoding from Other Injection Defenses

| Sink | What Data Could Be Interpreted As | Proper Defense |
|---|---|---|
| URL query value | `&`/`=` as parameter syntax | Query serializer (`URLSearchParams`, `urlencode`) |
| URL path | Slashes/dot segments, route structure | Segment grammar + encoder + server routing policy |
| HTML attribute | Quotes/markup/scriptable URLs | Attribute escaping/DOM + scheme policy |
| JavaScript source | String/code syntax | Context-right JS/JSON serialization + avoid inline code |
| SQL/NoSQL | Query structure/operators | Parameter binding/allowlisted structures |
| OS command | Shell/argument syntax | Fixed executable, separate `argv`, option allowlist |
| LDAP/XPath | Filter/expression syntax | Context-safe binding/encoding |
| Template | Template source/expressions | Fixed template source, named data binding |
| File path | Filesystem target | Opaque ID, containment, symlink/TOCTOU policy |
| Server HTTP fetch | Network destination | SSRF-safe scheme/host/IP/redirect/egress |
| CSV/Log | Spreadsheet formulas/log control chars | CSV quoting + formula policy/structured logging |
| AI tool URL | Untrusted instruction/tool destination | Allowed tools/targets + authorization |

### 17.1. URL-Encoded Text Is Not SQL-Safe

```js
// UNSAFE even after encoding the URI component.
const q = encodeURIComponent(userSearch);
db.query("SELECT * FROM items WHERE name = '" + q + "'");
```

This is still SQL string concatenation. Use prepared statements and tenant scoping.

### 17.2. URL Encoding Does Not Prevent Command Injection

```js
// AVOID:
exec("curl " + encodeURIComponent(userUrl));
```

Beyond corrupting URL representation, the code still builds a command string. Use an HTTP client with SSRF policy, or a fixed executable with separate `argv` if invoking a process is mandatory.

### 17.3. URLs in HTML Are a Nested Context

Safe link construction flow: data → URL query serializer → URL → **HTML attribute encoder/DOM property**. If a full URL comes from the user, enforce a scheme/host allowlist first. An HTML-escaped URL can still be a disallowed destination.

### 17.4. URLs Emitted to CSV/Logs/JSON Need Extra Steps

When writing CSV for spreadsheets, still apply CSV quoting and formula policies. When logging, use structured fields, redact query secrets, and prevent forged log lines. When placing into JSON responses, use a JSON serializer rather than manually concatenating percent-encoded strings.

## 18. Implementation Flows: Output Encoding at the Right Boundary

### 18.1. Search Link

```mermaid
flowchart TD
    A["User text"] --> B["Input type/length validation"]
    B --> C["URLSearchParams.set(q, text)"]
    C --> D["App-owned /search path"]
    D --> E["DOM-safe href/HTML attribute"]
    E --> F["Browser HTTP request"]
    F --> G["Server query parsed once"]
    G --> H["Schema/authz/bound SQL"]
```

Original data is never stored in the database as a "URL-safe string." When emitted into a URL, the serializer targets the exact component. When the server receives the query, schema/authorization and SQL binding remain necessary.

### 18.2. Partner Redirect

```text
Validated partner ID
  -> server-owned partner base URL
  -> add query values with URL builder
  -> verify action scope/expiry
  -> redirect through framework header API
  -> log metadata without secret-bearing URL
```

### 18.3. Server-Side Fetch

```text
Validated resource ID
  -> trusted provider URL template
  -> component encoder
  -> HTTP client with SSRF-safe DNS/IP/redirect/egress controls
  -> timeout/response byte/content-type quotas
  -> validate parsed response and authorization
```

**A URL encoder is one small step in a defense pipeline, not an "input filter" replacing all other steps.**

## 19. Component-Based URL Encoder Test Matrix

Test suites must distinguish **query value serialization**, **path segment encoding**, **full URL parsing**, **HTML embedding**, **destination validation**, and **real HTTP layer behavior**.

| Category | Input / Scenario | Expected Result |
|---|---|---|
| Normal query text | `hello world` | Value preserved after round-trip; space follows serializer policy. |
| Ampersand | `a&b` | Creates no new query parameter. |
| Equals | `a=b` | Does not split name/value boundary. |
| Question mark | `a?b` | Starts no new query outside the target slot. |
| Hash | `a#b` | Does not turn into a fragment. |
| Percent | `100%` | `%` validly represented, not a malformed escape. |
| Plus | `a+b` | Literal `+` round-trips without becoming a space. |
| Slash in query | `a/b` | Does not alter route path. |
| Slash in path ID | `a/b` | Per grammar, usually rejected or encoded as one segment; verify routing. |
| Dot segment | `..` | Never rely on encoding instead of traversal validation. |
| Vietnamese Unicode | `cà phê & trà` | UTF-8 encoded and round-trips exact text. |
| Emoji | `😀` | UTF-8 percent escapes/round-trips accurately. |
| Combining marks | Precomposed vs. decomposed Unicode | Explicit normalization policy when comparisons/signatures matter. |
| JS lone surrogate | Malformed Unicode string | Encoder behavior/errors tested. |
| Empty value | `q=` | Distinguish empty vs. missing per contract. |
| Null/undefined | Non-string JS API input | Does not serialize literal strings outside policy. |
| Duplicate keys | `tag=red&tag=blue` | Allowed if schema permits; distinguish from sensitive keys. |
| Sensitive duplicate | `redirect_uri` appears twice | Reject or handle under strict uniqueness rules. |
| Already-encoded query | `a%26b` as raw string | Avoid double encoding per contract. |
| Two decode layers | `..%252Fprivate` | Does not bypass path check via second decode. |
| Malformed percent | `%ZZ` or `%` | Clear parser error/representation, no ambiguous fallback. |
| Encoded slash | `a%2Fb` | Integration test gateway/router; no segment-count confusion. |
| Absolute URL as relative | `https://other.example` | Does not override trusted base. |
| Scheme-relative URL | `//other.example` | Blocked when redirect permits internal routes only. |
| Userinfo host confusion | `https://good.example@bad.example` | Validate parsed host, not raw prefix. |
| JavaScript scheme | `javascript:...` | Blocked from link destinations under HTTPS-only policy. |
| Data/file scheme | `data:...`, `file:...` | Rejected when outside business policy. |
| Unicode/IDNA domain | Unicode hostname | Normalize/allowlist via standard URL parser. |
| Port | `https://partner.example:8443` | Enforces allowed port policy. |
| Redirect chain | Partner URL redirects to internal host | Blocked by SSRF/network/redirect policy. |
| DNS rebinding | Host changes IP between check and connect | Egress enforcement near connection time. |
| HTML attribute | User text/URL with quotes and markup | DOM/attribute encoding, not `innerHTML`. |
| JavaScript embedding | URL inside inline script | JS/HTML-safe serialization or avoid inline scripts. |
| Signed URL | Query re-serialization | Preserves canonicalization/expiry; does not break signature. |
| CSV export of URL | URL with formula-like prefix | Separate CSV/spreadsheet policy. |
| Backend query parsing | `+`, `%20`, duplicates | Identical semantics between validator and handler. |
| Authorization | Valid file ID for another tenant | Denied despite valid URL encoding. |
| SQL sink | URL query value containing SQL-like text | Parameterized query, no concatenation. |
| Header destination | Redirect target with control chars | Header API and destination allowlist. |

### 19.1. Round-Trip Tests Matter More Than "Looking Pretty"

An encoder test should verify both directions:

```text
raw component value
  -> serialize component
  -> parse/decode with matching receiver
  -> original semantic value
```

Do not necessarily compare raw URL strings for equality because `%20` vs. `+` or key ordering may differ while the parser yields the same value. **However**, if the system signs raw bytes, raw byte equality/canonicalization is mandatory. Tests must reflect the **real contract**.

### 19.2. Test That Queries Create No Unintended Keys

```js
import assert from "node:assert/strict";

const userInput = "notebook&sort=price";
const u = new URL("https://shop.example/search");

u.searchParams.set("q", userInput);

assert.equal(u.searchParams.get("q"), userInput);
assert.equal(u.searchParams.has("sort"), false);
assert.equal(u.searchParams.size, 1);
```

This snippet verifies data stays inside a single `q` value after serialize/parse. It **does not** verify the server parses HTTP queries identically to JavaScript; backend integration tests are required.

### 19.3. Test `+` and Space

```js
import assert from "node:assert/strict";

const input = "a b+c";
const params = new URLSearchParams();
params.set("q", input);

assert.equal(params.toString(), "q=a+b%2Bc");

const parsed = new URLSearchParams(params.toString());
assert.equal(parsed.get("q"), input);

assert.equal(encodeURIComponent(input), "a%20b%2Bc");
```

This test highlights two APIs producing different representations that still round-trip the same text.

### 19.4. Test Percent Signs and Double Encoding

```js
import assert from "node:assert/strict";

const text = "100% free";
const params = new URLSearchParams({ q: text });

assert.equal(params.get("q"), text);
assert.equal(params.toString(), "q=100%25+free");

const alreadyEncoded = "a%26b";
const twice = new URLSearchParams({ q: alreadyEncoded });

assert.equal(twice.toString(), "q=a%2526b");
assert.equal(twice.get("q"), alreadyEncoded);
```

**Never call `decodeURIComponent(twice.get("q"))` a second time** when the contract defines the original value as `a%26b`. Decoding again turns literal text into `a&b`.

### 19.5. Test Path ID Validation Beyond Encoding

```js
import assert from "node:assert/strict";

const SAFE_ID = /^[A-Za-z0-9_-]{1,64}$/;

function requireResourceId(raw) {
  if (typeof raw !== "string" || !SAFE_ID.test(raw)) {
    throw new Error("INVALID_RESOURCE_ID");
  }
  return raw;
}

assert.equal(requireResourceId("u_1001"), "u_1001");
assert.throws(() => requireResourceId("../private"));
assert.throws(() => requireResourceId("u/1001"));
assert.throws(() => requireResourceId("u%2F1001"));
```

Here the schema deliberately rejects `%` and slashes so it never depends on whether the server/router decodes encoded slashes again. This is a **business ID constraint**, not a universal rule forbidding percent signs in all URL paths.

### 19.6. Python Query Builder Test

```python
from urllib.parse import urlencode, parse_qs, quote

data = {"q": "sách & phim", "page": "2"}
encoded = urlencode(data)

assert parse_qs(encoded, strict_parsing=True) == {
    "q": ["sách & phim"],
    "page": ["2"],
}

assert quote("a/b", safe="") == "a%2Fb"
assert quote("a/b") == "a/b"
```

`parse_qs` returns **lists of values** per parameter; the application must decide duplicate/empty-value rules per contract before business authorization. Other parsers may behave differently on malformed escapes or empty values.

### 19.7. Integration Test Across the Gateway

Test against the real stack:

1. Browser/HTTP client encodes a query value containing `&`, `#`, `+`, `%`, and Unicode.
2. Gateway receives the request without unsafe path/query rewriting.
3. Router parses exactly **one** parameter key/value as defined by schema.
4. Controller does not decode a second time.
5. Database uses bound parameters and tenant scoping.
6. Response links render safely into the HTML/DOM context.

For encoded slashes and dot segments, inspect the **URL path through the reverse proxy and framework**, not just a standalone JS function.

## 20. Case Study: Search Link Suffering Query Parameter Injection

An app constructs a link:

```js
// Initially:
const href = "/products?q=" + searchText;
```

User enters:

```text
headphones&sort=price-desc
```

Frontend produces:

```text
/products?q=headphones&sort=price-desc
```

Even though the intent was only searching for a string containing `&`, the backend receives an extra `sort` parameter. If `sort` drives SQL `ORDER BY` without an allowlist, the issue can combine with **dynamic SQL structure injection**.

### 20.1. Fix the URL Serialization Layer

```js
const link = document.createElement("a");

const url = new URL("/products", window.location.origin);
url.searchParams.set("q", searchText);

link.href = url.toString();
link.textContent = "Xem sản phẩm";
container.append(link);
```

Now `&` in `searchText` remains data inside `q`. No unintended `sort` appears.

### 20.2. Fix the Backend Layer

```ts
// Pseudocode: request params are parsed by the framework.
const q = requireBoundedSearchText(req.query.q);

const sort = parseSortEnum(req.query.sort ?? "relevance");
const items = await repository.search({
  tenantId: context.identity.tenantId,
  query: q,
  sort,
  pageSize: 20,
});
```

`parseSortEnum` must map from an allowlist of fixed identifiers rather than using client values as SQL syntax. `repository.search` needs parameterization, authorization, pagination, and rate limits. **URL encoding only fixes placing the value into the query**, not how `sort` is handled at the database.

### 20.3. If the Link Is Emitted into HTML Email

Build the link with a URL builder, then place it into an HTML attribute using template autoescaping. Never concatenate raw URLs/text into HTML source. For email clients, verify output encoding and schemes; never send raw user HTML merely because the URL was encoded.

### 20.4. If the System Generates Signed Search Links

Apply signing/canonicalization **after the URL is serialized properly** per protocol. Never add or sort parameters after signing if the signature covers the raw query. The backend verifies the signature using the same algorithm, checks expiry/scope and authorization; never use signatures as a reason to drop pagination or DB quotas.

## 21. Case Study: `next` Redirect Parameter

A login endpoint accepts:

```http
GET /login?next=/account
```

After login, the app redirects to `next`. An unsafe approach:

```js
// AVOID:
res.redirect(req.query.next);
```

Users can swap `next` for an external URL or a network-path reference. **Syntactically valid URL encoding of `next` does not prevent open redirects**, because after decoding, the backend still receives a user-chosen full URL.

### 21.1. Preferred Design

If only a small set of targets is valid, use app-managed route names:

```js
const routes = new Map([
  ["home", "/"],
  ["account", "/account"],
  ["orders", "/orders"],
]);

const key = typeof req.query.next === "string"
  ? req.query.next
  : "home";

const target = routes.get(key);
if (!target) {
  throw new Error("UNAPPROVED_ROUTE");
}

res.redirect(target);
```

This is a static registry; callers pick only a **valid key**, never an arbitrary URL destination. If deep links are needed, enforce a strict relative target grammar, parsing/normalization, and same-origin verification matching browser/router behavior.

### 21.2. Full URL Redirects May Need HTTPS/Host Allowlists

If business requirements permit redirecting to partners, use a parsed scheme/host allowlist as in section 14, checking the target after URL normalization and scoping by actor. Never rely on a raw `https://trusted.example` prefix due to userinfo and hostname confusion.

### 21.3. Redirects Are Not Request Signing

A URL with a URL-encoded `next` parameter is neither signed nor authorized. When post-login redirects touch access tokens, authorization codes, or OAuth callbacks, enforce **protocol-specific exact redirect URI matching, `state`/nonce/PKCE**, and related security controls rather than a loose domain allowlist.

## 22. Self-Assessment Exercises with Answers

### Exercise A — Does `encodeURI` Protect a Query Value?

```js
const value = "áo&discount=100";
const url = "/search?q=" + encodeURI(value);
```

**Answer:** No. `encodeURI` preserves `&` in such cases, allowing an unintended `discount` key to be created. Use `URLSearchParams.set("q", value)` or a component encoder for the query value.

### Exercise B — Encoding an Entire URL

```js
const full = "https://shop.example/search?q=hi";
const encoded = encodeURIComponent(full);
```

**Answer:** Wrong context. `:`, `/`, `?`, and `=` belonging to URL structure get converted into data. Use `URL`/`URLSearchParams` and serialize each component individually.

### Exercise C — Plus Signs and Spaces

Given `text = "red+blue shirt"`. **How will `URLSearchParams` represent it?**

**Answer:** `red%2Bblue+shirt` in the query value: the literal plus becomes `%2B` and the space becomes `+` per `x-www-form-urlencoded` rules.

### Exercise D — Slashes and Dot Segments

```js
const value = "team/42";
const encoded = encodeURIComponent(value);
// team%2F42
```

**Question:** Is the backend guaranteed to still see a single path segment?

**Answer:** No. A proxy or router may decode `%2F` back to a slash before routing. If the ID does not need slashes, validate grammar to reject them; if needed, design the route/protocol carefully and test the full path.

**Follow-up:** Does `encodeURIComponent("..")` stop traversal?

**Answer:** No; the output is still `..`. Path/ID validation and authorization are required.

### Exercise E — Double Encoding

```js
const q = encodeURIComponent("a&b");
const params = new URLSearchParams({ q });
```

**Answer:** `q=a%2526b` (the percent sign from the first encoding is encoded again). Pass the raw value to the serializer and maintain a consistent contract.

### Exercise F — Open Redirect

```http
GET /login?next=https%3A%2F%2Fother.example%2F
```

**Answer:** URL encoding does not stop redirects. The backend decodes `next` into an external URL; use an approved route ID or a parsed destination allowlist. For OAuth callbacks, enforce exact redirect URI matching, `state`/nonce/PKCE, and protocol policies.

### Exercise G — Host Confusion

```text
https://trusted.example@other.example/path
```

**Answer:** The real host is `other.example`; `trusted.example` can be userinfo. Raw prefix checks fail. Parse and match the hostname/origin against an allowlist.

### Exercise H — URL in an HTML Attribute

```html
<a href="USER_INPUT">Mở</a>
```

**Answer:** HTML attribute escaping or a DOM API is needed, plus scheme validation if `USER_INPUT` is a full URL. URL encoding alone does not prevent `javascript:` or HTML context injection.

### Exercise I — Signed URLs and Spaces

A signed URL containing `q=a%20b` is rewritten by another serializer to `q=a+b`. **Is the signature guaranteed to remain valid?**

**Answer:** No. The two raw strings differ in bytes even if form parsers return the same value. Follow the issuer's canonicalization protocol and never mutate after signing.

### Exercise J — Python `urljoin`

```python
from urllib.parse import urljoin
url = urljoin("https://trusted.example/app/", user_supplied)
```

**Answer:** If input is an absolute or scheme-relative URL, it can override the host. Enforce relative path grammar and check the parsed origin; never treat `urljoin` as an origin allowlist.

### Exercise K — URL-Encoded Value and SQL

Input is percent-encoded and then the backend uses string concatenation to build SQL.

**Answer:** SQL injection can still occur after decoding—and even before decoding, concatenation is not parameterization. Use bound SQL parameters and permission checks.

### Exercise L — SSRF

A server accepts a full `targetUrl` from a user, runs `new URL(targetUrl)`, and appends a query via `URLSearchParams` before `fetch`.

**Answer:** Only serialization improved. You must restrict scheme/host/port, DNS/IP/redirects/egress, and resource budgets, or redesign around a trusted provider URL + validated resource ID.

### Exercise M — Fragments

```js
const bad = "/search?q=" + "doc#part2";
```

**Answer:** Browsers treat `#part2` as a fragment and omit it from the HTTP request. The query serializer must encode `#` as `%23` when it is part of `q`'s data.

## 23. Code Review Checklist: URL Encoder

### Components and Encoding

- [ ] Identified the exact data slot: query name/value, path segment, fragment, or full URL.
- [ ] Used `URLSearchParams`/`urlencode` or equivalent builders for queries rather than raw concatenation.
- [ ] Avoided using `encodeURI` to isolate untrusted query parameter values.
- [ ] Avoided calling `encodeURIComponent` on an entire URL.
- [ ] Avoided passing already-encoded values into serializers to prevent double encoding.
- [ ] Distinguished `+`, `%20`, and `%2B` per form/query semantics.
- [ ] In Python, distinguished `quote(safe="")` vs. `quote_plus`; in Java, treated `URLEncoder` as form encoding, not path; in Go, distinguished `QueryEscape` vs. `PathEscape`.
- [ ] Tested round-trips for Unicode/UTF-8, `&`, `=`, `?`, `#`, `/`, `%`, quotes, and non-ASCII.
- [ ] Defined clear contracts for duplicate/empty/missing query values; sensitive keys reject conflicting values.
- [ ] Stored business values in raw semantic form and encoded per sink on output.

### Routing, Canonicalization, and Authorization

- [ ] Path identifiers enforce grammar/size allowlists instead of relying solely on URL encoding.
- [ ] Handled `.`, `..`, absolute/relative paths, encoded slashes, double decoding, and percent normalization.
- [ ] Proxy/router/backend share consistent decoding policy; integration tested over the real HTTP path.
- [ ] Avoided decoding data a second time after the framework already decoded it.
- [ ] Security checks and business actions operate on the same parsed/validated representation.
- [ ] URL paths never map directly to arbitrary filesystem paths; file access relies on IDs, confinement, and permissions.
- [ ] Tenant/object/action authorization is independent of URL encoding.
- [ ] Signed URLs follow the issuer/protocol canonicalization and are never mutated after signing.

### Full URLs, Redirects, and SSRF

- [ ] User-controlled URLs are parsed and checked against scheme/host/port/userinfo policies before use.
- [ ] Hosts are never validated via unbounded raw string prefix/suffix checks.
- [ ] Open redirects use a route registry/allowlist; raw `next` cannot pick arbitrary destinations.
- [ ] Scheme-relative URLs and userinfo host confusion are covered by tests.
- [ ] Hostname IDNA, Unicode, trailing dots, and normalization are handled by a standard parser.
- [ ] Server-side fetches enforce DNS/IP, redirect, rebinding, and network egress policies near connection time.
- [ ] Credential headers/cookies are never forwarded to out-of-scope hosts.
- [ ] Timeouts, redirect counts, response byte caps, and concurrency quotas are enforced.
- [ ] Signed URLs are never treated as proof that a user owns all permissions on a resource.

### Nested Sinks and Testing

- [ ] URLs in HTML `href`/`src` use DOM APIs or attribute autoescape plus a scheme policy.
- [ ] URLs in JavaScript/CSS/JSON use context-specific serializers rather than URL encoding alone.
- [ ] Percent-encoding is never used as a SQL/NoSQL/LDAP/XPath/shell/template sanitizer.
- [ ] URLs exported to CSV/logs apply spreadsheet/structured-logging policies and redact query secrets.
- [ ] Unit tests verify query serialization, round-trips, double encoding, and prevention of unexpected keys.
- [ ] Integration tests verify router/paths, signed URLs, redirects, proxy normalization, and authorization.
- [ ] SSRF network policies are tested in an authorized staging/harness environment.
- [ ] After upgrading frameworks, URL parsers, or HTTP clients, encoding/canonicalization is retested.
- [ ] Documentation never describes a URL-encoded string as "sanitized against all injections."

## 24. Five-Step Guide to Choosing an Encoder

1. **Determine structural authority.** Does the application control scheme, host, route, and query keys, or can the user choose the entire URL?
2. **Identify the component.** Query parameter, single path segment, fragment, or full destination?
3. **Validate business rules.** Type, length, ID, enum, separators, duplicate keys; if a full URL, enforce scheme/host/port/network policy.
4. **Serialize once.** Pass raw values to the component serializer. Avoid raw concatenation and double encoding.
5. **Protect downstream sinks.** HTML/DOM escaping, browser URL scheme policies, server-side authz/parameterization, SSRF controls, signatures, and end-to-end tests.

```mermaid
flowchart TD
    A["Untrusted input"] --> B{"Output location?"}
    B -->|"Query value"| C["URLSearchParams/urlencode"]
    B -->|"Path segment"| D["Validate ID + segment encoder"]
    B -->|"Full destination"| E["Parse + destination policy"]
    C --> F["Build structured URL"]
    D --> F
    E --> F
    F --> G["DOM/HTML/HTTP context"]
    G --> H["Server parsing + authorization + sink defense"]
```

## Key Takeaways

**A URL encoder keeps untrusted data safely within a single URL component.** Percent-encoding uses `%HH` over bytes; `&` inside a query value or `/` inside a path segment can be encoded so they are not parsed as structural delimiters **at that serialization step**. Still, query/form, path, fragment, and full URLs follow different rules—`encodeURI`, `encodeURIComponent`, `URLSearchParams`, `quote`, `URLEncoder`, and `PathEscape` are not freely interchangeable.

**Prefer URL builders with a trusted base**, pass raw values, test round-trips, and avoid double encoding/decoding. A URL-encoded path segment is **not** automatically safe against dot segments, encoded slashes, symlink/path traversal, or authorization bypasses. An encoded full URL is **not** automatically safe to redirect or fetch without scheme/host policies and SSRF-safe DNS/IP/redirect/egress controls.

Finally, URLs placed inside HTML/JavaScript/CSS/SQL/shell/CSV/logs still require defenses matching **their target sink context**. URL encoding is a URL-syntax layer, not a universal "input sanitizer."

**Testable invariant:** a user-supplied value may become **only the data of a defined URL component**, never altering URL structure, choosing an unauthorized destination/resource, or turning into executable syntax at downstream sinks.
