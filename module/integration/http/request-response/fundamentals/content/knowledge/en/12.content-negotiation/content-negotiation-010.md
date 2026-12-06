# Limits of Content Negotiation and Conventions in the Application Contract

## Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **semantics defined by HTTP** from **conventions that an API or application must publish itself** when performing content negotiation.
2. Explain the limits of `Accept`, `Accept-Language`, and `Accept-Encoding`: they state preferences or receiving capabilities, and **do not auto-generate** new formats, translations, compressors, or API versions.
3. Design policies for representation selection, fallback, `406 Not Acceptable` errors, `415 Unsupported Media Type`, and error responses clients can handle.
4. Determine the proper relationship among **media type**, **schema/version**, **language**, **content coding**, URI, method, and body.
5. Write an **endpoint contract** specifying inputs, outputs, supported variants, priorities, fallbacks, caching, security, and compatibility testing.
6. Read actual request–response pairs to diagnose cases where server and client **interpret the same contract differently**.

This lesson belongs to the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, where we study the complete HTTP request–response journey across URL, method, status code, headers, body, protocol version, connection, redirects, caching, and transport errors. The focus here is **boundaries of responsibility**: HTTP provides tools to express preferences and describe representations; the application decides which representations exist and the concrete compatibility promises between client and server.

> **Overarching principle:** HTTP negotiation is a selection mechanism **among capabilities that are truly supported**. A request containing `Accept: application/xml` does not make the server auto-generate XML; `Accept-Language: ja` does not auto-translate to Japanese; `Accept-Encoding: br` does not force the server to install a Brotli compressor.

---

## 1. Asking the Right Question: Which Part Does HTTP Solve?

Suppose a learning platform has a resource:

```text
https://learn.example.test/lessons/42
```

The server can return the same resource in these representations:

| Representation | Media type | Language | Available Content Codings |
| --- | --- | --- | --- |
| Version A | `application/json` | `vi` | Uncompressed, `gzip` |
| Version B | `application/json` | `en` | Uncompressed, `gzip` |
| Version C | `text/html` | `vi` | Uncompressed, `gzip` |
| Version D | `text/html` | `en` | Uncompressed, `gzip` |

A client might send:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Language: vi, en;q=0.5
Accept-Encoding: gzip, identity;q=0.8
```

Looking at the request, the server knows the client prefers JSON, Vietnamese, and can accept gzip. Yet the request alone is **insufficient** to know the exact response:

- Does the server actually provide Vietnamese JSON?
- Is the content large enough for compression to be beneficial?
- Does the server prioritize language or format if the desired combination does not exist?
- Does the endpoint have a fallback policy or return `406`?
- Is the client calling the right API version/schema?
- Can this response be shared across a CDN/cache?

**HTTP does not answer all those questions by itself.** The remaining decisions belong in the application's contract and implementation.

### Resource and Representation Are Not One and the Same

- **Resource** is the entity identified by a URI, such as lesson 42.
- **Representation** is data and metadata expressing the resource's state, such as Vietnamese JSON.
- **Variant** is a specific representation choice in the set offered by the server, such as gzip-compressed English HTML.

One URI can lead to multiple representations; conversely, an application can perfectly well have a URI that only returns JSON. Content negotiation does not require a resource to have multiple variants.

## 2. What HTTP Specifies vs. What the Application Must Agree On

Separating responsibilities is the foundation for avoiding confusion between "HTTP supports" and "the API supports."

| Concern | Semantics Provided by HTTP | What the Application Contract Must Specify |
| --- | --- | --- |
| `Accept` | How the client declares media ranges and priority weights | Whether the endpoint has JSON, HTML, XML, or custom media types; whether fallback exists |
| `Accept-Language` | How the client states language ranges and `q` | Available translations, region matching, fallback, default language |
| `Accept-Encoding` | How the receiver states content codings and `identity` | Which codings the server executes, compression threshold, where compression happens, client tests |
| `Content-Type` | Describes the media type of the sent representation | Schema, required fields, how data in that media type is interpreted |
| `Content-Language` | Describes the intended reader language of the representation | How content is translated and maintained |
| `Content-Encoding` | Describes applied content coding layers | Supported compressors/decompressors and error handling |
| `406` | No acceptable representation and server serves no default | When strict negotiation applies; shape of error responses |
| `415` | Rejects request content due to unsupported format | Accepted input media types/codings per method/URI |
| `Vary` | Matching conditions on request headers before reusing a stored response | Which request headers actually decide variants; CDN cache policy |
| `ETag`, `Cache-Control` | Validator and caching mechanisms | TTL, what data may be shared-cached, validators per variant |
| API version | No single mandatory application version negotiation mechanism | Rules for selecting version via URI, media type, or custom mechanism |

**Technical takeaway:** RFCs define how to interpret a field and a status; API documentation defines the **available contract**. Do not cite examples in an RFC to claim an actual endpoint has unimplemented features.

## 3. Limits of `Accept`: Accepting Does Not Mean Provided

`Accept` tells the server which media types the client can receive and at what priority:

```http
Accept: application/json;q=1, text/html;q=0.6, */*;q=0.1
```

Here:

- `application/json` is preferred most.
- `text/html` is still accepted.
- `*/*` permits other media types at low priority.

The `q` weight ranges from `0` to `1`; omitting `q` for an item defaults to `1`. `q=0` means matching media ranges are **not acceptable** under negotiation rules. Weight is not a probability that a data type will appear in the response.

### Limit 1: Server Only Chooses from Real Capabilities

Suppose an endpoint only returns `application/json`, and the client sends:

```http
Accept: application/xml
```

The server **does not automatically gain XML** because the client asked for it. It can:

1. Return `406 Not Acceptable` if no suitable representation exists and it does not want to serve a default representation.
2. Return default JSON if application policy permits ignoring this preference.

An API built for programmatic callers usually needs a clear policy so clients do not attempt to parse the wrong format. A web page might prioritize displaying content when preferences do not match, yet both approaches must be published and tested.

### Limit 2: Wildcards and Specificity Must Be Handled Properly

```http
Accept: application/json;q=0, application/*;q=0.9, */*;q=0.3
```

If the server has JSON, XML, and HTML:

| Representation | Most Specific Matching Media Range | Effective `q` |
| --- | --- | --- |
| `application/json` | `application/json;q=0` | `0`: excluded |
| `application/xml` | `application/*;q=0.9` | `0.9` |
| `text/html` | `*/*;q=0.3` | `0.3` |

Do not pick JSON just because it also matches `application/*;q=0.9`. With `Accept`, media range specificity (including appropriate media parameters) affects the weight applied to a representation.

In particular, **do not assume** `Accept: application/json` accepts every media type with a `+json` suffix. For example, `application/problem+json` and `application/vnd.acme.lesson+json` are distinct media types. They can use a general JSON parser at the syntax level, yet **acceptance and schema handling are separate matters**.

### Limit 3: Omitting `Accept` Is Not a Promise of One Format

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
```

No `Accept` means the request **places no media type restriction through that field**. In real systems, clients should still know the default format published by the endpoint contract. The server may pick JSON or HTML by default; HTTP does not force all APIs to pick JSON.

**Contract recommendation:** For endpoints with programmatic callers, explicitly document which `Accept` values are supported, which media type success responses use, and the behavior when the client omits `Accept` or requests an unsupported media type.

## 4. Limits of `Accept-Language`: Preference Is Not Translation

A request may contain:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

The client prefers Vietnamese for Vietnam, then general Vietnamese, then English. Yet the server may only store `vi` and `en` versions; it does not auto-generate a separate `vi-VN` version.

### Language Ranges Are Not Available Translations

- `vi-VN` and `vi` are tags with different specificity levels.
- *Matching* and *fallback* depend on the selection algorithm and implementation policy; do not assume every server behaves identically.
- A `vi` version can satisfy a `vi-VN` user under a fallback policy, even without an exact tag match.
- `Content-Language` in the response describes the language of the **selected representation**, not the language the user might ideally have wanted.

For example, if the server only has English:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja, vi;q=0.8
```

It can return the default English version:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Vary: Accept-Language

<html lang="en"><body><h1>HTTP basics</h1></body></html>
```

Or an API with a strict language policy may choose `406`. For human-readable content, HTTP advises against rejecting solely because language preferences do not match: readers may understand other languages not configured on the client.

### Preferences Come from Many Places; HTTP Does Not Define Product Precedence

Applications can obtain language from:

| Selection Source | Example | Convention to Publish |
| --- | --- | --- |
| `Accept-Language` | `vi, en;q=0.6` | How ranges map to translations |
| URI | `/vi/lessons/42` | Whether language in the URI overrides headers |
| Account settings | `preferredLanguage=vi` | Whether it overrides browser headers |
| Cookie/session | `locale=en` | Whether shared caches may serve personalized responses |
| Product default | `en` | Used when no suitable language exists |

An **example** policy: "Explicit selection in the URL wins; if absent, use user settings; next use `Accept-Language`; finally fall back to Vietnamese." HTTP does not mandate this exact order. Using explicit URIs can make links stable, bookmarkable, and caching predictable.

## 5. Limits of `Accept-Encoding`: Compression Depends on Actual Decoding Capability

`Accept-Encoding` indicates which content codings the receiver accepts:

```http
Accept-Encoding: br;q=1, gzip;q=0.8, identity;q=0.5
```

The server can pick Brotli, gzip, or uncompressed (`identity`), if those options fit server capabilities and compression policy. It must not choose a coding the client excluded under negotiation rules.

### Three Cases to Separate

| Request | Core HTTP Meaning |
| --- | --- |
| `Accept-Encoding` omitted | States no content coding restriction via this field |
| `Accept-Encoding:` with empty value | Client does not want to receive content coding |
| `Accept-Encoding: gzip` | Gzip accepted; `identity` normally still accepted unless excluded |

For `identity`, uncompressed form is accepted by default **unless** explicitly excluded by `identity;q=0`, or by `*;q=0` without a separate `identity` entry stating an allowed value.

If a client sends:

```http
Accept-Encoding: br;q=1, identity;q=0, *;q=0
```

while the server does not support Brotli, no response coding fits these constraints. `406` can be one handling path. Conversely, if `identity` is accepted, the server **must not use `406` solely because it cannot produce a suitable compressed coding**: it can send uncompressed.

### `Content-Encoding` and `Content-Type` Do Not Replace Each Other

Example of a compressed JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip-compressed JSON bytes]
```

The client decodes gzip **before** parsing JSON. `Content-Type` remains the media type of the data after stripping content coding. Some HTTP clients auto-decompress; do not decompress a second time when the library already handled it.

**Practical limit:** A proxy/CDN can compress or decompress on its own. The operational contract must specify which tier compresses, which algorithms are supported, and whether `Content-Encoding`, `Content-Length`, `ETag`, and `Vary` metadata are updated consistently after transformation.

## 6. Most Important Limit of an API: Input and Output Are Independent

When a client sends a request with a body:

- **Request `Content-Type`** describes **the data uploaded**.
- **Request `Content-Encoding`** describes how the request body was encoded/compressed (if any).
- **Request `Accept`** states the **media type desired in the response**.

Suppose a report-generation endpoint accepts JSON and can return an HTML preview:

```http
POST /reports/preview HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: text/html

{"title":"Báo cáo tuần","includeCharts":true}
```

A reasonable response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
  <body><h1>Báo cáo tuần</h1></body>
</html>
```

**JSON input and HTML output do not contradict.** Response format does not have to match request format.

Conversely, if the client sends XML to an endpoint that only accepts JSON:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

the server may return `415 Unsupported Media Type`. `Accept: application/json` does not turn XML into JSON. To fix it properly, the client must build an **actual JSON body** and declare `Content-Type: application/json`.

### When to Report `415`, When `400` or `422`?

| Situation | Usually Appropriate Status | Reason |
| --- | --- | --- |
| Endpoint only accepts JSON but request declares XML | `415 Unsupported Media Type` | Request content media type is unsupported |
| Endpoint accepts JSON but client sends unsupported `Content-Encoding: br` | `415 Unsupported Media Type` | Request content coding is unsupported |
| Endpoint accepts JSON but body `{"title":` is malformed | `400 Bad Request` | Media type supported, payload syntax broken |
| Syntactically valid JSON whose content cannot be processed per app constraints | Possibly `422 Unprocessable Content` or `400` | Contract decides how validation is classified |
| Client wants XML response but server only has JSON and serves no default | `406 Not Acceptable` | **Response representation** issue |
| Request content too large for server limit | `413 Content Too Large` | Size issue, not format negotiation |

There is no mandatory error-checking order across all frameworks: authentication, authorization, size limits, parsing, and media types can be checked in different pipelines. **Clients must rely on actual status and error bodies**, rather than guessing status from a single header.

## 7. No Single Preference-Combining Algorithm Across All Servers

HTTP defines the semantics of individual headers, `q`, and required matching rules, yet does not force origin servers to use the same algorithm to **combine preferences across different dimensions**.

Suppose a server has exactly two representations:

| Variant | Media type | Language |
| --- | --- | --- |
| A | `application/json` | `en` |
| B | `text/html` | `vi` |

Client sends:

```http
Accept: application/json;q=1, text/html;q=0.7
Accept-Language: vi;q=1, en;q=0.6
```

Evaluated independently:

- By **media type**, A is preferred.
- By **language**, B is preferred.

**There is no mandatory HTTP standard formula picking A or B** in every application. Multiplying `q` weights into an "overall score" may be a server's decision, yet it is not a protocol-mandated algorithm.

### Three Design-Valid Policy Examples

| Application Policy | Decision for Example | Trade-off |
| --- | --- | --- |
| Prioritize media type first | A: English JSON | Easy to serve SDKs needing JSON |
| Prioritize language first | B: Vietnamese HTML | Easy to serve human-facing content |
| Only accept when matching highest desired format and language | May reject/fall back per custom rules | Strict, yet may reject many requests |

In the contract, clearly state **which dimension is a hard constraint**, **which is merely a preference**, how ties are handled, what happens when variants are missing, and the fallback list.

Do not claim `q=0.9` in `Accept` can be compared directly with `q=0.9` in `Accept-Language` on the same performance or probability scale. `q` is a preference weight **within the scope of its respective negotiation field**.

## 8. API Version, Schema, and Profile Are Application Conventions

This is a critical limit when building integration systems: **HTTP content negotiation does not by itself define API versioning or schema compatibility**.

Two responses can both be `application/json` yet be incompatible:

**v1-style response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"HTTP"}
```

**v2-style response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"lessonId":42,"localizedTitle":{"vi":"HTTP"}}
```

Sharing the JSON media type **does not guarantee the same field structure**, data types, enums, pagination style, or business behavior.

### Common Ways to Select Versions

| Strategy | Example | What Must Be Agreed Upon |
| --- | --- | --- |
| Version in URI | `/api/v2/lessons/42` | Path, support lifecycle, schema differences |
| Version in media type | `Accept: application/vnd.learn.lesson.v2+json` | Server supports exact media type; response `Content-Type` reflects version |
| Profile/parameter by convention | A media type with a defined profile | Profile values, matching rules, corresponding schema |
| Custom application header | `API-Version: 2` | How server interprets, defaults, and declares `Vary` if responses cache by header |
| Query parameter | `/lessons/42?version=2` | Cache compatibility, version selection, and retention |

These are **API design conventions**, not standardized `Accept-Version` or `API-Version` fields universally used across every HTTP server.

Example of an API pinning version via media type:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/vnd.learn.lesson.v2+json
```

If supported, the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learn.lesson.v2+json
Vary: Accept

{"lessonId":42,"localizedTitle":{"vi":"HTTP"}}
```

The client must understand **both the media type and the v2 schema**. A JSON parser merely converts bytes into data structures; it does not automatically ensure the client understands new field names or business rules.

**Note:** Version `v2` in a media type or URL **is not HTTP/2**. HTTP/2 and HTTP/3 govern message transport/framing; API version governs application data and behavior.

### Schema Changes Need Their Own Policy

The contract should specify:

- Can new fields be added in a backwards-compatible manner?
- When may old fields be renamed or removed?
- How must unknown enum values be handled?
- How are numbers, timestamps, timezones, nulls, and missing fields interpreted?
- Must clients ignore unknown fields, or reject incompatible schemas?
- How long are older versions supported; is there a deprecation notification mechanism?

`Accept` helps select a **representation of the desired type**, yet does not replace version design or schema documentation.

## 9. What Must an Application Contract Document?

Design a concrete, verifiable endpoint. The following hypothetical example is for the lesson system; **all values are conventions of the illustrative API**, not rules applying to every HTTP server.

### Example Contract: `GET /lessons/{id}`

| Item | Published Convention |
| --- | --- |
| Method and URI | `GET /lessons/{id}` |
| Resource | A lesson identified by `id` |
| Response media types | `application/json` and `text/html` |
| Available languages | `vi` and `en` |
| Served content codings | `gzip` and uncompressed; compression may depend on size |
| Default when `Accept` omitted | `application/json` |
| Default when `Accept-Language` omitted | `vi` |
| Variant priority | Filter accepted media types; then select language from remaining set |
| When no suitable media type exists | `406 Not Acceptable`, no media type fallback |
| When no suitable language exists | Fall back to `vi`; response sets `Content-Language: vi` |
| If compressed content coding unaccepted | Use `identity` if still accepted |
| Success response | `200 OK`, matching `Content-Type`; accurate `Content-Language` |
| Cache | Allow public caching of public lessons per `Cache-Control` |
| `Vary` | When actually selected across all three dimensions: `Accept, Accept-Language, Accept-Encoding` |
| `406` error response | `application/problem+json`, published error structure and supported media types |
| Resource does not exist | `404 Not Found` |
| JSON schema | Documented field names/types and compatibility rules |

This table is a contract ready to hand to client SDK authors, testers, and operations teams. Documenting language fallback and strict media type policy avoids one side thinking "the server always returns JSON" while the other thinks "the server always follows browser language."

### Example Contract: `POST /lessons`

| Item | Published Convention |
| --- | --- |
| Request body media type | `application/json` only |
| Request body content coding | Accepts uncompressed; `gzip` if endpoint implemented decompression |
| Input schema | `title` is a non-empty string, `language` is a valid tag |
| Response `Accept` | `application/json` only for success responses |
| Success | `201 Created` and `Location` pointing to created lesson |
| Unsupported input media type/coding | `415 Unsupported Media Type` |
| Malformed JSON body | `400 Bad Request` |
| Syntactically valid body violating business rules | `422` or `400`, choose one consistent convention |
| Error response | Clear error code, `Content-Type`, and error schema |
| Retry | Client does not auto-retry `POST` after ambiguous failure without proper idempotency |

**Two different contracts despite sharing `/lessons`:** `GET` concerns output representations; `POST` also involves **input** media type and schema. HTTP cannot infer input constraints from `Accept`.

## 10. Turning Representation Selection Policy into a Clear Workflow

From the `GET` contract above, server decisions can be modeled:

```mermaid
flowchart TD
    A[Receive GET and negotiation headers] --> B[Identify resource by URI]
    B --> C{Resource exists?}
    C -- No --> D[404 Not Found]
    C -- Yes --> E[Identify available representations]
    E --> F[Filter media types by Accept]
    F --> G{Suitable representation remains?}
    G -- No --> H[406 per strict contract]
    G -- Yes --> I[Pick language per fallback policy]
    I --> J[Pick acceptable coding]
    J --> K{Valid coding exists?}
    K -- No --> L[Handle appropriate negotiation failure]
    K -- Yes --> M[Return consistent status, Content-*, Vary, and body]
```

This is an instructional model, **not a mandatory HTTP pipeline**; authentication, authorization, conditional requests, caching, transport errors, and security policies may participate in a different order.

### Illustrative Pseudocode

```text
resource = findLesson(request.uri)
if resource does not exist:
    return 404

variants = listAvailableRepresentations(resource)

mediaCandidates = filterByAccept(
    variants,
    request.Accept,
    policy.mediaTypeDefaults
)

if mediaCandidates is empty:
    return problem(406, supportedMediaTypes=...)

chosenLanguage = selectLanguage(
    mediaCandidates,
    request.Accept-Language,
    fallback="vi"
)

chosenCoding = selectContentCoding(
    chosenLanguage,
    request.Accept-Encoding,
    serverSupportedCodings
)

if chosenCoding is absent:
    return negotiationFailureAccordingToPolicy()

response = serializeAndMaybeCompress(chosenLanguage, chosenCoding)
response.Content-Type = response.actualMediaType
response.Content-Language = response.actualLanguage
response.Content-Encoding = response.codingIfAny
response.Vary = fieldsActuallyUsedForSelection
return response
```

Functions in the pseudocode are **conceptual**, not part of any standard HTTP library. In real code, apply `q`/wildcard rules properly for each header and ensure `Content-*` matches actual bytes sent.

### Policy When No Suitable Choice Exists Must Be Explicit

| Case | What HTTP Allows | API Decision to Publish |
| --- | --- | --- |
| No media type matches `Accept` | May return `406` or serve default representation depending on server | Strict → `406` |
| No translation matches `Accept-Language` | Usually better to fall back than reject | Fall back to `vi` |
| No compressed content coding fits but `identity` accepted | Can and should serve uncompressed; no `406` for coding alone | Use `identity` |
| Client excludes `identity` and all server codings | No coding satisfies received info | Handle negotiation failure, possibly `406` |
| Request `Content-Type` unsupported | `415` | `415`, state supported input media types |
| Error response occurs when `Accept` is very narrow | Error body may not match desired media type | Publish error media type, client reads status first |

## 11. Boundaries of `Vary` and Cache: Contract Must Cover Infrastructure

The server can return JSON/HTML/Vietnamese/English/gzip at the **same URI**. Caches must not reuse a variant for an incompatible request merely because the URI is identical.

Example:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language, Accept-Encoding

[gzip-compressed Vietnamese JSON body]
```

`Vary` describes the **request header names that influenced response selection**; caches match this info when reusing a stored response. It does not list concrete values such as `vi`, `gzip`, or `application/json`, and does not replace `Cache-Control`.

### Three Important Limits

1. **`Vary` does not automatically make a response cacheable.** `Cache-Control: no-store` still forbids caches from storing; `no-cache` allows storing yet requires revalidation before reuse.
2. **`Vary` is insufficient to protect personal data.** Responses varying by account, cookie, or authorization need policies such as `private` or `no-store` where appropriate; do not treat `Vary: Cookie` as an access control measure.
3. **`Vary` must reflect actual inputs.** If an app chooses language by cookie while only writing `Vary: Accept-Language`, caches can choose the wrong variant.

With compressed responses, gzip and identity data have **different representation bytes**. Strong `ETag`s must reflect the exact variant; caches can use `If-None-Match` and `304 Not Modified` to revalidate yet must still obey `Vary`. `ETag` validates representations; `Vary` decides which requests can reuse that representation.

When a CDN or reverse proxy compresses/transforms bodies, inspect final metadata such as `Content-Encoding`, `Content-Length`, `ETag`, and `Vary`. Custom CDN cache key configs can alter behavior expected from origin, so test over the **real path**.

### When Are Explicit URIs Easier Than Negotiation Headers?

If you want paths with fixed language:

```text
/vi/lessons/42
/en/lessons/42
```

or explicit schema versions:

```text
/api/v1/lessons/42
/api/v2/lessons/42
```

then each URI has clear meaning when bookmarking, routing, and caching. However, having separate URIs does not forbid the server from using `Accept-Encoding` to choose gzip/identity. Dimensions can still coexist; contract design determines the degree of combination.

## 12. Error Responses Are Also Part of the Contract

An API "supporting JSON" needs to answer: **is JSON only for success responses, or also for error responses?** If a client sends `Accept: application/json` yet the server returns an HTML error, the client may fail to parse even though the status was returned properly.

### `406`: Response Representation Selection Error

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

If the API only has JSON/HTML and a strict policy:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "Không có biểu diễn XML cho tài nguyên này.",
  "supportedMediaTypes": ["application/json", "text/html"]
}
```

The `supportedMediaTypes` field was added by the illustrative API; it is not a mandatory standard field. `application/problem+json` is a **separate media type**, not treated as `application/json` solely due to the `+json` suffix. Clients need to read **actual status and `Content-Type`**, handling error responses even when they differ from the desired media type.

### `415`: Request Content Format Error

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

If the endpoint only accepts JSON:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "POST /lessons chỉ nhận application/json."
}
```

For `415` caused by unsupported **request content coding**, the server **should** send `Accept-Encoding` in the response to announce which codings it accepts for request content. Do not confuse this header in a `415` response with `Content-Encoding` describing a compressed error body.

### An Error Contract Should Specify at Minimum

- List of statuses returnable by **error direction**: input, output negotiation, authentication, authorization, missing resource, validation.
- Media type, charset, and schema of the **error body** (if any).
- Stable application error codes, user-facing messages, helpful diagnostic fields.
- How available media types/languages/codings are communicated.
- When clients can retry, fix `Accept`, switch serializers, or must upgrade API version.
- Caching policy and avoiding sensitive information leaks in error bodies/logs.

An HTTP status **does not replace** documentation of payload shape and client behavior.

## 13. Operational, Security, and Performance Constraints

Negotiation is only useful when the contract can be executed consistently from client through CDN/proxy to server. Some often-forgotten boundaries:

### 13.1. Content Sniffing Is Not a Contract

If a server declares:

```http
Content-Type: application/json

<html><body>Internal error</body></html>
```

then header and body mismatch. Client parsers may fail or browsers may interpret content unintendedly. Declare accurate `Content-Type`, check serializers, and consider `X-Content-Type-Options: nosniff` in appropriate browser contexts. **Do not expect clients to guess the right format.**

### 13.2. Compression Changes Performance and Risk

Compression usually helps large JSON/HTML, yet may not help already-compressed images/videos or tiny responses. Besides CPU and latency, compressing secret data together with third-party-controlled content can risk leaking information via compressed body length. Decisions to use gzip/Brotli must account for deployment environment and data types.

### 13.3. Preference Headers Are Not Identity Proof

`Accept-Language` does not prove a user's nationality or geographic region; `User-Agent` also does not substitute for access-control authentication. Very detailed preference lists can contribute to browser fingerprinting; logging and data processing should be limited to what is needed.

### 13.4. Library Capability Does Not Mean Application Integration

An HTTP library may auto-add `Accept-Encoding`, auto-decompress responses, or auto-pick `Content-Type` when using body builders. Code "having set a header" does not prove the **final request on the wire** matches intent. When debugging, observe actual requests/responses after middleware and proxy layers.

### 13.5. One Media Type Does Not Guarantee One Schema

A parser accepting JSON does not mean it understands all JSON. Byte format, schema, size limits, validation, version, and access rights are separate concerns. Contract tests need to cover both **data types and business rules**.

## 14. Practice: Verifying the Contract with `curl`

The commands below target an API **you deploy yourself** at `http://localhost:8080`. Assume `GET /lessons/42` supports JSON/HTML, Vietnamese/English; `POST /lessons` only accepts JSON. You cannot infer a real endpoint exists or implements this policy from the commands themselves.

### 14.1. Request Vietnamese JSON

```bash
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  http://localhost:8080/lessons/42
```

**Verify:** status, `Content-Type`, `Content-Language`, body, `Vary`. If the contract publishes Vietnamese JSON, the response must carry matching metadata and data.

### 14.2. Switch to HTML and English

```bash
curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: en' \
  http://localhost:8080/lessons/42
```

**Verify:** is the HTML body in the right language, is `Content-Type` HTML; do server and cache distinguish it from the previous request?

### 14.3. Request an Unsupported Format

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/lessons/42
```

Under the **strict media type** contract illustrated in section 9, expect `406`. With fallback apps, the outcome can differ. Read the error response's `Content-Type` before inspecting the body; do not try to parse every response per the sent `Accept`.

### 14.4. Send XML to a JSON-Only Endpoint

```bash
curl -i \
  -H 'Content-Type: application/xml' \
  -H 'Accept: application/json' \
  --data '<lesson><title>HTTP</title></lesson>' \
  http://localhost:8080/lessons
```

Per the illustrative contract, expect `415`. Fix properly by converting the payload to JSON and declaring the corresponding media type:

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"HTTP","language":"vi"}' \
  http://localhost:8080/lessons
```

`curl --data` may default to `application/x-www-form-urlencoded` if `Content-Type` is omitted; therefore declare it explicitly when sending JSON.

### 14.5. Test Compressed and Uncompressed

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons/42

curl -i \
  -H 'Accept-Encoding: identity' \
  http://localhost:8080/lessons/42
```

`--compressed` can make curl display an **auto-decompressed** body. Observe both response `Content-Encoding` and wire bytes when verifying actual compression.

### 14.6. Conditional Cache Testing

Send two requests with the same URI yet different `Accept` or `Accept-Language` **through an actual cache** (browser cache, reverse proxy, or CDN). Running `curl` against a local server alone does not prove caching exists. When analyzing caching, record:

1. Headers the client actually sent.
2. `Cache-Control`, `Vary`, `ETag`, `Age` (if any).
3. Actual response status and body.
4. Cache hit/miss logs at proxy/CDN, and whether requests hit origin.
5. Any case returning the wrong JSON/HTML, language, or coding.

## 15. Application Contract Test Matrix

Instead of testing only "`200` returns JSON," verify **boundaries and fallbacks** via an extensible matrix:

| Case | Input / Condition | Expectation per Illustrative `GET`/`POST` Contract |
| --- | --- | --- |
| T1 | `GET`, `Accept: application/json` | Success with JSON |
| T2 | `GET`, `Accept: text/html` | Success with HTML |
| T3 | `GET`, `Accept: application/xml` | `406` due to strict media type |
| T4 | `GET` omitting `Accept` | Default JSON |
| T5 | `GET`, `Accept-Language: en` | English version if available |
| T6 | `GET`, `Accept-Language: ja`, no Japanese version | Fall back to Vietnamese per policy |
| T7 | `GET`, `Accept-Encoding: gzip` | May be gzip or identity, accurate response metadata |
| T8 | `GET`, `Accept-Encoding: identity` | Uncompressed and readable body |
| T9 | `GET`, JSON media type excluded by `q=0`, HTML still accepted | Can return HTML, `406` not mandatory |
| T10 | `GET`, all available media types excluded | `406` per strict policy |
| T11 | `POST` sending XML, `Content-Type: application/xml` | `415` |
| T12 | `POST` sending malformed JSON | `400` |
| T13 | `POST` sending syntactically valid JSON violating schema/business rules | Validation error matching contract |
| T14 | Response varies by `Accept` behind shared cache | Does not return wrong media type; appropriate `Vary` |
| T15 | Response varies by `Accept-Language` | Does not return wrong language |
| T16 | Response has `Cache-Control: no-store` | Not cached for reuse |
| T17 | Using new version media type | Client/server understand schema properly or report unsupported |
| T18 | `406`/`415` error | Error body and `Content-Type` match error contract |
| T19 | Stale cache with `ETag` | Revalidates right variant, does not reuse wrong body |
| T20 | Header altered/auto-generated by client library | Actual request and server result stay accurate |

Each case should record **actual request**, **published policy**, **status**, **response metadata**, **body**, and **cache outcome**. A server returning `200` does not prove contract conformance if the JSON body has the wrong schema or mismatched metadata.

## 16. Misconceptions That Frequently Cause Integration Bugs

| Misconception | Correct Understanding |
| --- | --- |
| "With HTTP `Accept`, the server must auto-convert any format." | Server can only select or produce variants the application supports |
| "`Accept-Language` guarantees the right translation exists." | It states preference; translations and fallbacks are product capability/policy |
| "`Accept-Encoding: gzip` forces the server to gzip-compress." | `identity` usually remains accepted unless excluded |
| "`q` is the probability the server picks a variant." | `q` is a preference weight, not a probability |
| "Multiplying `q` across all headers is the standard HTTP algorithm." | HTTP does not mandate a single multi-dimensional combining formula |
| "`Content-Type: application/json` guarantees a client-understood schema." | Media type describes format; schema/version need their own contract |
| "`Accept: application/json` auto-accepts every `+json`." | Distinct media types are not automatically equivalent in negotiation |
| "Request and response `Content-Type` must match." | Input and output can use different media types |
| "`406` and `415` both mean the server dislikes JSON." | `406` is a response representation issue; `415` is request content format |
| "`Vary` alone makes personal data safe to cache publicly." | Requires `Cache-Control`, authorization, and proper shared cache policy |
| "Error responses definitely use the media type in `Accept`." | Clients must read actual status and `Content-Type`; error contract may differ |
| "HTTP/2 is API version 2." | Protocol version and API schema version are two independent concepts |
| "Omitting `Accept` means only JSON is accepted." | HTTP places no media type limit when the header is absent |
| "Changing the header is enough to fix format errors." | Actual body must be generated/decoded properly, not just metadata |
| "Every multilingual system must set `Vary: Accept-Language`." | Only needed when responses at the same URI are actually selected by that header |

## 17. Self-Check Questions and Exercises

**Question 1.** Server only has JSON yet client sends `Accept: application/xml`. Does HTTP force the server to convert JSON to XML? Why?

**Question 2.** What differs between HTTP **defining `Accept-Language`** and an application **having a Japanese translation**?

**Question 3.** If the server has English JSON and Vietnamese HTML, while the client prefers JSON and Vietnamese, does HTTP have any standard formula mandating one over the other?

**Question 4.** Why does `Accept: application/json` not guarantee the client understands JSON schema v2 or `application/problem+json`?

**Question 5.** A `POST` request has `Content-Type: application/xml` and `Accept: application/json`. The endpoint only accepts JSON input yet returns JSON output. When an error occurs, does the cause fit `406` or `415`?

**Question 6.** Why must a system publish its default language and precedence order among URL, account, and `Accept-Language`?

**Question 7.** If the response varies by `Accept-Encoding` yet `Vary` only lists `Accept`, what cache bug can occur?

**Question 8.** Why might `Cache-Control: private` or `no-store` be necessary for personal data even when `Vary: Cookie` is declared?

**Question 9.** An API uses `application/vnd.learn.lesson.v2+json`. Is that HTTP/2 or an application representation version? What documentation does the client need to understand the body?

**Question 10.** If `Accept-Encoding: gzip` while the server does not support gzip, is returning `406` mandatory? Consider `identity`.

**Question 11.** A `406` response has `Content-Type: application/problem+json` even though the client requested XML. How should the client handle it?

**Question 12.** Draft three minimal clauses for the contract of an endpoint supporting JSON/HTML, Vietnamese/English, and `gzip`.

### Answer Hints

1. No. `Accept` is a preference; the server only produces or selects implemented variants.
2. The header is HTTP syntax/communication; translations are data and business logic the application must supply.
3. No. How media type, language, or composite scoring is prioritized belongs to server policy.
4. `application/json` only speaks about media type; version/schema and specific `+json` media types need separate contracts.
5. `415` because the issue is unsupported **XML request content**; `Accept` states the desired response format.
6. If unpublished, client and server may disagree on fallback and users receive unwanted languages.
7. Cache may reuse a gzip body for an identity-only client or vice versa; `Vary: Accept-Encoding` is needed when selection depends on that header.
8. `Vary` does not replace storage and access policies; shared caches can leak data if misconfigured.
9. Version of application media type/schema, not HTTP/2; requires v2 schema and compatibility documentation.
10. No; if `identity` remains acceptable, the server can send uncompressed.
11. Read status first and actual `Content-Type`; process Problem Details JSON if supported by client, or report error safely.
12. Example: "Default to JSON if `Accept` omitted"; "Fall back to `vi` if `Accept-Language` unmatched"; "Compress with gzip only when accepted, and set `Vary` matching variant-selection dimensions." Rules for `406`, `415`, version, and caching can be added.

## Key Takeaways

- **HTTP defines negotiation semantics; the application defines the capability list, schema, fallback, and compatibility contract.**
- **`Accept`, `Accept-Language`, and `Accept-Encoding` state preferences/capabilities**, and do not auto-create new formats, translations, or compressors.
- **Format is not identical to schema/version.** A working JSON parser does not mean the client understands business content; API versioning requires separate conventions.
- **Input and output are independent:** request `Content-Type` describes the body the client sends, whereas `Accept` describes the response the client wants. `415` relates to input; `406` relates to output negotiation and server policy.
- **The contract must cover errors, caching, and operations:** response `Content-*` must accurately describe sent bytes; `Vary` reflects variant-selection inputs; `Cache-Control` protects correctness and private data.
- **Testing a full request–response pair** includes URI, method, headers, status, body, available variants, version/schema, and cache tiers.

When a client and server disagree on content negotiation, the question to ask is not only "are the headers valid per HTTP?" but also **"have both sides published and implemented the same application contract?"**. That is the key boundary for semantically accurate HTTP communication and long-term compatibility.
