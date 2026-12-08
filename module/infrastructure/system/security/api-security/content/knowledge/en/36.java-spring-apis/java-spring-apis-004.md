# Bean Validation and Request Size Limits

## 1. Why Validation and Request Limits Must Work Together

APIs receive data from clients, partners, and other services. Incoming data may miss fields, have wrong types, exceed valid ranges, contain overly large nested structures, or be large enough to exhaust memory and CPU. Even a successfully authenticated request can cause business logic errors, corrupt data, or exhaust resources if the server does not validate inputs.

In Java and Spring, Bean Validation expresses constraints on DTOs, method parameters, and object graphs. Annotations such as `@NotBlank`, `@Size`, `@Positive`, or custom constraints catch invalid data early and consistently.

However, DTO validation typically runs after the HTTP body has already been read and deserialized into objects. Therefore, `@Size(max = 100)` on a `String` does not stop a client from sending hundreds of megabytes of JSON before the validator runs. Size limits are needed at the gateway/proxy, servlet container, and application processing layers tailored to each endpoint type.

These two controls solve different problems:

- **Bean Validation:** Does the parsed data conform to structure, value range, and input business rules?
- **Request size/resource limits:** Should the server accept reading, parsing, and processing this volume of data?

Never use validation as a substitute for authorization, sanitization, or rate limiting. A structurally valid request may still be unauthorized; a small request can still be abusive if sent repeatedly.

## 2. Adding Bean Validation to Spring Boot

In Spring Boot, add the validation starter to bring in a Jakarta Bean Validation provider:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Spring MVC triggers validation on request DTOs when parameters are annotated with `@Valid` or `@Validated` as appropriate. Validate dedicated request DTOs instead of binding requests directly to JPA/domain entities; DTOs specify the exact fields clients may send.

## 3. Common Core Constraints

| Constraint | Purpose | Notes |
|---|---|---|
| `@NotNull` | Value must not be `null`. | Does not forbid empty strings or empty lists. |
| `@NotBlank` | String must contain at least one non-whitespace character. | Applies only to `CharSequence`. |
| `@NotEmpty` | String, collection, map, or array must not be empty. | Whitespace-only strings can pass; use `@NotBlank` when needed. |
| `@Size(min, max)` | Limits length/size of strings, collections, maps, or arrays. | Does not limit total HTTP body bytes. |
| `@Positive`, `@PositiveOrZero` | Requires strictly positive or non-negative numbers. | Choose according to business domain bounds. |
| `@Min`, `@Max`, `@DecimalMin`, `@DecimalMax` | Constrains numeric ranges. | For money, use `BigDecimal` with explicit scale/precision. |
| `@Email` | Checks basic email syntax. | Does not prove the address exists or belongs to the sender. |
| `@Pattern` | Matches a string against a regular expression. | Avoid regexes with catastrophic backtracking (ReDoS). |
| `@Past`, `@Future` | Checks temporal ordering. | Account for timezones and clock sources. |

Constraints must match the data type. For instance, `@NotBlank` does not replace `@NotNull` for non-string fields; `@Size` on strings does not limit UTF-8 encoded byte length; `@Email` is not identity verification.

## 4. Validating Requests with DTOs

Example order-creation API accepting only client-permitted fields:

```java
public record CreateOrderRequest(
    @NotBlank
    @Size(max = 80)
    String reference,

    @NotNull
    @DecimalMin(value = "0.01")
    @Digits(integer = 10, fraction = 2)
    BigDecimal amount,

    @NotEmpty
    @Size(max = 50)
    List<@NotNull @Valid CreateOrderLineRequest> items
) {}

public record CreateOrderLineRequest(
    @NotBlank
    @Size(max = 40)
    String productCode,

    @NotNull
    @Positive
    @Max(1000)
    Integer quantity
) {}
```

Controller triggering validation:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orderService.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}
```

`@Valid` on the list element type ensures every line item is validated, not just whether the list is empty. Without `@Valid`, constraints inside `CreateOrderLineRequest` may not execute across the object graph as expected.

DTOs must omit fields like `tenantId`, `ownerId`, `role`, `paymentStatus`, or `approvedBy` when callers are not allowed to set them. Those values must come from the principal, policies, or server-side workflows. Validation verifies permitted input data; it does not make a privileged field legitimate merely because its value has the right type.

## 5. Validating Nested Objects and Collections

Requests may contain deeply nested objects or large collections. Validate every element and cap maximum counts.

```java
public record CreateBatchRequest(
    @NotBlank
    @Size(max = 60)
    String batchReference,

    @NotEmpty
    @Size(max = 100)
    List<@NotNull @Valid BatchItemRequest> items
) {}

public record BatchItemRequest(
    @NotNull UUID resourceId,
    @NotBlank @Size(max = 30) String action
) {}
```

`@Size(max = 100)` caps the item count after the collection is constructed. It does not replace a body byte limit because a single item could carry huge strings, deep JSON nesting, or extra unused fields before validation runs. Enforce limits simultaneously for:

- Total HTTP body bytes.
- Element counts in each collection/batch.
- Individual string lengths and allowed field counts.
- JSON nesting depth or structural limits where supported by the parser.
- Total processing cost, query count, and downstream calls per batch.

Do not accept `Map<String, Object>` or unbounded dynamic JSON unless business needs demand it. Flexible structures require schema allowlists, key-count limits, key-length limits, value-type checks, and nesting depth caps.

## 6. Cross-Field Validation and Business Rules

Some invariants cannot be expressed on a single field—for instance, `startDate` must precede `endDate`, or `discount` must not exceed `subtotal`.

You can define a class-level constraint:

```java
@ValidDateRange
public record BookingRequest(
    @NotNull LocalDate startDate,
    @NotNull LocalDate endDate
) {}
```

Illustrative annotation and validator:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = DateRangeValidator.class)
public @interface ValidDateRange {
    String message() default "Invalid date range";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}

public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {
    @Override
    public boolean isValid(
            BookingRequest value,
            ConstraintValidatorContext context) {
        if (value == null || value.startDate() == null || value.endDate() == null) {
            return true; // Field-level @NotNull reports missing values.
        }
        return value.startDate().isBefore(value.endDate());
    }
}
```

The validator returns `true` when required fields are missing so `@NotNull` reports the exact missing property; returning `false` at the same time would produce duplicate errors. You can use `ConstraintValidatorContext` to attach violations to a specific property when needed.

Rules depending on live data—such as sufficient inventory or whether the user still belongs to the tenant—usually belong in the service/domain layer within a transaction. Avoid querying the database inside every validation annotation indiscriminately, as doing so causes N+1 queries, race conditions, or hard-to-test validators. Final invariants under concurrency must be enforced at the domain/database layer.

## 7. Method Validation in the Service Layer

Controller validation protects the HTTP boundary. Services may also be called from queue consumers, schedulers, or other services, so critical invariants should not rely solely on controllers.

Method validation example:

```java
@Service
@Validated
public class TransferService {
    public TransferResult transfer(
            @NotNull UUID sourceAccountId,
            @NotNull UUID destinationAccountId,
            @NotNull @Positive BigDecimal amount) {

        if (sourceAccountId.equals(destinationAccountId)) {
            throw new IllegalArgumentException("Accounts must differ");
        }
        return performTransfer(sourceAccountId, destinationAccountId, amount);
    }
}
```

Method validation requires activation via a Spring proxy and proper configuration; self-invocation within the same bean may bypass the proxy. Verify actual behavior with tests. `@NotNull`/`@Positive` do not replace authorization: the service must still verify the caller is allowed to transfer from the source account and business conditions are met.

## 8. Validation Groups for Create vs. Update

A DTO may have different requirements between create and update operations. Bean Validation groups let you select constraint sets per operation, though they should be used intentionally to keep policies readable.

```java
public interface Create {}
public interface Update {}

public record ProfileRequest(
    @NotBlank(groups = Create.class)
    @Size(max = 80, groups = {Create.class, Update.class})
    String displayName,

    @NotNull(groups = Create.class)
    @Email(groups = {Create.class, Update.class})
    String email
) {}
```

Controllers can activate the corresponding group with `@Validated(Create.class)` or `@Validated(Update.class)` per Spring MVC configuration. For PATCH, explicitly define the distinction between omitted fields, `null` fields, and empty fields; Bean Validation alone does not define partial-update semantics.

Never use validation groups to model roles or access permissions. Roles are an authorization concern; validation groups only select data constraint sets. Never allow a caller to choose the validation group via a request field on the same DTO.

## 9. Validating Enums, Identifiers, and Formats

For enums, use Java enum types or an explicit allowlist parser. Never accept arbitrary strings and use reflection/class names to instantiate types.

For identifiers:

- Check format/length before querying.
- Never treat an unpredictable UUID as authorization.
- Never let clients assign tenant/owner identity when policy requires server assignment.
- Avoid logging sensitive raw identifiers unnecessarily.

For regular expressions:

- Use simple patterns with bounded input lengths.
- Avoid nested quantifiers or backtracking constructs that can cause ReDoS.
- Test against long strings and pathological inputs.
- When a dedicated parser library exists for complex formats, prefer the parser.

`@Email` only checks syntax per the provider; it does not verify mailbox ownership. `@Pattern` only confirms string matching; it does not make HTML/SQL/shell output safe. Encode per output context and use parameterized queries/allowlists at the proper layer.

## 10. Returning Safe and Consistent Validation Errors

Spring MVC typically throws `MethodArgumentNotValidException` when `@Valid @RequestBody` fails constraints. Depending on Spring Framework version and parameter declarations, method validation may throw `HandlerMethodValidationException` or `ConstraintViolationException`.

Responses should tell the client which fields failed and provide stable error codes, without exposing rejected values, stack traces, class names, SQL, or internal data.

Example using `ProblemDetail`:

```java
@RestControllerAdvice
public class ApiValidationAdvice {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception) {

        List<Map<String, String>> errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                "field", error.getField(),
                "code", safeCode(error.getCode())
            ))
            .toList();

        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Request validation failed");
        problem.setDetail("One or more fields are invalid.");
        problem.setProperty("errors", errors);

        return ResponseEntity.badRequest().body(problem);
    }

    private String safeCode(String code) {
        return switch (code == null ? "" : code) {
            case "NotNull", "NotBlank", "NotEmpty", "Size",
                 "Positive", "PositiveOrZero", "Email", "Pattern",
                 "DecimalMin", "DecimalMax", "Digits" -> code;
            default -> "InvalidValue";
        };
    }
}
```

`ProblemDetail` is included in modern Spring Framework releases. For older versions, use a contract-defined error response DTO. Never include `FieldError.getRejectedValue()` in responses or logs, as it may contain passwords, tokens, PII, or huge payloads. `getDefaultMessage()` should also be controlled to avoid leaking implementation details.

Common status conventions:

| Situation | Typical Status |
|---|---:|
| Invalid JSON/fields | `400 Bad Request` |
| Request body exceeds limit | `413 Content Too Large` (also known as Payload Too Large) |
| Endpoint does not support Content-Type | `415 Unsupported Media Type` |
| Missing/invalid authentication | `401 Unauthorized` |
| Authenticated but insufficient permission | `403 Forbidden` or `404` per resource-hiding policy |
| Rate limit exceeded | `429 Too Many Requests` |

Do not return `400` for every failure, because clients and monitoring need to distinguish validation errors from body size limits, authentication failures, and rate limits.

## 11. Why `@Size` Is Not a Request Body Size Limit

Suppose a DTO has:

```java
public record SearchRequest(
    @Size(max = 100) String query
) {}
```

This constraint checks the length of `query` after JSON has been read and deserialized. It does not limit:

- Total HTTP body bytes.
- Extra unused fields omitted from the DTO.
- JSON nesting depth or structural tokens traversed by the parser.
- Element counts in another collection lacking its own constraint.
- Decompressed byte count when the request uses content encoding.
- CPU time or database queries triggered by valid-looking data.

Java string length also differs from UTF-8 byte length over the wire—for instance, Unicode characters can span multiple bytes. Checks are therefore required at both transport and DTO/domain layers.

## 12. Layering Request Limits

No single Spring property applies uniformly across all HTTP bodies and servlet containers. Place limits where oversized requests can be rejected early:

1. **CDN/WAF/API gateway/reverse proxy:** limit body sizes before requests reach the application, tailored by route/content type to block oversized traffic early.
2. **Servlet container:** configure header, form-parsing, multipart, and connection limits for your container.
3. **Application:** inspect `Content-Length` when present, enforce actual byte limits while streaming, and cap collection/parser limits and item counts.
4. **Business/service:** cap cost, operation counts, downstream calls, duration, and concurrency.

Nginx reverse proxy example:

```nginx
server {
    client_max_body_size 1m;

    location /api/search {
        proxy_pass http://api_backend;
    }

    location /api/files {
        client_max_body_size 10m;
        proxy_pass http://api_backend;
    }
}
```

This example only illustrates per-location limits. Nginx can return `413` before the request reaches Spring. Configure consistent limits across every ingress path; if a route can bypass the proxy or reach the backend directly, edge limits alone are insufficient.

Choose limits based on the API contract. A JSON search endpoint may only need a few hundred KB; an upload endpoint may need more, backed by quotas, streaming, and file scanning. Never raise a global limit just to accommodate one specialized endpoint.

## 13. Limits in Spring Boot and the Servlet Container

For multipart uploads, Spring Boot provides common settings:

```properties
spring.servlet.multipart.max-file-size=10MB
spring.servlet.multipart.max-request-size=12MB
spring.servlet.multipart.file-size-threshold=0B
```

- `max-file-size` limits the size of a single multipart file.
- `max-request-size` limits the total multipart request size.
- `file-size-threshold` sets the threshold kept in memory before spilling to disk per container/framework behavior.

Place the multipart temp directory in an isolated location with restricted permissions if configuring `spring.servlet.multipart.location`. Monitor disk space, clean up temporary files, and cap part/field counts per container and application capabilities.

Some Tomcat settings such as `server.tomcat.max-http-form-post-size` apply to form data parsed into request parameters; do not assume they cap total bytes for arbitrary JSON bodies. `server.max-http-request-header-size` limits headers, not bodies. Check documentation for your exact container version and verify with real requests.

For JSON bodies, enforce an overall limit at the proxy/container or request-reading layer that counts actual bytes read. Checking `Content-Length` alone is insufficient because requests can use chunked transfer encoding without declaring a length upfront. If using a custom servlet filter/wrapper to cap the stream, ensure compatibility with async/non-blocking I/O, error handling, and message converters; test threshold enforcement when bodies arrive in chunks.

Never use `ContentCachingRequestWrapper` as a body-size limiter. This wrapper buffers bodies for logging/inspection and can retain data in memory; it is not a mechanism for rejecting oversized bodies.

## 14. Fail-Fast on Content-Length and Counting Actual Bytes

You can reject early when the `Content-Length` header declares a body above the limit:

```java
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class DeclaredContentLengthFilter extends OncePerRequestFilter {
    private static final long MAX_JSON_BYTES = 1_048_576;

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        long declaredLength = request.getContentLengthLong();
        if (declaredLength > MAX_JSON_BYTES) {
            response.sendError(413, "Request body too large");
            return;
        }
        chain.doFilter(request, response);
    }
}
```

This is only an illustrative fail-fast check, not complete protection for all requests. `getContentLengthLong()` returns `-1` when length is unknown; this filter does not count actual bytes in chunked bodies. Combine it with gateway/container limits and a bounded stream reader that halts as soon as total bytes cross the threshold. Never read the entire body into a `byte[]` just to measure length, as that triggers the very memory exhaustion you are trying to prevent.

A bounded reader should count bytes while reading, abort immediately upon exceeding the limit, avoid unnecessary full buffering, and return a consistent `413` error. For uploads, stream to temp files or object storage with quotas instead of loading whole files into the heap. Account for decompressed bytes if the application accepts compressed request bodies.

## 15. Multipart and File Upload Limits

Multipart requests involve multiple dimensions: total body size, individual file size, part count, text fields, filename metadata, and temp storage. Setting `max-file-size` alone is not enough if a request contains thousands of tiny parts or huge text fields.

Specify limits for:

- Maximum total request bytes.
- Maximum size per file.
- Maximum number of files and total multipart parts.
- Maximum lengths for field names, filenames, and text fields.
- Storage quotas per user/tenant/day.
- Upload duration and minimum transfer rate if supported by the gateway.
- Quarantine area, scanning, and cleanup lifecycle.

Never trust client-supplied MIME types, extensions, or filenames. After receiving a file, detect content type from bytes, scan for malware per policy, and keep files quarantined until processing succeeds. Limit archive expansion, entry counts, nesting, and decompression ratios to prevent zip bombs.

For very large uploads, consider direct uploads to private object storage using server-generated pre-signed URLs with enforced method/size/expiry constraints, followed by backend verification of the object and permissions before marking it available.

## 16. Limiting Headers, Query Strings, and Content Encoding

The body is not the only part capable of exhausting resources:

- **Headers:** cap total header size and header count; avoid oversized `Authorization`/`Cookie` headers.
- **Query string:** cap URL length, parameter count, value lengths, and filter complexity.
- **Path:** cap segment count and identifier lengths; do not log raw paths if they contain sensitive data.
- **JSON:** cap nesting depth, string length, number length, token count, and collection size if supported by the parser.
- **Content encoding:** if accepting `gzip`/`br` or other encodings, cap both compressed bytes and expanded bytes; enforce decompression ratios and time limits.
- **Multipart:** cap files, parts, fields, and total size.

Do not enable request compression just to save bandwidth without decompression limits. A tiny compressed payload can expand massively in memory/CPU. If compressed requests are unnecessary, reject unsupported content encodings.

## 17. Limiting Post-Validation Processing Costs

A small, valid request can still trigger heavy work. For example, a batch of 100 items where each item runs 20 queries and 5 downstream calls can overload services despite a tiny payload.

Also enforce:

- Max page sizes and max batch item counts.
- Query complexity/depth limits for GraphQL or filter DSLs.
- Timeouts and cancellation for queries, parsers, and downstream calls.
- Concurrency limits for exports, reports, uploads, and resource-intensive tasks.
- Rate limits per principal, client, tenant, and route.
- Periodic quotas for storage, API calls, or compute.
- Idempotency for operations with side effects so retries do not multiply impact.
- Circuit breakers/bulkheads so one dependency or tenant cannot starve the entire worker pool.

Validation checks whether a request matches the contract; resource budgets check whether the request is allowed to consume the requested resources right now. Both decisions must be designed separately.

## 18. Choosing Responses for Oversized Requests

When a body exceeds limits, return `413` with a short, consistent response. Avoid revealing detailed internal limits if doing so unnecessarily exposes configuration; published maximums may be documented in the API contract.

Example:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/request-too-large",
  "title": "Request body too large",
  "status": 413,
  "detail": "The request exceeds the maximum size allowed for this endpoint."
}
```

Validation errors can return field names and codes, but never rejected values. Never echo raw input back into the response. If a proxy rejects a request before it reaches the application, its response format may differ; configure edge error mapping if the contract requires uniformity.

Log events with route, declared/observed size where available, status, request ID, and policy limit ID. Never log bodies or sensitive filenames/field contents. Emit metrics on `413` responses to distinguish misconfigured clients from abuse.

## 19. Combined Configuration Example

An illustrative configuration splitting limits by endpoint:

```yaml
api-limits:
  routes:
    search:
      max-body-bytes: 262144
      max-items: 50
      timeout: 2s
    batch-update:
      max-body-bytes: 524288
      max-items: 100
      timeout: 5s
    file-upload:
      max-request-bytes: 12582912
      max-file-bytes: 10485760
      max-files: 3
      concurrency-per-tenant: 2
```

This is an example application policy schema, not default Spring Boot properties. Map these values to the corresponding gateway, servlet container, multipart resolver, and service limits. Ensure the lowest limit is intentional and layers do not conflict in ways that reject valid endpoints unexpectedly.

## 20. Testing Bean Validation

Test constraints at both DTO and API levels:

| Test Case | Input | Expected Result |
|---|---|---|
| Required string | `null`, `""`, whitespace-only | Rejected by `@NotBlank` |
| String length | Exact max and max + 1 | Boundary accepted; over-limit rejected |
| Numeric range | 0, negatives, min/max, and out-of-bounds | Matches defined business bounds |
| Decimal precision | Too many digits or excessive scale | Rejected per `@Digits`/domain rules |
| Nested object | Child line item missing required field | `@Valid` reports error on that item |
| Collection size | 0, max items, and max + 1 | Matches `@NotEmpty`/`@Size` limits |
| Cross-field | Start after end or conflicting fields | Rejected by class-level constraint |
| Enum/format | Off-allowlist value or malformed identifier | Rejected prior to business operation |
| Validation group | Create missing required field; update omits field per contract | Group constraints execute per operation |
| Unknown property | Client sends field absent from DTO | Strict/ignore policy enforced; no mass assignment |
| Error response | Trigger multiple validation errors | Stable field/code list; no rejected values or stack traces |

Test both unit validators and API integration. A passing validator unit test does not prove Spring MVC actually invokes `@Valid` on the real endpoint.

## 21. Testing Request Size and Resource Limits

Test body sizes just below, at, and above limits. Vary how bodies are transmitted to catch header-only enforcement:

- Explicit `Content-Length` below, equal to, and above the limit.
- Chunked transfer or streams without declared length.
- JSON body containing one huge string.
- JSON with many extra fields or deep nesting.
- Multipart with one large file, many small files, or excessive parts/fields.
- Gzip body with small compressed size but large expanded size.
- Slow uploads, mid-stream client disconnects, and concurrent requests.
- Batches at max items and max + 1 items.

Verify outcomes:

- Oversized requests abort before exhausting memory or CPU.
- `413` is returned consistently per contract.
- No partial business side effects or `AVAILABLE` files remain when uploads fail.
- Temporary files, multipart parts, and staging objects are cleaned up.
- Metrics/logs capture request ID and size metadata without payloads.
- One tenant sending large requests does not starve other tenants' resources.

Do not rely solely on MockMvc if limits live in a reverse proxy or servlet container. Run integration tests through real ingress/containers in test environments, since MockMvc does not fully replicate HTTP chunking, proxy buffering, or container parser limits.

## 22. MockMvc Example for Validation and Request Errors

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderValidationTest {
    @Autowired MockMvc mvc;

    @Test
    void rejectsBlankReference() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "reference": "   ",
                      "amount": 12.50,
                      "items": [{
                        "productCode": "SKU-1",
                        "quantity": 1
                      }]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors[0].field").value("reference"));
    }

    @Test
    void rejectsTooManyItems() throws Exception {
        // Fixture generates max + 1 items; no need to hardcode a large body.
        String body = requestWithItemCount(51);

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isBadRequest());
    }
}
```

This example uses `jsonPath` and an illustrative helper; match your application's response schema. For `413`, add integration tests hitting the configured gateway/container rather than assuming MockMvc enforces infrastructure limits.

## 23. Common Anti-Patterns

| Anti-Pattern | Risk | Fix |
|---|---|---|
| Relying only on `@Size` for request limits | Validation runs after parsing; fails to stop huge bodies | Limit bytes at edge/container and via bounded streaming |
| Checking only `Content-Length` | Chunked/unknown-length bodies bypass check | Count actual bytes read and enforce at proxy/container |
| Using `ContentCachingRequestWrapper` as a limiter | Buffers large bodies in memory without enforcing rejection | Use dedicated request-size enforcement |
| Using JPA entities as `@RequestBody` | Clients bind server-owned fields / mass assignment | Use dedicated DTOs with field allowlists |
| Forgetting `@Valid` on nested lists | Element constraints fail to run as expected | Use container element constraints and `@Valid` |
| Complex regexes with unbounded input | Can cause ReDoS | Keep regexes simple, bound length, and test worst cases |
| Returning rejected values in errors | Can echo passwords, tokens, PII, or huge bodies | Return only field paths and standardized error codes |
| Single body limit across all routes | Blocks uploads or lets JSON endpoints accept excessive data | Configure limits per route/content type/use case |
| Limiting only individual multipart files | Many tiny parts or large fields still exhaust resources | Limit total request size, file count, part count, and field size |
| Ignoring decompressed size | Small compressed payloads expand massively | Cap compressed and expanded bytes/ratios |
| Unbounded batch/query cost | Small bodies still trigger excessive queries/downstream work | Cap max items, complexity, timeouts, concurrency, and quotas |
| Testing only with MockMvc | Misses real ingress/container limits | Run integration tests through proxy and servlet container |

## 24. Implementation Checklist

- [ ] `spring-boot-starter-validation` is present and separate DTOs are used for requests?
- [ ] Required, length, range, format, and nested collection constraints are declared?
- [ ] `@Valid` is applied to nested objects and every collection element?
- [ ] Cross-field/domain invariants are enforced at the right layer?
- [ ] Method validation is enabled and tested through Spring proxies?
- [ ] Validation groups are used only for create/update semantics, never instead of authorization?
- [ ] Clients cannot bind `tenantId`, `ownerId`, roles, or server-owned fields?
- [ ] Error responses never expose rejected values, stack traces, or sensitive data?
- [ ] Body byte limits are enforced at the gateway/proxy and appropriately at application/container?
- [ ] Chunked/unknown-length bodies are bounded by actual bytes read?
- [ ] Multipart has max file, total request, file/part count limits, and temp storage policies?
- [ ] Headers, queries, JSON depth, and compressed/expanded bytes are bounded?
- [ ] Page/batch/query complexity, timeout, concurrency, rate limit, and quota controls are in place?
- [ ] Oversized requests return `413` with zero partial side effects?
- [ ] Tests cover just-under/at/over limits, chunked, multipart, gzip, and concurrent requests?
- [ ] Integration tests run through the actual reverse proxy and servlet container?
- [ ] Logs/metrics record only required metadata without logging bodies or secrets?

Bean Validation enables Spring APIs to reject malformed contracts and reduce business-layer failures, while request size limits protect resources before data is parsed or processed. Sound designs combine DTO allowlists, nested/cross-field constraints, service-boundary validation, actual byte limits at edge/container/application layers, and budgets for batch/downstream work. Always verify both the response and underlying data state after a rejected request; a validation error or `413` only holds value when the rejected request leaves zero unintended side effects.
