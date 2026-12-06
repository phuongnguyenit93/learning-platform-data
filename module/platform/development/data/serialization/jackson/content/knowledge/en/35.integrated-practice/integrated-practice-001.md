# Designing JSON Contracts for Customers, Orders, and Payments

An e-commerce API typically exchanges data across multiple steps: creating or updating a customer, placing an order, calculating prices, initiating a payment, and tracking the result. Each step has its own data, permissions, and lifecycle. If endpoints share a single Java entity or a generic DTO, the contract easily leaks internal fields, clients may send data they are not allowed to determine, and a change in one flow can break another flow.

Good JSON contract design must clearly answer:

- Which fields are clients allowed to send?
- Which fields does the server compute or manage itself?
- How are IDs, currencies, dates/times, and statuses represented?
- What do missing, null, and empty values mean?
- How can request retries avoid creating duplicate orders or payments?
- How does the API report errors so clients can fix requests?
- When adding new fields or statuses, can older client versions continue operating safely?

This practice builds an end-to-end contract for Customer, Order, OrderItem, and Payment, using Jackson to map JSON in Spring. The focus is the boundary between client-supplied data and server-determined data.

## 1. Start from the Business Domain and API Resources

Do not start by serializing an entire database entity. Start from the actions that clients are allowed to perform.

A simple flow:

~~~mermaid
flowchart TD
    A[Client creates or selects Customer] --> B[POST /orders]
    B --> C[Server verifies Customer and Product]
    C --> D[Server calculates price, tax, and fees]
    D --> E[Order created in PENDING_PAYMENT status]
    E --> F[POST /orders/id/payments]
    F --> G[Server creates Payment with provider]
    G --> H{Payment result}
    H -->|Approved| I[Payment AUTHORIZED or SUCCEEDED]
    H -->|Requires action| J[REQUIRES_ACTION]
    H -->|Failed| K[FAILED]
    I --> L[Order transitions to PAID]
    J --> M[Client completes verification step]
~~~

Resources have distinct responsibilities:

| Resource | Responsibility | Example Data |
|---|---|---|
| Customer | Identity and contact information | ID, name, email, address |
| Order | Purchase request and processing status | ID, customer ID, items, totals, status |
| OrderItem | A product and quantity in an order | Product ID, quantity, unit price snapshot |
| Payment | A payment attempt or method attempt | ID, order ID, amount, currency, status, provider reference |

Order describes the purchase; Payment describes the money transaction. An order can have multiple payment attempts if the first fails or another method is needed. Do not merge all payment states into one ambiguous field on order.

## 2. Separate Request DTOs, Response DTOs, and Entities

Entities often contain fields for persistence and internal logic:

~~~java
public class CustomerEntity {
    private UUID id;
    private String name;
    private String email;
    private boolean active;
    private String internalRiskLevel;
    private Instant createdAt;
    private Instant updatedAt;
    // Relationships, getters, and setters.
}
~~~

Do not receive `CustomerEntity` directly from JSON or serialize it as-is. Doing so lets clients try sending `active`, `internalRiskLevel`, or fields the API does not expose. Lazy relationships can also cause responses to pull in large object graphs or circular references.

Create DTOs by use case:

- CreateCustomerRequest: fields the client is allowed to provide upon registration.
- UpdateCustomerRequest or CustomerPatchRequest: fields allowed to be modified.
- CustomerResponse: fields allowed to be publicly exposed.
- CreateOrderRequest: products, quantities, and shipping address.
- OrderResponse: server-confirmed order data.
- CreatePaymentRequest: provider-issued payment token/method.
- PaymentResponse: safe status and reference codes.

Separate DTOs keep the contract stable when entities change and prevent mass assignment. A known field on an entity can still be a field the client is not authorized to change; `FAIL_ON_UNKNOWN_PROPERTIES` does not solve that case.

## 3. Common Conventions for JSON Contracts

Before defining each resource, choose shared conventions.

### 3.1. Field Names

This example uses snake_case on the wire and camelCase in Java:

~~~json
{
  "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
  "created_at": "2026-11-12T08:30:00Z"
}
~~~

A naming strategy can be configured for the Spring mapper:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
~~~

With that, `customerId` maps to `customer_id`. If a field has a special name or must keep its wire name across multiple refactors, use `@JsonProperty` on that property.

Do not change the global naming strategy across deployments without evaluating the impact on all endpoints using that mapper.

### 3.2. IDs

Use stable IDs that do not depend on a record's position in the database. UUIDs are usually represented as JSON strings:

~~~json
{
  "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90"
}
~~~

Do not use array indexes or display sequence numbers as resource IDs. An ID in a request also does not prove the client has permission to access that resource; the server must still verify ownership and authorization.

### 3.3. Dates and Times

Use Java types according to their semantics:
- LocalDate for calendar dates, such as birth date or expected delivery date.
- Instant for absolute points in time such as `created_at` or `paid_at`.
- OffsetDateTime when the client-sent offset has meaning in the contract.
- LocalDateTime only when the timezone is specified elsewhere.

Example point in time:

~~~json
{
  "created_at": "2026-11-12T01:30:00Z"
}
~~~

Use ISO-8601 and UTC for system timestamps. Do not use a date-time string without an offset for an event that must be pinpointed accurately on a timeline.

### 3.4. Currencies and Monetary Amounts

Do not use `double` or `float` for monetary calculations. Use `BigDecimal` in Java or an integer representation in the currency's smallest unit.

Example contract using `amount_minor`:

~~~json
{
  "amount_minor": 2599,
  "currency": "USD"
}
~~~

`amount_minor` is an integer according to the currency's exponent: USD typically has two decimal digits, whereas VND has no decimal subunit under common currency conventions. Therefore, never assume every currency divides by 100. Exponent rules must be defined per ISO 4217 or the currency catalog used by the system.

For VND:

~~~json
{
  "amount_minor": 250000,
  "currency": "VND"
}
~~~

For values that may exceed JavaScript's safe integer limit, or require magnitudes larger than `long`, consider representing the amount as a decimal string with published scale and rounding rules. Do not change representations across endpoints without versioning the contract.

## 4. Designing Customer

Customer holds identity and contact information. The public contract should only include fields needed for the use case.

### 4.1. Creating a Customer

Request:

~~~json
{
  "name": "Nguyen An",
  "email": "an@example.com",
  "phone": "+84901234567",
  "birth_date": "1998-04-12"
}
~~~

Java DTO:

~~~java
public record CreateCustomerRequest(
        @NotBlank
        @Size(max = 120)
        String name,

        @NotBlank
        @Email
        @Size(max = 254)
        String email,

        @Size(max = 30)
        String phone,

        LocalDate birthDate
) {
}
~~~

Points to note:
- `name` and `email` are inputs requiring validation.
- `birthDate` is `LocalDate`, not a timestamp.
- `id`, `active`, `createdAt`, and internal control fields do not appear in the registration request.
- A valid email format does not mean the email is verified or unique; the service/database handles those rules.

Response:

~~~json
{
  "id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
  "name": "Nguyen An",
  "email": "an@example.com",
  "phone": "+84901234567",
  "birth_date": "1998-04-12",
  "created_at": "2026-11-12T08:30:00Z"
}
~~~

Java response DTO:

~~~java
public record CustomerResponse(
        UUID id,
        String name,
        String email,
        String phone,
        LocalDate birthDate,
        Instant createdAt
) {
}
~~~

The server generates the ID and timestamp. Clients cannot choose `createdAt` or the `active` status via the registration request.

### 4.2. Updating a Customer

If only full updates of a group of fields are supported, use PUT and clearly document which fields are required. If partial updates are supported, use PATCH with clear semantics.

Example PATCH:

~~~json
{
  "phone": null
}
~~~

You can adopt the convention:
- Field absent: keep unchanged.
- Field present with null: clear the value if the field allows clearing.
- Field with a value: replace with the new value.

Do not leave clients to guess these semantics. For required fields like `email`, `null` may be rejected; for an optional `phone`, `null` may mean clear.

## 5. Designing Shipping Addresses

An address should be a structured object so the server can validate it and use it for shipping fee calculation.

~~~json
{
  "recipient_name": "Nguyen An",
  "phone": "+84901234567",
  "address_line_1": "12 Nguyen Hue",
  "address_line_2": "Floor 3",
  "ward": "Ben Nghe",
  "district": "District 1",
  "city": "Ho Chi Minh City",
  "postal_code": "700000",
  "country_code": "VN"
}
~~~

DTO:

~~~java
public record ShippingAddressRequest(
        @NotBlank String recipientName,
        @NotBlank String phone,
        @NotBlank String addressLine1,
        String addressLine2,
        String ward,
        String district,
        @NotBlank String city,
        String postalCode,
        @NotBlank
        @Pattern(regexp = "^[A-Z]{2}$")
        String countryCode
) {
}
~~~

`countryCode` uses a two-letter country code per the chosen convention, such as `VN`. The regex only checks the shape; the service should verify whether the code is in the supported catalog.

The address must be snapshotted onto the order at the time of placement. If only a reference to the Customer's current address is stored, a customer editing their address later could alter information on a past order.

## 6. Designing Order and OrderItem

An order request should describe purchase intent. The server is responsible for determining prices, discounts, taxes, shipping fees, and totals.

### 6.1. Create Order Request

~~~json
{
  "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
  "items": [
    {
      "product_id": "d9c6e5c2-6e4c-4e4e-a2aa-9d2c8e58c1c3",
      "quantity": 2
    },
    {
      "product_id": "5bc87e3b-b6f1-4e0f-b8e9-8a4f3dbb2f10",
      "quantity": 1
    }
  ],
  "shipping_address": {
    "recipient_name": "Nguyen An",
    "phone": "+84901234567",
    "address_line_1": "12 Nguyen Hue",
    "city": "Ho Chi Minh City",
    "postal_code": "700000",
    "country_code": "VN"
  },
  "customer_note": "Please call before delivery"
}
~~~

DTO:

~~~java
public record CreateOrderRequest(
        @NotNull
        UUID customerId,

        @NotEmpty
        List<@NotNull @Valid OrderItemRequest> items,

        @NotNull
        @Valid
        ShippingAddressRequest shippingAddress,

        @Size(max = 500)
        String customerNote
) {
}

public record OrderItemRequest(
        @NotNull UUID productId,
        @NotNull @Positive Integer quantity
) {
}
~~~

Do not accept `unit_price`, `discount_amount`, `tax_amount`, or `total_amount` as authoritative data from the client. The client may display a reference price, but the server must fetch prices from the catalog/pricing service and recalculate before creating the order.

If the business allows clients to send a coupon code, that is an input for the server to verify eligibility; do not accept a client-calculated discount amount.

### 6.2. Server-Side Calculation and Price Snapshotting

Suppose the catalog returns:

| Product | Unit Price | Quantity | Line Total |
|---|---:|---:|---:|
| Keyboard | 1.200.000 VND | 2 | 2.400.000 VND |
| Mouse | 350.000 VND | 1 | 350.000 VND |

The server creates a snapshot:

~~~json
{
  "items": [
    {
      "product_id": "d9c6e5c2-6e4c-4e4e-a2aa-9d2c8e58c1c3",
      "product_name": "Keyboard",
      "quantity": 2,
      "unit_amount_minor": 1200000,
      "line_total_minor": 2400000,
      "currency": "VND"
    },
    {
      "product_id": "5bc87e3b-b6f1-4e0f-b8e9-8a4f3dbb2f10",
      "product_name": "Mouse",
      "quantity": 1,
      "unit_amount_minor": 350000,
      "line_total_minor": 350000,
      "currency": "VND"
    }
  ],
  "subtotal_minor": 2750000,
  "shipping_amount_minor": 30000,
  "discount_amount_minor": 0,
  "tax_amount_minor": 0,
  "total_amount_minor": 2780000,
  "currency": "VND"
}
~~~

The snapshot preserves the name and price at the time of purchase, even if the catalog changes later. Rounding, taxes, discounts, and currency exponents must be standardized. All monetary arithmetic should use exact decimal/integer types, never floating-point.

### 6.3. Create Order Response

~~~json
{
  "id": "a68c8a77-69a9-4e8e-95aa-5e1e8a2b4a81",
  "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
  "status": "pending_payment",
  "items": [
    {
      "product_id": "d9c6e5c2-6e4c-4e4e-a2aa-9d2c8e58c1c3",
      "product_name": "Keyboard",
      "quantity": 2,
      "unit_amount_minor": 1200000,
      "line_total_minor": 2400000,
      "currency": "VND"
    }
  ],
  "subtotal_minor": 2400000,
  "shipping_amount_minor": 30000,
  "discount_amount_minor": 0,
  "tax_amount_minor": 0,
  "total_amount_minor": 2430000,
  "currency": "VND",
  "created_at": "2026-11-12T08:35:00Z"
}
~~~

The response represents the server-confirmed state. Do not echo the raw request back and assume all submitted fields were accepted.

## 7. Defining Stable Status Enums

Statuses are part of the contract. Use explicit wire value names and do not use ordinals.

~~~java
public enum OrderStatus {
    @JsonProperty("pending_payment")
    PENDING_PAYMENT,

    @JsonProperty("paid")
    PAID,

    @JsonProperty("processing")
    PROCESSING,

    @JsonProperty("shipped")
    SHIPPED,

    @JsonProperty("completed")
    COMPLETED,

    @JsonProperty("cancelled")
    CANCELLED
}
~~~

A separate status enum for payment:

~~~java
public enum PaymentStatus {
    @JsonProperty("pending")
    PENDING,

    @JsonProperty("requires_action")
    REQUIRES_ACTION,

    @JsonProperty("authorized")
    AUTHORIZED,

    @JsonProperty("succeeded")
    SUCCEEDED,

    @JsonProperty("failed")
    FAILED,

    @JsonProperty("cancelled")
    CANCELLED,

    @JsonProperty("refunded")
    REFUNDED
}
~~~

Do not share the same enum for Order and Payment just because both have a `status` property. The two state machines can evolve differently. For example, a `SUCCEEDED` payment may transition an order to `PAID`, but a `REFUNDED` payment does not necessarily transition an order to `CANCELLED`.

### 7.1. Server-Controlled Statuses

Clients should not send `status: "paid"` in an order creation or profile update request. Statuses are changed by valid commands and server logic.

Some transitions require conditions:
- `PENDING_PAYMENT` to `PAID` when payment is confirmed.
- `PAID` to `PROCESSING` when fulfillment begins.
- `PROCESSING` to `SHIPPED` when shipping information is available.
- `SHIPPED` to `COMPLETED` upon completion.
- `CANCELLED` is only accepted if the order is in a cancellable state and refund policies are handled.

Do not just check whether the enum has a valid value; the service must verify whether the transition is valid from the current state.

### 7.2. Unknown Enums in Responses/Events

When new statuses are added, older consumers may encounter unknown values. For command inputs, it is usually best to be strict to avoid clients requesting unsupported statuses. For event consumers requiring forward compatibility, you can use `UNKNOWN` or store the raw event under an explicit policy.

Never map an unknown status to `PAID`, `SUCCEEDED`, or any financially significant state. An unknown status must be handled safely, monitored, and must not trigger sensitive actions.

## 8. Designing Payment: Accept Only Tokenized Method Information

Payment is a sensitive boundary. Do not design an API where clients send raw card data to be stored in entities or logs.

A payment request can use a token/payment method reference issued by the payment provider:

~~~json
{
  "payment_method_token": "pm_tok_example_8c12",
  "return_url": "https://shop.example.com/payment/return"
}
~~~

DTO:

~~~java
public record CreatePaymentRequest(
        @NotBlank
        String paymentMethodToken,

        @NotBlank
        @Size(max = 2048)
        String returnUrl
) {
}
~~~

The token is still sensitive data: do not write it to logs, put it in URLs or analytics, and only pass it to authorized components. Do not accept or store CVV/CVC. Prefer hosted checkout or provider tokenization so card details are handled within the appropriate scope.

The request has no `amount` or `currency`. The server retrieves the finalized total from the order and verifies that the order can be paid. If a client sends an `amount` separately, never use it as the source of truth.

### 8.1. Creating a Payment for an Order

Example endpoint:

~~~http
POST /api/v1/orders/{orderId}/payments
Content-Type: application/json
Idempotency-Key: 3d7b2c8e-2b7f-4a5d-91d4-9f2d8b7a1c20
~~~

Body:

~~~json
{
  "payment_method_token": "pm_tok_example_8c12",
  "return_url": "https://shop.example.com/payment/return"
}
~~~

The server must:
1. Authenticate the caller and verify permission to access the order.
2. Verify the order belongs to the appropriate customer.
3. Check that the order status allows payment.
4. Determine amount/currency from the order snapshot.
5. Process the idempotency key.
6. Call the provider with the server-determined amount/currency.
7. Save the provider reference and payment status.
8. Return a response containing no provider secrets.

### 8.2. Payment Response

~~~json
{
  "id": "2e9eab90-82b8-4c3a-aed8-bccfb8d5c6f4",
  "order_id": "a68c8a77-69a9-4e8e-95aa-5e1e8a2b4a81",
  "status": "requires_action",
  "amount_minor": 2430000,
  "currency": "VND",
  "provider_reference": "pay_ref_91a2",
  "next_action": {
    "type": "redirect",
    "url": "https://payments.example-provider.com/continue/abc"
  },
  "created_at": "2026-11-12T08:40:00Z"
}
~~~

`next_action` only appears when the client needs to complete a step, such as a redirect or additional verification. The URL must be generated/controlled by a trusted provider; do not let clients supply arbitrary callback URLs for the server to redirect to.

Do not return:
- Full PAN.
- CVV/CVC.
- Secret keys.
- Internal provider access tokens.
- Raw provider responses containing sensitive data.

### 8.3. An Order Can Have Multiple Payment Attempts

Do not assume an Order always has exactly one Payment. If the first payment fails, the customer may retry with a different method. You should have:
- Order: total amount to collect and fulfillment status.
- Payment: each attempt, provider reference, amount, currency, and status.
- A rule ensuring two successful payments do not unintentionally collect for the same order.

If the provider supports authorization/capture, distinguish `AUTHORIZED` from `SUCCEEDED`/`CAPTURED`. Do not mark an order as paid just because the provider authorized without capturing, unless the business logic defines it that way.

## 9. Idempotency So Retries Do Not Create Duplicate Transactions

A client may fail to receive a response due to a timeout even though the server created the payment. If the client resends the request, the server must recognize this as the same intent.

Use an `Idempotency-Key` header with a unique value per logical operation. The server stores:
- Key.
- Customer/merchant/endpoint scope.
- Hash or fingerprint of the canonicalized request.
- Processing status.
- Created result/response.
- Key retention period per contract.

Common rules:
- Same key and same payload: return the previous result or in-progress status.
- Same key with different payload: reject as a conflict.
- New key: create a new operation if the order is still eligible.

Do not use the idempotency key as authorization. The caller must still authenticate and have permission to access the order.

Example response when a request is currently being processed:

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/payments/2e9eab90-82b8-4c3a-aed8-bccfb8d5c6f4
~~~

Idempotency must be enforced on the server/database, not just kept in a single instance's memory, because the application can run across multiple nodes or restart.

## 10. Payment Webhooks Are a Separate Contract

The payment provider can send webhooks when a transaction changes state. A webhook is not the synchronous response of the payment creation endpoint.

Example event:

~~~json
{
  "event_id": "evt_8a19",
  "event_type": "payment.succeeded",
  "occurred_at": "2026-11-12T08:42:00Z",
  "data": {
    "provider_payment_id": "pay_ref_91a2",
    "merchant_reference": "2e9eab90-82b8-4c3a-aed8-bccfb8d5c6f4",
    "amount_minor": 2430000,
    "currency": "VND"
  }
}
~~~

The webhook handler needs to:
- Verify the signature per provider instructions on the raw request bytes.
- Check the timestamp/replay window if supported by the provider.
- Deduplicate by `event_id`.
- Verify that amount/currency and merchant reference match the internal payment.
- Transition states according to a valid state machine.
- Handle duplicate or out-of-order events.
- Return an acknowledgement per the provider protocol and process asynchronously when needed.

Do not trust the `status` field just because the JSON is valid. An unverified webhook must never be allowed to mark an order as paid.

## 11. Organizing Java DTOs for the Entire Flow

An illustrative set of DTOs:

~~~java
public record CreateCustomerRequest(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Email String email,
        @Size(max = 30) String phone,
        LocalDate birthDate
) {
}

public record CustomerResponse(
        UUID id,
        String name,
        String email,
        String phone,
        LocalDate birthDate,
        Instant createdAt
) {
}

public record CreateOrderRequest(
        @NotNull UUID customerId,
        @NotEmpty List<@NotNull @Valid OrderItemRequest> items,
        @NotNull @Valid ShippingAddressRequest shippingAddress,
        @Size(max = 500) String customerNote
) {
}

public record OrderItemRequest(
        @NotNull UUID productId,
        @NotNull @Positive Integer quantity
) {
}

public record CreatePaymentRequest(
        @NotBlank String paymentMethodToken,
        @NotBlank @Size(max = 2048) String returnUrl
) {
}

public record PaymentResponse(
        UUID id,
        UUID orderId,
        PaymentStatus status,
        long amountMinor,
        String currency,
        String providerReference,
        Instant createdAt
) {
}
~~~

These are condensed DTOs to illustrate contract boundaries. A real project needs additional DTOs for addresses, order responses, item snapshots, next actions, and validation errors per use case.

Do not create a single `OrderDto` shared across create, update, detail response, admin operations, and webhooks. Each flow has different permissions and semantics.

## 12. Spring Controllers Expressing the Contract at the HTTP Boundary

Example order creation endpoint:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            Authentication authentication
    ) {
        OrderResponse response =
                orderService.create(request, authentication);

        return ResponseEntity
                .created(URI.create("/api/v1/orders/" + response.id()))
                .body(response);
    }

    @GetMapping("/{orderId}")
    public OrderResponse get(
            @PathVariable UUID orderId,
            Authentication authentication
    ) {
        return orderService.get(orderId, authentication);
    }
}
~~~

Example payment creation:

~~~java
@RestController
@RequestMapping("/api/v1/orders/{orderId}/payments")
public class PaymentController {

    private final PaymentService paymentService;

    public PaymentController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @PostMapping
    public ResponseEntity<PaymentResponse> create(
            @PathVariable UUID orderId,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @Valid @RequestBody CreatePaymentRequest request,
            Authentication authentication
    ) {
        PaymentResponse response = paymentService.create(
                orderId,
                idempotencyKey,
                request,
                authentication
        );

        return ResponseEntity.accepted().body(response);
    }
}
~~~

The controller receives the DTO mapped by Jackson, triggers validation, and passes it to the service. The service is where permissions, pricing, order status, and idempotency are checked. Do not place pricing calculation logic or direct provider calls inside DTOs/deserializers.

## 13. Configuring Jackson in Spring

If the API uses snake_case and Java Time:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: non_null
    serialization:
      write-dates-as-timestamps: false
    deserialization:
      fail-on-unknown-properties: true
      adjust-dates-to-context-time-zone: false
~~~

Spring Boot usually auto-configures the Java Time module when the appropriate dependency is on the classpath. If you manually instantiate a new `ObjectMapper` inside a controller/service, that mapper may not use the same modules, naming strategy, or Spring customizers.

Let Spring manage the mapper and test actual JSON through the endpoint. If an external integration needs a different naming or date format, create a dedicated DTO/reader/converter for that contract rather than changing the global mapper across requests.

### 13.1. Unknown Property Policy

There are two common strategies:

- Strict command API: reject unknown fields to catch typos and requests sending unsupported fields.
- Forward-compatible event consumer: allow extension fields or retain unknown payloads per the published schema.

Do not enable `ignoreUnknown = true` for all DTOs just to avoid errors. Conversely, do not assume strict unknown properties is the only solution for every event version. Choose based on the contract type and test with real producers/consumers.

## 14. Null, Missing, and PATCH

JSON can represent:
- An absent field.
- A field present with `null`.
- A field present with an empty value such as `""` or `[]`.
- A field with a normal value.

For `POST /customers`, `name`/`email` may be required to be non-null and non-empty. For `PATCH /customers/{id}`, semantics usually differ: missing means keep unchanged, and `null` may mean clear an optional field.

Jackson's `@JsonInclude(NON_NULL)` only controls whether null fields are emitted in JSON output. It does not determine how null input is read.

A PATCH DTO can hold a presence flag:

~~~java
public class CustomerPatchRequest {

    private String phone;
    private boolean phoneProvided;

    @JsonSetter("phone")
    public void setPhone(String phone) {
        this.phoneProvided = true;
        this.phone = phone;
    }

    public boolean isPhoneProvided() {
        return phoneProvided;
    }

    public String getPhone() {
        return phone;
    }
}
~~~

Service:
- `phoneProvided == false`: keep `phone` unchanged.
- `phoneProvided == true` and `phone == null`: clear `phone` if allowed.
- Has value: update `phone` after validation.

For `email` or `customer ID`, `null` may be forbidden or patching that field disallowed. Do not use a single null policy for all properties.

## 15. Structured and Stable API Errors

An error response should tell the client:
- HTTP status.
- Stable error code.
- Causing field/path if identifiable.
- Actionable message.
- Request/correlation ID.

Example:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 400,
  "code": "INVALID_FIELD",
  "detail": "quantity must be greater than zero",
  "field": "$.items[0].quantity",
  "request_id": "req-7f31"
}
~~~

You can use Spring's `ProblemDetail` to construct responses in the Problem Details format while adding extension fields such as `code` and `field`.

Do not return stack traces, SQL, provider secrets, raw payment tokens, or the entire request body. For Jackson mapping errors, avoid returning the raw exception message if it might contain input values. Error codes should be a stable contract; messages can be improved without breaking client logic.

## 16. Layered Validation

Do not push all checks into Jackson.

| Layer | Example Checks |
|---|---|
| JSON parser/Jackson | Valid JSON, matching token types, mappable fields |
| Bean Validation | Valid email format, positive quantity, non-blank name |
| Service/domain | Customer exists, product is on sale, order is payable |
| Authorization | Caller has permission to view/edit the customer's order |
| Payment integration | Valid token, matching amount/currency, verified provider response |
| Database | Unique constraints, foreign keys, transaction consistency |

For example, `@Positive` only verifies that quantity is positive. It does not verify that the product exists or that the customer is allowed to buy that product. Similarly, `@Email` does not verify that the user owns the email address.

## 17. State Rules and Consistency

Order and Payment have separate state machines. A simple table:

| Order Status | Example Transition Condition |
|---|---|
| PENDING_PAYMENT | Order created, payment not yet confirmed |
| PAID | Payment confirmed successful per policy |
| PROCESSING | Fulfillment started |
| SHIPPED | Shipping details available |
| COMPLETED | Order completed |
| CANCELLED | Cancelled per business conditions |

| Payment Status | Meaning |
|---|---|
| PENDING | Being created/processed |
| REQUIRES_ACTION | Client needs to perform an additional step |
| AUTHORIZED | Provider has authorized |
| SUCCEEDED | Funds collected successfully per contract |
| FAILED | Failed |
| CANCELLED | Attempt cancelled |
| REFUNDED | Refunded |

Do not update an order to `PAID` based solely on a browser redirect response. The final result must be confirmed via a trusted server-to-server response or a verified webhook, per the provider flow.

If webhooks arrive duplicated or out of order, the service must validate transitions and deduplicate events. Do not let an old event revert a payment from `SUCCEEDED` back to `PENDING`.

## 18. Versioning and Contract Compatibility

Once an API has external clients, JSON changes must be evaluated for compatibility.

Usually lower risk:
- Adding an optional response field.
- Adding a new endpoint.
- Adding an alias to read an old field name during migration.
- Adding an enum value when all consumers have a safe unknown policy.

Potentially breaking:
- Renaming an existing field.
- Changing string to number or vice versa.
- Changing null to missing or vice versa.
- Changing the amount unit.
- Changing timezone semantics.
- Removing an enum value or altering status meaning.
- Changing total calculation without versioning.

Process for renaming a field:
1. Consumer accepts both old and new names via alias.
2. Server serializes only the new canonical name or per version.
3. Monitor clients still sending the old name.
4. Announce a deprecation/transition deadline.
5. Remove the alias once old clients are retired.

Do not reuse an old enum value for a new meaning. Do not change the unit of `amount_minor` while keeping the same field name.

## 19. Securing Customer and Payment Data

Valid JSON does not mean a trustworthy request. Data must be protected across multiple layers:

- Accept only fields clients are permitted to provide.
- Check customer/order access permissions against the authenticated principal.
- Do not trust `customer_id` in the body if it does not match the caller's identity or permission scope.
- Calculate prices and totals on the server.
- Use tokenization/hosted checkout for card data.
- Never accept or store CVV/CVC.
- Never log payment tokens, access tokens, credentials, or raw payloads.
- Limit request size, item count, and string lengths.
- Verify webhook signatures and prevent replays/deduplicate events.
- Use HTTPS and appropriate data retention policies.
- Never return internal fields such as risk scores, internal notes, or provider secrets in responses.

Specifically, `@JsonIgnore` or `READ_ONLY` are mapping measures, not substitutes for authorization. The service must still check permissions before modifying data.

## 20. Testing JSON Contracts

A contract test should verify the actual JSON, not just call DTO getters.

### 20.1. Testing Field Names and Date Formats

~~~java
@Test
void serializesCustomerUsingSnakeCaseAndIsoDate() throws Exception {
    CustomerResponse response = new CustomerResponse(
            UUID.fromString("7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90"),
            "Nguyen An",
            "an@example.com",
            null,
            LocalDate.of(1998, 4, 12),
            Instant.parse("2026-11-12T08:30:00Z")
    );

    String json = objectMapper.writeValueAsString(response);

    assertTrue(json.contains("\"birth_date\":\"1998-04-12\""));
    assertTrue(json.contains("\"created_at\":\"2026-11-12T08:30:00Z\""));
}
~~~

If the mapper uses `NON_NULL`, the test can verify `phone` does not appear. If the contract requires `phone: null`, configuration/annotations need to be adjusted and tests must reflect that.

### 20.2. Testing Rejection of Server-Managed Fields

~~~java
@Test
void rejectsClientSuppliedOrderStatus() {
    String json = """
            {
              "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
              "items": [],
              "status": "paid"
            }
            """;

    assertThrows(
            JsonProcessingException.class,
            () -> strictMapper.readValue(json, CreateOrderRequest.class)
    );
}
~~~

This test fits when command DTOs use a strict unknown property policy. If the API chooses to ignore unknown properties, ensure the `status` field still cannot modify the entity; service tests must prove `status` is determined by the server.

### 20.3. Testing Quantity Validation

~~~java
@Test
void rejectsNonPositiveOrderQuantity() throws Exception {
    CreateOrderRequest request = objectMapper.readValue(
            """
            {
              "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
              "items": [
                {
                  "product_id": "d9c6e5c2-6e4c-4e4e-a2aa-9d2c8e58c1c3",
                  "quantity": 0
                }
              ],
              "shipping_address": {
                "recipient_name": "Nguyen An",
                "phone": "+84901234567",
                "address_line_1": "12 Nguyen Hue",
                "city": "Ho Chi Minh City",
                "country_code": "VN"
              }
            }
            """,
            CreateOrderRequest.class
    );

    Set<ConstraintViolation<CreateOrderRequest>> violations =
            validator.validate(request);

    assertFalse(violations.isEmpty());
}
~~~

### 20.4. Testing That Payment Requests Do Not Accept Amount

`CreatePaymentRequest` has no `amount` field. With a strict mapper, a client sending `amount_minor` must be rejected. If the API ignores unknown fields, the service must still take the amount from the order and tests must verify the client cannot alter the monetary amount.

### 20.5. Recommended Test Matrix

| Category | Cases |
|---|---|
| Customer | Invalid email, blank name, malformed birth date |
| Order | Non-existent customer, empty items, negative/zero quantity |
| Price | Client sends unit price/total different from server price |
| Currency | Unsupported currency or mismatched exponent |
| Payment | Missing token, invalid token, amount not taken from client |
| Idempotency | Same key/same body, same key/different body, new key |
| Authorization | Caller accesses another customer's order |
| Status | Invalid transition, new/unknown enum |
| Null/PATCH | Missing, null, empty string, and valid value |
| Webhook | Invalid signature, duplicate event, out-of-order event |
| Response | No internal fields, secrets, or sensitive payment data leaked |

## 21. Comprehensive Example: Order Creation and Payment Flow

An end-to-end contract can be summarized as:

1. **Create order** — `POST /api/v1/orders`. Client sends `customer_id`, `items`, `shipping_address`, and optional `note`. Server validates customer/product, calculates prices, and returns `OrderResponse` with status `pending_payment`.
2. **Initiate payment** — `POST /api/v1/orders/{id}/payments`. Client sends payment method token and idempotency key. Server fetches amount/currency from the saved order and calls the provider.
3. **Complete payment** — Provider returns a result or sends a verified webhook. Server updates Payment and transitions Order according to the state machine.
4. **Read status** — `GET /api/v1/orders/{id}`. Client receives the server-confirmed order status, totals, and payment summary.

Example order response after payment:

~~~json
{
  "id": "a68c8a77-69a9-4e8e-95aa-5e1e8a2b4a81",
  "customer_id": "7d61e83d-0f9c-4c87-a1a0-4fd13a2a9f90",
  "status": "paid",
  "total_amount_minor": 2430000,
  "currency": "VND",
  "payment": {
    "id": "2e9eab90-82b8-4c3a-aed8-bccfb8d5c6f4",
    "status": "succeeded",
    "paid_at": "2026-11-12T08:42:00Z"
  },
  "created_at": "2026-11-12T08:35:00Z"
}
~~~

This is a response snapshot of the current state. The API can return a separate list of payment attempts if the customer tried multiple times; do not assume an order has only one transaction.

## 22. Common Design Mistakes

| Practice | Risk | Better Design |
|---|---|---|
| Deserializing directly into entity | Mass assignment and leaking internal fields | Separate request/response DTOs |
| Client sending `total_amount` as truth | Price tampering | Server calculates from catalog and order |
| Using `double` for money | Rounding errors | Integer minor units or `BigDecimal` |
| Assuming all currencies have 2 decimals | Wrong for currencies with other exponents | Define exponent per currency |
| Using `Date` for birth date | Date shifts due to timezone | `LocalDate` |
| Using one status for Order and Payment | Ambiguous state machine | Separate enums per resource |
| Letting client send `status: paid` | Bypassing payment workflow | Server-managed transitions |
| Putting payment tokens in URLs/logs | Credential exposure | Send in body over HTTPS, redact logs |
| Accepting PAN/CVV directly | Increases sensitive data scope | Hosted checkout/tokenization |
| No idempotency | Retries can create duplicate payments | Persistently stored idempotency keys |
| Trusting browser redirect as paid | Result can be spoofed | Server-to-server/webhook verification |
| Using `NON_NULL` to define PATCH | Confusing output with input semantics | Explicit presence flag/tri-state |
| Silently changing wire names or amount units | Old clients misread data | Aliases, versioning, and migration |
| Returning entity/provider response as-is | Exposes internal info | Response DTO allowlist |

## 23. Checklist Before Publishing an API Contract

**Customer**
- [ ] Request contains only fields the client is allowed to send.
- [ ] Response does not leak internal fields.
- [ ] Birth date uses `LocalDate`.
- [ ] Email/phone have validation and separate verification rules.
- [ ] Customer access permissions are checked in the service.

**Order**
- [ ] Items have valid product IDs and quantities.
- [ ] Prices, discounts, taxes, shipping, and totals are calculated by the server.
- [ ] Address is snapshotted at placement time.
- [ ] Currency and amount unit are specified.
- [ ] Order status is server-controlled.
- [ ] State transitions are validated.

**Payment**
- [ ] Request uses token/payment method reference, never accepting CVV/CVC.
- [ ] Amount/currency come from the order.
- [ ] Payment creation has idempotency.
- [ ] Provider references and secrets are not leaked.
- [ ] Webhooks are signature-verified and deduplicated.
- [ ] Payment state is separated from order state.

**Jackson/Spring**
- [ ] Naming strategy and date format are tested.
- [ ] Java Time module is configured properly.
- [ ] Missing/null/empty have clear semantics.
- [ ] Unknown property policy is chosen according to contract type.
- [ ] Bean Validation is triggered with `@Valid`.
- [ ] Error responses have stable codes and do not echo secrets.
- [ ] Contract tests run through Spring's actual mapper/converter.

## 24. Key Takeaways

- Design JSON from use cases and client permissions; do not serialize database entities directly.
- Separate request DTOs, response DTOs, and entities to control readable/writable fields.
- Use UUIDs or stable IDs for resources; IDs do not replace authorization.
- Use `LocalDate` for calendar dates and `Instant` for absolute timestamps; standardize on ISO-8601.
- Use integer minor units or `BigDecimal` for money; never use `double`/`float`.
- Never assume every currency has two decimal digits.
- The server computes prices, taxes, discounts, shipping, and totals from trusted sources.
- Order and Payment have separate state machines.
- Clients must never be allowed to directly set an order to `PAID` or a payment to `SUCCEEDED`.
- Use payment tokenization/hosted checkout; never accept or store CVV/CVC.
- Use idempotency keys to handle retries safely.
- Verify webhooks, prevent replays, and deduplicate events.
- Distinguish missing, null, and empty, especially in PATCH requests.
- Jackson mapping, Bean Validation, domain validation, and authorization are distinct layers.
- Use stable error codes, response DTO allowlists, and redacted logs.
- Version contracts intentionally; never silently change field names, currency units, or timezone semantics.

A good JSON contract for customers, orders, and payments makes clear which data comes from the client, which data only the server can decide, and the rules governing how each resource transitions states. When DTOs are separated by use case, monetary amounts and dates/times have exact representations, null/unknown values have unambiguous semantics, and payments are protected by tokenization and idempotency, the API becomes easier to integrate, test, and evolve without weakening order or transaction integrity.
