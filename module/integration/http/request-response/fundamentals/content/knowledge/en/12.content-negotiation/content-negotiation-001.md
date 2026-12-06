# Content Negotiation and the Need for Multiple Representations

## Lesson Objectives

After this lesson, you will be able to:

- Explain why **an HTTP resource** can have **multiple different representations** while still using the same URI.
- Distinguish between resource, representation, data format, language, and content encoding.
- Read negotiation request headers (`Accept`, `Accept-Language`, `Accept-Encoding`) and headers describing the selected representation (`Content-Type`, `Content-Language`, `Content-Encoding`).
- Understand how the server selects a representation, how the client verifies the result, and the meanings of `406 Not Acceptable` and `415 Unsupported Media Type`.
- Recognize the role of `Vary` for caching when multiple variants share the same URI.

This article is part of the **HTTP request–response** journey: the client sends a request, the server chooses how to reply, and then the client interprets the response based on status code, headers, and body. Content negotiation is part of choosing the **appropriate response body** in that journey.

## 1. Why Are Multiple Representations Needed?

Suppose a system has a lesson at:

`https://learn.example.test/lessons/42`

The same lesson 42 can be used in different ways:

- **A browser** needs HTML to display the page.
- **A mobile app** needs JSON to retrieve data and build its own UI.
- **Vietnamese users** want Vietnamese content, while other users want English.
- **Clients supporting compression** want to receive compressed data to reduce transfer size.

All of the requests above can relate to the **same logical resource**: lesson 42. The difference is the **representation of the resource** that the client receives.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Resource** | Entity or information identified by a URI; not identical to a specific file or byte sequence | Lesson 42 |
| **Representation** | Data along with metadata expressing the state of a resource at a point in time | Lesson content in Vietnamese JSON |
| **Media type** | Data format type of the representation | `application/json`, `text/html` |
| **Language** | Language of the content intended for the reader | `vi`, `en` |
| **Content coding** | How the representation data is encoded/compressed during transmission | `gzip`, `br`, or uncompressed |
| **Variant** | A specific representation choice among the options provided by the server | English HTML, Vietnamese JSON |

For example, the server can prepare the following variants for the **same URI**:

| Variant | Media type | Language | Purpose |
| --- | --- | --- | --- |
| A | `text/html` | `vi` | Vietnamese page in the browser |
| B | `text/html` | `en` | English page in the browser |
| C | `application/json` | `vi` | Data for an app using Vietnamese |
| D | `application/json` | `en` | Data for an app using English |

Each variant can also be sent uncompressed or `gzip`-compressed, if supported by the server. **Multiple representations do not mean multiple resources**: content, presentation, language, or encoding can differ while the resource identity remains the same.

A resource is also **not required** to have multiple representations. An API that only provides JSON can still use HTTP completely validly. Content negotiation is useful when the server actually has choices to serve multiple types of clients.

## 2. What Is Content Negotiation?

**Content negotiation** is the mechanism that uses information in an HTTP request and the server's capabilities to select an appropriate representation for an HTTP response. The most common case is the server reading headers expressing the client's preferences and then choosing a response.

The idea is:

1. The client indicates which formats, languages, or encodings it **can receive**, possibly along with priority levels.
2. The server compares those preferences with **actually available representations** and application policies.
3. The server sends a response with the **selected representation**, or an appropriate response when the request cannot be satisfied.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: GET /lessons/42 + Accept / Accept-Language
    Note over S: Evaluate available variants<br/>and client preferences
    S-->>C: 200 OK + Content-Type / Content-Language + body
    Note over C: Read response metadata<br/>and process body in the right format
```

The important point: **`Accept` is what the client wants; `Content-Type` is the format the server actually sent.** The client must always read the response instead of assuming the server definitely chose the highest-priority option.

### Distinguishing Request Direction and Response Direction

| Header | Typical Sender | Question the Header Answers |
| --- | --- | --- |
| `Accept` | Client in request | Which media types can I receive? |
| `Accept-Language` | Client in request | Which language do I prefer for the content? |
| `Accept-Encoding` | Client in request | Which content codings do I understand? |
| `Content-Type` | Server in response | What media type does this body actually have? |
| `Content-Language` | Server in response | Which language audience is this content intended for? |
| `Content-Encoding` | Server in response | How has the representation data been encoded/compressed? |
| `Vary` | Server in response | Which request headers influenced representation selection, so caches can distinguish them? |

The `Content-*` headers can also appear in a **request with a body**, to describe the data the client is sending up. They are not response-only headers.

## 3. Reading a Request–Response Negotiation Round

The example below uses a **hypothetical server** at `learn.example.test`; these are illustrative HTTP messages, not a public endpoint to call directly.

The client wants JSON, prefers Vietnamese, and requests uncompressed content:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json, text/html;q=0.6
Accept-Language: vi, en;q=0.7
Accept-Encoding: identity
```

The server has Vietnamese JSON so it chooses that variant:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language, Accept-Encoding

{
  "id": 42,
  "title": "Hành trình HTTP",
  "summary": "Từ request đến response"
}
```

Reading the response in order:

- `200 OK`: the request was processed successfully.
- `Content-Type: application/json`: the body is JSON; the application needs to parse the data as JSON.
- `Content-Language: vi`: this representation contains Vietnamese content.
- `Vary: Accept, Accept-Language, Accept-Encoding`: for this hypothetical server, variant selection may depend on all three request headers; caches need to check them before reusing the response.
- No `Content-Encoding`: this example sends uncompressed JSON according to the `identity` choice.

Another client requests English HTML via the **same URI**:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
Accept-Language: en
Accept-Encoding: identity
```

The server might return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Vary: Accept, Accept-Language, Accept-Encoding

<!doctype html>
<html lang="en">
  <head><title>HTTP Journey</title></head>
  <body><h1>HTTP Journey</h1></body>
</html>
```

**The URI and HTTP method do not change**, but the response body differs due to different negotiation headers. The example is presented as readable HTTP/1.1 messages; in HTTP/2 and HTTP/3, headers and content are transmitted using their own framing mechanisms, while the negotiation semantics remain similar.

## 4. Three Common Dimensions of Negotiation

### 4.1. Content Format with `Accept`

`Accept` declares the media types that the client accepts in the response.

```http
Accept: application/json
```

The client only announces the ability to receive JSON. If the client accepts multiple options:

```http
Accept: application/json;q=1.0, text/html;q=0.7, */*;q=0.1
```

- `application/json;q=1.0`: JSON has high priority.
- `text/html;q=0.7`: HTML is also accepted but with lower priority.
- `*/*;q=0.1`: accepts other media types with low priority.
- Patterns like `text/*` can be used to indicate a group of media types.

The **`q` (quality value)** ranges from `0` to `1`; if `q` is omitted, the default is `1`. `q=0` means that type is **not acceptable** within its matching scope. Specificity of the media type pattern also affects how priority is determined: you cannot simply take all items, sort by `q`, and ignore `text/*` and more specific items.

**Note:** `q` expresses client preference, not a command forcing the server to choose one exact representation. The server also considers available variants, data generation capabilities, application policies, and implementation factors. If a request lacks `Accept`, you should not automatically infer that the client only accepts JSON or only HTML; under HTTP semantics, the client has not stated any media type restriction via that header.

### 4.2. Language with `Accept-Language`

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

The client prefers regional Vietnamese `vi-VN`, followed by Vietnamese in general, then English. The server can use language tag matching and application fallback rules to select appropriate content. `Content-Language` describes the language of the sent representation, for example:

```http
Content-Language: vi
```

`Accept-Language` must not be understood as an automatic translation instruction: the server must **already have or be able to generate** the corresponding content. A request preferring `ja` can still receive a Vietnamese or English response according to fallback policy; the client must not assume the sent language will always be satisfied. For interfaces needing a stable language, the system can combine explicit user language selection (e.g., `/vi/...` paths) with HTTP negotiation.

### 4.3. Encoding/Compression with `Accept-Encoding`

```http
Accept-Encoding: br, gzip;q=0.8, identity;q=0.5
```

The client understands Brotli (`br`), gzip, and uncompressed data (`identity`). If the server chooses gzip, the response has:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[body is gzip-compressed bytes]
```

In this example, the body is **no longer plain-text JSON readable directly on the wire**; the client decodes gzip before parsing JSON. `Content-Type` still refers to the media type of the content after decoding the content coding.

Distinguish between:

- **`Content-Type`**: what format the data is in (e.g., JSON, HTML).
- **`Content-Encoding`**: how the representation data is compressed/encoded (e.g., gzip).
- **`Transfer-Encoding`**: the transport/framing mechanism of the message in HTTP/1.1, such as `chunked`; it does not replace `Content-Encoding`.

Just having `Accept-Encoding: gzip` does not mean the server must compress: the actual choice also depends on size, data type, configuration, and server capability. If `Accept-Encoding` is missing, do not simply infer that the client only supports `identity`; HTTP rules regarding content coding acceptance when the header is absent should be applied properly. For a specific client or library, check how it automatically decompresses before manually processing the body.

## 5. How Does the Server Select a Representation?

HTTP defines the meaning of negotiation fields; **it does not require every server to use a single ranking algorithm**. A simple implementation flow might be:

1. **Identify the resource** from URI and method, e.g., `GET /lessons/42`.
2. **List available variants**: JSON/HTML, Vietnamese/English, compressed or uncompressed.
3. **Read preferences** in `Accept`, `Accept-Language`, and `Accept-Encoding`; consider `q`, wildcards, specificity, and compatibility.
4. **Select a variant** according to the API contract and fallback policy; when options are tied, the server can apply its own priority order.
5. **Return accurate metadata** for the chosen variant and `Vary` corresponding to the request headers that actually determined that choice.
6. **Handle the case where no suitable option exists** with an appropriate response.

For example, the server supports the four variants A–D from section 1. The client requests:

```http
Accept: application/json;q=0.9, text/html;q=0.5
Accept-Language: vi;q=0.9, en;q=0.4
```

If Vietnamese JSON is available, the server **has reason to prefer** variant C. However, multiplying `q` values across multiple headers should not be treated as a mandatory HTTP standard formula: how preferences are combined and variants selected is an implementation decision.

### Proactive and Reactive Negotiation

There are two common ways to organize negotiation in HTTP theory:

| Mechanism | How It Works | Points to Note |
| --- | --- | --- |
| **Proactive / server-driven** | Client sends preference information; server selects one representation itself and returns the response | Commonly used with `Accept*`; must handle caching properly with `Vary` |
| **Reactive / agent-driven** | Server informs client of the options; client chooses and sends a subsequent request | Can use a page/links listing versions, or `300 Multiple Choices` in some designs; there is no single presentation of choices implemented uniformly across all clients |

An application can also provide dedicated URIs such as `/lessons/42.json` or `/vi/lessons/42`. This is **explicit representation selection via URI**, which can supplement header-based negotiation; which design fits best depends on navigation, bookmarking, caching, and API contract needs.

## 6. When Do You Encounter 200, 406, 415?

These three status codes are easy to confuse in formatting scenarios:

| Situation | Typical Result | Explanation |
| --- | --- | --- |
| `GET` sends `Accept: application/json` and server has JSON | `200 OK` | A representation satisfying the request exists |
| `GET` only accepts XML but server only has JSON/HTML | Possibly `406 Not Acceptable` | Server has no representation considered acceptable per the request |
| `POST` sends XML body but endpoint only accepts JSON | `415 Unsupported Media Type` | **The request data format** is not supported by the endpoint |
| `GET` prefers Japanese but server only has Vietnamese | May return `200` with a fallback language | Language preference does not guarantee a matching translation exists |
| Resource URI does not exist | `404 Not Found` | Resource identification error, not a representation negotiation error |

For example, the client requests an XML response:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

If the server does not support XML, the server **can** return:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"title":"Not Acceptable","detail":"No XML representation is available."}
```

`406` is a signal related to the **response representation**. Under HTTP semantics, a server in some cases may also ignore preferences in `Accept` and send a default representation; each API's contract should clearly specify the behavior. The illustrative error body above does not necessarily have to be in the format the client requested, because the purpose of the response is to report an error that a suitable representation could not be chosen.

Conversely, when the client **sends data up**:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

If the endpoint only processes JSON as a request body, the server may return `415 Unsupported Media Type`. `Accept: application/json` only says the client wants a JSON **response**; it does not turn the **request**'s XML body into JSON.

**Rule of thumb:** `Accept` relates to what the client wants to **receive back**; `Content-Type` in a request describes what the client **sends up**. Therefore `406` and `415` typically handle two different directions of the same HTTP communication.

## 7. `Vary`: A Mandatory Consideration When Caching Is Involved

Negotiation introduces a challenge: the **same URI** can return **different bodies**. HTTP caches need to know when a stored response can be reused for a new request.

Suppose:

1. Client A calls `GET /lessons/42` with `Accept: application/json` and receives JSON.
2. A shared cache stores that response.
3. Client B calls the same URI with `Accept: text/html`.

If the cache only checks the URI without considering the factors that influenced representation selection, B might mistakenly receive JSON. The server needs to send an appropriate `Vary`, such as:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

This indicates that the cache must compare the listed request headers when deciding whether to reuse the stored response. When a server only varies representation by `Accept-Encoding`, a minimal example would be `Vary: Accept-Encoding`. Only include in `Vary` fields that actually affect selection, because adding too many variance dimensions reduces cache efficiency.

`Vary` **does not by itself allow a cache to store every response**: storability and reusability remain governed by method, status code, `Cache-Control`, and other HTTP caching rules.

## 8. Reading and Testing Practice

Suppose you are developing a hypothetical server at `https://learn.example.test`; you can observe how it handles the following requests using `curl`:

```bash
# Request Vietnamese JSON
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  https://learn.example.test/lessons/42

# Same URI, request English HTML
curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: en' \
  https://learn.example.test/lessons/42

# Try a media type not supported by the server
curl -i \
  -H 'Accept: application/xml' \
  https://learn.example.test/lessons/42

# Allow gzip compression; --compressed lets curl handle decompression
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  https://learn.example.test/lessons/42
```

These are **sample test commands** for an endpoint you implement yourself; the domain `example.test` does not represent a live running service.

When testing, look at the status code, request headers, response headers, and body **simultaneously**. A minimal test checklist:

| Change in Request | Observation to Confirm |
| --- | --- |
| Change `Accept` from JSON to HTML | Do `Content-Type` and body syntax change properly? |
| Change `Accept-Language` from `vi` to `en` | Are `Content-Language` and displayed content consistent? |
| Try `Accept-Encoding: gzip` | If the server compresses, is `Content-Encoding: gzip` present and can the client decompress it? |
| Send an unsupported media type | Does the server follow the behavior published in the API contract? |
| Call repeatedly through cache with different headers | Does the response have the right variant and corresponding `Vary`? |

You can also try `Accept: application/json;q=0, text/html;q=1` to ensure the server does not choose JSON solely because of order or because it is the default format. When evaluating results, remember that a server is allowed to have a fallback policy, so tests must be based on the system's actual contract.

## 9. Common Misconceptions

**"One URL only has one response body."** Incorrect. A URI identifies a resource; the representation depends on current state and can depend on negotiation requests. The body can also differ over time even when headers remain unchanged.

**"Having `Accept: application/json` guarantees the response is JSON."** Not certain. The server needs to support it and may have fallback behavior or return an error. Clients should read `Content-Type`, status code, and handle mismatches proactively.

**"`Content-Type` and `Content-Encoding` are both formats."** They serve two different layers: JSON/HTML are media types; gzip/Brotli are content codings. Compression does not turn JSON into a new media type.

**"`Accept-Language` automatically generates translations."** No. The header only states the client's preference; the data source and translation/authoring logic must exist in the application.

**"Just changing the body is enough, no need to update headers."** This easily causes clients to parse data incorrectly or caches to return the wrong variant. `Content-Type`, `Content-Language`, `Content-Encoding`, and `Vary` must accurately reflect the server's choice.

**"Header-based negotiation replaces all explicit URLs."** Not always true. Systems may prefer separate URIs for language versions, bookmarkable documents, SEO, or integration contracts requiring stability.

**"Content negotiation is only used for GET."** Incorrect. Requests with many methods can declare `Accept` for the **response**; requests with a body also use `Content-Type` to describe the uploaded payload. However, GET is the most visible example because it typically retrieves a resource's representation.

## 10. Self-Check Questions

1. For the same `GET /lessons/42`, why might a browser receive HTML while a mobile app receives JSON?
2. Which header describes the client's **ability to accept JSON**? Which header describes that the **actual response is JSON**?
3. When a client sends `Accept-Language: vi, en;q=0.6`, which information is a preference and which is still decided by the server?
4. If a response has `Content-Type: application/json` and `Content-Encoding: gzip`, what steps must the application perform to obtain the JSON object?
5. Why does a cache using a shared URI need to care about `Vary: Accept`? What happens if a server returns variants based on `Accept` without declaring it to the cache?
6. Which case relates to `406`, and which case relates to `415`?

## Conclusion

In HTTP request–response, the **resource** is what the client wants to interact with, while the **representation** is the concrete data the server sends to depict that resource. Content negotiation allows the same resource to serve different clients in terms of **media type**, **language**, and **content coding**. The client states preferences via `Accept*` fields, the server decides the variant based on actual capabilities, responds with accurate `Content-*` metadata, and declares `Vary` when the choice affects response reuse via cache.

When designing or debugging an API, treat request and response as **a pair**: request headers, status code, descriptive headers, actual body, and cache behavior must all be consistent with one another.
