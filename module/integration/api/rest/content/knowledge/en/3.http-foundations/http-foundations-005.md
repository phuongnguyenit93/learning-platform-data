# Content-Type, Accept, and Exchanged Representations

## 1. Lesson Objectives

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson helps you determine what content is being sent and what content the caller accepts in return. Those two questions correspond to two common headers: **`Content-Type`** and **`Accept`**.

After this lesson, you will be able to:

- Distinguish a resource from a representation of that resource transmitted over HTTP.
- Set and read `Content-Type` and `Accept` accurately across requests and responses.
- Understand content negotiation when a resource has multiple representations.
- Diagnose content-type errors, body-parsing errors, and failures when no representation satisfies the client's request.
- Write a Java client that handles responses based on status, headers, and body together.
- Document supported content types in an API contract using Java/Spring or equivalent technologies.

## 2. Resources, Representations, and Transmitted Bytes

### 2.1. The URI Identifies the Resource

Suppose the following URI identifies a product:

```text
/products/P-100
```

That resource has attributes such as product code, name, and price. The server can transmit a representation of it in JSON:

```json
{
  "id": "P-100",
  "name": "Sổ tay",
  "unitPrice": 125000,
  "currency": "VND"
}
```

Or, if the API supports it, the server can provide an XML representation for the same resource. Changing the response format does not necessarily mean switching to a different product.

Nor does a representation have to contain the entire database record. It may expose only the fields defined by the contract and permitted for the caller.

### 2.2. Program Objects Do Not Become HTTP Content Automatically

A Java or JavaScript object must be converted into a suitable wire form:

```text
Application object
  -> serialize to JSON or chosen format
  -> encode into bytes
  -> send over HTTP with metadata
  -> receiver reads metadata and processes bytes
  -> parse into data per contract
```

`Content-Type` describes the content type. This header does not serialize objects by itself, fix syntactically invalid bodies, or define the business meaning of fields.

In the product example, the contract specifies that `unitPrice` is an integer in Vietnamese dong. `application/json` only indicates that the structure is represented as JSON; it does not define the currency unit.

## 3. Content-Type: The Type of Content Being Sent

### 3.1. Meaning and Structure

`Content-Type` tells the receiver the media type of the content accompanying the message. Its common syntax is:

```text
type/subtype
type/subtype; parameter=value
```

Examples:

| Value | Content Described |
|---|---|
| `application/json` | Data following JSON syntax |
| `application/xml` | Data following XML syntax |
| `text/plain; charset=utf-8` | Plain text with explicitly stated character encoding |
| `application/x-www-form-urlencoded` | Name–value pairs encoded in form format |
| `multipart/form-data; boundary=example-boundary` | Multi-part content with declared boundary |
| `application/problem+json` | Error details using the JSON Problem Details model |

Parameters have media-type-specific meanings. For example, a multipart `boundary` participates directly in splitting parts inside the body; you cannot declare one boundary in the header while using a different delimiter inside the body.

### 3.2. Content-Type in Requests

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

This header describes the body the client is sending to the server. The server can rely on it to pick a JSON parser and apply the order-creation contract.

If the client sends XML while declaring JSON, metadata and body disagree. Changing the header alone is only valid when the bytes actually match the declared type.

### 3.3. Content-Type in Responses

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/ord_8421

{
  "id": "ord_8421",
  "status": "PENDING",
  "totalAmount": 250000,
  "currency": "VND"
}
```

Here `Content-Type` describes the body returned by the server. `201 Created` describes the HTTP outcome; `PENDING` is the business state in the order representation.

Request and response are two separate messages. They can have different `Content-Type` values—for instance, a JSON request and a JSON Problem Details error response.

Examples in this lesson omit certain framing details and authentication credentials. Real APIs still require authentication, authorization, and transport handling per system design.

### 3.4. When There Is No Body

A normal `GET` needs no body to retrieve a product. Do not set `Content-Type: application/json` just because you want to receive JSON.

Similarly, a `204 No Content` response carries no body. Clients must not unconditionally invoke a JSON parser on every successful response; check status and whether content is present.

If a contract requires a body yet the request omits `Content-Type`, the server needs a clear handling policy. Do not assume every server guesses JSON or returns the exact same error code when the header is missing.

## 4. Accept: The Response Formats a Client Accepts

### 4.1. Accept Does Not Describe the Request Body

```http
GET /products/P-100 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The client is requesting a JSON representation in the response. The request has no body, yet `Accept` is still meaningful.

Compare the two statements:

- `Content-Type: application/json`: the content I am sending is JSON.
- `Accept: application/json`: I accept receiving JSON back.

One header does not replace the other.

### 4.2. Using Both in a Request with a Body

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

The client sends JSON and accepts two response formats: JSON under the normal contract or JSON Problem Details. Listing multiple media types does not require the server to return multiple bodies; the server selects the appropriate type for that specific response.

### 4.3. Missing Accept and Wildcards

| Header in Request | Basic Meaning |
|---|---|
| No `Accept` | Places no media-type constraint via this header |
| `Accept: */*` | Accepts any media type within the wildcard scope |
| `Accept: application/*` | Accepts media types under the `application` group |
| `Accept: application/json` | Accepts the explicitly stated media type |

An absent `Accept` does not mean "must be JSON." The server can return a default representation defined by the contract or configuration.

Wildcards also do not add parsing capabilities to the client. If a client only has a JSON parser yet sends `Accept: */*` and assumes every response will be JSON, the contract becomes inconsistent.

### 4.4. Preference Weight q

```http
Accept: application/json, application/xml;q=0.5
```

In this list, JSON has the default weight `1`; XML has weight `0.5`. The client expresses a preference for JSON over XML. `q` is a negotiation preference weight—not a compression ratio, data precision level, or timeout.

`q=0` indicates the corresponding type is not acceptable. Matching rules also consider specificity of the media range, not merely picking the largest `q` value seen anywhere in the header.

Example:

```http
Accept: application/*;q=0.9, application/json;q=0.4
```

The specific media range `application/json` assigns weight `0.4` to JSON. An XML representation matching `application/*` may have weight `0.9`. Do not assign `0.9` to JSON just because it also belongs to the `application` group.

The server also considers which representations it can actually produce and its negotiation policy. Callers should always read the actual response `Content-Type` instead of assuming the first listed type was returned.

## 5. Content Negotiation for the Same Resource

### 5.1. Client Selects JSON

```http
GET /products/P-100 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{
  "id": "P-100",
  "name": "Sổ tay",
  "unitPrice": 125000,
  "currency": "VND"
}
```

### 5.2. Client Selects XML

Suppose the endpoint also supports XML:

```http
GET /products/P-100 HTTP/1.1
Accept: application/xml
```

```http
HTTP/1.1 200 OK
Content-Type: application/xml
Vary: Accept

<product>
  <id>P-100</id>
  <name>Sổ tay</name>
  <unitPrice>125000</unitPrice>
  <currency>VND</currency>
</product>
```

Both responses represent the same product in different formats. The API must still define data semantics for each representation; do not assume all JSON–XML conversions preserve every rule unless explicitly designed.

### 5.3. Why Is Vary: Accept Included?

When representation selection depends on `Accept`, `Vary: Accept` tells caches that requests to the same URI may require different variants depending on this header.

If a JSON response is mistakenly served to a client that only accepts XML, the body may be unprocessable. `Vary` assists in distinguishing variants; it does not grant caching permission on its own and does not replace `Cache-Control` or rules for private data.

An API that only supports JSON is not required to add XML to be considered RESTful. Content negotiation only selects among representations the server actually supports.

## 6. Distinguishing Content-Related Errors

### 6.1. 415 Unsupported Media Type: Incoming Content Type Not Supported

Suppose `POST /orders` only accepts `application/json`, yet the client sends:

```http
POST /orders HTTP/1.1
Content-Type: application/xml
Accept: application/json, application/problem+json

<order>
  <productId>P-100</productId>
  <quantity>2</quantity>
</order>
```

The server can return `415 Unsupported Media Type` because the request's content type is unsupported by the endpoint. Changing `Accept` will not fix this error; you must send a body in a supported format and declare the matching `Content-Type`.

### 6.2. 406 Not Acceptable: No Response Matches Negotiation

Suppose `GET /products/P-100` only serves JSON, while the client sends:

```http
GET /products/P-100 HTTP/1.1
Accept: application/xml
```

If the server enforces strict negotiation, it may return `406 Not Acceptable`. The issue is the lack of an acceptable response representation—not the request body, since this request needs no body.

HTTP also permits servers to ignore negotiation requirements when no matching option exists. Therefore, exact behavior must be agreed upon and verified per API; do not assume every server always returns `406` when `Accept` fails to match.

### 6.3. 400 Bad Request: Declared JSON Cannot Be Parsed

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "items": [
}
```

The endpoint supports JSON, yet the body is syntactically invalid. Under contracts following this handling, the server returns `400 Bad Request` when it cannot parse the content into input data.

Do not conflate this situation with the endpoint not supporting JSON at all. The two errors lead to different fixes.

### 6.4. Valid JSON Can Still Contain Invalid Data

```json
{
  "items": [
    {
      "productId": "P-100",
      "quantity": 0
    }
  ]
}
```

This is valid JSON, yet quantity may violate a contract requiring a positive integer. The API may choose `400 Bad Request` or another appropriate code such as `422 Unprocessable Content` per documented policy.

You cannot fix a quantity validation error by changing `Content-Type`. Parsing syntax and accepting business data are two separate steps.

### 6.5. Quick Diagnostic Table

| Observation | Questions to Check First |
|---|---|
| Received `415` | What format is the body in, what did `Content-Type` declare, and what types does the endpoint accept? |
| Received `406` | Which types does `Accept` permit, and which representations can the server return? |
| Body parsing error | Do the bytes actually conform to the declared syntax and character encoding? |
| Field validation error | What structure and constraints do the schema and business rules require? |
| Client cannot read body | Does the response have the expected `Content-Type`, a body, and a negotiated format? |

Status codes are a diagnostic starting point. Specifics still depend on the contract and the endpoint's actual implementation; inspecting one header alone is rarely enough.

## 7. Error Response Formats Must Be Agreed Separately

### 7.1. Success and Failure Can Use Different Media Types

For the order-creation request, an input error could look like:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Dữ liệu đơn hàng không hợp lệ",
  "status": 400,
  "detail": "Số lượng sản phẩm phải lớn hơn 0."
}
```

`application/problem+json` has its own error-semantics model and uses JSON syntax. It is not identical to an order response with media type `application/json`.

Clients must combine:

1. The HTTP status code to determine the outcome of request processing.
2. `Content-Type` to choose how to read the body.
3. The API contract to interpret the parsed data.

Do not see a body starting with `{` and blindly map it to the success-response DTO.

### 7.2. Do Not Assume Every Error Carries the Expected Body

Errors can come from the HTTP adapter, the application, a gateway, or an intermediary component. An unexpected error might not use the representation the client expects.

Clients should report unsupported media types cleanly while preserving useful diagnostic context. Never silently treat an HTML page as valid JSON or a successful business result.

Error response negotiation should also be planned. If a client accepts only a media type the server cannot produce, do not assume JSON Problem Details will still arrive in every scenario.

## 8. Character Encoding, Compression, and Form Formats

### 8.1. Media Type Differs from Character Encoding

JSON exchanged between systems uses UTF-8 per JSON specifications. For JSON APIs, emit actual UTF-8 bytes and use the appropriate `Content-Type: application/json`, rather than sending another encoding and hoping the receiver guesses right.

For media types that define a charset parameter, such as plain text, you may see:

```http
Content-Type: text/plain; charset=utf-8
```

Do not assume every media type shares the same parameters or charset rules. When constructing messages manually, byte length does not necessarily equal character count, especially for accented text.

### 8.2. Content-Encoding Differs from Content-Type

```http
Content-Type: application/json
Content-Encoding: gzip
```

Here, the representation is JSON and the content has been encoded with gzip. The receiver decodes gzip first and then reads JSON. Setting `Content-Encoding: gzip` without actually compressing the bytes produces an inconsistent message.

Similarly, `Accept-Encoding` concerns content codings the client accepts, while `Accept` concerns media types. Requesting gzip does not mean requesting JSON.

### 8.3. Form Data Does Not Become JSON

The following body may be form-encoded:

```text
productId=P-100&quantity=2
```

It is not JSON. Sending it with `Content-Type: application/json` gives a JSON parser no basis to treat it as a valid object.

For `multipart/form-data`, request-building tools typically generate both the boundary and the matching body. When using browser APIs like `FormData`, let the tool generate the multipart header rather than manually setting a `Content-Type` lacking a boundary or mismatched with the body.

Choosing JSON, form, or multipart depends on the data type and endpoint contract. Headers must accurately describe the chosen format.

## 9. Java Client Example

### 9.1. Sending JSON and Declaring Accepted Response Formats

This example uses Java's standard HTTP client to create an order. The domain in code is illustrative; in practice, substitute a real server and add authentication per contract.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public class OrderApiExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .build();

        String requestJson =
                "{\"items\":[{\"productId\":\"P-100\",\"quantity\":2}]}";

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/orders"))
                .timeout(Duration.ofSeconds(20))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json, application/problem+json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        requestJson, StandardCharsets.UTF_8))
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("");

        System.out.println("HTTP status: " + status);
        System.out.println("Content-Type: " + contentType);

        if (status == 204 || response.body().length == 0) {
            return;
        }

        String baseMediaType = contentType.split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);

        if (baseMediaType.equals("application/json")
                || baseMediaType.equals("application/problem+json")) {
            String responseJson = new String(
                    response.body(), StandardCharsets.UTF_8);
            System.out.println(responseJson);
        } else {
            throw new IllegalStateException(
                    "Chưa hỗ trợ kiểu phản hồi: " + contentType);
        }
    }
}
```

### 9.2. Scope of This Example

The code demonstrates declaring both directions, sending UTF-8 JSON, checking status, and verifying media type before displaying the body. Splitting out type/subtype only serves to recognize these two specific types, not as a full parser for all HTTP header syntax.

The example does not yet parse JSON into DTOs or implement post-response business logic. In a real application:

- For contract-compliant success responses, use your JSON library to deserialize the order representation.
- For Problem Details, read the error model and handle by status and problem type.
- For off-contract or malformed responses, raise an appropriate integration error.
- For network failures or timeouts, do not assume the order was definitely not created; result lookup and retries must follow the API's idempotency design.

Being able to read the body as a JSON string does not prove the request succeeded. The example intentionally prints status separately to preserve the distinction between HTTP outcome and content format.

## 10. Documenting and Implementing the Server-Side Contract

### 10.1. Specify Both Inputs and Outputs

Part of an ordering API contract might read:

| Component | Example Contract |
|---|---|
| Endpoint | `POST /orders` |
| Request body type | `application/json` |
| Success | `201 Created`, `Location`, `application/json` body |
| Invalid input data | `400 Bad Request`, `application/problem+json` body per error policy |
| Unsupported input media type | `415 Unsupported Media Type` |
| No matching response type | Documented negotiation policy, optionally returning `406 Not Acceptable` |

OpenAPI can document each request body media type and each response status along with its schema. Do not simply state "the API uses JSON" while leaving error media types and bodyless responses unspecified.

### 10.2. Applying This in Java/Spring or Equivalent Technologies

The HTTP adapter must coordinate these decisions:

1. Which request media types the endpoint accepts.
2. Which content reader parses the body into application data.
3. Which representations can be returned under negotiation.
4. Which status, headers, and body correspond to the processing outcome.
5. Whether error branches uphold the published response contract.

In typical Spring endpoint configurations, `consumes` relates to accepted request content types, while `produces` relates to producible response content types and selection via `Accept`. These settings must be backed by actual message converters and proper exception handlers.

Adding a setting in an annotation does not automatically convert arbitrary objects to XML, define JSON Patch support, or guarantee every exception emits a properly typed Problem Details body.

### 10.3. Separating Technical Responsibilities from Business Logic

| Processing Step | Key Question |
|---|---|
| Routing and negotiation | Does the endpoint support this media type? |
| Body parsing | Can the content be parsed per the declared type? |
| Data validation | Do fields satisfy required structure and bounds? |
| Business logic and authorization | Is the caller allowed to perform the operation, and does current state permit it? |
| Response construction | Which status, headers, and representation accurately describe the outcome? |

This separation ensures errors report their true cause. Do not let an unsupported XML payload turn into a "product not found" message, or let an authorization failure get disguised as a JSON parsing error.

## 11. Common Misconceptions

| Misconception | Correction |
|---|---|
| To receive JSON on GET, just set `Content-Type` | Use `Accept` to request the response media type |
| Setting a JSON header turns any object sent into JSON | Serialize data properly and transmit matching bytes |
| JSON request guarantees the response is also order JSON | Read the actual status and `Content-Type` of the response |
| Sending `Accept: */*` when the client only parses JSON | Declare real capabilities or handle all accepted response types |
| Syntactically valid JSON guarantees valid business data | Validate schema, permissions, and business rules separately |
| Every subtype ending in `+json` has the same meaning | Shared JSON syntax does not equate media-type semantics |
| `Accept-Encoding: gzip` requests JSON data | Distinguish content coding from media type |
| Receiving `204` still requires parsing an empty JSON object | Respect bodyless responses |
| `.json` suffix or `format=json` query always dictates HTTP format | Those may be API-specific conventions; still read the contract and actual `Content-Type` |

## 12. Practice Exercises

### 12.1. Find the Errors in the Request

A client sends:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/xml

productId=P-100&quantity=2
```

The endpoint only accepts JSON, returns JSON on success, and returns JSON Problem Details on errors.

Determine:

1. Does the actual body match `Content-Type`?
2. Does `Accept` reflect the response types the endpoint provides?
3. Do you need to fix only headers, or the body content as well?

A consistent fix is:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

### 12.2. Choose the Right Diagnosis

| Situation | Handling Approach |
|---|---|
| Client sends XML to a JSON-only endpoint | Send the JSON representation per contract; verify `Content-Type` |
| Client only accepts XML, server only serves JSON | Adjust client capabilities or use an endpoint offering a matching representation |
| Server returns an HTML error from a gateway | Handle as an integration error based on status and media type; do not map to order DTO |
| Server returns `201` with JSON missing a required contract field | Treat as a data-contract violation; a matching media type alone is not enough |
| Server returns `204` | Do not attempt to parse a nonexistent JSON body |

### 12.3. Self-Check for a Complete Interaction

Before considering an HTTP interaction contract-compliant, verify: what bytes the client sent, what type they were declared as, what the client accepted in return, what type the server chose, and whether the status accurately describes the outcome. Only then validate the structure and business meaning of the parsed data.

`Content-Type` describes the content being transmitted; `Accept` describes the response options the caller accepts. Together with URI, method, status, and data contracts, these two headers let both sides exchange accurate representations instead of guessing formats from body appearance.
