# Adding Fields, Adding Enums, and Clients That Reject Unknown Data

> **Module:** `INTEGRATION_API_REST` — **API Evolution** chapter. This lesson analyzes REST API compatibility when extending JSON responses: adding new properties, adding new enum values, and how clients handle unknown data. Learners practice designing resource contracts, URIs, HTTP status codes, OpenAPI, and Java/Spring; combined with security, rollout strategies, and consumer testing. The goal is to **evolve an API without silently breaking deployed clients**.

## 1. Scenario: Backend Adds a Field, Old App Stops Working

A released mobile app calls `GET /v1/orders/ord_916`. Initial representation:

~~~json
{
  "id": "ord_916",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": "250000"
}
~~~

The backend rolls out estimated delivery tracking and adds `estimatedDeliveryAt`:

~~~json
{
  "id": "ord_916",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": "250000",
  "estimatedDeliveryAt": "2026-11-21T10:00:00Z"
}
~~~

Clients that only read known fields keep working; an SDK with `FAIL_ON_UNKNOWN_PROPERTIES` enabled or a closed-schema validator may throw an error and break the screen.

A similar issue occurs when the backend introduces a new state:

~~~json
{
  "id": "ord_916",
  "status": "AWAITING_VERIFICATION",
  "currency": "VND",
  "totalAmount": "250000"
}
~~~

This is a **new value for an existing field**. A client might fail to parse due to a closed enum, or fall into a default branch treating it like `PAID` and offering incorrect actions.

**Takeaway:** "additive-only" on the wire format **does not automatically mean** "compatible with every client". You must account for parsers, OpenAPI-generated code, business logic, field requiredness, UI display, and permissions.

### Learning Objectives

After this lesson, learners can evaluate **backward/forward compatibility**, write a Java tolerant reader with safe enum fallback, design strict request DTOs in Spring, author OpenAPI specs reflecting open/closed enums, and test multi-version rollouts.

## 2. Compatibility Does Not Have Only One Direction

Suppose server `S1` is running and client `C1` is already released. Later, `S2` and `C2` arrive:

| Question | Verification example |
|---|---|
| **Old client against new server?** | `C1` reads `S2`'s response that added `estimatedDeliveryAt` and a new status |
| **New client against old server?** | `C2` operates when `S1` does not yet have the new field |
| **Two versions running concurrently?** | Old mobile apps, new web app, and multiple server replicas deployed asynchronously |
| **Old persisted data still valid?** | Previously stored JSON, events, caches, or snapshots |

Deployments must support a **mixed-version period**; mobile apps do not update simultaneously with the backend.

### 2.1. What Is a Tolerant Reader?

A *tolerant reader* decodes **only the data it actually needs**, without requiring a representation to contain an exact fixed set of properties when the published schema permits extension. For instance, a client displaying `id` and `status` can ignore `estimatedDeliveryAt` if it does not support it yet.

**Response:** accept new fields per contract while validating essential fields. **New enums:** provide a safe fallback without guessing an old state. **Request:** the server may reject unknown fields to prevent mass assignment or typos.

It is not a blanket rule to "ignore all unknown data everywhere." Flexibility must match **the data flow direction and business risk**.

### 2.2. Distinguishing Response Changes from Request Changes

| Change | Typical compatibility | Conditions |
|---|---|---|
| Add **optional** property in response | Often compatible | Client reads flexibly; does not alter meaning of old fields |
| Add **required** property in request | **Breaking** for old clients | Old clients do not know to send the field |
| Add **optional** property in request | Usually compatible with old clients | Safe default exists, does not change old request meaning |
| Add enum value in response | **Breaking risk** | Client avoids closed enum or handles unknown values safely |
| Add accepted enum value in request | Can be compatible with old requests | Server still understands old values; contract and auth are clear |
| Rename or remove old property | Usually breaking | Old clients still rely on the field |
| Change type `"250000"` to number `250000` | Breaking for strict parsers | Wire type changed |
| Change field from always present to nullable | Breaking risk | Non-null-safe clients may crash |
| Change semantics of an old state | **Business breaking** | Even if JSON stays identical |

You still must test **real consumers**: `additionalProperties: false`, closed-enum SDKs, or new constraints can turn a seemingly additive change into a breaking one.

## 3. Adding a Field: "Optional" Is Necessary, Not Sufficient

Suppose the backend wants to add:

~~~json
{
  "id": "ord_916",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": "250000",
  "estimatedDeliveryAt": "2026-11-21T10:00:00Z",
  "delivery": {
    "method": "HOME",
    "window": "MORNING"
  }
}
~~~

### 3.1. Preserve Invariants of Existing Fields

When extending a response:

- Do not change `id` from string to number, or `totalAmount` from decimal string to float simply because new clients support it.
- Do not silently shift units or timezones; `estimatedDeliveryAt` should specify an RFC 3339 timestamp and may be undetermined.
- Do not make `status` carry a different meaning than before. Starting a refund while still returning `PAID` and altering `totalAmount`'s meaning can break client logic even with a valid schema.
- Do not add sensitive fields (`internalRiskScore`, someone else's address, tokens) assuming "old clients will ignore them."

### 3.2. Distinguish **Absent**, **Null**, and **Value**

The following JSON payloads are not necessarily equivalent:

~~~json
{"id":"ord_916","status":"PAID"}
~~~

~~~json
{"id":"ord_916","status":"PAID","estimatedDeliveryAt":null}
~~~

~~~json
{"id":"ord_916","status":"PAID","estimatedDeliveryAt":"2026-11-21T10:00:00Z"}
~~~

Define clearly:

| Property state | Suggested meaning |
|---|---|
| Property absent | Old server does not support it or feature is omitted in that representation |
| `null` | Server supports the field, but **no determined value exists yet** |
| Timestamp present | Expected delivery at a specific time |

If you choose to treat absent and null as equivalent, document that explicitly in the contract.

### 3.3. New Fields and Cache / ETag

If a representation returns additional fields, the body of the same resource has changed. With a strong `ETag`, you must recalculate the validator so it reflects **the selected representation**; do not keep the old validator when the representation bytes changed. Clients calling GET with `If-None-Match` may need to receive `200` and the new ETag; clients sending `If-Match` to update must also adhere to the proper precondition.

Do not use a new field inside an ETag in a way that breaks edits if the API has not designed consistent validators across representation variants; distinguish **representation changes** from **business state versions**, and publish conditional request policies.

## 4. Adding Enums: Higher Risk Than Adding Properties

Initially `status` only had:

~~~text
PENDING_PAYMENT | PAID | SHIPPED | DELIVERED | CANCELLED
~~~

The backend adds `AWAITING_VERIFICATION` for fraud review. Old clients may not recognize this as a temporary state, and **must not allow cancelling/changing address/paying** just because the status is not in the old list.

### 4.1. Closed vs. Open Enums Carry Different Expectations

- **Closed enum:** documentation states only the listed values exist, allowing clients to handle them exhaustively with a `switch` lacking an unknown branch. Adding a value is a breaking change under this model.
- **Open/extensible enum:** documentation lists **currently known** values while stating new values may appear. Clients must provide a safe unknown branch. Even so, the API still validates valid producer-side values.

You cannot promise a "closed enum," arbitrarily add values to the response, and call it a fully compatible change.

### 4.2. Policy for Handling Unknown States

~~~mermaid
flowchart TD
    A["Receive GET /orders/{id}"] --> B{"Core JSON structure parses?"}
    B -- "Wrong type / missing essential data" --> X["Report contract error; do not execute action"]
    B -- "Valid" --> C{"Known status?"}
    C -- "Yes" --> D["Apply logic for known status"]
    C -- "No" --> E["UNKNOWN: show neutral message"]
    E --> F["Disable dangerous actions; offer refresh/client update"]
    D --> G["Check permissions and current affordances"]
    F --> G
~~~

**Do not** write:

~~~java
// Anti-pattern: assuming every value other than CANCELLED can be paid.
boolean canPay = status != OrderStatus.CANCELLED;
~~~

Instead:

~~~java
// Explicitly allow only known, eligible cases.
boolean canPay = status == OrderStatus.PENDING_PAYMENT
    && hasPayPermission
    && serverOffersPaymentAction;
~~~

The client remains a UX layer; **the server must re-verify permissions and state** at the moment payment is POSTed. When encountering `UNKNOWN`, default to **not issuing side-effecting commands** and display a neutral message such as "Status is being processed; please update the app or try again later."

### 4.3. Why an "UNKNOWN" Fallback Does Not Solve Everything

For enums governing permissions, refunds, or sensitive actions, clients can **display safe information while blocking actions**. If valid handling is impossible, use a separate capability/version contract. A new value is an **unknown enum string**; a missing, null, or wrongly typed field is a **structural error** and must never be silently treated as a future enum value.

## 5. Java 17 + Jackson: Bounded Tolerant Reader

### 5.1. Anti-Pattern: DTO Strictly Closing the Entire Response

~~~java
public record OrderResponse(
    String id,
    OrderStatus status,
    String currency,
    String totalAmount
) {}

public enum OrderStatus {
    PENDING_PAYMENT, PAID, SHIPPED, DELIVERED, CANCELLED
}
~~~

With an `ObjectMapper` configured with `FAIL_ON_UNKNOWN_PROPERTIES=true`, JSON containing `estimatedDeliveryAt` is rejected. Even when ignoring new properties, the mapper still throws if the enum receives `AWAITING_VERIFICATION`.

### 5.2. Client DTO Accepting Only Known Fields

~~~java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderView(
    String id,
    OrderStatus status,
    String currency,
    String totalAmount
) {
    public OrderView {
        if (id == null || id.isBlank()
                || status == null
                || currency == null || currency.isBlank()
                || totalAmount == null) {
            throw new IllegalArgumentException(
                "Missing essential response fields");
        }
    }
}

enum OrderStatus {
    PENDING_PAYMENT,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED,
    @JsonEnumDefaultValue UNKNOWN
}

final class OrderJson {
    private static final JsonMapper MAPPER = JsonMapper.builder()
        .enable(
            DeserializationFeature
                .READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
        .build();

    static OrderView parse(String json) throws Exception {
        return MAPPER.readValue(json, OrderView.class);
    }
}
~~~

Two independent decisions:

1. `@JsonIgnoreProperties(ignoreUnknown = true)` allows **new response properties** to be ignored at the `OrderView` level.
2. `@JsonEnumDefaultValue UNKNOWN` together with `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` maps **new enum strings** to a handleable fallback value.

One **does not replace** the other. Do not enable `READ_UNKNOWN_ENUM_VALUES_AS_NULL` as a lazy workaround: silently turning unknown states into null invites NullPointerExceptions or wrong business branches. If the response contains **nested DTOs**, they also need appropriate unknown-field policies; an annotation on the outer class does not automatically make nested objects tolerant.

**Limitations:** this snippet illustrates deserialization and does not yet validate detailed decimal syntax, currency, or schema. Production apps must enforce JSON size/depth limits, types of known fields, date/time formats, and access controls. A parser should only ignore unknown properties **within an explicitly extensible contract**, never ignore structural errors on essential fields.

### 5.3. Allow Enum-Driven Actions Only When Known

~~~java
public final class OrderActions {
    public static boolean showPayButton(
            OrderView order, boolean authorized,
            boolean hasPaymentAffordance) {
        return authorized
            && hasPaymentAffordance
            && order.status() == OrderStatus.PENDING_PAYMENT;
    }

    public static String statusText(OrderStatus status) {
        return switch (status) {
            case PENDING_PAYMENT -> "Awaiting payment";
            case PAID -> "Paid";
            case SHIPPED -> "Shipped";
            case DELIVERED -> "Delivered";
            case CANCELLED -> "Cancelled";
            case UNKNOWN -> "New status, not yet fully supported";
        };
    }
}
~~~

Never write `case UNKNOWN -> executeDefaultAction()`. In particular, clients must avoid inferring "not CANCELLED means payable." The server remains the final authority on permissions and state; even if a new client sends an invalid action, it must still be rejected with an appropriate HTTP code such as `409 Conflict` or `403 Forbidden`.

## 6. Spring API: Extensible Responses, Controlled Requests

A flexible client when **reading output** does not mean the backend should ignore arbitrary fields in **input**. Suppose an order creation endpoint accepts:

~~~json
{
  "shippingAddressId": "addr_11",
  "note": "Deliver after 6 PM"
}
~~~

A client mistypes `shippingAdressId` or appends `isPaid: true`. If the server silently ignores both, the client may think everything saved properly; if bound directly to a JPA entity, `isPaid` creates a **mass assignment** vulnerability.

### 6.1. Separate Request DTOs from Entities and Responses

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
    @NotBlank String shippingAddressId,
    @Size(max = 500) String note
) {}

// Response DTO: optional fields can be added independently.
public record OrderResponse(
    String id,
    String status,
    String currency,
    String totalAmount,
    java.time.Instant estimatedDeliveryAt
) {}
~~~

The server **does not** accept `status`, `totalAmount`, `tenantId`, or `isPaid` from the request DTO. Prices, tenant, and status must be computed by the service from trusted data and identity. The response DTO may include additional properties, provided policies ensure internal details are not accidentally leaked.

### 6.2. Rejecting Unknown Input Fields

With Spring Boot using Jackson, you can configure:

~~~yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

Then JSON requests containing keys outside `CreateOrderRequest` are rejected unless overridden by annotations or custom configuration. `@Valid` is still required to validate constraints on **known fields**; Jackson does not automatically replace Bean Validation.

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<OrderResponse> create(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @RequestBody CreateOrderRequest request) {
        // Service must authenticate/authorize, verify address belongs to
        // principal/tenant, and compute pricing server-side.
        OrderResponse created =
            service.createAuthorized(jwt.getSubject(), request);
        return ResponseEntity
            .created(java.net.URI.create(
                "/v1/orders/" + created.id()))
            .body(created);
    }
}

interface OrderService {
    OrderResponse createAuthorized(
        String authenticatedSubject, CreateOrderRequest request);
}
~~~

**Attention:** this is a skeleton; it requires Spring Security/JWT validation, repositories, and real error handling. Tenant must never be trusted from the request body. Adding a field to a response does not entitle clients to write that field back. If a Spring application acts as both an HTTP server and an HTTP consumer, **do not blindly apply the same strict `ObjectMapper` to both data directions**: configure a dedicated tolerant mapper/decoder for client responses, while keeping request endpoints on a strict allowlist.

Return `400 Bad Request` with `application/problem+json` for unrecognized keys or syntax errors; `422 Unprocessable Content` may be used for business constraints per contract. Do not echo sensitive request content in Problem Details.

## 7. HTTP Contract: New Data Must Not Alter Result Semantics

Example where the server extends the response while preserving GET semantics:

~~~http
GET /v1/orders/ord_916 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "ord_916-representation-v12"
Cache-Control: private, no-store

{
  "id": "ord_916",
  "status": "AWAITING_VERIFICATION",
  "currency": "VND",
  "totalAmount": "250000",
  "estimatedDeliveryAt": null
}
~~~

`200 OK` means the GET succeeded, **not** that the business state is supported by old clients. Do not turn an unknown enum into a server `500` or return `404` to mask version mismatch when read authorization is valid. If the client does not understand the workflow, it can display safely or prompt for an app update.

When users edit an order based on stale data, adding fields and changing representations can affect ETags. With `If-Match`, a failed precondition returns `412 Precondition Failed` rather than silently skipping version checks. However, **new preconditions must not arbitrarily change the semantics of an old command**; if processing requirements have changed in business terms, evolve the contract properly.

### 7.1. When Old Clients Cannot Be Served Safely

Never "translate" `AWAITING_VERIFICATION` into `PAID` to fool an old parser. You may lock dangerous actions, require an upgrade, or negotiate a different capability/media type. **A new version is not needed for every optional field**; split contracts only when safe semantics cannot be preserved.

## 8. OpenAPI 3.1: Describing Extensible Responses and Strict Requests

A common source of bugs is using **the same closed schema** for both server output JSON and client input JSON. To evolve safely, separate contracts by **data direction** and **enum openness**.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.1.0
paths:
  /v1/orders/{id}:
    get:
      summary: Read order details
      security: [{bearerAuth: []}]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Response may add properties in the future
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '401': {description: Unauthenticated}
        '404': {description: Not found or not disclosed}
  /v1/orders:
    post:
      summary: Create order; only documented input fields accepted
      security: [{bearerAuth: []}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '400': {description: Invalid JSON or input field}
        '403': {description: Forbidden to create}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    OrderResponse:
      type: object
      required: [id, status, currency, totalAmount]
      # Explicitly declare intent for extensible responses:
      additionalProperties: true
      properties:
        id: {type: string}
        status:
          type: string
          description: |
            Currently known values are listed below.
            The server may add values; clients must handle
            unknown values by withholding dangerous actions.
          examples: [PENDING_PAYMENT, PAID, SHIPPED, DELIVERED, CANCELLED]
          x-extensible-enum:
            - PENDING_PAYMENT
            - PAID
            - SHIPPED
            - DELIVERED
            - CANCELLED
        currency: {type: string, example: VND}
        totalAmount: {type: string, example: '250000'}
        estimatedDeliveryAt:
          type: [string, 'null']
          format: date-time
          description: Estimated delivery time; may be absent or null
    CreateOrderRequest:
      type: object
      required: [shippingAddressId]
      additionalProperties: false
      properties:
        shippingAddressId: {type: string}
        note: {type: string, maxLength: 500}
~~~

**Key points to understand:**

- `additionalProperties: true` on the response explicitly states the intent to **allow extra fields**. Omitting this keyword also does not forbid extras in JSON Schema; `false` is what closes a schema.
- `additionalProperties: false` on the request aims to block out-of-contract fields; **the server must enforce matching validation/deserialization**. OpenAPI alone does not prevent mass assignment.
- `x-extensible-enum` is a **vendor extension**, not a standard property every OpenAPI generator must understand. Unsupported tools may ignore it. Use `type: string` + clear documentation to avoid unintentionally generating closed client enums.
- Replacing `status` with standard JSON Schema `enum: [...]` means the schema treats **only the listed values as valid**. You cannot promise an open enum while forcing every client to validate against a closed list.
- `examples` illustrates known values without restricting valid ones. The provider must still enforce domain checks so garbage strings are never emitted.

When a use case genuinely admits only a fixed set of values—for example `deliveryMethod` in a **request** restricted to `HOME` or `PICKUP`—use a closed `enum` and reject inputs outside that set. **Opening a response enum** does not mean opening every enum in the API.

## 9. Safe Rollout Across Multiple Client Versions

### Pragmatic Plan

1. **Inventory consumers:** mobile, web, SDKs/partners, and their actual behavior on unknown fields/enums.
2. **Publish the contract:** optional/absent/null rules, closed vs. open enums, and fail-closed actions.
3. **Prepare clients:** tolerant parsers, safe fallbacks, future-response mocks, per-version telemetry.
4. **Roll out new fields:** evaluate PII, cache/ETag, generated SDKs, and run consumer tests.
5. **Enable new enums behind canary/feature flags:** track deserialization errors and UNKNOWN rates; withhold from clients that cannot handle them safely.
6. **If breaking:** use an appropriate capability/version, support windows for old clients, and a rollback plan.

Mobile apps may go un-updated for months; **never disguise a new enum as an inaccurate old state** just to pass an old parser.

## 10. Security: Flexible Reading Must Not Loosen Authorization

Three practical risks:

- **Mass assignment:** a client GETs and then POSTs/PUTs back the full response. A new field like `approvalLevel` could be written back if the backend binds directly to entities. Mitigation: request DTO allowlists, business validation, and server-side policies.
- **Unknown state governing permissions:** code checks `status != CANCELLED` and allows payment or deletion. When `AWAITING_VERIFICATION` is added, the logic breaks. Mitigation: allow actions only on **explicitly known states**, and always authenticate/authorize on the backend.
- **Data leakage via new fields:** even if old clients ignore `internalFraudScore`, the JSON was still transmitted to the user and may appear in proxies, logs, or caches. Mitigation: response projection per principal/tenant, data classification, and field-level authorization tests.

**Do not** treat tolerant reading as "skip validation completely": if `id` is missing, `totalAmount` changes type, `status` is not a string, or the HTTP body exceeds limits, the client must raise an appropriate structural error. The server never relies on the UI to protect state-changing operations.

## 11. Compatibility Testing on Both Sides of the Contract

| Test case | Expectation |
|---|---|
| Old client reads JSON with `estimatedDeliveryAt` | Parses successfully, old fields unchanged |
| `status=AWAITING_VERIFICATION` | Parses as `UNKNOWN` or shows controlled unsupported notice without crashing |
| `status=UNKNOWN` | Dangerous pay/cancel buttons hidden |
| `status` absent or null | Reports invalid response; does not treat as a valid new state |
| Request with misspelled `shippingAdressId` | `400`; does not silently create an order |
| Request attempts to set `isPaid`/`tenantId` | Rejected or proven free of mass assignment |
| Consumer reads old server response lacking new field | Feature displays fallback, no NPE |
| Same URI, changed representation | ETag/conditional GET works properly; no stale wrong body |
| Mixed deployment of S1/S2 and C1/C2 | Critical user journeys pass across the compatibility matrix |

### 11.1. JUnit Verification of a Tolerant Client

~~~java
import com.fasterxml.jackson.databind.JsonMappingException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderJsonTest {
    @Test
    void ignoresExtraResponseFieldButRetainsKnownData()
            throws Exception {
        String json = """
            {"id":"ord_916","status":"PAID","currency":"VND",
             "totalAmount":"250000",
             "estimatedDeliveryAt":"2026-11-21T10:00:00Z"}
            """;
        OrderView order = OrderJson.parse(json);
        assertEquals("ord_916", order.id());
        assertEquals(OrderStatus.PAID, order.status());
    }

    @Test
    void unknownStatusDisablesDangerousAction() throws Exception {
        String json = """
            {"id":"ord_916","status":"AWAITING_VERIFICATION",
             "currency":"VND","totalAmount":"250000"}
            """;
        OrderView order = OrderJson.parse(json);
        assertEquals(OrderStatus.UNKNOWN, order.status());
        assertFalse(OrderActions.showPayButton(order, true, true));
    }

    @Test
    void missingEssentialStatusMustNotLookLikeUnknown()
            throws Exception {
        String json = """
            {"id":"ord_916","currency":"VND","totalAmount":"250000"}
            """;
        assertThrows(JsonMappingException.class,
            () -> OrderJson.parse(json));
    }
}
~~~

These are illustrative unit tests based on the classes in section 5; match your project's Jackson/JUnit versions and build configuration. On the server side, use MockMvc to send a `POST` with an unknown field, assert `400`, and verify the database **did not create an order**. Consumer-driven contract tests should run against supported SDK/app versions; testing OpenAPI schemas solely on the producer side does not prove real clients work.

### 11.2. Deployment Observability

Monitor `response_deserialization_errors`, rate of clients reporting unknown statuses, rate of withheld actions due to unsupported states, order creation failures caused by unknown input, and client version distribution. Tag metrics by **status/version group**—do not log raw payloads containing PII or put high-cardinality order/user IDs into metrics.

## 12. Exercise: Adding a Review State to the Orders API

**Prompt:** An API currently returns `status=PAID` and four fixed fields. The backend team wants to add an optional `riskReviewAt` field and a new status `AWAITING_VERIFICATION`. There is a new web client, an old mobile client using strict Java/Jackson, and a partner using an OpenAPI generator producing closed enums. Certain statuses allow payment/cancellation, whereas the review status **must prohibit both actions**.

Tasks:

1. Classify each change by compatibility direction: new response field, new response enum, hypothetical new required request field.
2. Write old/new JSON distinguishing `riskReviewAt` as absent, null, and timestamped.
3. Update the mobile DTO/parser to ignore the new field while keeping constraints on old fields and handling unknown statuses fail-closed.
4. Author OpenAPI describing an extensible response; explain how standard `enum` differs from `x-extensible-enum`.
5. Create a Spring request DTO that rejects `riskReviewAt` and `isPaid` from clients; test unknown inputs.
6. Plan a C1/C2 and S1/S2 rollout, plus a solution if the partner cannot update its closed enum.
7. Design at least eight tests covering parsers, schemas, actions, authorization, rollback, and ETag.

**Suggested answers:** adding `riskReviewAt` is usually compatible if it is optional output-only and leaks no sensitive data. `AWAITING_VERIFICATION` can break closed-enum clients; full compatibility cannot be claimed without verification. Clients falling back to `UNKNOWN` should render safe info and block actions; the server still verifies real state. If a partner cannot understand the new value and needs business decisions, split capability/contract or plan an upgrade—**do not disguise** the state as `PAID`.

## 13. Key Takeaways

Adding a JSON property is generally easier than altering or extending **behavior-driving enums**, yet both can become breaking changes for strictly decoding clients. Sustainable design requires **flexible response readers within published bounds**, **strict request allowlists**, safe enum fallbacks, OpenAPI contracts matching actual expectations, and testing against real clients.

Compatibility is not just successful JSON parsing: a client must continue to **understand meaning accurately and avoid dangerous actions** when new data arrives. Whenever that guarantee cannot be upheld, change the contract/version or use capability negotiation rather than silently emitting data old clients cannot safely process.
