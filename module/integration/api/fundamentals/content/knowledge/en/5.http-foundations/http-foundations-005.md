# Character Encoding, Percent-Encoding, and Special Character Handling Rules

In an integration API, real-world data rarely consists only of English letters and digits. Customer names contain Vietnamese diacritics, product names contain `&` or `+`, document codes contain `/`, and search parameters contain spaces, question marks, or `#` characters. Putting those values directly into a URI or decoding them incorrectly can cause two systems to **interpret the same request differently**.

For example, a user wants to search for a product named **"Cà phê & trà"**. If an application manually concatenates strings:

~~~text
GET /v1/products?name=Cà phê & trà
~~~

the name is not encoded into a valid URI form; spaces and Unicode characters do not belong in pure ASCII URI syntax, and `&` may be interpreted as a delimiter between query parameters. A call could search for the wrong product, be rejected by a gateway, or produce different results between client and server.

Because an API is a **communication contract between systems**, providers and consumers must align on each processing layer:

1. **Characters and byte encoding:** typically Unicode and UTF-8.
2. **URI syntax and percent-encoding:** turning bytes into `%HH` sequences when needed so data is not mistaken for delimiters.
3. **Position-specific rules:** path segments, query parameters, fragments, and form bodies are handled differently.
4. **Decoding, normalization, and validation:** avoiding double decoding, wrong charsets, path ambiguity, and security vulnerabilities.
5. **Interoperability:** resources and requests must be interpreted consistently across browsers, HTTP libraries, proxies, and applications.

## 1. Distinguishing Unicode Characters, UTF-8 Bytes, and URI Strings

**Unicode** identifies characters by code point; for example, the character `é` has code point `U+00E9`. **UTF-8** is an encoding that turns code points into sequences of **bytes**. HTTP transmits bytes over the network; percent-encoding uses ASCII characters to place those bytes in appropriate URI positions.

Illustrative process for the word `café`:

~~~text
Unicode string:  c   a   f   é
Code points:     U+0063 U+0061 U+0066 U+00E9
UTF-8 bytes:     63    61    66    C3 A9
URI value:       c     a     f     %C3%A9
Result:          caf%C3%A9
~~~

The character `é` is UTF-8 encoded into **two bytes `C3 A9`**, and each byte that needs escaping in the URI is represented as `%C3` and `%A9`. **`%C3%A9` represents two bytes**, not a direct conversion of code point `U+00E9` into a single `%HH` sequence.

A Vietnamese example:

~~~text
Hà Nội
↓ UTF-8 then percent-encoding where needed
H%C3%A0%20N%E1%BB%99i
~~~

Here, `à` has two UTF-8 bytes `C3 A0`, `ộ` has three bytes `E1 BB 99`, and the space is byte `20`, typically encoded as `%20`.

### URI and IRI

Traditional URI syntax uses ASCII characters defined in RFC 3986. **IRIs** extend the representation so Unicode characters can be displayed directly. A browser may show the user an address like `/search?q=Hà Nội`, then convert it into an appropriate form before sending the request.

In an API contract, use a representation that can be exchanged consistently over HTTP, such as `/search?q=H%C3%A0%20N%E1%BB%99i`. Do not rely on every tool converting Unicode characters in addresses according to the exact same rules.

**Internationalized domain names** are a separate topic: the host part may require IDNA/Punycode processing under DNS rules. Do not arbitrarily apply percent-encoding to an entire domain name the way path/query values are handled.

## 2. How Does Percent-Encoding Work?

Percent-encoding represents one byte using a percent sign `%` followed by **two hexadecimal digits**. For example:

| Hex Bytes | Representation | Meaning When Decoded in Context |
| --- | --- | --- |
| `20` | `%20` | Space |
| `2F` | `%2F` | Forward slash `/` |
| `3F` | `%3F` | Question mark `?` |
| `23` | `%23` | Hash `#` |
| `26` | `%26` | Ampersand `&` |
| `3D` | `%3D` | Equals sign `=` |
| `2B` | `%2B` | Plus sign `+` |
| `25` | `%25` | Literal percent sign `%` |
| `C3 A9` | `%C3%A9` | Character `é` when bytes are decoded as UTF-8 |

`%2f` and `%2F` represent the same byte, because hex digits are case-insensitive. Many systems **emit** percent-encoding with uppercase hex digits for consistency, though lowercase should not be treated as a different byte.

The `%HH` format always corresponds to **one byte**; characters whose UTF-8 encoding takes two, three, or four bytes require the corresponding number of percent-encoded groups.

### "Unreserved" Characters and "Reserved" Characters

According to URI syntax, the **unreserved** set is:

~~~text
A–Z  a–z  0–9  -  .  _  ~
~~~

These characters are normally kept as-is, and percent-encoded forms of them can be normalized back to the original characters where appropriate. However, do not arbitrarily normalize security-significant strings before determining path boundaries and system-wide policies.

The **reserved** set consists of characters that have syntactic roles depending on position:

~~~text
: / ? # [ ] @ ! $ & ' ( ) * + , ; =
~~~

Not every reserved character is forbidden from appearing unencoded. For instance, `/` separates path segments, `?` starts the query, and `&` typically separates parameters in form-style query syntax. **Preserve delimiters when they serve a structural function, and encode them when they are data inside a component.**

### Encode the Right Component, Never the Whole URI at Once

Suppose there are three business values:

~~~text
customerId = "cus/19"
keyword    = "áo + ấm"
page       = "2"
~~~

Do not insert `cus/19` directly as `/customers/cus/19` if `/` is part of the ID, because the server may interpret it as **two path segments**. Whenever possible, prefer issuing safe, stable IDs such as `cus_19`. If the contract genuinely allows `/` inside a path segment value, the client must encode it as `%2F` and verify support across all gateway/router layers; many layers may reject or decode slashes before the application receives the request.

The correct process is:

~~~text
Structure: /v1/customers/{customerId}/orders?keyword={keyword}&page={page}
Data:      customerId = cus_19, keyword = áo + ấm, page = 2
Result:    /v1/customers/cus_19/orders?keyword=%C3%A1o%20%2B%20%E1%BA%A5m&page=2
~~~

The `/`, `?`, `&`, and `=` characters that form the **URI structure** must be preserved; only **individual values** are encoded according to the rules of their position.

## 3. URI Structure Determines the Meaning of Special Characters

An HTTPS URI may look like:

~~~text
https://api.example.com/v1/files/report%2Bfinal?q=milk%20%26%20tea#section-2
| scheme |     host     |         path          |       query       | fragment
~~~

Each part has a different role:

| Component | Role | Rules to Remember |
| --- | --- | --- |
| Scheme | `https` indicates access method | Do not percent-encode the scheme |
| Authority/host | Server hostname or service address | Handle host per DNS/IDNA and URL parser rules |
| Path | Routing and resource identification | `/` separates path segments; data within each segment must be encoded individually |
| Query | Filtering, search, pagination parameters | `?` starts the query; `&` and `=` typically separate names/values when parsers follow that convention |
| Fragment | Client-side document position | Everything after `#` **is not sent in the HTTP request target** |

In the example, `report%2Bfinal` is a name with a plus sign, `q=milk%20%26%20tea` is the search value `milk & tea`, and the fragment `section-2` serves the client side. To make `#` part of query data, use `%23`:

~~~text
/search?q=C%23
→ query q has value "C#"
~~~

Conversely:

~~~text
/search?q=C#notes
→ query q is "C", fragment is "notes"
→ server does not receive "#notes" in a standard request target
~~~

### Question Marks and Ampersands in Queries

If a user searches for the exact string `a?b&c=d`, the entire string must be encoded **as a single value**:

~~~text
Search value:  a?b&c=d
Encoded query: q=a%3Fb%26c%3Dd
URI: /v1/search?q=a%3Fb%26c%3Dd
~~~

If `/v1/search?q=a?b&c=d` is sent, a query parser following common conventions may parse two parameters: `q=a?b` and `c=d`. A second `?` inside the query does not necessarily start a new query per URI syntax, yet it easily causes inconsistencies if data is not properly encoded.

### Dots, Double Dots, and Slashes in Paths

Paths have special segments `.` and `..` used for relative path resolution. Using values containing `.`, `..`, or their encoded forms as IDs requires caution because URL parsers, proxies, and routers may normalize them before routing.

If an ID contains `/`, **do not assume `%2F` is always safe across every gateway**: one layer may decode it into a slash and alter the number of path segments. For free-form data such as file paths, consider an **opaque ID** like `file_83`, a query parameter, or a JSON body with an explicit contract instead of cramming an entire file path into a path segment.

## 4. Spaces and Plus Signs: The Most Common Trap in Queries and Forms

In standard URI encoding, a space typically becomes `%20`. However, the **`application/x-www-form-urlencoded`** format specifies **encoding spaces as `+`** in form values; a literal plus sign in data must become `%2B`.

| Actual Value | Standard URI Component Percent-Encoding | Form Encoding |
| --- | --- | --- |
| `hello world` | `hello%20world` | `hello+world` |
| `a+b` | `a%2Bb` | `a%2Bb` |
| `a + b` | `a%20%2B%20b` | `a+%2B+b` |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | `c%C3%A0+ph%C3%AA` |

Precisely because popular query libraries use form rules, the query string `q=a+b` is often decoded as **`a b`** by those parsers. To pass a **literal plus sign** consistently, send `q=a%2Bb`.

**Do not treat `+` as a space everywhere.** In a URI path, a plus sign does not have general "space" semantics like form rules. If a server mistakenly applies form-decoding to a path segment, it can corrupt IDs. The contract must specify the decoder per component.

### Example with a Form Body

~~~http
POST /v1/contact-forms HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

fullName=H%C3%A0+Nguy%E1%BB%85n&message=C%2B%2B+%26+API
~~~

In the example, `fullName` has the value `Hà Nguyễn` and `message` has the value `C++ & API`. The body uses **form encoding because of the declared `Content-Type`**, not because every HTTP body must be percent-encoded.

Switching to JSON changes the payload:

~~~http
POST /v1/contact-forms HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "fullName": "Hà Nguyễn",
  "message": "C++ & API"
}
~~~

JSON carries Unicode characters as UTF-8. There is no need to replace `&` with `%26` or plus signs with `%2B` in JSON strings. Manually percent-encoding `message` inside JSON will **alter the business data** unless the server specifies an extra decoding layer.

## 5. URI Encoding Is Position-Specific: Path Segment, Query Key, and Query Value

A common programming mistake is taking a full URL and calling a single "encode" function on it. Correct behavior depends on **whether this is an entire URL, a path segment, or a query parameter value**.

### Path Segments

With identifier `sku/red+xl`:

~~~text
Original value:       sku/red+xl
One encoded segment:  sku%2Fred%2Bxl
Intended URI example: /v1/products/sku%2Fred%2Bxl
~~~

But as noted, `%2F` inside a segment may not be handled consistently by routers/gateways. API design should prefer an **opaque ID without slashes** or another transport mechanism when path-like IDs are needed. Do not build URIs by inserting untrusted data unencoded into paths.

### Query Keys and Values

When constructing queries, **parameter names** might also need encoding if dynamically generated, although well-designed APIs typically use a fixed set of names. Each value is encoded before joining with `=` and `&`:

~~~text
name = "Cà phê & trà"
sort = "price+desc"
→ /v1/products?name=C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0&sort=price%2Bdesc
~~~

If using an `application/x-www-form-urlencoded` serializer, spaces may become `+` and still decode properly under the same rules. What matters is that **sender and receiver agree on the serializer/parser**.

### Repeated Parameters, Order, and Empty Values

Example:

~~~text
/v1/products?tag=coffee&tag=organic
/v1/products?tag=coffee%2Corganic
~~~

The two URIs above are **not equivalent by default**. The first has two `tag` parameters; the second has one value containing a comma. The contract must state whether repeated parameters, comma-separated lists, or another format is supported.

Similarly, distinguish:

~~~text
?filter=    → filter parameter present with an empty string value per common parsers
              (example text: "?filter=")
(no filter) → filter parameter omitted entirely
~~~

A bare `?filter` without `=` can be handled differently by application parsers; avoid relying on undocumented semantics.

Query parameter order should normally **not affect business meaning** unless explicitly stated in the contract. However, URI bytes can affect **request signatures, cache keys, and canonicalization**; signing or caching systems must agree on exact sorting, escaping, and normalization rules.

## 6. Examples of Safe URL Construction Using Standard Libraries

Standard libraries handle percent-encoding per component, preventing missing or duplicate escaping.

### Python: `urllib.parse.quote` and `urlencode`

~~~python
from urllib.parse import quote, urlencode, urlsplit, parse_qs

# Quote only a single path segment, not the entire path.
item_id = "sku/red+xl"
path = "/v1/products/" + quote(item_id, safe="")
# path = "/v1/products/sku%2Fred%2Bxl"

params = {
    "name": "Cà phê & trà",
    "sort": "price+desc",
}
query = urlencode(params)  # form rules: space -> +
url = "https://api.example.com" + path + "?" + query

print(url)
# https://api.example.com/v1/products/sku%2Fred%2Bxl?name=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&sort=price%2Bdesc

parsed = urlsplit(url)
print(parse_qs(parsed.query)["name"][0])  # Cà phê & trà
~~~

Notes:

- `quote(value, safe="")` encodes slashes inside a **segment value**. By default, `quote` may leave slashes unencoded, so pass `safe=""` to protect segment boundaries.
- `urlencode` encodes queries using form rules so **spaces become `+`**, unlike `quote` which defaults spaces to `%20`.
- When a parameter has multiple values, `urlencode(..., doseq=True)` can be used with appropriate data; the server contract must permit repeated parameter names.
- Avoid building URLs from user-supplied path parts without validation and scoping. Percent-encoding prevents syntax ambiguity, yet **does not replace authorization checks or restricting accessible resources**.

### JavaScript: `encodeURIComponent` and `URLSearchParams`

~~~javascript
const itemId = "sku+red";
const path = "/v1/products/" + encodeURIComponent(itemId);
// "/v1/products/sku%2Bred"

const params = new URLSearchParams({
  name: "Cà phê & trà",
  sort: "price+desc",
});
// params.toString() uses form semantics for query values:
// "name=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&sort=price%2Bdesc"

const url = new URL(path + "?" + params.toString(), "https://api.example.com");
console.log(url.toString());
~~~

`encodeURIComponent` fits **a single data component** of a URI, while `URLSearchParams` fits query parameters. Do not call `encodeURIComponent` on the entire string `https://api.example.com/v1/products?id=...`, because it will encode `:`, `/`, `?`, and `=`, which are structural.

Additional note: `encodeURIComponent` leaves certain characters unencoded that RFC 3986 classifies as reserved, such as `!` or single quotes. This does not necessarily make a URL invalid; if a system requires **a specific canonical encoding** (especially for request signing), use the exact canonicalization algorithm from the contract rather than assuming all libraries emit identical byte strings.

### Avoiding Double Encoding

Suppose data is already encoded as:

~~~text
caf%C3%A9
~~~

If encoded a second time as though it were unencoded text, `%` is encoded into `%25`:

~~~text
caf%25C3%25A9
~~~

A server that decodes once sees the literal text **`caf%C3%A9`**, not `café`. To avoid this bug, clearly separate variables holding **raw data** from variables holding a **serialized URI**; ideally encode only at a single request-building boundary.

At the same time, do not automatically decode data multiple times to "fix" client mistakes. A second decoding pass can alter meaning and open paths to bypassing security filters.

## 7. Special Character Handling in HTTP Request Targets and Bodies

HTTP has distinct data layers. Seeing `%` in a URL does not mean the same mechanism applies to bodies or headers.

### HTTP Request Target

A typical HTTP/1.1 request uses path and query in the request target:

~~~http
GET /v1/products?name=caf%C3%A9&tag=a%2Bb HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Here:

- `/v1/products` is the path to the collection resource.
- `name=caf%C3%A9` encodes the name `café`.
- `tag=a%2Bb` ensures `+` is treated as data in the query value, not interpreted as a space by form parsers.

In HTTP/2, the path and query are typically transmitted in the `:path` pseudo-header; encoding semantics of URI components must still remain consistent.

### JSON Bodies Do Not Use Percent-Encoding by Default

~~~http
POST /v1/products HTTP/1.1
Content-Type: application/json

{
  "name": "Cà phê & trà",
  "description": "Packed 1kg / bag"
}
~~~

JSON in open system communication uses UTF-8. Special characters inside a **JSON string** must be escaped according to **JSON syntax**, such as double quotes `\"`, backslashes `\\`, and control characters via their corresponding escapes. Forward slashes `/`, `&`, and Vietnamese diacritics in JSON do not need percent-encoding.

For example, the same value can be written:

~~~json
{ "name": "café", "quote": "He said: \"OK\"" }
~~~

or certain Unicode characters may be expressed using equivalent `\uXXXX` escapes in JSON. Do not confuse JSON escaping with URI percent-encoding.

### Form Bodies Follow Their Own Rules

When `Content-Type: application/x-www-form-urlencoded`, the body typically takes the form:

~~~text
name=C%C3%A0+ph%C3%AA&note=C%2B%2B+%26+API
~~~

This is **form syntax**: `&` and `=` separate key/value pairs by convention, `+` represents a space in forms, and `%2B` represents a literal plus sign.

### Headers and Download Filenames

HTTP headers also have their own syntax and limits. Do not assume any arbitrary Unicode string can be placed directly into a header value and understood identically by every proxy. For certain header parameters that need Unicode filenames, extended encoding standards exist, for example:

~~~http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

`filename*` illustrates RFC 8187 extended parameter syntax with charset and percent-encoding; `filename` here provides an ASCII fallback. This is a **rule for specific header parameters**, not an invitation to percent-encode all headers.

### Byte Length Differs from Character Length

`Content-Length`, when used, is the **byte count of the message content**, not the number of Unicode characters in the text. For example, `é` is one character but two UTF-8 bytes; `Hà` is two characters but three UTF-8 bytes.

When generating HTTP requests/responses, let the library compute length from actual bytes rather than counting characters and setting `Content-Length` manually.

## 8. Unicode Normalization and Identity Consistency

Two strings that look identical do not necessarily share the same Unicode code points. For instance, `é` can be represented as:

~~~text
Precomposed form:
"é" = U+00E9
UTF-8 bytes: C3 A9
URI representation: %C3%A9

Decomposed form (base character + combining mark):
"e" + U+0301
UTF-8 bytes: 65 CC 81
URI representation: e%CC%81
~~~

Two strings can **render identically** yet differ in bytes and percent-encoding. If a backend uses person names, filenames, or keywords for matching, clearly define:

- Is Unicode normalized to a form like **NFC** before storing/comparing?
- Is comparison case-sensitive and diacritic-sensitive in Vietnamese?
- Are leading/trailing spaces trimmed or consecutive spaces collapsed?
- Are these rules applied before or after uniqueness checks?
- Does normalization alter original data the user expects to preserve?

**Percent-encoding does not solve Unicode equivalence.** It only represents bytes in URI positions where needed.

For resource IDs, prefer server-issued **opaque identifiers** that are stable over time and avoid personal data. If the contract permits Unicode-based IDs, clearly specify normalization so client, gateway, and server do not treat the same object as two distinct identities.

### Do Not Confuse URL Normalization with Business Data Normalization

Uppercasing hex digits from `%2f` to `%2F`, normalizing certain unreserved characters, normalizing Unicode to NFC, and lowercasing email addresses are **distinct transformations**. They cannot be arbitrarily reordered or applied across all fields. In particular, never alter the case of IDs defined as case-sensitive by the provider.

## 9. Decoding at the Trust Boundary: Exactly One Layer and the Right Context

Ideal pipeline from request to business value:

~~~mermaid
flowchart LR
    A["Client Unicode data"] --> B["UTF-8 encode"]
    B --> C["Percent-encode one URI component"]
    C --> D["HTTP library sends request target"]
    D --> E["Gateway / router determines URI structure"]
    E --> F["Decode component with unified parser"]
    F --> G["Validate / authorize / execute business logic"]
~~~

The core point is that **URI structure must be determined using consistent rules before turning data into a new path**. If the gateway decodes one way and the application decodes another way, the same request can be routed/authorized under one path while executing under another.

### Double Decoding and Path Traversal

A string can be encoded twice:

~~~text
Raw request segment: %252e%252e%252f
Decoded once:        %2e%2e%2f
Decoded twice:       ../
~~~

If the gateway treats the segment as ordinary data after one decoding pass, while the application decodes again and treats it as a file path, the input can turn into **`../`** and escape the allowed directory. This is a class of **path traversal / route confusion** risk.

Defense requires multiple layers:

1. Clearly define where percent-decoding happens and avoid extra decoding passes outside the contract.
2. Validate path segments against an appropriate schema/allowlist before using them as filenames, routes, database queries, or resource keys.
3. When working with files, use surrogate IDs or safe storage APIs; canonicalize and verify that the resolved path stays inside the allowed directory using OS-level mechanisms.
4. Enforce authorization against the **canonically resolved resource**, not a raw URL string that has not undergone the same canonicalization rules.
5. Test how proxies, gateways, routers, and frameworks handle `%2F`, `%2E`, backslashes, dots, and nested encoded sequences.

### Control Characters, NUL, and CRLF

Bytes `00`, `0D`, and `0A` correspond to NUL, carriage return, and line feed. In percent-encoded form, they are `%00`, `%0D`, and `%0A`. They **must not be treated as harmless data in every context**. When decoded and inserted without validation into logs, HTTP headers, file paths, or internal queries, they can cause parsing failures or inject data across line boundaries.

The contract should specify allowed characters per field, length limits, and behavior when control characters are detected. Percent-encoding does not replace input validation, output escaping, or parameterized queries.

### Invalid Percent-Encoded Input

Examples:

~~~text
%       (missing two hex digits)
%G1     (invalid hex digit)
%C3%28  (byte sequence does not form valid UTF-8)
~~~

Parsers should reject or handle these according to a **well-defined policy**, rather than silently turning invalid bytes into replacement characters and treating them as IDs. For APIs requiring valid UTF-8, returning `400 Bad Request` with a structured error code is typically appropriate when invalid percent-encoding or invalid UTF-8 bytes are received.

Policies that "auto-correct malformed encodings" easily create discrepancies between client, gateway, and application, especially in signature verification and authorization.

## 10. Impact on Caching, Request Signatures, and Interoperability

URIs that differ in raw bytes yet are equivalent under certain normalization rules can produce multiple cache keys or different signature verification outcomes.

For example, the representations below may be interpreted identically **at the level of a query parameter value** when the same parser is used:

~~~text
?q=hello%20world
?q=hello+world       (under a form query parser)
~~~

Yet the **request target strings on the wire are not identical**. If a system signs requests over raw bytes, the signatures will differ. If a cache keys on raw URL strings, it may create two entries. If a proxy normalizes one way while the server signs another way, requests may be rejected or misinterpreted.

Therefore, when canonical requests or signatures are needed, the contract must specify:

- Which components' UTF-8 bytes are included.
- When to percent-encode; which bytes are escaped; whether hex letters are uppercase.
- Whether query parameters are sorted, and whether sorting is by name only or by name and value.
- How duplicate parameter names, empty parameters, and `+` signs are handled.
- Whether paths are raw or normalized; rules for `%2F`, `.`, and `..`.
- Which byte form of the body is hashed/signed—before or after compression/transformation.
- Which headers are included in the canonical string.

**Do not invent your own canonicalization algorithm when integrating with a provider that publishes a signing spec.** Each side must follow that exact specification, because intuitively "tidying up" encoding can alter bytes and break signatures.

### Stability of Resource URIs

When migrating from a legacy system to a new one, changing charsets or path handling should not silently change IDs/URIs that partners have stored. If rules must change, provide versioning, migration guides, legacy URI compatibility plans, and resource mapping mechanisms.

For example, if slash-containing IDs were previously accepted by a bespoke router and a new gateway blocks `%2F`, the long-term fix is usually **defining canonical delimiter-free IDs** and publishing a migration path, rather than adding another layer of encoding to "sneak past" the gateway.

## 11. Designing API Contracts for Fields with Special Characters

When designing an endpoint, decide **where data goes** and its corresponding encoding rules:

| Data | Typical Suitable Location | Notes |
| --- | --- | --- |
| Stable ID `ord_517` | Path segment `/orders/ord_517` | Encode segment individually; never concatenate raw data |
| Search keyword `Cà phê & trà` | Query value `?q=...` | Standard serializer; distinguish structural `&` from data |
| Tag list `coffee`, `organic` | Repeated query param or array in body | Contract explicitly states syntax; do not assume comma splitting |
| Multi-sentence Unicode product description | JSON body | UTF-8, escaped per JSON, never percent-encode text fields |
| Security token | Appropriate header per auth mechanism | Avoid query/path and logs; encoding is not security |
| Download filename | Header parameter such as `filename*` if suitable | Follow specific header rules; include fallback |
| User-supplied storage path | JSON body or mapping via opaque ID | Never use directly as a server/filesystem path |
| String-to-sign | Canonical representation per spec | Bytes of URL/headers/body must match identically |

### Example: A Product Search API

User requirement: search for products matching `"sữa & bánh"`, sorted by `name+asc`.

~~~http
GET /v1/products?q=s%E1%BB%AFa%20%26%20b%C3%A1nh&sort=name%2Basc HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The server decodes the **values**:

~~~json
{
  "filters": {
    "q": "sữa & bánh",
    "sort": "name+asc"
  }
}
~~~

This JSON only illustrates the parsing result, not a mandatory endpoint response. The server must validate whether `sort` belongs to the allowed list; never treat a percent-encoded/decoded string as trusted input to interpolate directly into a SQL `ORDER BY`. When filtering real data, use parameterization or map sort fields via an allowlist.

### A Short, Testable Contract Specification

~~~yaml
endpoint: GET /v1/products
queryParameters:
  q:
    type: string
    required: false
    description: Unicode keyword; sent via a UTF-8 query serializer.
  sort:
    type: string
    required: false
    allowedValues:
      - name_asc
      - name_desc
    description: Avoid using + as an ambiguous sort symbol.
errors:
  - httpStatus: 400
    code: INVALID_QUERY_ENCODING
  - httpStatus: 400
    code: INVALID_SORT
~~~

This is an **illustrative contract snippet**, not complete OpenAPI syntax. It clarifies the rules the client needs to know: UTF-8 strings, component-appropriate encoding, allowed `sort` values, and errors with stable codes. In a real API, express this via OpenAPI with corresponding request/response examples.

## 12. Interoperability Testing Across Systems

Testing must go beyond basic ASCII happy paths. A useful test matrix:

| Input Value | Test Location | Expectation / Verification Point |
| --- | --- | --- |
| `café` | Query | UTF-8 bytes and decoded received value match |
| `Hà Nội` | Query | Spaces and Unicode characters preserved properly |
| `a+b` | Query | Literal plus sign preserved after parsing (must encode as `%2B` for form parsers) |
| `milk & tea` | Query | `&` does not create unintended extra parameters |
| `C#` | Query | `#` becomes data when sent as `%23` |
| `a/b` | Path segment | Router/gateway has explicit policy for encoded slashes |
| `100%` | Query/body | Percent sign in URI is `%25`; kept literal in JSON |
| `é` and `e` + combining mark | Name/slug field | Are NFC normalization and comparison consistent? |
| `%252e%252e%252f` | Path segment | Does not double-decode into path traversal |
| `%G1`, `%C3%28` | Request target | Error response per policy, no ambiguous interpretation |
| Two query params with same name | Query | Accepts list, takes last value, or rejects? |
| Empty query vs. absent query | Query | Contract distinguishes clearly and tests both |
| JSON containing `\"`, `\\`, accented chars | Body | JSON parser preserves data accurately per JSON escaping |

### Self-Check 1

To search for the string **`C++ & API`**, which query is appropriate if the server uses a form parser?

A. `?q=C++ & API`  
B. `?q=C%2B%2B+%26+API`  
C. `?q=C%20%20%20%26%20API`

**Answer: B.** The two literal plus signs must become `%2B%2B`, spaces become `+` in form encoding, and `&` becomes `%26`. A causes ambiguity around spaces and parameter boundaries; C drops the literal plus signs.

### Self-Check 2

The original string `caf%C3%A9` is **literal data to be stored** in a query parameter; what should the client send?

**Answer:** `caf%25C3%25A9` (when using a serializer that percent-encodes the value). This is not a double-encoding bug if the `%` sign genuinely belongs to the **original data**. The key is distinguishing raw value `café` from raw value `caf%C3%A9`.

### Self-Check 3

A server receives request target `/v1/files/%252e%252e%252fsecret.txt`. The gateway decodes once, and the application decodes a second time before joining with the storage directory. What is the risk?

**Hint:** The second decoding produces `../secret.txt`; without path validation after resolution, there is a path traversal risk. Decoding must be unified, path segments validated, and access restricted to the permitted scope.

### Self-Check 4

A JSON body has `{"name":"Hà Nội"}`. Should it be written as `{"name":"H%C3%A0%20N%E1%BB%99i"}`?

**Answer:** No. JSON uses JSON encoding over UTF-8 bytes and escapes characters per JSON syntax. Percent-encoding is for URI components or specific formats such as form encoding; altering JSON data this way changes the string value unless the server specifies custom decoding.

## 13. Pre-Release API Checklist

- [ ] Unicode/UTF-8 is defined as the exchange rule for text data, with any exceptions stated.
- [ ] Clients encode **each URI component**, never encoding a whole URL as a single value.
- [ ] Path segments do not directly take values containing slashes, `.`/`..`, or untrusted data without validation; opaque IDs are used where appropriate.
- [ ] Queries are serialized/parsed consistently; rules for `+`, space, `&`, duplicate params, and empty values are documented.
- [ ] JSON bodies, form bodies, and headers follow their **own `Content-Type`/syntax**, not blanket percent-encoding.
- [ ] Policies exist for Unicode normalization, string comparison, and resource identity if Unicode data affects matching.
- [ ] No unintended repeated decoding; gateway, router, and application agree on encoded slash/dot/percent handling.
- [ ] Malformed URI percent-encoding or invalid UTF-8 is handled consistently with clear errors.
- [ ] Control character validation, length limits, authorization, and safe logging are in place.
- [ ] If signing requests or caching, exact byte-level canonicalization is specified and tested end-to-end.
- [ ] Tested with Vietnamese diacritics, spaces, plus signs, percent signs, hashes, slashes, and nested encoded strings across the full client–gateway–server chain.

## Key Takeaways

**Unicode defines characters, UTF-8 defines bytes, and percent-encoding represents bytes in URIs where needed.** Characters such as `/`, `?`, `#`, `&`, and `=` can control URI structure and must be encoded when used as **data**; `+` means space in **form encoding**, not in every URL component. Reliable API design requires **encoding the right component, decoding consistently at exactly one layer, validating input and enforcing authorization after resolving the resource**, and aligning normalization rules for caches, signatures, and integrated systems.
