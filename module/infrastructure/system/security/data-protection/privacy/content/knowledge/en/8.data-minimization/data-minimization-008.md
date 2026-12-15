# Data Minimization in Responses

> **Chapter:** Data Minimization  
> **Scope:** Designing API responses, Java applications, and integrations so that they disclose only personal data necessary for the specific purpose, recipient, and context. Combines Privacy by Design, purpose limitation, transparent notice, sharing controls, retention limits, deletion, data subject rights, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Explain why **returning too many fields in a response** is a privacy risk even over HTTPS and for authenticated callers.
2. Determine the minimal field set by **usage purpose, role, object-level permissions, business stage, and sensitivity**.
3. Use **DTOs, projections, allowlists, and server-side authorization controls** to limit returned data in Java/Spring Boot.
4. Recognize places data leaks outside JSON bodies, such as headers, URLs, error messages, nested fields, logs, tracing, caches, or third-party responses.
5. Design tests ensuring responses do not accidentally expose personal fields when entities or schemas evolve.
6. Connect response minimization with purpose limitation, protecting data subject rights, sharing management, and PIA/DPIA.

## 1. Responses Should Contain Only Data the Recipient Genuinely Needs

Suppose a shopping app has an endpoint `GET /api/orders/{id}` for customers to check order status. In the database, an `Order` record might hold full name, delivery address, phone number, email, account ID, payment status, internal notes, risk info, and customer support history.

If the screen displays only **order ID, status, and total amount**, returning all the fields above in the response is excessive. Having permission to view **one's own order** does not mean every order attribute must be sent to the browser.

**Response minimization** means selecting and restricting the data an interface/API returns to a recipient strictly to the defined need. It is a concrete application of the **data minimization** principle: do not collect, retrieve, transmit, disclose, or store excess personal data when the purpose can be achieved with less.

### 1.1. Comparing Two Responses

**Anti-example — returning the entire entity:**

```json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "status": "SHIPPED",
  "totalAmount": 590000,
  "currency": "VND",
  "customerId": "22222222-2222-4222-8222-222222222222",
  "customerEmail": "customer@example.test",
  "customerPhone": "+84xxxxxxxxx",
  "deliveryAddress": "Customer detailed address",
  "internalRiskScore": 0.74,
  "supportNotes": "Staff-only internal notes"
}
```

**Response suited to a basic order-tracking screen:**

```json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "status": "SHIPPED",
  "totalAmount": 590000,
  "currency": "VND"
}
```

In the second example, the returned data is just enough for the purpose at hand. Order ID can still be personal data if linkable to the customer, so you must still verify the caller is authorized to view the order and enforce suitable access policies.

**There is no single minimal response for all situations.** When a customer opens an address-editing screen, certain address fields become necessary; when a courier executes delivery, they may need a different scope. Decisions must rest on **purpose and context**, not merely database table names.

## 2. How Response Minimization Differs from Authorization and Masking

| Concept | Question Addressed | Example |
|---|---|---|
| **Authentication** | Who is sending the request? | Verify valid login session |
| **Authorization** | Is that person permitted to access the corresponding resource and attributes? | Only the customer owning the order may view order data |
| **Response minimization** | For a specific operation, **which fields** need to be returned? | List screen needs only ID, status, amount |
| **Masking / redaction** | Should a displayed field be partially hidden? | Display `***1234` instead of full phone number |
| **Pseudonymization** | Can direct identifiers be reduced by substituting IDs? | Use a reference code instead of email in a workflow |
| **Purpose limitation** | For what purpose is data used and disclosed? | Transactional email is not automatically returned to marketing analytics APIs |

Controls complement each other. **Hiding a field with asterisks alone does not equal minimization** if the response still carries unneeded attributes. Likewise, never use "JSON encrypted in transit" to excuse returning excessive info: HTTPS protects the transport channel, yet data still reaches clients, browsers, plugins, SDKs, or API consumers.

### 2.1. Risks of Returning Excess Fields

- **Direct disclosure:** recipients see emails, phone numbers, addresses, or notes the feature does not need.
- **Data linkage:** persistent IDs, locations, timestamps, and behavioral states enable joining with other sources.
- **Unintended onward transmission:** clients forward full responses to analytics, browser logs, crash reports, or support tools.
- **Expanded blast radius:** if a token or account is compromised, the API yields more data than needed.
- **Uncontrolled retention:** browser, proxy, CDN caches, and exports retain data that never needed to be sent.
- **Out-of-purpose reuse:** another team leverages fields "already in the response" for an unassessed feature.

Even when a user is permitted to view certain data, returning it automatically in every request unnecessarily raises exposure risk.

## 3. Building a Field Matrix by Screen and Purpose

Before writing DTOs, document **recipient, function, required fields, and authorization conditions**.

Example for an order system:

| Field | Customer Order List | Customer Delivery Details | Delivery Task | Order Count Report |
|---|---|---|---|---|
| `orderId` | Yes | Yes | Yes, if needed for reconciliation | No per-order ID if aggregate only |
| `status` | Yes | Yes | May be needed | Can aggregate by status |
| `totalAmount` | Yes | Yes | Only if delivery workflow requires it | Use group total if suitable |
| `currency` | Yes | Yes | Depends on feature | Yes if reporting multiple currencies |
| `deliveryAddress` | No | Yes when display purpose requires | Yes within scope of active assigned order | No |
| `customerPhone` | No | Only with necessary purpose | May be needed while executing delivery | No |
| `customerEmail` | No | Not by default | Not by default | No |
| `customerId` | No | Not by default | Not by default | No if aggregate statistics |
| `internalRiskScore` | No | No | No | No if merely counting orders |
| `supportNotes` | No | No | No | No |

Parts of this table are **business assumptions**, not mandatory rules for every app. Any "Yes" decision must be checked against legal basis, authorization, and contextual privacy risk. For instance, delivery addresses should be provided to couriers **only during the window and scope of assigned orders**, not to every employee of the logistics company.

### 3.1. The "Three Rights" Rule

When deciding whether a field appears in a response, satisfy all three simultaneously:

1. **Right purpose:** the field enables the specific defined action/screen.
2. **Right recipient:** the receiving subject/app/service holds authorization for both the object and attribute.
3. **Right time and granularity:** return the field at only the required precision, timing, and record volume.

A screen needing only to display "order in transit" does not need the driver's detailed multi-day GPS trail. If real-time location must be shown, return only the active order's position at needed precision and duration.

## 4. Threat Model: Where Can Responses Leak?

```mermaid
flowchart LR
    U[User / client] -->|Request| API[Spring Boot API]
    API --> SVC[Service & authz checks]
    SVC --> DB[(Database)]
    DB --> SVC
    SVC --> DTO[Purpose-specific DTO]
    DTO -->|Minimal JSON| U
    SVC -.->|Risk if returning entity| LEAK[Unneeded fields]
    DTO -.-> CACHE[Browser / Proxy Cache]
    API -.-> LOG[Access Log / APM / Error]
    U -.-> SDK[Client SDK / Analytics]
    DTO -.-> PARTNER[Consumer / API Partner]
```

The diagram shows where data can continue traveling after the server builds a response. Distinguish **data actually placed in the body** from data appearing in **headers, logs, caches, SDKs, or outbound requests/responses**.

| Location | Threat | Control |
|---|---|---|
| JSON body | Internal fields auto-serialized | Response DTOs and allowlists |
| Nested objects | `customer`, `payment`, `address` pull in unneeded data | Dedicated child DTOs; do not serialize entity graphs |
| Error codes / exceptions | Errors contain emails, queries, tokens, or others' IDs | Safe error DTOs; sanitize log outputs |
| HTTP headers | `Location`, custom headers, or tokens carrying PII | Include only needed info; avoid arbitrary secrets in URLs/headers |
| HTTP cache | Clients/CDNs cache private responses | Proper cache policy, e.g., `Cache-Control: no-store` for sensitive data |
| Log / APM / tracing | Recording raw bodies, requests, responses, or span attributes | Filters and log-field allowlists |
| GraphQL | Clients query extra schema fields | Per-field and per-object authorization; schema/purpose limits |
| Events / WebSocket / SSE | Streams continuously push excess attributes | Dedicated event DTOs, scoped subscriptions, controlled fan-out |
| Partners / SDKs | Forwarding raw responses to external tools | Purpose-specific contracts and outbound allowlists |

## 5. Java Anti-Example: Returning JPA Entities Directly

Suppose the following entity exists in a Spring Boot application:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    private UUID customerId;
    private String status;
    private BigDecimal totalAmount;
    private String currency;
    private String customerEmail;
    private String customerPhone;
    private String deliveryAddress;
    private String internalSupportNotes;

    // Constructors, getters, and mappings omitted.
}
```

**Anti-example:**

```java
// Avoid: persistence entity becomes the public JSON contract.
@GetMapping("/api/orders/{id}")
public OrderEntity getOrder(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
```

Issues that can arise:

- Jackson serializes every exposed getter, including attributes added in the future.
- With JPA relationships, responses can pull in `customer`, `payment`, `lineItems`, leaking nested records or hitting serialization cycles.
- The example does not verify caller authorization to view `orderId`, creating cross-account access risk (IDOR/BOLA).
- Adding `internalSupportNotes` to the entity can **alter the public JSON contract unexpectedly**.
- Oversized responses also inflate payloads, attack surface, and data cached by clients.

Annotations like `@JsonIgnore`, `@JsonView`, and `@JsonProperty(access = WRITE_ONLY)` can help in narrow contexts, yet couple persistence models to public APIs. They **do not replace authorization and purpose-specific DTOs**. Using `@JsonIgnore` also fails to stop logs or other mappers from reading that attribute.

## 6. Spring Boot Practice: Purpose-Specific Response DTOs

### 6.1. Start with a DTO Containing Only Permitted Fields

Java 17 example:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummaryResponse(
    UUID orderId,
    String status,
    BigDecimal totalAmount,
    String currency
) {}
```

The DTO has only four fields serving order lists/status. Adding a new column to the entity **does not cause the DTO to emit extra data automatically**.

Notes:

- `UUID` does not guarantee anonymity; `orderId` can still link to the buyer.
- `totalAmount` can be personal information in context when tied to a specific order.
- Do not share one DTO across buyers, couriers, support staff, and reporting if data needs differ.

### 6.2. Limit Data Right at the Query Layer

Mapping from a full entity to a DTO prevents HTTP response leaks, yet the application still reads extra sensitive fields into memory. Where sensible, **fetch only required columns** via projections.

Spring Data JPA example (illustrative; assumes entity properties as above):

```java
import java.math.BigDecimal;
import java.util.UUID;

public interface OrderSummaryView {
    UUID getId();
    String getStatus();
    BigDecimal getTotalAmount();
    String getCurrency();
}
```

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface OrderReadRepository extends Repository<OrderEntity, UUID> {

    @Query("""
        select o.id as id,
               o.status as status,
               o.totalAmount as totalAmount,
               o.currency as currency
        from OrderEntity o
        where o.id = :id and o.customerId = :customerId
        """)
    Optional<OrderSummaryView> findSummaryForCustomer(
        @Param("id") UUID id,
        @Param("customerId") UUID customerId
    );
}
```

The query restricts both **columns** and **rows**: selecting only fields needed for the response and reading only orders belonging to the matching customer ID. In real systems, `customerId` must come from **server-verified authenticated identity**, never trusting client-supplied query params or bodies.

### 6.3. Service Checks Recipient Before Returning Results

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public class OrderQueryService {
    private final OrderReadRepository orders;

    public OrderQueryService(OrderReadRepository orders) {
        this.orders = orders;
    }

    public OrderSummaryResponse getOwnOrder(
            UUID orderId, UUID authenticatedCustomerId) {

        var view = orders.findSummaryForCustomer(
                orderId, authenticatedCustomerId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));

        return new OrderSummaryResponse(
                view.getId(),
                view.getStatus(),
                view.getTotalAmount(),
                view.getCurrency());
    }
}
```

The example returns a unified `404` for nonexistent orders and orders belonging to others to curb resource enumeration; error code selection must align with API contracts and security policy. This is an illustrative service omitting full Spring Security config, transactions, pagination, or load controls.

**Attention:** Filtering by `customerId` alone does not fit every authorization model. B2B systems may need tenant IDs; shared orders may need delegation relationships; support staff need task scopes. Policies must be evaluated across **subject, resource, purpose, and attributes**.

### 6.4. Controller Obtains Identity from a Trusted Source

Example assuming the app has an `AppPrincipal` produced by the authentication layer:

```java
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderQueryService queryService;

    public OrderController(OrderQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{orderId}/summary")
    public OrderSummaryResponse getSummary(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal AppPrincipal principal) {

        // AppPrincipal is an application-defined type.
        return queryService.getOwnOrder(
            orderId, principal.customerId());
    }
}
```

These examples are learning slices; `AppPrincipal` must be properly defined, authenticated, and securely bound to the application account. Do not treat snippets as a complete production endpoint.

### 6.5. When an Endpoint for Support Staff Is Needed

Support staff may need details a buyer does not need on a list screen. Do not reuse the full entity automatically. Design a **dedicated DTO and endpoint** by purpose, e.g.:

```java
public record DeliverySupportResponse(
    String orderReference,
    String deliveryStatus,
    String deliveryAddress
) {}
```

Return the delivery address only if the staff member is actively handling an assigned ticket, within the needed timeframe, with server-side authorization checks. When a task only needs province/city confirmation, do not return full street addresses by default. Having a `SUPPORT` role does not automatically grant access to **every** order or **every** personal attribute.

## 7. Limiting Nested Data, Collections, and Entity Graphs

A seemingly small response can still leak substantial data if it holds an uncontrolled child object:

```json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "customer": {
    "name": "Recipient",
    "email": "customer@example.test",
    "phone": "+84xxxxxxxxx",
    "addresses": [
      { "label": "Home", "detail": "Private address" },
      { "label": "Work", "detail": "Work address" }
    ]
  }
}
```

A screen displaying order IDs does not need the entire `customer`, much less the address list. Across REST, GraphQL, or gRPC, inspect the **entire data tree**, including collections, linked objects, and metadata.

### 7.1. Splitting Child DTOs by Function

For example, a delivery progress screen needs only a destination summary:

```java
public record DeliveryLocationSummary(
    String city,
    String district
) {}

public record DeliveryProgressResponse(
    String orderReference,
    String deliveryStatus,
    DeliveryLocationSummary destination
) {}
```

Choose precision by purpose. If active delivery operations genuinely require a full street address, return it only to the assigned courier. If merely showing an estimated delivery zone, `city` and `district` may suffice. Reducing fields is no excuse to break usability; the aim is **sufficient, not excessive**.

### 7.2. Pagination and Volume Limits

An endpoint returning the right field types yet **returning too many records** still breaches purpose and creates risk:

```http
GET /api/orders?limit=1000000
```

Define default page sizes, maximum limits, filtering by subject/tenant, time windows, and purpose. Pagination does not replace authorization; it merely bounds volume per response.

For search features, never return the entire customer list just to autocomplete one name. Return a bounded result count with minimal distinguishing attributes, preventing bulk harvesting of emails/phone numbers via suggestion endpoints.

## 8. Client-Selected Fields: Convenient Yet Requires Server Allowlists

Some APIs support `?fields=orderId,status` or GraphQL field selection. While this trims network load, it **is insufficient for privacy protection**.

Example malicious request:

```http
GET /api/orders/11111111-1111-4111-8111-111111111111?fields=internalRiskScore,customerEmail
```

If the server constructs queries directly from client-supplied field names, callers can request unauthorized attributes.

To support sparse fieldsets safely:

1. Server defines the set of **permitted fields per endpoint, purpose, and role**.
2. Verify authorization for the specific resource **before and during data retrieval**.
3. If the client requests fields outside the allowlist, return an appropriate contract error or strip them per documented policy; **never build uncontrolled dynamic queries**.
4. Ensure child fields, nested relations, exports, and other consumers undergo the same mechanism.
5. Test that schema/entity changes do not automatically widen allowlists.

For GraphQL, limiting query depth/complexity alone is insufficient: resolvers must still check authorization on sensitive fields/resources and distinct purposes. For gRPC/Protobuf, split message schemas per consumer/purpose instead of reusing internal messages packed with every attribute.

## 9. Errors, Headers, Caches, and Logs Are Data Too

### 9.1. Do Not Put Personal Data in Error Messages

**Anti-example:**

```java
return ResponseEntity.badRequest().body(
    "Cannot update customer email=" + email + ": " + exception);
```

This snippet can return emails, exception details, query values, or internal state. Use an error object with stable codes:

```java
import java.util.UUID;

public record ApiError(
    String code,
    String message,
    UUID correlationId
) {}
```

Example response:

```json
{
  "code": "ORDER_NOT_AVAILABLE",
  "message": "The requested order cannot be accessed.",
  "correlationId": "33333333-3333-4333-8333-333333333333"
}
```

`correlationId` aids investigation, yet if linkable to a personal profile it still requires access controls and retention limits. Never use error messages to inadvertently confirm whether another person's email or order exists.

### 9.2. Headers, Redirects, and URLs

Personal information can leak when placed in:

- URL queries `?email=...` or paths `/customers/{phone}`.
- `Location` headers containing guessable IDs or sensitive attributes.
- Custom headers holding emails, tokens, or account details.
- Redirect URLs traversing third parties, browser history, access logs, or referrers.

When returning redirects, prefer properly designed reference codes with access verification; avoid putting tokens or sensitive data in URLs unless truly necessary and security-assessed.

### 9.3. HTTP Response Caching

Private responses can persist in browsers, proxies, or CDNs. Certain responses with sensitive info need appropriate cache directives, e.g.:

```http
Cache-Control: no-store
```

Specific policies depend on data sensitivity and performance needs. `private` permits storage in a client's private cache and does not equal `no-store`; CDNs and caching layers still require proper config and testing. **`Cache-Control` governs compliant caching behavior only**—it does not erase data a client intentionally downloads or captures.

### 9.4. Logging and Observability

Avoid logging raw `ResponseEntity`, DTOs, or returned JSON if they hold personal data:

```java
// Avoid:
log.info("Returning order {}", orderEntity);

// Prefer evaluated minimal events:
log.info("order_summary_served requestId={} outcome=success", requestId);
```

Even `requestId` can link back to an individual; restrict access and retention. Inspect HTTP access logs, tracing, APM, error reporting, and client SDKs. If a response is minimal yet middleware logs entire bodies, the system still creates a copy needing privacy governance.

## 10. Sharing Responses with Partners and Internal Services

Internal APIs are often treated as "trusted" and return full entities. In reality, transferring personal info between services or to partners still demands purpose and data limits.

**Example:** A courier service needs certain contact info and destination **for an assigned order**. It does not need payment histories, other addresses, marketing emails, or credit-risk notes.

A clearer contract is:

```json
{
  "deliveryId": "delivery-ref-001",
  "destination": {
    "street": "Selected delivery street address",
    "city": "City"
  },
  "recipientContact": {
    "phone": "+84xxxxxxxxx"
  }
}
```

This example shows fields potentially needed for delivery; transmit full phone numbers only when genuinely necessary and controlled. Consider masked/proxy numbers, reference tokens, or relay mechanisms to cut direct identity disclosure where suitable.

### 10.1. Response Data Contracts

Document metadata per endpoint/consumer:

| Contract Field | Example | Purpose |
|---|---|---|
| `consumer` | `delivery-service` | Identify consumer/recipient |
| `purpose` | `complete_assigned_delivery` | Specific purpose |
| `permitted_fields` | `deliveryId, destination, recipientContact` | Function-based allowlist |
| `authorization_scope` | `assigned_delivery_only` | Prevent viewing unassigned orders |
| `data_owner` | `fulfillment-operations` | Accountable point of contact |
| `retention` | Per approved delivery policy | Lifecycle in receiving system |
| `rights_handling` | Workflows for updates/erasure where applicable | Responsibility when info changes |
| `review_trigger` | Adding fields/consumers/purposes | Change governance trigger |

Do not rely merely on stamping "confidential" in a contract to stop partners from keeping or reusing data out of purpose. Pair with technical controls, authorization, retention limits, rights workflows, and suitable evidence. Legal bases and party duties depend on applicable frameworks.

## 11. Response Minimization Across the Personal Data Lifecycle

| Stage | Response Decision | Control Points |
|---|---|---|
| **Purpose definition** | Which data does the screen/consumer need? | Field–purpose mapping, owners |
| **API design** | Which DTO contains only needed fields? | Schema allowlists, authz, contract reviews |
| **DB retrieval** | Can projections replace full entities? | Row and column filtering, tenant/object ownership |
| **Data transmission** | Who receives the response and when? | TLS, authz, minimal payloads, record caps |
| **Client handling** | How does the client store it in state/cache/analytics? | Prevent holding or broadcasting unneeded PII |
| **Logs and errors** | Is personal data in logs/headers/errors? | Redaction, retention limits, lookup permissions |
| **External sharing** | Does the recipient need all fields? | Data contracts, purpose, authz, retention |
| **Rectification / erasure** | Do returned responses leave lingering copies? | Flow inventory and rights execution |
| **Change review** | Does a new schema/consumer widen returned data? | Code reviews, tests, PIA/DPIA as needed |

Response minimization **does not replace** database data minimization: an app might return tiny responses while still collecting, storing, and sharing excess data at other layers. Still, trimming data at response emission lowers spread and future copy creation.

## 12. Testing to Prevent Leaks When Code Evolves

### 12.1. Exact JSON Schema Testing

A Jackson unit test verifies the DTO emits only decided fields:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderSummaryResponseTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseContainsOnlyApprovedFields() throws Exception {
        var response = new OrderSummaryResponse(
            UUID.fromString("11111111-1111-4111-8111-111111111111"),
            "SHIPPED",
            new BigDecimal("590000"),
            "VND"
        );

        var json = mapper.readTree(mapper.writeValueAsString(response));
        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("orderId", "status", "totalAmount", "currency"),
            fields
        );
    }
}
```

This test catches accidental additions to the DTO. It **does not** test authorization, nested data from other endpoints, caching, or logged fields. Write integration tests for real risks.

### 12.2. Resource-Level Authorization Tests

Scenarios to cover:

1. Customer A calls API for A's order: receives exact approved DTO fields.
2. Customer A calls API for B's order: denied access to B's data.
3. Support staff without an assigned ticket: cannot read detailed addresses.
4. Staff assigned an order: receives only fields needed for that task.
5. Unauthenticated user or expired token: zero PII in error response.
6. Adding `internalRiskScore` to the entity: public responses still omit it.

Tests should inspect **both body and HTTP behavior**, not just status codes. If the contract uses `404` to curb resource enumeration, test both nonexistent orders and orders owned by others.

### 12.3. Side-Channel Tests

- Search/list APIs: pagination, record limits, zero cross-tenant leakage.
- Error handlers: no emails, tokens, stack traces, SQL, or others' data.
- Nested serialization: no accidental exposure of linked entities via getters.
- HTTP caches: sensitive responses carry appropriate cache headers and CDN configs.
- Logging / APM: raw JSON bodies are not stored in logs or spans.
- GraphQL / gRPC: new fields are not exposed to all consumers by default.
- Analytics and client SDKs: responses are not auto-forwarded needlessly.
- Exports: CSV/PDF and download endpoints enforce allowlists and separate permissions.

## 13. Decision-Making When the Same Info Serves Multiple Roles

Design should start from the **use case**, then pick the response. Example with delivery addresses:

| Recipient | Practical Need | Data Decision to Consider |
|---|---|---|
| Customer viewing order list | Identify order and status | Address unneeded |
| Customer viewing order details | Confirm chosen address | May need address belonging to their own order |
| Assigned driver | Perform delivery | Address tied to active order, at the right time |
| Assigned support agent | Resolve wrong-address issue | Only info tied to the specific ticket |
| Analytics team | Delivery success rates by city | City code / aggregate figures |
| Marketing partner | Send promotions | Detailed street address usually unneeded for general ads |

Split DTOs by use case rather than sharing one `CustomerFullResponse` across all groups. If a client needs another field for a valid operation, create a specialized endpoint/DTO or approve the field through server-side controls—never turn a generic endpoint into "return everything for convenience."

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning JPA entities directly | New getters/fields auto-serialize to JSON | Use purpose-specific DTOs, projections, and tests |
| Checking login then returning all fields | Caller owns resource yet does not need every attribute | Check resource, fields, role, and purpose |
| Treating `@JsonIgnore` as enough | Easily missed in other responses, logs, mappers, nested graphs | Allowlists and testing actual data paths |
| Unbounded client field selection | Callers request PII or internal attributes | Server-side allowlists and authorization |
| Dumping everything in errors | Leaks PII, queries, stack traces, or account existence | Minimal error DTOs, safe messages |
| Right fields yet a million records | Bulk disclosure, enables scraping | Cap record counts, scopes, and pagination |
| Returning full addresses to all support staff | Exceeds job need | Check assigned task and required granularity |
| Public API is slim yet logs full response | Creates PII copies in observability systems | Configure log/APM filtering and retention limits |
| Sharing DTOs between partners and clients | Shares extra fields externally | Separate DTOs/contracts per consumer |
| Inspecting only JSON bodies | Leaks in headers, caches, redirects, GraphQL, exports | Audit all outputs and transmission flows |
| Treating HTTP 200 as proof of compliance | Response can hold excess fields while feature works | Test field allowlists and authorization |
| Treating UUIDs as anonymous | Can still resolve back to individuals | Govern IDs as linkable data |
| Adding fields without impact review | Spawns unmonitored new purposes and sharing | Privacy review in design/PRs, update data catalog |

## 15. Privacy by Design and Privacy Impact Assessments

In **Privacy by Design**, crafting responses is not merely choosing JSON serialization. Teams must decide:

- **Purpose:** which action is the screen/consumer supporting?
- **Necessity:** which fields are indispensable, or can granularity be lowered / aggregated?
- **Permissions:** who may call the endpoint and view each resource and field?
- **Transparency:** do users know who receives data and for what purpose?
- **Lifecycle:** do clients/partners store returned data, for how long, and how is it deleted?
- **Risk:** can returning excess data cause tracking, sensitive inference, phishing, discrimination, or loss of control?

A **PIA/DPIA** under applicable requirements should examine high-risk responses—such as health data, precise location, children's records, credit scores, automated profiling, or large-scale third-party APIs. Mitigations include splitting endpoints, trimming fields, capping precision, object/field authorization, capping record counts, protecting caches, and strengthening verification.

Securing an API with HTTPS, JWT, OAuth 2.0, or an IAM solution does not prove every attribute in the response is necessary. **Access security and data minimization are two controls that must operate together.**

## 16. Practical Exercises

### Exercise 1 — Reviewing an Account Response

**Scenario:** A profile page needs only display name and avatar URL. The API currently returns:

```json
{
  "userId": "user-123",
  "displayName": "User A",
  "avatarUrl": "/images/avatar-123",
  "email": "a@example.test",
  "phone": "+84xxxxxxxxx",
  "dateOfBirth": "1995-03-01",
  "lastLoginIp": "203.0.113.5",
  "marketingSegment": "group-x",
  "internalNotes": "Admin info"
}
```

**Task:** Write a minimal DTO for this screen and explain why the remaining fields are removed.

**Guidance:** Return only `displayName` and `avatarUrl` if sufficient for the requirement; a reference ID may be needed if the feature triggers account actions. Email, phone, date of birth, IP, segment, and internal notes do not serve the stated purpose.

### Exercise 2 — BOLA and Field Minimization

**Scenario:** An API returns only four fields `orderId`, `status`, `totalAmount`, `currency`, yet lets any logged-in user access any order if they know its ID.

**Question:** Is the API privacy-safe yet?

**Guidance:** No. Field restriction does not replace resource-level authorization; ensure the caller has permission to view the order before returning data.

### Exercise 3 — Distinguishing Customer / Support / Partner

**Scenario:** An order is displayed in the customer app, support dashboard, and courier app. The system currently shares `FullOrderResponse` containing address, phone, email, chat history, and risk score.

**Task:** Propose three DTOs for the three purposes, state corresponding authorization rules, and outline data reduction options for each party.

**Guidance:** The customer app needs only fields serving the screen; support views only fields tied to assigned tickets; couriers need only info serving the active delivery. No party should receive risk scores or chat history automatically.

### Exercise 4 — Checking APIs When Schemas Expand

**Scenario:** A PR adds `customerEmail` to `OrderEntity`; after deployment, the order list API unexpectedly returns emails.

**Task:** Identify the probable cause, design fix, and at least three tests to prevent recurrence.

**Guidance:** If controllers return entities, Jackson may serialize new getters. Use DTOs, projections, exact-field tests, authorization checks, and output checks on related endpoints.

### Exercise 5 — Analytics Event Output

**Scenario:** A system needs daily order totals by city, yet analytics receives `customerId`, email, detailed street address, order ID, coordinates, and timestamps accurate to the second.

**Task:** Design a minimal response/event for the statistics task and evaluate re-identification risk.

**Guidance:** Aggregate near source into `cityCode`, `day`, `orderCount`, `totalAmountSum`. Avoid identifiers and precise location. For tiny groups, weigh release thresholds and linkage potential.

## 17. Pre-Release Endpoint Checklist

- [ ] Endpoint has a defined **purpose and consumer**; each response field has a necessity rationale.
- [ ] Recipients pass authentication and authorization by **resource, role, tenant, and attribute** where appropriate.
- [ ] Controllers return purpose-specific DTOs, never serializing JPA entities or internal models directly.
- [ ] Response DTOs and nested DTOs contain only fields in approved allowlists.
- [ ] Sensitive fields have precision reduced, partial masking, or omission when unneeded.
- [ ] List/search endpoints have proper scoping, filters, and record limits; prevent leakage via autocomplete.
- [ ] Server enforces field selection requests, GraphQL/gRPC resolvers, and exports by permissions.
- [ ] Error bodies, URLs, redirects, and headers do not expose PII/tokens out of purpose.
- [ ] HTTP/CDN/browser caches are configured appropriately for response sensitivity.
- [ ] Logs, tracing, APM, crash reports, and client analytics do not copy raw bodies out of scope.
- [ ] Partner APIs use separate contracts with field limits and retention/deletion duties.
- [ ] Data flows, recipients, retention, and subject rights are recorded in the data inventory.
- [ ] Tests assert **exact field sets**, object-level authorization, and unauthorized-access cases.
- [ ] New schemas or consumers trigger review and PIA/DPIA evaluation when risks or obligations require.
- [ ] Data returned to clients/partners remains covered by rectification/erasure workflows where applicable.

## 18. Takeaways

1. **Response minimization** means providing only data genuinely needed for the **purpose, recipient, and moment** in question.
2. **Being logged in and authorized to view a resource does not automatically grant permission to view every attribute** of that resource.
3. **DTOs, projections, and server-side allowlists** limit both network-transmitted fields and database-read columns; always combine with object/attribute authorization.
4. **Data can leak outside the body:** nested entities, errors, headers, caches, logs, GraphQL, WebSockets, exports, and third-party recipients.
5. **Smaller responses typically mean fewer personal data copies spawned**, supporting purpose limitation, sharing governance, retention, and exercising subject rights.

> **Code review question:** "If we remove this field from the response, does the specific screen or consumer genuinely break? If the field must appear, who is authorized to receive it, at what granularity, for how long, and what prevents it from flowing onward into another purpose?"
