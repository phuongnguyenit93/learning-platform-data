# Serialization, Deserialization, and the Boundary with Program Objects

When a developer calls an API, data usually starts as **in-memory objects**: an `OrderRequest`, `UserDTO`, or `List<Product>`. However, HTTP does not transmit raw Java objects, memory pointers, or class methods across machines. HTTP transmits **messages** with headers and, when appropriate, a **body as bytes**. Therefore, both sides need an agreed data representation, such as JSON, XML, form data, or a binary format.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the HTTP request–response journey from URL, method, status code, and headers to body, protocol version, and connection, this lesson explains **serialization, deserialization**, the boundary between **wire data** and **program objects**, safe mapping, and catching errors before executing business logic.

## 1. Visualizing the Path: Object → HTTP Bytes → Object

Suppose a Java client holds order data:

```java
record CreateOrderRequest(String customerId, int quantity) {}

CreateOrderRequest order =
    new CreateOrderRequest("C101", 2);
```

If the API requires JSON, a serializer can produce:

```json
{"customerId":"C101","quantity":2}
```

This JSON is then encoded into bytes, such as UTF-8, to become the HTTP body:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":"C101","quantity":2}
```

The server receives the body bytes, identifies the format from `Content-Type`, parses JSON, and maps the data to types used by the server. The flow can be illustrated as follows:

```mermaid
flowchart TD
    A["Java object on client"] --> B["Serializer: generate JSON"]
    B --> C["Encoder: JSON → UTF-8 bytes"]
    C --> D["HTTP request body + Content-Type"]
    D --> E["HTTP server: receive bytes"]
    E --> F["Decoder/parser: read JSON"]
    F --> G["Mapper: create server-side DTO"]
    G --> H["Validate and process business logic"]
    H --> I["Create response data"]
    I --> J["Serializer + encoder"]
    J --> K["HTTP response body + Content-Type"]
    K --> L["Client parses and maps response"]
```

**Key takeaway:** the two machines can have completely different Java classes, or even use different programming languages. They only need to **agree on the data contract on the wire**. The object instantiated on the server is a **brand-new object in server memory**, not the same instance as the client's object.

## 2. What Are Serialization and Deserialization?

- **Serialization:** transforming selected data state into a representation in a defined format, such as a JSON or XML document. To travel over a network, that representation is further represented as bytes.
- **Deserialization:** reading syntax from the received representation and reconstructing data values or objects inside the program.
- **Character encoding/decoding:** converting character strings to bytes and vice versa per rules like UTF-8. This is a related step, yet **distinct** from mapping JSON to objects.
- **Parsing:** analyzing syntax to obtain a tree or valid data values. A parser may return a JSON tree before the program decides to map it to a specific class.

Example of the two distinct operations:

```text
serialization:
Java object → JSON text → UTF-8 bytes

deserialization:
UTF-8 bytes → JSON value/tree → Java DTO
```

Not every serializer produces **text**. A binary serializer can map data directly into bytes in its binary format. Thus “serialization” is not synonymous with “converting to JSON,” even though JSON is very common for HTTP APIs.

### A Serializer Is Not an HTTP Client

A JSON library knows how to convert objects to JSON, yet by itself **it does not send HTTP requests**. An HTTP client knows how to send bytes and headers, yet does not guarantee those bytes are schema-valid JSON. When using integration frameworks, many steps happen automatically, hiding this boundary from developers.

| Component | Responsibility |
|---|---|
| Serializer/mapper | Converts program data into a representation such as JSON |
| Character encoder | Converts JSON characters into UTF-8 bytes |
| HTTP client/server | Sends and receives messages per HTTP semantics |
| `Content-Type` | Declares the media type of the representation |
| Receiver parser/mapper | Checks syntax and creates program data |
| Validator/business logic | Checks whether data satisfies the contract and application rules |

## 3. A Boundary That Cannot Be Crossed by “Sending the Whole Object”

Consider a Java object:

```java
class User {
    long id;
    String displayName;

    // Internal application state, meaningless to exchange over HTTP:
    java.util.concurrent.locks.Lock lock;
    Object cachedView;

    void refreshCache() {
        // Application execution logic
    }
}
```

Elements that **do not inherently exist on the wire**:

1. **Memory addresses:** an object on the client has its own address and lifecycle. That address is meaningless on the server.
2. **Methods:** JSON carries only data, not the bytecode of `refreshCache()`.
3. **Thread locks and connections:** `Lock`, file handles, sockets, threads, or internal caches are not information to transfer between systems.
4. **In-memory identity:** if two variables point to the same object, a tree-shaped representation may duplicate the contents or need an explicit reference convention; standard JSON does not describe Java object identity.
5. **Java class types:** client class/package names, constructors, and generic types do not automatically become part of JSON unless the contract intentionally puts such metadata into the payload.

Example:

```java
User a = new User();
User b = a; // Two variables point to the same instance.
```

When serializing `a` and `b` into a JSON structure, two descriptions may appear as two data-equivalent objects. After deserialization, you cannot assume they still point to the same instance unless the serializer and contract explicitly support references/identity.

**Serialization transfers selected state; it does not clone the program's execution environment.**

## 4. Why Use DTOs at the HTTP Boundary?

Business objects inside an application may contain many fields that should not be exposed externally:

```java
class AccountEntity {
    long id;
    String username;
    String email;
    String passwordHash;
    boolean locked;
    java.time.Instant lastLoginAt;
}
```

Accidentally serializing the entire entity could expose `passwordHash`, `locked`, or internal metadata to the client. Some APIs also risk **mass assignment** if they receive JSON and bind it directly onto entities containing sensitive fields.

A cleaner design separates:

| Data layer | Role | Example |
|---|---|---|
| **Request DTO** | Contract the client is allowed to send | `RegisterAccountRequest(username, email, password)` |
| **Domain model/entity** | Internal rules and state | `AccountEntity` with `passwordHash`, `locked` |
| **Response DTO** | Contract the client is allowed to receive | `AccountResponse(id, username, email)` |

Example response DTO:

```java
record AccountResponse(long id, String username, String email) {}
```

The JSON representation might be:

```json
{
  "id": 101,
  "username": "minh",
  "email": "minh@example.test"
}
```

The server decides which fields are mapped from the entity to the DTO. If the entity later gains `internalRiskScore`, the response contract does not have to change.

**A DTO is a data-control boundary**, not merely a class “so the JSON mapper works.” DTOs protect internal fields, keep API contracts stable, and establish where input validation belongs.

## 5. Each Format Leads to a Different Mapping Approach

The same intent to create a product can be represented in multiple media types. Yet parsers have **different data-type semantics**.

### JSON

```http
Content-Type: application/json

{"name":"Bình nước","quantity":2,"gift":false}
```

JSON has number, boolean, string, null, object, and array. A mapper can bind `quantity` to `int` and `gift` to `boolean`, yet type errors and value ranges still need checking.

### XML

```http
Content-Type: application/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<product>
  <name>Bình nước</name>
  <quantity>2</quantity>
  <gift>false</gift>
</product>
```

The content inside elements is text as far as XML is concerned; an XML schema or mapping code determines that `quantity` is an integer and `gift` is a boolean. XML also has namespaces, attributes, and mixed content, so not every XML structure maps one-to-one to a JSON object.

### Form URL-Encoded

```http
Content-Type: application/x-www-form-urlencoded

name=B%C3%ACnh+n%C6%B0%E1%BB%9Bc&quantity=2&gift=false
```

After form parsing, the values `"2"` and `"false"` are fundamentally strings. Converting them to numbers or booleans must follow the API contract. Field names can also repeat; form encoding does not define a universal nested-object format across all frameworks.

### Multipart Form

```http
Content-Type: multipart/form-data; boundary=DemoB7

--DemoB7
Content-Disposition: form-data; name="name"

Bình nước
--DemoB7
Content-Disposition: form-data; name="image"; filename="product.png"
Content-Type: image/png

[raw PNG bytes]
--DemoB7--
```

This is an illustration, not a literal binary body; real multipart uses CRLF per MIME syntax. The parser returns parts, which can include both text and file streams. The backend can map text parts to DTO fields and store the file separately, **not necessarily deserializing a file into a String property**.

| Body format | Typical initial parser output | Additional checks needed |
|---|---|---|
| `application/json` | JSON value/tree | Field types, schema, numbers, null |
| `application/xml` | XML tree | Namespaces, schema, entity resolution |
| `application/x-www-form-urlencoded` | List of text name–value pairs | Charset, duplicate names, type conversion |
| `multipart/form-data` | Multiple parts, text and/or file bytes | Boundary, size, filename, file type |
| `application/octet-stream` | Opaque bytes/stream | Actual format per contract or other metadata |

## 6. Data Type Boundaries: There Is No Perfect Automatic Mapping

A programming language may have `BigDecimal`, `Instant`, `UUID`, enums, optionals, maps with non-string keys, collections, or cyclic objects. JSON does not provide all of those types natively.

| Data in Java | Common representation in JSON | Risks/conventions needed |
|---|---|---|
| `String` | `"hello"` | Encoding/escaping, length limits |
| `int` / `long` | `123` | Value overflow or precision loss on receiver |
| `BigDecimal` | `129000.25` or string per contract | Decimals and precision |
| `boolean` | `true` / `false` | Do not confuse with string `"true"` |
| `Instant` | `"2026-11-29T09:00:00Z"` | Time format, timezone, precision |
| `UUID` | `"550e8400-e29b-41d4-a716-446655440000"` | Format and validation |
| `enum` | `"PENDING"` | New values may break older clients |
| `List<T>` | JSON array | Element types, ordering |
| `Map<String,T>` | JSON object | Key types, duplicate keys, unordered semantics |
| `byte[]` | Base64 string if specified by API | Size increase and separate convention |
| `null` or absent field | `null` or omitted property | Two states can carry different meanings |

### Example: Monetary Amounts

```json
{"amount":19.99,"currency":"USD"}
```

JSON `19.99` is a number in JSON syntax; **it does not guarantee** the client uses exact decimal arithmetic per business rules. JavaScript `Number` uses IEEE 754 floating-point representation and cannot represent every decimal fraction or very large integer accurately.

If money demands exact precision, the API must clearly specify one of these approaches:

- Integers in the smallest unit, e.g., `{"amountMinor":1999,"currency":"USD"}`; or
- Decimals as strings in an agreed format, e.g., `{"amount":"19.99","currency":"USD"}`; or
- Numeric rules and exact decimal parsers across every supported client.

No single option is automatically right for every currency or unit; a contract must define scale, rounding, and valid ranges.

### Example: Dates and Times

```json
{"createdAt":"2026-11-29T09:00:00Z"}
```

JSON sees only a **string**. The program can map it to `Instant` or another time type if the parser is configured properly. Specify timezone/offset and format clearly. Avoid assuming a string like `"29/11/2026 16:00"` means the same instant on every machine or locale.

## 7. Distinguishing Absent, `null`, and Default Values

Consider three JSON requests:

```json
{}
```

```json
{"quantity":null}
```

```json
{"quantity":0}
```

Their meanings can differ completely, especially when updating resources:

- **Absent field:** may mean “unchanged” in an update contract.
- **`null` field:** may mean “clear value,” “unknown,” or be rejected.
- **`0` field:** is the actual numeric value zero, which may be valid or invalid per business rules.

If all of them map to a Java primitive `int`, the framework may fail to preserve the distinction between absent and 0 as the application intends. A wrapper `Integer` distinguishes `null` from `0`, yet **absent vs. null** may still require a dedicated mechanism.

For `PATCH` APIs, semantics also depend on the patch document's media type:

- `application/merge-patch+json` has specific rules for `null` per JSON Merge Patch.
- `application/json-patch+json` uses a list of patch operations per JSON Patch.
- Plain `application/json` **does not by default** define per-field update semantics.

Therefore, a DTO designed for creation is not automatically suitable for reuse in partial updates.

## 8. Reference Cycles, Identity, and Data Depth

In memory, two objects can reference each other:

```text
Customer
  └─ orders[0] → Order
                   └─ customer → Customer
```

If a serializer tries to traverse all properties recursively without a bounding strategy, it can hit **an infinite loop** or stack overflow. JSON is a tree-shaped value structure, without native Java object-reference syntax.

Common strategies:

1. Export only needed data via DTOs—for example, `OrderResponse` contains only `customerId` instead of the full `Customer`.
2. Model relationships using **IDs** with clear contracts.
3. Use serializer reference features only if the system genuinely needs them and both sides understand that representation.

Example of a clean DTO for an order list:

```json
{
  "id": "O-42",
  "customerId": "C101",
  "items": [
    {"sku":"BOTTLE-1","quantity":2}
  ]
}
```

There is no need to transmit the full `Customer`, `Order`, and all back-references just for a client to display one order row.

The receiver also needs to **limit nesting depth, string length, element count, and total bytes**. Deeply nested JSON or resource-exhausting XML structures can cause failures despite looking syntactically valid.

## 9. Java Example: Serializing and Deserializing DTOs with Jackson

Java does not include a standard JSON mapper in the core JDK library; the example below uses **Jackson Databind** (an external library) to illustrate the operations. Assume the project already has the appropriate Jackson dependency; how dependencies are declared depends on your build tool and Jackson version.

Java 17+ example, single file `JsonMappingDemo.java`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public class JsonMappingDemo {
    public record OrderLine(String sku, int quantity) {}
    public record CreateOrderRequest(
        String customerId,
        List<OrderLine> lines
    ) {}

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        CreateOrderRequest request = new CreateOrderRequest(
            "C101",
            List.of(new OrderLine("BOTTLE-1", 2))
        );

        // Serialization: DTO → JSON string.
        String json = mapper.writeValueAsString(request);
        System.out.println(json);

        // Deserialization: JSON string → new DTO.
        CreateOrderRequest decoded = mapper.readValue(
            json,
            CreateOrderRequest.class
        );

        System.out.println(decoded.customerId()); // C101
        System.out.println(decoded.lines().get(0).quantity()); // 2
        System.out.println(decoded == request); // false
    }
}
```

Expected JSON output (property order is not a mandatory contract):

```json
{
  "customerId": "C101",
  "lines": [
    {"sku": "BOTTLE-1", "quantity": 2}
  ]
}
```

**`decoded == request` is `false`** because Jackson created a different object from the data, even though the values may be equal under `record`'s `equals`. This directly demonstrates the in-memory object boundary.

### Why Not Serialize the Entire Entity?

If a class has public getters, a mapper may include its properties in JSON according to configuration rules. Adding a field, changing an annotation, or altering mapper configuration could unintentionally change the response. DTOs limit the contract surface and reduce the risk of leaking internal data.

### Do Not Deserialize Arbitrary Types from Untrusted Sources

For example, processing JSON from a client requires knowing **a fixed target type**:

```java
CreateOrderRequest dto =
    mapper.readValue(bodyJson, CreateOrderRequest.class);
```

Do not enable polymorphic deserialization for payload-chosen class names (such as allowing an `@class` field to select arbitrary classes) merely to “deserialize any object.” Unsafe type-metadata configurations can lead to instantiating unintended object types.

## 10. Combining Serialization with Java HttpClient at the Right Boundary

A workflow for sending JSON in Java involves **two separate steps**: preparing the body bytes and configuring the HTTP request.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class HttpOrderExample {
    public record OrderLine(String sku, int quantity) {}
    public record CreateOrderRequest(
        String customerId,
        List<OrderLine> lines
    ) {}

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        CreateOrderRequest dto = new CreateOrderRequest(
            "C101",
            List.of(new OrderLine("BOTTLE-1", 2))
        );

        String json = mapper.writeValueAsString(dto);

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/orders"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json,
                StandardCharsets.UTF_8
            ))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<byte[]> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofByteArray()
        );

        int status = response.statusCode();
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("");

        System.out.println("HTTP status: " + status);
        System.out.println("Response Content-Type: " + contentType);

        // This example only accepts a JSON response for an endpoint contract of:
        // 201 Created + JSON body containing id.
        if (status != 201) {
            throw new IllegalStateException(
                "Unexpected HTTP status: " + status
            );
        }

        String mediaType = contentType.split(";", 2)[0].trim();
        if (!mediaType.equalsIgnoreCase("application/json")) {
            throw new IllegalStateException(
                "Unexpected response type: " + contentType
            );
        }

        // JSON mapper reads JSON bytes per JSON encoding rules.
        CreateOrderResult result = mapper.readValue(
            response.body(),
            CreateOrderResult.class
        );
        System.out.println(result.id());
    }

    public record CreateOrderResult(String id) {}
}
```

This example applies to an **illustrative endpoint** returning `201 Created` and a JSON response containing `id`. `api.example.test` is a placeholder address; the code is not meant to call a live service. In production, also handle timeouts, network errors, size limits, error status classification, and schema validation.

Layer-by-layer breakdown:

- `mapper.writeValueAsString(dto)` converts the DTO to JSON text.
- `BodyPublishers.ofString(json, UTF_8)` creates UTF-8 bytes for the request body.
- `Content-Type: application/json` tells the server how to interpret the request body.
- `Accept: application/json` indicates the client prefers a JSON response.
- `response.statusCode()` checks the **HTTP result**; it does not state whether the body is valid JSON.
- `response.headers().firstValue("Content-Type")` checks the actual response media type before mapping.
- `mapper.readValue(response.body(), CreateOrderResult.class)` parses JSON data from bytes to create the response DTO. Successful mapping still does not prove all business rules are satisfied.

**Note:** `ofByteArray()` buffers the entire response in RAM, suitable for small JSON payloads. For large responses, limit size and consider streaming; do not default to this for downloading gigabyte-sized files.

## 11. Deserialization Does Not Mean Data Is Trustworthy

Suppose the API expects:

```json
{
  "customerId": "C101",
  "lines": [
    {"sku":"BOTTLE-1","quantity":2}
  ]
}
```

The following bodies may be **syntactically valid JSON** yet fail business rules:

```json
{"customerId":"","lines":[]}
```

```json
{"customerId":"C101","lines":[{"sku":"BOTTLE-1","quantity":-999}]}
```

Or syntactically valid yet wrong types per the contract:

```json
{"customerId":"C101","lines":"not-an-array"}
```

Separate **three validation levels**:

1. **Syntax:** is the body valid JSON/XML/form according to the parser?
2. **Structure and types:** are required fields present, with the data types and bounds specified by the contract?
3. **Business rules and authorization:** does `customerId` exist, is the SKU valid, is the quantity allowed, and is the caller permitted to create an order for this customer?

Deserializing into an object is only an intermediate step. A DTO may be instantiated successfully yet contain `quantity=-999`, an abnormally long string, disallowed nulls, or another user's ID.

### Automatic Mapping Can Unintentionally Alter Data

Some mappers/frameworks can be configured to:

- Accept the string `"2"` and coerce it into the number `2`.
- Ignore unknown properties.
- Assign default values when fields are missing.
- Accept unrecognized enum values via a fallback policy.
- Convert dates/times using the server's default timezone.

Do not assume all such conversions are universal rules. At critical API boundaries, **configure explicitly**: when coercion is allowed, when to reject, whether unknown fields are ignored, and what element-count and length limits apply.

## 12. Data Contracts, Versioning, and Compatibility

An API can evolve independently of its clients. For instance, initially returning:

```json
{"id":"O-42","status":"PENDING"}
```

A later version adds:

```json
{"id":"O-42","status":"PENDING","estimatedDeliveryDays":3}
```

Older clients **may** continue working if designed to ignore unknown fields; however, a client whose mapper is configured to reject unknown properties can break. Thus even “just adding a field” requires considering compatibility policies across stakeholders.

Changes that easily cause breaking changes:

| Representation change | Risk to older clients |
|---|---|
| Changing `"quantity":2` to `"quantity":"2"` | Changes from number to string |
| Renaming `customerId` to `clientId` | Older clients look up the wrong property |
| Removing an actively used field | Deserializer may fail or receive null |
| Changing `amountMinor` unit from cents to main currency unit | Data still parses but is wrong in business terms |
| Adding enum value `"ON_HOLD"` | Older clients do not recognize it |
| Changing `application/json` to `application/xml` | Client needs a different parser and contract |
| Changing timezone/format of `createdAt` | May misread the instant despite still being a string |

A clear API contract should document: media type, request/response schemas, required fields, data types, nullability, bounds, ordering if significant, versioning, and unknown-field handling. Tools like **OpenAPI/JSON Schema** (for JSON APIs) or **XSD** (for XML) help document and validate structure, yet business validation remains necessary.

### Must Every API Include Class Names in Payloads?

No. The payload `{"customerId":"C101"}` does not need to know whether the server is written in Java or Go. Embedding implementation class names such as `com.example.internal.CreateOrderRequest` in public formats increases client–server coupling, harms compatibility, and can introduce security risks.

## 13. Requests and Responses Have Independent Contracts

An order creation request might contain:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":"C101","lines":[{"sku":"BOTTLE-1","quantity":2}]}
```

The server may return:

```http
HTTP/1.1 201 Created
Location: /orders/O-42
Content-Type: application/json

{"id":"O-42","status":"PENDING"}
```

These are **two independent serialization/deserialization cycles**, because request DTOs and response DTOs serve different purposes. The server is not required to echo back the exact object the client sent. It can normalize values, assign IDs, apply business rules, and omit properties outside the response contract.

If the server simply confirms success and returns no body:

```http
HTTP/1.1 204 No Content
```

The client **must not attempt to deserialize a DTO from an empty body**. Similarly, `304 Not Modified` responses have no message body, and responses to `HEAD` requests carry no body per HTTP semantics.

### Reading `Content-Type` and `Accept` in the Right Direction

- **Request `Content-Type`:** what format is the body the client is sending?
- **Request `Accept`:** what representation types does the client want the server to return?
- **Response `Content-Type`:** what format is the body the server actually returned?

Sending `Accept: application/json` **does not guarantee** the actual response will always be JSON. A reverse proxy can return an HTML error page; the server may redirect to a login page or decline the preference. The client must check status, final URL, and `Content-Type` before deserializing.

## 14. HTTP Error Codes Related to Mapping Boundaries

Common scenarios:

| Status | Situation | Relation to serialization/deserialization |
|---|---|---|
| `400 Bad Request` | Malformed JSON body or unreadable request | Parser rejects request syntax/format |
| `415 Unsupported Media Type` | Endpoint accepts only JSON yet client sends form/XML | Incompatible request `Content-Type` |
| `422 Unprocessable Content` | Valid syntax and media type, yet embedded instructions cannot be processed | Data may violate semantic constraints |
| `413 Content Too Large` | Body exceeds server limit | Must reject before excessive parsing/allocation |
| `406 Not Acceptable` | Server has no response representation matching `Accept` and chooses 406 | Response format negotiation |
| `500 Internal Server Error` | Unexpected server error | Could be mapper/config/code bug, though never infer from status alone |
| `502 Bad Gateway` | Proxy/gateway received an invalid response from upstream | Response body may be proxy HTML instead of API JSON |

Do not force a single fixed status code for all validation errors across every system: an API must document its contract. For example, one API may use `400` for valid JSON missing a required field; another may use `422` for data rule violations. What matters is that the client **reads the status code and error body according to the actual media type**.

### Parser Errors Differ from Connection Errors

A response with status `200 OK` whose body is truncated by a dropped connection can trigger a deserialization error (such as JSON ending with a missing brace). Here the root cause is **incomplete transport**, not necessarily the server serializer emitting invalid JSON.

Distinguish failures cleanly:

```text
HTTP request fails before receiving a response
    → DNS/TLS/timeout/connection reset

Response received but body is incomplete
    → stream/transport interrupted

Full body received, unsupported media type
    → wrong parser chosen / 415 or contract handling

Full body received, invalid JSON/XML syntax
    → parse error

Parsed successfully, invalid schema/business data
    → validation/application error
```

This classification improves logging and retry decisions. Not every error should be retried: retrying a `POST` that creates an order can create duplicate records if the endpoint lacks idempotency or duplicate-locking mechanisms.

## 15. Security Issues During Deserialization

HTTP bodies are **untrusted data**, even after being parsed into objects. Issues to control:

1. **Mass assignment:** do not allow requests to set fields like `isAdmin`, `priceApproved`, or `ownerId` simply because an entity has matching setters; use request DTOs and field allowlists.
2. **Deserialization instantiating arbitrary types:** avoid polymorphic type-metadata configurations driven by untrusted payloads without proper allowlists and safeguards.
3. **Post-parsing injection:** valid JSON/XML can still contain dangerous SQL, HTML, file paths, or expressions; use parameterized queries, contextual output encoding, and validation.
4. **XML entity expansion/XXE:** configure XML parsers to restrict DTDs, external entities, and external resource access according to actual needs.
5. **Resource exhaustion attacks:** limit total bytes, nesting depth, string length, element count, read duration, and timeouts.
6. **Schema confusion and duplicate keys:** a JSON object in text form can repeat property names; libraries may pick first/last or behave differently. Avoid relying on ambiguous payloads.
7. **Data leakage via serialization:** never serialize password hashes, secrets, tokens, cookies, or internal metadata directly; deliberately design response DTOs.
8. **Safe data logging:** avoid logging raw request bodies containing tokens, passwords, or personal data; log error codes, request IDs, and diagnostic details needed safely.

### Specifically: Java Native Serialization Is Not JSON

Java has native serialization, such as `ObjectOutputStream` and `ObjectInputStream`, yet **that is a Java-specific format/mechanism**, not synonymous with HTTP JSON serialization. Never deserialize native Java serialization streams from untrusted sources; arbitrary object deserialization mechanisms carry a substantial attack surface and couple tightly to implementation classes.

If an HTTP protocol truly needs a binary format, choose a well-defined contract format such as Protocol Buffers, CBOR, or a controlled application format with an appropriate media type; do not pick Java native serialization simply because both sides happen to run Java.

## 16. Streaming and Large Data: No Need to Materialize Everything as Objects

When receiving very large JSON lists or binary files, reading the entire body into a `String` and deserializing everything at once can exhaust RAM. The right approach depends on content type:

| Content type | Potentially suitable handling |
|---|---|
| Small JSON | Read bytes, parse, map DTO, validate |
| Large JSON stream | Streaming JSON parser if supported by contract, with size limits |
| Large XML | Streaming XML parser (SAX/StAX) with secure configuration |
| Multipart with large files | Multipart parser streaming file parts to appropriate storage |
| Large `application/octet-stream` | Byte stream, without converting to String |
| `206 Partial Content` response | Assemble byte ranges at exact offsets for the same representation version |

HTTP/1.1 has `Content-Length` or other framing mechanisms such as chunked transfer coding; HTTP/2 and HTTP/3 use their own frames. These details govern **how bytes are transported**, not how JSON maps to `CreateOrderRequest`.

If `Content-Encoding: gzip` is present, the receiver must handle content coding before passing representation bytes to the JSON/XML parser. The length of transmitted bytes can differ from the decompressed content size. `Content-Length`, when present, represents content length in bytes per HTTP semantics, not Java's `String.length()`.

## 17. How Do Content Negotiation and Caching Relate?

A resource can offer different representations:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server returns JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"total":123}
```

At the same URL, another client can send `Accept: application/xml` and receive XML if supported by the server. When **server-driven content negotiation** on `Accept` is used, `Vary: Accept` informs caches that responses depend on this request header.

The deserializer is selected based on **the actual response**, namely `Content-Type`, not merely on the `Accept` header sent by the client. If a cache mistakenly serves HTML to a client expecting JSON, a parse failure may just be a symptom of mismanaged cache variants/configuration.

Caching and validators such as `ETag` apply to the HTTP representation and reusability; they do not guarantee that a **Java object** after deserialization still satisfies all current business rules.

## 18. Verification Workflow for Request–Response with Object Mapping

When integrating an API, trace every layer, from program object to wire body and back:

1. **Define the contract:** endpoint, method, request DTO, response DTO, media type, charset/encoding rules, schema, and business constraints.
2. **Prepare data:** build DTOs containing only permitted fields; choose representations for numbers, timestamps, nulls, and lists.
3. **Serialize:** generate the representation in the chosen format; inspect the raw body in a test environment to verify field names/types.
4. **Encode and send:** transmit exact bytes; request `Content-Type` matches actual bytes; `Accept` states desired response.
5. **Inspect response:** read status, redirects, `Content-Type`, and `Content-Encoding`. Handle bodyless responses separately.
6. **Parse/deserialize:** pick only the parser matching the received media type; never feed HTML or file bytes to a JSON parser.
7. **Validate:** verify schema, bounds, types, null/absent fields, permissions, and business rules.
8. **Classify errors:** identify whether an error occurred at network, framing, format, parser, mapping, or validation so it can be handled and logged usefully.

Example using `curl` to observe a JSON request:

```bash
curl -i 'https://api.example.test/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"customerId":"C101","lines":[{"sku":"BOTTLE-1","quantity":2}]}'
```

`--data-binary` sends the provided content as bytes; **it does not serialize a Java object** or validate schema. `-i` shows response headers to inspect status and media type. The URL in the example is a placeholder; replace it with a real service when practicing.

## 19. Self-Check Scenarios

**Scenario A.** The client serializes `CreateOrderRequest` to JSON and the server deserializes it into a class of the same name. Are they the same Java object in memory?

**Answer:** No. The two objects live in two separate processes/memories. JSON describes selected data; identity, methods, and pointers are not transmitted over HTTP.

**Scenario B.** A JSON request contains `"quantity":"2"`, while the DTO expects `int quantity`. Must the server always accept it?

**Answer:** No. `"2"` is a string in JSON. A mapper might support type coercion if configured, yet an API can require strict numbers and reject it. Never rely on implicit type conversion undefined by the contract.

**Scenario C.** The server returns `204 No Content` and the client invokes a JSON deserializer. Why is that wrong?

**Answer:** `204` has no response body per HTTP semantics. The client must handle that status separately instead of expecting JSON.

**Scenario D.** The client sends `Accept: application/json` and receives `Content-Type: text/html` with `502 Bad Gateway`. Which parser is appropriate?

**Answer:** Do not use a JSON parser for an HTML body. Handle `502` first, note the actual media type, and investigate the proxy/upstream cause.

**Scenario E.** One JSON body has `{"price":0}` and another has `{}`. Should both always map to the same object with `int price = 0`?

**Answer:** Do not assume so; if the contract distinguishes omitting the price from a zero price, use a DTO model or validation that preserves the difference.

**Scenario F.** A DTO has an `isAdmin` field and the client sends `{"isAdmin":true}`. Does valid JSON mean the client has permission to elevate to admin?

**Answer:** No. Successful deserialization does not replace authorization. Request DTOs and business logic must forbid clients from modifying privileges when unauthorized.

**Scenario G.** Two APIs both return `application/json`, but one response has `{"id":"1"}` and the other has `{"id":1}`. Can they be treated as the same contract?

**Answer:** Not automatically. One returns a string and the other returns a number. Matching media types confirm only **JSON syntax**, not equivalent schemas or field types.

**Scenario H.** An object has two properties referencing the same child object. After JSON deserialization, are both properties guaranteed to point to the same instance?

**Answer:** No. Preserving identity requires explicit reference representation and mapping strategies. Standard JSON does not store Java object identity.

## Key Takeaways

- **Serialization** converts program data into an interchange representation; **deserialization** reads a representation to construct new values/objects on the receiving side. HTTP transports bytes and headers, not raw objects in RAM.
- **`Content-Type`** describes the body format; **`Accept`** indicates the desired response format; status codes communicate exchange outcomes. Inspect all three before mapping.
- DTOs define **the API boundary**: select allowed fields, standardize data types, and decouple internal entities from public representations.
- Successful parsing **does not mean data is valid or trustworthy**. After syntax, validate schema, value ranges, permissions, and business rules.
- Nulls, absent fields, numeric precision, dates/times, new enum values, reference cycles, and duplicate fields all require explicit contracts.
- When failures happen, distinguish network/transport, media type, encoding, parsing, mapping, and validation; do not blame everything on the serializer.

### References

- [RFC 9110 — HTTP Semantics: Content-Type, Accept, representations, status codes](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [Jackson Databind documentation](https://github.com/FasterXML/jackson-databind)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [JSON Schema](https://json-schema.org/learn/getting-started-step-by-step)
