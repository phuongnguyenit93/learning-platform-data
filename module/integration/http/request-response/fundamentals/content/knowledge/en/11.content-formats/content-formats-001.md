# Media Types and How to Read type/subtype and Parameters

Along the HTTP request–response journey, the URL identifies the resource, the method expresses the operation, the status code reports the outcome, and the **media type** describes **the representation format of the content** sent in the message. Thanks to this information, the client and server know whether to interpret the body bytes as JSON, HTML, plain text, an image, or multipart data.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The focus is on accurately reading `type/subtype` and the parameters in `Content-Type`, while connecting them to `Accept`, request–response handling, content negotiation, and common transport errors.

## 1. What Question Does a Media Type Answer?

An HTTP body is fundamentally a sequence of bytes. Looking at the bytes alone is not enough to determine the meaning of the content with certainty. For example, the string `{"ok":true}` could be a JSON document or just a piece of text that the user wants to store verbatim. The media type provides the context for the receiver to choose the appropriate way to process it.

A media type typically appears in the `Content-Type` header:

```http
Content-Type: application/json
```

This line states that **the content portion of the message** is represented as JSON. It does not state which method the request used, whether the response succeeded or failed, whether the content is compressed, nor does it guarantee that the body is valid JSON.

Both directions of communication use `Content-Type`:

- **Request:** the client tells the server the format of the data it is sending, for example `application/json` when calling an API to create an order.
- **Response:** the server tells the client the format of the returned data, for example `text/html` for a web page or `application/problem+json` for error details in a standard structure.

Do not infer the media type from the URL extension. An endpoint `/users.json` can still return HTML in an error case; an endpoint `/users` can perfectly well return JSON. You need to inspect the actual header and check the received content.

## 2. Syntax: `type/subtype` and Parameters

The general form of a media type is:

```text
type/subtype; parameter-name=parameter-value; another=value
└─┬─┘ └──┬──┘   └────────────┬─────────────┘
  │      │                    └─ Additional parameter (optional)
  │      └─ Specific format within the group
  └─ Top-level media group
```

Example:

```http
Content-Type: text/html; charset=UTF-8
```

| Component | Value | Interpretation |
|---|---|---|
| Header field | `Content-Type` | Header describing the content representation format |
| Type | `text` | Textual content group |
| Subtype | `html` | Content is an HTML document |
| Parameter name | `charset` | Declares the character encoding for this content type |
| Parameter value | `UTF-8` | Characters are encoded using UTF-8 |

The `/` separates the type from the subtype; the `;` separates the parameters. The `type/subtype` part is mandatory when declaring a media type; parameters are present only if the definition of that media type requires or allows them.

You can read it in three steps:

1. Identify the **`type/subtype` pair** before the first semicolon outside a double-quoted string.
2. Read each `name=value` parameter following it, taking quotation marks into account.
3. Look up the meaning of the parameter according to **the specification of the corresponding media type**; do not assume every subtype understands the same parameters.

### Easily Confused Syntax Rules

- Type, subtype, and **parameter names** are case-insensitive in media type syntax: `Application/JSON` and `application/json` refer to the same media type.
- **Parameter values** may be case-sensitive depending on each parameter's specification. With `charset=UTF-8`, the charset name `UTF-8` is case-insensitive; do not apply that assumption to every other value.
- A value can be a token or a quoted-string: both `charset=UTF-8` and `charset="UTF-8"` can be read. When a value contains special characters, double quotes may be required.
- A parameter name must not appear twice in the same media type; for example, `text/plain; charset=UTF-8; charset=ISO-8859-1` is an invalid declaration.
- Do not split parameters blindly with `split(";")`: a semicolon can appear **inside** a quoted value, as illustrated in the syntax example `application/example; note="a;b"`. A proper parser must recognize quotes and escape characters.

Wildcards like `*` or `*/*` typically appear in a **media range** of `Accept`, not as a concrete media type to attach to a body in `Content-Type`.

## 3. Common `type/subtype` Values

| Media type | Typical content carried | Handling notes |
|---|---|---|
| `text/plain` | Plain text | Pay attention to `charset` if content contains characters |
| `text/html` | HTML document | Browsers can render it as a page |
| `text/css` | CSS stylesheet | Used when loading CSS resources |
| `text/csv` | Comma-separated tabular data | Column/escaping conventions also depend on the CSV format and data contract |
| `application/json` | JSON data | Parse JSON syntax first, then validate schema/semantics |
| `application/problem+json` | Error details per Problem Details | Still JSON syntax, but has its own structure and meaning |
| `application/xml` | XML document | Use an XML parser and apply appropriate security rules |
| `application/pdf` | PDF document | Do not interpret as text/HTML |
| `application/octet-stream` | Generic binary bytes | Does not assert a specific file format |
| `image/png`, `image/jpeg`, `image/svg+xml` | Images | Different subtypes have different decoders and security risks |
| `audio/mpeg`, `video/mp4` | Audio, video | Media type does not replace detailed codec/container inspection |
| `application/x-www-form-urlencoded` | Key–value form data | Decode percent-encoding and `+` for spaces |
| `multipart/form-data` | Multipart form, may contain files | Requires the `boundary` parameter to separate parts |

Common **top-level types** include `text`, `application`, `image`, `audio`, `video`, `multipart`, and `message`. The subtype determines the detailed format within each group. Registered types and subtypes are managed in the **IANA Media Types Registry**.

### Reading Subtypes with `+json` or `+xml` Suffixes

Besides familiar subtype names, HTTP also has **structured syntax suffixes** such as `+json` and `+xml`:

```http
Content-Type: application/problem+json
Content-Type: image/svg+xml
```

- `application/problem+json` represents data using JSON syntax while using the Problem Details structure. You can use a JSON parser to read the syntax, but you still need to handle the fields according to the Problem Details standard.
- `image/svg+xml` belongs to the image group and uses XML syntax to represent SVG.
- An example name like `application/vnd.example.order+json` illustrates a vendor-specific subtype with the `+json` suffix. The suffix identifies the general syntax; the part before the suffix describes the specialized semantics.

**Do not strip the subtype part before the `+` sign** and treat all data as having the same schema. `application/json` and `application/problem+json` can both be read by a JSON parser, yet they do not share the same data contract.

## 4. What Do Media Type Parameters Mean?

### `charset`: Character Encoding

```http
Content-Type: text/plain; charset=utf-8
```

`charset` indicates how to decode bytes into characters when the media type supports this parameter. If Vietnamese text is sent in UTF-8 but the receiver uses the wrong character encoding, the characters may display incorrectly.

Not every media type defines a `charset` parameter. In particular, the registration of `application/json` in RFC 8259 **does not define a `charset` parameter**; JSON exchanged between systems outside a closed ecosystem must be UTF-8 encoded. Therefore, you should send:

```http
Content-Type: application/json
```

and encode the body as UTF-8. Do not treat `charset=UTF-8` as a mandatory parameter for JSON or expect it to fix an improperly encoded JSON body.

### `boundary`: Delimiter for Multipart Parts

```http
Content-Type: multipart/form-data; boundary=upload123
```

`boundary` is the string that marks the start and end of parts in multipart content. The receiver must use the exact declared value to split the body. If the header says `boundary=upload123` while the body uses `--different`, the server usually cannot separate the fields and may report an invalid request.

For `multipart/form-data`, the `boundary` parameter is required. Its value may need to be enclosed in quotes depending on the characters used.

### Other Parameters

There is no universal rule that `version=2`, `profile=...`, or `format=...` is understood by every media type. The meaning and validity of parameters depend on **the subtype specification or the API contract**. To change a format or version, refer to the documentation of the specific media type or API.

## 5. Reading a Real Request–Response

A concise example of an API that accepts and returns JSON data. Here `Content-Length` is set for the illustrative ASCII body:

```http
POST /notes HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 17

{"title":"Hello"}
```

The server returns:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /notes/42
Content-Length: 25

{"id":42,"title":"Hello"}
```

Reading step by step:

1. `POST /notes` indicates the client is sending a request to create a note; that is **method/URL semantics**, independent of the media type.
2. The **request** `Content-Type: application/json` indicates the body sent by the client should be read as JSON.
3. `Accept: application/json` is **the client's preference** for the response format.
4. `201 Created` is the success outcome of the resource creation operation; it does not determine what format the body is in.
5. The **response** `Content-Type: application/json` indicates the body returned by the server is JSON.

Even though both sides use `application/json`, the request and response can still have different data structures. Validating the schema, required fields, data types, and business rules is a separate step after parsing JSON.

## 6. How Does `Content-Type` Differ from `Accept`?

This is the most important distinction when debugging APIs:

| Header | Typical sender | Question it answers |
|---|---|---|
| `Content-Type` | Both request and response | What format is **the body being sent**? |
| `Accept` | Client in request | Which formats are wanted for **the response**? |
| `Accept-Encoding` | Client in request | Which content codings/compression can be received, such as `gzip`? |
| `Content-Encoding` | Content sender | Which encoding/compression has been applied to the content, such as `gzip`? |

For example, a client sending JSON while wanting an HTML response can be expressed directly with:

```http
Content-Type: application/json
Accept: text/html
```

Whether the server supports this combination is another matter. Neither header automatically converts the content.

### `Accept` Uses Media Ranges and `q` Weights

```http
Accept: application/json;q=0.9, text/html;q=0.5, */*;q=0.1
```

This header states that the client prefers JSON over HTML and can accept other media types with lower priority.

- `application/json` matches one exact media type.
- `text/*` accepts subtypes within the `text` group.
- `*/*` accepts any media type according to media range syntax.
- `q` is the quality weight in `Accept`, from `0` to `1`; omitting `q` defaults to `1`. `q=0` means the corresponding media range is not acceptable, subject to specific matching rules.

When selecting a response, the server must consider supported capabilities, priority, specificity of the media range, and relevant parameters. **`q` is not a parameter describing the body in `Content-Type`**; writing `Content-Type: application/json;q=0.9` to express priority is a misuse.

If a URL can return different content forms depending on the `Accept` header, the server typically needs to return `Vary: Accept` so caches can distinguish the corresponding variants.

## 7. Two Form Body Types to Recognize

### URL-Encoded Form

```http
Content-Type: application/x-www-form-urlencoded

name=Minh+An&city=H%C3%A0+N%E1%BB%99i
```

After decoding according to form rules, the content corresponds to `name = "Minh An"` and `city = "Hà Nội"`. `&` separates key–value pairs, `=` separates a key from its value, `%HH` sequences represent percent-encoded bytes, and `+` in this form encoding represents a space.

Do not arbitrarily apply the `+`-to-space rule to every URI or every body format; that is semantics specific to URL-encoded form data.

### Multipart Form

Example of a form containing a description and a text file. In a real message, multipart lines are separated by CRLF (the example below uses line breaks for readability):

```http
Content-Type: multipart/form-data; boundary=upload123

--upload123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Báo cáo
--upload123
Content-Disposition: form-data; name="file"; filename="note.txt"
Content-Type: text/plain

hello
--upload123--
```

Key points to note:

- The `boundary=upload123` value in the header matches the `--upload123` separator lines in the body.
- The final line `--upload123--` marks the end of all parts.
- Each part can have its own headers such as `Content-Disposition` and `Content-Type`.
- The `Content-Type` of the **entire request** is `multipart/form-data`; the `Content-Type` inside a part applies only to **that part**.
- When using a browser's `FormData` or an HTTP library, it is usually best to let the library generate the `boundary` and appropriate header; manually setting `multipart/form-data` without `boundary` easily causes errors.

## 8. Media Type Is Not Everything About a Body

Several other attributes are easily confused with `Content-Type`:

| Attribute | Related header/concept | Distinction |
|---|---|---|
| Content format | `Content-Type: application/json` | Content is interpreted as JSON |
| Character encoding | `charset` (if defined by the media type) | Converts bytes into characters |
| Content compression | `Content-Encoding: gzip` | Must decompress before reading the representation in its original form |
| Natural language | `Content-Language: vi` | Indicates the language of the content, not the charset |
| Transport/framing | `Content-Length`, `Transfer-Encoding` in HTTP/1.1 | Determines how the body is delimited on the wire, not JSON/HTML |
| Suggested download filename | `Content-Disposition: attachment; filename="report.pdf"` | Presentation/download handling, does not replace media type |

Example:

```http
Content-Type: application/json
Content-Encoding: gzip
```

This is still **a JSON document**, but the representation bytes have been gzip-compressed. The receiver processes the content coding first and then parses JSON. Conversely, `application/gzip` is a media type for a gzip file: the two declarations have different meanings.

Across HTTP/1.1, HTTP/2, and HTTP/3, the meaning of `Content-Type` remains describing the representation format. Differences in frames, connections, or header transmission across protocol versions do not turn JSON into a different media type.

## 9. Error Scenarios and Troubleshooting

| Symptom | Possible media-type relation | How to check |
|---|---|---|
| `415 Unsupported Media Type` | Server does not support the request's `Content-Type` or content coding | Check endpoint requirements, actual headers, and sent byte format |
| `406 Not Acceptable` | Server has no response variant matching `Accept` under its negotiation rules | Relax `Accept` or choose a format the server supports |
| `400 Bad Request` when sending JSON | Invalid JSON syntax, body/parser mismatch, or multipart missing boundary | Check both headers and raw body; 400 alone does not prove wrong media type |
| JSON parser throws error when client reads response | Actual response may be HTML/plain text, empty, or malformed JSON | Check status, `Content-Type`, and body before calling the JSON parser |
| Vietnamese text becomes garbled characters | Wrong byte encoding or character decoding | Check actual bytes and the media type's charset rules |
| Upload missing fields/files | `boundary` header does not match multipart body or part constructed wrongly | Inspect raw request or let the HTTP library build multipart |

**415** refers to a request format unsupported by the server; **406** typically refers to the response format requested by the client. These two codes do not swap roles. In addition, a server may ignore `Accept` in some cases instead of returning `406`, so always inspect the actual response.

A `204 No Content` response carries no response body. For a `HEAD` request, the server sends no body even though the headers may still describe the corresponding representation of a `GET` request. Thus, you cannot conclude a body exists merely from the presence of `Content-Type`.

### Safety When Processing Content

- Do not assume that a correct header guarantees a valid body. Parse, limit size, and validate data against a schema after receipt.
- When a server returns user-uploaded content, configure an appropriate media type and consider `X-Content-Type-Options: nosniff` to restrict browsers from sniffing the content type in protected contexts.
- Do not automatically render untrusted data as HTML just because its string looks like markup; rendering HTML or SVG can create risks of executing unwanted content.

## 10. Step-by-Step Header Inspection Workflow for Debugging

Suppose an API returns an unexpected response; inspect in this order:

1. Check the **status code** and method; determine whether a body should actually be present.
2. Read the **response** `Content-Type`; extract the exact `type/subtype` and each parameter.
3. Read `Content-Encoding` if present; ensure the data has been properly decompressed.
4. Identify the corresponding parser: JSON, HTML, XML, multipart, text, binary…
5. Inspect the request `Accept` and response `Vary` if the server supports multiple representations.
6. If there is an error, compare **the headers actually sent**, the actual byte content, and the API's requirements. Tools often add or modify headers automatically, especially when sending forms.

Example command to inspect an API (replace the illustrative URL with an actual endpoint):

```bash
curl -i 'https://api.example.test/notes' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"Hello"}'
```

`-i` displays the response headers together with the body. When using a browser, open **Developer Tools → Network → select the request → Headers/Payload/Response** to inspect both directions. Note that browsers or libraries may automatically decompress/decode before display, so what you see may not match the bytes on the wire.

## 11. Self-Check on Reading Media Types

**Scenario A**

```http
Content-Type: TEXT/HTML; Charset="utf-8"
```

This is UTF-8 encoded HTML. Uppercase `TEXT/HTML` and `Charset` do not change the meaning.

**Scenario B**

```http
Accept: application/json
Content-Type: text/plain; charset=utf-8
```

If both headers are in **one request**, the client wants a JSON response but is sending a plain-text body. Do not assume the request body is JSON just because `Accept` contains `application/json`.

**Scenario C**

```http
Content-Type: multipart/form-data; boundary="abc123"
```

The body must use `--abc123` separator lines for parts and `--abc123--` to terminate. The quotes belong to the value declaration syntax, not part of the boundary when matching.

**Scenario D**

```http
Content-Type: application/problem+json
```

The body has JSON syntax and carries Problem Details semantics. The JSON parser is only the first step; the application must read the error fields according to this format's contract.

## Key Takeaways

**`Content-Type` describes the content being sent; `Accept` describes the desired response type.** Within `Content-Type`, the `type/subtype` pair identifies the primary format, while parameters add details defined specifically for that format. When encountering HTTP integration errors, inspect **both actual headers and the actual body**, distinguish format from charset, compression, and framing, and validate data syntax before business processing.

### References

- [RFC 9110 — HTTP Semantics: Content-Type and Accept](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 6839 — Structured Syntax Suffixes](https://www.rfc-editor.org/rfc/rfc6839.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml)
