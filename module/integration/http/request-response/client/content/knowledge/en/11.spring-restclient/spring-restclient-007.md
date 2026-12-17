# HttpMessageConverter and ParameterizedTypeReference

An HTTP API may return valid JSON yet a Java application still hits a data conversion error, or receives `List<LinkedHashMap>` instead of `List<UserDto>`. The cause usually lies not in the network, but in the **requested Java type**, the **response `Content-Type`**, and Spring's `HttpMessageConverter` selection mechanism. With `RestClient`, request generation and response decoding happen through the same message converter system used across many parts of Spring MVC.

This lesson belongs to the **Spring RestClient** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, focusing on building reliable integration HTTP clients: representing URIs, headers, requests/responses, authentication, timeouts, retries, connection pooling, error handling, observability, and abnormal network testing. The focus is how converters read/write HTTP content and how `ParameterizedTypeReference<T>` preserves generic type information at runtime. Examples use Java 17+ and Spring Framework 6.1+; other major versions may change converter names or default configurations.

> **Core principle:** `Content-Type` says *what format the body is in*; target type `T` says *what Java data the application wants to read the body into*. Converters only work properly when those two pieces of information are compatible. When `T` has nested generics like `List<UserDto>`, passing `List.class` alone is usually **not enough**.

## 1. Where does HttpMessageConverter sit in the RestClient lifecycle?

`RestClient` is a fluent-style synchronous HTTP client API. It uses a `ClientHttpRequestFactory` to execute requests over the network, and `HttpMessageConverter` instances to convert between **Java values** and **HTTP message bodies**.

```mermaid
flowchart TD
    A["Application: client.post().body(dto)"] --> B["Select HttpMessageConverter for writing"]
    B --> C["Java DTO to bytes + matching Content-Type"]
    C --> D["ClientHttpRequestFactory: send HTTP"]
    D --> E["Receive status, headers, body"]
    E --> F{"HTTP status accepted?"}
    F -->|"Error per status handler"| G["Map HTTP error / exception"]
    F -->|"Continue reading"| H["Select HttpMessageConverter for reading"]
    H --> I["Body bytes to T or ParameterizedTypeReference<T>"]
    I --> J["Application validates data and business outcome"]
```

Three responsibilities must be distinguished:

1. **HTTP transport** handles DNS, TCP/TLS, connection pooling, timeouts, redirects, and I/O. Changing converters does not change connection settings.
2. **Message conversion** handles data representations such as JSON, text, byte arrays, forms, and resources. Converters do not decide whether a business transaction succeeded.
3. **Status/error handling** decides which HTTP statuses raise errors and how error information is surfaced. `RestClient.retrieve()` treats 4xx/5xx as exceptions by default; a working converter does not turn error JSON into a success DTO.

A request can be sent successfully, receive `200 OK`, and fail at deserialization because the JSON schema does not match the DTO; that is a **conversion or data contract error**, not evidence the server never received the request. Conversely, for a payment-creation request, a read timeout before receiving a response can leave the business outcome indeterminate even though no converter errored.

## 2. Converter selection by target type and media type

Spring has several `HttpMessageConverter` implementations. Common ones in the Spring Framework 6.x ecosystem:

| Converter | Primary data/representation type | Common media types | Notes |
| --- | --- | --- | --- |
| `StringHttpMessageConverter` | `String` | `text/plain` and configured text types | Reads verbatim string; does not turn JSON strings into DTOs automatically |
| `ByteArrayHttpMessageConverter` | `byte[]` | Various media types | Useful for raw bytes; response size must be bounded |
| `MappingJackson2HttpMessageConverter` | Objects/records/collections via Jackson | `application/json`, compatible `application/*+json` types | Can read generics when supplied full `Type` metadata |
| `ResourceHttpMessageConverter` | `Resource` | Resource/binary content | Requires understanding buffering and response lifecycle for large downloads |
| `FormHttpMessageConverter` | Key-value forms and supported multipart | `application/x-www-form-urlencoded`, `multipart/form-data` | Distinguish form encoding from JSON |
| XML converters (if dependencies exist) | Objects or XML | `application/xml`, `text/xml` per converter | Not present by default in every project |

The actual list depends on dependencies, versions, and `RestClient.Builder` configuration. For instance, the Jackson JSON converter is only available when compatible Jackson libraries are present; newer Spring versions may use different JSON converter types. **Do not assume "having RestClient" means "every format is supported".**

### Reading and writing are two separate decisions

Contractually, converters expose capabilities such as:

- `canWrite(Class<?>, MediaType)`: can it write that Java type to the chosen media type?
- `canRead(Class<?>, MediaType)`: can it read that media type into that Java type?
- `write(...)`: serialize a Java object into body/headers.
- `read(...)`: deserialize a body into a Java object.

Generic-capable converters (such as `GenericHttpMessageConverter`) also accept full `java.lang.reflect.Type` metadata so they can read `List<UserDto>` instead of merely `List.class`.

A converter may support writing `UserDto` as `application/json`, yet not reading `UserDto` from `text/plain`. If an upstream returns the wrong `Content-Type`, Spring may fail to find a matching converter even if the raw bytes look like JSON. The right fix is updating the server contract or intentionally configuring a scoped converter, not hiding every bug by forcing a parser to read any content type.

### `Content-Type` differs from `Accept`

- **Request `Content-Type`:** what format the body **the client is sending** is encoded in.
- **Request `Accept`:** which formats the client **wants to receive** in the response.
- **Response `Content-Type`:** indicates what media type the body **the server actually returned** has.

Example:

```http
POST /v1/orders HTTP/1.1
Host: orders.example
Content-Type: application/json
Accept: application/json

{"productId":"P42","quantity":2}
```

Merely setting `Accept: application/json` does not guarantee the server returns JSON; the client must still check the actual `Content-Type`. Conversely, setting `Content-Type: application/json` on a bodiless request does not make Spring auto-generate `{}`.

## 3. Sending a request body from a DTO via a message converter

Consider a quote-request API:

```java
record QuoteRequest(String sku, int quantity) {}

record QuoteResponse(String quoteId, long amount, String currency) {}
```

Create a shared `RestClient` and send a DTO:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://pricing.example")
        .defaultHeader("X-Client", "pricing-gateway")
        .build();

QuoteRequest payload = new QuoteRequest("SKU-42", 2);

QuoteResponse quote = client.post()
        .uri("/v1/quotes")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .body(payload)
        .retrieve()
        .body(QuoteResponse.class);
```

When a Jackson JSON converter is configured, `payload` can be serialized as:

```json
{"sku":"SKU-42","quantity":2}
```

Upon receiving a successful response, the matching converter reads the JSON bytes into `QuoteResponse`. `RestClient` and its converters should be configured once and reused across calls; connection pooling belongs to the request factory, not the message converter.

### Sending a String is not the same as sending a DTO

Distinguish:

```java
// Body is a Java object; the JSON converter is responsible for generating JSON.
.body(new QuoteRequest("SKU-42", 2))

// Body is a Java String; StringHttpMessageConverter may be selected.
.body("{\"sku\":\"SKU-42\",\"quantity\":2}")
```

In the second case, the client may send the exact string supplied, without necessarily passing through Jackson; quotes, encoding, type formatting, and validation are entirely the caller's responsibility. If raw JSON must be sent, ensure valid syntax and appropriate `Content-Type`; never concatenate user input directly into JSON strings. For dynamic requests, prefer DTOs/JSON trees and controlled serializers.

### Null vs omitted properties affect wire bodies

Jackson `@JsonInclude(Include.NON_NULL)` can cause null Java properties **to be omitted**, which differs from a JSON property explicitly set to `null`. In JSON Merge Patch, `{"phone":null}` can signify deleting a field while `{}` means leaving the object unchanged. A single DTO typically cannot distinguish all three states—**omitted / explicit null / non-null**—without a presence-aware model.

Therefore, the `ObjectMapper` configuration inside the converter **is part of the data contract**. Test the actual serialized request body, not only Java object properties prior to serialization.

## 4. Reading a simple DTO with `body(Class<T>)`

For non-generic, concrete response types, use a class literal:

```java
QuoteResponse quote = client.get()
        .uri("/v1/quotes/{id}", "q-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(QuoteResponse.class);
```

If status and headers are needed alongside the body:

```java
import org.springframework.http.ResponseEntity;

ResponseEntity<QuoteResponse> entity = client.get()
        .uri("/v1/quotes/{id}", "q-42")
        .retrieve()
        .toEntity(QuoteResponse.class);

int status = entity.getStatusCode().value();
String etag = entity.getHeaders().getETag();
QuoteResponse body = entity.getBody();
```

Do not rely solely on `body != null` to conclude business success. On `204 No Content` without a response body, `body(...)` may return `null`; on `202 Accepted`, the body may describe a `PENDING` operation. A `200` with invalid JSON can cause the converter to throw an exception **after the transport already received the status**.

Cases to distinguish:

| Response | Behavior to examine |
| --- | --- |
| `200` + schema-valid JSON object | Converted into DTO if a compatible converter exists |
| `200` + `null` | JSON literal null, not a DTO with null fields |
| `200` + `{}` | Empty object; validation may fail if fields are required |
| `204 No Content` | Success without a body; do not force a mandatory DTO |
| `202 Accepted` | May be processing asynchronously; read business status |
| `404` + `application/problem+json` | Raises HTTP error exception by default; not converted to success DTO |
| `200` + `text/plain` body when expecting DTO | May lack a converter to read text into `QuoteResponse` |
| JSON body with missing or mismatched field types | May decode to null/defaults or throw error depending on Jackson and schema |

If the API guarantees successful responses always contain `quoteId` and `amount`, **validate invariants after deserialization**; successful Jackson conversion does not replace Bean Validation or contract checks.

## 5. Why does `List.class` lose generic type information?

Java uses **type erasure** for most generic metadata. At runtime, `List<UserDto>` and `List<Map<String,Object>>` share the exact same raw class `List.class`. Example:

```java
record UserDto(long id, String displayName) {}

List<UserDto> users; // Source-level type includes UserDto.
Class<?> raw = List.class; // Carries no UserDto element information.
```

Suppose the server returns:

```json
[
  {"id":1,"displayName":"An"},
  {"id":2,"displayName":"Bình"}
]
```

The following call **does not preserve** the element type:

```java
List rawUsers = client.get()
        .uri("/v1/users")
        .retrieve()
        .body(List.class);

// With default Jackson, elements are typically LinkedHashMap,
// not UserDto.
// UserDto first = (UserDto) rawUsers.get(0); // May throw ClassCastException.
```

Even with an unchecked cast:

```java
@SuppressWarnings("unchecked")
List<UserDto> users = (List<UserDto>) (List<?>) rawUsers;
```

casting **does not convert** `LinkedHashMap` elements into `UserDto`. The failure only surfaces later when accessing an element and using it as `UserDto`.

**Solution:** pass the full Java type, including generic arguments, to the message converter via `ParameterizedTypeReference<T>`.

## 6. Using `ParameterizedTypeReference<T>` for collections and generics

`org.springframework.core.ParameterizedTypeReference<T>` retains the generic descriptor via an **anonymous subclass**. This lets the Jackson-based converter know the list elements are `UserDto`.

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

record UserDto(long id, String displayName) {}

RestClient client = RestClient.create("https://users.example");

ParameterizedTypeReference<List<UserDto>> userListType =
        new ParameterizedTypeReference<List<UserDto>>() {};

List<UserDto> users = client.get()
        .uri("/v1/users")
        .retrieve()
        .body(userListType);

if (users == null) {
    throw new IllegalStateException(
            "User API must return a JSON array");
}

for (UserDto user : users) {
    System.out.println(user.id() + " - " + user.displayName());
}
```

The syntax `new ParameterizedTypeReference<List<UserDto>>() {}` has empty `{}` because it creates an anonymous subclass. It cannot be replaced with `new ParameterizedTypeReference<List<UserDto>>()`: the constructor is designed to capture generic metadata through subclassing.

### Reusing type tokens

`Type` metadata is immutable and suitable for sharing:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

public final class ApiTypes {
    private ApiTypes() {}

    public static final ParameterizedTypeReference<List<UserDto>>
            USER_LIST = new ParameterizedTypeReference<>() {};
}
```

When multiple endpoints return `List<UserDto>`, using `ApiTypes.USER_LIST` reduces boilerplate and clarifies the contract. However, do not reuse the same type token across APIs returning different JSON structures merely because class names match.

### Reading `ResponseEntity<List<T>>`

If headers, ETags, pagination links, or statuses are needed:

```java
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<UserDto>> listType =
        new ParameterizedTypeReference<>() {};

ResponseEntity<List<UserDto>> response = client.get()
        .uri("/v1/users")
        .retrieve()
        .toEntity(listType);

int status = response.getStatusCode().value();
List<UserDto> body = response.getBody();
String etag = response.getHeaders().getETag();
```

`body(typeToken)` returns `T` directly, while `toEntity(typeToken)` returns `ResponseEntity<T>`. **`ParameterizedTypeReference` describes the body type `T`**, so do not pass `ParameterizedTypeReference<ResponseEntity<List<UserDto>>>` into `body(...)` expecting Spring to construct a nested `ResponseEntity` inside the body.

### Types that work well with type tokens

```java
new ParameterizedTypeReference<List<UserDto>>() {};
new ParameterizedTypeReference<Map<String, UserDto>>() {};
new ParameterizedTypeReference<List<Map<String, String>>>() {};
new ParameterizedTypeReference<ApiEnvelope<UserDto>>() {};
new ParameterizedTypeReference<ApiEnvelope<List<UserDto>>>() {};
```

The expressions above are **standalone type token** examples, not a complete compilable program; compiling requires imports and corresponding DTO definitions. For unknown-schema payloads, `JsonNode.class` or `Map<String,Object>` may fit better, in which case business code must check types and fields explicitly.

## 7. Nested generics: envelopes, pagination, and real return types

APIs frequently wrap responses in an envelope:

```json
{
  "requestId": "r-42",
  "data": {
    "content": [
      {"id":1,"displayName":"An"},
      {"id":2,"displayName":"Bình"}
    ],
    "page": 0,
    "totalPages": 3
  }
}
```

Corresponding Java DTOs:

```java
import java.util.List;

record ApiEnvelope<T>(String requestId, T data) {}

record PageDto<T>(
        List<T> content,
        int page,
        int totalPages) {}

record UserDto(long id, String displayName) {}
```

The exact body type is `ApiEnvelope<PageDto<UserDto>>`:

```java
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<ApiEnvelope<PageDto<UserDto>>> type =
        new ParameterizedTypeReference<>() {};

ApiEnvelope<PageDto<UserDto>> envelope = client.get()
        .uri(builder -> builder
                .path("/v1/users")
                .queryParam("page", 0)
                .build())
        .retrieve()
        .body(type);

if (envelope == null || envelope.data() == null) {
    throw new IllegalStateException("Missing page response");
}

for (UserDto user : envelope.data().content()) {
    System.out.println(user.displayName());
}
```

If replaced with `ApiEnvelope.class`, `data` becomes an unspecialized runtime type (typically `LinkedHashMap` with Jackson). Casting it to `PageDto<UserDto>` afterwards will not transform the internal structure.

**Note:** JSON pagination may use `items`, `results`, `content`, `nextCursor`, or another layout. The DTO names in this lesson are examples only; `ParameterizedTypeReference` **does not fix** a JSON shape mismatching the schema. If the server returns an array `[...]` while the client expects an envelope object `{...}`, deserialization will still fail.

### `List<T>` inside a generic method: the type erasure trap remains

The following looks generic:

```java
public <T> List<T> getAll(String path) {
    ParameterizedTypeReference<List<T>> type =
            new ParameterizedTypeReference<>() {};
    return client.get().uri(path).retrieve().body(type);
}
```

However, the type token created here only captures `T` as the method's **type variable**, without knowing `T = UserDto` at runtime. Do not rely on this code as a safe generic deserializer.

Proper approaches:

- Accept `ParameterizedTypeReference<List<T>>` from the caller.
- Accept `Class<T>` and build a concrete `Type` using generic reflection utilities like `ResolvableType`.
- Instantiate the type token where concrete `T` is known, e.g., `new ParameterizedTypeReference<List<UserDto>>() {}`.

Simple helper example:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

final class CollectionGateway {
    private final RestClient client;

    CollectionGateway(RestClient client) {
        this.client = client;
    }

    <T> List<T> getList(
            String path, ParameterizedTypeReference<List<T>> type) {
        List<T> result = client.get()
                .uri(path)
                .retrieve()
                .body(type);

        if (result == null) {
            throw new IllegalStateException("Expected a JSON array");
        }
        return result;
    }
}

// Caller knows the exact type:
// gateway.getList("/v1/users",
//     new ParameterizedTypeReference<List<UserDto>>() {});
```

In real applications, avoid passing arbitrary paths from untrusted input; keep base URLs and API routes inside the client to prevent unintended target redirection.

## 8. When types are only known at runtime: `forType(Type)`

`ParameterizedTypeReference.forType(Type)` fits frameworks/helpers where type information is assembled from reflection metadata, provided it is still a `Type` whose generic parameters **have been resolved**.

Example obtaining a type from an explicitly declared field:

```java
import java.lang.reflect.Type;
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

record UserDto(long id, String displayName) {}

final class TypeDefinitions {
    List<UserDto> users;
}

Type type = TypeDefinitions.class
        .getDeclaredField("users")
        .getGenericType();

ParameterizedTypeReference<?> dynamicType =
        ParameterizedTypeReference.forType(type);

Object result = client.get()
        .uri("/v1/users")
        .retrieve()
        .body(dynamicType);
```

This snippet illustrates creating the token; `client` must be initialized in scope. The variable `result` has compile-time type `Object` because `dynamicType` uses a wildcard, yet the converter still receives `List<UserDto>` metadata to deserialize properly. In dynamic API-building libraries, caller-side type safety needs additional design; unchecked casts merely shift risk elsewhere.

Spring's `ResolvableType` can also represent runtime generic types and supply an appropriate `Type`. However, if reflection data is just an unbound `TypeVariable T`, `forType(...)` **cannot guess which business class `T` represents**. The problem requires supplying sufficient metadata, not picking another overload without changing the type information.

## 9. Customizing the `HttpMessageConverter` list and Jackson

`RestClient.Builder.messageConverters(...)` lets you inspect and modify the converter list serving `RestClient`. **Order can matter** when multiple converters support the same type and media type: Spring picks the matching converter according to the active version's mechanism. Do not recklessly remove all default converters just to swap the JSON converter if the application also sends `String`, `byte[]`, forms, or multipart.

Example applying an `ObjectMapper` configured per contract:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.client.RestClient;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true);

RestClient client = RestClient.builder()
        .baseUrl("https://api.example")
        .messageConverters(converters -> {
            converters.removeIf(converter ->
                    converter instanceof MappingJackson2HttpMessageConverter);
            converters.add(0,
                    new MappingJackson2HttpMessageConverter(mapper));
        })
        .build();
```

Meaning:

- `JavaTimeModule` enables Jackson to handle various `java.time` date/time types when properly configured.
- `FAIL_ON_UNKNOWN_PROPERTIES = true` catches JSON fields unknown to the DTO; good for strict API contracts, though it can break the client if the server adds backward-compatible fields.
- The snippet removes existing `MappingJackson2HttpMessageConverter` instances and inserts one at index zero, **preserving other converters**. That is an illustrative choice for Spring 6.x, not a default action to apply blindly to every project.
- If a Spring Boot application already configures `ObjectMapper`, naming strategies, modules, or message converters, **reuse the managed configuration** instead of instantiating a brand-new mapper and accidentally dropping modules/policies.
- In Spring 7 or versions with a different Jackson stack, converter types and APIs may change; pin dependency versions and re-test.

### Do not let a Jackson change silently break an HTTP contract

Several settings have major business impact:

| Setting/behavior | Potential impact |
| --- | --- |
| `@JsonProperty("user_id")` or naming strategy | Changes JSON field names sent/received by upstream |
| `@JsonInclude(NON_NULL)` | Null Java fields omitted from JSON requests; may drop delete instructions in PATCH |
| `@JsonInclude(NON_EMPTY)` | Empty strings/arrays omitted, altering update behavior |
| Ignoring unknown properties | More tolerant of new fields, yet can mask alarming schema changes |
| Strict unknown-property handling | Catches drift early, yet can break clients on valid additive fields |
| Date/time serialization and timezone | Changes timestamps, epoch units, offsets, or formats |
| Numeric coercion | May alter numbers/decimals unsuitably for financial data |
| Polymorphic deserialization | Requires type allowlists/safe design; never enable uncontrolled default typing on untrusted JSON |

Do not "fix decode errors" by turning on broad ignore modes or coercions without contract tests. A financial API may require `BigDecimal` and strict precision rather than deserializing through `double`.

### Converters are reused across calls

Once `RestClient` is built, keep configuration effectively immutable for multithreaded use. `ObjectMapper` can be safely shared in normal usage once all configuration finishes **before concurrent use**; do not mutate serializers/modules while requests are in flight. Custom converters or serializers holding their own state must explicitly handle thread safety.

## 10. Custom media types, wrong Content-Type, and converter selection

Many internal APIs use custom media types such as `application/vnd.example.user+json`. The `+json` suffix denotes JSON structure per media-type conventions, so Jackson JSON converters in Spring 6.x usually support `application/*+json`. Still, verify the converter and supported media type list on the **running application version**.

Example requesting a custom media type:

```java
import org.springframework.http.MediaType;

MediaType vendorJson =
        MediaType.parseMediaType("application/vnd.example.user+json");

UserDto user = client.get()
        .uri("/v1/users/{id}", 42)
        .accept(vendorJson)
        .retrieve()
        .body(UserDto.class);
```

If the server responds with `Content-Type: application/vnd.example.user+json` and schema-valid JSON, the matching JSON converter can decode it without writing a new converter. If the server returns `text/plain` while the body contains `{"id":42}`, do not broaden the Jackson converter to accept **all** media types merely to compensate for an upstream bug. Such a wide change could cause the client to try parsing error HTML, plaintext, or binary as JSON, obscuring contract violations.

### Common errors and diagnosis

| Situation | Observable symptom | Resolution |
| --- | --- | --- |
| No JSON converter in the list | No converter can read/write DTO as `application/json` | Check dependencies and builder's converter list |
| Response returns `text/plain` instead of `application/json` | Cannot read into DTO; may fail with no suitable converter | Fix response Content-Type or use a dedicated policy-scoped adapter |
| Server returns error HTML with HTTP `200` | JSON converter throws parse error | Report contract/upstream error; do not treat HTML as success |
| Response is JSON array, target is DTO object | Mismatched JSON shape | Fix target type or API contract |
| Response is JSON object, target is `List<UserDto>` | Array/object mismatch | Use an envelope/page DTO if the API wraps results |
| Field name changed from `id` to `user_id` | DTO receives defaults/nulls or strict-mode error | Check `@JsonProperty`, naming strategy, and schema |
| Incompatible Java time or enum | Deserialization error, sometimes after receiving 2xx status | Align Jackson modules, date formats, and enum mapping |
| Huge JSON read entirely into `byte[]` or `List<T>` | Heap growth, GC pressure, possible `OutOfMemoryError` | Paginate, bound bodies, or stream per contract |

**Decode errors are not HTTP status errors.** An HTTP `200` may have been completely received at the transport layer, yet the application cannot accept the business data because the body violates the schema. Keep the status and decode cause distinct in telemetry, rather than reclassifying it as an upstream HTTP `500`.

### When is a custom converter truly needed?

Only build a custom `HttpMessageConverter` when an API requires a format unsupported by existing converters or needs specialized serialization/streaming rules. For example, a service using CSV with `List<InventoryRow>` may need a CSV parser with explicit schema, charset, size limits, and escaping policies. If you only need to save a CSV file to disk, converting it immediately to DTOs is unnecessary; `exchange(...)` can copy the body stream directly.

Custom converters must be tested in both `canRead`/`canWrite` directions, across media types, malformed input failures, and thread safety. Placing an overly broad or misordered converter can hijack requests/responses meant for Jackson, String, or Resource converters.

## 11. Handling HTTP errors and conversion errors at the right layer

`RestClient.retrieve()` handles 4xx/5xx HTTP responses via status handlers by default, typically throwing `RestClientResponseException` (or a subclass). When a 2xx response has a body that cannot be converted into the target type, the issue is **deserialization**, not a status error. When no HTTP response is received due to timeout or reset, the issue belongs to transport.

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

final class UserDirectoryGateway {
    private static final ParameterizedTypeReference<List<UserDto>> USER_LIST =
            new ParameterizedTypeReference<>() {};

    private final RestClient client;

    UserDirectoryGateway(RestClient client) {
        this.client = client;
    }

    List<UserDto> listUsers() {
        try {
            List<UserDto> users = client.get()
                    .uri("/v1/users")
                    .retrieve()
                    .body(USER_LIST);

            if (users == null) {
                throw new IllegalStateException(
                        "User API returned no array");
            }
            return users;
        } catch (RestClientResponseException httpError) {
            // Has HTTP status/headers; classify per API contract.
            int status = httpError.getStatusCode().value();
            throw new IllegalStateException(
                    "User API returned HTTP " + status, httpError);
        } catch (ResourceAccessException transportError) {
            // Possibly DNS/connect/read timeout; do not fabricate HTTP status.
            throw new IllegalStateException(
                    "User API transport failure", transportError);
        } catch (RestClientException conversionOrOtherError) {
            // Possibly converter, schema, or request-processing error.
            throw new IllegalStateException(
                    "User API conversion/request failure",
                    conversionOrOtherError);
        }
    }
}
```

This example uses `IllegalStateException` to illustrate preserving `cause`; in real applications, use dedicated domain exception/result types so callers do not guess by message strings. Never log raw error bodies or URIs containing tokens; log endpoint templates, statuses, error types, and correlation IDs.

### Status handlers do not turn error payloads into success DTOs

To map 404 on a user-lookup endpoint:

```java
UserDto user = client.get()
        .uri("/v1/users/{id}", 42)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new UserNotFoundException("User not found");
                })
        .body(UserDto.class);
```

Here `UserNotFoundException` is an application-defined business exception. The `onStatus(...)` callback handles the HTTP status, not `HttpMessageConverter`. It does not try to parse error JSON using the success DTO. Distinguish `404`s by contract: a 404 on user lookup differs from a 404 on a status API for an active sync operation.

If a structured error body such as `application/problem+json` must be read, use a status handler or catch `RestClientResponseException` and decode **with bounds**, preserving the HTTP status even if the error JSON is malformed. Do not depend on a single `ParameterizedTypeReference<ApiEnvelope<UserDto>>` to parse both error and success objects.

### Do not automatically retry on converter errors

If a `200` response was received yet the body failed to decode, retrying a GET may make sense in rare transient cases; however, the root cause is usually **schema drift** or a contract violation, which retries cannot fix. For side-effecting POSTs, retrying after response parsing fails can create duplicate operations: the server may have already committed and only the response was corrupt. An idempotency key/status lookup or `UNKNOWN` business state is required instead of issuing a new POST.

## 12. Streaming, size limits, and response lifecycle

Using `body(byte[].class)` or `body(String.class)` is convenient for small payloads, yet holds the entire body in memory. Likewise, deserializing a `List<UserDto>` with millions of items consumes massive resources even when the generic type is declared accurately.

For large files or bodies, design APIs with **pagination**, chunking, or streaming. `RestClient.exchange(...)` grants access to `ClientHttpResponse` so the stream can be processed directly within callback scope.

Example downloading a CSV file, checking status, then copying the stream:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.web.client.RestClient;

Path outputPath = Path.of("report.csv");

Path saved = client.get()
        .uri("/v1/reports/daily")
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IOException(
                        "Report API returned HTTP " +
                        response.getStatusCode().value());
            }

            try (OutputStream output =
                    Files.newOutputStream(outputPath)) {
                response.getBody().transferTo(output);
            }
            return outputPath;
        });
```

In this example `client` is pre-configured; the path is illustrative—use secure storage locations and proper file permissions in production. `exchange(...)` **does not apply `retrieve()`'s default status handlers**: the callback must verify status, content limits, media type, and errors itself. For large files, add quotas, byte limits, checksum verification if supported by the contract, write-to-temp-then-rename semantics, and cleanup of partial files on failure.

**Never return `ClientHttpResponse`'s `InputStream` out of the callback** when the response/connection scope is closed once the callback exits. That leads to reading closed streams and resource leaks. When streaming, process inside the callback or use a streaming transport/API with explicit lifecycle ownership.

### Non-interchangeable choices

- `body(ParameterizedTypeReference<List<T>>)`: decodes a structured collection; still buffers the entire body.
- `body(byte[].class)`: keeps raw bytes; performs no JSON schema validation.
- `body(String.class)`: reads text with an appropriate converter; produces no typed model.
- `toBodilessEntity()`: retrieves status/headers when no body is needed; not "deserialize as `Void` and guess outcome".
- `exchange(...)`: direct control over response; carries responsibility for status handling, stream consumption, and cleanup.

## 13. Testing converters and generic types with MockRestServiceServer

`MockRestServiceServer` from `spring-test` binds to `RestClient.Builder` to simulate HTTP requests/responses without network calls. This tests the actually configured converters: avoid testing an isolated `ObjectMapper` and assuming the entire `RestClient` definitely uses that same mapper.

### Test: JSON array to `List<UserDto>`

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientGenericResponseTest {
    record UserDto(long id, String displayName) {}

    @Test
    void readsTypedUserList() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://users.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo("https://users.example/v1/users"))
                .andRespond(withSuccess(
                        "[{\"id\":1,\"displayName\":\"An\"}]",
                        MediaType.APPLICATION_JSON));

        ParameterizedTypeReference<List<UserDto>> type =
                new ParameterizedTypeReference<>() {};

        List<UserDto> users = client.get()
                .uri("/v1/users")
                .retrieve()
                .body(type);

        assertNotNull(users);
        assertEquals(1, users.size());
        assertInstanceOf(UserDto.class, users.get(0));
        assertEquals("An", users.get(0).displayName());
        server.verify();
    }
}
```

If `body(type)` were replaced with `body(List.class)`, asserting the element type would no longer hold. This test catches lost generic metadata before business code accesses elements.

### Test: Java DTO to JSON request

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientWriteConverterTest {
    record QuoteRequest(String sku, int quantity) {}
    record QuoteResponse(String quoteId, long amount, String currency) {}

    @Test
    void sendsJsonBodyAndReadsResponse() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://pricing.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder.build();

        server.expect(requestTo("https://pricing.example/v1/quotes"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json(
                        "{\"sku\":\"SKU-42\",\"quantity\":2}"))
                .andRespond(withSuccess(
                        "{\"quoteId\":\"q-42\","
                        + "\"amount\":129000,\"currency\":\"VND\"}",
                        MediaType.APPLICATION_JSON));

        QuoteResponse response = client.post()
                .uri("/v1/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new QuoteRequest("SKU-42", 2))
                .retrieve()
                .body(QuoteResponse.class);

        assertNotNull(response);
        assertEquals("q-42", response.quoteId());
        server.verify();
    }
}
```

### Test: wrong media type must not be silently accepted

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

class RestClientUnexpectedMediaTypeTest {
    record UserDto(long id, String displayName) {}

    @Test
    void rejectsTextWhenDtoExpectsJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://users.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder.build();

        server.expect(requestTo("https://users.example/v1/users/42"))
                .andRespond(withSuccess(
                        "{\"id\":42,\"displayName\":\"An\"}",
                        MediaType.TEXT_PLAIN));

        assertThrows(RestClientException.class,
                () -> client.get()
                        .uri("/v1/users/42")
                        .retrieve()
                        .body(UserDto.class));

        server.verify();
    }
}
```

The illustrative test asserts the base exception class so it does not couple to subclass names that may vary across converter versions. In real projects, also inspect the error category to ensure it came from media type mismatch rather than another configuration bug.

### Recommended test matrix

| Case | What to assert |
| --- | --- |
| Schema-valid JSON object → `UserDto.class` | Fields have expected types and values |
| JSON array → `List<UserDto>` | Each element is a DTO, not `LinkedHashMap` |
| Envelope → `ApiEnvelope<PageDto<UserDto>>` | Nested generics deserialize properly |
| `204 No Content` | Does not force DTO parsing or treat null body as HTTP failure |
| JSON literal `null`, `{}` object | Application distinguishes them per contract |
| `text/plain` response for DTO | Signals incompatible media type |
| Syntactically or structurally invalid JSON | Decode error classified separately from HTTP 4xx/5xx |
| HTTP `404` + error JSON | Status handler acts; error is not parsed as success DTO |
| JSON containing new field | Unknown-property policy behaves as configured |
| JSON dates/times, large numbers, and Unicode | Modules, precision, and charset match |
| Request with `null`/omitted fields | Inspect exact JSON bytes/body after converter |
| Very large or mid-stream truncated response | Resource bounded, incomplete data never reported as success |
| Read timeout after write POST | No blind retry; persist and reconcile operation |

`MockRestServiceServer` is ideal for testing status, body, and converters. To verify **connect/read timeouts**, mid-response socket closes, TLS, or pooling behavior, add integration tests against a real local HTTP server (e.g., MockWebServer/WireMock) and a `ClientHttpRequestFactory` matching deployment.

## 14. Scenario exercise: paginated orders API and schema errors

A sales system uses Spring `RestClient` to call a partner API:

- `GET /v2/orders?page=0` returns `application/json` with an envelope containing one page of orders.
- `POST /v2/orders` accepts a JSON DTO and may return `201 Created` or `202 Accepted`.
- On errors, the API returns `application/problem+json` with status `4xx`/`5xx`.
- Orders include timestamps and monetary totals requiring exact precision; rounding errors are forbidden.
- The current client calls `body(ApiEnvelope.class)` and casts `data` to `PageDto<OrderDto>`.

List response:

```json
{
  "requestId": "r-918",
  "data": {
    "content": [
      {
        "id": "o-42",
        "total": 129000.50,
        "currency": "VND",
        "createdAt": "2026-12-10T10:15:30Z"
      }
    ],
    "page": 0,
    "totalPages": 4
  }
}
```

### Model and typed response design

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

record OrderDto(
        String id,
        BigDecimal total,
        String currency,
        Instant createdAt) {}

record PageDto<T>(
        List<T> content,
        int page,
        int totalPages) {}

record ApiEnvelope<T>(String requestId, T data) {}

ParameterizedTypeReference<ApiEnvelope<PageDto<OrderDto>>> orderPageType =
        new ParameterizedTypeReference<>() {};

ApiEnvelope<PageDto<OrderDto>> result = client.get()
        .uri(builder -> builder
                .path("/v2/orders")
                .queryParam("page", 0)
                .build())
        .retrieve()
        .body(orderPageType);
```

For this code to work, the JSON converter must use Jackson with appropriate Java Time configuration (such as `JavaTimeModule`), recognize the JSON structure, and map monetary values to `BigDecimal`. If the server alters `createdAt` or `total`, the client needs validation/contract checks to detect drift rather than silently returning null/0 and recording inaccurate data.

**Why was the old approach wrong?** Because `body(ApiEnvelope.class)` does not retain the envelope's `T` metadata; Jackson may decode `data` as a `LinkedHashMap`. Casting it to `PageDto<OrderDto>` neither converts the object nor preserves type safety.

### Three scenarios requiring different designs

1. **200 response with valid JSON and empty `data.content`:** this may simply be a page with no orders, not a converter error. Check `page` and `totalPages` per contract.
2. **200 response with malformed `createdAt` format:** the converter or validation raises a contract error. Retrying solely because deserialization failed is usually pointless; alert on API schema drift.
3. **Order-creation POST returns 201 yet the response body is truncated mid-stream:** the server may have already created the order; do not automatically issue a second POST with a new operation ID. An idempotency key and order lookup by business ID are needed.

### Self-check exercises

1. Why doesn't `List.class` tell Jackson the element type in a response?
2. Can `ParameterizedTypeReference<List<OrderDto>>` read the JSON envelope `{"data":...}`? Why?
3. What is the difference between `body(orderPageType)` and `toEntity(orderPageType)`?
4. If the server returns `Content-Type: text/plain` while the bytes are JSON, where should the fix be applied?
5. Why doesn't `body(String.class)` automatically map JSON content to `OrderDto`?
6. How do you verify a custom `ObjectMapper` inside `RestClient` actually includes the module to read `Instant`?
7. Why can `@JsonInclude(NON_EMPTY)` cause bugs if a PATCH wants to send an empty list to clear elements?
8. An HTTP `202` containing an operation ID deserialized cleanly: is that sufficient proof the business operation finished?
9. If code deserializes a generic response into raw `Map.class` and performs deep casts, where does the risk lie?
10. When should `exchange(...)` and streaming be chosen over `body(byte[].class)`?

**Hints:** (1) Type erasure. (2) No, object shape differs from array. (3) `toEntity` keeps status/headers, while the token describes the body type. (4) Prefer fixing the Content-Type contract on the server or a narrowly scoped adapter. (5) String converter reads text, not typed DTOs. (6) Test `RestClient` with real JSON timestamps. (7) Serializer may omit empty collections, losing the update intent. (8) No, it is only accepted. (9) Element type metadata is lost; casting does not convert data. (10) When payloads are large, streaming, or direct control over reading/bounding responses is required.

## 15. Implementation checklist and mistakes to avoid

- [ ] Confirm the **Spring RestClient** version and the actual `HttpMessageConverter`s registered.
- [ ] Distinguish request `Content-Type`, request `Accept`, and response `Content-Type`.
- [ ] For single DTOs, use `body(MyDto.class)`; for generic collections/envelopes, use full `ParameterizedTypeReference<T>`.
- [ ] Never use `List.class` and cast to `List<MyDto>`; raw lists carry no element type information.
- [ ] Never create a type token containing an unresolved `T` inside a generic method expecting runtime type inference.
- [ ] For envelopes/pages, verify the **JSON shape** matches the nested generic types.
- [ ] Verify Jackson modules, naming policies, date/time handling, currency/precision, enums, and unknown-property policies.
- [ ] Define null, omitted, and empty string/list behavior per contract; prevent Jackson inclusion settings from altering requests unexpectedly.
- [ ] Keep `RestClient` and `ObjectMapper` configuration immutable before concurrent use; reuse clients/connection pools.
- [ ] Add custom converters only for explicit formats/contracts; never broaden media types uncontrollably.
- [ ] Never treat 4xx/5xx error responses as success DTOs; map status and error bodies at the appropriate layer.
- [ ] Distinguish HTTP errors, converter errors, and transport errors; never lump them into "service unavailable".
- [ ] Never retry side-effecting POSTs solely because reading/deserializing the response failed; handle `UNKNOWN` business states per contract.
- [ ] Use `exchange(...)`/streaming or pagination for large responses; never load unbounded payloads into `byte[]` or `List<T>`.
- [ ] Test typed lists, nested generics, request JSON, `204`, wrong media types, malformed JSON, unknown fields, and error statuses.
- [ ] Combine converter unit/integration tests with abnormal network tests and retry/idempotency mechanisms.
- [ ] Log endpoint templates, statuses, error categories, and correlation IDs; never log authorization tokens or entire sensitive payloads.

### References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — building `RestClient`, sending requests, decoding responses, and configuration.
- [Spring Framework — HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html) — `HttpMessageConverter` mechanism and common converters.
- [Spring Framework — RestClient Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — `RestClient`, builder, request, and response APIs.
- [Spring Framework — HttpMessageConverter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/HttpMessageConverter.html) — reading/writing capability by class and media type.
- [Spring Framework — ParameterizedTypeReference Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html) — generic type token, `getType()`, and `forType(Type)`.
- [Spring Framework — MappingJackson2HttpMessageConverter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/json/MappingJackson2HttpMessageConverter.html) — Jackson JSON message conversion in Spring 6.x.
- [Spring Framework — MockRestServiceServer Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — testing `RestClient` requests/responses with a mock server.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — serialization, deserialization, generic types, and `ObjectMapper` configuration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — media types, statuses, and HTTP request/response semantics.
