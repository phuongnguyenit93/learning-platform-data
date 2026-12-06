# Resource Identification and Manipulation Through Representations

## 1. Lesson Objectives

When a client calls `GET /orders/842`, is it reading a database record, invoking a Java method, or retrieving a representation of an order? The answer determines whether an API is tightly coupled to implementation details or provides a clear resource contract.

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson focuses on two aspects of the uniform interface:

1. Identification of resources.
2. Manipulation of resources through representations.

The examples use HTTP and JSON, with ties to Java/Spring. The goal is to design consistent URIs, methods, status codes, and data contracts while understanding intersections with caching, idempotency, authentication, authorization, and API testing.

After this lesson, you will be able to:

- Distinguish resource, URI, representation, and storage model.
- Design identifiers for single resources, collections, and sub-resources.
- Explain why the same resource can have multiple representations.
- Distinguish readable data, writable data, and server-managed fields.
- Choose how to use POST, PUT, PATCH, and DELETE based on operation semantics.
- Design conditional updates and avoid overwriting data.
- Spot mistakes such as exposing database models, overposting, and confusing identifiers with access permissions.

## 1. A Resource Is a Published Concept, Not a Java Object

A **resource** is a concept that an API allows identifying and interacting with. It may be an order, a collection of orders, a shipping address, or a report export job.

A resource does not have to map one-to-one to a single table, entity, or service class.

For example, order 842 might be aggregated from:

- An orders table and a line-items table.
- Payment details from another service.
- Shipping data.
- Total calculation rules and caller visibility rules.

The API can still expose a stable order resource even when internal data aggregation changes.

```mermaid
flowchart LR
    C["Client"] --> U["URI /orders/842"]
    U --> A["Order resource contract"]
    A --> O["Order data"]
    A --> P["Payment info"]
    A --> S["Shipping info"]
    A --> R["Representation returned to client"]
```

The goal is not to hide every business characteristic. The goal is to provide a meaningful external model instead of coupling clients to table layouts, class names, or ORM relationships.

### 1.1. The Identifier Stays the Same When State Changes

Order 842 may move through states:

```text
PENDING_PAYMENT → CONFIRMED → SHIPPED
```

The URI `/orders/842` can continue identifying the same order throughout that lifecycle. The returned content changes over time, yet that does not mean each status needs a new order identifier.

Conversely, a specific payment attempt can be a distinct resource from the order and carry its own identifier. Boundaries should be drawn by business meaning, not merely by whether two objects are related in a database.

### 1.2. A Resource Can Be a Collection or a Business Outcome

All of the following URIs can be meaningful:

| URI | Identified Resource |
| --- | --- |
| `/orders` | Collection of orders per API contract |
| `/orders/842` | A specific order |
| `/orders/842/shipping-address` | Shipping address of order 842 |
| `/orders/842/payments` | Collection of payments or payment attempts for the order |
| `/report-jobs/job-73` | A report export job |
| `/orders?status=CONFIRMED&limit=20` | A filtered and bounded view of a collection |

A collection is not just "a database table returned as an array." The contract must define data scope, ordering, pagination, and caller permissions.

## 2. What Does a URI Identify?

In HTTP examples, URIs typically appear as URLs, such as:

```text
https://api.example.com/orders/842
```

This URL can be read as:

- Scheme: `https`.
- Authority: `api.example.com`.
- Path: `/orders/842`.

In an HTTP request, path and query usually appear in the request target, while the target host is conveyed by the mechanism corresponding to the HTTP version. The string `/orders/842` alone does not identify which host on the Internet to contact.

### 2.1. Both Path and Query Belong to the URI

In:

```text
/orders?status=CONFIRMED&limit=20
```

the query is not data "outside the identifier." It is part of the URI, specifying how to access the collection per contract.

There is no REST rule forcing every parameter into the path. A commonly clear organization is:

- Path expresses primary resources and identifying relationships.
- Query expresses filtering, sorting, pagination, or published options.

This is a design guideline, not a universal formula for every domain.

Fragments such as `#section-2` are not sent to the server as part of the HTTP request target. Do not use them to pass an ID that an endpoint needs to process.

### 2.2. One Resource Can Have Multiple URIs

An API may have `/me` and `/users/user-7` both leading to one person's profile in appropriate contexts. Aliases or forwarding paths can also exist.

"Identification of resources" should not be read as "every resource across the entire system may have only one URI." Still, when multiple paths exist, the API needs clear linking and conventions so clients do not guess paths.

`/me` must also be interpreted relative to the request's authentication credentials; it does not permit a shared cache to serve one user's profile to another.

### 2.3. Public IDs Do Not Have to Be Database Primary Keys

An API can use public IDs separate from internal storage keys. That reduces coupling between the contract and database migrations, merges, or schema changes.

Using a primary key as a public ID is not automatically wrong. What matters is stability, mutability, uniqueness scope, and information leakage.

Predictable integers do not grant access rights. Unpredictable UUIDs do not replace authorization checks either. The server must verify whether the caller is allowed to read or modify the target resource.

If an ID is only unique within a tenant, the contract must clarify how the tenant is determined and enforce permissions within that scope.

### 2.4. Do Not Let URIs Leak Excessive Implementation Details

Paths like:

```text
/mysql/order_header/842
/java/com.example.OrderEntity/842
```

easily couple the external contract to storage structure or source code.

Similarly, overly deep nesting can make URIs brittle:

```text
/companies/c1/departments/d2/teams/t3/users/u4/orders/842
```

If an order has an independent identifier, evaluate whether every organizational hierarchy level truly belongs in its identity. Relationships used for filtering and relationships defining a resource's identity do not have to be identical.

Do not place authentication secrets or sensitive data in URIs just to "fully identify" something, since URLs can appear in browser history, logs, and intermediaries.

## 3. A Representation Is Exchanged Data About a Resource

A **representation** is information sent to convey the current or desired state of a resource in an agreed format and semantics.

For example:

```http
GET /orders/842 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "842",
  "status": "PENDING_PAYMENT",
  "total": {
    "amount": 450000,
    "currency": "VND"
  },
  "links": [
    {
      "rel": "shipping-address",
      "href": "/orders/842/shipping-address"
    }
  ]
}
```

The HTTP examples in this lesson omit certain transport headers.

Here:

- The resource is order 842.
- The URI is the address used to identify and access the resource.
- The JSON is a representation of the resource at processing time.
- `Content-Type` describes the returned content type.
- `Cache-Control` helps specify how the response may be stored and reused.
- Links let the client discover URIs of related resources per contract.

The client does not receive a pointer to a Java object on the server. Nor does the client automatically gain permission to update every field appearing in the representation.

### 3.1. Representations Do Not Need to Mirror All Internal Data

Internal data may include fields not meant to be exposed:

```text
OrderEntity
    internalPrimaryKey
    publicId
    customerForeignKey
    fraudReviewNote
    paymentProviderSecretReference
    status
    total
```

The returned representation might contain only `id`, `status`, `total`, and permitted links. That is an important contract boundary.

Even among authenticated callers, exposed data may differ by permissions. Customers and operations staff do not necessarily receive the same set of fields.

Tailoring representations by permissions must be designed together with caching so data is never reused out of scope.

### 3.2. Data Needs Meaning, Not Just Valid JSON Syntax

A schema may declare `amount` as a number, yet the client still does not know whether that means dong, cents, or another unit.

The contract must clarify:

| Element | Questions to Answer |
| --- | --- |
| ID | String or number? Can clients supply it? Is it stable? |
| Monetary amount | What is the unit? Which currency? What rounding rules apply? |
| Timestamp | Timezone included? Which format? |
| Status | What do values mean? Who can trigger transitions? |
| Missing field | Not disclosed, no value, or default applied? |
| `null` | Allowed? How does it differ from omitting the field? |
| Lists | Is ordering meaningful? Is it paginated? |

In the VND example above, `amount: 450000` is understood as 450,000 dong per the illustrative contract. Clients should not have to infer units on their own.

JSON guarantees syntactic structure; it does not automatically supply full business semantics.

### 3.3. Media Types and Schemas Play Different Roles

`Content-Type: application/json` indicates the payload uses JSON. It does not specify which values `status` allows or which unit `amount` uses.

Schemas, business descriptions, specialized media types, or application conventions supply that meaning. OpenAPI helps publish much of the request/response contract, though implementations must still adhere to it.

An API does not become REST simply by having a valid schema or OpenAPI spec. Resource identification and manipulation through representations are two aspects; self-descriptive messages and hypermedia are other aspects of the uniform interface.

## 4. The Same Resource Can Have Multiple Representations

A product can be represented in JSON for applications or HTML for browser users.

```http
GET /products/book-1 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
ETag: "book-1-json-r7"

{
  "id": "book-1",
  "name": "So tay"
}
```

At the same URI, another client can request:

```http
GET /products/book-1 HTTP/1.1
Host: api.example.com
Accept: text/html
```

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept
ETag: "book-1-html-r7"

<!doctype html>
<html lang="vi">
  <head><title>So tay</title></head>
  <body><h1>So tay</h1></body>
</html>
```

The two payloads are two representations of the same product. In the example, they use distinct strong ETags so two different payloads are not treated as the same representation under strong comparison.

`Vary: Accept` tells caches that response selection depends on the `Accept` header. Proper cache directives and conditions are still needed; adding `Vary` alone does not authorize caching all data.

An API is not required to support multiple formats. A JSON-only API can still model resources and representations cleanly.

### 4.1. Accept and Content-Type Are Not Synonymous

- `Accept` states which response types the client accepts.
- `Content-Type` describes the media type of the message currently being sent.

In a POST with a JSON body, the request typically needs `Content-Type: application/json`. If the client wants JSON back, it can also send `Accept: application/json`.

If the server does not support the request's content type, an appropriate response may be `415 Unsupported Media Type`. If it cannot provide an acceptable representation under the API's negotiation rules, it may return `406 Not Acceptable`.

Choosing a query parameter like `?format=json` also produces a distinct URI and must be designed explicitly. One should not claim an API must use one single negotiation mechanism to count as REST.

## 5. What Does Manipulation Through Representations Mean?

Clients interact with resources via messages expressing data, desired state, or processing intent per contract. The server receives, authenticates, authorizes, and applies business rules.

It is not a license to mutate internal storage structures arbitrarily.

A representation can convey:

- The resource's current state.
- Data required to create or change the resource.
- Links and controls for further interactions.
- Metadata for variant selection, caching, or operation preconditions.

Not every representation permits writing. A read-only resource is still a valid resource. Nor is there a rule that every write must happen by first calling GET and sending back the exact JSON received; clients must follow the contract and operation conditions.

### 5.1. Read Data and Write Data Can Differ

Example of an order representation returned on read:

```json
{
  "id": "842",
  "status": "PENDING_PAYMENT",
  "createdAt": "2026-11-17T08:30:00Z",
  "total": {
    "amount": 450000,
    "currency": "VND"
  }
}
```

That does not mean the client may send:

```json
{
  "id": "842",
  "status": "PAID",
  "createdAt": "2020-01-01T00:00:00Z",
  "total": {
    "amount": 1,
    "currency": "VND"
  }
}
```

and force the server to accept it.

In this contract:

- ID and creation timestamp are server-managed.
- Total amount is computed from valid data and rules.
- Payment status is determined by the payment workflow.
- The client may send only the fields permitted for a specific operation.

A payment request can be created via POST to the appropriate resource, while the server decides when the order transitions status. Exposing status in a representation does not grant authority to set that status directly.

### 5.2. Do Not Blindly Bind Body Fields to Every Entity Property

If the server automatically binds all JSON fields onto an entity, a caller might try sending:

```json
{
  "customerId": "someone-else",
  "internalDiscountPercent": 100,
  "status": "PAID"
}
```

This is the risk of writing to unauthorized attributes, commonly called mass assignment or overposting.

Use explicit input models, controlled mapping, and permission checks. Unsupported fields must have consistent behavior per contract, such as rejection; they should never accidentally become writable merely because an entity gains a new property.

Dedicated DTOs are a helpful tool, though class names alone do not guarantee safety if the service copies properties unchecked.

## 6. Choosing Methods by Interaction Semantics

Manipulation through representations does not mean every action uses POST or updates columns one by one.

| Method | Common Interaction Pattern | Key Semantics to Preserve |
| --- | --- | --- |
| GET | Retrieve representation of target resource | Requests no business state change; preserve safe semantics |
| POST | Ask resource to process payload per contract, often creating a sub-resource | Not idempotent by default; document result and created resource identification |
| PUT | Create or replace target resource state with representation per contract | Expresses state replacement, not partial patching of a few fields by default |
| PATCH | Apply changes described in a patch document | Choose clear patch media type and semantics |
| DELETE | Request removing association between target URI and resource's current functionality | Not synonymous with physically erasing all related records |

### 6.1. POST Does Not Only Mean "INSERT"

For example:

```text
POST /orders
POST /orders/842/payments
POST /report-jobs
```

POST asks the target resource to process the payload per published semantics. The outcome may be creating an order, accepting a payment request, or starting an asynchronous job.

If a new resource was created, the server can return `201 Created` with `Location` pointing to its URI:

```http
HTTP/1.1 201 Created
Location: /orders/842
Content-Type: application/json
Cache-Control: no-store

{
  "id": "842",
  "status": "PENDING_PAYMENT"
}
```

If work is only accepted for later processing, `202 Accepted` must not be interpreted as completion. The API must document how to track progress or results.

POST does not prevent duplicates on its own. If supporting an idempotency key, the server must implement a mechanism and contract covering key scope, payload matching, concurrent calls, and retention duration.

### 6.2. PUT Describes Replacement State of the Target Resource

Suppose shipping address is a separate resource. The contract requires four fields—`recipient`, `street`, `city`, `countryCode`—which form the entire shipping address state the client may replace. Metadata such as update timestamp is server-managed.

The client sends all four fields to replace the address. Do not send only `city` and assume PUT means "keep all other fields," unless you are describing a questionable contract that warrants reconsidering method choice.

For optional fields, the contract must define the effect of omitting a field during replacement. For example, omitting a secondary address line may mean the new address has no secondary line. Clients should not have to guess whether the server preserves or clears it.

PUT can create a resource at a client-specified URI if the API supports it; an API may also disallow creation at that URI. Policies, permissions, and responses must be documented.

PUT's idempotency concerns the intended effect of identical requests. It does not require every repeated call to return the exact same status code or body.

### 6.3. PATCH Must Have Patch Semantics

An example using JSON Merge Patch:

```http
PATCH /orders/842/shipping-address HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "addr-842-r3"

{
  "city": "Da Nang"
}
```

Under this format, omitted members are retained; `null` removes a member; and arrays are replaced as a whole rather than merged element-by-element.

The server must still check whether the patched result produces a valid address. If `city` is required, a patch removing it must not be blindly accepted.

JSON Patch is a different format, typically using a list of operations such as `replace` or `remove`. You cannot swap `Content-Type` between the two formats while keeping the same interpretation.

PATCH is not automatically idempotent in all cases. Setting a field to a constant value and incrementing a counter are two different kinds of effects.

### 6.4. GET and DELETE Also Need Proper Contracts

Do not use:

```text
GET /orders/842/delete
GET /orders/842/mark-paid
```

to request deletion or payment status transitions. GET has safe semantics; prefetchers or link checkers may call the URI unaware they are triggering mutations.

DELETE also does not mean the client sends a representation with `deleted: true` in every API. If the contract is removing a cart line item, you can use:

```http
DELETE /carts/cart-7/items/item-2 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

When returning `204 No Content`, the response has no body. Whether the server retains audit records or performs deferred cleanup must follow the contract and retention policy.

A subsequent DELETE may return 404 even if the first returned 204; differing responses do not violate idempotency.

## 7. Complete Flow: Reading and Replacing a Shipping Address

This example applies resource identification, representation, write permissions, and version control together.

### 7.1. Reading Current Representation

```http
GET /orders/842/shipping-address HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "addr-842-r3"

{
  "recipient": "Nguyen An",
  "street": "12 Duong Vi Du",
  "city": "Ha Noi",
  "countryCode": "VN",
  "updatedAt": "2026-11-17T08:30:00Z"
}
```

`private` prevents shared caches from storing the response. `no-cache` does not forbid storage; it requires revalidation before reusing a stored copy for another request. This is an illustrative policy, not a default fit for all address data.

The ETag is a validator for this address resource's representation. It is not an edit permission and must not be reused interchangeably as the ETag of the entire order.

### 7.2. Sending Replacement Representation and Precondition

```http
PUT /orders/842/shipping-address HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
If-Match: "addr-842-r3"

{
  "recipient": "Nguyen An",
  "street": "25 Duong Moi",
  "city": "Da Nang",
  "countryCode": "VN"
}
```

The client sends all four writable fields of the address. `updatedAt` is read-only metadata, so the client cannot set it.

The server must:

1. Authenticate the caller.
2. Check permission to edit shipping address on order 842.
3. Validate input address fields per contract.
4. Evaluate the `If-Match` condition with proper semantics.
5. Verify order status still permits editing.
6. Coordinate version checking and persistence atomically.
7. Return result per contract.

Version checking and writing cannot be split into two unprotected steps while assuming `If-Match` prevents interleaved updates.

### 7.3. Returning Representation After Update

On success, the API may return 200 with the new representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "recipient": "Nguyen An",
  "street": "25 Duong Moi",
  "city": "Da Nang",
  "countryCode": "VN",
  "updatedAt": "2026-11-17T08:35:00Z"
}
```

The example response omits a new ETag: the server added metadata while saving instead of storing the exact representation received in PUT untouched. When returning a validator on a successful PUT response, follow HTTP requirements for cases where the received payload is stored without transformation and the validator reflects the new representation.

The client can GET the resource again to obtain the current representation and validator for the next update. Do not generate an arbitrary ETag in a PUT response and assume it is always valid.

Another contract might use `204 No Content` for a successful update if no body is needed. Clients must know the behavior published by the API.

### 7.4. Errors Have Distinct Meanings

| Scenario | Possible Contract Response |
| --- | --- |
| Unreadable JSON or invalid input data | 400 Bad Request with structured error |
| Missing valid authentication credentials | 401 with appropriate challenge |
| Unauthorized operation | 403, or 404 if policy hides resource existence |
| Resource does not exist | 404 Not Found |
| Order is in a status disallowing address edits | 409 Conflict |
| `If-Match` does not match current representation | 412 Precondition Failed |
| Unsupported request content type | 415 Unsupported Media Type |

If the client resends the same PUT with the old ETag after the first succeeded, the server may return 412. That does not break PUT's idempotency: the intended effect is not re-applied as a cumulative change; responses do not have to be identical.

After a timeout or conflict, the client must read and reconcile state per contract, never treating every error as proof that the server made no update.

## 8. Java/Spring Example: Separating Write Models from Read Representations

Assume the application already configures per-request authentication, JSON serialization, and uniform error handling. The controller only handles the HTTP contract and delegates to the service:

```java
import java.security.Principal;
import java.time.Instant;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders/{orderId}/shipping-address")
public class ShippingAddressController {

    private final ShippingAddressService service;

    public ShippingAddressController(ShippingAddressService service) {
        this.service = service;
    }

    @PutMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<ShippingAddressView> replace(
            @PathVariable("orderId") String orderId,
            @RequestHeader("If-Match") String ifMatch,
            @Valid @RequestBody ReplaceShippingAddress input,
            Principal principal) {

        ShippingAddressView result = service.replaceFor(
                principal.getName(), orderId, ifMatch, input);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(result);
    }

    public record ReplaceShippingAddress(
            @NotBlank String recipient,
            @NotBlank String street,
            @NotBlank String city,
            @NotBlank String countryCode) {
    }

    public record ShippingAddressView(
            String recipient,
            String street,
            String city,
            String countryCode,
            Instant updatedAt) {
    }

    public interface ShippingAddressService {
        ShippingAddressView replaceFor(
                String subject,
                String orderId,
                String ifMatch,
                ReplaceShippingAddress input);
    }
}
```

This is an illustrative snippet in a Spring application using Jakarta Validation, not a standalone runnable project. You need a bean implementing the service, a validation provider, and supporting configuration.

Important boundaries:

- The URI provides the resource identifier; the body cannot choose a different `orderId`.
- Principal comes from established authentication, not identity taken from arbitrary input.
- The write DTO contains only the four fields allowed for replacement.
- The read DTO adds the server-managed update timestamp.
- `@NotBlank` validates only part of the contract; the service also needs length limits, valid country codes, and business rules.
- The service must enforce permissions, evaluate `If-Match`, and update with concurrency control.
- Never copy an entire entity received from the client directly into persistence.

The `ifMatch` parameter is raw header input, not a verified version. The service must parse header semantics properly, including forms supported by HTTP, rather than merely stripping quotes and doing naive string equality.

Service errors must map to HTTP responses per contract. Controller annotations do not automatically enforce concurrency control or resource-level authorization.

## 9. Composite Representations, Links, and Resource Lifecycles

### 9.1. Embedded Data Does Not Merge Resources Into One

An order representation might embed part of the address for display convenience:

```json
{
  "id": "842",
  "shippingAddress": {
    "city": "Da Nang"
  },
  "links": [
    {
      "rel": "shipping-address",
      "href": "/orders/842/shipping-address"
    }
  ]
}
```

The embedded snippet can be a summary or snapshot at representation-creation time. It does not dictate the full write contract of the address resource.

If the address changes, the order's representation may also need to change. Caching and validators must reflect actual dependencies. Do not reuse an ETag from one resource to update another unless the contract explicitly defines that relationship.

### 9.2. Links Aid Identification and Navigation

Clients can follow server-provided links to find related resources instead of assembling every path manually. However, the `links` structure and `shipping-address` relation in the example are contract conventions, not meanings JSON understands automatically.

Simply adding links is not enough to prove an API fulfills full hypermedia. Clients must understand relations and advertised controls, while the server still checks permissions and state when actions arrive.

A link appearing in a response does not guarantee the operation will remain permitted later. The resource's state may have changed or permissions may have been revoked.

### 9.3. Resources Have Lifecycles; Not Every URI Lives Forever

Stable identification does not mean every resource remains accessible forever. A draft may expire, a cart item may be removed, or a report may pass its retention window.

The contract must define how the API responds when a resource is no longer available. Never reuse an ID for a completely different business entity and let clients accidentally act on the wrong thing.

## 10. Common Design Mistakes

| Design or Assumption | Consequence | Improvement |
| --- | --- | --- |
| Returning all entity properties directly | Exposes internal data, hard to keep contract stable | Design public representations and DTOs deliberately |
| Naming endpoints after Java methods | Clients depend on internal implementation structure | Identify resources and interaction semantics |
| Believing a GET response body is always a valid write body | Clients send read-only fields or miss write rules | Specify request and response schemas separately when needed |
| PUTting one field and silently keeping the rest | Clients misunderstand replacement semantics | Use full PUT or PATCH with an explicit format |
| PATCHing with ad-hoc JSON without defining omitted fields and null | Different clients interpret changes differently | Pick patch semantics and publish them clearly |
| Checking only token validity | Users may access resources beyond their permissions | Enforce authorization on resources and fields |
| Believing hard-to-guess IDs are enough security | Leaked IDs enable unauthorized access | Enforce permissions on every operation |
| Using GET to cancel, pay, or confirm | Automated tools may trigger business mutations | Keep GET safe |
| Checking version then writing non-atomically | Lost updates remain possible | Tie version precondition atomically to the write |
| Sharing one validator across semantically distinct representations | Incorrect caching or conditional updates | Generate and evaluate validators per representation |
| Letting any write request directly set status field | Bypasses business workflows | Design valid operations and validate state transitions |
| Returning 200 for all errors | Clients and intermediaries struggle to handle failures | Use proper HTTP status codes and contract error payloads |

Not every URI containing a verb is automatically non-REST, and not every noun-only URI is automatically right. Evaluate how resources are modeled, whether methods match semantics, and what effects the contract permits.

## 11. What to Test at the API Boundary?

Tests should verify behavior observable by clients, not merely that a service method was invoked.

Valuable test cases include:

- Reading a resource by URI returns the representation specified by contract.
- Same URI with supported `Accept` types yields the expected `Content-Type` and selection behavior.
- Requests with unsupported content types receive appropriate errors.
- Full PUT replaces the intended writable state accurately.
- PUT omitting required fields does not silently become a partial update.
- PATCH follows the chosen format's semantics, including omitted fields and `null`.
- Sending read-only or unauthorized fields does not alter protected data.
- Unauthorized callers cannot read or modify resources even if they know the ID.
- Two concurrent updates against the same version do not silently overwrite each other.
- GET triggers no business-state mutations.
- DELETE returning 204 sends no response body.
- Changing internal storage layout does not cause unplanned external contract changes.

For systems with caching, also verify response reuse scope, separation across representations, and that updated data updates validators properly.

These tests complement schema checks and OpenAPI specs. A response matching JSON types but having wrong currency units, broken permissions, or violated method semantics is still an API bug.

## 12. Self-Check Exercises

### Questions

1. An order transitions from awaiting payment to shipped. Is it mandatory to change its URI to reflect the new status?
2. An order's JSON includes total amount and status. May the client automatically PUT arbitrary values for those fields?
3. Can a resource be read as JSON and HTML at the same URI? What must caches know if selection depends on `Accept`?
4. Does `/orders?status=CONFIRMED` identify a resource, or does only `/orders` serve that role?
5. A client wants to edit only the city in an address. What needs clarifying when choosing PUT versus PATCH?
6. Two users send updates with the same ETag. Why is checking the header in the controller alone insufficient to prevent lost updates?
7. Should an ETag read from `/orders/842` be used to update `/orders/842/shipping-address` without additional conventions?
8. A resource uses UUIDs. Can the server skip authorization checks?
9. Does refactoring from one table to three tables force changing the JSON exposed to clients?

### Suggested Answers

1. No. Resource identity can remain stable while state and representations change.
2. No. The contract must distinguish readable fields, writable fields, and workflow-controlled status.
3. Yes. When selection depends on `Accept`, express that dependency appropriately—typically via `Vary`—along with proper cache policy and validators.
4. The full URI, including query parameters, participates in identification; the contract defines the filtered collection's meaning.
5. PUT expresses state replacement per contract, whereas PATCH needs a patch document with clear semantics. Do not assume omitted fields always carry the same meaning.
6. Because another update can interleave between check and write. The version precondition must be enforced atomically with the write operation.
7. No. Validators must match the target resource and representation; do not assume related resources share validators.
8. No. Unpredictable identifiers do not grant access permissions.
9. No. Representations form the external contract; internal storage can change while keeping the contract intact.

When designing an interaction, first determine what has stable identity and what clients may observe and modify, then select URIs and methods accordingly. Representations must convey sufficient meaning for the operation, while the server retains responsibility for verifying permissions, preconditions, and validity of the new state.
