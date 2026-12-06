# DTO Design, Size Limits, and Input Validation

RSocket enables continuous payload transmission across request-response, request-stream, and request-channel interactions. Because connections can be long-lived and many streams can run concurrently, an unchecked payload can exhaust memory, increase latency, or cause services to process unexpected data.

Safe payload design starts with an explicit data contract. Java applications should use dedicated DTOs for each communication direction, bound data and metadata sizes, validate both structure and business semantics, and verify permissions to perform the operation. These validation layers complement RSocket flow control: backpressure regulates the number of elements sent according to demand, while size limits and validation protect resources and data correctness.

## 1. Payload Is the Data Boundary Between Two Peers

An RSocket payload can carry two parts:

- **Data:** business content, typically converted by a codec from Java objects into JSON, CBOR, or another binary format.
- **Metadata:** auxiliary information such as route, MIME type, tracing, or authentication data per application conventions.

Both data and metadata originate from the remote peer. Even when a connection is established and encrypted with TLS, payload content must still be treated as untrusted input requiring validation. TLS protects the transport channel and connection identity per configuration; it does not guarantee that a DTO is valid or that the sender is authorized to modify the resource referenced in the payload.

A typical processing flow:

~~~mermaid
flowchart LR
    A[Sending peer] --> B[Transport / RSocket frame]
    B --> C[Size limits]
    C --> D[Decode payload]
    D --> E[DTO structural validation]
    E --> F[Business rule validation]
    F --> G[Authorization check]
    G --> H[Service processing]
    H --> I[Response or stream]
~~~

Each step has a dedicated goal. Size limits should be enforced before the application has to hold an oversized payload in memory. Decoding converts bytes into data types. Structural validation checks required fields, lengths, and formats. Business validation checks relationships such as valid quantities or allowed state transitions. Authorization confirms the current peer has permission to execute the operation.

## 2. Designing DTOs Around the Communication Contract

A DTO (Data Transfer Object) describes data crossing the boundary between client and server. A DTO should reflect the exact needs of one operation, with clear field names and appropriate data types.

Do not accept persistence entities directly as input payloads. Entities often contain internal relationships, management state, audit fields, or properties not meant for clients. Binding untrusted data directly into entities can let a client attempt to modify fields that the API never intended to expose for updates.

### Separate DTOs by Purpose

For example, an order service can define:

- CreateOrderRequest: data the client sends to create an order.
- OrderLineRequest: a line item in the request.
- OrderAccepted: response confirming acceptance.
- OrderStatusUpdate: an element in a status-update stream.

Request and response DTOs can have different fields. Clients should not be allowed to supply server-managed fields such as **createdAt**, **approvedBy**, **internalStatus**, or totals recalculated by the server.

### Use Data Types with Explicit Bounds

| Data | Type to Consider | Reason |
|---|---|---|
| Identifier | UUID or bounded String | Avoid arbitrary, overly long strings |
| Quantity | int or long with explicit range | Avoid negative or out-of-bounds numbers |
| Money | BigDecimal with controlled precision/scale | Avoid binary floating-point precision errors |
| Timestamp | Instant or time type with explicit timezone | Avoid inconsistent time interpretation |
| List | List with element count limit | Control request size and induced workload |
| Free-form text | String bounded by characters and bytes | Reduce risk of oversized payloads |

Do not use Object, arbitrary maps, or overly broad polymorphic structures for fields with a fixed contract. If schema extensibility is needed, explicitly define fields, types, versions, and compatibility rules.

### DTO Example with Jakarta Bean Validation

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import java.util.List;

public record CreateOrderRequest(
    @NotBlank
    @Size(max = 40)
    String customerId,

    @NotEmpty
    @Size(max = 50)
    List<@Valid OrderLineRequest> items,

    @Size(max = 500)
    String note
) {}

public record OrderLineRequest(
    @NotBlank
    @Size(max = 40)
    String sku,

    @Positive
    int quantity
) {}
~~~

The annotations express part of the contract:

- @NotBlank requires a string with non-whitespace content.
- @NotEmpty requires a non-empty list.
- @Size bounds string length or collection element count.
- @Positive requires a number greater than 0.
- @Valid instructs the validator to also validate nested elements inside.

@Size on a String limits the number of character units as defined by the validator, not UTF-8 byte count. For multilingual content or binary data, enforce byte limits separately at the payload layer.

## 3. Structural Validation and Business Rules

Validation should be layered so errors are caught in the right place.

### Structural Validation

Checks whether the DTO conforms to the schema:

- Required fields are present.
- Strings are non-blank and within length bounds.
- Numbers fall within allowed ranges.
- Lists obey maximum element counts.
- Nested elements are validated as well.
- Enums or status codes belong to the defined set of values.

For instance, a request with 10,000 line items—even if every line is individually valid—can generate excessive work. Therefore, collections must also be bounded at the parent level.

### Business Rule Validation

A DTO can be structurally valid yet invalid under business rules. Examples:

- Item quantity must not exceed available stock.
- End date must be after start date.
- Customer ID must belong to the current tenant.
- An order status can only transition to a valid next state.
- Total order amount must not exceed limits.

Rules depending on current state should be validated in the service or domain layer, not solely in DTO annotations. Access control checks must also rely on the session principal and actual resource; never trust a client-declared customerId or tenantId.

### Performing Validation in Spring

Spring can integrate Jakarta Bean Validation for message handlers. Example endpoint handling a request:

~~~java
import jakarta.validation.Valid;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class OrderRSocketController {

    private final OrderService orderService;

    public OrderRSocketController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.create")
    public Mono<OrderAccepted> create(
            @Valid CreateOrderRequest request) {
        return orderService.create(request);
    }
}
~~~

The application must configure a Bean Validation provider and validation mechanism compatible with the Spring version in use. You can validate manually with jakarta.validation.Validator when explicit control over where errors are raised is needed:

~~~java
Set<ConstraintViolation<CreateOrderRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
~~~

Whether using automatic or manual validation, never wait until writing to the database to detect a structurally invalid request.

## 4. Payload and Frame Size Limits

Size limits act as a resource guardrail. An oversized payload can consume memory during frame reception, fragment reassembly, decoding, object instantiation, and business processing. A request with few fields can still be huge if it contains a long string or byte array.

Distinguish at least three limits:

1. **Frame size:** maximum bytes allowed for a single frame on the connection.
2. **Logical payload size:** total bytes of a payload after fragment reassembly.
3. **Field and structural limits:** string length, blob size, list element count, nesting depth.

Fragmentation splits a large payload into multiple smaller frames. It does not make the logical payload smaller and does not eliminate the need for a total size limit. A peer can send many fragments to assemble a payload exceeding what the application can safely hold in memory.

### Choosing Limits by Business Need

| Interaction Type | Example Data | Control Approach |
|---|---|---|
| Request-response | Single order lookup | Small DTOs, low total payload limit |
| Fire-and-forget | Signal or event | Limit payload size, send rate, and request count |
| Request-stream | Status updates | Limit per-element size and demand |
| Request-channel | Bidirectional data exchange | Limit per-payload, per-direction, and total session resources |
| Large payloads | Files or blobs | Use bounded chunked transfer or separate object storage |

There is no single maximum number that fits every application. Determine typical sizes, business maximums, concurrent stream counts, and memory budget per request. Then set thresholds consistently across transport, codec, and DTOs.

### Checking Bytes Before Decoding

For byte-array payloads, size can be checked before converting to objects:

~~~java
public final class PayloadLimits {

    private PayloadLimits() {}

    public static void checkDataSize(byte[] data, int maxBytes) {
        if (data == null) {
            throw new IllegalArgumentException("Payload data is required");
        }
        if (data.length > maxBytes) {
            throw new PayloadTooLargeException(maxBytes);
        }
    }
}
~~~

This illustrates a boundary where a byte array is already present. In real RSocket applications, configure limits at the transport or payload-ingestion layer to reject oversized data before creating multiple heap copies. Never check only after the codec has decoded the entire content.

### Counting UTF-8 Bytes Rather Than Only Characters

A String can use multiple UTF-8 bytes per character. When a contract specifies byte limits, measure after encoding:

~~~java
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
if (utf8Bytes > MAX_NOTE_BYTES) {
    throw new PayloadTooLargeException(MAX_NOTE_BYTES);
}
~~~

In production code, consider ways to avoid allocating an extra byte array copy solely to measure size when data is large. Character limits and byte limits can coexist because they protect different aspects.

## 5. Bounding Metadata Separately from Data

Metadata is usually smaller than data, yet can impact routing, codecs, and security handling. Metadata also needs size limits and format validation.

For example, routing metadata can contain a route name. Routes should belong to a published route set, have bounded length, and never be used as arbitrary expressions to invoke classes or methods. Tracing metadata should remain small and avoid unnecessary sensitive details.

Key principles:

- Limit total metadata size and individual metadata fields.
- Accept only supported MIME types.
- Verify that the route is in the list of valid endpoints.
- Do not log access tokens, passwords, or sensitive personal data.
- Do not trust tenant, user, or role values merely because they appear in metadata.
- Authenticate identity from the session's security mechanism; then check authorization per route.

Metadata is protocol and application data. It does not automatically constitute a trusted zone.

## 6. Codecs, Schemas, and Compatibility

Codecs determine how data is converted between bytes and objects. JSON is easy to inspect and broadly compatible; CBOR or binary formats can reduce size and encode/decode overhead for certain workloads. Codec selection should be based on compatibility, size, speed, and operational tooling requirements.

Regardless of format, both peers must agree on:

- Data and metadata MIME types.
- Field names, data types, and required rules.
- Handling of unrecognized fields.
- Conventions for numbers, timestamps, enums, and null.
- Versioning strategy when contracts evolve.

Schema changes should favor backward compatibility: adding optional fields with sensible defaults is usually safer than changing types or meanings of existing fields. When breaking changes are required, version the route or payload contract and maintain a transition period for old and new clients.

Avoid enabling overly permissive polymorphic deserialization on untrusted data. Codecs should only instantiate explicitly allowed types, preventing payloads from controlling arbitrary class instantiation.

## 7. Handling Validation Errors in Streams

In a reactive pipeline, validation can raise errors before the service executes business logic. Distinguish input data errors from system errors:

- **Invalid argument:** payload violates schema or field constraints.
- **Business rejection:** data is structurally valid but fails business rules.
- **Unauthorized/forbidden:** peer is unauthenticated or lacks permission.
- **Payload too large:** exceeds size limits.
- **Unexpected error:** internal, database, or infrastructure failure.

Never return stack traces, SQL queries, or internal details in error payloads. Error responses should carry a stable error code, safe message, and correlation ID for looking up server logs.

For request-stream and request-channel, an error can terminate the corresponding stream. If an element in a stream is invalid, choose an explicit policy:

- Terminate the stream and emit an error.
- Skip the invalid element and record the processing outcome.
- Emit a result wrapper type indicating per-element success/failure.

Never silently drop invalid data if business logic requires guaranteeing every event is processed. For bidirectional channels, define how an error in one direction affects the other direction and the session.

## 8. Protecting Resources When Receiving Realtime Data

Accurate validation is still insufficient if a peer can open too many streams or send requests too rapidly. Combine payload limits with operational safeguards:

- Limit concurrent connections and streams per peer or tenant.
- Set timeouts on requests and business operations.
- Use backpressure and demand to pace streams.
- Limit concurrency when calling databases or external services.
- Limit collection element counts and nesting depth.
- Rate-limit requests on sensitive routes.
- Cancel subscriptions and release buffers when streams complete or clients disconnect.
- Monitor memory, queues, payload rejection counts, and latency.

Backpressure controls the number of elements emitted according to demand; it does not limit bytes per element, does not replace rate limiting, and does not guarantee every external source can pause. Therefore, independent limits are needed at each layer.

## 9. Checklist for Designing a Payload Contract

Before publishing an RSocket route, answer these questions:

| Question | What to Define |
|---|---|
| Which operation does the payload serve? | Clear route and purpose |
| Does the DTO contain internal fields? | Keep only fields needed for the contract |
| Which fields are required? | Clear constraints and null rules |
| What is the maximum collection size? | Cardinality limits |
| What are the max bytes for data and metadata? | Separate limits for each part |
| Can the payload be fragmented? | Logical payload and reassembly limits |
| Who may invoke the route? | Authentication and authorization |
| How are validation errors represented? | Stable error codes without leaking internal details |
| How does the schema evolve? | Versioning and compatibility rules |
| What happens when a consumer is slow? | Demand, buffering, timeouts, and overflow policy |

## 10. Conclusion

DTOs define the data contract between two peers; size limits protect memory and processing overhead; validation confirms payloads match structural and business rules. Data and metadata must be controlled separately, while authorization must rely on the session's verified identity and permissions.

In Java/Spring Boot applications using RSocket, check sizes before decoding, use dedicated DTOs with Bean Validation, verify business rules in services, and apply resource limits per route. Combining these measures with backpressure, timeouts, concurrency limits, and observability keeps realtime streams operating safely under rising load or invalid input.
