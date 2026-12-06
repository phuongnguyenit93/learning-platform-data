# Canonical URIs and Multiple Paths Referencing the Same Resource

In a REST API, an order can appear in multiple places: the system-wide orders list, a customer's orders list, search results by business code, or a link from an invoice. Those different ways of reaching it do not necessarily create different orders. They can all lead to a single resource with the same identity.

The design problem is helping clients recognize that identity while preserving the exact meaning of each path. Without clear conventions, clients easily store duplicate data, caches become fragmented, links vary by screen, and access control diverges across endpoints.

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on choosing a canonical URI, publishing alternative paths, and keeping HTTP contracts consistent. Examples use an order management API and include illustrative Java/Spring implementations.

## 1. Distinguish Resource, URI, and Representation

Three concepts must be separated clearly:

- **Resource** is the object or concept managed by the API, such as the order identified by `ord_42`.
- **URI** is the address a client uses to reference or interact with the resource.
- **Representation** is the data sent over HTTP, such as JSON containing the order code, status, and links.

One resource can have multiple URIs. Conversely, you cannot simply look at two similar-looking URI strings and conclude they share the same semantics.

Examples:

```text
/api/orders/ord_42
/api/customers/cus_7/orders/ord_42
/api/orders/by-number/SO-2026-0042
```

An API can define all three paths as leading to order `ord_42`:

1. The first path looks up directly by technical identifier.
2. The second path looks up within customer `cus_7`'s scope.
3. The third path resolves from a business code.

That must be part of the API contract. Two endpoints reading the same database row can still represent different resources if they have different lifecycles, permissions, or business meanings. For instance, `/orders/ord_42` and `/invoices/inv_19` may share amount data yet remain distinct order and invoice resources.

A **canonical URI** in this lesson is the URI the API selects as the preferred reference address for a resource within a defined contract scope. This is a design decision; HTTP does not automatically choose a canonical URI for your application, nor does it require every resource to have exactly one URI.

## 2. Choose a Canonical URI Based on a Stable Identifier

Suppose the API chooses:

```text
/api/orders/ord_42
```

as the order's canonical URI. Clients can use this URI to store links, reopen the order, or deduplicate results gathered from multiple queries.

A good canonical URI generally satisfies these criteria:

| Criterion | Practical meaning |
| --- | --- |
| Stable identifier | Changing display names or order status does not alter the address. |
| Clear scope | The identifier is interpreted within the proper tenant or resource space. |
| Low coupling to internal structure | Changing database tables, services, or storage partitions does not force clients to change links. |
| Published consistently | Responses, links, and documentation follow the same URI generation rule. |
| Compatibility policy | When an address must change, the API defines how old URIs are supported. |

An identifier like `ord_42` only illustrates a technical identifier. A canonical identifier can be a UUID or a business code if that code is genuinely unique and stable within the committed scope. You do not need to replace every business identifier with a UUID; evaluate its mutability, reuse, and collision potential.

### Include the Parent Resource in the URI When It Belongs to the Identification Scope

If order numbers are unique only within each tenant, the canonical URI can be:

```text
/api/tenants/ten_a/orders/42
```

Here, `ten_a` is part of the identification scope. Dropping it to `/api/orders/42` can make the address ambiguous.

Conversely, if `ord_42` is globally unique and the customer is merely a mutable relationship, picking `/api/customers/cus_7/orders/ord_42` as the canonical URI ties the order's address to that relationship. If the relationship changes, the API must handle old links.

URI brevity does not determine correctness. Choose a structure that reflects identification scope and resource lifecycle.

## 3. Not Every Related Path Is an Alias

An **alias** is an alternative address intentionally defined by the API to reference the same resource. Distinguish aliases from collections, queries, child resources, and context-dependent addresses.

| URI | Reasonable interpretation | Automatically an alias for the order? |
| --- | --- | --- |
| `/api/orders/ord_42` | Order by identifier | This is the canonical URI in the example. |
| `/api/customers/cus_7/orders/ord_42` | Order within a customer's scope | Only if the API defines it that way and verifies the relationship. |
| `/api/orders/by-number/SO-2026-0042` | Resolve business code to order | Can be an alias or a lookup endpoint, depending on the contract. |
| `/api/customers/cus_7/orders` | Collection of the customer's orders | No; this is a collection. |
| `/api/orders?customerId=cus_7` | Order query results | No; this is a query result. |
| `/api/orders/ord_42/items` | Collection of the order's line items | No; it has its own semantics. |
| `/api/orders/ord_42?fields=id,status` | A data projection of the order | Must not be assumed interchangeable with the full representation. |
| `/api/me` | Profile of the authenticated caller | Target depends on the caller's identity. |
| `/api/reports/latest` | Report considered latest at access time | Target can change over time. |

### Nested Paths Carry a Condition

For:

```text
/api/customers/cus_7/orders/ord_42
```

the API must verify whether `ord_42` belongs to `cus_7`. If it ignores `cus_7` and looks up solely by `ord_42`, an incorrect path still succeeds. Clients may mistakenly assume the relationship between customer and order was verified.

A clear contract may specify:

- Order exists, caller is authorized, and relationship matches: return data or redirect per policy.
- Order does not belong to the customer named in the path: return `404 Not Found` for that scoped address.
- Caller lacks permission: apply `403` or hide existence with `404` consistently.

Never automatically drop the parent resource check simply because the child identifier alone is enough to query the database.

## 4. Two Distinct Layers of Normalization

### 4.1. URI Syntax Normalization

This resolves syntactic or routing-convention differences, such as an API publishing only one trailing-slash form:

```text
/api/orders/ord_42
/api/orders/ord_42/
```

The API can support both while choosing one canonical form, or accept only one form. Keep behavior consistent across the gateway, router, and link generation.

Some limits to remember:

- Hostnames are case-insensitive, but you cannot infer that all URI components behave the same way.
- Never assume `/Orders/ord_42` equals `/orders/ord_42`; path handling depends on the contract and infrastructure.
- Never arbitrarily decode reserved characters and use the result as a new path. For example, `%2F` can alter segment boundaries if mishandled.
- Never arbitrarily drop query parameters or reorder all query parameters. Repeated parameters, filters, and request signatures may depend on the specified representation.
- Never treat `42` and `042` as the same identifier unless the API defines that rule.

Normalization must be an intentional rule applied consistently across request handling, caching, and signature verification.

### 4.2. Business-Semantic Reference Normalization

This means recognizing URIs with different forms that refer to the same resource:

```text
/api/orders/ord_42
/api/orders/by-number/SO-2026-0042
```

No generic string manipulation can prove this equivalence. The application must resolve the business code, check scope, and identify the target resource.

Therefore, a filter that merely strips slashes or lowercases strings cannot replace a canonical URI policy at the business layer.

## 5. Choosing How to Handle Alternative Addresses

Not every alias needs a redirect. There are three common options:

### 5.1. Return `200 OK` with a Link to the Canonical URI

Example:

```http
GET /api/customers/cus_7/orders/ord_42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache

{
  "id": "ord_42",
  "customerId": "cus_7",
  "status": "CONFIRMED",
  "links": {
    "self": "/api/orders/ord_42"
  }
}
```

The advantage is that the client gets data in a single round trip. In return, the API must keep serializers, authorization, and caching consistent across every path that returns the data.

In this illustrative JSON contract, `links.self` is defined as the resource's canonical link. This structure is an API choice, not a mandatory field for every JSON REST API. If using a hypermedia format with its own rules, follow that format's rules instead of redefining `self`.

If a query produces a compact representation or a dedicated view, describe links to the current view and links to the resource clearly to avoid confusion. Do not label every view as the exact same representation just because they share the same `id`.

### 5.2. Redirect to the Canonical URI

Example of a legacy path with a stable long-term relationship to the new path:

```http
GET /api/order/ord_42 HTTP/1.1
Host: api.example.com
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /api/orders/ord_42
```

The client follows the redirect and retrieves the data at the canonical URI. This centralizes the representation-serving endpoint, but adds a round trip and requires appropriate redirect support in clients.

Do not return `308` merely because a target was found right now. For aliases whose target can change—such as reassignable codes or `/latest` paths—a permanent redirect can cause clients to keep using a stale target.

### 5.3. Support Only One URI

A new API may publish only the canonical URI and return `404` for other paths. This reduces the number of routes to maintain, provided it fits client navigation needs.

A search endpoint can still return links to a resource without becoming an alias for that resource:

```http
GET /api/orders?number=SO-2026-0042 HTTP/1.1
Host: api.example.com
```

```json
{
  "items": [
    {
      "id": "ord_42",
      "number": "SO-2026-0042",
      "links": {
        "self": "/api/orders/ord_42"
      }
    }
  ]
}
```

The response above is a query result with an `items` list, even when only one order matches. Clients should not treat the query URI as the item's canonical address.

## 6. Choosing Redirect Codes by Stability and HTTP Method

| Code | Meaning to remember when designing aliases |
| --- | --- |
| `301 Moved Permanently` | Permanent move; for POST, changing to GET is allowed by HTTP for historical compatibility. |
| `302 Found` | Temporary move; also suffers from clients changing POST to GET. |
| `303 See Other` | Directs the client to another resource to retrieve via GET or HEAD; commonly used after an action. |
| `307 Temporary Redirect` | Temporary move requiring the method to be preserved when clients automatically follow. |
| `308 Permanent Redirect` | Permanent move requiring the method to be preserved when clients automatically follow. |

For read aliases, `307` or `308` expresses method-preservation policy clearly. For write requests, the difference matters even more:

```text
PATCH /api/legacy-orders/ord_42
          |
          | 308 + Location
          v
PATCH /api/orders/ord_42
```

A client conforming to `308` must preserve the method when automatically following redirects, but that does not mean every SDK will auto-follow or can replay the body. Some clients restrict redirects on writes, streaming bodies may not be replayable, and credentials may not be forwarded to another origin.

Therefore, publish redirects for write operations only after verifying client behavior and retry policies. An API may choose to support aliases only for `GET`/`HEAD`, while allowing writes only at the canonical URI. If a known method is not allowed at an address, a `405 Method Not Allowed` response must include an appropriate `Allow` header.

`303` is not a general substitute for aliases that must preserve the original operation. For example, returning `303` after creating a report directs the client to the result resource; it does not ask the client to repeat the POST at the new URI.

## 7. Publishing Canonical URIs with the Right Mechanism

### 7.1. Links in Representations

An API can publish canonical URIs using a documented structure:

```json
{
  "id": "ord_42",
  "status": "CONFIRMED",
  "links": {
    "self": "/api/orders/ord_42",
    "customer": "/api/customers/cus_7",
    "items": "/api/orders/ord_42/items"
  }
}
```

Identifiers and links serve different purposes. `id` lets applications correlate identity; links tell clients which addresses to interact with without string-building router structures.

If each tenant can use the same `id`, clients need a recognition key that includes tenant scope, or another stable identifier guaranteed by the API. Merging data across tenants using only a local `id` string can mix resources.

### 7.2. `Location` on Creation

Suppose a client creates an order through the customer's collection:

```http
POST /api/customers/cus_7/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "items": [
    { "productId": "prd_9", "quantity": 2 }
  ]
}
```

The API can return:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord_42
Content-Type: application/json

{
  "id": "ord_42",
  "customerId": "cus_7",
  "status": "DRAFT",
  "links": {
    "self": "/api/orders/ord_42"
  }
}
```

The address receiving POST is the collection where creation happens; `Location` points to the primary newly created resource. The two addresses do not need the same path prefix structure. Choosing `Location` per the canonical URI convention ensures clients store the same reference address.

Never use `201` if the request only resolves an alias or reads an existing resource without creating anything new.

### 7.3. Distinguish `Location` and `Content-Location`

| Mechanism | Role |
| --- | --- |
| `Location` in a 3xx response | Identifies the redirect target address. |
| `Location` in a 201 response | Identifies the primary resource created by the request. |
| `Content-Location` | Identifies the URI corresponding to the representation sent in the response payload. |
| Links in the body per API contract | Help clients navigate and recognize related resources. |

`Content-Location` does not trigger a redirect. Nor does it automatically force HTTP caches to merge keys across different URIs.

For example, if a `200` response at an alias genuinely sends the representation of the resource at the canonical URI, the API can use:

```http
Content-Location: /api/orders/ord_42
```

However, if the body is a search result, an aggregation, or a view-specific representation, do not mechanically attach a single order's URI as `Content-Location`. The advertised URI must match the actual representation.

## 8. How Do Multiple URIs Affect Caching?

HTTP caches typically distinguish requests based on the method and target URI, along with relevant representation dimensions such as headers listed in `Vary`. Therefore:

```text
GET /api/orders/ord_42
GET /api/customers/cus_7/orders/ord_42
```

can create two separate cache entries, even when the JSON bodies are identical.

When an order is updated through the canonical URI, you cannot assume caches for all aliases, lists, and search pages are invalidated. They have different keys and may live in different infrastructure layers.

### Control Options

- Redirect appropriate aliases so clients fetch the representation at the canonical URI.
- Specify lifetimes and revalidation mechanisms for representations at each URI.
- If caching multiple views, design invalidation by resource identifier or dependency groups at the application/infrastructure layer.
- For personalized data, choose cache policies aligned with permissions and context; never share a public cache simply because paths match.

In the earlier example, `Cache-Control: private, no-cache` allows private caches to store the response while requiring revalidation before reuse. `no-cache` does not forbid storage. If you want to instruct caches not to store a response, use `no-store` per the appropriate policy.

### `ETag` Is Not a Global Identifier

`ETag` can be used to revalidate a representation, but must not be treated as a resource identification key across the entire API. Two URIs sharing the same `ETag` string are not automatically treated by HTTP as the same resource.

If two endpoints return the exact same representation and share validator generation, they may emit the same `ETag` value. When representations differ—especially for strong ETags—never reuse a single value merely because both read the same record. Compact representations, localized data, or permission-filtered data need corresponding validator policies.

Clients should also not take an `ETag` obtained from an alias and send it to another URI for conditional writes unless the API explicitly guarantees those semantics.

## 9. Aliases Must Pass the Same Security Rules

A common bug is enforcing full permission checks on the canonical endpoint while the nested endpoint checks only permission to view the parent resource. Permission to view a customer does not necessarily imply permission to view all details of every order.

Alias processing should follow:

1. Authenticate the caller per API policy.
2. Determine the tenant or access scope.
3. Locate the resource within the permitted scope.
4. Verify the relationship stated in the path, if any.
5. Verify permission to perform the method and view the data.
6. Only then return the representation or issue a redirect containing the target address.

Redirecting before checking permissions can leak the identifier of a resource in `Location` that the caller is not allowed to know about. Returning `404` to hide existence must be consistent between the canonical URI and aliases per the chosen policy.

For `/api/me`, the target depends on the caller. Never use a public permanent redirect that could be reused for another account. Either return the profile directly with canonical links, or use a temporary redirect with a cache policy suited to authenticated data; `no-store` is an option when the API wants to avoid caching that resolution response.

When building absolute URIs behind a reverse proxy, derive the public base URL from trusted configuration or forwarded headers restricted to trusted proxies. Never blindly reflect `Host` or client-controlled headers into `Location`. A canonical URI supplied by another client is also not automatically a trusted redirect target.

## 10. Write Operations and Idempotency Across Multiple Paths

If an API allows modifying the same order via two URIs, all such paths must enforce the same:

- Authorization and tenant rules.
- Input validation.
- Business state transition rules.
- Version control or conditional writes.
- Deduplication mechanism if the operation requires one.

For example, suppose an application sends an order-confirmation command via an alias, loses the response, and retries via the canonical URI. If the deduplication store scopes keys by raw path, the two requests could be processed as two independent operations.

An idempotency key design for commands targeting an existing resource could look like:

```text
(tenant, caller-scope, operation, canonical-resource-id, idempotency-key)
```

This is an application design suggestion, not a mandatory HTTP key structure. The API must still specify key retention duration, handling of in-flight requests, and payload comparison and response behavior when the same key is reused with different content.

For creation requests, there is no new resource identifier yet to include in the key. You can use the normalized collection or parent scope along with operation type and caller identity. Do not apply the existing-resource formula mechanically.

What must especially be avoided is executing the write operation at an alias and then returning `307`/`308` so the client replays the same operation at the canonical URI. Redirects to forward operations must happen before executing business side effects; if the operation has already completed, return the response representing that operation's outcome per its contract.

## 11. Java/Spring Illustration: Canonical Read and Nested Path Resolution

The example below chooses two behaviors:

- The canonical URI returns the order representation.
- The customer-scoped URI verifies permissions and relationship, then returns `307` with `no-store`.

A temporary redirect fits here when the API does not guarantee that the customer–order relationship is immutable over its entire lifecycle. If the relationship truly is immutable and the API commits to long-term alias support, `308` with a matching cache policy can be considered.

The code illustrates the HTTP layer; `OrderService` is an application business service, not a built-in Spring class.

```java
import java.net.URI;
import java.security.Principal;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

@RestController
@RequestMapping("/api")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/orders/{orderId}")
    public ResponseEntity<OrderView> getOrder(
            @PathVariable("orderId") String orderId,
            Principal principal) {

        VisibleOrder order = orders.requireVisible(orderId, principal);
        URI canonicalUri = canonicalOrderUri(order.id());

        OrderView body = new OrderView(
                order.id(),
                order.customerId(),
                order.status(),
                new Links(canonicalUri.toString()));

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(body);
    }

    @GetMapping("/customers/{customerId}/orders/{orderId}")
    public ResponseEntity<Void> resolveCustomerOrder(
            @PathVariable("customerId") String customerId,
            @PathVariable("orderId") String orderId,
            Principal principal) {

        VisibleOrder order = orders.requireVisibleUnderCustomer(
                customerId, orderId, principal);

        return ResponseEntity.status(HttpStatus.TEMPORARY_REDIRECT)
                .location(canonicalOrderUri(order.id()))
                .cacheControl(CacheControl.noStore())
                .build();
    }

    private static URI canonicalOrderUri(String orderId) {
        return UriComponentsBuilder
                .fromPath("/api/orders/{orderId}")
                .encode()
                .buildAndExpand(orderId)
                .toUri();
    }

    public record Links(String self) {}

    public record OrderView(
            String id,
            String customerId,
            String status,
            Links links) {}

    public record VisibleOrder(
            String id,
            String customerId,
            String status) {}

    public interface OrderService {
        VisibleOrder requireVisible(String orderId, Principal principal);

        VisibleOrder requireVisibleUnderCustomer(
                String customerId,
                String orderId,
                Principal principal);
    }
}
```

Points to finalize when integrating into an application:

1. Security configuration must ensure requests are authenticated before reaching the controller. `Principal` in a method signature does not configure security by itself.
2. `requireVisible` verifies tenant and order-read permissions; `requireVisibleUnderCustomer` must also check the relationship with `customerId`.
3. Service exceptions must map to `404`/`403` and the API's consistent error format. The snippet does not define that error-mapping setup.
4. URI generation uses a builder and path variable, and the application must still validate identifier syntax. Never concatenate input directly into an arbitrary URL.
5. The example uses root-relative paths. If the public API has a gateway-added prefix, link generation must use the configured public base path; never assume `/api` is right in every environment.
6. `no-store` is chosen to make the example's policy explicit. When introducing caching in production, re-evaluate based on sensitivity and performance requirements.

You can inspect the redirect response alone using an HTTP tool configured not to follow redirects automatically:

```bash
curl -i \
  -H "Authorization: Bearer <token>" \
  https://api.example.com/api/customers/cus_7/orders/ord_42
```

For an authorized caller with a valid relationship, the expected response in the example is `307` with `Location: /api/orders/ord_42`. When calling the target URI, the client must still send appropriate credentials; a redirect does not replace authorization checks at the target.

## 12. Keeping Contracts Consistent in OpenAPI and Clients

If you publish an alias, document it as part of the contract, including:

- Supported HTTP methods.
- Conditions for the alias to be valid and how parent resources are checked.
- Whether it returns `200` or a redirect, and whether the redirect is temporary or permanent.
- The `Location` header if redirecting.
- Authentication scheme, access permissions, and error responses.
- Cache policy and support timeline if the alias is being deprecated.

An illustrative OpenAPI snippet for a read alias:

```yaml
paths:
  /api/customers/{customerId}/orders/{orderId}:
    get:
      summary: Resolve an order within a customer's scope
      description: >-
        Verifies permissions and customer relationship before temporarily redirecting
        to the order's canonical URI.
      parameters:
        - name: customerId
          in: path
          required: true
          schema:
            type: string
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '307':
          description: Canonical URI for accessing the order
          headers:
            Location:
              description: Path to the order by canonical identifier
              schema:
                type: string
        '401':
          description: Unauthenticated or invalid credentials
        '404':
          description: Not found within permitted visibility scope
```

This is only a path description. A complete specification still requires security declarations and error schemas per the shared contract; a response table alone does not secure an endpoint.

Do not assume SDKs generated from OpenAPI automatically provide every desired redirect behavior. Verify whether the client surfaces 3xx responses to application code, follows them automatically, or rejects them in certain scenarios. Those differences directly affect whether to return `200` or a redirect on an alias.

## 13. Changing a Canonical URI While Supporting Legacy Clients

For example, an old API uses:

```text
/api/order/ord_42
```

and wants to move to:

```text
/api/orders/ord_42
```

You can roll this out in sequence:

1. Add the new URI and confirm equivalent semantics, access control, and representations within the migration scope.
2. Have new responses emit the new canonical links; creation responses emit the new `Location`.
3. Maintain the old URI under a compatibility contract: return the same data or redirect appropriately for the method and clients.
4. Monitor usage of the old URI to see which clients still depend on it.
5. Announce the retirement date and conditions; remove the alias only according to the committed versioning policy.

Avoid redirect chains:

```text
old address -> intermediate address -> current canonical address
```

Whenever possible, aliases should point directly to the current canonical URI. Long chains add latency, complicate debugging, and risk hitting client redirect limits. Redirect rules must avoid loops between the gateway and the application, especially when they disagree on scheme, host, or trailing slashes.

Do not treat `/v1/orders/ord_42` and `/v2/orders/ord_42` as aliases solely because both contain an order identifier. Two versions may differ in schema, permissions, enums, or operation semantics. Redirecting across versions is only appropriate when compatibility is guaranteed for the redirected behavior and that contract is explicitly published.

## 14. Common Mistakes and Design Completion Criteria

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Each endpoint builds links its own way | The same order appears to have multiple canonical addresses | Use one canonical URI builder for responses and `Location`. |
| Ignoring parent resources in the path | Succeeds for nonexistent relationships | Verify the relationship alongside tenant and permissions. |
| Permanent redirect for a mutable target | Clients keep hitting stale targets | Use a direct response or temporary redirect with proper caching. |
| Assuming `Content-Location` merges caches | Aliases still serve stale data after updates | Design per-URI caching/invalidation or redirect to the canonical URI. |
| Using `301`/`302` for all write operations | Clients may turn POST into GET | Pick policy per method; evaluate `307`/`308` and body replayability. |
| Executing the command then redirecting to replay it | Business side effects can be duplicated | Redirect before execution, or return the completed operation's result. |
| Resolving aliases before authorization | Leaks resource identifiers or addresses | Publish target addresses only after required checks. |
| Conflating collections, views, and resources | Clients misunderstand response types | Document each contract separately and link to appropriate resources. |

Before finalizing a URI group design, verify that you can answer:

- How is the resource identified, and within what tenant scope?
- Which URI is published as the canonical reference, and why is it stable?
- Is each alternative path an alias, a collection, a query, or a resource with distinct semantics?
- Where are nested-path relationships verified?
- Which methods does an alias support, does it serve directly or redirect, and how stable is the target?
- Are `Location`, body links, and `Content-Location` each used in their proper roles?
- Are caching, validators, and access permissions consistent across related paths?
- If writes are permitted across multiple URIs, do conflict control and deduplication identify the operation identically?
- Do clients know how to handle the response, and is there a migration path when legacy URIs retire?
