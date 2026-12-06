# Path Parameters for Identification, Query Parameters for Data Selection

When designing a REST API, the same business requirement can often be expressed with multiple URIs. For example, to retrieve a customer's in-progress orders, you might consider `/customers/42/orders/processing`, `/orders/customer/42/status/processing`, or `/customers/42/orders?status=processing`. Which option you choose directly affects readability, extensibility, testability, and access control.

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on one practical rule: **use path parameters to identify a resource or resource scope; use query parameters to describe how to select data within that scope**. The Java/Spring examples below illustrate how to turn this design rule into a clear HTTP contract.

After this lesson, you will be able to:

- Distinguish the role of a path parameter from a query parameter in an HTTP request.
- Choose parameter placement based on the resource model, ownership relationships, and querying needs.
- Design filtering, sorting, and pagination without creating hard-to-maintain routes.
- Handle missing, empty, repeated, invalid values, and characters that require encoding.
- Implement, document, and test a consistent parameter contract in Java/Spring or an equivalent stack.

## 1. Examining a URI by Its Parts

Consider the request:

```http
GET /customers/42/orders?status=PROCESSING&sort=createdAt,desc&limit=20 HTTP/1.1
Host: api.example.com
Accept: application/json
```

It can be broken down as follows:

```text
/customers/42/orders ? status=PROCESSING & sort=createdAt,desc & limit=20
└────── path ──────┘   └──────────────── query ──────────────────────┘
           ↑
     customerId = 42
```

In a route description, an API typically writes:

```text
/customers/{customerId}/orders
```

`{customerId}` is a variable defined by framework or API documentation conventions; the curly braces are not sent literally in actual requests. The path containing `42` identifies the set of orders belonging to that customer. The query parameters then select matching orders, sort them, and limit the number of results.

| Component | Question it usually answers | Example |
| --- | --- | --- |
| Path parameter | Which resource is being accessed, and in what scope? | `/orders/ord_1001`, `/customers/cus_42/orders` |
| Query filter | Which elements of the resource set are selected? | `?status=PROCESSING&minTotal=100000` |
| Query sort | In what order are elements returned? | `?sort=createdAt,desc` |
| Query pagination | Which slice is retrieved, and up to how many items? | `?limit=20&cursor=...` |
| Query field selection | Which fields are needed in the representation? | `?fields=id,status,total` |

This is an application design rule, not a law stating that queries do not participate in identification. Structurally in a URI, both the path and the query can help identify the target resource. `/orders?status=PROCESSING` and `/orders?status=SHIPPED` are two distinct URIs. The rule in this lesson helps you divide responsibilities clearly when building resource-oriented APIs.

## 2. Use Path Parameters for Stable Identification

### 2.1. Identifying a Specific Resource

An order with ID `ord_1001` can be accessed via:

```http
GET /orders/ord_1001
PATCH /orders/ord_1001
DELETE /orders/ord_1001
```

The path keeps the target resource constant; the HTTP method expresses the operation. There is no need to create extra paths like `/orders/get/ord_1001` or `/orders/delete/ord_1001` for standard CRUD.

Good identifiers typically have these properties:

- Unique within the published scope.
- Stable enough that links remain useful when display names change.
- Governed by a clearly documented syntax rule: positive integer, UUID, prefixed code, or opaque string.
- Not forcing clients to parse internal structure if the ID is published as opaque.

For instance, a customer's name can change, so `/customers/cus_42` is usually more stable than `/customers/Nguyen-Van-An`. A slug remains a valid choice if the product accepts rename rules, redirects, or storing old slugs; what matters is the identifier lifecycle contract.

Having an ID appear in the path does not make the ID a secret, and hard-to-guess IDs do not replace access control checks.

### 2.2. Identifying a Scope or a Locally Scoped Resource

A path can contain multiple identifiers:

```http
GET /projects/prj_7/tasks/task_18
GET /stores/store_3/products/sku_9
```

This design is useful if a task is identified within a project, or a product code is unique only within a single store. In that case, the pair of identifiers is required to identify the resource.

A sub-collection is also an addressable resource:

```http
GET /customers/cus_42/orders
```

Here, `cus_42` defines the collection scope; the request can still legitimately return zero orders.

If `orderId` is already globally unique across the system, the API can publish shorter canonical paths:

```http
GET /orders/ord_1001
GET /customers/cus_42/orders
```

The first route fetches a specific order; the second browses orders by customer. There is no need to nest every relationship into the path like `/companies/co_1/regions/r_2/customers/cus_42/orders/ord_1001` solely because those relationships exist in the data.

### 2.3. Paths Must Represent Real Relationships

If an API accepts:

```http
GET /customers/cus_42/orders/ord_1001
```

the server must verify that `ord_1001` actually belongs to `cus_42`, in addition to verifying the caller's permissions. If it looks up the order solely by `orderId` and ignores `customerId`, the URI is promising a scope that the system does not enforce.

For a resource outside the stated scope, the API can return `404 Not Found`. Cases where the resource exists but the caller lacks permission should follow the system's consistent `403` or `404` policy; never infer authorization from the shape of the URI.

## 3. Use Query Parameters to Select Data

### 3.1. Filtering a Collection

Filters narrow down the returned dataset:

```http
GET /orders?status=PROCESSING
GET /orders?customerId=cus_42&status=PROCESSING
GET /products?categoryId=cat_9&minPrice=100000&maxPrice=500000
```

Placing filters in the query allows search needs to expand without adding a new route for every combination:

```http
GET /orders?status=PROCESSING&createdFrom=2026-01-01&createdBefore=2026-02-01
```

The contract must state clearly what the two date bounds mean. The example above could define `createdFrom` as inclusive of the start of 2026-01-01 and `createdBefore` as exclusive of the start of 2026-02-01, both in UTC. If the data is a timestamp, another option is accepting ISO 8601 instants with an offset directly. Never leave clients to guess time zones or boundary inclusivity.

When no matching results exist, a valid collection query normally returns `200 OK` with an empty list rather than `404`:

```json
{
  "items": [],
  "limit": 20,
  "nextCursor": null
}
```

Specifically for `/customers/cus_42/orders`, a non-existent customer and an existing customer with no orders yet are two different situations. The API must publish how it distinguishes them; a common contract returns `404` when the customer does not exist and `200` for an empty collection.

### 3.2. Sorting

Examples:

```http
GET /orders?sort=createdAt,desc
GET /products?sort=price,asc
```

The contract needs to define:

- Which fields are allowed for sorting.
- Valid sort directions, such as `asc` and `desc`.
- The default order when `sort` is omitted.
- How multiple criteria are handled if the API supports them.
- A tie-breaker criterion to ensure deterministic order when multiple records share the same value.

For example, `createdAt DESC, id DESC` produces a deterministic order if `id` is unique. Deterministic ordering makes pagination predictable, though by itself it does not prevent all page-shift effects when data mutates; consistency also depends on the pagination mechanism and snapshotting.

Never pass the client's raw `sort` string into an SQL statement. Map public names to an allowlist of fields and sort directions.

### 3.3. Pagination

Two common contracts:

```http
GET /orders?page=0&size=20
GET /orders?limit=20&cursor=eyJ...
```

| Pagination style | Must be specified in the contract |
| --- | --- |
| Page/size | Whether pages start at 0 or 1, default/maximum size, sort order, and behavior for out-of-range pages |
| Cursor | That the cursor is opaque, element limit, traversal direction, expiration or invalidation conditions if any |

With cursors, clients should reuse the token returned by the server rather than trying to construct tokens by guessing their structure. Filter and sort parameters must remain compatible with the cursor. If a token is only valid for `status=PROCESSING`, the contract should state that switching to `status=SHIPPED` requires starting a new traversal.

Do not mix page and cursor in the same request unless the API explicitly defines how they combine. For conflicting parameters, returning a clear error is better than silently prioritizing one style.

### 3.4. Field Selection and Expanding Related Data

Some APIs support:

```http
GET /orders/ord_1001?fields=id,status,total
GET /orders/ord_1001?include=items
```

Both requests still target order `ord_1001`, but ask for different representations. `fields` and `include` are API conventions, not capabilities automatically built into every REST framework.

The server must enforce an allowlist of selectable fields or relationships, while still applying authorization and query-cost limits. `include=payments` must never automatically let a user view payment details they lack permission to read.

## 4. The Same Attribute Can Appear in Different Positions

You cannot decide parameter placement solely from a database column name. Look at its role in the resource being designed.

| Need | Illustrative URI | Reason |
| --- | --- | --- |
| Fetch a specific customer | `/customers/cus_42` | `customerId` identifies the target resource |
| Browse orders of a customer | `/customers/cus_42/orders` | The customer defines the collection scope |
| Find orders on the global collection | `/orders?customerId=cus_42` | The customer is a filter condition |
| Fetch a specific order | `/orders/ord_1001` | `orderId` identifies a single resource |
| Fetch multiple orders by a list of IDs | `/orders?id=ord_1001&id=ord_1002` | The query selects a subset; repeated-key syntax must be documented |
| Fetch an independently managed translation | `/articles/art_8/translations/vi` | The language code is part of the translation's identity |
| Request a language variant when reading an article | `/articles/art_8?lang=vi` or use `Accept-Language` | Choice depends on representation and content-negotiation contracts |

Both `/customers/cus_42/orders` and `/orders?customerId=cus_42` can make sense. Base the decision on these questions:

1. Is the client browsing a collection nested under a customer, or searching within the orders collection?
2. Does an order exist and have an identity independent of the customer?
3. What scope does the authorization model need, and how will the server enforce it?
4. Does the behavior when the customer does not exist need to differ from a filter returning zero matches?

There is no need to publish both forms if one serves all needs. If both are published, define each order's canonical path so links in responses and documentation stay consistent.

## 5. Designing a Clear Query Contract

### 5.1. Distinguish Absent, Empty, and Invalid Values

The following requests do not automatically share the same meaning:

```http
GET /orders
GET /orders?status=
GET /orders?status=PROCESSING
GET /orders?status=UNKNOWN
```

A contract may specify:

| Input | Behavior |
| --- | --- |
| No `status` | Do not filter by status |
| `status=PROCESSING` | Return only orders with that status |
| `status=` | `400 Bad Request` because an empty value is invalid |
| `status=UNKNOWN` | `400 Bad Request` because it is not in the allowed value set |

Do not accidentally treat an empty string as "no filter" if that causes a client bug to return a much larger dataset than intended. If an API intentionally merges the two cases, document it clearly and implement it consistently.

### 5.2. Repeated Parameters and Multi-Value Filters

There are multiple ways to represent them:

```http
GET /orders?status=PROCESSING&status=SHIPPED
GET /orders?status=PROCESSING,SHIPPED
```

Choose one primary syntax and document clearly:

- Whether values within the same filter combine with OR or AND.
- How filters of different types combine.
- Whether duplicates are deduplicated.
- The maximum number of items in the list.
- How the delimiter is handled if a value itself contains a comma.

For example: repeated `status` values combine with OR; `status` and `customerId` combine with AND. Never rely on a framework implicitly picking the first or last value of a repeated parameter that was defined as single-valued.

### 5.3. Unsupported Parameters

Consider a typo:

```http
GET /orders?stauts=PROCESSING
```

If the server ignores unknown names, the client may mistakenly believe the results were filtered. If the server returns an error, the API is stricter, but you must plan compatibility when clients and servers deploy at different times.

Both policies must be decided intentionally. For important queries, rejecting unknown parameters with `400` makes bugs easy to catch; never assume a framework enforces that policy by default. The Spring example later in this lesson explicitly checks the list of supported parameter names.

### 5.4. Data Types, Limits, and Errors

A compact contract table prevents many integration bugs:

| Parameter | Public type | Default | Rules |
| --- | --- | --- | --- |
| `customerId` in path | Prefixed string | None | Required, e.g., `cus_42` |
| `status` in query | Single-valued enum | No filter | Case-sensitive, empty value rejected |
| `limit` in query | Integer | `20` | From `1` to `100` |
| `sort` in query | String per published syntax | `createdAt,desc` | Only allowed fields and directions |

Required does not mean it must be in the path: a query parameter can still be required if the contract demands it, such as `q` on a search endpoint. Conversely, a variable in a specific route must have a value for that route to match; omitting `orderId` from `/orders/{orderId}` usually routes to the `/orders` collection instead of creating an item with a default ID.

Distinguish error types:

- Malformed ID, invalid enum, or out-of-range limit: `400 Bad Request` can be used under this lesson's contract.
- Syntactically valid ID with no corresponding resource: `404 Not Found`.
- Unauthenticated or invalid credentials: `401 Unauthorized` per the API's authentication scheme.
- Authenticated but lacking permission: `403 Forbidden`, or `404` if a consistent policy requires hiding existence.

## 6. Encode Values Properly by URI Component

Parameter values may contain spaces, Vietnamese diacritics, or characters with special meaning in URIs:

```text
Cà phê & trà
```

Example of a query value encoded in UTF-8:

```http
GET /products?q=C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

`%26` represents `&` inside the value; an unencoded `&` is typically treated by the query parser as a parameter delimiter. In query decoders following form URL encoding rules, `+` is often interpreted as a space. If you need to send a literal plus sign, let the library encode it as `%2B`.

Practical guidelines:

1. Use a library URI builder instead of concatenating input strings into a URL.
2. Encode each value according to its context (path segment or query value); do not encode an already-assembled URL as a single value.
3. Do not double-encode an already-encoded value if the library expects raw input.
4. Do not treat an arbitrary slash `/` as a safe part of a path ID. `%2F` can be handled differently by proxies, servers, or routers; if an ID truly contains slashes, design and test the entire request pipeline.
5. Do not decode multiple times across different application layers.

Java client example using Spring's URI builder:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

String keyword = "Cà phê & trà";

URI uri = UriComponentsBuilder
    .fromUriString("https://api.example.com/products")
    .queryParam("q", "{keyword}")
    .queryParam("limit", 20)
    .encode()
    .buildAndExpand(keyword)
    .toUri();
```

Here, the `keyword` input is raw text. Template expansion paired with the encode step preserves special characters as query value data.

The fragment after `#` is not sent to the server in a normal HTTP request. Therefore, `/orders#status=PROCESSING` is not a way to send a `status` filter to the API.

## 7. Implementing the Contract in Java/Spring

The following example uses Spring MVC, Java `record` types, and application-defined DTOs. The endpoint illustrates only three parameters: `customerId`, `status`, and `limit`. Sorting or cursors require separate contract definitions and implementation if added.

### 7.1. Controller Separating the Two Roles Clearly

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

import org.springframework.http.HttpStatus;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/customers/{customerId}/orders")
public class CustomerOrderController {
    private static final Pattern CUSTOMER_ID = Pattern.compile("cus_[1-9][0-9]*");
    private static final Set<String> ALLOWED_QUERY = Set.of("status", "limit");

    private final OrderQueryService service;

    public CustomerOrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    public OrderListResponse list(
            @PathVariable("customerId") String customerId,
            @RequestParam MultiValueMap<String, String> query) {

        if (!CUSTOMER_ID.matcher(customerId).matches()) {
            throw badRequest("customerId must have the form cus_42");
        }
        if (!ALLOWED_QUERY.containsAll(query.keySet())) {
            throw badRequest("Unsupported query parameter present");
        }

        String rawStatus = singleValue(query, "status");
        String rawLimit = singleValue(query, "limit");
        OrderStatus status = parseStatus(rawStatus);
        int limit = parseLimit(rawLimit);

        // The service must verify the customer, access permissions, and data scope.
        return service.findForCustomer(customerId, status, limit);
    }

    private static String singleValue(
            MultiValueMap<String, String> query, String name) {
        List<String> values = query.get(name);
        if (values == null) {
            return null;
        }
        if (values.size() != 1 || values.get(0) == null
                || values.get(0).isBlank()) {
            throw badRequest(name + " must have exactly one non-empty value");
        }
        return values.get(0);
    }

    private static OrderStatus parseStatus(String raw) {
        if (raw == null) {
            return null; // Do not filter by status.
        }
        try {
            return OrderStatus.valueOf(raw);
        } catch (IllegalArgumentException ex) {
            throw badRequest("status must be PROCESSING, SHIPPED, or CANCELLED");
        }
    }

    private static int parseLimit(String raw) {
        if (raw == null) {
            return 20;
        }
        if (!raw.matches("[0-9]{1,3}")) {
            throw badRequest("limit must be an integer from 1 to 100");
        }
        int value = Integer.parseInt(raw);
        if (value < 1 || value > 100) {
            throw badRequest("limit must be an integer from 1 to 100");
        }
        return value;
    }

    private static ResponseStatusException badRequest(String detail) {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, detail);
    }

    public enum OrderStatus {
        PROCESSING, SHIPPED, CANCELLED
    }

    public record OrderSummary(
            String id, OrderStatus status, BigDecimal total, String currency) {}

    public record OrderListResponse(List<OrderSummary> items, int limit) {}

    public interface OrderQueryService {
        OrderListResponse findForCustomer(
                String customerId, OrderStatus status, int limit);
    }
}
```

`@PathVariable` extracts the identifier variable from the path. `@RequestParam MultiValueMap` reads query parameters as lists of values, allowing the example to explicitly reject unknown parameters, repeated parameters, and empty values. For simpler contracts, Spring can also bind `@RequestParam` directly to an enum or integer; in that case, verify that the conversion behavior, defaults, and errors match the documentation.

`OrderQueryService` must have an implementation registered as a bean in the application. This controller is not a complete standalone project; authentication, authorization, data access, and error translation layers must be wired into the actual system.

The example limits the number of items, but does not yet provide a mechanism to fetch subsequent pages. If clients must retrieve the entire collection across multiple calls, add `page` or `cursor` along with corresponding metadata; do not treat `limit` alone as a complete pagination contract.

### 7.2. The Service Must Enforce Query Scope

This is the processing flow required in the business layer:

```text
Receive validated customerId, status, limit
  → Authenticate the caller at the security layer
  → Check permission to read the customer scope per system policy
  → Verify customer existence per the published contract
  → Query orders with condition customer_id = customerId
  → If status is present, add the corresponding status condition
  → Apply deterministic ordering and limit results
  → Return DTO containing only data the caller is permitted to read
```

The order of checking permissions and existence must match the system's anti-information-disclosure policy. What cannot be omitted is the scope condition in the actual query. Having `customerId` in the controller path does not make the query safe by itself.

Filter values must be bound via parameterization or an appropriate query API. If `sort` is added, map public names to allowed fields; parameter binding cannot replace allowlisting dynamic column names.

### 7.3. Client-Readable Error Contract

To give parameter syntax errors a consistent shape, the application can standardize responses using Problem Details via an error handler or appropriate error-handling configuration:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "limit must be an integer from 1 to 100",
  "instance": "/customers/cus_42/orders"
}
```

This is the contract's target response; merely throwing `ResponseStatusException` in a controller does not guarantee every Spring configuration will automatically produce the exact JSON above. You must configure or implement an appropriate handler and test the actual response. Avoid returning stack traces or database query details to clients.

## 8. Documenting Parameter Placement in OpenAPI

The YAML snippet below illustrates the declaration for the example endpoint, not a complete OpenAPI document:

```yaml
paths:
  /customers/{customerId}/orders:
    get:
      summary: List orders of a customer
      parameters:
        - name: customerId
          in: path
          required: true
          schema:
            type: string
            pattern: '^cus_[1-9][0-9]*$'
          example: cus_42
          description: Customer identifier; case-sensitive format.
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PROCESSING, SHIPPED, CANCELLED]
          description: >-
            Accepts only a single value. Omit parameter to skip status filtering;
            empty values or repeated parameters are rejected.
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
          description: >-
            Maximum number of items, accepts only a single value. When sent in the URI,
            use an unsigned string of 1 to 3 decimal digits; empty values are rejected.
      description: >-
        Only status and limit are supported in the query; other parameter names are rejected.
        Results are ordered by createdAt descending, then id descending.
        This endpoint does not yet support fetching the next page.
      responses:
        '200':
          description: Possibly empty list for an accessible customer.
        '400':
          description: Invalid format or parameter contract violation.
        '401':
          description: Unauthenticated or invalid credentials.
        '403':
          description: Caller is not permitted to read customer data.
        '404':
          description: Customer not found within permitted visibility scope.
```

In OpenAPI, path parameters must declare `required: true`; the `customerId` name must match the variable in the path template. Query parameters can be required or optional depending on the contract.

The schema describes types and limits, but rules such as rejecting unknown or repeated query parameters still require actual implementation and testing. For a complete specification, add response schemas, error contracts, security schemes, and corresponding examples.

## 9. How URIs Affect Caching and HTTP Behavior

### 9.1. Queries Do Not Automatically Make Responses Uncacheable

Two requests:

```http
GET /orders?status=PROCESSING
GET /orders?status=SHIPPED
```

have different URIs and can return different data. Caches distinguish them according to configuration and applicable caching rules. You cannot conclude that "having a query makes a response uncacheable." Cacheability also depends on the method, status, headers such as `Cache-Control`, credentials, and intermediary policies.

If a response is user-dependent, design an appropriate cache policy so data is never accidentally shared between callers. `Vary` handles variants based on specified request headers; it does not replace including result-affecting query parameters in the cache key.

### 9.2. Query Canonicalization Must Respect Semantics

For independent filters, an application may intentionally define:

```text
/orders?status=PROCESSING&limit=20
/orders?limit=20&status=PROCESSING
```

as equivalent in results. However, do not assume every cache, URL signing mechanism, or query parser treats them as a single key.

In particular, never blindly sort or merge all query values if the API has repeated parameters where order carries meaning. Canonicalization policies must be consistent across clients, gateways, signing, and the backend.

### 9.3. Parameter Placement Does Not Determine Safety or Idempotency

```http
GET /orders/ord_1001?cancel=true
```

If this request cancels an order, the flaw lies in using GET for a business state change. Moving `cancel` from the query into the path does not fix the misuse of the HTTP method.

Similarly, an operation's idempotency depends on the method contract and implementation. It does not arise merely because an ID is in the path or because a client uses query parameters.

Credentials such as access tokens should be transmitted via an appropriate authentication mechanism, typically the `Authorization` header with a Bearer token; avoid putting them in the path or query because URLs can appear in logs and many monitoring tools.

## 10. Confusing Designs and How to Improve Them

| Design | Issue to review | Direction for improvement |
| --- | --- | --- |
| `/orders/status/PROCESSING/minTotal/100000` | The path embeds an arbitrarily combinable chain of filters | `/orders?status=PROCESSING&minTotal=100000` |
| `/getOrder?id=ord_1001` | Operation name overshadows the resource in a CRUD API | `GET /orders/ord_1001` |
| `/customers/cus_42/orders/ord_1001` without relationship checks | URI scope is not enforced | Query by both IDs and verify permissions |
| `/orders?limit=1000000` accepted | Missing query cost limit | Publish and enforce a maximum limit |
| `/orders?status=` silently becomes unfiltered | Easily masks client bugs | Choose an explicit empty-value policy and test it |
| `/orders?sort=` concatenated directly into SQL | Input controls query expressions | Map fields and directions against an allowlist |
| `/orders?access_token=...` | Credentials can leak into URL logs | Use header-based authentication |
| `/orders#status=PROCESSING` | Fragments do not reach the server in standard requests | Use query parameters |

Long URIs with many criteria do not always fit GET well. If a query is structurally too complex, the API may need a search contract using a request body, such as `POST /order-searches`, or a search resource with its own lifecycle. Redesign the endpoint's HTTP semantics and characteristics; do not assume a GET body will be handled consistently by all clients, proxies, and servers. There is no single URL length limit applicable across all systems; you must evaluate actual deployment components.

## 11. Testing the Parameter Contract

For the `/customers/{customerId}/orders` endpoint, the following cases verify aspects that method signatures alone do not guarantee:

| Request or scenario | Expected outcome to verify |
| --- | --- |
| Existing customer, no query supplied | `200`, defaults to `limit=20`, no status filter |
| `?status=PROCESSING&limit=10` | Returns only orders matching customer and status, at most 10 items |
| Existing customer with no orders yet | `200` and `items: []` |
| Malformed `customerId` | `400` |
| Non-existent customer, caller allowed to inspect scope | `404` per contract |
| `?status=` or `?status=UNKNOWN` | `400`, consistent error shape |
| `?status=PROCESSING&status=SHIPPED` | `400` because example endpoint accepts a single value |
| `?limit=0`, `?limit=101`, `?limit=abc`, `?limit=` | `400`, does not silently fall back to default |
| `?stauts=PROCESSING` | `400` per unknown-parameter rejection policy |
| Same query with `status` and `limit` swapped | Equivalent data results per endpoint contract |
| Caller changes `customerId` to an unauthorized customer | No data leaked; follows chosen `403`/`404` policy |
| Dataset includes orders belonging to other customers | No out-of-scope orders appear in results |

For free-text search endpoints, also test values with Vietnamese diacritics, `&`, `+`, `%`, and spaces through a real client URI builder. For cursor pagination, test expired cursors, changing filters between calls, and multiple records sharing identical sort values.

MockMvc can be used for the HTTP layer alongside integration tests for querying and authorization. A test checking only that the service received `customerId` is not enough to prove the query actually restricts by customer; out-of-scope test data is needed to verify it.

## 12. Practice Exercise

A course management system has the following requirements:

1. Read the course with ID `course_12`.
2. List the lessons belonging to that course.
3. Within the course's lessons collection, filter published lessons and sort in ascending lesson order.
4. Search courses by keyword and level.
5. Read a lesson that has a globally unique ID.

A possible design is:

```http
GET /courses/course_12
GET /courses/course_12/lessons
GET /courses/course_12/lessons?status=PUBLISHED&sort=position,asc
GET /courses?q=java&level=BEGINNER
GET /lessons/lesson_99
```

Explanation:

- `course_12` and `lesson_99` are resource identifiers, so they belong in the path.
- `status`, `sort`, `q`, and `level` select data or ordering, so they belong in the query.
- `course_12` in the sub-collection scopes the lessons rather than acting as an optionally ignored filter.
- A lesson's canonical path can be `/lessons/{lessonId}` if its ID is already globally unique.

To complete the contract, specify the behavior when the course does not exist, when the collection is empty, when `level` is invalid, when multiple lessons share the same `position`, and when the caller is not permitted to view unpublished content.

## 13. Key Takeaways

Use path parameters to express resources and stable scopes; use query parameters for filtering, sorting, pagination, and representation selection. The same attribute can serve different roles depending on the endpoint, so the decision must stem from the resource model rather than just looking at field names.

A readable URI is only the first step. A complete contract must also define syntax, data types, defaults, limits, empty/repeated handling, error codes, and encoding. The implementation must enforce scope, authorization, and safe querying; OpenAPI documentation and tests must reflect those exact rules.
