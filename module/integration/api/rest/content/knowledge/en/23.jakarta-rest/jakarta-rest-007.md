# MessageBodyReader, MessageBodyWriter, and Data Conversion

## 1. Why Does a REST API Need Entity Conversion?

Clients send HTTP bodies as **bytes**; Java resource methods want DTOs and return representations. Jakarta REST (JAX-RS) provides:

- **`MessageBodyReader<T>`:** request bytes → Java entity.
- **`MessageBodyWriter<T>`:** Java entity → response bytes.

For example, `POST /api/fee-estimates` receives `text/plain` containing `USD 12.50`, computes a fee, and returns `USD 13.75`. The provider handles formatting; the resource/service handles business rules, permissions, and HTTP status codes.

This lesson belongs to the **Jakarta REST** chapter of the **INTEGRATION_API_REST** module, connecting media types and Java types to the HTTP contract, safety, and testing. You will learn provider selection, charsets/generic types, 400/406/415, payload limits, unit/HTTP tests, and Spring converter comparisons.

## 2. Reader/Writer in the Request Lifecycle

```mermaid
sequenceDiagram
  participant C as Client
  participant J as Jakarta REST
  participant R as Reader
  participant H as Resource
  participant W as Writer
  C->>J: POST + Content-Type + bytes
  J->>R: isReadable/readFrom
  R-->>H: MoneyText
  H-->>J: MoneyText
  J->>W: isWriteable/writeTo
  W-->>C: status + Content-Type + bytes
```

The runtime matches `@Path`, HTTP method, and `@Consumes`/`@Produces`; selects a reader by **Java type + request media type**, invokes the resource, and selects a writer for the response representation. Filters, interceptors, exception mappers, and security also participate; exact ordering depends on the runtime.

**Readers/writers are not the place for business logic, DB queries, or resource authorization.**

## 3. Content-Type, Accept, Consumes, and Produces

| Component | Meaning |
|---|---|
| Request `Content-Type` | Format of the **incoming** body |
| Request `Accept` | **Response** formats the client accepts |
| `@Consumes` | Input media types accepted by resource/provider |
| `@Produces` | Output media types producible by resource/provider |

```http
POST /api/fee-estimates HTTP/1.1
Content-Type: text/plain; charset=UTF-8
Accept: text/plain
Authorization: Bearer <token>

USD 12.50
```

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=UTF-8

USD 13.75
```

Input and output may use **different formats**, such as JSON → CSV. Mappings and providers must match in each direction. If a cacheable URL serves multiple representations, consider `Vary: Accept`; private data still needs `private`/`no-store` policies and authorization.

## 4. MessageBodyReader<T>: Bytes → Java

```java
boolean isReadable(Class<?> type, Type genericType,
                   Annotation[] annotations, MediaType mediaType);

T readFrom(Class<T> type, Type genericType,
           Annotation[] annotations, MediaType mediaType,
           MultivaluedMap<String, String> httpHeaders,
           InputStream entityStream)
    throws IOException, WebApplicationException;
```

`type` is the runtime class, `genericType` preserves types like `List<OrderView>`; `annotations` come from the entity parameter; `mediaType` is the request `Content-Type`; `entityStream` holds the body to parse **with bounded reads**. Client-supplied request headers are not trusted identities.

`isReadable` declares support for **class + media type**, while `readFrom` actually decodes bytes. Never call unbounded `readAllBytes()`; parse/charset errors should return an appropriate 4xx error.

## 5. MessageBodyWriter<T>: Java → Bytes

```java
boolean isWriteable(Class<?> type, Type genericType,
                    Annotation[] annotations, MediaType mediaType);

void writeTo(T entity, Class<?> type, Type genericType,
             Annotation[] annotations, MediaType mediaType,
             MultivaluedMap<String, Object> httpHeaders,
             OutputStream entityStream)
    throws IOException, WebApplicationException;
```

The writer verifies type/media type and writes the exact response representation. The interface also defines a **deprecated** `getSize(...)`, typically returning `-1` when size is not precomputed.

**The resource decides status codes; the writer only serializes.** Validate output before writing the first byte: once a response is committed, you may not be able to switch to a clean 500/Problem Details. Never buffer huge responses in memory just to compute `Content-Length`.

## 6. Provider Registration and Selection

```java
@Provider
@Consumes("text/plain")
@Produces("text/plain")
public final class MoneyTextProvider
        implements MessageBodyReader<MoneyText>,
                   MessageBodyWriter<MoneyText> {
    // isReadable/readFrom/isWriteable/writeTo
}
```

`@Provider` marks the extension; Jersey/RESTEasy or your implementation must **scan/register** the class per configuration. Selection evaluates resource mappings, Java type/generic type, media type, and priority rules—**never file order**.

Never write a catch-all provider with `isReadable=true` for every `Object`/`*/*` when handling only text: it can clash with the JSON provider. Verify registration with real HTTP tests.

## 7. Common Type / Media Type Pairs

| Type / Format | Provider | Risk to Test |
|---|---|---|
| `String` / text | Text provider | Charset |
| `byte[]` / binary | Binary provider | RAM |
| `InputStream` response | Streaming provider | Cleanup/disconnect |
| DTO / JSON | Installed JSON-B/Jackson | Nulls, dates, unknown fields |
| `List<OrderDto>` / JSON | JSON provider with generic metadata | Type erasure |
| `MoneyText` / text | Custom reader/writer | Grammar, byte limit |
| CSV/PDF | Specialized writer | Injection, quoting, size |

**The Jakarta REST API does not guarantee a specific JSON provider out of the box.** Check your app's implementation and JSON-B/Jackson configuration instead of assuming all runtimes serialize identically.

## 8. Bounded MoneyText Contract

Format: `USD 12.50`; endpoint returns `USD 13.75` using an example 10% fee.

- `text/plain; charset=UTF-8`; uppercase 3-letter ISO 4217 currency.
- Non-negative number, **two decimal digits**, up to 9 integer digits.
- **Max 64 bytes** in the reader plus early limits at the gateway/container.
- No BOM, newlines, negative numbers, thousands separators, or decimal commas.
- Writer normalizes decimals; never echoes raw body in errors.

This is an illustrative format, **not a CSV parser**; real CSV requires quoting/newline/escaping and spreadsheet formula-injection protection.

## 9. MoneyText DTO and Byte-Limited Reader

Using Java 17+, Jakarta REST, and the Java standard library:

```java
import java.math.BigDecimal;

public record MoneyText(String currency, BigDecimal amount) {}
```

Reader provider example (writer methods shown in the next section):

```java
import java.io.*;
import java.lang.annotation.Annotation;
import java.lang.reflect.Type;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.Currency;
import java.util.regex.*;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;
import jakarta.ws.rs.ext.*;

@Provider
@Consumes("text/plain")
@Produces("text/plain")
public final class MoneyTextProvider
        implements MessageBodyReader<MoneyText>,
                   MessageBodyWriter<MoneyText> {

    private static final int MAX_BYTES = 64;
    private static final Pattern PATTERN =
        Pattern.compile("([A-Z]{3}) ([0-9]{1,9}\\.[0-9]{2})");

    @Override
    public boolean isReadable(
            Class<?> type, Type genericType,
            Annotation[] annotations, MediaType mediaType) {
        return type == MoneyText.class
            && mediaType.isCompatible(MediaType.TEXT_PLAIN_TYPE);
    }

    @Override
    public MoneyText readFrom(
            Class<MoneyText> type, Type genericType,
            Annotation[] annotations, MediaType mediaType,
            MultivaluedMap<String, String> httpHeaders,
            InputStream stream) throws IOException {

        String charset = mediaType.getParameters().get("charset");
        if (charset != null && !"UTF-8".equalsIgnoreCase(charset)) {
            throw new NotSupportedException("UTF-8 required");
        }

        byte[] bytes = stream.readNBytes(MAX_BYTES + 1);
        if (bytes.length > MAX_BYTES) {
            throw new BadRequestException("Entity exceeds format limit");
        }

        String raw = new String(bytes, StandardCharsets.UTF_8);
        Matcher matcher = PATTERN.matcher(raw);
        if (!matcher.matches()) {
            throw new BadRequestException("Expected: CCC 0.00");
        }

        String currency = matcher.group(1);
        try {
            Currency.getInstance(currency); // validate ISO 4217 code
        } catch (IllegalArgumentException ex) {
            throw new BadRequestException("Invalid currency");
        }

        return new MoneyText(
            currency,
            new BigDecimal(matcher.group(2))
        );
    }

    // isWriteable/getSize/writeTo in next section
}
```

**Explanation of key design choices:**

- `type == MoneyText.class` avoids competing with JSON readers for other DTOs.
- `@Consumes("text/plain")` and `isReadable` restrict the media type at two layers.
- `readNBytes(65)` reads at most 65 bytes to detect payloads exceeding 64 bytes instead of unbounded `readAllBytes()`.
- The string is decoded as UTF-8; the grammar permits ASCII only, so invalid UTF-8 bytes cannot match the pattern. If a schema allows Unicode, use `CharsetDecoder` with `CodingErrorAction.REPORT` to catch corrupted encoding instead of silently accepting replacement characters.
- Regex checks format only; `Currency.getInstance` checks defined ISO codes, not whether a currency is **allowed by business rules**. If the API serves only VND/USD, the service needs a separate allowlist.
- `BadRequestException` signals malformed body structure (400); `NotSupportedException` handles unsupported charsets (415) per published policy.
- Never return raw input in exceptions. For huge bodies, **HTTP/gateway limits must reject early** before the reader consumes the stream.

Split provider excerpts in documentation combine with the writer below into one class. Do not declare two public classes of the same name in one file.

## 10. MoneyText Writer and Response Encoding

Add inside the **same `MoneyTextProvider` class** above:

```java
@Override
public boolean isWriteable(
        Class<?> type, Type genericType,
        Annotation[] annotations, MediaType mediaType) {
    return type == MoneyText.class
        && mediaType.isCompatible(MediaType.TEXT_PLAIN_TYPE);
}

@Override
@Deprecated
public long getSize(
        MoneyText entity, Class<?> type, Type genericType,
        Annotation[] annotations, MediaType mediaType) {
    return -1; // do not precompute Content-Length
}

@Override
public void writeTo(
        MoneyText entity, Class<?> type, Type genericType,
        Annotation[] annotations, MediaType mediaType,
        MultivaluedMap<String, Object> headers,
        OutputStream stream) throws IOException {

    // Service guarantees amount is normalized at the domain boundary.
    String payload = entity.currency() + " " +
        entity.amount()
            .setScale(2, java.math.RoundingMode.UNNECESSARY)
            .toPlainString();

    stream.write(payload.getBytes(StandardCharsets.UTF_8));
}
```

`getSize` exists for interface compatibility, though deprecated; never use it to force buffering the entire response in RAM. On output, `setScale(2, UNNECESSARY)` preserves formatting **without silent rounding**. If the service returns an invalid scale, that is a **server-side bug**; validate/normalize **before the writer emits bytes** so partial responses are never sent.

The writer does not pick `200/201/204`: the resource method/`Response` decides the status. Nor does a provider authenticate principals or authorize data; it merely serializes values already approved by the resource/service.

### Charset Must Be Part of the Contract

In production, explicitly set `Content-Type: text/plain; charset=UTF-8` on the chosen response and test clients sending other `charset` values. `@Produces("text/plain")` helps select a representation, yet **does not force every client to assume UTF-8** when omitted from headers. With UTF-8 and an ASCII body grammar here, bytes are ASCII-compatible; Unicode cases require testing actual encoding.

## 11. Resource Method Using the Provider Automatically

Jakarta REST resource class:

```java
import java.math.*;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@Path("/api/fee-estimates")
public class FeeEstimateResource {

    @POST
    @Consumes("text/plain")
    @Produces("text/plain;charset=UTF-8")
    public MoneyText estimate(
            MoneyText request,
            @Context SecurityContext security) {

        if (security.getUserPrincipal() == null) {
            throw new NotAuthorizedException("Bearer");
        }
        if (!security.isUserInRole("fee:estimate")) {
            throw new ForbiddenException();
        }

        // Illustrative calculation only; real services have domain rules.
        BigDecimal result = request.amount()
            .multiply(new BigDecimal("1.10"))
            .setScale(2, RoundingMode.HALF_UP);

        return new MoneyText(request.currency(), result);
    }
}
```

There are no manual calls to `readFrom`/`writeTo`: the Jakarta REST runtime invokes them based on `MoneyText` and `text/plain`. The resource handles business logic; security must come from a real **authentication runtime**, not manual string checks on `Authorization`.

**Important note on the example:** `security.isUserInRole("fee:estimate")` works only when the system **maps roles/scopes** into `SecurityContext` for the runtime. If your organization uses OAuth scopes without role mapping, enforce policies accordingly. Production endpoints also need validation/authorization and allowlists for allowed amounts/currencies before computing.

Because this example **does not persist a durable resource**, returning `200 OK` from `POST` with the computed result is reasonable. If the endpoint actually creates and stores an estimate resource, consider `201 Created` and `Location` per contract.

## 12. Distinguishing HTTP 400, 406, 415, and 500

| Scenario | Typically Appropriate HTTP Status |
|---|---|
| `Content-Type` JSON when method consumes text only | `415` |
| `Accept` JSON only when method produces text only | `406` |
| Text violates grammar / exceeds reader byte limit | `400` |
| Unsupported charset per policy | `415` |
| Missing token / missing role or scope | `401` / `403` |
| Currency disallowed by business rules | `400/422` per contract |
| Writer/server cannot serialize response | `500` |

An unregistered provider or missing converter can be a **runtime/deployment error**, not always a client error. Never map every reader exception to 500, and never assign 400 to **server-side** data failures. Once a writer commits the body, it may only be able to abort the stream instead of emitting clean Problem Details: validate output early and test against your real implementation.

## 13. JSON Providers, DTOs, and Input Validation

For ordinary APIs, you do not need a custom `MessageBodyReader` for every JSON DTO. When your implementation has a suitable JSON-B or Jackson provider:

```java
record CreateOrderRequest(
    String customerId,
    List<OrderLine> items
) {}

record OrderLine(String sku, int quantity) {}

@Path("/api/orders")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class OrderResource {

    @POST
    public Response create(@Valid CreateOrderRequest request) {
        OrderView order = orders.createAuthorized(request);
        return Response.created(URI.create("/api/orders/" + order.id()))
            .entity(order)
            .build();
    }
}
```

This is an **illustrative fragment**: it needs `jakarta.validation.Valid`, imports, other service/DTO types, CDI/security/exception mapping, and a registered JSON provider. The JSON provider performs entity conversion; `@Valid` is executed by Bean Validation integration when properly enabled. Never bind JPA entities directly to avoid exposing fields or reference cycles.

**Validation ordering:** malformed JSON or type mismatches may fail before Bean Validation runs. Map both failure types to safe error structures without assuming every bad input throws the same exception class.

### Separated Responsibilities

- **Reader:** bytes/charset/shape → Java object.
- **Bean Validation:** field constraints, required fields, nested fields/collections per config.
- **Service:** tenant/resource ownership, domain rules, transactions, idempotency.
- **Writer:** Java value → published bytes per media type.
- **Gateway/container:** body size limits, rate/concurrency limits, timeouts, TLS.

A DTO with `@NotBlank customerId` does not prove the caller is allowed to place an order for that customer.

## 14. Generic Types: List<OrderDto> Is Not Just List.class

Because of Java **type erasure**, a writer seeing `List.class` may lack enough information to know the element type. Jakarta REST passes `genericType`; when returning entities wrapped in `Response`, use `GenericEntity<T>` to preserve metadata when needed.

```java
List<OrderView> rows = service.findVisibleOrders();

GenericEntity<List<OrderView>> wrapped =
    new GenericEntity<List<OrderView>>(rows) {};

return Response.ok(wrapped).build();
```

When a resource method declares `List<OrderView>` directly as its return type, the framework usually gets element info from the declared signature. When wrapped in `Response.ok(Object)` or passed through raw types, generic metadata can be lost. `GenericEntity` helps the runtime/provider see the element type for JSON or generic-aware converters.

In the Jakarta REST client:

```java
List<OrderView> orders = client.target(baseUrl)
    .path("/api/orders")
    .request(MediaType.APPLICATION_JSON)
    .get(new GenericType<List<OrderView>>() {});
```

`GenericType` lets the client deserialize the list into the exact element type instead of `List<Map>` or provider-dependent results. With bearer auth, the client needs appropriate filters/headers/tokens; **never put tokens in URLs or logs**.

If a custom provider needs to read `List<MoneyText>`, it must inspect `genericType` and handle the container explicitly—**never** claim support for every `List<?>` and cast blindly.

## 15. Providers vs. Filters, Interceptors, and Exception Mappers

| Extension Point | Responsibility |
|---|---|
| `MessageBodyReader/Writer` | Bytes ↔ Java entity |
| `ReaderInterceptor/WriterInterceptor` | Wraps read/write steps |
| `ContainerRequest/ResponseFilter` | Headers, security/correlation |
| `ExceptionMapper<E>` | Exception → HTTP response |

Use `ExceptionMapper<BadRequestException>` to normalize format errors into Problem Details without echoing internal messages or raw bodies. Parameter `annotations` pass metadata to providers; they **do not enforce authorization**.

Writer errors after headers/body begin streaming may not switch to a new status; for streaming, design protocol-level error handling or a status endpoint if required by the contract.

## 16. Security at the Bytes ↔ Object Boundary

- **DoS/memory:** cap body size, decompressed size, record count, nesting depth, and concurrency at the gateway/container **before** reading.
- **Content-Type spoofing/charset:** headers are client assertions; parse actual content, validate UTF-8, and check schemas.
- **Unsafe deserialization:** never read arbitrary Java serialized objects; disable XML external entities (XXE) and avoid unrestricted polymorphic typing.
- **Mass assignment:** allowlist input DTO fields; never bind entities with `ownerId`/`isAdmin`.
- **Output injection:** CSV requires quoting/escaping and spreadsheet formula-injection defense; HTML/XML need appropriate escaping.
- **Private data:** never log raw bodies, tokens, rejected values, PII, or stack traces in responses.
- **Authorization:** query by tenant/resource owner from verified identity, never trusting client-supplied `tenantId`.
- **Streaming:** release files/cursors/listeners on close/cancel; test real client disconnects.

**Readers are not firewalls, and writers do not grant read permissions.** CORS/CSRF do not replace authentication/authorization either; each layer needs its own tests.

## 17. Comparing Jakarta REST with Spring MVC/WebFlux

| Task | Jakarta REST | Spring MVC | Spring WebFlux |
|---|---|---|---|
| Resource | `@Path` + `@GET/@POST` | `@RestController` + `@Get/PostMapping` | Annotated/functional routes |
| Media type | `@Consumes/@Produces` | Mapping `consumes/produces` | Media types/codecs |
| Read body | `MessageBodyReader` | `HttpMessageConverter.read` | `HttpMessageReader` |
| Write body | `MessageBodyWriter` | `HttpMessageConverter.write` | `HttpMessageWriter` |
| Errors | `ExceptionMapper` | `@RestControllerAdvice` | Error handlers |
| Testing | Provider + HTTP test | `MockMvc` | `WebTestClient` |

**A `@Provider` does not automatically become a Spring `HttpMessageConverter`.** When Jersey/RESTEasy is integrated into Spring, clarify which runtime owns each route. WebFlux reactive codecs are not equivalent to invoking blocking `InputStream` providers on an event loop.

## 18. Unit Testing Readers/Writers: Verify Bytes, Not Just Objects

Unit tests prove the parser/serializer works **before** wiring the HTTP runtime. Using JUnit 5 and the provider from our example:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.*;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.core.MediaType;
import org.junit.jupiter.api.Test;

class MoneyTextProviderTest {
    private final MoneyTextProvider provider = new MoneyTextProvider();

    @Test
    void readsStrictMoneyFormat() throws Exception {
        byte[] bytes = "USD 12.50".getBytes(StandardCharsets.UTF_8);
        MoneyText parsed = provider.readFrom(
            MoneyText.class, MoneyText.class,
            new java.lang.annotation.Annotation[0],
            MediaType.TEXT_PLAIN_TYPE,
            new jakarta.ws.rs.core.MultivaluedHashMap<>(),
            new ByteArrayInputStream(bytes));

        assertEquals("USD", parsed.currency());
        assertEquals(new BigDecimal("12.50"), parsed.amount());
    }

    @Test
    void rejectsMalformedOrOversizedBody() {
        byte[] huge = new byte[65];
        assertThrows(BadRequestException.class, () -> provider.readFrom(
            MoneyText.class, MoneyText.class,
            new java.lang.annotation.Annotation[0],
            MediaType.TEXT_PLAIN_TYPE,
            new jakarta.ws.rs.core.MultivaluedHashMap<>(),
            new ByteArrayInputStream(huge)));
    }

    @Test
    void writesTwoDecimalDigits() throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        provider.writeTo(
            new MoneyText("USD", new BigDecimal("13.75")),
            MoneyText.class, MoneyText.class,
            new java.lang.annotation.Annotation[0],
            MediaType.TEXT_PLAIN_TYPE,
            new jakarta.ws.rs.core.MultivaluedHashMap<>(),
            output);

        assertEquals("USD 13.75",
            output.toString(StandardCharsets.UTF_8));
    }
}
```

Test additional edge cases: `USD 12.5`, `USD -1.00`, `USD 12,50`, `USD 12.50\\n`, 65 bytes, unknown currency, unsupported charset, and writer amounts with >2 decimals. When `isReadable`/`isWriteable` support only `MoneyText`, assert both true and false cases.

**Unit tests do not prove the provider is discovered by the runtime** or that `@Produces`/`@Consumes` negotiate properly: HTTP integration tests are required.

## 19. HTTP Integration Tests: 200, 400, 406, 415, and Auth

REST Assured style assertion against a running Jakarta REST runtime with the provider registered. `testToken` must be a valid fixture for your security config, never a production token:

```java
import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.*;

given()
    .auth().oauth2(testToken)
    .header("Content-Type", "text/plain; charset=UTF-8")
    .accept("text/plain")
    .body("USD 12.50")
.when()
    .post("/api/fee-estimates")
.then()
    .statusCode(200)
    .header("Content-Type", containsString("text/plain"))
    .body(equalTo("USD 13.75"));
```

Key negative tests:

| Request | Expectation per Example Contract |
|---|---|
| `text/plain` valid grammar, authorized | 200, valid UTF-8 body |
| `text/plain` invalid grammar | 400, error omits raw body |
| `text/plain` 65+ bytes | 400 or gateway body limit per policy |
| `Content-Type: application/json` | 415 |
| `Accept: application/json` when producing text only | 406 |
| `charset=ISO-8859-1` | 415 per reader policy |
| Missing token | 401 |
| Authenticated token lacking `fee:estimate` role | 403 |
| Writer receives unnormalizable entity | Server error, no stack trace leaked |
| Unregistered provider | Test catches conversion/deployment failure rather than passing silently |

To distinguish routing failures from reader errors, log internal traces with a correlation ID; never return provider/class names or stack traces to clients. You can add dual-representation tests (`Accept: application/json` and `text/plain`) if the resource genuinely supports both, provided both handlers/providers and negotiation policies are built.

## 20. Practice Exercise: Extending a REST Endpoint for CSV Export

### Requirements

`GET /api/orders/export` returns a tenant-scoped export. Clients may request `Accept: text/csv` or `application/json`. The backend currently exports JSON only from `List<OrderView>`; add CSV without breaking existing consumers.

**Tasks:**

1. Diagram the resource → writer → HTTP bytes pipeline and mark where security, validation, and exception mappers run.
2. Design `@Produces` and provider selection so JSON keeps working and CSV is selected via `Accept`.
3. If writing `MessageBodyWriter<ExportRows>`, restrict `isWriteable` by class/media type instead of `Object` and `*/*`.
4. For CSV, design headers and row escaping following quote/comma/newline rules; **block spreadsheet formula injection** per your threat model. Never use the simple text parser from `MoneyText` as a CSV parser.
5. Cap record count and size; choose pagination or streaming, explaining error tradeoffs after the response commits.
6. Filter by tenant **before** passing data to the writer; never trust a client-supplied `tenantId`.
7. Write integration tests: JSON preserves old schema, CSV sets proper `Content-Type`, `Accept: application/xml` returns 406, cross-tenant leaks nothing.
8. Address `Vary: Accept`, `Content-Disposition`, UTF-8 charset, BOM policy, and CSV formula escaping; never build filenames from untrusted request input susceptible to header injection.
9. If running on Spring MVC, explain why `HttpMessageConverter`/`ResponseEntity` (or equivalent) is required instead of assuming a Jakarta `@Provider` is called.

### Solution Hints

One option is two resource methods or one method returning `Response` with explicitly chosen representations and matching writers. A CSV writer can stream row-by-row, provided errors, quoting, and permissions are handled upfront; for long exports, create an async job and provide a download URL upon completion. **Never let a writer authenticate users or query unbounded orders.**

## 21. Pre-Release Checklist

- [ ] `@Consumes`/`@Produces` match `Content-Type`/`Accept` and 406/415 statuses accurately.
- [ ] Reader `isReadable` and writer `isWriteable` match only intended Java/media types.
- [ ] Providers are discovered/registered by the runtime and verified by integration tests.
- [ ] Readers bound bytes, charset, nesting/record counts; never call unbounded `readAllBytes()`.
- [ ] Writers normalize data before writing to avoid post-commit failures.
- [ ] DTO/schema/JSON-B/Jackson configurations have explicit contracts and tests.
- [ ] `GenericEntity`/`GenericType` used wherever generic metadata risks erasure.
- [ ] 400/406/415/500 and Problem Details/error mapping accurately reflect causes.
- [ ] Inputs disallow arbitrary binding of privileged fields; services enforce owner/tenant.
- [ ] No tokens, PII, stack traces, or raw bodies leaked in responses or logs.
- [ ] Body size/rate/concurrency, stream cleanup, and output injection are controlled.
- [ ] Unit tests check byte parsing/serialization; HTTP tests check provider selection/content negotiation.
- [ ] If using Spring MVC/WebFlux, use the framework's native extension points.
- [ ] With multiple representations, caching/`Vary: Accept` and security are tested through the gateway.

## 22. Conclusion

**`MessageBodyReader` and `MessageBodyWriter` form the byte ↔ Java entity boundary** in Jakarta REST. Readers consume HTTP request bodies by Java type and `Content-Type`; writers produce response bodies by Java type and `Accept`/`@Produces`. `@Provider` and selection rules work only when the implementation actually registers the provider and supplies converters for every representation.

Sound design goes beyond getting parse/serialize to run: it requires **media types, charsets, limits, error mapping, tenant authorization, and real HTTP tests**. In Java/Spring, identify the runtime's true extension points (Jakarta REST providers differ from Spring converters/codecs); in Jakarta REST, pair byte-level unit tests with integration tests for 400/406/415, security, and streaming. Data conversion then becomes a reliable part of the REST contract rather than a hidden source of bugs.
