# Empty Bodies, Null Properties, and Omitted Properties

When sending requests to an HTTP API, three ways of expressing "no data" are frequently confused: **a request with no body**, **a structured JSON body containing a `null` value**, and **a property omitted from JSON**. They can lead to three distinct business behaviors: taking no action, clearing a stored value, or keeping the existing value. In addition, a 0-byte body, JSON `{}`, JSON `null`, an empty string `""`, and an empty array `[]` are not the same concept.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The goal is to design reliable integration clients with JDK `HttpClient`, Spring `RestClient`, and `WebClient`: choosing the right representation, defining POST/PUT/PATCH contracts, handling Jackson, Content-Type, retries, observability, and testing abnormal request scenarios.

## 1. Six States Commonly Lumped Together as "Empty"

Consider the endpoint `PATCH /customers/42`. The following requests may look similar at the business layer yet differ in bytes and meaning:

| Case | Body on the Wire | Initial Distinguishable Meaning |
| --- | --- | --- |
| **No body sent** | No byte payload | No resource representation provided. Server decides whether to accept or reject. |
| **0-byte body** | Empty byte sequence, sometimes expressed with `Content-Length: 0` | No valid JSON bytes to parse; content-wise often indistinguishable from no-body. |
| **JSON `null`** | `null` (4 UTF-8 bytes) | The entire JSON value is `null`. Not equivalent to an empty body. |
| **JSON `{}`** | `{}` (2 bytes) | A valid JSON object with no properties. |
| **JSON `{"email":null}`** | Object containing key `email` with JSON null | Client **explicitly mentions** `email`; effect depends on contract. |
| **JSON `{"name":"An"}`** | Object without key `email` | Client **omits** `email`; effect depends on contract. |

In HTTP/1.1, a request can end right after the headers without content, or it can carry `Content-Length: 0`. At the application layer, both usually leave **0 bytes to read**; clients, servers, and frameworks do not always expose a consistent distinction. Over HTTP/2 and HTTP/3, framing does not rely on `Content-Length` the way HTTP/1.1 does. Therefore, **do not build business logic around distinguishing no-body from a zero-byte body via headers alone**. Define explicitly whether the endpoint accepts empty content or not.

Other easily missed cases:

- `{"email":""}`: property present with an **empty string** value, different from `null`.
- `{"roles":[]}`: property present with an **empty array**, which may mean "remove all roles" if defined by the contract.
- `{"enabled":false}` and `{"count":0}`: real values, not omitted.
- `{"settings":{}}`: an empty nested object, which may replace the entire nested object or change nothing depending on update semantics.
- Whitespace only (e.g., a single space or newline): byte count **greater than 0**, yet not a standalone valid JSON value.

Across client, serializer, gateway, server, and ORM layers, if even one layer silently turns `null` into omitted (or vice versa), the API can behave erroneously. The client's job is to produce **the exact message required by the contract**.

## 2. Two Layers of Absence: No Body and No Property

Two independent questions must be answered:

1. **Does the request carry a representation body?** If not, you cannot automatically infer the body means `{}`, `null`, or an empty string.
2. **If the body is a JSON object, is each property present?** A property can be absent (omitted), present with `null`, or present with a concrete value.

Example of an existing customer:

```json
{
  "id": 42,
  "displayName": "Lan",
  "phone": "0900000000",
  "marketingEnabled": true
}
```

The client wants to **change the display name, keep the phone number, and keep the marketing flag**. Under a "update only sent properties" contract, the right payload is:

```json
{
  "displayName": "Lan Anh"
}
```

Sending `"phone": null` could be interpreted as a request to **delete the phone number**. Sending `"marketingEnabled": false` because a Java `boolean` defaulted to false could accidentally **disable marketing opt-in**. Serializing an entire object whose Java properties are `null` without checking the contract can wipe out stored values the user never asked to clear.

The exact same JSON object can mean something different if the endpoint is designed for **full replacement**: omitted properties may be reset to defaults or deleted. Thus, **you cannot conclude omitted = preserve from JSON alone**; you must read the API's update rules.

## 3. HTTP Methods Do Not Dictate the Meaning of `null`

HTTP defines general semantics for methods, whereas the detailed meaning of each JSON field is determined by the **API contract**.

| Method | Normal HTTP Semantics | What to Agree On Regarding Body/Null/Omitted |
| --- | --- | --- |
| `GET` | Retrieve resource representation | Request content has no defined general semantics; normally use URI/query/headers instead of a body. |
| `POST` | Submit representation for target resource to process | Creation, command execution, or search depending on endpoint; `null` and omitted may follow custom rules. |
| `PUT` | Create/replace target resource state with enclosed representation | Usually models full fields; omitted fields may be deleted or defaulted per schema, not patched by default. |
| `PATCH` | Apply a set of changes to the resource | Must define the **patch format** and how to distinguish delete, keep unchanged, and set null. |
| `DELETE` | Request removing target URI's association with its resource | Request content has no defined general semantics; avoid relying on a body without an explicit contract. |

For instance, two APIs both accepting `PATCH /customers/42` may use different formats:

- `Content-Type: application/merge-patch+json`: follows **JSON Merge Patch (RFC 7396)**; in an object patch, a property with `null` signifies deleting that property.
- `Content-Type: application/json-patch+json`: follows **JSON Patch (RFC 6902)**; the `remove` operation deletes, while `replace` with `value: null` keeps a property present with a JSON null value.
- `Content-Type: application/json`: may use custom API update rules; **do not assume** null = delete or null = preserve purely from the PATCH method.

With `PUT`, one server may require all mandatory properties, while another defaults omitted properties. With resource-creating `POST`, null may violate a constraint or mean "unknown." Decisions must come from API documentation and contract tests.

## 4. JSON Merge Patch: `null` Means Delete

JSON Merge Patch is defined in RFC 7396. For an **object patch**, fields behave as follows:

- **Omitted:** leave the corresponding property unchanged.
- **Non-`null` value:** add/replace, or recursively merge for nested objects.
- **`null` value:** remove the member with that name from the target object if present.

Suppose the pre-update data is:

```json
{
  "displayName": "Lan",
  "phone": "0900000000",
  "address": {
    "city": "HCM",
    "ward": "Bến Nghé"
  }
}
```

Request:

```http
PATCH /customers/42 HTTP/1.1
Host: api.example
Content-Type: application/merge-patch+json

{"phone":null,"address":{"ward":"Bến Thành"}}
```

Expected result under the Merge Patch algorithm:

```json
{
  "displayName": "Lan",
  "address": {
    "city": "HCM",
    "ward": "Bến Thành"
  }
}
```

`phone` is removed; `displayName` and `address.city` remain untouched. A `{}` payload is a no-op when the target is an object, yet an **empty body** is not a valid patch object. JSON arrays in Merge Patch are treated as values to **replace wholesale**, with no mechanism to delete a single array element via `null`.

**Important limitation:** Merge Patch is unsuitable when you need to explicitly **keep a member with a JSON null value**. Because `null` inside an object patch is a delete instruction, choose another format (such as JSON Patch) or another API contract when null is a valid business value.

### JSON Patch: Explicit Operations

For example, to set `phone` to JSON null **while keeping the key**, and delete `address.ward`:

```http
PATCH /customers/42 HTTP/1.1
Host: api.example
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/phone","value":null},
  {"op":"remove","path":"/address/ward"}
]
```

These are two distinct operations: `replace` changes the member's value to null; `remove` deletes the member from the object. JSON Patch uses JSON Pointer for `path`; `~` and `/` characters inside property names must be escaped under JSON Pointer rules. Confirm the server supports that media type; you cannot simply swap `Content-Type` and expect the backend to understand.

### Empty Object, Null Literal, and Absent Body in PATCH

| Payload | With a JSON Merge Patch API |
| --- | --- |
| No body | No patch document to apply; normally rejected with a contract error. |
| `{}` | Makes no changes to the target object (if the target was an object). |
| `{"phone":null}` | Deletes the `phone` property on the target object. |
| `{"phone":""}` | Sets `phone` to an empty string. |
| Literal `null` | Replaces the **entire target** with JSON null per the merge patch algorithm; not a "no-op." |

The final row illustrates the general rule: if the patch is not an object, the algorithm returns the patch value itself as the new target. However, a specific resource endpoint may reject a schema-invalid result instead of accepting a top-level null.

## 5. HTTP Framing, Content-Type, and JSON Parsing

A valid JSON body must contain **one complete JSON value**: object, array, string, number, boolean, or literal null. A 0-byte sequence **is not** a JSON value.

Compare request bodies and media types:

| Content-Type | Actual Body | Conclusion at JSON Layer |
| --- | --- | --- |
| Not declared | No body | No JSON representation to deserialize. |
| `application/json` | 0 bytes | No JSON value; parser may report EOF/empty input. |
| `application/json` | `null` | One valid JSON value, equal to null. |
| `application/json` | `{}` | One valid JSON object with zero properties. |
| `application/json` | `{"name":null}` | One valid JSON object with field name = null. |
| `text/plain` | `null` | Four-character plain text string if handled as text/plain; not JSON null. |

`Content-Type` describes the media type of the representation sent. `Accept` describes the response format the client wants. Setting `Content-Type: application/json` **does not create a JSON body**; nor can the server infer `{}` from that header. Conversely, using `application/json` on an empty-string body can trigger `400 Bad Request` or another parse error depending on the framework. A syntactically valid JSON body that violates schema rules may receive `422 Unprocessable Content` or `400`, depending on the API.

Regarding transport:

- `Content-Length: 0` states a content length of zero in the corresponding framing; **it does not express a JSON null value**.
- `Content-Length: 4` with body `null` (4 UTF-8 bytes) represents a JSON null value when the media type is JSON.
- HTTP/1.1 may use transfer coding to delimit content instead of `Content-Length`; HTTP/2 uses protocol frames.
- Never set `Content-Length` manually on high-level HTTP clients where the body publisher/connector manages bytes and framing; length must be the **byte length**, not the Unicode character count.

**Design consequence:** an endpoint accepting a bodyless `POST` and one requiring a JSON object have two different contracts. When testing, verify body bytes, media type, status, and business behavior—do not merely compare string content after automatic framework conversion.

## 6. JDK `HttpClient`: Constructing the Exact Body to Send

JDK `HttpClient` does not automatically serialize Java objects to JSON. You must choose an appropriate `BodyPublisher` and encoding, typically paired with a JSON library like Jackson rather than assembling JSON strings manually.

### Comparing No Body, 0 Bytes, JSON `null`, and Empty Object

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.charset.StandardCharsets;

URI endpoint = URI.create("https://api.example/commands");

// Send no body content.
HttpRequest noBody = HttpRequest.newBuilder(endpoint)
        .POST(BodyPublishers.noBody())
        .build();

// 0-byte body: intentionally illustrates an empty payload.
// Content-Type JSON does NOT turn 0 bytes into valid JSON.
HttpRequest zeroBytes = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/json")
        .POST(BodyPublishers.ofByteArray(new byte[0]))
        .build();

// Send JSON literal null: actually 4 bytes.
HttpRequest jsonNull = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/json")
        .POST(BodyPublishers.ofString("null", StandardCharsets.UTF_8))
        .build();

// Send empty JSON object: actually 2 bytes.
HttpRequest emptyObject = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/json")
        .POST(BodyPublishers.ofString("{}", StandardCharsets.UTF_8))
        .build();
```

Creating these `HttpRequest` instances **does not automatically send network requests**. They are dispatched only upon calling `client.send(...)` or `client.sendAsync(...)`. `noBody` and `zeroBytes` may produce wire-indistinguishable requests with respect to the body depending on framing and implementation; the difference lies in how the code expresses intent. Do not write tests requiring the two to produce different `Content-Length` headers.

In the snippet above, `Content-Type: application/json` on `zeroBytes` **demonstrates a contract-violating state** if the server requires parsing JSON; it is not a valid pattern for sending data in applications. Sending JSON `null` is likewise valid only if the endpoint **permits the entire document to be null**.

### Building a JSON Patch with Explicit Field Intent

Suppose the client needs to change the display name, **delete** the phone number, and **leave marketing opt-in unchanged** using JSON Merge Patch:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

ObjectMapper mapper = new ObjectMapper();
ObjectNode patch = mapper.createObjectNode();

patch.put("displayName", "Lan Anh");
patch.putNull("phone");           // Present with JSON null => delete in Merge Patch.
patch.remove("marketingEnabled"); // Absent => keep unchanged.

String json = mapper.writeValueAsString(patch);
// {"displayName":"Lan Anh","phone":null}

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example/customers/42"))
        .header("Content-Type", "application/merge-patch+json")
        .header("Accept", "application/json")
        .timeout(Duration.ofSeconds(3))
        .method("PATCH", BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();
```

If the server uses a different contract—for instance, `null` = set value to null **without deleting the member**—follow that contract instead of mechanically assuming Merge Patch semantics. The URI above is a fixed example; for dynamic IDs, encode and construct path segments safely.

An `HttpClient` should be reused across the application to manage connections. Picking a body publisher does not replace configuring connect timeouts, deadlines, authentication, and error handling:

```java
// Use a shared HttpClient instance.
var response = sharedClient.send(
        request, java.net.http.HttpResponse.BodyHandlers.ofString());

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new IllegalStateException(
            "Update failed with HTTP " + response.statusCode());
}
```

This snippet assumes `sharedClient` was created earlier; the example focuses on sending and reading status. In production, distinguish `400`, `401`, `409`, `415`, `422`, `429`, and `5xx` per contract rather than treating all non-2xx responses as retryable errors.

## 7. Spring `RestClient` and `WebClient`

In Spring, serializers/message converters or codecs generate JSON bytes from objects. Consequently, **the exact same Java DTO** can emit different JSON when Jackson configuration changes.

### `RestClient`: Omitting vs Supplying a Body

Spring Framework 6.1+ example with Jackson on the classpath:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create("https://api.example");

// Command-style endpoint designed to require no request body.
client.post()
        .uri("/jobs/refresh")
        .retrieve()
        .toBodilessEntity();

ObjectMapper mapper = new ObjectMapper();
ObjectNode payload = mapper.createObjectNode();
payload.put("displayName", "Lan Anh");
payload.putNull("phone");

// PATCH with JSON Merge Patch; null deletes per RFC 7396.
client.patch()
        .uri("/customers/{id}", 42)
        .contentType(MediaType.parseMediaType("application/merge-patch+json"))
        .body(payload)
        .retrieve()
        .toBodilessEntity();
```

`RestClient.post().uri(...).retrieve()` without `body(...)` expresses a call that supplies no request body. When `body(payload)` is used, the message converter handles serialization. If an API requires a literal `{}` body, send an empty object explicitly; **do not expect Spring to emit `{}` simply because `body(...)` was omitted**.

For endpoints that return no response body, `toBodilessEntity()` consumes the response while exposing status and headers. That is a mechanism for **reading the response**, not a way to create an empty request body.

### `WebClient`: Bodies and When Requests Execute

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://api.example")
        .build();

Mono<Void> refresh = client.post()
        .uri("/jobs/refresh")
        .retrieve()
        .bodyToMono(Void.class);

ObjectNode payload = new ObjectMapper().createObjectNode();
payload.put("displayName", "Lan Anh");
payload.putNull("phone");

Mono<Void> update = client.patch()
        .uri("/customers/{id}", 42)
        .contentType(MediaType.parseMediaType("application/merge-patch+json"))
        .bodyValue(payload)
        .retrieve()
        .bodyToMono(Void.class);
```

`Mono` in the example describes asynchronous work; requests normally execute only upon subscription. Adding `retry(...)` or subscribing multiple times can dispatch extra requests. Thus, for update operations, check idempotency and attempt state first.

**Codec note:** `bodyValue(payload)` goes through `WebClient`'s configuration, including its JSON encoders. If the application configures a non-default codec/ObjectMapper, test the exact generated body. Do not assume every `Object` or `String` serializes into the same JSON representation.

## 8. Jackson: `null`, Omitted Fields, and Serialization Policies

Jackson normally serializes Java `null` properties as JSON null unless configured to exclude them. However, `@JsonInclude` on a class, property, or `ObjectMapper` changes the output.

Consider these DTOs:

```java
import com.fasterxml.jackson.annotation.JsonInclude;

record CustomerUpdateDefault(
        String displayName,
        String phone,
        Boolean marketingEnabled) {}

@JsonInclude(JsonInclude.Include.NON_NULL)
record CustomerUpdateSkipNull(
        String displayName,
        String phone,
        Boolean marketingEnabled) {}
```

When the components are `("Lan Anh", null, null)`:

| DTO Type and Config | Typical JSON |
| --- | --- |
| `CustomerUpdateDefault` with default Jackson | `{"displayName":"Lan Anh","phone":null,"marketingEnabled":null}` |
| `CustomerUpdateSkipNull` | `{"displayName":"Lan Anh"}` |

This **cannot be treated as a cosmetic difference**. With Merge Patch, the default DTO requests deleting `phone` and `marketingEnabled`, whereas the `NON_NULL` DTO requests keeping both fields unchanged.

### `NON_NULL` Cannot Represent Both "Delete" and "Unchanged"

If business logic needs to distinguish **three states** per field—omitted, null, and value—a plain `String` or `Boolean` field in a regular DTO is insufficient once input binding loses property presence information.

For example, a DTO receiving both `{}` and `{"phone":null}` typically ends up with `phone == null` after binding. From that value alone, you cannot tell whether the caller omitted the field or intentionally passed null. Adding `@JsonInclude(NON_NULL)` only causes Jackson **during serialization** to drop null fields; it does not recover original presence metadata.

When three states must be preserved, consider:

- **`ObjectNode`/`JsonNode`:** tracks property presence and JSON value directly; fits patch APIs with flexible schemas.
- **`Map<String, Object>`:** uses `containsKey` to distinguish absent keys from keys mapped to `null`; requires explicit type checking and validation.
- **Presence-tracking wrappers:** use a three-state model or a utility such as `JsonNullable<T>` if the project adopts the dependency and configures Jackson accordingly. Never equate `Optional.empty()` with "the caller intentionally sent JSON null."

### Checking Presence with Jackson Trees

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
JsonNode node = mapper.readTree(
        "{\"phone\":null,\"marketingEnabled\":false}");

System.out.println(node.has("phone"));                // true: key exists
System.out.println(node.get("phone").isNull());       // true: JSON null
System.out.println(node.hasNonNull("phone"));         // false
System.out.println(node.has("displayName"));          // false: key omitted
System.out.println(node.path("displayName").isMissingNode()); // true
System.out.println(node.has("marketingEnabled"));     // true
System.out.println(node.get("marketingEnabled").asBoolean()); // false
```

`hasNonNull` returns `false` for **both** null properties and nonexistent properties, so **you cannot rely on `hasNonNull` alone to decide deletion**. To tell them apart, check `has` first and then check `get(...).isNull()`.

With `Map`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> data = new HashMap<>();
data.put("phone", null);

System.out.println(data.containsKey("phone")); // true
System.out.println(data.containsKey("email")); // false
```

Note that Java's `Map.of("phone", null)` **forbids null values** and throws an exception; use an appropriate mutable map or a Jackson tree when explicit JSON null values are needed.

### Other Inclusion Modes Also Have Consequences

- `Include.NON_NULL` omits Java null properties during serialization.
- `Include.NON_EMPTY` can also omit empty strings, empty collections/maps, and serializer-defined "empty" values; **dangerous when a client intentionally needs to send `""` or `[]`**.
- `Include.NON_ABSENT` can omit absent references like `Optional.empty()` when Jackson is configured with supporting modules; it does not magically create a three-state PATCH model.
- `Include.ALWAYS` enforces inclusion per configuration, yet when deserializing into a normal DTO, losing "property present" information remains a separate problem.

**Design rule:** DTOs for create, replace, and patch operations should have dedicated contracts rather than blindly reusing one `@JsonInclude(NON_NULL)` DTO across all endpoints.

## 9. Schemas, Validation, and API Agreements

A reliable API client must know **which fields are required**, **which fields are nullable**, and **which fields may be omitted**. These are three orthogonal axes:

1. **Required/presence:** must the property appear in the JSON object, or may it be absent?
2. **Nullable/value domain:** if the property appears, is `null` a valid value?
3. **Operation semantics:** what do omitted, null, and non-null properties do to existing state?

An OpenAPI 3.1 / JSON Schema definition can express the first two axes like this:

```yaml
type: object
required:
  - displayName
properties:
  displayName:
    type: string
    minLength: 1
  phone:
    type:
      - string
      - "null"
  marketingEnabled:
    type: boolean
```

According to this schema:

- `displayName` is **required** and must be a non-empty string per `minLength: 1`.
- `phone` **may be omitted**; if present, it may be a string or JSON null.
- `marketingEnabled` **may be omitted**; if present, it must be a boolean, including `false`.

The schema above **does not yet specify** whether `phone: null` means deleting the phone number or storing JSON null; that meaning belongs in the update contract, e.g., "endpoint uses JSON Merge Patch." In OpenAPI 3.0, nullable syntax differs from OpenAPI 3.1 (commonly `nullable: true`); do not copy syntax across versions.

`requestBody.required` in OpenAPI is a **requirement on providing a request body**, independent of the `required` property list inside the schema. An endpoint with a required request body that allows `{}` still has a different contract from one requiring `displayName`.

### Bean Validation Does Not Automatically Recover Omitted Information

Server-side Java example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

record CreateCustomerRequest(
        @NotBlank String displayName,
        @NotNull Boolean marketingEnabled) {}
```

If a controller uses Bean Validation (e.g., `@Valid`), both omitted properties and explicit null properties fail those constraints. That makes sense for a **creation endpoint with mandatory fields**.

However, if a controller receives `CustomerPatchRequest(String phone)`, both `{}` and `{"phone":null}` can bind to Java `phone == null`. To handle the two cases differently, the server must preserve **presence** metadata using a tree, map, or wrapper, or define a dedicated patch schema.

In particular, avoid primitive `boolean` or `int` fields in PATCH DTOs when **omitted** must differ from `false`/`0`: primitives always hold a default value and easily trigger unintended updates.

## 10. Error Handling, Retries, Security, and Observability

### Distinguishing Body Errors from Network Errors

A request can fail at different layers:

| Symptom | What to Check |
| --- | --- |
| HTTP `400` with EOF/JSON parse message | Was a valid body actually sent? Were 0 bytes accidentally sent with JSON Content-Type? |
| HTTP `415 Unsupported Media Type` | Is `Content-Type` truly `application/json`, `application/merge-patch+json`, or a format supported by the server? |
| HTTP `422 Unprocessable Content` or `400` with validation errors | Does the schema require properties to be present, non-null, or a different type? |
| HTTP `409 Conflict`/`412 Precondition Failed` | Resource state/version changed; check ETag, `If-Match`, and concurrency contract. |
| Timeout/connection reset | Does not prove the server **did not process** the request; the previous attempt's outcome may be indeterminate. |
| HTTP `2xx` but wrong resulting state | Serialization omitted an intentional null, or the server interpreted null differently from the contract. |

These statuses are **possible examples** depending on the API, not mandatory HTTP mappings for every failure.

### Retries Are Especially Sensitive for PATCH and POST

If a customer-creation `POST` times out after dispatch, resending the exact same request can create a duplicate record. Use a **server-supported** idempotency key or query business state before retrying.

With `PATCH`:

- Repeating the same JSON Merge Patch normally yields the same final state on a target **not modified concurrently by another actor**; however, the server might still emit side effects per call or encounter race conditions.
- A JSON Patch containing `remove` may **fail on the second attempt** once the property is gone; the operation is not inherently idempotent.
- If PATCH updates sensitive state, consider ETag/`If-Match` or a version check to avoid overwriting newer updates.

Retries must be bounded with a total deadline, backoff/jitter, and dedicated handling for `429`/`503`. **Never auto-retry every request simply because an exception occurred.** Combine method rules, body format, idempotency policies, and knowledge of prior attempt outcomes.

### Logging Properly Without Leaking Data

A body containing `null` or omitted fields can reflect sensitive actions like "delete phone number," so do not print full bodies into default logs. Track structured telemetry:

- Endpoint template, method, media type, status code, latency, attempt number, and correlation ID.
- Body byte count sent; alert on anomalies if the API expects non-empty content.
- Failure category: no-body, invalid JSON, validation, conflict, timeout, retry; keep metric labels bounded in cardinality.
- When auditing field changes is required, log only **modified field names** or data allowed by data policy; mask tokens, cookies, passwords, and personal data.

When encrypting JSON or signing requests, every byte matters. `{"phone":null}` and `{}` are not equivalent, and field order or whitespace also changes signatures if the protocol computes HMAC over raw bytes. When canonicalization is required, client and server must use the exact same algorithm, charset, and transmitted bytes.

## 11. Layered Testing: From JSON Trees to Real Requests

### Unit Test: Omitted vs Explicit Null Properties

Small test with JUnit Jupiter and Jackson:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class NullVsMissingTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void explicitNullDiffersFromMissingField() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode withNull = mapper.readTree("{\"phone\":null}");
        JsonNode withEmptyString =
                mapper.readTree("{\"phone\":\"\"}");

        assertFalse(missing.has("phone"));
        assertTrue(missing.path("phone").isMissingNode());

        assertTrue(withNull.has("phone"));
        assertTrue(withNull.get("phone").isNull());

        assertTrue(withEmptyString.has("phone"));
        assertTrue(withEmptyString.get("phone").isTextual());
        assertEquals("", withEmptyString.get("phone").asText());
    }

    @Test
    void patchCanRepresentDeleteAndUnchanged() {
        var object = mapper.createObjectNode();
        object.putNull("phone");

        assertTrue(object.has("phone"));   // Requests deletion (Merge Patch).
        assertFalse(object.has("email"));  // Leaves email unchanged.
    }
}
```

Serialization tests for DTOs should use an `ObjectMapper` or Spring JSON codec **configured identically to the application**, rather than a bare default mapper that does not reflect production behavior.

### Integration Test: Observing the Raw HTTP Body

MockWebServer (OkHttp) or WireMock can act as a test server to inspect the real body, rather than only inspecting Java objects before serialization. Example with MockWebServer, JUnit Jupiter, and the JDK client:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class RequestBodyWireTest {
    @Test
    void sendsLiteralJsonNullAsFourBytes() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse().setResponseCode(200));

            var request = HttpRequest.newBuilder(
                    server.url("/payload").uri())
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "null", StandardCharsets.UTF_8))
                    .build();

            var response = HttpClient.newHttpClient().send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(200, response.statusCode());

            RecordedRequest recorded =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("application/json",
                    recorded.getHeader("Content-Type"));
            assertEquals("null", recorded.getBody().readUtf8());
        }
    }
}
```

This example requires `okhttp3:mockwebserver` and JUnit test dependencies. To avoid timing flakiness or live network dependencies, use a local fake server with bounded timeouts. You can reuse one client across multiple tests if testing connection pooling; this snippet solely demonstrates **actual body bytes**.

### Minimum Test Matrix

| Input | Required Assertion |
| --- | --- |
| No `body(...)` / `noBody()` | Request has 0 bytes of content; server handles per contract |
| Publisher emitting 0 bytes | Not secretly converted into `{}` by a serializer |
| JSON literal `null` | Body is actually `null`; server responds per contract |
| JSON object `{}` | Body is 2 bytes and parses as an empty object |
| Omitted field | JSON lacks the field name; server keeps it if required by patch contract |
| Explicit null field | JSON contains key with null value; server deletes or stores null per media type |
| Empty string, empty array, `false`, `0` | Not accidentally dropped by serializer/mapper |
| Jackson `NON_NULL`/`NON_EMPTY` | Tests prove intentional updates are not silently lost |
| Wrong Content-Type, 0-byte body expecting JSON | Server returns expected error rather than silently writing defaults |
| Retrying JSON Patch containing `remove` | Outcome/error behavior matches idempotency contract |
| Timeout after sending POST | No duplicate side effects when retrying via supported mechanisms |
| Separate response body and request body | Tests verify both outbound and inbound directions, never confusing `toBodilessEntity()` with a bodyless request |

Only assert `Content-Length: 0` when the protocol/transport and contract **strictly require** it. From an API perspective, verifying the byte content, media type, and receiver behavior is far more resilient.

## 12. Case Study: Updating a Customer Profile

The system exposes:

```http
PATCH /profiles/42 HTTP/1.1
Host: profile.example
Content-Type: application/merge-patch+json
```

Current state:

```json
{
  "displayName": "Lan",
  "phone": "0900000000",
  "marketingEnabled": false,
  "roles": ["customer"]
}
```

The user wants to **change `displayName` to "Lan Anh", delete the phone number**, and leave marketing opt-in and roles untouched.

### Correct Payload with JSON Merge Patch

```json
{
  "displayName": "Lan Anh",
  "phone": null
}
```

Here:

- `displayName` is present with the new value.
- `phone` is present with `null` to request **deletion**.
- `marketingEnabled` is omitted to preserve `false`.
- `roles` is omitted to preserve the existing array.

Expected result:

```json
{
  "displayName": "Lan Anh",
  "marketingEnabled": false,
  "roles": ["customer"]
}
```

### Wrong Approaches and Why

1. `{}`: changes nothing; neither name nor phone is updated.
2. `{"displayName":"Lan Anh"}`: changes the name but **does not delete phone**.
3. A DTO with `phone == null` serialized via `@JsonInclude(NON_NULL)`: the serializer produces option (2), causing a silent business bug.
4. `{"marketingEnabled":false,"roles":[]}`: although `false` matches the current state, `roles: []` requests **removing all roles** under Merge Patch semantics. Never send fields you do not intend to change.
5. Literal `null`: does not mean "delete the phone field"; it patches the entire resource value and is normally rejected by endpoint schema validation.

**Follow-up exercise:** if the business requires keeping the `phone` member while assigning it JSON null (instead of deleting it), design the API using JSON Patch or a dedicated operation capable of expressing that intent, and test the resource state after the update. Never use Merge Patch expecting the server to contradict RFC 7396.

## 13. Pre-Implementation Design Checklist

- [ ] Determined whether the request has a body and how the endpoint handles **0 bytes**.
- [ ] Distinguished **absent body**, JSON literal `null`, `{}`, `null` property, and **omitted** property.
- [ ] Defined POST/PUT/PATCH alongside **Content-Type** and exact semantics; never assumed every PATCH is Merge Patch.
- [ ] For Merge Patch, sent only changed fields and understood `null` means **delete member**.
- [ ] When storing JSON null as a value is needed, chose a contract capable of expressing it, such as JSON Patch.
- [ ] Verified Jackson `@JsonInclude`, defaults, nullable/required rules, and three-state DTOs.
- [ ] Set the right Content-Type; never treated zero-byte input as valid JSON simply because the header says `application/json`.
- [ ] Tested actual transmitted bytes and server behavior for `""`, `[]`, `false`, `0`, null, and omitted fields.
- [ ] Applied deadlines, authentication, retry limits, idempotency, and HTTP client concurrency controls.
- [ ] Monitored parse/schema errors and contract mismatches without logging sensitive bodies or tokens.

### References

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) – meaning of methods, content, media types, and HTTP status codes.
- [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) – JSON values and literal `null`.
- [RFC 7396 – JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) – semantics of omitted and null properties during updates.
- [RFC 6902 – JavaScript Object Notation (JSON) Patch](https://www.rfc-editor.org/rfc/rfc6902) – `add`, `remove`, `replace`, and null values.
- [JDK `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) – no-body, byte array, and string publishers.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) – `RestClient` and message converters.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) – `WebClient` and body encoders.
- [Jackson `JsonInclude`](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations) – inclusion rules during serialization.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.1.html) – requestBody, JSON Schema, and nullable types.
