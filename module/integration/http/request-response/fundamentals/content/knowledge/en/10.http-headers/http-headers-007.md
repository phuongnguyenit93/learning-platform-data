# Accept and Fields Expressing Reception Capabilities

During an HTTP request–response exchange, the client often **does not want to receive every format or every encoding** that the server can produce. An API consumer may want JSON, a browser may prefer HTML, a client may be able to decompress gzip but not support another content coding, or a user may prefer Vietnamese content. **Content negotiation** allows the recipient to express those capabilities and preferences using HTTP fields, most notably `Accept`, `Accept-Encoding`, and `Accept-Language`.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, serving the goal of understanding URLs, methods, status codes, headers, bodies, protocol versions, connections, and scenarios involving caching, redirects, negotiation, and transport errors. The central question is: **what does the client say it can accept, what does the server actually send, and how do both sides avoid misunderstandings?**

After this lesson, you will be able to:

- Distinguish **response reception capabilities/preferences** from **metadata of the content actually sent**.
- Read media ranges, wildcards, parameters, and `q` weights in `Accept`.
- Analyze `Accept-Encoding`, including `identity`, `*`, and cases where the header is absent.
- Understand `Accept-Language`, language ranges, and the limitations of language selection.
- Recognize `Accept-Charset` and why clients should not send detailed charset lists out of legacy habit.
- Distinguish other fields with “Accept” in their names from content negotiation, such as `Accept-Ranges` and `TE`.
- Connect negotiation to `Content-Type`, `Content-Encoding`, `Content-Language`, `Vary`, `406`, `415`, caching, and proxies.

## 1. Mental Map: Client Proposal and Server Selection

Example request:

~~~http
GET /guides/42 HTTP/1.1
Host: docs.example
Accept: text/html, application/json;q=0.7
Accept-Encoding: br, gzip;q=0.8
Accept-Language: vi, en;q=0.5

~~~

The client is saying:

1. “I prefer **HTML**, yet I also accept **JSON** with lower priority.”
2. “I can accept content encoded with **Brotli** or **gzip** with the respective weights.”
3. “I prefer the **Vietnamese** version, and can accept **English** with lower priority.”

The server might select a response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: br
Content-Language: vi
Vary: Accept, Accept-Encoding, Accept-Language
Cache-Control: public, max-age=120
~~~

This is the **status and header section** of the response, omitting the Brotli body and data boundary mechanism. `Content-Type`, `Content-Encoding`, and `Content-Language` describe the **representation the server selected**; `Accept*` describes the **capabilities or preferences declared by the client**. `Vary` informs caches which request fields influenced response selection.

| Client Proposes via Request Field | Server Describes Outcome via Response Field | Meaning |
|---|---|---|
| `Accept` | `Content-Type` | Desired media types ↔ media type sent |
| `Accept-Encoding` | `Content-Encoding` | Accepted content codings ↔ coding applied |
| `Accept-Language` | `Content-Language` | Preferred language ranges ↔ language of representation |
| `Accept-Charset` (rarely used) | Charset per media type/`Content-Type` definition | Charsets client can handle ↔ character encoding rules of content |

These pairs are **not a mandatory 1-to-1 mapping**. A server may not support every choice; it may select a lower-priority option or act according to application policy and HTTP semantics. `Accept-Language` does not cause a server lacking a Vietnamese version to automatically generate a translation.

## 2. `Accept`: Which Media Types Can the Client Receive?

`Accept` is a request field indicating **the media types of the response that the client accepts or prefers**, typically used in **proactive content negotiation**: the server selects a representation upfront based on information from the request.

Examples:

~~~http
Accept: application/json
Accept: text/html, application/json;q=0.6
Accept: image/avif, image/webp, image/*;q=0.8, */*;q=0.5
~~~

These lines illustrate **three independent value cases**, not a recommendation for a client to send all three lines simultaneously. When a real request contains multiple `Accept` lines, the field permits lists and must be combined/processed per its definition while preserving value order.

### 2.1. Media Ranges and Wildcards

| Value in `Accept` | Meaning |
|---|---|
| `application/json` | Accepts the JSON media type |
| `text/html` | Accepts HTML |
| `text/*` | Accepts any subtype of type `text` per media-range rules |
| `image/*` | Accepts media types in the `image` group |
| `*/*` | Accepts any media type, except those adjusted by more specific conditions/preferences |
| `application/problem+json` | Accepts the Problem Details JSON media type; does not imply all JSON schemas |

**Wildcard is a media-range syntax**, not an asterisk placed arbitrarily mid-name. For instance, `application/*` is a valid wildcard media range, whereas a fabricated string like `application/j*son` is not valid `Accept` wildcard syntax.

If `Accept` **is absent**, HTTP semantics assume the client accepts any media type. However, a specific library or application might still only know how to parse a few formats — so clients should declare explicitly when a specific response contract is required. If `Accept` is present yet no matching representation exists, the server has standard options, including returning `406 Not Acceptable`.

### 2.2. `q`: Quality Weight, Not Probability

~~~http
Accept: application/json;q=1.0, text/html;q=0.5, application/xml;q=0
~~~

`q` (*quality value*) ranges from **0 to 1**, with at most **three decimal places** per HTTP syntax. When `q` is omitted, the default weight is **1**. In the example:

- `application/json;q=1.0`: JSON is accepted at the highest quality level.
- `text/html;q=0.5`: HTML is accepted with lower priority.
- `application/xml;q=0`: XML is marked unacceptable within `Accept` rules.

Do not interpret `q=0.5` as “50% of requests will receive HTML”. It expresses **relative preference**, not a random draw probability. Nor does `q=1` force the server to possess that representation.

Common valid syntax: `q=0`, `q=0.2`, `q=0.875`, `q=1`, `q=1.000`. Values such as `q=1.2` or `q=0.1234` are invalid per standard limits. Rounding or rejecting is the parser's responsibility per grammar compliance; applications should not silently ignore syntax errors.

### 2.3. Media Range Specificity and Precedence

Consider:

~~~http
Accept: text/*;q=0.3, text/html;q=0.7, text/html;level=1, */*;q=0.5
~~~

More specific media ranges can determine the effective weight of a representation:

| Candidate Representation | Most Specific Matching Media Range in Example | Illustrative Weight |
|---|---|---|
| `text/html;level=1` | `text/html;level=1` | 1 (default) |
| `text/html` | `text/html;q=0.7` | 0.7 |
| `text/plain` | `text/*;q=0.3` | 0.3 |
| `image/jpeg` | `*/*;q=0.5` | 0.5 |

The table demonstrates **assigning quality by most specific matching media range** following the HTTP Semantics example; it is not the sole algorithm determining the response. Servers may consider content generation capabilities, application policies, resource priorities, and other factors. Media range specificity, weights, and parameters all matter: **do not select simply by finding the largest q anywhere in the string**.

### 2.4. Media Type Parameters Are Not Always `q`

~~~http
Accept: text/html;level=1;q=0.8, application/json
~~~

Here `level=1` is a **media type parameter** (in that media type/definition context), while `q=0.8` expresses that option's weight. Parsers must understand semicolons, quotes, and parameter syntax to split components accurately; you cannot apply naive `split(";")` rules to every value.

Writing media type `APPLICATION/JSON` versus `application/json` does not alter media type identity; media type names are case-insensitive. However, parameter values may have their own semantics and must not be lowercased unconditionally.

### 2.5. `Accept` Does Not Describe the Request Body

This is one of the most important mistakes to avoid:

~~~http
POST /convert HTTP/1.1
Host: api.example
Content-Type: text/csv; charset=utf-8
Accept: application/json
Content-Length: 7

id,name
~~~

The example assumes the body is exactly **7 ASCII bytes** `id,name`, excluding any trailing newline; if the real body has CRLF or LF, those bytes must be counted as well.

- `Content-Type: text/csv`: client **is sending CSV**.
- `Accept: application/json`: client **wants to receive a JSON response**.

Two different media types are completely valid. If the server rejects CSV in the request, that is a **request content type** issue (potentially returning `415`), not an issue of the client wanting JSON (`406` relates to response selection).

## 3. `Accept-Encoding`: Which Content Codings Can the Client Decode?

`Accept-Encoding` is a request field indicating which **content codings** the client accepts when receiving a response:

~~~http
Accept-Encoding: gzip, br;q=0.8
~~~

Typical content codings:

| Coding | Meaning | Relationship to Response |
|---|---|---|
| `gzip` | gzip format | Server may send `Content-Encoding: gzip` |
| `br` | Brotli | Server may send `Content-Encoding: br` |
| `deflate` | HTTP DEFLATE content coding | Not identical to gzip |
| `zstd` | Zstandard | Server uses only when capabilities/conditions match |
| `identity` | No content coding applied | Response usually **omits** `Content-Encoding` |
| `*` | Content codings not explicitly listed | Wildcard weight per field rules |

Coding names are recognized under case-insensitive token rules; however, actual gzip/Brotli data consists of binary bytes whose casing must never be modified.

### 3.1. Absent, Present-but-Empty, and Listed

These three cases must be distinguished:

| Case | Basic Meaning |
|---|---|
| `Accept-Encoding` omitted | Under HTTP, **any content coding is considered acceptable** at the negotiation level; servers still consider practical compatibility |
| `Accept-Encoding:` with empty value | Client wants no content coding; an unencoded representation is the matching option |
| `Accept-Encoding: gzip, br` | Client lists gzip and Brotli; `identity` may still be accepted under default rules |

An **absent header** does not mean “the server must compress” or “the client definitely has codecs for every format”: it is simply the protocol rule for handling an absence of constraints. When a real client only supports gzip, it should declare its capabilities explicitly.

### 3.2. `identity` and Ways to Refuse Compression

Under `Accept-Encoding` rules, representations **without content coding applied** are accepted by default unless explicitly excluded:

~~~http
Accept-Encoding: gzip
~~~

In the example, the client can receive gzip; that **does not mean** the response must be gzipped. A response without `Content-Encoding` can still satisfy the request via `identity`.

By contrast:

~~~http
Accept-Encoding: gzip;q=0, identity;q=0, *;q=0
~~~

The client marks gzip, unencoded form, and other codings as unacceptable, making it very hard for the server to pick a suitable representation (under normal circumstances, `406` may result).

Another example:

~~~http
Accept-Encoding: gzip;q=1, identity;q=0, *;q=0
~~~

The client accepts only gzip under the declared constraints. Do not infer “omitting `identity` forbids identity” when no `q=0` constraint excludes it.

### 3.3. `Accept-Encoding` Differs from `Content-Encoding`

~~~http
GET /data HTTP/1.1
Host: api.example
Accept-Encoding: gzip, br

~~~

The server selects:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

`Accept-Encoding` is **client capability**, while `Content-Encoding` is the **coding applied to the response representation**. If the server chooses gzip, actual body bytes must be valid gzip data. The client decompresses gzip before parsing JSON.

Additionally, `Content-Encoding` **can also appear in requests** when the client sends an encoded body. `Accept-Encoding: gzip` does not prove the server also accepts a **gzip request body**. The server may reject an unsupported request content coding with `415 Unsupported Media Type`.

### 3.4. Multiple Codings in Content-Encoding

If a response actually carries:

~~~http
Content-Type: application/json
Content-Encoding: gzip, br
~~~

then content codings were **applied in order** gzip then br; the recipient must decode **br first, gzip second**. A list in `Accept-Encoding` does not mean the server must apply every accepted coding; it merely supplies **acceptable options** for negotiation.

### 3.5. Compression Does Not Make `Content-Length` Equal Uncompressed Bytes

If the original JSON is 1,000 bytes, gzip produces 370 bytes (hypothetical), and the HTTP/1.1 response has a valid `Content-Length` for the sent content, the value must match the **370 bytes** actually transmitted as content, not 1,000.

`Content-Length` counts content bytes in message framing. It does not directly answer which codecs the client supports; nor does it contain encoding or language names.

## 4. `Accept-Language`: Which Languages Does the Client Prefer?

`Accept-Language` indicates the **language ranges** the client prefers when receiving a representation:

~~~http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.7
~~~

In this example, the client prefers Vietnamese tagged `vi-VN`, then Vietnamese variants matching `vi`, and finally English. Tags follow BCP 47 **language tag** rules and HTTP language-range matching.

| Language Range | Basic Reading |
|---|---|
| `vi` | Vietnamese |
| `vi-VN` | Vietnamese with Vietnam region tag |
| `en` | English |
| `en-GB` | English with United Kingdom region |
| `fr-CA` | French with Canada region |
| `*` | Languages not specifically named, per matching algorithm |

`q` carries the same weight semantics as in `Accept`, yet list elements are **language ranges**, not media ranges.

### 4.1. Do Not Equate Language with Nationality or Location

`Accept-Language: vi` does not prove the caller is a Vietnamese citizen, physically in Vietnam, or permanently wants a Vietnamese UI. This value can come from browser settings, OS settings, app configuration, user preferences, or crafted requests.

Servers should factor in account settings, explicit user language choices, and available translations. Never use `Accept-Language` for authentication/authorization or as proof an entity belongs to a particular country.

### 4.2. Language Range Differs from Content-Language

Request:

~~~http
GET /help HTTP/1.1
Host: docs.example
Accept-Language: vi, en;q=0.5

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
~~~

`Accept-Language` expresses **client preference**, whereas `Content-Language` describes the **language of the representation chosen by the server**. A server returning English content despite a client preferring Vietnamese can be valid when no Vietnamese version exists or another selection policy applies; it does not automatically indicate a protocol/transport error.

### 4.3. Language Matching Is Not Simple String Comparison

A server may support `vi`, `vi-VN`, `en`, and `en-US`, while a client sends `vi-VN`. Whether the server picks the exact tag or falls back to `vi` depends on the **language matching** algorithm and actual representation inventory, not merely `String.equals()`.

BCP 47 defines tag syntax; RFC 4647 defines matching schemes such as **Basic Filtering** or **Lookup**. These algorithms are not identical; do not treat `vi-VN` as a completely separate “new language” unrelated to Vietnamese, nor blindly strip all subtags for naive comparison.

### 4.4. Privacy

Highly detailed lists of language ranges and weights can contribute to browser **fingerprinting** when combined with other signals. Browsers may shorten or omit detailed lists; users may also prefer not to leak preferred languages on every request.

Therefore, avoid forcing clients to send unnecessary personal details. If a server offers language selection in user accounts or URLs, design that mechanism transparently while considering cache keys and data protection policies.

## 5. `Accept-Charset`: Charset Capabilities and Why It Is Rarely Used Today

`Accept-Charset` was historically used to state **character encodings** the client accepts:

~~~http
Accept-Charset: utf-8
~~~

It differs from:

- `Accept`: media types such as `text/html`, `application/json`.
- `Accept-Encoding`: content codings such as gzip/Brotli.
- `Accept-Language`: natural languages such as Vietnamese or English.
- The `charset` parameter of `Content-Type`: describes the character encoding of the selected content when the media type defines that parameter.

However, in modern HTTP, `Accept-Charset` is **not a field web clients should add routinely**. RFC 9110 recommends that user agents **SHOULD NOT send `Accept-Charset`** because detailed supported-charset lists aid client fingerprinting, and most modern web exchanges use UTF-8.

If `Accept-Charset` is absent, do not assume the client “does not accept UTF-8”. For interchanged JSON, RFC 8259 mandates UTF-8; `application/json` defines no charset parameter that alters JSON encoding rules. Follow each media type's specification instead of generating charset lists for every request.

### 5.1. Charset and Language Are Not on the Same Layer

A response containing:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

`utf-8` is the rule mapping bytes to characters, whereas `vi` is the representation's language. Though both appear with written text, they address **two independent problems**. There is no “translate to Vietnamese” mechanism merely by changing `charset`.

## 6. Other Fields Easily Confused with Accept

Not every header containing `Accept` or `Allow` is a media-type negotiation request field.

| Field | Usually Sent By | What It Says | How It Differs from `Accept` |
|---|---|---|---|
| `Accept` | Client request | Accepted response media types | Core field for media types |
| `Accept-Encoding` | Client request | Accepted response content codings | Concerns compression/coding, not media type |
| `Accept-Language` | Client request | Preferred language ranges | Concerns natural language, not byte encoding |
| `Accept-Charset` | Client request (rarely used) | Accepted character encodings | Should not be sent routinely by modern user agents |
| `TE` | Client request in connection context | Accepted transfer codings/trailers per protocol rules | **Not** representation content coding |
| `Accept-Ranges` | Server response | Types of range requests the server supports, e.g., `bytes` | Signal of **server capability** for range requests |
| `Allow` | Server response | HTTP methods supported by the resource in context | Unrelated to media type lists |
| `Accept-Patch` | Server response when supported | Media types of patch documents the resource can process | Capability to accept **PATCH requests**, not preferred response type |
| `Access-Control-Allow-Headers` | Server response in CORS context | Request headers permitted in CORS per rules | CORS policy mechanism, not content negotiation |

### 6.1. `TE` Is Not `Accept-Encoding`

~~~http
TE: trailers
Accept-Encoding: gzip
~~~

`TE: trailers` states the client accepts trailers under `TE` semantics; `Accept-Encoding: gzip` states the client can receive gzip-encoded content. They **do not substitute for each other**.

In HTTP/1.1, `TE` is connection-scoped and must be handled alongside `Connection` per protocol requirements. HTTP/2 and HTTP/3 forbid HTTP/1.1 connection-specific fields; a narrow exception for `TE` allows requests carrying only the value `trailers`. Do not copy `TE` arbitrarily across version-translating proxies.

### 6.2. `Accept-Ranges` and `Range`

Response:

~~~http
HTTP/1.1 200 OK
Accept-Ranges: bytes
Content-Type: application/pdf
~~~

`Accept-Ranges: bytes` hints that the server supports byte-unit range requests. A client can subsequently send:

~~~http
GET /book.pdf HTTP/1.1
Host: files.example
Range: bytes=0-99

~~~

If the server accepts and returns the requested portion, the response can be `206 Partial Content` with `Content-Range`. **`Accept-Ranges` is a capability supported by the server**, not a declaration that the client accepts `application/pdf`. A client may still send `Range` even without seeing `Accept-Ranges`, and the server handles it according to range-request rules.

### 6.3. `Accept-Patch` Describes PATCH Input

For a resource supporting `PATCH`, the server can advertise:

~~~http
Accept-Patch: application/json-patch+json, application/merge-patch+json
~~~

This describes **patch document types the server accepts** when clients use PATCH, not language or response media type. It complements `Allow` and the API contract; do not treat it like `Accept` in requests.

## 7. Status Codes 406 and 415: Can't Find Response vs. Can't Read Request?

Both statuses involve data-format negotiation, yet on opposite sides.

### 7.1. `406 Not Acceptable`: Response Selection Issue

Client requests:

~~~http
GET /reports/7 HTTP/1.1
Host: api.example
Accept: application/xml

~~~

If the server only has JSON, does not supply XML, and chooses to honor the `Accept` constraint, it may return:

~~~http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
~~~

This is an illustrative status/headers snippet without body. `406` means the server **has no selected representation meeting negotiation conditions** under its decision. HTTP also allows origins in certain contexts **not to return 406**, responding instead without strictly adhering to negotiation; do not assume “mismatch → always 406” as an absolute rigid rule.

For APIs, document the contract clearly so clients know supported media types rather than probing blindly.

### 7.2. `415 Unsupported Media Type`: Request Content Issue

Client sends a body format the server does not support:

~~~http
POST /reports HTTP/1.1
Host: api.example
Content-Type: application/x-private-binary
Content-Length: 3

abc
~~~

The server may reject with:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Length: 0

~~~

`415` concerns **request content** (unsupported media type or content coding). It differs from `406`, which occurs when no **response representation** matches the client's preferences/capabilities. `415` also does not automatically prove the body has syntax errors: the media type may be well-formed yet unsupported by the server.

### 7.3. When Status Does Not Match Expectations

| Symptom | First Check |
|---|---|
| `406` on GET | Request `Accept`/`Accept-Encoding`/`Accept-Language` and variants actually available on server |
| `415` on POST/PATCH | Request `Content-Type` and `Content-Encoding`, endpoint parser/coding capabilities |
| `400` on JSON request | Is the body syntactically/schema-valid JSON? Media type may be supported while payload is invalid |
| `200` with unexpected Content-Type | Did server pick another option per negotiation? Is it ignoring `Accept`? Should client check contract? |
| `200` with `Content-Encoding: gzip` yet corrupted body | Were all bytes received, decoded properly, or did an intermediary alter body/headers? |
| `304` when sending `If-None-Match` | Response carries no content; cache/validator is being confirmed |

**Content negotiation is not authorization.** `Accept: application/json` grants no permission to read an API; the server still enforces `Authorization`, cookies, and separate access policies.

## 8. `Vary`: How Caches Keep Variants Straight

Suppose the same URL `/manual` has:

- Gzip-compressed Vietnamese HTML.
- Uncompressed Vietnamese HTML.
- Gzip-compressed English HTML.
- Uncompressed English HTML.

Client A:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Client B:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: en
Accept-Encoding: identity

~~~

If the server actually chose the variant based on those two request fields, the response should indicate:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=300
~~~

These are illustrative headers. Caches read `Vary` to inspect relevant **request field values** before reusing a stored response. A cache must not take the gzip Vietnamese copy and serve it unchanged to client B, who rejects gzip or wants English.

### 8.1. Distinguishing `Vary` and `Content-Language`

`Content-Language: vi` describes the **representation that was sent**; `Vary: Accept-Language` states that **this request field affected representation selection**. They are not equivalent.

If an origin always serves a Vietnamese copy regardless of `Accept-Language`, merely having `Content-Language: vi` does **not force** it to emit `Vary: Accept-Language`. Conversely, if media type changes based on `Accept`, include `Accept` in `Vary` when needed so caches select properly.

### 8.2. Quality Weights and Cache Efficiency

Two requests:

~~~http
Accept-Language: vi, en;q=0.8
Accept-Language: vi, en;q=0.7
~~~

have different request header values, even though the server might return the same Vietnamese copy. A cache must follow `Vary` matching rules and permitted normalization mechanisms; it must not blindly lowercase every list or strip `q` to boost hit rate without accounting for field semantics.

When a website includes excessive detail in `Accept*` headers, cache reuse can also drop due to variant explosion. Negotiation design should balance compatibility, cache efficiency, and privacy.

### 8.3. Entity Tags of Encoded Variants

`Content-Encoding: gzip` makes **representation data** bytes differ from the uncompressed version. When using strong `ETag`s, the origin must ensure two representations with different bytes do not share the same strong validator. Distinct strong ETags can be used per compressed form, or weak validators when appropriate to their definition.

Clients can send `If-None-Match` to revalidate stored copies; if the condition holds for `GET`, the server may return `304 Not Modified` **with no response body**. Read cache metadata and validators alongside request `Accept*` to avoid serving the wrong variant.

## 9. Server-Side Negotiation Workflow: Beyond String Matching

When an application has multiple representations, a sound workflow is:

1. **Identify resource and access rights** from method, URL, authentication, and business rules. Do not confuse `Accept` with permission to access the resource.
2. **Enumerate actual available variants**, e.g., JSON/HTML, Vietnamese/English, compressed/uncompressed.
3. **Parse request `Accept*` grammatically**: media ranges, language ranges, content codings, `q`, wildcards, default values.
4. **Exclude or deprioritize unacceptable options** per field; preserve special semantics of `identity` and absent headers.
5. **Select a representation** subject to protocol constraints, business policy, response generation cost, and server capabilities.
6. **Generate actual content** and accurate metadata: `Content-Type`, `Content-Language`, and `Content-Encoding` if applicable.
7. **Set `Vary` when appropriate** so caches know which request fields influenced selection; add cache policy/validators as appropriate.
8. **Frame the body according to the HTTP version**, verify content length after coding, and avoid invalidly combining `Content-Length` with HTTP/1.1 framing.

### 9.1. Conceptual Algorithm Example

~~~text
Input:
  availableVariants = [
    { mediaType: "application/json", language: "vi", encoding: "identity" },
    { mediaType: "text/html", language: "vi", encoding: "gzip" },
    { mediaType: "text/html", language: "en", encoding: "gzip" }
  ]
  Accept: text/html, application/json;q=0.5
  Accept-Language: vi, en;q=0.5
  Accept-Encoding: gzip, identity;q=0.6

Evaluate:
  - Parse each field; determine applicable quality for each variant.
  - Exclude variants with quality = 0 under the corresponding constraint.
  - Compare remaining variants using selection policy.
  - Choose Vietnamese HTML + gzip if policy aligns with the example.

Output fields (illustrative):
  Content-Type: text/html; charset=utf-8
  Content-Language: vi
  Content-Encoding: gzip
  Vary: Accept, Accept-Language, Accept-Encoding
~~~

This is **not** a mandatory scoring algorithm in HTTP. The standard specifies syntax and semantics, leaving servers room to choose an option within those bounds. Therefore, do not write a function that simply multiplies `q` values across fields and treat it as the universal negotiation algorithm for every system.

## 10. Java: Building Requests That Explicitly State Reception Capabilities

The Java 11+ example uses `HttpRequest` to construct a request with `Accept*` headers and `HttpHeaders` to simulate a response. **No network call is made**; the goal is to separate client requests from server-described outcomes.

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class AcceptNegotiationDemo {
    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example/guides/42"))
            .header("Accept", "text/html, application/json;q=0.7")
            .header("Accept-Encoding", "gzip, br;q=0.8")
            .header("Accept-Language", "vi, en;q=0.5")
            .GET()
            .build();

        // Request headers: client-declared capabilities/preferences.
        System.out.println(request.headers()
            .firstValue("accept").orElse("(not set)"));
        System.out.println(request.headers()
            .firstValue("ACCEPT-ENCODING").orElse("(not set)"));
        System.out.println(request.headers()
            .firstValue("Accept-Language").orElse("(not set)"));

        // Simulated response headers: representation chosen by server.
        HttpHeaders response = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("text/html; charset=utf-8"),
                "Content-Encoding", List.of("gzip"),
                "Content-Language", List.of("vi"),
                "Vary", List.of("Accept, Accept-Encoding, Accept-Language")
            ),
            (name, value) -> true
        );

        String type = response.firstValue("content-type").orElseThrow();
        String coding = response.firstValue("CONTENT-ENCODING").orElse("");
        String language = response.firstValue("content-language").orElse("");
        String vary = response.firstValue("vary").orElse("");

        System.out.println("Media type: " + type);
        System.out.println("Coding: " + coding);
        System.out.println("Language: " + language);
        System.out.println("Vary: " + vary);
    }
}
~~~

Key takeaways:

- `HttpHeaders` field-name lookup is case-insensitive.
- `Accept: text/html, application/json;q=0.7` does **not** describe a request body; this `GET` request sends no content.
- Selecting HTML/gzip/Vietnamese in the response is **hypothetical for illustration**, not the result of actual server negotiation.
- When calling `HttpClient.send` in production, verify whether the library auto-decompresses responses, inspect status and content bytes; do not decompress twice or trust `Content-Type` while ignoring actual bytes.
- The code includes no general `Accept` parser. When selecting variants server-side, use an RFC-compliant parser (supporting quotes, lists, weights, wildcards) rather than splitting manually on commas.

### 10.1. Why Not Use `String.split(",")` to Parse Every Accept Header?

In HTTP, a comma can be a list delimiter, yet can also appear **inside a quoted parameter**. In other fields, commas belong to HTTP-date syntax or opaque data. Splitting any field value on commas and trimming is an error-prone parser approach.

Similarly, media type or content coding names have their own case-insensitivity rules; do not lowercase **the entire value**, as parameters and opaque data in some contexts can be case-sensitive.

## 11. Real-World Bugs When Client and Server Disagree on Reception Capabilities

| Symptom | Likely Cause | Diagnosis and Fix |
|---|---|---|
| JSON client receives HTML and fails to parse | Server ignores or lacks support for `Accept: application/json`; response is an HTML error page | Read status, `Content-Type`, and body; check endpoint contract |
| `406 Not Acceptable` when requesting XML | Server lacks XML variant or policy rejects selection | Inspect `Accept`, available representations, and negotiation |
| `415 Unsupported Media Type` on POST | Request `Content-Type`/`Content-Encoding` unsupported by server | Change request content format or update server |
| Body bytes look like garbage instead of JSON | Response has `Content-Encoding: gzip` yet client has not decompressed | Distinguish content coding from media type; decode properly |
| Browser reports `ERR_CONTENT_DECODING_FAILED` | Proxy stripped/altered `Content-Encoding` or compressed bytes are invalid | Compare headers/body at each hop; avoid double-compression/decompression |
| Sent `Accept-Encoding: gzip` yet response is uncompressed | `identity` remains acceptable; server chose not to compress | Do not assume gzip is mandatory; read response metadata |
| English version appears despite client preferring `vi` | Server lacks translation, matching differs, or another policy applies | Check `Accept-Language`, `Content-Language`, and variant inventory |
| Cache returns gzip HTML to client not supporting gzip | `Vary: Accept-Encoding` missing or cache misbehaving | Inspect cache key and request fields used to choose variants |
| Cache returns wrong language | `Vary: Accept-Language` missing or proxy normalized incorrectly | Identify language selection mechanism and configure `Vary` |
| Client is fingerprinted too granularly | Sends `Accept-Charset` and overly detailed language ranges | Drop unnecessary headers; declare only needed capabilities |
| Representation chosen solely from `User-Agent` | Self-declared string does not accurately reflect codecs/media types | Prefer `Accept*` or explicit capability negotiation |

Debugging workflow:

1. **Identify URL, method, and status** before concluding whether a body exists (`HEAD`, `204`, `304` have special rules).
2. **Capture request `Accept*`** intact, while avoiding logging credentials (`Authorization`, `Cookie`).
3. **Inspect response `Content-*`**, `Vary`, and cache metadata; note which CDN/proxy handled the response.
4. **Inspect content bytes per HTTP version**, decode `Content-Encoding`, then parse per `Content-Type`.
5. **Evaluate language selection**, matching algorithm, and fallback policy rather than simply comparing two tag strings.
6. **Retry with a minimal request** (`Accept: application/json` and one supported codec), then add conditions incrementally to isolate the failure.

## 12. Misconceptions to Eliminate

| Misconception | Correct Understanding |
|---|---|
| “`Accept` is the data type I am sending to the server” | `Accept` states the response the client wants; `Content-Type` describes content being sent |
| “Client sending `Accept-Encoding: gzip` forces server to gzip” | `identity` may still be valid; the server chooses a suitable coding |
| “Omitting `Accept-Encoding` means accept only identity” | Under HTTP rules, an absent header means something different from an empty header |
| “`q=0.5` means server returns this type 50% of the time” | It is a preference weight, not a probability |
| “Every `Accept` item gets its effective weight from the nearest q in the string” | Must inspect the **most specific matching media range**, parameters, and grammar |
| “`Accept-Language: vi` proves the user is in Vietnam” | It is a self-declared preference, not verified nationality/location |
| “`Accept-Charset` is always needed for UTF-8” | RFC 9110 advises user agents against sending it routinely for privacy |
| “`TE: trailers` equals `Accept-Encoding: gzip`” | `TE` concerns transfer/trailers; `Accept-Encoding` concerns content coding |
| “`Accept-Ranges` means client requests JSON/HTML” | It is the server advertising support for range requests |
| “`Content-Language` automatically builds cache keys on `Accept-Language`” | Must consider `Vary` and request fields influencing selection |
| “`406` and `415` both mean the response body has a bad format” | `406`: no suitable response selectable; `415`: request content unsupported |

## 13. Practice Exercises with Solutions

### Exercise A — `Accept` vs. `Content-Type`

~~~http
POST /imports HTTP/1.1
Host: api.example
Content-Type: text/csv
Accept: application/json
Content-Length: 3

a,b
~~~

**Question:** Which type is the client sending, and which type does it want to receive?

**Solution:** The client is sending **CSV** (3 ASCII bytes `a,b`, excluding newline) and wants the server to return **JSON**. The two fields act in opposite semantic directions; there is no conflict.

### Exercise B — q and Wildcards

~~~http
Accept: application/json;q=0.9, text/*;q=0.5, text/html;q=0
~~~

**Question:** Is HTML accepted via `text/*;q=0.5`?

**Solution:** **No** in this example: `text/html;q=0` is more specific than `text/*` and has quality 0, so HTML is excluded. `text/plain` may be accepted at 0.5; JSON at 0.9. Do not let a wildcard's higher weight override an explicitly excluded specific type.

### Exercise C — Is Gzip Mandatory?

~~~http
Accept-Encoding: gzip
~~~

**Question:** Can a response without `Content-Encoding` still match?

**Solution:** Yes. Under `identity` rules, unencoded content remains acceptable unless explicitly excluded. The header only says the client can accept gzip, not that the server must compress.

### Exercise D — Absent Accept-Encoding

The client omits `Accept-Encoding` and the server returns `Content-Encoding: br`.

**Question:** Can we conclude the server violated HTTP simply because the request omitted the header?

**Solution:** No. HTTP semantics when `Accept-Encoding` is absent do not forbid any content coding. Still, practical client decoding capabilities and compatibility must be considered. Clients can send explicit constraints if they only support specific codecs.

### Exercise E — Wrong Language Returned or Transport Error?

Request:

~~~http
Accept-Language: vi, en;q=0.5
~~~

Response:

~~~http
Content-Language: en
Content-Type: text/html; charset=utf-8
~~~

**Question:** Can we conclude a network or HTTP framing error?

**Solution:** No. This is a **representation language selection** outcome; the server may lack a Vietnamese copy or follow a different policy. Inspect negotiation rules and content inventory rather than equating it with a byte-transport failure.

### Exercise F — Caching and Vary

A server picks Vietnamese or English HTML depending on `Accept-Language`, yet returns only:

~~~http
Content-Type: text/html
Content-Language: vi
Cache-Control: public, max-age=300
~~~

**Question:** What critical information is missing for shared caches?

**Solution:** `Vary: Accept-Language` should be included if response selection actually depended on that request field; otherwise a cache could reuse the Vietnamese copy for an English request.

### Exercise G — `406` vs. `415`

**Scenario 1:** A GET client sends `Accept: application/xml`; the server has no XML representation.

**Scenario 2:** A POST client sends `Content-Type: application/x-custom`; the server does not know how to handle this body type.

**Solution:** Scenario 1 can produce **406 Not Acceptable** due to **response** negotiation. Scenario 2 can produce **415 Unsupported Media Type** due to **request content**.

### Exercise H — All Three Accept* Fields Together

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept: text/html
Accept-Encoding: gzip, br
Accept-Language: vi

~~~

The server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
~~~

**Question:** Does the response match? Must `Accept` necessarily be added to `Vary`?

**Solution:** The fields show the server chose HTML, gzip, and Vietnamese, matching the sent preferences. Add `Accept` to `Vary` **if media-type selection actually depended on `Accept`** and the response may be reused from cache; do not mechanically list every field merely because it appeared in the request.

### Exercise I — TE vs. Accept-Encoding

~~~http
TE: trailers
Accept-Encoding: gzip
~~~

**Question:** Which field states the client can decompress gzip?

**Solution:** `Accept-Encoding`. `TE: trailers` concerns trailers/transfer per protocol rules, not gzip content coding. When using HTTP/2/3, obey the restriction that `TE` may only carry `trailers` in requests.

### Exercise J — Compressed Request, Uncompressed Response

~~~http
POST /events HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Encoding: gzip
Accept-Encoding: identity
~~~

**Question:** Is there a contradiction?

**Solution:** No. The client sends **gzipped request content**, while declaring it wants an **unencoded response**. The server must still support reading gzip requests to process it; the client not wanting a compressed response is an independent matter. These are only illustrative headers, omitting the POST body/framing.

## 14. Takeaways and Reference Materials

Read the field set across both sides:

~~~text
CLIENT REQUEST                            SERVER RESPONSE
Accept                  ---------------> Content-Type
Accept-Encoding         ---------------> Content-Encoding (if applied)
Accept-Language         ---------------> Content-Language (if announced)
                                      +-> Vary (when selection depends on request fields)
                                      +-> Cache-Control / ETag (when applicable)
~~~

The arrows depict **negotiation relationships**, not a guarantee that every request field forces a corresponding response field. A server may have multiple variants, one variant, or no matching variant; HTTP rules and application policies decide how to respond.

Short debugging workflow:

1. Read **method, URL, and status** and determine data direction.
2. Read `Accept`, `Accept-Encoding`, and `Accept-Language` along with `q`, wildcards, and defaults.
3. Read `Content-Type`, `Content-Encoding`, and `Content-Language` of the actual received response.
4. Inspect body bytes, decompression order, and media type parser.
5. If caching/proxies are involved, inspect `Vary` and validators; on selection errors, distinguish `406` from `415`.

**Core takeaway:** `Accept*` describes **recipient capabilities or preferences**, whereas `Content-*` describes the **sender's actual representation**. They must be read alongside request/response, body, status, cache, and protocol version — not as an isolated set of labels.

### Normative References

- [RFC 9110 — HTTP Semantics, Section 12: Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12): proactive/reactive negotiation and field roles.
- [RFC 9110 — Accept, Section 12.5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1): media ranges, wildcards, q-values, and specificity.
- [RFC 9110 — Accept-Charset, Section 12.5.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.2): charset capabilities and privacy recommendation.
- [RFC 9110 — Accept-Encoding, Section 12.5.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.3): content codings, `identity`, and absent/empty cases.
- [RFC 9110 — Accept-Language, Section 12.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.4): language ranges and `q`.
- [RFC 9110 — Vary, Section 12.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): variant selection, cache reuse, and validators.
- [RFC 9110 — Content-Type, Content-Encoding, Content-Language](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3): representation metadata (see also Sections 8.4 and 8.5).
- [RFC 9110 — 406 Not Acceptable, Section 15.5.7](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7) and [415 Unsupported Media Type, Section 15.5.16](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.16): distinguishing response negotiation from unsupported request content.
- [RFC 9110 — Accept-Ranges, Section 14.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.3) and [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): server range/PATCH capabilities.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): `TE` and connection/framing differences.
- [RFC 4647 — Matching of Language Tags](https://www.rfc-editor.org/rfc/rfc4647.html), [RFC 5646 — Language Tags](https://www.rfc-editor.org/rfc/rfc5646.html): language ranges and BCP 47.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 for interchanged JSON.
