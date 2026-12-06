# Ownership, References, and Links Between Resources

## 1. Objectives and Context

A REST API often starts with resources like orders, customers, products, and line items. The hard part emerges when answering: can a line item live independently of an order, is a product deleted when a line item is deleted, is a customer embedded in an order or only referenced, and which path should a client follow to fetch related data?

Within the scope of **INTEGRATION_API_REST**, this lesson helps you:

- Distinguish lifecycle ownership, reference relationships, and navigational links.
- Choose URIs, JSON representations, and HTTP operations suited to each relationship's meaning.
- Specify constraints when creating, changing, unlinking, or deleting resources.
- Apply those decisions to API contracts and Java/Spring handler layers.
- Identify test scenarios to prevent broken links, accidental deletions, or data leaks.

The lesson assumes familiarity with resources, URIs, and basic HTTP methods. The URIs, JSON shapes, and business rules below are an illustrative design; they are not mandatory formats for every REST API.

## 2. Three Concepts to Keep Separate

| Concept | Core question | Example |
| --- | --- | --- |
| Lifecycle ownership | Which resource controls the existence and changes of another? | An order contains line items that only make sense within that order |
| Reference | Which resource needs to identify or use another independent resource? | A line item references a product in the catalog |
| Link | How does a client locate or act on related resources? | A line item response includes a path to the product |

All three concepts can appear in the same relationship. A line item belongs to an order by lifecycle and can still provide a link to the order. An order references a customer and can also contain a link for the client to read that customer.

**A link does not grant ownership.** Including a product's URL in a response does not mean the order is allowed to edit or delete that product.

The word "ownership" in this lesson refers to lifecycle and domain constraints. Record creator, assignee, account holder, and administrator are separate concepts. Just because a user created an order does not mean the user resource owns the entire lifecycle of that order.

### 2.1. Cardinality Does Not Determine Lifecycle

One-to-many or many-to-many describes only endpoint counts:

- An order has many line items.
- A customer has many orders.
- A user participates in many projects, and a project has many users.

The first two are both one-to-many, yet their meanings differ. Line items depend on the order; orders have their own history and do not necessarily get deleted when a customer is deleted.

Therefore, seeing a foreign key or `@OneToMany` annotation in Java is insufficient to determine API design.

## 3. Identifying Relationships from Business Rules

Consider a sales system with these illustrative rules:

1. Draft orders allow adding, editing, and deleting line items.
2. Each line item belongs to exactly one order and cannot be moved to another order.
3. Line items have no independent meaning when a draft order is deleted.
4. Products are shared resources existing independently of orders.
5. Customers exist independently; a draft order may lack a customer initially, but must have one before confirmation.
6. Upon order confirmation, the system locks required details such as item name, unit price, and shipping address per the business contract.
7. Confirmed orders cannot be deleted through the illustrative API; cancelling an order is a separate state transition.

Corresponding design table:

| Relationship | Cardinality | Lifecycle meaning | Behavior on change |
| --- | --- | --- | --- |
| Order → line items | One-to-many | Order owns line items | Deleting a draft order renders its line items unavailable |
| Line item → product | Many-to-one | References independent resource | Deleting a line item does not delete the product |
| Order → customer | Many-to-one, optional while draft | References independent resource | Unlinking does not delete the customer |
| Order → locked shipping address | One-to-one | Value stored inside the order | Editing the customer's profile address does not alter order history |

Before picking URIs, answer these questions for each relationship:

- Can the child resource be created or read independently?
- Can that resource have multiple parents or change parents?
- When the parent is deleted, must the child be deleted, retained, or block the deletion?
- Who is allowed to change the relationship and in which business states?
- Must we preserve the related resource's current state or its state at transaction time?

These answers produce the API contract. Do not let ORM defaults decide domain behavior.

### 3.1. Embedded Values Differ from Referenced Resources

A shipping address can be represented as a value inside the order:

~~~json
{
  "shippingAddress": {
    "recipient": "Nguyễn An",
    "street": "12 Đường A",
    "city": "Đà Nẵng"
  }
}
~~~

If this address has no separate identifier, URI, or lifecycle in the API, you do not need to turn it into an independent resource merely because the database stores it in another table.

Conversely, `/customers/cus-42` has its own identifier and lifecycle. The order references that customer while still holding a snapshot of the shipping address. Snapshots and references solve two distinct needs.

## 4. Designing URIs Around Relationship Semantics

### 4.1. Nested URIs for Dependent Resources

For line items that exist only inside an order, you can use:

~~~http
GET    /orders/ord-1042/items
POST   /orders/ord-1042/items
GET    /orders/ord-1042/items/oi-7
PATCH  /orders/ord-1042/items/oi-7
DELETE /orders/ord-1042/items/oi-7
~~~

In this design, the canonical URI of a line item is:

~~~text
/orders/ord-1042/items/oi-7
~~~

The path expresses business scope and provides enough context to verify the line item belongs to the right order.

That does not mean the path enforces constraints automatically. The server must check the `(orderId, itemId)` pair and verify access permissions on the order.

### 4.2. Independent URIs for Shared Resources

Products and customers have their own URIs:

~~~http
GET /products/prod-8
GET /customers/cus-42
GET /orders/ord-1042
~~~

To list orders by customer, choose one of these query forms:

~~~http
GET /orders?customerId=cus-42
~~~

or:

~~~http
GET /customers/cus-42/orders
~~~

The second form can represent a collection related to the customer. It **does not imply** that deleting the customer deletes those orders. Lifecycle policies must still be documented separately.

In this lesson's example, the API chooses `/orders?customerId=cus-42` for filtering and uses `/orders/{orderId}` as each order's canonical URI.

### 4.3. Choose One Canonical URI and Avoid Unnecessary Parent Chains

Do not push an entire organizational hierarchy into the URI:

~~~text
/companies/co-1/branches/br-2/customers/cus-42/orders/ord-1042/items/oi-7/product
~~~

Each extra level increases the number of relationships to validate and can make identity depend on mutable relationships.

If a resource can move between parents, an independent URI like `/tasks/{taskId}` is usually better than making the current parent part of the canonical identifier. The parent relationship can live in the payload or a relationship endpoint.

If the API provides multiple paths to the same resource, standardize:

- Which URI appears in `self` and `Location`.
- Whether all paths enforce the same permissions and update rules.
- How to prevent clients from treating two URIs as two separate resources.
- Policies for caching, redirects, or deprecating old paths if any.

A clean design should start with one canonical URI per resource.

## 5. Representing Relationships in JSON

Three common options exist: return references only, embed data, or provide links. These can be combined based on read needs.

### 5.1. Reference by Identifier

~~~json
{
  "id": "ord-1042",
  "status": "DRAFT",
  "customerId": "cus-42"
}
~~~

The advantage is compactness and ease of sending on create or update. The trade-off is that clients need to know the corresponding endpoint if they want to fetch customer details.

An identifier is not proof of authorization. Upon receiving `customerId`, the server must verify that the customer exists and is permitted to be linked to the order within the caller's scope.

### 5.2. Embedding Partial Related Data

~~~json
{
  "id": "ord-1042",
  "status": "DRAFT",
  "customer": {
    "id": "cus-42",
    "displayName": "Nguyễn An"
  }
}
~~~

This reduces request count for screens needing the customer's name. The contract must state clearly:

- Whether this is live data or a point-in-time snapshot.
- Whether this is a summary or the full customer resource.
- Whether clients may update via the embedded object or only read it.
- How order responses and caches update when customer data changes.

Do not let clients send back the full response and accidentally update the customer through the order. Separating input and output DTOs restricts which fields are writable.

### 5.3. Links to Related Resources

Example order representation:

~~~json
{
  "id": "ord-1042",
  "status": "DRAFT",
  "customerId": "cus-42",
  "links": {
    "self": {
      "href": "/orders/ord-1042"
    },
    "customer": {
      "href": "/customers/cus-42"
    },
    "items": {
      "href": "/orders/ord-1042/items"
    }
  }
}
~~~

URIs starting with `/` are references relative to the API root. When deployed under a base path or behind a gateway, server and clients must apply consistent URI resolution rules.

The `links` field and `href` structure here are a **JSON convention chosen by the API**. HTTP does not inherently define meaning for this structure. The API must document it clearly or adopt a hypermedia format with matching conventions.

A read link to a customer does not fully describe permission to edit the customer. To let clients discover actions valid in the current state, the contract must also describe methods, input payloads, and preconditions for those actions.

### 5.4. Choosing Representations Based on Needs

| Representation | Suits when | What to control |
| --- | --- | --- |
| Identifier only | Writing data or keeping responses compact | Clients need rules to locate related resources |
| Embedded summary | Screens need a few display fields | Freshness, size, and read permissions per field |
| Links | Clients navigate across relationships | Relationship semantics and URI resolution rules |
| Full embed | Small, bounded data with specific read needs | Recursion, sensitive fields, query cost, and caching |

Embedding a resource does not change its lifecycle. Products remain independent of line items even if a line item response includes the product name.

## 6. Live References vs. Historical Snapshots

A line item can store both the product identifier and finalized information:

~~~json
{
  "id": "oi-7",
  "productId": "prod-8",
  "productSnapshot": {
    "name": "Bàn phím cơ",
    "sku": "KB-008"
  },
  "quantity": 2,
  "unitPrice": {
    "amount": "1250000",
    "currency": "VND"
  },
  "links": {
    "self": {
      "href": "/orders/ord-1042/items/oi-7"
    },
    "product": {
      "href": "/products/prod-8"
    }
  }
}
~~~

In the illustrative contract:

- `productId` identifies the related product.
- `productSnapshot` is the product info at order confirmation time.
- `unitPrice` is the finalized unit price, unaffected by later catalog price changes.
- The `product` link accesses the current resource if the caller has permission and the product remains available.

The API must define pre-confirmation data: whether it is an estimated price, quoted price, or absent snapshot. Never reuse the same field with silently shifting meanings across states.

If a product is discontinued or no longer accessible via the API, the snapshot still explains past orders. Choose a clear policy for the reference, such as keeping the product in a deactivated state or allowing the link to become inaccessible while retaining historical info.

Never assume every returned link remains accessible forever. Resources, states, and user permissions can all change after a response is received.

## 7. Creating and Updating Relationships

### 7.1. Creating an Owned Sub-resource

~~~http
POST /orders/ord-1042/items
Content-Type: application/json

{
  "productId": "prod-8",
  "quantity": 2
}
~~~

The server must check:

1. The caller is permitted to edit order `ord-1042`.
2. The order is in a state that permits adding line items.
3. The product exists, is available, and is eligible for use within the order's scope.
4. Quantity is valid and other business constraints are satisfied.
5. The line item is attached to the exact order in the URI; the client cannot override the parent via the body.

Response on successful creation:

~~~http
HTTP/1.1 201 Created
Location: /orders/ord-1042/items/oi-7
Content-Type: application/json

{
  "id": "oi-7",
  "productId": "prod-8",
  "quantity": 2,
  "links": {
    "self": {
      "href": "/orders/ord-1042/items/oi-7"
    }
  }
}
~~~

`POST` to create a line item is not inherently idempotent. If the client retries after losing a response, two line items could be created. For flows needing duplicate prevention, design request deduplication or a dedicated idempotency contract; relationship constraints do not solve retries on their own.

### 7.2. Setting a Singular Reference Relationship

An order's customer can be modeled as a relationship resource:

~~~http
PUT /orders/ord-1042/customer
Content-Type: application/json

{
  "customerId": "cus-42"
}
~~~

Here, the endpoint represents the **order's customer relationship**, not the customer resource itself. The request replaces the entire state of this singular relationship.

Per the illustrative contract:

- When no relationship exists yet and creation succeeds, return `201 Created` with `Location: /orders/ord-1042/customer`.
- When replacing an existing relationship, return `204 No Content`; `200 OK` can also be designed if returning a representation is needed.
- Resending the same `PUT` has the same intended effect on the relationship, even if the first and subsequent status codes differ.
- Only draft orders can change customers.
- The endpoint does not edit the customer's profile name, email, or address.

If changing the customer triggers recalculating prices, default addresses, or payment terms, document those side effects. Idempotency does not mean skipping business side effects; it requires avoiding repeated unintended effects when the exact same request is resent.

Another option is updating `customerId` via `PATCH /orders/{orderId}`. If both ways are supported, both must enforce the same business rules and concurrency control mechanisms.

### 7.3. Unlinking Differs from Deleting the Target Resource

~~~http
DELETE /orders/ord-1042/customer
~~~

In this example, the operation only removes the customer relationship from the draft order. It does not delete `/customers/cus-42`.

The API may specify returning `204 No Content` when the order exists and the relationship is already empty. If a different response is chosen for an absent relationship, document it consistently. `DELETE` idempotency describes the intended effect, not requiring identical status codes on every call.

For confirmed orders, removing the customer violates state rules, so the illustrative API returns `409 Conflict`.

### 7.4. Distinguishing Omitted Fields from `null` Values

For partial updates, specify the patch format clearly. Example using JSON Merge Patch:

~~~http
PATCH /orders/ord-1042
Content-Type: application/merge-patch+json

{
  "customerId": null
}
~~~

In JSON Merge Patch, `null` requests removing the corresponding member from the target representation. The API can map that to unlinking the customer if business rules permit. Omitting `customerId` leaves the relationship untouched.

If using `application/json` with a custom update DTO, do not assume the same semantics by default. Document how "not sent", "sent as null", and "sent with new identifier" are distinguished.

JSON Merge Patch also replaces entire arrays whenever an array is sent; it does not understand that each element of `items` is a resource matched by ID. For line-item collections, per-line endpoints usually express intent more clearly.

## 8. Many-to-Many Relationships with Their Own Attributes

Consider users and projects. A user can join many projects; each participation has its own role, start time, and status.

When a relationship carries significant data and lifecycle, promote it to a resource:

~~~http
POST   /projects/prj-1/memberships
GET    /projects/prj-1/memberships
GET    /projects/prj-1/memberships/mem-9
PATCH  /projects/prj-1/memberships/mem-9
DELETE /projects/prj-1/memberships/mem-9
~~~

~~~json
{
  "id": "mem-9",
  "userId": "usr-3",
  "role": "EDITOR",
  "status": "ACTIVE",
  "joinedAt": "2026-01-10T08:30:00Z",
  "links": {
    "self": {
      "href": "/projects/prj-1/memberships/mem-9"
    },
    "user": {
      "href": "/users/usr-3"
    }
  }
}
~~~

In this model:

- The project owns the membership resource per the chosen lifecycle.
- Membership references an independent user.
- Deleting the membership does not delete the user.
- If only one active membership is allowed per `(project, user)` pair, the server must enforce that constraint.
- If re-joining history must be kept, decide whether to reactivate the old membership or create a new one.

A separate relationship ID is not needed in every case. For presence-only relationships uniquely identified by the pair of IDs, you can use:

~~~http
PUT    /projects/prj-1/members/usr-3
DELETE /projects/prj-1/members/usr-3
~~~

The two designs serve different contracts. Choose based on relationship identity, attributes, and history rather than simply mirroring a database join table.

## 9. Resource Deletion and Relationship Integrity

Distinguish at least three operations:

| Operation | Effect designed in the example |
| --- | --- |
| Delete a draft order's line item | Line item becomes unavailable; product continues existing |
| Unlink customer from a draft order | Relationship removed; both customer and order continue existing |
| Delete a customer referenced by orders | Depends on published policy; not inferred from the two operations above |

Common policies for a referenced target resource:

| Policy | When appropriate | Consequence to state clearly |
| --- | --- | --- |
| Block deletion | References must always remain valid | Clients must resolve relationships first; can return `409 Conflict` |
| Deactivate | Need to stop new usage while keeping history readable | Separate "inactive" from "non-existent" |
| Nullify reference | Relationship is genuinely optional | Remaining data must stay self-explanatory |
| Keep snapshot | Transactions require point-in-time info | Snapshot is not the target resource's live data |
| Cascade delete | Child is truly dependent and policy allows | Must never cascade into shared resources outside ownership scope |

Policies can be combined. For example, deactivate the product while keeping snapshots inside orders.

For draft orders and line items, "cascade delete" in an API contract means that after deletion succeeds, the order's line items are no longer accessible per published rules. It does not force the database to physically delete every row immediately.

Never infer cascades from nested URIs, and never infer API deletion authority from `CascadeType.REMOVE` or `orphanRemoval`. Storage configurations must serve the chosen domain policy.

## 10. Authorization, State, and Concurrent Updates

### 10.1. Validate Both Source and Target Resources

For the request:

~~~http
PUT /orders/ord-1042/customer

{
  "customerId": "cus-99"
}
~~~

Checking only permission to edit the order is insufficient. The server must also verify `cus-99` is allowed to be linked within the order and caller's scope.

In multi-organization systems, a valid identifier belonging to another organization is still an unauthorized reference. Never take the authoritative tenant or organization directly from an arbitrary client-sent field.

Nested endpoints must also guard against:

~~~http
DELETE /orders/ord-1042/items/oi-from-another-order
~~~

The server must locate the line item by both parent and child within the allowed scope, rather than calling `findById(itemId)` and deleting blindly.

### 10.2. Relationship Changes Must Respect Business State

Between reading a draft order and sending an update, another request may have confirmed the order.

Therefore, state checks must happen inside a concurrency-controlled write operation. Locks, optimistic versioning, or conditional updates can be used depending on the architecture. Checking only in the UI or controller before writing does not protect invariants.

If the API uses HTTP preconditions such as `If-Match`, validators must be issued and checked for the exact target resource. The ETag of `/orders/ord-1042` does not automatically become the ETag of `/orders/ord-1042/customer`.

When `If-Match` fails, return `412 Precondition Failed`. Business state conflicts like "order already confirmed" can use `409 Conflict`. Both cases must be distinguished in the error contract.

### 10.3. Preserving Invariants Within a Single Change

Within one database, checking and writing relationships typically requires a transaction combined with proper anti-race mechanisms. Transactions alone do not replace locks, versioning, or uniqueness constraints under concurrent requests.

For project memberships, checking "no membership yet" and inserting in two parallel requests can still create duplicates. A uniqueness constraint aligned with domain rules prevents bad writes at storage level.

If the target resource is managed by another service, an ACID transaction spanning both services cannot be assumed. Define how references are verified, how state changes are handled, and how failures are recovered.

## 11. Java/Spring Mapping Example

The snippet below illustrates the HTTP boundary for linking or unlinking an order's customer. This is an API-layer skeleton; `OrderRelationshipService` and error mapping must be implemented for specific business rules and persistence mechanisms.

~~~java
import java.net.URI;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

@RestController
@RequestMapping("/orders/{orderId}/customer")
public class OrderCustomerController {

    private final OrderRelationshipService relationships;

    public OrderCustomerController(OrderRelationshipService relationships) {
        this.relationships = relationships;
    }

    @PutMapping
    public ResponseEntity<Void> replace(
            @PathVariable("orderId") String orderId,
            @Valid @RequestBody ReplaceCustomerRequest request,
            Authentication authentication) {

        LinkChange result = relationships.setCustomer(
                authentication, orderId, request.customerId());

        if (result.created()) {
            URI location = UriComponentsBuilder
                    .fromPath("/orders/{orderId}/customer")
                    .buildAndExpand(orderId)
                    .encode()
                    .toUri();

            return ResponseEntity.created(location).build();
        }

        return ResponseEntity.noContent().build();
    }

    @DeleteMapping
    public ResponseEntity<Void> remove(
            @PathVariable("orderId") String orderId,
            Authentication authentication) {

        relationships.removeCustomer(authentication, orderId);
        return ResponseEntity.noContent().build();
    }

    public record ReplaceCustomerRequest(
            @NotBlank String customerId) {
    }

    public record LinkChange(boolean created) {
    }

    public interface OrderRelationshipService {
        LinkChange setCustomer(
                Authentication caller, String orderId, String customerId);

        void removeCustomer(
                Authentication caller, String orderId);
    }
}
~~~

The example assumes the project configures Spring Web, Spring Security, and Jakarta Bean Validation properly, and requests arrive authenticated. `Authentication` identifies the caller, while concrete permission rules must be checked in the business flow.

`@NotBlank` validates only data shape. It does not verify that the customer exists, belongs to the same organization, or may be attached to the order.

Responsibilities of `setCustomer` include:

1. Resolving access scope from the authenticated identity.
2. Locating the order within that scope and checking edit permission.
3. Checking that the order is still in draft state.
4. Locating the eligible customer and verifying availability.
5. Updating the relationship and dependent data per published policy.
6. Protecting the entire change from race conditions and accurately reporting whether the relationship was newly created or already existed.

`removeCustomer` follows a similar flow, but only removes the link. It does not invoke customer deletion.

The example intentionally avoids binding the request body to a JPA entity. Accepting an entity graph with loose cascades could allow an "update order customer" request to unintentionally modify the customer resource.

### 11.1. Error Contract for Relationships

| Scenario | Choice in the illustrative API |
| --- | --- |
| Body missing `customerId` or blank string | `400 Bad Request` |
| Unauthenticated caller | `401 Unauthorized` |
| Not permitted to perform operation | `403 Forbidden`, or `404` if existence-hiding policy requires |
| Order or customer not found within allowed scope | `404 Not Found` |
| Order confirmed so relationship cannot change | `409 Conflict` |
| Fails `If-Match` precondition if endpoint supports it | `412 Precondition Failed` |

These are contract choices, not the single mapping for every API. Distinguish syntax errors, invalid references, and business conflicts clearly while maintaining consistency across endpoints.

Error responses should carry stable error codes for client handling, such as `ORDER_CUSTOMER_CHANGE_NOT_ALLOWED`, instead of forcing clients to parse localized messages. Do not leak details of unauthorized resources in error messages.

## 12. Documenting Relationships in OpenAPI and Documentation

A `customerId: string` field alone does not sufficiently describe a relationship. At minimum, the contract must specify:

- Which resource type is referenced and its identifier format.
- When the relationship is required, optional, or immutable.
- Meaning of omitting the field or sending `null` per request type.
- Endpoints used to read, replace, or remove the relationship.
- Behavior when the target resource does not exist, is unavailable, or is unauthorized.
- Deletion behavior and impact on historical data.
- Whether embedded data is live, a summary, or a snapshot.
- Canonical URIs and link relations clients can use.

Example excerpt of OpenAPI schema declarations; this snippet belongs inside a complete OpenAPI document:

~~~yaml
components:
  schemas:
    ReplaceOrderCustomerRequest:
      type: object
      additionalProperties: false
      required:
        - customerId
      properties:
        customerId:
          type: string
          minLength: 1
          description: >-
            Identifier of the customer permitted to be linked to the order.
            Editable only while the order is in DRAFT state.
            This request does not update customer profile data.
          example: cus-42

    OrderRelationshipLinks:
      type: object
      readOnly: true
      properties:
        customer:
          type: object
          description: >-
            Link to read the currently referenced customer resource.
            Omitted when the order has no linked customer yet.
          required:
            - href
          properties:
            href:
              type: string
              format: uri-reference
              example: /customers/cus-42
~~~

If the schema declares `additionalProperties: false`, input handling must enforce a matching policy rejecting unknown properties. Documentation declarations alone do not configure Spring/Jackson deserialization behavior.

In OpenAPI, `$ref` points to a reusable schema component. It does not check at runtime that `cus-42` exists and does not replace foreign keys or business validation.

Similarly, an OpenAPI Link Object documents relationships between operations in the specification. It does not automatically inject a `links` field into JSON server responses.

## 13. Pitfalls When Implementing Relationship Representations

### 13.1. Serializing Bidirectional Graphs Directly

If `Order` holds a list of `OrderItem` and each `OrderItem` holds `Order`, direct serialization can cause infinite recursion, bloated payloads, or unintended queries.

Design DTOs around the resource being returned:

- Orders return order info and links to line items.
- Line items return product IDs, display data, and relevant links.
- Avoid embedding the entire parent order inside every line item.

This rule also helps avoid leaking internal fields or sensitive customer data.

### 13.2. Embedding Unbounded Collections

An order with a few line items might return all lines inline. A project with tens of thousands of members needs a dedicated collection endpoint with pagination.

If embedding a partial collection, state clearly that it is only a fetched slice and provide how to retrieve the rest. Never return ten elements in `members` and let clients mistake them for all members.

### 13.3. Forgetting Query and Caching Costs

Embedding customers or products can cause N+1 queries if each element fetches a related resource separately. Even compact DTOs need appropriate query strategies such as batch loading or projections.

If an order response contains the customer's current name, renaming the customer changes the order representation. Validators and caches must account for all data participating in the representation, or the API must publish an appropriate freshness policy.

If the response contains only `customerId` and a stable link, renaming the customer does not necessarily alter that representation. Either way, caches must remain isolated by appropriate authentication and authorization scopes.

### 13.4. Bidirectional Synchronization via Two Client Updates

Do not require clients to update both `order.customerId` and `customer.orderIds` to maintain the same relationship. If one request fails, the two representations will contradict each other.

Choose one authoritative operation to change the relationship. Reverse-side views are derived or synchronized by the server according to its designed mechanism.

## 14. Design Self-Check Scenarios

The scenarios below serve as inputs for designing API tests; the lesson does not assume the skeleton code above implements them.

| Scenario | Outcome to verify |
| --- | --- |
| Add valid line item to draft order | Creates exactly one sub-resource per accepted request; returns canonical URI |
| Use another order's item in current URI | Cannot read, edit, or delete that item |
| Unlink customer from draft order | Order and customer still exist; relationship is empty |
| Repeat same PUT linking customer | Final relationship is identical; no duplicate customers or repeated business side effects |
| Change customer on confirmed order | Fails per contract; no partial data change |
| Link customer outside organization scope | Rejected without leaking unauthorized data |
| Delete line item | Shared product still exists |
| Delete draft order | Order's line items become inaccessible per deletion policy |
| Update product price or name after order is locked | Old order's snapshot and unit price retain finalized values |
| Two requests create the same membership | Does not violate chosen uniqueness constraint |
| Update concurrent with order confirmation | No forbidden edits slip through after confirmation |
| Response contains link to restricted resource | Following the link still passes independent permission checks |
| Collection with many items | Pagination is not mistaken for the full collection |
| Embedded data changes | Caches and validators obey published representation policy |

Do not check only HTTP status codes. Verify post-operation state: which resources remain, which relationships changed, and which independent data stayed untouched.

## 15. Design Exercise

Design a project API with users, tasks, comments, and memberships. Assume:

- Users exist independently of projects.
- Tasks can move from one project to another.
- Comments exist only within a single task per the chosen policy.
- Project memberships have their own roles and statuses.

Write:

1. A relationship table including cardinality, lifecycle, and deletion rules.
2. Canonical URIs for each resource, especially movable tasks.
3. A task response with assignee, comment link, and project link.
4. Contracts for changing assignee and unassigning.
5. Conditions for moving a task to another project.
6. Handling when the current assignee is no longer a member of the target project.
7. Test scenarios to prevent editing sub-resources through the wrong parent.

A sensible direction is using `/tasks/{taskId}` as the canonical URI for tasks, using a relationship or update field to move projects, and re-validating assignee eligibility in the same change flow. Comments can use `/tasks/{taskId}/comments/{commentId}` if their lifecycle truly depends on the task.

What must be explained is why each URI and operation accurately reflects lifecycle, access permissions, and business invariants. Relationship model quality shows when clients understand an operation's impact and the server preserves constraints as data and state change.
