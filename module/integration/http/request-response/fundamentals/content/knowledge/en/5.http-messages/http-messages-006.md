# Field Names, Field Values, and Basic Reading Rules in HTTP

When a client calls an API, an HTTP message contains more than just a method, URL, or status code. It also contains **HTTP fields**: pairs of **field names** and **field values** used by clients, servers, and proxies to carry metadata and processing instructions. HTTP fields support authentication, representation selection, caching, redirects, content delimitation, and many other behaviors.

For example, `Accept: application/json` is an HTTP field. `Accept` is the **name**, and `application/json` is the **value**. In HTTP/1.1, this pair is represented as a *field line* inside the header section:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "catalog-v3"

```

Reading field names and values properly lets you trace the full HTTP request–response round trip: what data type the client wants, what the server actually returns, why a cache receives `304 Not Modified`, why a `Location` redirect happens, and why a request is rejected for an unsupported format.

**Lesson goals:** Accurately recognize `Name: value` syntax in HTTP/1.1; understand that field names and field values follow different rules; read whitespace, repeated fields, list-based fields, empty fields, and values containing special punctuation; and apply these rules to troubleshoot issues across HTTP/1.1, HTTP/2, and HTTP/3.

## 1. Where Do Fields Live in an HTTP Message?

In HTTP/1.1, a message is normally read in this order:

```text
START-LINE\r\n
Field-Name: field value\r\n
Another-Field: another value\r\n
\r\n
[MESSAGE BODY if present]
```

`\r\n` here denotes **the two bytes CR and LF**, not four literal transmitted characters. Bracketed text is explanatory only.

| Component | Example | Role |
| --- | --- | --- |
| **Start-line** | `POST /v1/items HTTP/1.1` | Control data: request method and target, or response status |
| **Field name** | `Content-Type` | Identifies which field is being provided |
| **Delimiter** | `:` | Separates field name from field value in HTTP/1.1 |
| **Field value** | `application/json` | Metadata/directive following that specific field's syntax |
| **Empty line** | A single `CRLF` after the last field line | Terminates the header section |
| **Body** | JSON, HTML, images, files | Content bytes if the message has a body |

Example of a complete request:

```http
POST /v1/items HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"A1","qty":2}
```

In this message, `POST /v1/items HTTP/1.1` is the **request line**, the next four lines are **field lines**, the empty line ends the header section, and the trailing JSON is a **body** of 20 ASCII bytes. Sending `Content-Type: application/json` neither replaces the JSON body itself nor replaces the method or request target.

HTTP also supports **trailer fields** (in applicable scenarios), which appear *after* content rather than inside the header section. Semantically they remain HTTP fields, though their position and whether intermediaries forward them must be considered separately.

## 2. Rules for Field Names

### 2.1. Field Names Must Be Valid Tokens

HTTP field names use **token** syntax: at least one character from ASCII letters, digits, or a specific set of allowed punctuation symbols. Permitted punctuation characters include `!`, `#`, `$`, `%`, `&`, single quote `'`, `*`, `+`, `-`, `.`, `^`, `_`, backtick (ASCII 0x60), `|`, and `~`.

| Proposed Name | Valid Name Syntax? | Explanation |
| --- | --- | --- |
| `Content-Type` | Yes | ASCII letters and hyphen |
| `X-Request-Id` | Yes | Syntactically valid custom name |
| `Trace_Id` | Yes | Underscore is allowed at the token level; infrastructure may have its own policies |
| `Cache.Control` | Yes | Period is syntactically allowed, though that does not mean this name is standardized |
| `Content Type` | No | Field names must not contain spaces |
| `Tên-Trường` | No | Accented characters are outside ASCII token characters for field names |
| `:method` | No in HTTP/1.1 | Names starting with `:` are invalid; this is an HTTP/2/3 pseudo-header |
| Empty name | No | A token must have at least one character |

**Syntactic validity does not mean shared semantics.** `Cache.Control` and `Cache-Control` are **two different names**. Servers must never treat an undefined field as equivalent to a standard field just because they look similar.

### 2.2. Field Names Are Case-Insensitive

Under HTTP semantics, the following spellings refer to **the exact same field name**:

```text
Content-Type
content-type
CONTENT-TYPE
```

When looking up a field, an HTTP library must match names **case-insensitively**. This rule applies to **names**; never apply it arbitrarily to **values**.

For instance, `ETag: "Catalog-V3"` and `ETag: "catalog-v3"` are entity tags with different opaque strings. If a client alters an ETag's casing, cache validation may no longer work properly.

In HTTP/2 and HTTP/3, ordinary field names encoded on the wire **must be lowercase**. This aligns with case-insensitive name comparison in HTTP semantics.

### 2.3. Field Names Must Be Flush Against the Colon in HTTP/1.1

```text
Content-Type: application/json   ← valid
Content-Type : application/json  ← invalid because of whitespace before ":"
```

Never place spaces or horizontal tabs between the field name and `:`. In HTTP/1.1, a server must reject requests containing whitespace in that position with `400 Bad Request`. Arbitrary leniency by an intermediary can cause components to parse messages differently and introduce parsing bugs.

## 3. Rules for Field Values

**Each field name has its own value grammar.** Even though all follow `:`, a value might be a number, token, media type, URI reference, entity tag, HTTP-date, or list of choices. There is no single universal data type for parsing all HTTP field values.

| Field Line | Information Type in Value | What to Watch For |
| --- | --- | --- |
| `Content-Length: 20` | Byte length integer | Strict rules apply when used for framing |
| `Content-Type: application/json` | Media type | Describes the type of the message's representation data |
| `Accept: application/json, text/plain;q=0.5` | Weighted media type list | States what the client accepts in the response |
| `Content-Type: text/plain; charset=utf-8` | Media type with parameter | `;` separates media type parameters |
| `Cache-Control: max-age=60` | Cache directives | Meaning depends on field and caching context |
| `ETag: "catalog-v3"` | Entity tag | Quotes are part of syntax; do not alter the tag string |
| `If-None-Match: "catalog-v3"` | Entity tag precondition | Used with conditional requests |
| `Location: /login` | URI reference | Depends on status: redirect target or newly created resource URI |
| `Date: Sun, 06 Nov 1994 08:49:37 GMT` | HTTP-date | Comma is part of the date format, not a field separator |

### 3.1. Optional Whitespace (OWS)

In HTTP/1.1 field-line syntax:

```abnf
field-line = field-name ":" OWS field-value OWS
OWS        = *( SP / HTAB )
```

`SP` is space, `HTAB` is horizontal tab, and `OWS` is *optional whitespace* at allowed positions. When reading a field value, the recipient strips leading and trailing OWS per syntax rules, while preserving whitespace **inside the value** according to that field's definition.

```text
Accept:   application/json   \r\n
        ^^^                ^^^
    leading OWS        trailing OWS
```

After trimming OWS, the value is `application/json`. However, do not strip spaces inside values such as `User-Agent: ExampleClient/1.0 (demo client)`: internal whitespace can be part of the value's structure.

A field can have a syntactically empty value:

```text
X-Demo: \r\n
```

`X-Demo` is still a field name; the value after OWS is empty. Whether an empty value is **semantically** valid depends on that specific field's definition. A `X-Demo: ` line differs from the **empty line consisting solely of CRLF** used to terminate the header section.

### 3.2. Commas, Semicolons, and Double Quotes Have No Universal Meaning

```http
Accept: application/json;q=1.0, text/plain;q=0.5
Content-Type: text/plain; charset=utf-8
ETag: "Item-V7"
Location: https://app.example.test/login?next=%2Fdashboard
```

- In `Accept`, commas separate choices per list grammar; the `q` parameter sets quality weight.
- In `Content-Type`, `;` separates media type parameters such as charset.
- In `ETag`, double quotes are part of the entity-tag syntax.
- In `Location`, `https:` is the URI scheme and `?` begins the query, not new HTTP field syntax.

Therefore, never write a generic helper to "split every field value on commas" or "strip all quotes from values." You must parse according to the **grammar of the specific field you are reading**.

### 3.3. Non-ASCII Content in Field Values

Field names must use ASCII tokens. For values, HTTP defines allowed bytes and syntax per field; **there is no general rule that every header value is an arbitrary UTF-8 Unicode string**. When accented or non-ASCII text needs to appear in a specific field, use an encoding/representation permitted by that field, such as URI percent-encoding where appropriate. Free-form application data generally belongs in the **body** with an explicit `Content-Type` and character encoding.

## 4. Reading an HTTP/1.1 Field Line Step by Step

Consider this response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "catalog-v3"

{"id":7,"name":"Book"}
```

`HTTP/1.1 200 OK` is the **status line**, not a field. `Content-Type`, `Cache-Control`, and `ETag` are **header field lines**. The following empty line ends the headers, followed by JSON content.

Reading steps:

1. **Read the start-line first** to learn whether it is a request or response and extract method/target or status code.
2. **Read each field line up to CRLF**; locate `:` separating name and value.
3. **Verify a valid token name**, with no whitespace before the colon; compare names case-insensitively.
4. **Trim leading/trailing OWS from the value**, then parse the value according to **that field name's syntax**.
5. **Handle repeated field names** according to field-specific combining rules; do not blindly merge all lines.
6. **Stop reading headers upon reaching the empty line**, then determine whether a body exists and where it ends using method/status/framing.

```mermaid
flowchart TD
    A["Start reading field line"] --> B{"Empty line?"}
    B -->|Yes| F["Header section complete"]
    B -->|No| C["Split name and value at ':'"]
    C --> D{"Valid token name? No whitespace before ':'?"}
    D -->|No| X["Handle invalid message"]
    D -->|Yes| E["Trim outer OWS and parse per field"]
    E --> G["Apply repeated-field rules if applicable"]
    G --> A
```

This diagram is for **comprehension**; a real HTTP parser also needs error-handling rules, size limits, framing precedence, and protocol edge cases from RFC 9110/9112.

### 4.1. A Valid Name Does Not Guarantee a Valid Value

```text
Content-Length: many
```

`Content-Length` is a valid field name, yet `many` is **not a valid length**. Message validation operates at three distinct levels:

| Validation Level | Invalid Example | Why Is It Wrong? |
| --- | --- | --- |
| **Line syntax** | `Content Type: text/plain` | Field name contains a space |
| **Value syntax** | `Content-Length: many` | Not a numeric length per `Content-Length` grammar |
| **Whole-message semantics** | HTTP/1.1 request with two `Host` fields | Invalid even though each `Host: ...` line looks syntactically fine |

Moreover, a body does not automatically become valid simply because `Content-Type: application/json` is present; the application still has to parse and validate the actual JSON after reading all bytes.

## 5. Repeated Field Names and Value-Combining Rules

Within a single message, **the same field name can appear on multiple lines**. Some fields use list syntax, some cannot be combined, and some are critical to framing. That is why headers cannot be modeled simply as a dictionary holding a single string per name without knowing each field's rules.

### 5.1. Fields with List Syntax

Example:

```http
Accept: application/json
Accept: text/plain;q=0.5
```

Because `Accept` is defined with list syntax, its values can be combined according to the rules, **preserving order**, into:

```http
Accept: application/json, text/plain;q=0.5
```

Fields such as `Cache-Control` and `Vary` also have multi-item syntax with their own rules. Do not blindly split every value on commas: commas can appear inside quoted strings or specialized field formats.

### 5.2. The `Set-Cookie` Exception

A response can contain two field lines:

```http
Set-Cookie: theme=dark; Path=/
Set-Cookie: session=abc123; HttpOnly; Secure
```

`Set-Cookie` is not an ordinary list-syntax field whose lines can be joined with commas. A cookie value or attribute can even contain dates such as `Expires=Wed, 21 Oct 2015 07:28:00 GMT`, where the comma **is part of the date value**, not a delimiter between two cookies.

`Cookie` sent by the client and `Set-Cookie` sent by the server play distinct roles. When storing and processing them, follow cookie specifications rather than a single generic header-joining helper for all field names.

### 5.3. Single-Value Fields and Message-Boundary Fields

In an HTTP/1.1 request, `Host` must follow strict rules; multiple `Host` fields make the request invalid. `Content-Length` can cause proxies and servers to disagree on **body length** if repeated inconsistently or malformed. RFC 9112 specifies how to handle each duplicate-length case; when **generating** a message, the right approach is to emit a single valid `Content-Length` rather than relying on intermediaries to fix it.

**Rule:** Only combine fields whose definitions permit list-syntax combining, preserve value order, and respect exceptions. Never collapse security-sensitive or single-valued fields into comma-separated lists purely for code convenience.

## 6. Key Fields in Requests and Responses

| Field | Usually Appears In | Key Meaning to Remember |
| --- | --- | --- |
| `Host` | HTTP/1.1 requests | Target host/authority, not the entire URL |
| `Accept` | Requests | Media types the client can accept in the response |
| `Accept-Language` | Requests | Language preference for the representation |
| `Accept-Encoding` | Requests | Content codings the client supports, such as `gzip` |
| `Content-Type` | Requests or responses | Media type of the associated representation data |
| `Content-Encoding` | Requests or responses | Content coding applied to the representation data |
| `Content-Length` | Requests or responses, conditionally | Length in **bytes** when permitted and properly applied |
| `Authorization` | Requests | Credentials per the respective authentication scheme |
| `WWW-Authenticate` | Responses | Authentication challenge, commonly in `401` |
| `Cache-Control` | Both | Caching directives depending on direction and context |
| `ETag` | Responses | Entity tag used to validate representations |
| `If-None-Match` | Requests | Entity tag precondition, commonly for cache validation |
| `Vary` | Responses | Request field names that affect representation selection |
| `Location` | Responses | URI reference depending on status: redirect or newly created resource |
| `Range` | Requests | Requests a partial range of data if the resource supports it |

### 6.1. `Accept` Differs from `Content-Type`

```http
POST /v1/items HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"A1","qty":2}
```

`Accept` states the client **wants a JSON response**; `Content-Type` states the request **is sending JSON**. These are two opposite directions of information. In this example, the request body contains 20 ASCII bytes.

Response:

```http
HTTP/1.1 201 Created
Location: /v1/items/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Here `201` is the **status**, `Location` is a **response field**, `Content-Type` describes the returned content, and the JSON is 19 ASCII bytes. If the server does not support the submitted media type, it may return `415 Unsupported Media Type`; if it cannot supply an acceptable representation per server policy, it may return `406 Not Acceptable`.

### 6.2. Fields in Cache Validation

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v3"

```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v3"
Cache-Control: max-age=120

```

The two blocks are a request and a response respectively. `If-None-Match` states a condition; `304` indicates a matching stored representation can be reused per caching rules; `ETag` and `Cache-Control` provide metadata. **`304` carries no response content**, so do not expect a JSON body after the empty line.

`Cache-Control: no-cache` in a response is not synonymous with `no-store`: `no-cache` permits storage but requires revalidation before reuse per caching rules; `no-store` directs caches not to store the message within the directive's scope.

### 6.3. Fields in Redirects

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

`302` belongs to the **status line**, not a field. `Location` provides a target for the client to possibly send the **next request**; by itself it is not a request target of the response. `Content-Length: 0` describes a 0-byte body in this example. Whether the follow-up request keeps or changes the method depends on the redirect status (e.g., `303` vs. `307`/`308`) and client policy.

## 7. Header Fields, Trailer Fields, and HTTP/2–HTTP/3

In HTTP/1.1, header fields sit before the empty line opening the body. With `Transfer-Encoding: chunked`, trailer fields (if any) sit after the zero-size chunk and before the final empty line:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
Trailer: X-Checksum\r\n
\r\n
4\r\n
Wiki\r\n
0\r\n
X-Checksum: demo\r\n
\r\n
```

`X-Checksum` is purely an illustrative field, not a standardized HTTP checksum mechanism. Trailers should not carry information needed prior to processing, routing, or authenticating a message, as not all intermediaries preserve or expose trailers to applications.

In HTTP/2 and HTTP/3, fields travel inside **header blocks** rather than `Name: value\r\n` text lines on the wire. HTTP/2 uses HPACK; HTTP/3 uses QPACK. Ordinary field names must be encoded in lowercase. Example **logical representation**, not on-wire bytes:

```text
HTTP/2 or HTTP/3 request:
:method: GET
:scheme: https
:authority: api.example.test
:path: /catalog
accept: application/json

Response:
:status: 200
content-type: application/json
```

`:method`, `:path`, and `:status` are **pseudo-headers** carrying HTTP/2/3 control data. They are not valid HTTP/1.1 field names. These versions also forbid HTTP/1.1 connection-specific hop-by-hop fields such as `Connection`, `Keep-Alive`, and `Transfer-Encoding`; `TE` has a narrow exception for the value `trailers`.

## 8. Common Field-Reading Mistakes to Avoid

| Mistake | Example | How to Handle Properly |
| --- | --- | --- |
| Case-sensitive name lookup | Missing `content-type` when searching only for `Content-Type` | Normalize **names** using case-insensitive matching |
| Changing casing inside values | Turning `"Catalog-V3"` into `"catalog-v3"` | Preserve values and apply each field's own comparison rules |
| Space before colon | `Host : api.example.test` | Never emit syntactically invalid field lines |
| Joining every field with commas | Joining two `Set-Cookie` lines | Join only when the field's grammar permits it |
| Splitting values on every comma | `Expires=Wed, 21 Oct ...` | Parse using the field's specific grammar |
| Invalid value format | `Content-Length: many` | Validate value syntax, not just field name |
| Conflicting framing fields | `Transfer-Encoding` and `Content-Length` both present | Follow RFC 9112 and handle invalid messages safely |
| Injecting lines from user input | Value containing unvalidated `\r\n` | Use standard HTTP APIs; avoid raw header string concatenation |
| Logging credentials | Printing `Authorization`, `Cookie` | Mask sensitive values when logging or sharing |
| Oversized headers | Extremely long field value | Enforce appropriate size, field-count, and memory limits |

**Never insert raw CRLF into a field value.** HTTP/1.1 terminates each field line with CRLF. Continuing a field onto the next line with leading spaces/tabs (*obs-fold*) is obsolete, and senders must not generate it. Recipients must follow RFC 9112 rules instead of guessing whether lines belong together.

This ties directly into **CRLF injection** and **HTTP request smuggling**: if a proxy and server parse fields or messages differently, bytes considered a field value by one side can be interpreted as a new field or a new request by the other.

`Content-Length` is an example of a field affecting **HTTP/1.1 message boundaries**. When applicable, the parser reads the exact declared byte count rather than reading until the next empty line. Conversely, responses to `HEAD` or status `304` **carry no content**, even when length metadata is present per protocol rules. Always read fields in the context of method, status, HTTP version, and related fields.

## 9. Quick Checklist When Reading HTTP Logs

1. **Read the start-line:** identify request method/target or response status.
2. **Read field lines:** up to the empty line; verify valid token names, `:`, and OWS around values.
3. **Compare field names case-insensitively**, without altering value casing under that rule.
4. **Parse values per definition:** media type, entity tag, cache directives, HTTP-date, URI, credentials, or byte length.
5. **Check repeated and framing-related fields:** especially `Host`, `Content-Length`, `Transfer-Encoding`, and `Set-Cookie`.
6. **Connect to the request–response pair:** `Accept` differs from `Content-Type`; `If-None-Match` pairs with `ETag`/`304`; `Location` meaning depends on status.
7. **Only determine the body after the empty line:** handle framing, content coding, and media type; never assume a valid body solely from headers.
8. **Distinguish versions and tool formatting:** DevTools may display HTTP/2/3 in text form for readability, which does not represent HTTP/1.1 lines on the wire.

Hands-on practice with `curl`:

```bash
curl --http1.1 -v -i -H "Accept: application/json" https://example.org/
```

`--http1.1` requests HTTP/1.1, `-H` adds a request field, `-v` prints the exchange, and `-i` shows response headers alongside the result. For HTTPS, the output shown has been decrypted/interpreted by the tool from TLS. Before sharing any trace, redact tokens, cookies, and sensitive data.

## 10. Knowledge Self-Check

**Question 1.** In `Content-Type: application/json`, which part is the name and which is the value?

**Answer:** `Content-Type` is the **field name**; `application/json` is the **field value**. The colon is the delimiter in HTTP/1.1.

**Question 2.** Are `content-type` and `Content-Type` two different fields?

**Answer:** No. HTTP field names are **case-insensitive**. This rule does not automatically apply to field values.

**Question 3.** Is `Content Type: application/json` a valid field name?

**Answer:** No. Field names cannot contain spaces. The standard field name is `Content-Type`.

**Question 4.** Can two `Set-Cookie` lines be combined with a comma?

**Answer:** Never combine them blindly. `Set-Cookie` has special rules and must be processed according to cookie syntax rather than generic list combining.

**Question 5.** If a request has `Accept: application/json`, is the request body guaranteed to be JSON?

**Answer:** No. `Accept` states the **desired response**; the request's `Content-Type` describes the request content type (if any).

**Question 6.** Can an ETag `"Catalog-V3"` be lowercased to `"catalog-v3"` when sending `If-None-Match`?

**Answer:** No. The opaque part of an entity tag must be preserved verbatim per comparison rules; changing its case alters the value.

**Question 7.** A `304 Not Modified` response has `ETag` and `Cache-Control` but no JSON body. Is data missing?

**Answer:** No. `304` **has no response content**. Caches use the metadata and matching stored representation per caching rules.

**Question 8.** Is `:method` a valid custom field in HTTP/1.1?

**Answer:** No. It is an HTTP/2/3 **pseudo-header**. A colon is not part of HTTP/1.1 field-name token syntax.

## Key Takeaways

An HTTP field consists of a **name** and a **value**. **Field names** must have valid token syntax and are compared **case-insensitively**; **field values** must be interpreted per **that name's specific definition**. In HTTP/1.1, `:` separates name and value, `CRLF` ends each field line, and an empty line ends the header section. When reading, watch out for OWS, lists, repeated fields, the `Set-Cookie` exception, and framing-related fields like `Content-Length`. Mastering these rules lets you read caching, redirects, content negotiation, and transport errors accurately.

### Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, field names/values, combining fields, headers/trailers, and specific field definitions.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field-line, CRLF, OWS, whitespace syntax, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): header blocks, pseudo-headers, and lowercase field-name rules.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP fields representation in HTTP/3 over QUIC.
