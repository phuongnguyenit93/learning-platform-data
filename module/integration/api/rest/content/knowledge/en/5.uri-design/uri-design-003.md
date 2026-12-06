# Nested Resources and Depth Limits

## Lesson Objectives

In the **URI Design** chapter of the **INTEGRATION_API_REST** module, this lesson helps you design paths that accurately reflect relationships between resources while keeping the API contract understandable and stable. After this lesson, you will be able to:

- Distinguish an ownership relationship from a general association between two resources.
- Decide when to use nested URIs, standalone URIs, or query parameters.
- Set appropriate depth limits instead of copying the entire database schema into paths.
- Verify parent–child relationships and access permissions when implementing in Java/Spring or an equivalent stack.

## 1. What Do Nested URIs Express?

Suppose a sales system has customers and orders. We can expose the URIs:

```http
GET /customers/cus-17
GET /customers/cus-17/orders
GET /orders/ord-900
```

`/customers/cus-17/orders` represents an orders collection scoped to customer `cus-17`. The path helps the caller understand the collection's context before reading detailed documentation.

A nested URI for a specific item can be:

```http
GET /customers/cus-17/orders/ord-900
```

When supporting this path, the contract must require both conditions simultaneously: the order has identifier `ord-900` and the order belongs to customer `cus-17`. The server must not ignore `cus-17` and return any order with code `ord-900`.

A path with `/` separators only provides syntactic structure. Business semantics such as ownership, lifecycle, access permissions, or cascading deletes must be explicitly defined by the API; they do not appear automatically just because URIs are nested.

### Ownership vs. Association Relationships

| Relationship | Characteristics to consider | Typically suitable design |
| --- | --- | --- |
| Order – line item | Line items are only meaningful within an order; line numbers may be unique only within that order | `/orders/{orderId}/items/{itemNo}` |
| Customer – order | Orders typically have their own identifier; need independent lookup, payment, and tracking | `/orders/{orderId}` and `/customers/{customerId}/orders` |
| Group – user | A user can belong to multiple groups; users still exist independently | `/groups/{groupId}/members` or a membership resource |
| Product – supplier | Can be many-to-many; each side has its own lifecycle | Standalone URIs and link-based querying |

The choices above are examples based on business assumptions, not rules for every system. If a "line item" in practice has an independent lifecycle for fulfillment handling, you need to re-evaluate that resource model.

## 2. When Should Resources Be Nested?

### 2.1. The Child Resource's Identifier Only Has Meaning Within the Parent

A line item with sequence number `3` can appear in many orders. In that case, only the pair `(orderId, itemNo)` uniquely identifies the line item:

```http
GET /orders/ord-900/items/3
GET /orders/ord-901/items/3
```

These two URIs point to two different resources. Without a global identifier for line items, `/items/3` lacks sufficient context.

For this type of identifier, a nested URI is a natural way to express it. The server must query using both values, for example:

```sql
SELECT order_id, item_no, product_id, quantity
FROM order_items
WHERE order_id = :orderId
  AND item_no = :itemNo;
```

This query illustrates how the parent–child relationship is matched. Checking permission to read the order remains a separate step the application must perform.

### 2.2. A Parent-Scoped Subset Is a Common Access Pattern

A UI with a customer detail screen and their list of orders can use:

```http
GET /customers/cus-17/orders?status=PAID&limit=20
```

Here, `customerId` defines the collection scope; `status` filters further within that scope; `limit` controls page size. Every filter must combine with the customer scope, never replace or broaden it.

Nesting a collection does not force nesting the URI of every item. The response can provide links to the standalone URI of each order:

```json
{
  "items": [
    {
      "id": "ord-900",
      "status": "PAID",
      "links": {
        "self": "/orders/ord-900",
        "customer": "/customers/cus-17"
      }
    }
  ],
  "nextCursor": null
}
```

The `links` and `nextCursor` fields here are conventions of the sample API. They must be documented in the data contract so clients know how to use them.

### 2.3. Resource Creation Needs Parent Context

Example:

```http
POST /orders/ord-900/items
Content-Type: application/json

{
  "productId": "prd-42",
  "quantity": 2
}
```

`orderId` is already in the path, so the body does not need to repeat this information. If `orderId` is still accepted in the body for a compatibility requirement, the contract must specify how mismatches between the two values are handled; never silently pick one arbitrarily.

Upon successfully creating line item number `3`, the API can return:

```http
HTTP/1.1 201 Created
Location: /orders/ord-900/items/3
Content-Type: application/json

{
  "orderId": "ord-900",
  "itemNo": 3,
  "productId": "prd-42",
  "quantity": 2
}
```

Choosing a nested URI does not automatically determine the idempotency of the creation operation. If the client resends the same `POST` request, the API must have a separate duplicate-prevention contract when business rules require it.

## 3. When Should Standalone URIs Be Used?

A resource with a global identifier and multiple entry points usually fits a standalone URI well:

```http
GET /orders/ord-900
GET /orders?customerId=cus-17
GET /orders?status=PAID
```

An order might be accessed from a customer screen, an operations screen, or a payment flow. Forcing every client to carry `customerId` just to read a global `orderId` can introduce unnecessary coupling.

Standalone URIs are especially helpful when:

- The resource is linked from multiple different resource types.
- The parent relationship can change during the resource's lifecycle.
- The system needs to search across multiple parents within the caller's permitted scope.
- Clients typically know the child resource's identifier directly.

For example, a task may move between projects. The URI `/tasks/tsk-900` stays usable after the move, whereas `/projects/prj-42/tasks/tsk-900` tied to the old project requires its own handling policy.

This stability depends on the identification model. If a task ID is only unique per project, you cannot simply drop `projectId` from the URI without introducing a sufficiently unique identifier.

## 4. Depth Limits: Count Relationships, Not Just `/` Characters

Look at the following path:

```text
/organizations/org-17/projects/prj-42/tasks/tsk-900/comments/cmt-8/attachments/att-6
```

It traverses the chain organization → project → task → comment → attachment. With organization as the root resource, this path has four levels of child relationships.

In this lesson, **one nesting level** is one parent–child relationship added to the resource path. Prefixes such as `/api` or `/v1` do not count toward the number of business relationship levels:

| URI | Relationship levels counted this way |
| --- | --- |
| `/api/v1/orders/ord-900` | 0 |
| `/api/v1/orders/ord-900/items/3` | 1 |
| `/api/v1/projects/prj-42/tasks/tsk-900/comments` | 2 |

HTTP does not mandate that REST APIs have at most two nesting levels. That is a team design guideline, not a protocol limitation. URI length limits supported by servers or proxies are also a separate issue from the number of business relationships in the path.

A pragmatic convention for new APIs is:

- Prefer standalone URIs or one parent–child level.
- Accept two levels when each parent identifier is genuinely needed and can be clearly justified.
- Before adding a third level, reconsider the identification model, navigation needs, and whether filters or links can be used instead.

### Why Does Excessive Nesting Cause Problems?

**Clients must know too many identifiers.** To download an attachment, the client has to gather organization, project, task, and comment IDs even when `att-6` is already unique.

**Ancestor relationships can change.** Moving a task to another project alters the entire chain of related paths if the API treats the full chain as the primary identifier.

**Consistency checks become more complex.** The server must verify that the project belongs to the organization, the task belongs to the project, the comment belongs to the task, and the attachment belongs to the comment. Checking only the final resource does not satisfy the path's contract.

**Contracts and testing bloat.** Multiple parents introduce extra cases for non-existence, mismatched relationships, insufficient permissions, and relationship changes mid-request.

**Easy to confuse the API model with a table schema.** A chain of foreign keys in a database does not have to become a chain of segments in a URI.

Deep paths do not inherently make database queries slower. Performance depends on queries, indexes, service call counts, and how authorization is checked. The primary design issue is coupling and contract complexity.

## 5. Three Ways to Shorten URIs Without Losing Semantics

### 5.1. Keep Primary URIs Stable and Use Links for Navigation

If tasks, comments, and attachments all have global identifiers, we can choose:

```http
GET /tasks/tsk-900
GET /comments/cmt-8
GET /attachments/att-6
```

Each representation returns links to related resources:

```json
{
  "id": "cmt-8",
  "taskId": "tsk-900",
  "text": "Add deployment documentation",
  "links": {
    "self": "/comments/cmt-8",
    "task": "/tasks/tsk-900",
    "attachments": "/comments/cmt-8/attachments"
  }
}
```

Clients can navigate via links without assembling the full ancestor tree themselves. Resources still have business relationships even if the primary URI does not encode all of them.

### 5.2. Use Query Parameters to Query Collections

The following queries can serve different needs:

```http
GET /tasks?projectId=prj-42&status=OPEN
GET /comments?taskId=tsk-900
GET /attachments?commentId=cmt-8
```

Query parameters fit search and filter criteria well. The API must document data types, combination rules, pagination, and the dataset the caller is authorized to view.

Note: omitting `projectId` from the query must never expose tasks outside the caller's permissions. The security scope must be established by the server, regardless of whether the client sends a filter.

Both `/projects/{projectId}/tasks` and `/tasks?projectId={projectId}` can be reasonable. They do not have to behave identically when the project does not exist:

| Scenario | Possible contract choice |
| --- | --- |
| `/projects/prj-42/tasks`, project exists but has no matching tasks | `200 OK` with an empty collection |
| `/projects/prj-missing/tasks`, project does not exist | `404 Not Found` if the API requires the parent to exist |
| `/tasks?projectId=prj-missing`, valid filter with no matching data | `200 OK` with an empty collection if the filter is treated as a search condition |
| Query with malformed value | `400 Bad Request` per the validation contract |

An API may choose to validate existence on a filter and return a different error; what matters is publishing a consistent convention. For unauthorized resources, continue applying the chosen existence-hiding or insufficient-permission policy.

### 5.3. Turn Many-to-Many Relationships into Resources When Needed

Suppose users join multiple groups, and membership carries a `role`, `joinedAt`, status, or approval workflow. That relationship can become a membership resource:

```http
POST /groups/grp-7/memberships
GET /groups/grp-7/memberships
GET /memberships/mem-81
```

Membership representation:

```json
{
  "id": "mem-81",
  "groupId": "grp-7",
  "userId": "usr-23",
  "role": "EDITOR",
  "joinedAt": "2026-01-15T08:00:00Z"
}
```

`DELETE /memberships/mem-81` can be defined as ending the membership relationship; it does not mean deleting user `usr-23`. The contract must clearly distinguish deleting a relationship from deleting one of the endpoints of the relationship.

If a membership has no separate identifier and `(groupId, userId)` is already unique, `/groups/{groupId}/members/{userId}` can also be a suitable choice. Do not create an extra resource solely to shave one segment off a URI.

## 6. Choose a Canonical URI and Handle Secondary Paths

An API may need both:

```http
GET /customers/cus-17/orders/ord-900
GET /orders/ord-900
```

If both URIs return representations of the same order, choose a canonical URI to use consistently in `self`, `Location` upon resource creation, and API documentation. For example, pick `/orders/{orderId}` as the canonical URI, while the path under customer serves as a contextual access path.

Implementation options include:

1. Support only standalone item URIs, using nested URIs for collections.
2. Support both while sharing business logic and publishing the canonical URI.
3. Use redirects for secondary URIs if the client ecosystem supports them and method semantics are handled properly.

Do not automatically forward every method via redirects without verifying client behavior. Redirecting a `GET` versus forwarding a write request must be evaluated against the corresponding HTTP contract.

Caching must also be considered: multiple paths for the same content can create multiple cache entries. Choosing a canonical URI helps reduce duplicate access paths; it does not automatically make caches treat two URIs as the same resource. For personal data, cache policies must also account for authentication and sharing scope.

If a resource changes parents, define how the old URI behaves. For example, after a task moves projects, `/tasks/tsk-900` can stay unchanged; `/projects/prj-old/tasks/tsk-900` no longer matches the relationship and must follow the published policy rather than continuing to return data simply because `taskId` still exists.

## 7. Verifying Parent–Child Relationships and Access Control

Consider the request:

```http
GET /customers/cus-17/orders/ord-901
```

If `ord-901` belongs to `cus-99`, the server must not return it under `cus-17`'s path.

A clear processing order is:

1. Authenticate the caller per the API's mechanism.
2. Validate the format of path parameters.
3. Verify access permission to the parent context, including the policy for a non-existent parent.
4. Query the child resource strictly within the parent scope.
5. Apply additional permissions on the child resource if business rules require it.
6. Return the representation or error per the contract.

This is a logical flow; each step does not have to be a separate query. Existence, tenant, relationship, and permission conditions can be combined in an appropriate query or policy.

### Nesting URIs Does Not Prevent Unauthorized Access

A caller can swap `customerId`, `orderId`, or both at once. Hard-to-guess UUIDs do not replace permission checks either. The server must bind the caller to their permitted scope and bind the child resource to the requested parent.

Especially in multi-tenant systems, `tenantId` in the path is client-supplied input. It must be checked against the caller's permissions; never treat it as proof of authorization.

For collections, pagination, total counts, and cursors must all stay within the permitted scope. If a subsequent page uses a cursor that drops the `customerId` condition, a seemingly proper URI can still leak data.

### Status Codes Must Have Consistent Meanings

| Scenario | Applicable response |
| --- | --- |
| Valid parent, child exists with matching relationship, caller authorized | `200 OK` for a successful read |
| Valid parent, collection has no matching items | `200 OK` with an empty collection |
| Child does not exist under the requested parent | `404 Not Found` |
| Caller is authenticated but lacks permission | `403 Forbidden`, or `404 Not Found` per an existence-hiding policy |
| Malformed path parameter | `400 Bad Request` per the validation contract |

If the API uses authentication, requests with missing or invalid credentials are typically handled with `401 Unauthorized` along with a challenge matching that scheme. How URIs are organized does not change the fundamental meanings of status codes.

When choosing to hide existence with `404`, apply the policy consistently across related access paths and avoid putting sensitive details in error bodies.

## 8. Java/Spring Example: Child Identification Scoped by Parent

The following example illustrates reading a line item. Assuming line numbers are unique only within each order, the item URI is `/orders/{orderId}/items/{itemNo}`.

Components are separated to make responsibilities clear:

```java
import java.util.Optional;

record OrderItemView(
        String orderId,
        int itemNo,
        String productId,
        int quantity
) {}

interface OrderAccess {
    // Verify that the order exists and the current caller may read it.
    // If the application uses tenants, verify tenant scope here as well.
    void requireReadableOrder(String orderId);
}

interface OrderItemQuery {
    Optional<OrderItemView> findByOrderIdAndItemNo(
            String orderId,
            int itemNo
    );
}
```

The service preserves both identification conditions:

```java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class OrderItemService {
    private final OrderAccess orderAccess;
    private final OrderItemQuery itemQuery;

    OrderItemService(OrderAccess orderAccess, OrderItemQuery itemQuery) {
        this.orderAccess = orderAccess;
        this.itemQuery = itemQuery;
    }

    OrderItemView getItem(String orderId, int itemNo) {
        if (orderId.isBlank() || itemNo < 1) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Invalid order item identifier"
            );
        }

        orderAccess.requireReadableOrder(orderId);

        return itemQuery.findByOrderIdAndItemNo(orderId, itemNo)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Order item not found"
                ));
    }
}
```

The controller maps the URI contract directly:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders/{orderId}/items")
class OrderItemController {
    private final OrderItemService service;

    OrderItemController(OrderItemService service) {
        this.service = service;
    }

    @GetMapping("/{itemNo}")
    OrderItemView getItem(
            @PathVariable("orderId") String orderId,
            @PathVariable("itemNo") int itemNo
    ) {
        return service.getItem(orderId, itemNo);
    }
}
```

These snippets use Java syntax supporting `record` and are illustrative components, not a standalone runnable application. Implementations for the two interfaces, authentication configuration, and standardized API error bodies must be added. If individual line items have separate access policies, those permission checks must also be added before returning data.

Do not replace the query call with `findByItemNo(itemNo)`: line number `3` is not globally unique. Nor should you call `findById(childId)` and ignore the path relationship when designing a child type that happens to have a global identifier.

If ownership or permissions can change concurrently with a read request, permission checks and data retrieval need an appropriate consistency strategy, such as a query incorporating the permission scope or an appropriate transaction boundary. URI depth does not solve this concurrency issue.

## 9. What Should OpenAPI Contracts and Tests Capture?

OpenAPI does more than list variable names in the path. Descriptions must state the identification scope and required relationships between variables:

```yaml
paths:
  /orders/{orderId}/items/{itemNo}:
    get:
      operationId: getOrderItem
      summary: Read a line item in an order
      description: >-
        itemNo is unique only within the scope of orderId.
        The caller must be authorized to read the order.
        Returns 404 if the line item is not found in the requested order.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: itemNo
          in: path
          required: true
          schema:
            type: integer
            minimum: 1
      responses:
        '200':
          description: Line item belonging to the requested order
        '400':
          description: Invalid identifier
        '404':
          description: Resource not found per API policy
```

This is an excerpt describing a single operation, not a complete OpenAPI document. When finalizing the contract, add response schemas, error schemas, security schemes, and status codes matching the chosen policy.

Key test scenarios:

| Data and action | Expected outcome to verify |
| --- | --- |
| Order `ord-900` has item `3`, caller authorized | Returns the exact item belonging to `ord-900` |
| Order `ord-901` also has item `3` | Both requests return their respective items without mixing data |
| Item exists only in another order | Does not erroneously return the item through the requested order |
| Caller lacks permission to read the order | Does not return line-item content |
| `itemNo=0` or `itemNo=abc` | Handles format or range errors per the contract |
| Collection of an existing order with no items yet | Returns an empty collection per convention |
| Fetching the next page of a collection | Preserves order scope and access permissions |
| Both canonical and secondary URIs exist for a resource | Access policies and business data remain consistent |

Testing mismatched parent–child relationships is especially important when the child has a global identifier: an implementation that queries only by child ID can easily succeed even when the parent in the path does not match.

## 10. Process for Choosing Paths for a New Relationship

When adding a resource, follow these steps in order:

1. **Identify the resource and its identifier.** Does the child have a global code or is it unique only within the parent?
2. **Determine the meaning of the relationship.** Is it mandatory ownership, a navigation context, or a many-to-many link?
3. **Examine the lifecycle.** Can the child change parents, belong to multiple parents, or outlive a deleted parent?
4. **List access patterns.** Do clients typically read via the parent, via the child ID, or search across multiple parents?
5. **Choose the canonical URI.** Include enough context for identification, preferring a stable path.
6. **Add needed collections and filters.** Do not include every ancestor solely to mirror internal data structures.
7. **Check depth and permissions.** Every parent in the path must have a justification and be validated for its intended meaning.
8. **Document the contract.** Describe relationships, error codes, pagination, links, and behavior when changing parents.

Applied to a task management system with global IDs:

| Need | Proposed URI | Reason |
| --- | --- | --- |
| Read a specific task | `/tasks/{taskId}` | Keeps identifier stable when a task moves projects |
| List tasks of a project | `/projects/{projectId}/tasks` | Collection with clear project context |
| Search tasks by multiple criteria | `/tasks?projectId={projectId}&status=OPEN` | Supports combined filters on the viewable collection |
| List comments of a task | `/tasks/{taskId}/comments` | One relationship level suffices for navigation |
| Read an attachment with a global ID | `/attachments/{attachmentId}` | No need for all ancestors to identify the attachment |

## 11. Practice Exercise

You have the model `organization → project → task → comment`, with these assumptions:

- A project belongs to only one organization.
- A task has a global ID and can move between projects within the same organization.
- A comment has a global ID and belongs to one task.
- Callers may only view data within organizations for which they are authorized.

Design URIs for reading a task, listing tasks in a project, reading a comment, and listing comments on a task. Then describe how the server handles a request with a valid `taskId` but the wrong `projectId`.

One solution is to choose `/tasks/{taskId}` and `/comments/{commentId}` as canonical URIs, while providing `/projects/{projectId}/tasks` and `/tasks/{taskId}/comments` for collection navigation. If `/projects/{projectId}/tasks/{taskId}` is still supported, the server must verify that the task belongs to that project and that the caller has permission within the relevant organization.

After a task moves projects, the task's canonical URI stays the same. The old project's collection no longer contains the task; the new project's collection can include the task according to active filters and permissions. Caches or data already loaded on clients need a corresponding update policy.

The principle to protect in design is: **URIs carry the context needed for identification and navigation, while the server is responsible for verifying relationships, access control, and data consistency.**
