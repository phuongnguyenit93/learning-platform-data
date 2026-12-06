# Plain Text, HTML, JSON, and XML in HTTP Communication

HTTP transports messages between client and server, but HTTP itself does not require the body to always be a single fixed data type. The same endpoint can return **plain text**, **HTML**, **JSON**, or **XML** depending on purpose and support. The receiver must know which format it is receiving in order to display, decode, or parse it accurately.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the HTTP request–response journey from URL, method, and status code to headers, body, protocol version, and connection, this lesson focuses on **the characteristics, usage, and handling of the four common content formats**, while linking them to `Content-Type`, `Accept`, content negotiation, caching, redirects, and transport errors.

## 1. Where Does Content Format Sit in HTTP?

An HTTP message has control data (method, URL, or status code), headers, and optionally a body. A concise HTTP/1.1 response example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"name":"Bình giữ nhiệt"}
```

Reading in order:

1. `HTTP/1.1 200 OK` indicates the protocol version shown in the status line and the request processing outcome.
2. `Content-Type: application/json` indicates **the content representation format** being sent is JSON.
3. The blank line separates headers from the body.
4. `{"id":42,"name":"Bình giữ nhiệt"}` is the body; the application should read it into a data object only after decoding and parsing JSON successfully.

**Status code and media type answer two different questions.** `200 OK` does not equate to JSON; `404 Not Found` can also come with JSON, HTML, XML, or `text/plain`. A URL such as `/products/42` does not by itself reveal the format of the response body.

In HTTP/2 and HTTP/3, messages are no longer framed on the wire as text lines like HTTP/1.1, but the semantics of `Content-Type` and the distinction among the four formats remain the same.

### Distinguishing Representation from Business Data

A product resource may have business values:

```text
ID: 42
Name: Bình giữ nhiệt
Price: 129000 VND
In stock: yes
```

To send it over HTTP, the server chooses an appropriate **representation**. JSON can express fields with number/boolean types; HTML can render a page for human readers; XML models data with elements/attributes; `text/plain` can use prose or custom conventions. They are ways of representing the same information, not four inherently different resources.

## 2. Quick Comparison of the Four Formats

| Format | Common `Content-Type` | Key characteristics | Typical use cases |
|---|---|---|---|
| Plain text | `text/plain; charset=utf-8` | Character string; no universal machine-readable structure | Returning notices, logs, simple content |
| HTML | `text/html; charset=utf-8` | Markup with elements and attributes; rendered by browsers | Web pages, human-readable UIs |
| JSON | `application/json` | Structured values: object, array, string, number, boolean, null | REST APIs, web/mobile clients, data exchange |
| XML | `application/xml` or `text/xml` | Tree of elements, attributes, namespaces, and text | System integration, document data, XML contracts |

There is no single “best” format for every problem. Choose based on the receiver, display needs, data structure, compatibility contract, and parsing capabilities.

Example of the message `Xin chào`:

```text
Xin chào
```

```html
<p>Xin chào</p>
```

```json
{"message":"Xin chào"}
```

```xml
<message>Xin chào</message>
```

Although expressing the same message, the four bodies above **cannot substitute for one another** if the receiver expects a specific syntax. A JSON parser will not directly parse `<message>Xin chào</message>` as JSON; a browser cannot infer an API contract solely from a `text/plain` sentence.

## 3. Plain Text: `text/plain`

### What Does Plain Text Mean?

`text/plain` represents a sequence of characters without assigning HTML markup meaning or JSON/XML data structure to them. For example, a health-check or message endpoint:

```http
GET /health HTTP/1.1
Host: api.example.test
Accept: text/plain

```

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

OK
```

With this response, the content `OK` is purely text. If the system defines the exact string `OK` as a healthy signal, that is **the endpoint's contract**, not general semantics guaranteed by `text/plain`.

Another example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Tên: Bình giữ nhiệt
Giá: 129000 VND
Còn hàng: có
```

A human reader understands it, but a program must agree on custom rules to extract name, price, and status. Merely changing `Giá:` to `Giá bán:` or reordering lines can break a hand-written parser.

### Strengths and Limitations

- Easy to generate, read in a terminal, view in logs, and test manually.
- Minimal syntactic symbols; suited for short notices or truly plain-text data.
- No universal standard for fields, data types, nesting, or validation across all `text/plain` documents.
- Line breaks, delimiters, and any structure require application-specific conventions.

**Do not treat `text/plain` as HTML or JSON on your own.** If the body is `<b>Quan trọng</b>` but the server sends `text/plain`, display that string verbatim as text; do not use the content to guess and render HTML.

## 4. HTML: `text/html`

HTML provides **document structure** using elements, attributes, and text. Browsers can build a user interface from an HTML body:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thông tin sản phẩm</title>
</head>
<body>
  <main>
    <h1>Bình giữ nhiệt</h1>
    <p>Giá: 129.000 VND</p>
    <p>Còn hàng</p>
  </main>
</body>
</html>
```

Here:

- `<h1>` and `<p>` help the browser organize and display content.
- `lang="vi"` declares the language of the document/element; it is not a charset directive.
- `<meta charset="utf-8">` declares the character encoding within HTML; it should agree with `charset=utf-8` in the HTTP header and the actual UTF-8 bytes.
- An HTML body can link to CSS, JavaScript, images, and other resources. The browser may issue **subsequent HTTP requests** to fetch them.

### HTML Is Not Equivalent to a JSON API

A client wanting data to draw an application typically needs objects with specific fields. If it receives only HTML, the client may have to parse the DOM and look up elements, an approach that tightly depends on UI layout. Conversely, browsers needing web pages for human users naturally use `text/html`.

Also distinguish:

- **HTML response:** the server sends a `text/html` page to the browser.
- **HTML form submission:** the browser can send requests with `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` depending on the form configuration; the request `Content-Type` **does not have to be `text/html`** simply because the UI is written in HTML.

### HTML Parsers and Content Safety

Browser HTML parsers have markup error-recovery mechanisms, so a document missing closing tags may still render. That is no reason to skip validation or trust external input.

If user-supplied text is inserted into an HTML page, it must be escaped/encoded for the right context; assigning untrusted strings directly to `innerHTML` can lead to **cross-site scripting (XSS)**. For browser UIs, appropriate `Content-Security-Policy` and `X-Content-Type-Options: nosniff` headers can be added, though these headers do not replace safe data handling.

## 5. JSON: `application/json`

JSON is a compact structured data format, widely used between backends and frontends, mobile clients, and other services. A response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 42,
  "name": "Bình giữ nhiệt",
  "price": 129000,
  "currency": "VND",
  "inStock": true,
  "tags": ["gia dụng", "du lịch"],
  "discount": null
}
```

JSON has six fundamental value types:

| JSON type | Example | Notes |
|---|---|---|
| Object | `{"id":42}` | Collection of name–value pairs; property names are strings |
| Array | `["a","b"]` | Ordered sequence of elements |
| String | `"Xin chào"` | Text enclosed in double quotes |
| Number | `129000`, `3.5` | No separate integer/float types in JSON syntax |
| Boolean | `true`, `false` | Logical value, not a string |
| Null | `null` | Null value, distinct from the string `"null"` |

**A JSON object is not always the root structure.** A valid JSON document can be an array, string, number, boolean, or null, even though a specific API contract may require a top-level object.

### Easily Violated Syntax Rules

```json
{"name":"Bình giữ nhiệt","inStock":true}
```

Is valid JSON. The examples below are **invalid** according to standard JSON:

```javascript
// Single quotes and unquoted field name:
{name: 'Bình giữ nhiệt'}

// Trailing comma:
{"id": 42,}

// Comments inside a JSON document:
{"id": 42 /* product ID */}
```

When writing JSON, distinguish:

- `"42"` is a string, whereas `42` is a number.
- `"false"` is a string, whereas `false` is a boolean.
- `null` is a value, whereas **an absent property** is a different state.
- Object property order should not carry business semantics; element order in an array is meaningful.
- JSON guarantees **syntax** only; it does not validate that `price` must be positive, `currency` must be `VND`, or `id` exists. Those constraints belong to schema and business rules.

### Charset of JSON

When exchanging JSON between systems outside a closed ecosystem, RFC 8259 requires **UTF-8**. The `application/json` media type does not define a `charset` parameter, so the typical declaration is:

```http
Content-Type: application/json
```

with the body actually encoded in UTF-8. JSON emitted over the network should not contain a UTF-8 BOM. Do not just add `charset=utf-8` and assume the header converted the body bytes to UTF-8.

### Subtypes Using JSON Syntax

Some media types carry the `+json` suffix, for example:

```http
Content-Type: application/problem+json
```

The content can still be read by a JSON parser at the syntax layer, but it carries **semantics distinct from arbitrary JSON**. For instance, `application/problem+json` is used for structured error details per Problem Details. A client must validate the schema/contract of the specific subtype after the JSON parsing step.

## 6. XML: `application/xml` and `text/xml`

XML represents data as a tree of elements that can contain attributes, text content, nested elements, and namespaces. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<product xmlns="urn:example:catalog" id="42">
  <name>Bình giữ nhiệt</name>
  <price currency="VND">129000</price>
  <inStock>true</inStock>
</product>
```

Reading the content:

- `<product>` is the root element; `<name>`, `<price>`, and `<inStock>` are nested inside it.
- `id="42"` and `currency="VND"` are attributes.
- `xmlns="urn:example:catalog"` declares the default namespace. Namespaces distinguish element/attribute names that may share the same spelling but belong to different XML vocabularies.
- Data inside elements like `129000` and `true` is **text** as far as XML syntax is concerned; only when combined with a schema or application logic are numeric/boolean types determined.

XML can represent document content mixing text and markup, and fits systems with XML/XSD contracts, namespaces, or long-standing integration standards.

### Essential Differences from JSON

| Aspect | JSON | XML |
|---|---|---|
| Data organization | Object/array/primitive | Tree of elements/attributes/text |
| Primitive value types | Has number, boolean, null, string | Element/attribute values are typically text; typed via schema |
| Namespaces | No syntactic namespace mechanism equivalent to XML | Supports URI-based namespaces |
| Structural validation | Often uses JSON Schema or API contracts | Can use XSD/Relax NG/XML contracts |
| Document content mixing markup and text | Not the primary target | Supports mixed content |

For example, JSON has `"inStock":true` as a real boolean; XML has `<inStock>true</inStock>`, which is just text in XML syntax. The parser and schema determine how to convert it into a logical type.

### XML Rules to Remember

- XML element names are case-sensitive: `<Name>` and `<name>` are not the same name.
- XML must be **well-formed**: properly nested tags, properly closed tags, a single document element, validly quoted attributes.
- Special characters in content must be escaped, such as `&amp;` for `&` and `&lt;` for `<` when used as data characters.
- Element order can matter depending on the schema or integration contract.
- With XML, processors must follow XML's encoding rules combined with transport metadata; avoid conflicts between `Content-Type` and the prolog `encoding`.

**Parser security:** for XML received from external sources, configure the parser not to automatically load external entities, network resources, or unnecessary DTDs. If handled unsafely, XML can lead to **XML External Entity (XXE)** vulnerabilities or excessive resource consumption.

## 7. Same Resource, Four Representations

Suppose `GET /products/42` can provide multiple representations for the same product. The following examples illustrate the corresponding **bodies**; each response must declare the correct media type.

### Plain Text

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Vary: Accept

Bình giữ nhiệt
Giá: 129000 VND
Còn hàng
```

### HTML

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept

<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Sản phẩm 42</title></head>
  <body>
    <h1>Bình giữ nhiệt</h1>
    <p>Giá: 129000 VND</p>
    <p>Còn hàng</p>
  </body>
</html>
```

### JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"name":"Bình giữ nhiệt","price":129000,"currency":"VND","inStock":true}
```

### XML

```http
HTTP/1.1 200 OK
Content-Type: application/xml; charset=utf-8
Vary: Accept

<?xml version="1.0" encoding="UTF-8"?>
<product id="42">
  <name>Bình giữ nhiệt</name>
  <price currency="VND">129000</price>
  <inStock>true</inStock>
</product>
```

**Note:** these illustrate the capability to offer multiple representations, not that every API automatically supports all four. If a server supports only JSON, a client requesting XML will not cause the server to convert to XML automatically.

In the illustrative responses, `Vary: Accept` is useful when the server actually selects the representation based on `Accept`. It tells caches that the same URL can yield different results depending on the request's `Accept` header.

## 8. How Do `Content-Type` and `Accept` Work Together?

Two headers that are very often confused:

| Header | Who sends it? | Meaning |
|---|---|---|
| `Content-Type` in request | Client | What format is **the body I am sending**? |
| `Accept` in request | Client | What media types do I want for **the response I receive**? |
| `Content-Type` in response | Server | What format is **the body I am returning**? |

Example of sending JSON data and expecting HTML back:

```http
POST /preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: text/html

{"title":"Thông báo"}
```

If the endpoint supports it, the server can return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<h1>Thông báo</h1>
```

There is no contradiction: a JSON request and an HTML response are two separate directions of transfer.

### Media Ranges and Priority Order in `Accept`

```http
Accept: application/json;q=1.0, text/html;q=0.8, application/xml;q=0.5
```

The client indicates that JSON is preferred over HTML, then XML. `q` is the quality weight in the range `0`–`1`; `q=0` means the corresponding media range is unacceptable under the matching rules. When `q` is omitted, it defaults to `1`.

Values like `text/*` and `*/*` in `Accept` are **media ranges** with wildcards, not concrete formats for a body. When returning an actual response, the server should still declare a specific media type such as `text/html` or `application/json`.

If no representation satisfies the request, the server **may** return `406 Not Acceptable`; HTTP also allows a server to disregard the preferences in `Accept` in certain cases. Therefore, inspect the **actual response** instead of inferring solely from the request.

If the request body has a media type unsupported by the endpoint—for example, sending XML to an endpoint that only accepts JSON—the server may return **`415 Unsupported Media Type`**. `406` and `415` are issues on two opposite sides of communication.

### Content Negotiation Related to Caching

If a server supports both HTML and JSON at the same URL and selects based on `Accept`, consider:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt"}
```

`Vary: Accept` enables caches to recognize that requests with different `Accept` values may need different representations. If this is omitted in a shared cache, a client wanting JSON could mistakenly receive a previously cached HTML response. Caching eligibility also depends on `Cache-Control`, status code, and other headers.

## 9. Methods, Status Codes, Redirects, and Bodies: What Stays Constant?

Media types do not dictate methods or status codes:

- `GET` typically retrieves a representation to read; a `200 OK` response may contain text, HTML, JSON, or XML.
- `POST`/`PUT`/`PATCH` may carry a body in a format accepted by the endpoint. The method expresses operation semantics, whereas `Content-Type` states the body format.
- `201 Created` may return JSON describing the newly created resource; `Location` may point to the resource's URI.
- `400 Bad Request` or `404 Not Found` may carry an HTML page, a text snippet, or a JSON/XML error structure. **The status code is the success/failure signal**, not the format.
- `204 No Content` and `304 Not Modified` **have no message body**; responses to `HEAD` requests also contain no body. Do not attempt `JSON.parse` or `XML.parse` on a nonexistent body.

### Error Responses May Differ from the Expected Format

Suppose an application always expects JSON:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

However, a reverse proxy encounters an error and returns:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8

<html><body><h1>Bad Gateway</h1></body></html>
```

If the client calls the JSON parser right away without checking, an “unexpected token '<'” error can obscure the true cause, which is HTTP `502`. Check **status**, `Content-Type`, and the actual body before parsing data.

### Redirects Are Also HTTP Responses

Example:

```http
HTTP/1.1 302 Found
Location: /login
Content-Type: text/html; charset=utf-8

<p>Vui lòng đăng nhập.</p>
```

Redirect behavior is determined by **status `302` and `Location`**, not `Content-Type`. A client that automatically follows redirects may receive HTML at `/login` even when the original request targeted a JSON endpoint. When debugging “API returns HTML instead of JSON,” examine both the **redirect chain** and the final URL.

## 10. How Do Character Encoding and Compression Affect It?

Media type is only part of reading a body. For text, the receiver must also decode bytes:

```text
Received body bytes
    ↓ if Content-Encoding: gzip, decompress
Representation bytes
    ↓ decode characters per media type/charset and format rules
Unicode character string
    ↓ parse as text/plain, HTML, JSON, or XML
Application-meaningful values/document
```

Example:

```http
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
```

This is **UTF-8 encoded and gzip-compressed HTML**. `gzip` is not a charset, and `UTF-8` is not a compression algorithm.

Points to remember:

- For `text/plain` and `text/html`, declaring `charset=utf-8` when actually sending UTF-8 makes handling explicit for the receiver.
- For `application/json`, JSON exchanged across systems must use UTF-8 per RFC 8259; the `application/json` media type registration does not define `charset`.
- XML has its own encoding determination rules, which may use HTTP metadata and the `<?xml ... encoding="UTF-8"?>` declaration. Avoid conflicts between actual bytes and declarations.
- `Content-Length` (when applicable) counts **bytes**, not character count. Vietnamese in UTF-8 can use multiple bytes per code point.
- `Content-Language: vi` describes the content's natural language, not its media type or charset.

There is no single default charset mechanism to apply arbitrarily to every media type when `charset` is absent. Accurate decoding requires relying on the format specification, received metadata, and the integration contract.

## 11. Choosing a Format in Practice

Consider a few cases:

| Need | Often reasonable choice | Reason |
|---|---|---|
| Returning `OK` string to a simple monitoring tool | `text/plain` | Readable, minimal syntax |
| Serving a product page for human users | `text/html` | Supports markup and browser rendering |
| Providing product data to web/mobile apps | `application/json` | Compact structure, supports common data types |
| Integrating a service requiring XSD and namespaces | `application/xml` | Fits XML contract/schema |
| Returning structured errors per Problem Details | `application/problem+json` | Uses standardized semantics over JSON syntax |

This table reflects common practice, not protocol restrictions. A system can certainly use XML for an API or HTML for error details if the contract requires it.

### Selection Criteria

1. **Who is the receiver?** A human reader in a browser, a program calling an API, or an integration system using an industry standard?
2. **Is typed structure needed?** JSON supports number/boolean/null directly; XML can pair with schemas; `text/plain` lacks a universal schema.
3. **Are complex documents and markup needed?** HTML for browser rendering; XML supports document structures and namespaces.
4. **What is the existing compatibility?** Sender and receiver must agree on media type, encoding, schema, and contract version.
5. **Security and processing performance?** No format is immune to input risks; configure parsers properly, enforce size limits, and validate data.

Do not decide solely based on payload size. JSON is often more compact than XML in many cases, but data structure, field names, whitespace, compression, and contracts can make actual outcomes vary.

## 12. Hands-On with HTTP and `curl`

The `api.example.test` URLs are illustrative addresses for reading syntax; they are not real servers to call.

### Receiving JSON

```bash
curl -i 'https://api.example.test/products/42' \
  -H 'Accept: application/json'
```

Observe the status code, `Content-Type`, and body. If the server returns `application/json`, the client can parse JSON and validate the structure against the API contract.

### Receiving HTML

```bash
curl -i 'https://api.example.test/products/42' \
  -H 'Accept: text/html'
```

If the endpoint supports HTML, the response can contain a `text/html` document. The same URL can yield a different representation; `Vary: Accept` should be considered when caching is involved.

### Receiving XML

```bash
curl -i 'https://api.example.test/products/42' \
  -H 'Accept: application/xml'
```

If supported by the server, verify the media type and parse XML with a securely configured XML parser. Do not assume XML solely because the request sent `Accept: application/xml`.

### Sending JSON

```bash
curl -i 'https://api.example.test/products' \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Bình giữ nhiệt","price":129000}'
```

In this request:

- `Content-Type` describes the body you are sending.
- `Accept` describes the desired response media type.
- `--data-binary` sends the exact bytes of the argument. With Vietnamese characters, the sending environment must still encode the data properly as UTF-8.
- `-i` displays response headers; curl flags do not turn a server into a JSON-supporting endpoint if the server does not support it.

### Checking Redirects

```bash
curl -i 'https://api.example.test/products/42'
```

```bash
curl -i -L 'https://api.example.test/products/42'
```

The first command shows the initial response. `-L` lets curl follow redirects; comparing the two calls can reveal an HTML login page appearing after a redirect. With real endpoints, inspect authentication requirements and protect credentials.

### Debugging Workflow When the Client Receives the Wrong Format

1. Inspect **URL, method, and status code** of the final response and any intermediate redirect responses.
2. Read the **actual** `Content-Type` of the response; do not guess from the URL or the `Accept` header sent.
3. If `Content-Encoding` is present, verify whether the tool has already decompressed the response.
4. Decode characters appropriately and **choose the right parser**: text reader, HTML parser, JSON parser, or XML parser.
5. Check syntax first; only then validate schema and business values.
6. If the server returns `406`, `415`, `400`, or `5xx`, read the error body according to **the returned media type**, as proxy error pages may differ from the API's normal format.
7. When a URL has multiple representations and caching, inspect `Vary: Accept` along with other cache headers.

## 13. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| JSON parser reports `<` at start | Response is HTML (error page, redirect to login, reverse proxy) | Check status, final URL, `Content-Type`, and raw body |
| JSON parser fails on trailing comma | Malformed JSON syntax | Fix the JSON document; do not parse as a JavaScript object literal |
| XML parser reports unclosed tag | Non-well-formed XML | Locate the error; fix markup or escaped data |
| Vietnamese text is garbled | Header charset and bytes mismatch; wrong decoding | Verify source encoding, bytes, and charset/format rules |
| API returns `415` when sending XML | Endpoint does not support the request's media type | Change both `Content-Type` and body to match the contract, not just the header |
| API returns `406` when requesting XML | Server has no acceptable XML representation | Choose a server-supported format or update the contract |
| Client tries to parse a `204` response | HTTP `204` has no body | Handle bodyless statuses separately |
| Numeric XML data becomes a string | XML values are text unless interpreted via schema | Convert types based on schema/contract |
| Browser renders user data as HTML | Untrusted content inserted into HTML in the wrong context | Escape in context; avoid unsafe `innerHTML` |
| XML parser reads unexpected files or URLs | Unsafe external entities/DTDs allowed | Restrict entity resolution and DTD/external resources as needed |

### A Complete Response Must Be Validated Across Multiple Layers

For example, suppose an application receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"price":"một trăm nghìn"}
```

This may be **syntactically valid JSON** yet **fail schema validation** if the API requires `price` to be a number. Conversely:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

{"price":100000}
```

The body looks like JSON, but the server **declared plain text**. A program should not silently treat it as JSON merely because of the `{` character. If the contract truly requires JSON, this is an inconsistency between headers, body, or server configuration that must be fixed explicitly.

## 14. Knowledge Self-Check

**Question 1.** The server returns `Content-Type: text/plain; charset=utf-8` with body `<h1>Hello</h1>`. In which format should the client interpret the content?

**Answer:** `text/plain`. The string `<h1>Hello</h1>` is plain text, not an HTML document per the declared media type.

**Question 2.** The client sends `Accept: application/xml` but the server returns `Content-Type: application/json`. Can it invoke the XML parser directly?

**Answer:** No. `Accept` only expresses a preference. Inspect the actual response; if the contract requires XML, handle it as the server failing to meet the requirement or negotiation being misconfigured.

**Question 3.** Do JSON `{"active":"true"}` and `{"active":true}` have the same data type?

**Answer:** No. `"true"` is a string, whereas `true` is a boolean. Validate the schema after parsing to catch data type mismatches.

**Question 4.** Can XML `<price currency="VND">129000</price>` be parsed directly into the number `129000` from XML syntax alone?

**Answer:** An XML parser reads the content as text; the application or schema determines how to interpret it as a number.

**Question 5.** The client is redirected to an HTML login page after calling a JSON API. Is this bug in the JSON parser or in the HTTP communication flow?

**Answer:** The JSON parser is only reporting that it cannot parse an HTML body as JSON. Investigate redirects, authentication, status, and `Content-Type`. The root cause lies in the HTTP/application flow returning a representation different from the expected contract.

**Question 6.** A URL returns HTML when `Accept: text/html` and JSON when `Accept: application/json`. Which response header helps caches distinguish the two variants?

**Answer:** `Vary: Accept`. This still needs to be combined with the relevant caching rules.

## Key Takeaways

- **`text/plain`** is plain text; **`text/html`** is markup for browsers to render.
- **`application/json`** represents structured data with string, number, boolean, null, object, and array.
- **`application/xml`** represents an XML tree with elements, attributes, text, and namespaces; additional data typing usually comes from a schema.
- **`Content-Type` describes the actual body**; **`Accept` describes the desired response format**. Headers do not automatically convert bytes or body syntax.
- When debugging, inspect **status, final URL, actual headers, and actual body**, identify the encoding, pick the right parser, and only then validate schema and business rules.

### References

- [RFC 9110 — HTTP Semantics: representation, Content-Type, Accept, status code](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Vary and caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7303 — XML Media Types](https://www.rfc-editor.org/rfc/rfc7303.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [WHATWG HTML Standard](https://html.spec.whatwg.org/multipage/)
- [W3C Extensible Markup Language (XML) 1.0](https://www.w3.org/TR/xml/)
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml)
