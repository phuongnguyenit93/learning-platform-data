# Content-Type Describes Available Data and Accept States Desired Data

## Lesson Objectives

After completing this lesson, you will be able to:

- Distinguish **`Content-Type`: what type of data is currently being sent** from **`Accept`: what type of data the caller wants to receive**.
- Determine the meaning of both headers in **requests** and **responses**, including when request and response use different formats.
- Read media types, `charset` parameters, lists of media ranges, wildcards, and priority weights `q`.
- Analyze how the server selects a representation, and why `200 OK`, `406 Not Acceptable`, or `415 Unsupported Media Type` can occur.
- Check consistency among `Accept`, `Content-Type`, the actual body, and `Vary` when the server has multiple representations.
- Read HTTP examples, test with `curl`, and apply both headers in Java HTTP client code.

This lesson belongs to the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. The module focuses on the entire HTTP request–response journey across URL, method, status code, headers, body, protocol version, and connection. This lesson dives into a point that is very easy to confuse during client–server integration: **information about data *being sent* differs from a request about data *wanted back*.**

## 1. The Root Question: What Is Being Sent and What Is Wanted?

Suppose an application calls an API to fetch a lesson:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
```

The client wants the server to provide a JSON representation. If the server has JSON and chooses that option, the response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"Hành trình HTTP"}
```

The two headers answer **two different questions**:

| Question | Header | Who Says It? | Example |
| --- | --- | --- | --- |
| **What type of data do I want to receive?** | `Accept` | Client (party requesting the response) | `Accept: application/json` |
| **What type of data am I currently sending?** | `Content-Type` | Sender of the representation (server or client) | `Content-Type: application/json` |

Here is the core rule:

> **`Accept` speaks about the representation the receiver wants. `Content-Type` describes the format of the actual representation currently being sent.**

To understand accurately, distinguish **resource** from **representation**:

- **Resource**: object identified by a URI, e.g., lesson 42.
- **Representation**: data and metadata expressing the resource's state, e.g., lesson 42 in JSON or HTML form.
- **Media type**: data format of the representation, e.g., `application/json` or `text/html`.

A resource can have multiple representations, or it may support only a single format. HTTP does not require every endpoint to provide multiple media types.

### Same URI, Two Representation Types

If `GET /lessons/42` has both JSON and HTML, the server can return different responses depending on `Accept`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /lessons/42 + Accept: application/json
    S-->>C: 200 + Content-Type: application/json + JSON body
    C->>S: GET /lessons/42 + Accept: text/html
    S-->>C: 200 + Content-Type: text/html + HTML body
```

Here **URI and method stay the same**; the server picks different representations. This is a form of **content negotiation** by media type.

## 2. Placing Both Headers on the Right Message Direction

In HTTP, both requests and responses can carry representation data. `Content-Type` is metadata about data, so it can appear in **both directions**. In the common context, `Accept` is sent by the client in a **request** to negotiate the representation type of the **response**.

| Location | Header | Meaning |
| --- | --- | --- |
| Request from client | `Accept: application/json` | Client wants the response to be JSON |
| Request with body from client | `Content-Type: application/json` | The body the client is sending is JSON |
| Response from server | `Content-Type: text/html` | The response data being sent is HTML |
| Response from server | `Content-Type: application/problem+json` | Error message body has media type `application/problem+json` |

A simple `GET` example usually **has no request body**, so the client only needs `Accept` if it wants to declare a response format. Meanwhile, `POST` or `PUT` typically carries input data and can use **both headers**.

### Important Example: Sending JSON While Wanting HTML Back

Suppose an API generates a report preview. The client sends parameters as JSON and wants the server to return HTML for display:

```http
POST /reports/preview HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: text/html

{"title":"Báo cáo tuần","includeCharts":true}
```

A server supporting that contract can return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
  <body><h1>Báo cáo tuần</h1></body>
</html>
```

**There is no contradiction whatsoever** when a request has `Content-Type: application/json` while the response has `Content-Type: text/html`.

Reason:

- `Content-Type` in the **request** describes the JSON the client **sent up**.
- `Accept` in the **request** states the HTML the client **wants back**.
- `Content-Type` in the **response** confirms the HTML the server **sent back**.

The HTTP/1.1 messages in this document are abbreviated examples to focus on media types; they omit some framing details such as `Content-Length` or body termination on an actual connection.

## 3. Reading `Content-Type`: Format of the Actual Representation

Common structure:

```text
Content-Type: type/subtype; parameter=value
```

Where:

- `type/subtype` identifies the **media type**.
- The `; parameter=value` part (if present) adds information defined by that media type.
- Media type is not synonymous with filename, URL extension, or natural language.

Examples:

| `Content-Type` | Interpretation |
| --- | --- |
| `application/json` | Representation data in JSON format |
| `text/html; charset=utf-8` | HTML content with UTF-8 character encoding parameter |
| `text/plain; charset=utf-8` | Plain text; not HTML |
| `application/xml` | XML data |
| `application/pdf` | PDF data |
| `image/png` | PNG image data |
| `application/octet-stream` | Generic binary byte stream, declaring no more specific format |
| `multipart/form-data; boundary=...` | Multipart form data; `boundary` defines the delimiter between parts |
| `application/problem+json` | Problem/error description data in Problem Details format |

### Media Type and Data Must Match

If the server declares:

```http
Content-Type: application/json

{"success":true}
```

then the body is valid JSON. But if the server sends HTML while still writing `Content-Type: application/json`:

```http
Content-Type: application/json

<html><body>Server error</body></html>
```

a client attempting to parse JSON will fail. **Writing the right header alone is not enough; the actual body bytes must also match the format.**

For requests, the situation is similar: if a client declares `Content-Type: application/json` yet sends a string that is not valid JSON, the server may report a payload syntax error (typically `400 Bad Request` per API contract). This error is **different** from the endpoint not supporting the declared media type.

### `Content-Type` Is Not a List of Choices

`Content-Type` describes **one media type** of the representation being sent. Do not write:

```http
Content-Type: application/json, text/html
```

to say the server supports both JSON and HTML. That syntax is not how supported variants are declared. If the client wants to say "I accept JSON or HTML," it must use `Accept` in the request. The server then picks **one representation** and declares the corresponding `Content-Type` in the response.

### When Is `Content-Type` Absent?

HTTP does not require every message to have a body. For instance:

- A `204 No Content` response has no response content to parse.
- A response to the `HEAD` method contains no response body, even though it may carry metadata similar to the corresponding `GET` response.
- A `304 Not Modified` response carries no response content; metadata headers may be used to update a cached response.

Therefore, **do not conclude that omitting `Content-Type` is an error in every response**. However, when actually sending content of a known format, the server should advertise an accurate media type so clients can process it safely.

## 4. Reading `Accept`: List of Media Types the Client Wants to Receive

`Accept` can contain **one media range**:

```http
Accept: application/json
```

or a **list of choices**:

```http
Accept: application/json, text/html;q=0.6, */*;q=0.1
```

In the second example:

1. JSON is accepted with default weight `q=1`.
2. HTML is accepted with weight `q=0.6`.
3. Other media types can be accepted via `*/*` with `q=0.1`.

Some common forms:

| Media Range in `Accept` | Scope |
| --- | --- |
| `application/json` | Only the corresponding JSON media type |
| `text/html` | HTML media type |
| `text/*` | Subtypes in the `text` group |
| `application/*` | Subtypes in the `application` group |
| `*/*` | Any media type |

A specific media type can still contain **media parameters**, e.g.:

```http
Accept: text/html;level=1, text/html;q=0.6
```

Here `level=1` is a parameter of the media type in the example, whereas `q=0.6` is the **negotiation weight**. Whether an application supports the `level` parameter depends on the media type and actual contract.

### The `q` Weight

`q` is a **quality value** in the range `0` to `1`. If an item omits `q`, it defaults to `1`. Under HTTP syntax, the fractional part has at most **three digits**.

| Value | Meaning |
| --- | --- |
| `application/json` | JSON has `q=1` by default |
| `application/json;q=1` | JSON is accepted with highest weight |
| `text/html;q=0.5` | HTML is accepted with lower weight |
| `application/xml;q=0` | XML is **not acceptable** |
| `*/*;q=0.1` | Wildcard-matched media types have low priority |
| `q=1.2` or `q=0.1234` | Invalid under standard syntax |

Weight is a **relative preference**, not a probability. `q=0.8` does not mean 80% of requests will receive that data type. The server can only choose from representations it **actually provides** or can generate.

### Specificity Matters More Than Reading Each `q` in Isolation

Suppose:

```http
Accept: application/json;q=0, application/*;q=0.8, */*;q=0.2
```

Server has representations:

| Representation Server Has | Most Specific Matching Item | Applicable Weight |
| --- | --- | --- |
| `application/json` | `application/json;q=0` | `0`: JSON is excluded |
| `application/xml` | `application/*;q=0.8` | `0.8` |
| `text/html` | `*/*;q=0.2` | `0.2` |

**Do not select JSON with `q=0.8` just because JSON also matches `application/*`.** The more specific media range determines the effective priority when comparing a matching representation. This rule prevents wildcards from overriding an explicit `q=0` exclusion.

If the server only has JSON, no matching acceptable option exists in this example. Depending on policy, `406 Not Acceptable` can then be considered.

### What If `Accept` Is Not Sent?

Request:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
```

Omitting `Accept` means **the client places no media type restriction via this header**. The server usually chooses a default representation based on the endpoint contract or application policy.

Do not automatically interpret "no `Accept`" as "only accepts JSON" or "only accepts HTML."

## 5. Representation Selection Journey from Request to Response

A server supporting multiple media types can perform the following steps:

1. **Locate the resource** by URI and method, e.g., `GET /lessons/42`.
2. **Determine available representations**, such as JSON and HTML.
3. **Read `Accept`** if sent by the client, including media ranges, `q`, wildcards, and specificity.
4. **Filter out unacceptable representations** per negotiation information.
5. **Select a representation** from the remaining suitable variants per server policy.
6. **Generate body** and set `Content-Type` accurately for the chosen representation.
7. **Set `Vary: Accept`** when response selection actually depends on `Accept` and the response can be cached.
8. **Send status, headers, and body** for the client to verify.

```mermaid
flowchart TD
    A[Client sends request and Accept] --> B[Server identifies resource]
    B --> C[List available representations]
    C --> D{Suitable representation exists?}
    D -- Yes --> E[Select one representation]
    E --> F[Set Content-Type matching body]
    F --> G[Return response]
    D -- No --> H[Apply fallback policy or 406]
    H --> G
```

This is an **illustrative** workflow. HTTP does not impose a single algorithm forcing every server to strictly select the variant with the highest `q` in every situation. API contract, data generation capabilities, and application policy also matter.

### Example A: Client Prefers JSON

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json;q=1, text/html;q=0.3
```

Server has both formats and chooses JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"title":"HTTP Fundamentals"}
```

### Example B: Client Prefers HTML

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html;q=1, application/json;q=0.3
```

Server chooses HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept

<!doctype html>
<html lang="en">
  <body><h1>HTTP Fundamentals</h1></body>
</html>
```

The two responses can differ in body and `Content-Type`, despite the same URI and `GET`. The client should read the **actual status and response headers** to decide whether to parse JSON or render HTML.

### Having `Accept` Does Not Guarantee the Server Returns That Format

Suppose the server only has HTML while the client sends:

```http
Accept: application/json
```

Depending on semantics and the API contract, the server can:

- Return `406 Not Acceptable` because no suitable representation exists.
- Ignore this preference and return default HTML, if server design allows and the behavior is accounted for in the client.

Do not assume `Accept` is a mandatory enforceable command at every endpoint. If an application **only processes JSON**, it must check the response `Content-Type` to avoid mistakenly parsing HTML as JSON.

## 6. Two Easily Confused Error Types: `406` and `415`

**`406 Not Acceptable`** usually relates to the server **having no response representation** matching the formats the client wants to receive.

Example: server only has JSON, client requests XML:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Server might respond:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

No acceptable response representation is available.
```

**`415 Unsupported Media Type`** usually relates to **data the client is sending up** having a media type or content coding that the endpoint does not support.

Example: lesson creation endpoint only accepts a JSON request body, while client sends XML:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Server might return:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json

{"error":"This endpoint accepts application/json request bodies."}
```

Comparison table:

| Situation | Directly Related Header | Typical Result | Nature |
| --- | --- | --- | --- |
| Client wants JSON but server only has XML/HTML | `Accept` in request | Possibly `406` | No suitable **response representation** |
| Client sends XML but endpoint only accepts JSON | `Content-Type` in request | `415` | Unsupported **request body** format |
| Client declares JSON but body is malformed JSON | `Content-Type` and body in request | Usually `400` | Format supported, but syntax of content is invalid |
| Client sends syntactically valid JSON that violates contract data rules | Body and API rules | Possibly `400` or `422` | Data violates application constraints |
| URI does not exist | URI | `404` | Resource not found |

**There is no mandatory error-handling order for every server** if a request simultaneously has an unsupported input `Content-Type` and an unsatisfiable `Accept`: an endpoint might validate input first or choose another error order per its design. When debugging, read the actual status and API contract.

### Error Responses Can Use a Different Media Type from Success Responses

An API returning JSON on success can use `application/problem+json` to describe errors:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
```

`application/problem+json` is a **separate media type**, not automatically treated as `application/json` just because of the `+json` suffix. Clients should have logic to handle error responses and actual media types, rather than parsing every response under assumptions of the success case.

## 7. `Content-Type` Can Appear in Both Requests and Responses

A useful check pattern for every method with a body:

| Direction | `Content-Type` Describes | `Accept` Describes |
| --- | --- | --- |
| Client → Server | Data the client sent in the request body | Data type the client wants to **receive in the response** |
| Server → Client | Data the server sent in the response body | Server normally does not need `Accept` to describe the sent response |

Example of an API accepting JSON and returning JSON:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: application/json

{"title":"HTTP cơ bản"}
```

```http
HTTP/1.1 201 Created
Location: /lessons/43
Content-Type: application/json

{"id":43,"title":"HTTP cơ bản"}
```

Here both request body and response body **are JSON**, yet they are **two different representations** serving two different purposes. Therefore both directions can have `Content-Type: application/json` without being a mechanical "echo" of a single header.

It can also happen that:

- **Client sends JSON, wants HTML**: `Content-Type: application/json` + `Accept: text/html`.
- **Client uploads a file, wants JSON result**: `Content-Type: image/png` + `Accept: application/json`.
- **Client sends multipart form, wants JSON**: `Content-Type: multipart/form-data; boundary=...` + `Accept: application/json`.

The server must support that exact combination per the endpoint contract; the client declaring `Accept` does not alter the type of data it is sending.

## 8. Distinguishing Format, Language, Charset, and Content Coding

HTTP headers can sit side by side yet describe different aspects:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

[body is gzip-compressed Vietnamese HTML bytes]
```

| Field | Question Answered | Example |
| --- | --- | --- |
| `Accept` | Which **media type** does the client accept? | `text/html` |
| `Content-Type` | What **media type** does the sent representation have? | `text/html` |
| `charset` in `Content-Type` | What **character encoding** does the text use? | `utf-8` |
| `Accept-Language` | Which **language** does the client prefer? | `vi, en;q=0.7` |
| `Content-Language` | Which **language** audience is the representation intended for? | `vi` |
| `Accept-Encoding` | Which **content coding** can the client receive? | `gzip, br;q=0.8` |
| `Content-Encoding` | How has the representation been **encoded/compressed**? | `gzip` |

To process the response in the example:

1. Client receives body bytes.
2. Decodes gzip per `Content-Encoding` (many HTTP clients do this automatically).
3. Interprets decompressed data per `Content-Type: text/html; charset=utf-8`.
4. Displays content, possibly using language info from `Content-Language` and the HTML `lang` attribute.

**JSON/HTML are media types; gzip is content coding; UTF-8 is character encoding; `vi` is content language.** The four layers do not substitute for one another.

In HTTP/1.1 there is also `Transfer-Encoding` such as `chunked` for message framing. It does not indicate JSON or HTML and does not replace `Content-Encoding`. HTTP/2 and HTTP/3 use different framing, yet the meanings of `Accept` and `Content-Type` regarding media types remain unchanged.

## 9. `Vary: Accept` and Caching the Right Representation

Suppose the same URI `/lessons/42` selects JSON or HTML based on `Accept`:

1. Client A sends `Accept: application/json`, receives JSON.
2. Cache stores the JSON response.
3. Client B sends `Accept: text/html` to the same URI.

If the cache only examines the URI without knowing the format was selected based on `Accept`, client B may **mistakenly receive JSON**. The server needs to declare:

```http
Vary: Accept
```

for responses whose representation selection **actually depends** on `Accept`. Caches must inspect the value of the request header listed in `Vary` before reusing a stored response.

A JSON response might look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

If the same URI also chooses language or compression based on the corresponding headers, the server may need:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Only list fields that **actually affect representation selection**; adding unnecessary fields reduces a cache's ability to reuse responses.

Two important notes:

- `Content-Type` is metadata of the **sent representation**, not a substitute for `Vary`'s job in cache variant selection conditions.
- `Vary` does not by itself allow a cache to store a response; `Cache-Control`, status code, method, and other caching rules must also be considered.

If an endpoint **always only returns JSON** and does not use `Accept` to pick a representation, do not set `Vary: Accept` just for decoration.

## 10. Using Both Headers Properly in a Java HTTP Client

Java `HttpClient` example calling a test server. The code only illustrates how to **send preferences** and **read the actual media type**; it assumes the endpoint exists and supports JSON:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ReadLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons/42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        int status = response.statusCode();
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("(không có)");

        System.out.println("Status: " + status);
        System.out.println("Content-Type: " + contentType);
        System.out.println("Body: " + response.body());
    }
}
```

Key point: declaring `Accept: application/json` **does not turn the response into a Java object**. In the example, `BodyHandlers.ofString()` retrieves the body as a string. To parse JSON into an object, use a JSON library and only parse when status/body/media type are appropriate. In real applications, parse media types and parameters with a parser/library rather than rigid exact-string comparisons.

For a `POST` request sending JSON:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class CreateLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        String json = "{\"title\":\"HTTP cơ bản\"}";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        System.out.println(response.headers().firstValue("Content-Type"));
        System.out.println(response.body());
    }
}
```

In this request, `Content-Type` describes the JSON string **being sent**, while `Accept` announces the wish to **receive JSON**. The server still decides the response's status, body, and `Content-Type`.

## 11. Practice with `curl`

The following commands apply to a **test API you deploy yourself** at `http://localhost:8080`. They do not assert that this API is running. `-i` shows response headers along with the body for you to inspect.

### Request JSON

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Check: what status did the server return, is `Content-Type` JSON, and does the body parse as JSON?

### Request HTML at the Same URI

```bash
curl -i \
  -H 'Accept: text/html' \
  http://localhost:8080/lessons/42
```

If the server has two representations and negotiates on `Accept`, compare `Content-Type` and body with the previous example. If the server only has JSON, check the fallback or `406` policy.

### Send JSON and Request HTML Back

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/html' \
  --data '{"title":"Báo cáo tuần","includeCharts":true}' \
  http://localhost:8080/reports/preview
```

With `curl --data`, **explicitly set `Content-Type`** for JSON payloads; otherwise, curl may default to `application/x-www-form-urlencoded` for form-data sending mode. This is a common source of `415` errors.

### Intentionally Send an Unsupported Media Type

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/xml' \
  -H 'Accept: application/json' \
  --data '<lesson><title>HTTP</title></lesson>' \
  http://localhost:8080/lessons
```

If the endpoint only accepts JSON, observe the `415` error behavior; do not interpret `Accept: application/json` as proof that the request body was in JSON format.

### Intentionally Request an XML Response

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/lessons/42
```

If the server only has JSON/HTML, check the endpoint contract to see whether it returns `406` or chooses a default representation. Compare status, `Content-Type`, and actual body.

### Testing Checklist Table

| Change in Request | What to Check on Server and Response |
| --- | --- |
| Switch `Accept` JSON → HTML | Does it select the right representation and set `Content-Type` accurately? |
| Switch request `Content-Type` JSON → XML | Does the endpoint support XML input; if not, how does it handle `415`? |
| Send invalid JSON despite declaring JSON | Does it validate syntax and return an appropriate error? |
| Send `Accept: application/json;q=0, text/html;q=1` | Does it respect rejecting JSON per policy? |
| Omit `Accept` | Which default representation does the server use? |
| Call via cache with different `Accept` | Does `Vary` prevent returning the wrong variant? |

## 12. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`Content-Type` indicates which format the client wants to receive." | `Content-Type` describes data **being sent**; `Accept` states data the client wants to receive. |
| "`Accept` is only used when sending a request body." | `GET` without a body can still use `Accept` to negotiate the response. |
| "`Accept: application/json` forces the server to return JSON." | The server also depends on available representations and policy; it may return `406` or fall back. |
| "`Content-Type` in request and response must be identical." | Input and output are two independent representations, which can be JSON → HTML. |
| "`Content-Type: application/json` guarantees valid JSON body." | The header only declares format; the body still needs validation/parsing. |
| "`q=0` means low priority but still acceptable." | `q=0` means the matching media range is not acceptable. |
| "Wildcard `*/*` always overrides specific media types." | For `Accept`, match specificity matters; specific `q=0` exclusions must not be ignored. |
| "`Content-Type` containing `charset=utf-8` means Vietnamese content." | Charset refers to character encoding; language has its own metadata like `Content-Language`. |
| "`Content-Encoding: gzip` changes the media type to gzip." | Gzip is content coding; media type remains JSON/HTML after decoding. |
| "`Content-Type` is enough for caches to pick variants." | If the server selects by `Accept`, caches need `Vary: Accept` and appropriate caching policies. |
| "Two media types ending in `+json` are equivalent to `application/json`." | They are distinct media types; not automatically equated when matching `Accept`. |

## 13. Self-Check Exercises

**Question 1.** Client sends:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
```

Server returns `Content-Type: application/json`. State which header expresses the **client's wish** and which expresses the **actual result**.

**Question 2.** A `POST` request has:

```http
Content-Type: application/json
Accept: text/html
```

Does this mean the request must contain HTML, JSON, or both? Can the server return HTML?

**Question 3.** If `Accept: application/json;q=0, */*;q=1`, is JSON rejected? Why?

**Question 4.** Server only supports JSON responses; client only accepts XML. Which data direction does status `406` relate to?

**Question 5.** Endpoint only supports JSON input; client sends an XML body with `Content-Type: application/xml` and `Accept: application/json`. Why might `415` occur even though the client wants JSON back?

**Question 6.** Same URI has HTML and JSON; response changes by `Accept`. Why does setting `Content-Type` accurately not solve caching on its own?

**Question 7.** In a response with `Content-Type: text/html; charset=utf-8` and `Content-Encoding: gzip`, what must the client do to obtain readable HTML content?

**Question 8.** A `204 No Content` response has no `Content-Type`. Is that necessarily an error?

### Answer Hints

1. `Accept: text/html` is the wish; `Content-Type: application/json` describes the data the server sent. The client needs to handle the difference per the contract.
2. The request body is JSON; the client wants an HTML response; the server can return HTML if the endpoint supports it.
3. Yes. `application/json;q=0` is more specific than the wildcard, so JSON is excluded.
4. The **response** direction, because the server has no suitable output representation.
5. `415` relates to the **XML request body unsupported by the endpoint**; `Accept` only describes the response wish.
6. Caches must evaluate the request's `Accept` value when reusing a response; the server should declare `Vary: Accept` accordingly.
7. Decode gzip first, then process data according to HTML media type and charset parameter.
8. No. `204` has no response content; not every response must have a body or `Content-Type`.

## Key Takeaways

- **`Accept` = "What type of representation do I want to receive?"** This is a client preference, which can contain multiple media ranges, wildcards, and `q` weights.
- **`Content-Type` = "What format does the representation I am sending have?"** This header works in both requests with a body and responses; it must match actual data.
- **Input and output do not have to share the same media type.** A `POST` request can send JSON yet request and receive HTML.
- **`406` ties to an unsatisfiable response representation; `415` ties to an unsupported request media type or content coding.** When the body has the right type but invalid syntax, evaluate syntax errors separately.
- **When negotiating by `Accept`, check `Content-Type` and `Vary: Accept`** so clients parse properly and caches do not return the wrong variant.

When reading or debugging HTTP, trace **URI + method → request body `Content-Type` (if any) → client `Accept` → response status + `Content-Type` → actual body → cache conditions**. This reading approach preserves accurate client–server communication semantics across HTTP/1.1, HTTP/2, and HTTP/3.
