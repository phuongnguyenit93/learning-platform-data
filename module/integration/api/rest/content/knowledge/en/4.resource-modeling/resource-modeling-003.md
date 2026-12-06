# Singular Resources, Collections, and Sub-resources

## Lesson Objectives

A sales API has orders, order lists, line items, shipping addresses, and payments. Not every object should become a standalone root-level resource; nor should every database relationship be turned into a nested path.

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, this lesson explains how to distinguish singular resources, collections, and sub-resources. The goal is to build a REST API model with clear identity, lifecycle, and data contracts, from which appropriate URIs, HTTP methods, and status codes follow.

The examples connect to Java/Spring while laying the groundwork for pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing.

After this lesson, you will be able to:

- Distinguish a specific resource from a collection resource.
- Identify singular sub-resources and sub-resource collections.
- Distinguish a singular resource from a singleton.
- Choose URIs based on identity, ownership relationships, and lifecycle.
- Understand why nested paths do not automatically enforce authorization or transactions.
- Design responses for empty collections, missing parents, and children not belonging to a parent.
- Map parent–child models into controllers and services with relationship verification.

## 1. Three Concepts Through One Example

Suppose an order management system has the following URIs:

```text
/orders
/orders/842
/orders/842/items
/orders/842/items/line-2
/orders/842/shipping-address
```

They can be classified as follows:

| URI | Resource type | Meaning |
| --- | --- | --- |
| `/orders` | Collection | Orders within the contract and access permissions scope |
| `/orders/842` | Singular resource | A specific order |
| `/orders/842/items` | Sub-resource collection | Line items belonging to order 842 |
| `/orders/842/items/line-2` | Singular sub-resource | Line line-2 of order 842 |
| `/orders/842/shipping-address` | Parent-scoped singleton sub-resource | Current shipping address of order 842 |

The key point is that the two classifications speak to two different dimensions:

- **Singular vs. collection** describes the resource being modeled.
- **Sub-resource vs. standalone** describes its identification, access, or lifecycle relationship to another resource.

Therefore, "sub-resource" does not always mean "a single item." It can be a collection like `/orders/842/items` or a single address like `/orders/842/shipping-address`.

```mermaid
flowchart TD
    OC["/orders — order collection"] --> O["/orders/842 — a single order"]
    O --> IC["/orders/842/items — line item collection"]
    IC --> I["/orders/842/items/line-2 — a single line item"]
    O --> A["/orders/842/shipping-address — a single address"]
```

The diagram expresses the API model; it does not require the database to share the same structure or store everything in one table.

## 2. Singular Resources: An Object with Clear Identity

A **singular resource** is a specific resource that a client can identify and interact with according to the contract.

Example:

```http
GET /orders/842 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "842",
  "status": "DRAFT",
  "links": [
    {
      "rel": "items",
      "href": "/orders/842/items"
    },
    {
      "rel": "shipping-address",
      "href": "/orders/842/shipping-address"
    }
  ]
}
```

The HTTP examples in this lesson omit certain transport details.

In this lesson, an order in the `DRAFT` state allows editing line items and the address. This is an illustrative business assumption; another system may have a different lifecycle and editing rules.

The resource is the order. The JSON is a representation of the order at processing time, not the resource itself or a direct reference to a Java entity.

### 2.1. Identity Does Not Change Across State Transitions

An order can move from draft to confirmed and then shipped while still being identified by `/orders/842`.

Changing the URI for every state transition makes it hard for clients to keep stable links and forces the system to manage unnecessary addresses. State is normally conveyed in representations and governs interactions.

However, not everything related to an order shares the order's identity. A payment attempt or refund may have its own ID and lifecycle.

### 2.2. Singular Resource Does Not Equal Singleton

Both examples point to a single resource:

```text
/users/user-7
/users/user-7/profile
```

Yet their identification differs:

- `/users/user-7` selects a user by ID within a collection.
- `/users/user-7/profile` is the sole profile within that user's scope, so the URI does not need an extra profile ID unless the contract requires it.

A singleton is a resource that is unique within a defined scope, not necessarily unique across the entire system.

Other examples might be `/me` or `/orders/842/shipping-address`. For `/me`, resource identity is resolved relative to the authenticated caller; that must be clearly documented and cached within the proper scope.

Choosing singular or plural nouns is merely a naming convention. The nature of a resource is not determined by word count or the grammatical form of the URI.

### 2.3. A Resource Does Not Have to Correspond to a Single Data Row

An order's representation may be aggregated from multiple tables or services. A user profile may also contain computed data.

Conversely, two different resources may be stored together in one table. Resource division should reflect external contracts and domain logic rather than simply mirroring an ORM model.

## 3. A Collection Is Also a Resource

A **collection resource** represents a group of members sharing an access contract. Clients interact with the collection through its own URI.

Example:

```http
GET /orders?status=DRAFT&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items": [
    {
      "id": "842",
      "status": "DRAFT",
      "href": "/orders/842"
    },
    {
      "id": "915",
      "status": "DRAFT",
      "href": "/orders/915"
    }
  ],
  "nextCursor": null
}
```

A collection is not just "a JSON array." It can have:

- Filtering and sorting criteria.
- Page size limits.
- A cursor for fetching the next page.
- Member creation policies.
- Publishable metadata.
- Links to each member.

The structure of `items`, `nextCursor`, and `href` in the example is a contract convention, not keywords to which JSON assigns inherent meaning.

### 3.1. One Page Does Not Mean the Entire Collection

If the API returns at most 20 orders, clients must not conclude the system holds only 20 orders. The current representation may only contain one page or a visible slice of the collection.

The contract must clarify:

- Is the read ordering stable?
- How to fetch the next page.
- Which filters must be preserved.
- How data changes during traversal are handled.
- Whether a total item count is provided.

A total count is not always necessary or cheap to compute. If provided, state clearly which scope it counts and its consistency guarantees.

### 3.2. A Permission-Scoped Collection Is Not All Stored Data

A customer's `GET /orders` may return only the orders they are allowed to view. At the same URI, another caller may see a different collection based on the contract and authentication credentials.

Never use the name "order collection" as a reason to return every row in the orders table. Permission filtering is part of the query and the security contract.

Caches must also understand the reuse scope of representations. Never share a personal response across callers simply because they hit the same path.

### 3.3. An Empty Collection Differs from a Non-Existent Resource

If a collection is valid but no members match:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items": [],
  "nextCursor": null
}
```

In the illustrative contract, this is a normal result, not a 404.

Returning 200 with a stable collection structure lets clients continue reading metadata and pagination fields. A 204 has no body and therefore cannot carry JSON `items: []`; if an API chooses 204, it must publish a different contract accordingly.

Do not return 404 merely because a valid filter finds no matching members in an existing collection.

## 4. Sub-resources: Relationships Must Be Meaningful

A **sub-resource** is accessed within the context of a parent resource. This relationship may reflect identification scope, ownership, or business lifecycle.

Example:

```text
/orders/842/items/line-2
```

To understand this line item, the client needs to know it belongs to order 842. Another line named `line-2` in order 915 can be a different resource.

However, a foreign key in the database is not enough to mandate nested URIs. Check whether the relationship is essential to identity and the contract, or merely a search condition.

### 4.1. Sub-collections and Sub-members

```text
/orders/842/items
/orders/842/items/line-2
```

The first URI is the collection of line items belonging to an order. The second is a specific member.

The server must verify that `line-2` truly belongs to order 842. It cannot simply query the line by ID and ignore `orderId` in the path.

If the line ID is unique only within the parent's scope, the pair:

```text
(orderId, itemId)
```

is the required identifying information. Both the contract and the service must preserve this scope.

### 4.2. Singleton Sub-resources

```text
/orders/842/shipping-address
```

Assuming each order has at most one current shipping address, adding an `addressId` to the URI is unnecessary.

If the order exists but has no address yet, the contract can choose 404 for the address resource. The order's representation can still exist and show `shippingAddress: null` or omit the address link per published conventions.

This differs from an empty line-item collection:

- An existing sub-collection with zero elements: can return 200 with `items: []`.
- An optional singular sub-resource not yet created: can return 404.

Do not leave clients guessing whether the two cases mean the same thing.

### 4.3. Missing or Unauthorized Parent

For:

```text
GET /orders/unknown-order/items
```

if the parent does not exist, the illustrative contract returns 404. This is not a valid order with an empty line-item collection.

Similarly, the server may return 404 to avoid disclosing a parent the caller is not permitted to view, per security policy. The key is not using an empty list to silently mask all kinds of errors without a clear contract.

### 4.4. Paths Do Not Create Automatic Permissions or Constraints

Placing items under an order only expresses a relationship in the API. It does not automatically perform:

- Permission checks on the order.
- Verification that the item belongs to the order.
- Verification that the order is still editable.
- Multi-table transactions.
- Cascading deletes.
- Total amount or cache updates.

Those guarantees must be implemented in the appropriate processing layers.

## 5. When to Nest URIs vs. Use Independent Resources?

Several questions help choose the model:

| Question | If the answer is yes |
| --- | --- |
| Is the child ID unique only within the parent's scope? | Nested URI usually expresses the identification scope well |
| Does the child almost only make sense attached to one parent? | Consider a sub-resource model |
| Does the child have an independent lifecycle, access, and operations? | Consider a standalone URI, links, or querying by parent |
| Can the child move between parents while keeping its identity? | Avoid letting the canonical URI change just because the relationship changes |
| Is the relationship only used to filter lists? | Query parameters or a relationship-based collection may suffice |
| Does the relationship have its own attributes and lifecycle? | Consider modeling the relationship itself as a resource |

These are design criteria, not a mandatory formula based on table count.

### 5.1. Payments May Have Independent Identity

A payment attempt may need lookup, refunding, reconciliation, and auditing independently of the order screen.

One design might use:

```text
/orders/842/payments
/payments/pay-73
/payments/pay-73/refunds
```

The order-scoped collection helps create or browse related payments. The `/payments/pay-73` resource has its own URI for independent interactions.

If POSTing to `/orders/842/payments` successfully creates payment pay-73, `Location` can point to `/payments/pay-73`. A newly created resource does not have to take its URI by appending an ID to the exact collection URI that received the POST.

The contract must specify published URIs and links so clients do not have to guess path structures.

### 5.2. Multiple Access Paths Do Not Imply Multiple Objects

An API may expose both an order-scoped payment list and a global query:

```text
/orders/842/payments
/payments?orderId=842
```

Both access paths can lead to the same payments, though they may differ in permissions, filters, or metadata. Only expose paths with clear demand and keep them consistent with the contract.

A resource may have aliases or multiple access links. Establish a convention for the canonical member URI so clients do not mistake aliases for two separate payments.

### 5.3. Do Not Nest the Entire Relationship Hierarchy into One Path

Example:

```text
/companies/c1/departments/d2/teams/t3/users/u4/orders/842/items/line-2
```

If order 842 already has an independent identifier, encoding the full org chart in the URI causes links to break when a user switches teams or departments.

REST imposes no fixed URI depth limit. Evaluate whether each nesting level genuinely contributes to identity and business context, or merely repeats lookup relationships.

## 6. Many-to-Many Relationships Can Be Their Own Resource

Suppose users join multiple teams, and each team has multiple users. The membership relationship has attributes:

```json
{
  "id": "mem-9",
  "userId": "user-7",
  "role": "EDITOR",
  "joinedAt": "2026-11-17T08:30:00Z"
}
```

This relationship can be modeled as a membership resource:

```text
/teams/team-3/memberships
/teams/team-3/memberships/mem-9
/users/user-7
```

Changing the role modifies the membership. Deleting the membership can mean leaving the team, not deleting user-7's account.

This is an important example of the difference between **group membership** and **ownership of the user's lifecycle**.

The database may use a join table, but exposing membership is not justified merely by having a join table. It makes sense because the relationship has its own state, permissions, and operations.

## 7. Mapping the Model to HTTP Operations

Not every resource must support create, read, update, and delete. Supported methods depend on the contract and business rules.

| Request | Illustrative meaning | Common success result |
| --- | --- | --- |
| `GET /orders` | Read order collection within permission scope | 200 and collection representation |
| `POST /orders` | Create an order | 201 and Location |
| `GET /orders/842` | Read an order | 200 and order representation |
| `GET /orders/842/items` | Read order's line item collection | 200 and sub-collection representation |
| `POST /orders/842/items` | Create line item under order | 201 and new line URI |
| `GET /orders/842/items/line-2` | Read a line belonging to order | 200 |
| `PATCH /orders/842/items/line-2` | Apply allowed changes to line | 200 or 204 per contract |
| `DELETE /orders/842/items/line-2` | Remove line from order when allowed | 204 if no body returned |
| `GET /orders/842/shipping-address` | Read current address resource | 200 |
| `PUT /orders/842/shipping-address` | Create or replace address if API allows | 201 on create; 200 or 204 on replace |

This table is not a requirement that every order API implement all rows. For example, once an order is confirmed, editing or deleting lines may no longer be permitted by business rules.

### 7.1. Creating a Member in a Sub-collection

```http
POST /orders/842/items HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "productId": "book-1",
  "quantity": 2
}
```

In the example, the server creates a new line item resource:

```http
HTTP/1.1 201 Created
Location: /orders/842/items/line-2
Content-Type: application/json
Cache-Control: no-store

{
  "id": "line-2",
  "productId": "book-1",
  "quantity": 2
}
```

Points to clarify:

- The target of POST is the line-item collection under order 842.
- Order 842 already exists; the operation does not auto-create the parent if missing.
- The new line ID is generated by the server under this contract.
- The body does not need `orderId` because the parent is already identified by the URI.
- Selling price and total, if applicable, must be determined by server rules; do not blindly trust any values sent by the client.
- If the same product is already in the order, the contract must specify whether to create another line, reject, or handle via a separate operation.

POST is not inherently idempotent. If the response is lost and the client retries, an extra line may be created depending on business rules.

If the API provides a deduplication key, it must define scope per caller or tenant and operation, handling of same key with different body, concurrent calls, and key retention TTL. A header name alone does not implement those guarantees.

### 7.2. Updating a Member Does Not Mean Replacing the Whole Collection

Example using JSON Merge Patch to change quantity:

```http
PATCH /orders/842/items/line-2 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-842-line-2-r3"

{
  "quantity": 3
}
```

The target is line line-2, not the entire order or the line-item collection.

The contract must specify editable fields and conditions. If only quantity is editable, sending customerId or order status must not turn them into valid writable fields.

The server still checks that the order remains editable and that quantity is valid, while updating required derived data.

### 7.3. Deleting a Member Differs from Deleting the Collection or Parent

If a draft order allows deleting lines:

```text
DELETE /orders/842/items/line-2
```

removes the line from the order while keeping order 842. When the last line is deleted, the items collection can continue existing and return `items: []`.

Do not infer that:

```text
DELETE /orders
```

means delete all orders. An API may disallow DELETE on a collection and return 405 with an appropriate Allow header.

Likewise, PUT to a collection does not implicitly mean "bulk-update the elements sent in the body." If bulk operations are supported, clearly document targets, limits, atomicity, per-item results, and retry behavior; a separate job resource may be needed.

### 7.4. Singleton Addresses Need Clear Create and Replace Contracts

With `PUT /orders/842/shipping-address`, the client specifies a single URI within the order's scope.

If the API allows creating the address at this URI:

- No address exists yet and creation succeeds: can return 201.
- An address already exists and replacement succeeds: can return 200 or 204 per contract.

PUT requires a full replacement representation per the write model, not silently preserving omitted fields like a patch.

Being a singleton does not mean the address is writable in every order state or exempt from version preconditions.

## 8. Cardinality, Ownership, and Lifecycle Are Not the Same

Cardinality states how many objects are related; ownership and lifecycle state what is created, changed, or ended together.

| Relationship | Illustrative cardinality | What must not be assumed |
| --- | --- | --- |
| Order – line items | One-to-many | All lines remain editable after order confirmation |
| Order – shipping address | One-to-zero-or-one | This address is the profile address currently edited by the user |
| Order – payments | One-to-many | Deleting the order deletes all payment records |
| Group – users | Many-to-many | Deleting the group deletes all users in the group |

### 8.1. An Order's Address Can Be a Business Snapshot

A user may have a profile address at:

```text
/users/user-7/addresses/address-5
```

When placing an order, the server can copy the selected data as the order's shipping address:

```text
/orders/842/shipping-address
```

Both resources may hold identical initial values while carrying different meanings. A user editing their profile address should not automatically alter the shipping address of a delivered order if the business contract requires preserving history.

Just because two objects are "both addresses" does not mean they are the same resource or share a lifecycle.

### 8.2. Member IDs Should Not Be Display Positions

If a line is named line-2, in the example that is an ID, not a promise that it always sits in second position.

Using array indices as stable identifiers causes bugs on insertion, deletion, or reordering. An old link could end up pointing to a different element after order changes.

If ordering carries business meaning, model a position attribute or a reorder operation per the contract. Identity and ordering are two distinct pieces of data.

### 8.3. Moving a Child Between Parents Requires an Identity Decision

If itemId only has meaning within orderId, moving an item to another parent changes the identifying pair.

Business rules must decide whether to:

- Forbid moving.
- Delete one resource and create a new resource.
- Or allow an object with a global ID to move while keeping an independent identity.

Do not design deeply nested URIs and later assume parent relationship changes leave links unaffected. When reparenting is a core requirement, an independent resource is often worth considering.

## 9. Sub-resources Do Not Automatically Create Atomic Transactions

Suppose two operations occur nearly concurrently:

1. One request adds a line item to a draft order.
2. Another request confirms the order and locks its contents.

If the add request merely checks DRAFT status and writes afterward without guarding the condition, it may insert a line after the order has already been confirmed.

The `/orders/842/items` path does not resolve this race condition.

The service must enforce business invariants, such as:

- Only orders still open for editing accept changes.
- Total amount reflects the valid set of line items.
- Version or status is checked alongside the write using an appropriate atomic mechanism.
- Line count, quantity, and permission limits cannot be bypassed by concurrent calls.

When data resides in a single store, transactions and proper concurrency control can help. When changes span multiple services, coordination mechanisms, intermediate states, or recovery are needed; URI structure does not turn them into a single transaction.

### 9.1. Validators Must Match the Updated Resource

The ETag of `/orders/842/items/line-2` can be used for conditional updates to that line per the contract. Do not blindly reuse the ETag of the whole order or the items collection in its place.

Even when the line ETag matches, the server must still check the parent's status. A line validator does not prove the order is still editable.

If a representation aggregates multiple sources, validator and freshness policies must reflect actual dependencies.

### 9.2. Updating a Child Can Affect Multiple Representations

Changing a line's quantity can alter:

- The line's representation.
- The line-item collection.
- The total amount in the order's representation.
- An order list showing totals or item counts.

Do not assume caches will automatically invalidate all related representations simply because URIs share a parent prefix.

Freshness, revalidation, update, or invalidation policies must align with the consistency level promised by the API. Business relationships and relationships among cache entries must be explicitly considered.

## 10. Authorization and Parent–Child Relationship Checks

A request:

```text
GET /orders/842/items/line-2
```

raises at least three questions:

1. Who is the caller?
2. Is the caller permitted to view order 842 and line item data?
3. Does line-2 truly belong to order 842?

If the service simply calls `findItemById(itemId)` and returns the data, orderId in the path becomes unverified decoration.

### 10.1. Queries Must Enforce the Modeled Scope

When child IDs are unique only per parent, query by both parent and child. Even with globally unique IDs, still verify the relationship if the URI asserts the child belongs to that parent.

Never fetch a line from another order and return it simply because itemId exists.

If the caller lacks permission, the contract may return 403 or 404 per published policy. Whichever code is chosen, never leak representations of unauthorized resources.

### 10.2. Do Not Trust Self-Declared Parent IDs in the Body

For a POST to `/orders/842/items`, the input DTO might only include:

```json
{
  "productId": "book-1",
  "quantity": 2
}
```

The parent is already identified by the URI. If `orderId` is also allowed in the body, there must be a rule to handle conflicts; a simple approach is omitting that field from the write model.

Similarly, owner and tenant should be resolved or verified from the authenticated context and target resource. Clients have no authority to move data to another account merely by supplying an extra field.

Dedicated DTOs narrow the write surface, yet controlled mapping and clear policies for unsupported fields are still required.

## 11. Java/Spring Example: Routing Both Parent and Child

The code snippet below illustrates reading and creating line items. It assumes the application already enforces authentication, configures JSON, Jakarta Validation, and proper error handling.

```java
import java.net.URI;
import java.security.Principal;
import java.util.Optional;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.util.UriComponentsBuilder;

@RestController
@RequestMapping("/orders/{orderId}/items")
public class OrderItemController {

    private final OrderItemService service;

    public OrderItemController(OrderItemService service) {
        this.service = service;
    }

    @GetMapping(value = "/{itemId}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderItemView> get(
            @PathVariable("orderId") String orderId,
            @PathVariable("itemId") String itemId,
            Principal principal) {

        OrderItemView item = service
                .findVisibleTo(principal.getName(), orderId, itemId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Item not found"));

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(item);
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderItemView> create(
            @PathVariable("orderId") String orderId,
            @Valid @RequestBody CreateOrderItem input,
            Principal principal) {

        OrderItemView created = service.createFor(
                principal.getName(), orderId, input);

        URI location = UriComponentsBuilder.newInstance()
                .pathSegment("orders", orderId, "items", created.id())
                .build()
                .encode()
                .toUri();

        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(created);
    }

    public record CreateOrderItem(
            @NotBlank String productId,
            @Min(1) @Max(999) int quantity) {
    }

    public record OrderItemView(
            String id,
            String productId,
            int quantity) {
    }

    public interface OrderItemService {
        Optional<OrderItemView> findVisibleTo(
                String subject, String orderId, String itemId);

        OrderItemView createFor(
                String subject, String orderId, CreateOrderItem input);
    }
}
```

This is an illustrative snippet, not a standalone runnable project. You must implement the service, provide beans, configure validation, and map domain errors.

Key service responsibilities:

- Verify the caller can access the order.
- Verify the item belongs to the right order when reading.
- Reject creation when the parent does not exist or is not visible.
- Verify the order status still permits editing.
- Validate the product and business limits.
- Persist data and preserve invariants with appropriate concurrency control.

A signature accepting both orderId and itemId passes sufficient context, but does not guarantee the implementation checks them properly. Behavior must be implemented and tested.

The Location example assumes public URIs use the `/orders` prefix. If infrastructure exposes an additional prefix, link generation must follow external URI configuration. The controller also does not yet illustrate ETag, POST deduplication, or pagination.

## 12. Publishing the Contract and Testing Edge Cases

In OpenAPI or equivalent documentation, separately describe:

- Collection, member, and singleton sub-resource URIs.
- Each path parameter, ID type, and uniqueness scope.
- Request and response schemas for each operation.
- Access permissions and business preconditions.
- Behavior for empty collections, missing parents, or children not belonging to the parent.
- Error codes, Location headers, version preconditions, and pagination contracts where applicable.

A valid schema does not prove the service preserves parent–child relationships. Verify behavior at the API boundary.

| Scenario | Behavior to test per the illustrative contract |
| --- | --- |
| Read an existing, authorized order | 200 with order representation |
| Valid list with no matching items | 200 with empty items |
| Valid parent with no line items | 200 with empty sub-collection |
| Non-existent parent | 404, not masquerading as a valid empty order |
| itemId exists under a different parent | Do not return that item's data |
| Two parents share the same local itemId | Each URI returns only its respective parent's member |
| Caller knows ID without permission | Cannot read or modify data |
| Create line under edit-locked order | Reject per published rules and error code |
| Delete last line of a draft | Parent continues existing if contract specifies |
| Delete membership | Does not accidentally delete the user account |
| Quantity change concurrent with order confirmation | Preserve invariants; no unauthorized edits after lock |
| Retry POST after timeout | Comply with deduplication contract if supported by API |

There is no need to force every resource to support every method just to make a URI table look symmetrical. A small model with clear behavior is usually easier to use than many endpoints with vague semantics.

## 13. Self-Check Exercises

### Questions

1. Is `/orders/842/items` a sub-resource or a collection? Are those two classifications mutually exclusive?
2. Order 842 exists with no line items. Order unknown-order does not exist. Why should both not return the same empty result by default?
3. `/orders/842/shipping-address` has no addressId. Can it be a valid resource?
4. itemId line-2 is unique only within a single order. Does a service receiving only itemId have enough identifying information?
5. A payment attempt needs independent refunding and reconciliation. Must all of its URIs live deeply nested under the order?
6. Does deleting user-7's membership in team-3 mean deleting user-7?
7. A user changes their profile address. Should the shipping address of all old orders change automatically?
8. The line item's ETag still matches, but the order has been confirmed. Can checking the parent's status be skipped?
9. Why should array index positions not be used as stable IDs for a line item?
10. Does POSTing to create an item under a parent automatically guarantee parent authorization and duplicate prevention?

### Reference Answers

1. It is a sub-resource collection. The two classifications describe different dimensions.
2. An empty collection under a valid parent differs from a missing parent. In the illustrative contract, the former is 200 and the latter is 404.
3. Yes. It can be a singleton within the order's scope.
4. No. Both orderId and itemId are needed, along with relationship and permission checks.
5. No. There can be an order-scoped payment collection and independent URIs for individual payments.
6. No. Membership models the participation relationship, not the user account.
7. It depends on the contract, but when an order's address is a business snapshot, historical records must not be silently altered to match the current profile.
8. No. A line version precondition does not replace checking parent state and invariants.
9. Ordering can change on insertions, deletions, or sorts, causing old links to point to the wrong object.
10. No. The server must implement authorization, relationship checks, business preconditions, and idempotency mechanisms if supported.

When modeling an API, explicitly document what is an identified object, what is a collection, and which relationships genuinely define a sub-resource's scope. Then cross-check against lifecycles, permissions, and allowed operations before finalizing URIs.
