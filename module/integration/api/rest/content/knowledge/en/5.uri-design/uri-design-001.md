# Path Naming Conventions, Nouns, and Consistency

An API can return the right data and still be hard to use if the same concept appears under multiple names: `/getOrders`, `/order-list`, `/customers/42/order`, and `/OrderDetails/9001`. API consumers have to memorize exceptions for every endpoint, and the development team struggles to evolve the contract without introducing yet more naming styles.

Within the **URI Design** chapter of the **INTEGRATION_API_REST** module, this lesson focuses on naming paths so readers can recognize resources, resource collections, and the relationships between them. The examples use an order management API, which can be implemented in Java/Spring or an equivalent stack. The goal is an understandable, stable contract that serves as the foundation for OpenAPI documentation, authorization, and API testing.

After this lesson, you will be able to:

- Distinguish the path from other parts of a URI and identify the role of each segment.
- Choose nouns, plurals, separators, and parameter names following a unified convention.
- Represent collections, single resources, singletons, and nested relationships.
- Distinguish renaming an endpoint from changing the resource model.
- Evaluate a URI design using concrete criteria and reflect it in a Java/Spring contract.

## 1. Path as Part of the API Contract

Consider an example URI:

```text
https://api.example.com/api/v1/orders/ord_9001/items?status=available
```

In this example:

- `https` is the scheme.
- `api.example.com` is the host in the authority.
- `/api/v1/orders/ord_9001/items` is the path.
- `status=available` is the query.

The path consists of segments separated by `/`: `api`, `v1`, `orders`, `ord_9001`, `items`. Segments do not have to map one-to-one to directories on the server or tables in a database.

This lesson uses the base path `/api/v1` as an agreed choice for the example API. Short tables below often omit the base path for readability. Putting the version in the path is one versioning strategy; it is not a mandatory requirement of REST.

In a common design:

```text
/orders                       orders collection
/orders/ord_9001              a single order
/orders/ord_9001/items        line-items collection of that order
```

The query typically expresses filters, sorting, or pagination:

```http
GET /api/v1/orders?status=paid&page=0&size=20
```

You should not infer that the query does not participate in identification. The full URI includes the query; two URIs with different queries can identify two different result sets. The pragmatic convention here is to use the path to express resource structure and use the query for collection query variants.

### 1.1. A Resource Is Not Synonymous with a Database Record

A resource is a concept that an API allows clients to reference and interact with. A resource can be:

- An order aggregated from multiple tables.
- A collection of purchasable products.
- A user's current shopping cart.
- A report export request being processed.
- A summary computed from other data.

Therefore, having tables `order_header`, `order_detail`, and `order_status_history` does not force the API to expose matching names. The API can provide `/orders`, `/orders/{orderId}/items`, and `/orders/{orderId}/status-events` if those are the concepts that make sense to consumers.

Resource names should belong to the domain language. Avoid letting Java class names, frameworks, or stored procedures become the public contract, such as `/OrderController`, `/orderService`, or `/spGetOrder`.

### 1.2. HTTP Methods and Paths Serve Different Roles

The path identifies the target resource; the HTTP method expresses how to interact with that resource. Therefore, multiple operations can share the same path:

| Purpose | Method and path | Meaning of the path name |
| --- | --- | --- |
| List orders | `GET /orders` | Orders collection |
| Create an order | `POST /orders` | Submit data to the collection under the creation contract |
| Read an order | `GET /orders/{orderId}` | A specific order |
| Partially update | `PATCH /orders/{orderId}` | Act on the identified order |
| Read line items | `GET /orders/{orderId}/items` | Collection belonging to the order |

The API must define separately which methods are supported and the business conditions for each method. Not every resource needs all of `GET`, `POST`, `PUT`, `PATCH`, `DELETE`. In particular, deleting an order and cancelling an order are two different business operations.

## 2. Prefer Nouns Representing Resources

An easy-to-apply convention is to name fixed segments with nouns:

```text
/orders
/customers
/products
/shipping-addresses
```

Compare two ways of expressing endpoints:

| Hard-to-remember design | Resource-oriented design | What improves |
| --- | --- | --- |
| `GET /getOrders` | `GET /orders` | The method already expresses the read operation |
| `POST /createOrder` | `POST /orders` | Creation goes through the collection |
| `GET /getOrderById?id=ord_9001` | `GET /orders/ord_9001` | The ID sits next to the resource type name |
| `PATCH /updateOrder/ord_9001` | `PATCH /orders/ord_9001` | One address for the order across multiple methods |
| `GET /listOrderItems/ord_9001` | `GET /orders/ord_9001/items` | The relationship between order and line items is clear |

This is a useful design convention, not a URI syntax rule or a complete test proving an API is RESTful. A path containing only nouns can still mismodel the domain, misuse HTTP methods, or lack access control.

### 2.1. Choose Nouns That Fit the Business Domain

Do not merely strip verbs from old names. First, identify what object the client is working with.

For example, a "report export" feature may create a job that runs asynchronously. The appropriate resource is a report export request with its own lifecycle:

```http
POST /api/v1/report-exports
Content-Type: application/json

{
  "reportType": "monthly-sales",
  "month": "2026-10"
}
```

Once accepted, the client can receive an address to track the job:

```http
GET /api/v1/report-exports/exp_127
```

The name `report-exports` is helpful because the job genuinely has an ID, status, and result. If the system merely turns a verb into a contrived noun without a corresponding resource or contract, the design is not necessarily easier to understand.

### 2.2. Are All Verbs Forbidden in Paths?

No. Some APIs have domain operations that are awkward to express purely as CRUD. What matters is that the model and conventions are consistent and intentional.

For "cancel an order", you can consider:

| Modeling approach | Example | When it fits |
| --- | --- | --- |
| Create a cancellation request | `POST /orders/{orderId}/cancellations` | The request has its own reason, timestamp, requester, and status |
| Change the order's status | `PATCH /orders/{orderId}` with a defined body | Status is an updatable attribute with controlled transitions |
| A well-defined domain operation | `POST /orders/{orderId}/cancel` | The contract intentionally adopts an action style for this operation |

Do not pick the name `cancellations` solely to avoid the word `cancel`. Choose based on the business model. If using an action, you need consistent conventions for naming, HTTP method, result status, duplicate-submission handling, and permissions. Never use `GET` to trigger order cancellation.

In the rest of this lesson, the example API prefers resources; when a cancellation request has its own lifecycle, it is modeled as the `cancellations` collection.

## 3. Plurals for Collections, Explicit Exceptions for Singletons

### 3.1. Use Plurals Consistently for Collections

The example API's convention is to use plural nouns for collections and keep that same name when accessing a single item:

```text
/orders
/orders/{orderId}

/customers
/customers/{customerId}

/products
/products/{productId}
```

Do not switch from plural to singular between two routes:

```text
/orders                  collection
/order/{orderId}         naming inconsistent with the collection above
```

Either singular or plural can be chosen as a system's convention. The main benefit comes from consistency across the entire contract, not from plural forms having higher HTTP validity than singular forms.

For irregular nouns, settle them in the API glossary. For example, use `/people` and `/people/{personId}`, avoiding having one team pick `/persons` and another pick `/people` for the same resource type without a business reason.

### 3.2. Singletons Need Not Be Forced into Collections

A singleton is a single resource within a defined context. For example:

```text
/me
/me/preferences
/customers/{customerId}/profile
/orders/{orderId}/billing-address
```

`billing-address` can be singular if each order has at most one billing address in the API model. Conversely, `/customers/{customerId}/addresses` fits when a customer has multiple addresses.

The path alone does not determine cardinality. The contract must state clearly whether `preferences` is a single configuration document or a collection of items. A plural-looking name can still represent a singleton; do not infer response structure solely from a word's suffix.

`/me` is an alias that depends on the authenticated identity. Two callers hitting the same path may receive two different resources. If used, the API must define corresponding authentication and caching behavior; `/me` does not automatically replace stable addresses like `/users/{userId}`.

### 3.3. Avoid Mixing Languages and Terminology

An API can use Vietnamese or English names. In the sample API, the team chooses English to align with integration contracts:

```text
/orders
/customers
/shipping-addresses
```

Do not mix them into:

```text
/orders
/khach-hang
/customerDiaChi
```

This is a contract decision, not a restriction that URIs may only contain English. For IRIs or Unicode naming data, consistent representation and encoding rules must be specified. This lesson uses ASCII fixed segment names to simplify exchange across tools and integrated systems.

## 4. Lowercase, Separators, and Clear Names

### 4.1. Use Lowercase for API-Defined Segments

Recommended convention:

```text
/order-items
/shipping-addresses
/payment-methods
```

Avoid publishing multiple casing styles for the same concept:

```text
/OrderItems
/orderItems
/order_items
/order-items
```

Paths can be case-sensitive. Do not rely on how a particular framework, proxy, or operating system happens to behave to assume `/Orders` and `/orders` are automatically the same address. The contract should publish one canonical spelling.

The lowercase convention applies to fixed segments designed by the API team. Do not automatically lowercase a client-supplied ID or path value, because identification systems may be case-sensitive:

```text
/products/SKU-AbC9
```

If `SKU-AbC9` and `sku-abc9` are two different codes, arbitrary normalization will resolve the wrong target resource.

### 4.2. Use Hyphens for Multi-Word Names

Choose `kebab-case` for fixed names:

```text
/payment-methods
/shipping-addresses
/report-exports
```

Underscores and camelCase can still produce valid URIs. The point is not to switch conventions between endpoints without a clear reason.

Distinguish names in the path from parameter names in documentation or code:

```text
/orders/{orderId}/items/{itemId}
```

In OpenAPI and Spring, `orderId` and `itemId` are variable names in the contract or code; they do not appear literally in the URL sent over the wire. The actual URL might be:

```text
/orders/ord_9001/items/item_4
```

Therefore, using `kebab-case` for segments and `camelCase` for path variables is not a contradiction. Keep these two conventions consistent and ensure variable names match between documentation and source code.

### 4.3. Prefer Clarity Over Cryptic Abbreviations

| Consider using | Confusing name | Reason |
| --- | --- | --- |
| `/customers` | `/cust` | Does not force clients to learn internal abbreviations |
| `/shipping-addresses` | `/ship-addr` | Full business meaning is readable |
| `/payment-methods` | `/pm` | Avoids meaning collisions across departments |
| `/orders/{orderId}` | `/data/{id}` | The path reveals the resource type at a glance |

Not every abbreviation is bad. Terms already established as universal domain terminology can be appropriate. What to avoid are names only the system's author understands.

## 5. Design Nested Relationships Intentionally

### 5.1. Nest When Parent Context Helps Identify or Express the Relationship

Example:

```text
/orders/{orderId}/items
/orders/{orderId}/items/{itemId}
```

This indicates that the line-items collection sits within the context of an order. It is especially appropriate when a line-item identifier is meaningful only within that order.

Suppose line number `1` exists in multiple orders:

```text
/orders/ord_9001/items/1
/orders/ord_9002/items/1
```

The two URIs point to two different line items. Here, `/items/1` alone lacks enough information to identify the item unless the system has another global identifier.

### 5.2. Do Not Nest Every Relationship in the Data Model

A customer has many orders, but that does not force every order address to be prefixed with the customer:

```text
/customers/{customerId}/orders/{orderId}
```

If `orderId` is already globally unique across the system and clients often access orders directly, the canonical address can be:

```text
/orders/{orderId}
```

A customer's list of orders can still be exposed via a relationship collection:

```text
/customers/{customerId}/orders
```

Or via a filter on the top-level collection:

```text
/orders?customerId={customerId}
```

Both approaches can be reasonable. Choose based on access patterns, permission boundaries, and contract clarity; avoid adding both just because a decision was not made.

### 5.3. Do Not Make Paths Long Just to Mirror an Entity Diagram

Hard-to-use example:

```text
/organizations/{organizationId}/departments/{departmentId}/customers/{customerId}/orders/{orderId}/items/{itemId}
```

If only `orderId` and `itemId` are needed for identification, you can use:

```text
/orders/{orderId}/items/{itemId}
```

If organizational scope is a necessary part of identification and the tenant contract, you can keep:

```text
/organizations/{organizationId}/orders/{orderId}
```

There is no universal rule that paths may only nest exactly one or two levels. Every level should have a specific reason: adding identification info, access scope, or a relationship meaningful to clients. If removing a level loses no essential contract information, consider shortening it.

### 5.4. Nested Paths Do Not Enforce Authorization Automatically

For a request:

```http
GET /api/v1/customers/cus_42/orders/ord_9001
```

The server must verify the relevant conditions:

1. Whether the caller is authorized to access the `cus_42` customer context.
2. Whether order `ord_9001` actually belongs to that customer.
3. Whether the caller is authorized to read that specific order.

Never fetch the order by `orderId` alone and ignore `customerId` in the path. Similarly, replacing sequential IDs with UUIDs does not replace access control. URI conventions express scope; application logic enforces that scope.

## 6. Distinguish Target Resources from Query Criteria

Use the path for an identified resource:

```http
GET /api/v1/orders/ord_9001
```

Use the query when querying a collection by combinable criteria:

```http
GET /api/v1/orders?status=paid&customerId=cus_42
```

If you put every condition into the path:

```text
/orders/status/paid/customer/cus_42/created-after/2026-10-01
```

then adding criteria or changing their order becomes unwieldy. A query is usually a better fit:

```text
/orders?status=paid&customerId=cus_42&createdAfter=2026-10-01
```

This convention also keeps the path stable when extending pagination and sorting:

```text
/orders?status=paid&sort=createdAt,desc&page=0&size=20
```

Query parameter names, data types, sort order, time zones, and page numbering must be defined in a dedicated contract. For example, `page=0` above is just the sample API's choice, not a universal HTTP rule.

A sub-collection like `/customers/{customerId}/orders` and a filtered collection like `/orders?customerId=...` do not have to share identical behavior in every detail. If both are provided, clearly document data scope, permissions, and response structure so clients do not guess.

## 7. Conventions for IDs, Slugs, and Special Segments

### 7.1. Treat IDs as Opaque Values on the Client Side

Examples:

```text
/orders/ord_9001
/products/prd_284
/customers/550e8400-e29b-41d4-a716-446655440000
```

Clients should store and send back IDs according to the contract, without inferring business rules from individual characters unless the API publishes such rules. Avoid forcing clients to parse prefixes to determine status, region, or account type.

Integers, UUIDs, or another identifier format can be used. What must be defined clearly is:

- Whether the ID is globally unique or scoped to a parent resource.
- Whether the ID is case-sensitive.
- Whether the ID remains stable throughout the resource's lifecycle.
- Which formats are accepted and which values are rejected.

Do not put tokens, passwords, or secrets in the path. URIs can appear in logs, access histories, and monitoring tools. Regardless of the ID type, the server must still enforce access permissions.

### 7.2. Human-Readable Slugs Need a Stability Policy

Slugs can make URIs easy to recognize:

```text
/articles/thiet-ke-uri-rest
```

However, article titles can change. If a slug is part of the identifier, the contract must decide:

- Whether the slug changes when the title changes.
- Within what scope the slug is unique.
- Whether old addresses are preserved, redirected, or reported as no longer existing.
- Whether clients should store a stable ID or store links returned by the API.

For operational resources such as orders, a stable ID is usually easier to manage than using a display name as the address. For public content, slugs can be useful if the system manages old links properly.

### 7.3. Encode Individual Segment Values Properly

Do not concatenate raw user input directly into a path:

```text
/products/ + externalCode
```

If `externalCode` contains `/`, `?`, `#`, or characters requiring encoding, the URI structure can break. Use an appropriate URI builder and specify the allowed character set for IDs clearly.

Encoding `/` within a segment can also be handled differently by proxies or routers. A simple ID contract without path separators is usually easier to implement. Do not silently replace characters or decode multiple times to force an invalid ID to look valid.

In the example contract, IDs like `ord_9001` and `item_4` avoid these separator characters. Underscores inside **ID values** do not contradict the hyphen convention for **fixed segment names**.

### 7.4. Reserve Special Names When Needed

Consider two routes:

```text
/orders/{orderId}
/orders/search
```

If the string `search` is also allowed as an `orderId`, the contract can become ambiguous. A router may have its own precedence rules, but clients still need a clear, predictable design.

For ordinary search, prefer querying the collection:

```text
/orders?query=invoice-2026
```

If a dedicated search endpoint is needed, specify reserved names, constrain the ID format, and test how the router resolves routes. Do not blindly treat a regex or framework precedence rule as a complete solution for contract design.

## 8. One Canonical Address and Normalization Policy

### 8.1. Be Consistent with Trailing `/`

Pick one canonical form, for example without a trailing `/`:

```text
/orders
/orders/ord_9001
```

Do not assume the following pairs are always equivalent:

```text
/orders
/orders/
```

Depending on the server and routing configuration, they may be handled differently. If an alternate form is supported, define a clear policy: accept, redirect, or reject. Test behavior across both the gateway and the application, especially for requests with bodies.

Do not add redirects mechanically for all methods. If the contract chooses redirects, the status code and method/body preservation behavior must match supported clients.

### 8.2. Do Not Append Format Extensions by Habit

For a typical JSON API:

```http
GET /api/v1/orders/ord_9001
Accept: application/json
```

is usually easier to evolve than forcing every resource to carry a `.json` suffix:

```text
/orders/ord_9001.json
```

The `Accept` header describes the representation the client wants; the API should document supported formats. That said, extensions are not forbidden by URI syntax or REST. If the resource genuinely represents a downloadable file, a name with an extension can be meaningful for the product and contract.

The key is separating resource identification from representation selection, then applying the same policy across the entire API.

### 8.3. Limit Unintentional Multiple Equivalent Addresses

For example, if the same order appears at both:

```text
/orders/ord_9001
/customers/cus_42/orders/ord_9001
```

determine which is the canonical address and what role the other plays. Aliases do not automatically share caches or automatically inherit the same authorization rules. They can also fragment logs, monitoring metrics, and documentation.

If the API returns `self` links or a `Location` header upon creation, use the published canonical address. Either an absolute URI or a relative URI reference can be used per the contract; what matters is that clients can resolve it and results are consistent.

### 8.4. Renaming a Path Is a Contract Change

Changing `/order-items` to `/line-items` can break clients even when both names point to the same data and the response is unchanged.

Once an API already has consumers:

1. Assess which clients, docs, SDKs, gateways, and links depend on the old path.
2. Decide on a transition approach aligned with your versioning policy.
3. Announce the new path and any deprecation/sunset timeline.
4. Measure usage before removing the old path.

Do not rename endpoints in bulk merely for cosmetic consistency without a compatibility plan. For new APIs, being consistent from the start is far cheaper than fixing names after integration.

## 9. Complete Convention Set for the Example API

A concise convention backed by concrete examples is easier to follow than a list of slogans.

| Component | Example API convention | Example |
| --- | --- | --- |
| Base path | Use `/api/v1` per chosen versioning policy | `/api/v1/orders` |
| Fixed-name language | English aligned with the domain glossary | `orders`, `customers` |
| Collection | Plural noun | `/orders` |
| Resource in collection | Keep collection name, append ID | `/orders/{orderId}` |
| Singleton | Name describing a single resource in context | `/orders/{orderId}/billing-address` |
| Casing and separator | Lowercase, hyphens for multi-word names | `/payment-methods` |
| Path variable in contract | Meaningful name, camelCase | `{customerId}`, `{orderId}` |
| ID value | Follow ID format, do not alter casing | `ord_9001` |
| Nested relationship | Add parent context when needed for ID or contract | `/orders/{orderId}/items/{itemId}` |
| Filtering and pagination | Collection query | `/orders?status=paid&page=0&size=20` |
| Trailing `/` | Omitted in canonical URIs | `/orders`, do not also publish `/orders/` |
| Representation | Published via media-type contract | `Accept: application/json` |
| Alias | Intentional and canonical address identified | `Location` points to `/orders/{orderId}` |

### 9.1. Applying the Conventions to an Endpoint Group

Suppose the application needs to: list orders, create an order, view details, read line items, read the billing address, and create a cancellation request.

```http
GET   /api/v1/orders
POST  /api/v1/orders
GET   /api/v1/orders/{orderId}
GET   /api/v1/orders/{orderId}/items
GET   /api/v1/orders/{orderId}/items/{itemId}
GET   /api/v1/orders/{orderId}/billing-address
POST  /api/v1/orders/{orderId}/cancellations
```

Here, `{itemId}` is interpreted within the scope of an order. `billing-address` is a singleton. `cancellations` is a collection of cancellation requests with its own lifecycle, not an arbitrary substitute name for deleting an order.

From these paths, clients can predict the overall structure. However, they must still read the contract for request bodies, responses, HTTP statuses, cancellation conditions, and access permissions.

## 10. Java/Spring Example: Keeping Paths Consistent in a Controller

The example below illustrates a collection create operation and a single-resource read operation. This is a skeleton for a Spring MVC application supporting Java records; the application must provide a bean implementing `OrderService`, handle authentication, and perform validation per the actual contract.

```java
package example.orders;

import java.net.URI;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(@PathVariable("orderId") String orderId) {
        return orderService.findVisibleToCurrentUser(orderId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));
    }

    @PostMapping
    public ResponseEntity<OrderView> createOrder(
            @RequestBody CreateOrderRequest request) {
        OrderView created = orderService.createForCurrentUser(request);

        URI location = ServletUriComponentsBuilder
            .fromCurrentRequestUri()
            .path("/{orderId}")
            .buildAndExpand(created.id())
            .encode()
            .toUri();

        return ResponseEntity.created(location).body(created);
    }

    public record CreateOrderRequest(String customerId) {}

    public record OrderView(String id, String status) {}

    public interface OrderService {
        Optional<OrderView> findVisibleToCurrentUser(String orderId);
        OrderView createForCurrentUser(CreateOrderRequest request);
    }
}
```

Choices directly tied to URI design:

- The controller maps the collection at `/api/v1/orders`, rather than using `/createOrder` or `/getOrder` as routes.
- `GET /api/v1/orders/{orderId}` and `POST /api/v1/orders` share the same resource name.
- The `orderId` name in the annotation matches the path placeholder.
- `Location` after creation points to the canonical address of the newly created order.
- The URI builder accepts the ID as a value, avoiding URL construction via string concatenation.

The `customerId` field in the request does not prove the caller is allowed to create an order for that customer. The service implementation must verify permissions before processing. Similarly, `findVisibleToCurrentUser` expresses the requirement to filter by authorization; the method name alone does not enforce security.

When the application runs behind a reverse proxy, building absolute URIs from the request requires trusted configuration and proper forwarded-header handling matching the infrastructure. Otherwise, `Location` may carry a host or scheme that does not match the public address. That is a deployment requirement to verify alongside path naming conventions.

### 10.1. Keep Path Names in OpenAPI Aligned with Code

The following YAML snippet is an excerpt of an OpenAPI document, not a complete specification:

```yaml
paths:
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Retrieve an order that the caller is permitted to read
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
          description: Stable identifier of the order
      responses:
        '200':
          description: Order returned
        '404':
          description: Order not found within access scope
```

Having a verb in `operationId: getOrder` is normal: this is the operation name in documentation or SDKs, not the resource name in the path. You do not need to force Java method names and path names into the same form.

The `{orderId}` placeholder must match the parameter `name: orderId`. A document using `{id}` in the path while declaring `name: orderId` creates an inconsistent contract even if the controller runs.

## 11. Turning an Inconsistent Design into a Clear Contract

Suppose a team proposes the following new endpoints:

```text
GET  /getAllOrders
GET  /Order/{id}
POST /orders/create
GET  /customer/{customerId}/orderList
GET  /orders/{id}/order_items
POST /orders/{id}/delete
```

Before renaming, ask whether the last operation truly means deleting data or creating a cancellation request. After confirming the model, a conversion table for an **API currently in design, not yet released** could be:

| Initial proposal | Unified contract | Explanation |
| --- | --- | --- |
| `GET /getAllOrders` | `GET /orders` | Collection, without promising to return every record at once |
| `GET /Order/{id}` | `GET /orders/{orderId}` | Lowercase, plural, descriptive variable name |
| `POST /orders/create` | `POST /orders` | Use the HTTP method and creation contract |
| `GET /customer/{customerId}/orderList` | `GET /customers/{customerId}/orders` | Both parent resource and child collection consistently plural |
| `GET /orders/{id}/order_items` | `GET /orders/{orderId}/items` | Remove redundant `order`, use concise relationship name |
| `POST /orders/{id}/delete` | `POST /orders/{orderId}/cancellations` if business meaning is cancellation request | Fix the model to match real intent, not just swap verbs |

If the last operation truly deletes the resource and the system allows deletion, one option is `DELETE /orders/{orderId}` with clearly defined conditions and responses. Never turn cancellation into deletion merely to achieve a symmetrical CRUD table.

If the initial endpoints have already been released, the table above is a target design for new work; it does not permit deleting old routes immediately. Apply the compatibility policy outlined earlier.

## 12. Common Mistakes and How to Spot Them

### 12.1. Using One Generic Path for All Operations

```http
POST /api
Content-Type: application/json

{
  "action": "getOrder",
  "id": "ord_9001"
}
```

This style of contract may belong to an intentional RPC choice, but it does not express resources through URIs like the API being studied here. Clients and observability tools must inspect the body to know which operation is occurring. For reading an order in the current design, `GET /orders/{orderId}` expresses it directly.

### 12.2. Turning Statuses into Multiple Fixed Paths

```text
/paid-orders
/unpaid-orders
/cancelled-orders
```

If these are just three filters on the same orders collection, consider:

```text
/orders?status=paid
/orders?status=unpaid
/orders?status=cancelled
```

Conversely, if a "fulfillment queue" is a resource with its own permissions and lifecycle, a collection such as `/fulfillment-tasks` can have a valid reason to exist. Do not decide solely because two responses currently contain orders.

### 12.3. Exposing Implementation Details in Public Addresses

```text
/v2/order-table
/orders-jpa
/spring-order-service/get
```

These names couple clients to internal technology or structure. Switching ORMs or splitting a service should not force clients to change URIs when the resource's meaning has not changed.

### 12.4. Assuming Deep Nesting Makes Security Stronger

A long path containing `organizationId`, `customerId`, and `orderId` offers no protection if the backend ignores the relationship and permissions. Keep the contexts that are needed, then validate them in the responsible processing layer.

### 12.5. Over-Normalizing Path Values

Lowercasing every character, stripping punctuation, or decoding multiple times can turn one ID into another ID. Only normalize components permitted by the contract, and keep fixed route names distinct from identifier data.

## 13. Self-Review Before Implementation

When reviewing a group of endpoints, answer these questions:

1. **What is the resource?** Can someone outside the team understand the names without knowing table names or class names?
2. **Do the collection and single resource share the same convention?** For example, `/orders` paired with `/orders/{orderId}`.
3. **Is a singleton truly a single object in that context?** If there are multiple addresses, why name it `/address`?
4. **Do multi-word names use the same style?** Check lowercase, hyphens, and the glossary.
5. **Does every nested level have a reason?** Is parent context needed for identification or the contract?
6. **Are filter criteria bloating the path?** Would a query be clearer?
7. **Do IDs have a stable contract?** Are scope, case sensitivity, and allowed characters specified?
8. **What is the canonical address?** Do `Location`, returned links, and documentation use the same form?
9. **Do paths match code and OpenAPI?** Especially placeholders and path parameter names.
10. **Are relationships in the path checked during handling?** Test the case where a child ID belongs to a different parent.
11. **Will new names break existing clients?** If so, what is the transition plan?

This checklist is for self-reviewing URI design; it does not replace full functional testing, security testing, or formal review of the documentation.

## 14. Practice Exercises

### Exercise 1: Standardize Names and Explain Choices

Redesign the following unreleased endpoint group:

```text
GET  /GetProducts
GET  /product/{id}
POST /createProduct
GET  /products/{id}/ProductReviews
GET  /products/category/books/status/active
```

Requirements:

- Use one convention for collections and single resources.
- Separate fixed segment names from path variable names.
- Preserve product context for the reviews collection.
- Move combinable filter criteria into the query.

One reference solution:

```text
GET  /products
GET  /products/{productId}
POST /products
GET  /products/{productId}/reviews
GET  /products?category=books&status=active
```

The key point to explain is why `/products/{productId}/reviews` is kept: the reviews collection is being accessed in the context of a product. If an address for an individual review is needed, first determine whether `reviewId` is globally unique or only unique within a product.

### Exercise 2: Choose the Nesting Level

The system has a globally unique `orderId`. Each line item uses a sequence number that is unique only within its order. Choose URIs for:

1. A single order.
2. The list of line items for that order.
3. Line item `3` of that order.

Reference solution:

```text
/orders/ord_9001
/orders/ord_9001/items
/orders/ord_9001/items/3
```

The last one cannot be shortened to `/items/3` unless the system has another globally unique identifier for line items.

### Exercise 3: Distinguish Collection and Singleton

A customer stores multiple shipping addresses; each order stores a single snapshot of the billing address at purchase time. Name the paths for both types of data.

Reference solution:

```text
/customers/{customerId}/shipping-addresses
/orders/{orderId}/billing-address
```

Explain why one is a collection and the other is a singleton. Also note that an order's address snapshot is not necessarily the same resource as the current address in the customer profile.

### Exercise 4: Model a Cancellation Operation

Business requirements state that the requester, reason, timestamp, and approval outcome of an order cancellation must be stored. Propose paths and describe the target resource.

Reference solution:

```text
POST /orders/{orderId}/cancellations
GET  /orders/{orderId}/cancellations/{cancellationId}
```

The target resource is a cancellation request with its own lifecycle. Paths are only part of the design: the contract must still define who is authorized to create the request, response statuses, and how client retries are handled.

## 15. Takeaways

A good path helps the reader identify **which resource type is being referenced, whether it is an item or a collection, and within what scope**. Start from the domain model, prefer nouns, then standardize plurals, naming style, relationship structure, and canonical addresses.

For the example API, the design backbone is:

```text
/orders
/orders/{orderId}
/orders/{orderId}/items
/orders/{orderId}/items/{itemId}
```

Consistency lets clients learn one convention and apply it across many endpoints. The value of conventions lies in a clear, stable contract paired with well-defined HTTP methods, access control, and data schemas.
