# Numeric Identifiers, UUIDs, Natural Keys, and Composite Keys

In a REST API, a URI must allow clients to reliably reference the right resource across multiple calls. The `1842` segment in `/orders/1842` could be an auto-incrementing database integer, a service-issued public identifier, or a business key. Looking identical on the wire does not mean the identification contracts are the same.

This lesson belongs to the **URI Design** chapter of the **INTEGRATION_API_REST** module. The focus is on choosing and representing identifiers so that URIs are stable, data contracts are clear, and designs can be implemented in Java/Spring or equivalent technology. These decisions also affect authorization, caching, idempotency, and API testing.

After this lesson, learners will be able to:

- Distinguish storage keys, public identifiers, and business keys.
- Compare numeric identifiers, UUIDs, natural keys, and composite keys for specific requirements.
- Design URIs, normalization rules, and error responses for each identifier style.
- Avoid relying on ID unpredictability as a substitute for access control checks.
- Keep links working when business data or storage models evolve.

## 1. Identifiers Are Contracts About Resource Identity

Consider an order with the following internal data:

```text
database_id = 1842
public_id   = 8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31
order_no    = DH-2026-01842
```

These three values serve three different purposes:

| Concept | Role | Must it appear in the URI? |
| --- | --- | --- |
| Storage key | Link records, form foreign keys, serve queries | No |
| Public identifier | Reference the resource in APIs and integrations | Usually yes |
| Business key | Lookup, reconciliation, user-facing display | Depends on stability and uniqueness scope |

A design might choose:

```http
GET /orders/8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31
```

```json
{
  "id": "8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31",
  "orderNumber": "DH-2026-01842",
  "status": "PENDING"
}
```

`database_id` does not need to appear in the response. Splitting one table into multiple tables or migrating database engines does not force changing public URIs.

Separating the two IDs also has costs: extra columns and indexes, unique constraints, and a mapping step during queries. For a small system, an internal numeric ID can be used directly if it meets long-term contract requirements. Separating IDs is an architectural choice, not a requirement for an API to be called REST.

### 1.1. Four Questions Before Choosing an ID Type

1. **Within what scope is it unique?** Across the entire service, within a tenant, or within a parent resource?
2. **Can it change?** Does renaming, changing ownership, or correcting a business mistake alter the ID?
3. **Who issues the ID?** A central database, multiple services, or the client?
4. **How long must references remain valid?** Only within a session or across years of integration?

In a multi-tenant API, `invoiceNumber = 1001` may repeat across two tenants. In that case, `1001` alone is not enough to identify the invoice. Tenant scope must be expressed through the URI or a well-defined, authenticated context.

### 1.2. Clients Should Treat IDs as Opaque

Opaque means clients store and return the exact value without inferring business rules from its internal structure. If the ID is `1842`, clients should not predict the next ID with `1842 + 1`. If the ID is a UUID, clients should not deduce creation time or ownership from its characters.

Opaqueness does not mean having no syntax. The API still needs to publish the valid format so clients pass it correctly, without requiring clients to understand the ID generation algorithm.

## 2. Numeric Identifiers: Simple, Yet Requiring a Clear Contract

Examples:

```http
GET /orders/1842
GET /customers/926
```

Numeric identifiers often come from sequences or auto-increment columns. Within a controlled generator, they are short, easy to read in logs, and convenient for manual lookup.

### 2.1. Advantages and Limitations

- Compact and convenient for operational support tasks.
- Often align with existing integer primary keys in the storage model.
- Require proper number-generation design if multiple writers create data independently.
- Easy to enumerate sequentially; may expose trends in volume or issuance order.
- Not guaranteed to be gap-free: rollbacks, deletions, or pre-allocated ranges can leave gaps.

A larger number does not automatically mean an order finished later. ID allocation order and commit or business processing order can differ. When chronological sorting is needed, the contract must define dedicated timestamp fields and sorting rules.

### 2.2. Define Syntax from the Start

A contract for positive numeric IDs might specify:

```text
Syntax: [1-9][0-9]*
Range: 1 to 9223372036854775807
Canonical form: no +, -, whitespace, or leading zeros
```

Under this contract:

| Path | Interpretation |
| --- | --- |
| `/orders/1842` | Valid ID syntax |
| `/orders/001842` | Non-canonical form |
| `/orders/+1842` | Invalid syntax |
| `/orders/0` | Outside the specified ID range |
| `/orders/99999999999999999999999` | Exceeds supported range |

This is an illustrative API convention. Some systems accept `0` or leading zeros; what matters is publishing and enforcing the rule consistently. If `001842` means something different from `1842` in the domain, that value should be treated as a string code rather than a number for arithmetic.

Do not rely solely on a regular expression check. A digits-only string can still overflow the `long` range; handle parsing errors before calling the data layer.

### 2.3. Numeric IDs in URIs and JSON

Path parameters are always transmitted as text in the path. Precision loss usually happens when a large ID is serialized as a JSON number and read by a client using a numeric type with insufficient precision.

For example, JavaScript `Number` safely represents integers accurately only up to `9007199254740991`. Java `long` has a larger range. Because IDs are not quantities for arithmetic, an API can standardize on returning IDs as strings:

```json
{
  "id": "9223372036854775806"
}
```

When choosing this approach, the data contract must also declare `id` as a string. Do not return a number in one endpoint and a string in another for the same resource type.

## 3. UUIDs: Distributed Issuance with a Length Trade-off

Example of a text-form UUID:

```text
8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31
```

```http
GET /orders/8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31
```

A UUID is a 128-bit value, commonly formatted as 36 characters of hexadecimal digit groups separated by hyphens. It allows multiple writers to generate IDs without requesting sequential numbers from a central counter.

### 3.1. When Are UUIDs Useful?

- Multiple nodes or services need to create resources independently.
- An identifier must be assigned before saving the record.
- Data from multiple sources needs to be merged with minimal reliance on a shared counter.
- You want to avoid exposing a public sequential counter directly.

Properly generated random UUIDs have a very low collision probability, though low probability is not an absolute guarantee. You still need unique constraints in storage and appropriate duplicate-error handling.

Example of generating a UUID in Java:

```java
import java.util.UUID;

UUID publicId = UUID.randomUUID();
String pathSegment = publicId.toString();
```

`UUID.randomUUID()` generates a version 4 random UUID. This example does not require clients to know the version or generate UUIDs themselves. Authority to assign IDs remains part of the API contract.

### 3.2. UUIDs Are Not Automatically Faster or More Secure

UUIDs are longer than numeric IDs, harder to read aloud over the phone, and take more space in logs or indexes if stored as strings. Inserting random UUIDs into certain index structures can have poorer locality than sequential keys. Actual performance depends on the database, column type, indexes, and write load; measure on the specific system.

You can use an internal numeric key for data relationships and a UUID as the public identifier. You can also use a UUID directly as the primary key. You cannot choose solely by looking at URI aesthetics.

UUIDs are harder to guess than auto-incrementing integers, yet users can still learn another resource's UUID via logs, shared links, or leaked data. Every access must still check permissions on the specific resource.

### 3.3. Specify One Canonical Format

For example, a contract chooses lowercase hyphenated UUIDs:

```text
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
where x is in 0-9 or a-f
```

Decide explicitly how uppercase letters, non-hyphenated forms, and whitespace are handled. Do not let one layer accept a variant while the gateway, cache, and application layer interpret it differently.

A simple approach is accepting only the canonical form. Another is accepting certain variants and redirecting to the canonical URI per published policy. For state-changing requests, do not rely on an undesigned, untested redirect to fix client paths.

For parsers that accept broader input than the contract, validate the text format before parsing. Being parseable does not mean it matches the public syntax promised to clients.

## 4. Natural Keys: Close to the Domain, Prone to Change

A natural key is an attribute or combination of attributes that carries business meaning and can distinguish entities. Examples include country codes, usernames, organization-managed product codes, or airport codes.

```http
GET /countries/VN
GET /products/SKU-AX-120
```

A familiar name is not automatically a key. To serve as an identifier, it must be unique within the chosen scope and have clear lifecycle rules.

### 4.1. Three Risks to Check

**Mutability.** Users can change emails or usernames. A company might change SKU conventions. If the URI embeds that value directly, all old references must be handled when the value changes.

**Uniqueness scope.** An SKU might be unique within one seller, yet collide across two sellers. Employee codes might repeat across companies or be reassigned after several years.

**Normalization.** Are `abc`, `ABC`, and ` abc ` the same key? Do accents, Unicode normalization, whitespace, and database collation rules align with the API?

Do not blindly lowercase all keys. In some domains, uppercase and lowercase carry meaning. Rules must be decided by domain logic and the data contract.

### 4.2. Separate Business Lookups from Canonical URIs

If an email can change, use a stable ID for the canonical URI:

```http
GET /users/8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31
```

Looking up by email can be a collection query, if access policies allow it:

```http
GET /users?email=lan%40example.com
```

The collection endpoint still returns the contracted list structure even when at most one match exists. Do not return an array sometimes and a single object other times just because the current filter matches one user.

Email is personal data, though not a secret. Putting email in either the path or the query can expose it in access logs, histories, or observability tools. HTTPS does not prevent URLs from being logged by components authorized to inspect requests. For sensitive lookups, choose an appropriate interface and logging policy; do not move data between path and query and consider the problem solved.

### 4.3. Slugs Are Not Always Durable Identifiers

```http
GET /articles/thiet-ke-rest-api
```

Slugs make URIs readable, but can change with titles and collide. If an article needs long-lived links, you can choose a stable ID as the identifier and keep the slug as a display attribute. If using a URI containing both ID and slug, define the ID as the authoritative identity, how old slugs are handled, and the canonical URI returned.

Changing a natural key and reassigning the old key to another entity is especially dangerous: an old link could lead to a new user or product. The contract must state whether keys are ever reused or if aliases or tombstones are retained for retired keys.

## 5. Composite Keys: Identity Depending on Multiple Components

A composite key consists of two or more components. Components can be natural keys, surrogate keys, or a mix. This is a way of structuring identity, not a character format opposed to numbers or UUIDs.

For example, an SKU unique only within one seller:

```text
(sellerId, sku)
```

An appropriate URI could be:

```http
GET /sellers/42/products/SKU-AX-120
```

An order whose line items are numbered within the order scope:

```http
GET /orders/1842/lines/3
```

The two line items `(1842, 3)` and `(1900, 3)` are two distinct resources. The value `3` does not uniquely identify a line item across the entire system.

### 5.1. Nested Paths Express Ownership Scope

```mermaid
flowchart LR
    S["Seller 42"] --> P["Product SKU-AX-120"]
    T["Seller 77"] --> Q["Product SKU-AX-120"]
```

The same SKU with two sellers forms two distinct identities. The data layer should have a matching unique constraint, such as `UNIQUE(seller_id, sku)`.

When handling `/sellers/42/products/SKU-AX-120`, queries and permission checks must bind both components. Never look up solely by SKU and ignore `sellerId` in the path.

### 5.2. Avoid Arbitrary String Concatenation

The following design requires an additional parsing rule:

```http
GET /products/42-SKU-AX-120
```

If a component is allowed to contain the delimiter, splitting it back becomes error-prone. With naive concatenation, both `(ab-c, d)` and `(ab, c-d)` produce `ab-c-d`.

There are three common approaches:

| Approach | Example | When it fits |
| --- | --- | --- |
| Separate into path segments | `/sellers/42/products/SKU-AX-120` | The scope relationship is a natural part of identity |
| Issue an independent public ID | `/products/8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31` | Global references and minimal coupling to parent structure are needed |
| Encode the tuple into a single token | `/memberships/{membershipKey}` | Specific need exists with a clearly specified and tested codec |

An encoded token is not encrypted security. Base64 or reversible packing only solves representation; it does not grant authorization and does not replace unique constraints.

### 5.3. Check Parent Resource Stability

If a product moves from seller `42` to `77`, does the nested URI change? There are two different models:

- The product is an independent resource that can switch sellers: a separate public ID usually keeps the URI stable.
- The resource is actually a seller's product listing: changing sellers may create a new listing resource.

Path depth should reflect business identity. There is no need to put every database relationship into the URI like `/regions/1/companies/2/departments/3/users/4/orders/5` if `orderId` alone suffices and parent levels are not part of the order's identity.

## 6. Decision Matrix for Practical Requirements

| Criterion | Centrally issued number | Random UUID | Natural key | Composite key |
| --- | --- | --- | --- | --- |
| Conciseness, readability | Usually convenient | Long, hard to read manually | Depends on business value | Grows with component count |
| Independent creation across writers | Requires sequence coordination | Convenient | Depends on business rules | Depends on each component |
| Stability when attributes change | Good if never reassigned | Good if never reassigned | Can be difficult | Depends on stability of all components |
| Business meaning | Usually little | Usually little | Clear | Can express scope |
| Access security | Must check permissions | Must check permissions | Must check permissions | Must check permissions across full scope |
| Data constraints | Unique within issuance scope | Unique constraint on UUID | Unique per chosen normalization | Unique across full tuple |

No single ID type is optimal for every resource in a service. For instance, country codes may be appropriate natural keys, orders may use public UUIDs, and line items may use composite keys `(orderId, lineNumber)`.

A helpful decision sequence is: define business identity, define uniqueness scope, check stability, and only then choose numeric or string representation and generation strategy.

## 7. Canonical URIs, Special Characters, and Unambiguous Routes

### 7.1. Each Component Has a Clear Representation

If a natural key contains `/`, `?`, `#`, `%`, or spaces, you cannot insert the raw value into a path and expect the router to treat it as a single segment.

- `/` separates path segments.
- `?` starts the query.
- `#` starts the fragment; fragments are not sent in the HTTP request target to the server.
- `%` introduces percent-encoding.

Clients must use a URI builder to encode each component properly rather than encoding an entire URL as a single data string. Do not decode multiple times across layers.

Even when `/` inside a value is encoded as `%2F`, gateways or servers may reject or normalize it before the controller receives the request. If a business key needs characters that complicate routing, consider another public ID or a lookup endpoint with a clear contract. Decisions must be tested across the entire proxy, gateway, and application chain.

### 7.2. Avoid Sharing One Route Between Two Namespaces

Suppose an API accepts both UUIDs and usernames via one pattern:

```http
GET /users/{idOrUsername}
```

If a username can take the form of a UUID, the server can no longer tell which lookup type the client wants. Even if none currently collide, guessing by shape creates an implicit constraint on future data.

A clearer design:

```http
GET /users/{userId}
GET /users?username=lan
```

If choosing a separate lookup route like `/users/by-username/{username}`, publish that namespace and handle reserved keywords. Similarly, `/users/me` must be a clearly defined route, ensuring a username `me` cannot accidentally collide with the current-user endpoint.

### 7.3. Consistency Stabilizes Caches and Links

`/orders/1842`, `/orders/001842`, and an old alias can create multiple cache keys or multiple links for the same resource if the system accepts all of them. That complicates cache invalidation and log correlation.

APIs should return the canonical URI upon creation and use the same ID format in responses, links, and documentation. Do not emit different ID formats just because one endpoint reads a different table. A canonical URI alone also does not determine whether a response may be shared-cached; cache policies must account for user context and authorization.

## 8. Resource Creation, Identification, and Idempotency

When the server assigns the ID:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "6f9619ff-8b86-4e2d-a49b-828c242b2d65",
  "items": [
    {"productId": "SKU-AX-120", "quantity": 2}
  ]
}
```

```http
HTTP/1.1 201 Created
Location: /orders/8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31
Content-Type: application/json

{
  "id": "8c8f0a62-d1b7-4b85-9aa4-2a2c6f2e7b31",
  "orderNumber": "DH-2026-01842",
  "status": "PENDING"
}
```

`Location` and `id` must reference the same resource. A business key like `orderNumber` can be assigned via a separate workflow.

If a client retries `POST` because it missed the response, using UUIDs on the server does not prevent creating two orders with two different UUIDs. A resource ID and a request deduplication key are separate concepts:

| Value | What it identifies | Typical lifecycle |
| --- | --- | --- |
| Resource ID | Which resource is being referenced | Tied to the resource's lifecycle |
| Idempotency key | Which retried business request is being sent | Tied to the published deduplication scope and retention window |
| Business key | Business entity or document | Governed by business rules |

Allowing clients to choose IDs, such as via `PUT /orders/{clientChosenId}`, requires a contract for creation permissions, replacement semantics, and conflict handling. You cannot infer that `PUT` fits simply because the client can generate a UUID.

## 9. Validating IDs and Returning Intentional Errors

A reference processing flow:

1. Authenticate the caller per endpoint policy.
2. Validate the ID format and range.
3. Locate the resource within the right tenant or parent resource.
4. Check authorization to perform the operation on the resource.
5. Return the representation or an error per the published policy.

The exact order may be integrated across the gateway, security filters, and service layer. The core principle is never querying outside the proper scope and never skipping permission checks just because an ID is valid.

| Scenario | Response in the illustrative contract |
| --- | --- |
| Non-canonical UUID or out-of-range numeric ID | `400 Bad Request` |
| Valid ID with no resource in the accessible scope | `404 Not Found` |
| Authenticated caller lacks permission to act | `403 Forbidden`, or `404` per an existence-hiding policy |
| Creation with duplicate business key or composite key | `409 Conflict` if the API defines this as a state conflict |

This table reflects contract choices, not automatic behavior in every framework. If a route matches only digits, `/orders/abc` might fail route matching and return `404` before reaching the controller. If you want `400` for malformed IDs, routing and error handling must be designed to support it.

Never return stack traces, SQL queries, or primary key column names in public errors. Nor should you disclose that an ID belongs to another tenant if security policy forbids revealing existence.

For composite URIs, test the case where the child component exists under a different parent. For example, `/orders/1842/lines/3` must query line `3` belonging to order `1842`, not just any line numbered `3`.

## 10. Java/Spring Example: Public ID with Dedicated Type and Parser

The example below adopts a lowercase hyphenated UUID contract. The goal is separating ID format validation from resource lookup and authorization. The snippets illustrate integration structure; they are not a complete Spring application.

### 10.1. Represent the ID with a Dedicated Type

```java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public record OrderId(UUID value) {
    private static final Pattern CANONICAL = Pattern.compile(
        "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
        + "[0-9a-f]{4}-[0-9a-f]{12}"
    );

    public OrderId {
        Objects.requireNonNull(value, "value");
    }

    public static OrderId parse(String raw) {
        if (raw == null || !CANONICAL.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return new OrderId(UUID.fromString(raw));
    }

    public String asPathSegment() {
        return value.toString();
    }
}
```

`matches()` checks the entire string. The parser does not automatically `trim()` or lowercase because the example contract accepts only the canonical form. The regex checks general UUID shape; it does not force clients to provide a specific UUID version. If the API restricts versions or forbids special values, add matching checks.

A dedicated `OrderId` type helps prevent passing a UUID of another resource type by mistake in Java code. By itself, it does not prove the ID exists or that the caller has read permission.

### 10.2. Controller Translating Syntax Errors into API Errors

```java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderReader orderReader;

    OrderController(OrderReader orderReader) {
        this.orderReader = orderReader;
    }

    @GetMapping("/{orderId}")
    OrderView get(@PathVariable("orderId") String rawId) {
        final OrderId orderId;
        try {
            orderId = OrderId.parse(rawId);
        } catch (IllegalArgumentException invalidId) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid order ID"
            );
        }

        return orderReader.findVisibleToCurrentCaller(orderId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"
            ));
    }
}

interface OrderReader {
    Optional<OrderView> findVisibleToCurrentCaller(OrderId orderId);
}

record OrderView(String id, String orderNumber, String status) {}
```

`OrderReader` requires an implementation registered as a bean in a real application. The method contract requires the service layer to use the authenticated caller context, tenant boundaries, and authorization checks. The method name does not replace implementing those checks. The example chooses `404` when a resource is not found within the permitted visibility scope.

When mapping data into `OrderView`, the `id` value must come from the public ID, such as `orderId.asPathSegment()`. Never accidentally expose an internal numeric key just because the entity also has a property named `id`.

This parser can be reused across controllers, parameter converters, or application boundary layers. Avoid scattering different UUID validation variants across endpoints.

### 10.3. Data Contracts Must Describe More Than Type Names

When documenting an ID in OpenAPI or API docs, specify clearly:

- That the path parameter is required, is a string, and identifies the order.
- The accepted text representation, such as lowercase hyphenated UUID.
- Valid example values and error responses for syntax errors.
- Uniqueness scope, mutability, and whether the server or client issues the ID.
- The relationship between the path ID, `id` in responses, and `Location` on creation.

Declaring `format: uuid` helps tooling understand the data type, but does not replace server-side parsing and validation. Documentation must also match actual policy, such as uppercase acceptance or version restrictions.

## 11. Keeping Identifiers Stable as Systems Evolve

### 11.1. Changing a Business Key

Suppose a product has a fixed `publicId` and its SKU changes from `SKU-OLD` to `SKU-NEW`. If the canonical URI uses `publicId`, clients still access the same resource. The API simply updates the `sku` attribute and SKU lookup rules.

If the canonical URI uses the SKU, decide how old links behave: retain aliases, issue appropriate redirects, deprecate with notice, or return errors. If aliases are kept, define a retention period and prevent assigning the old SKU to another product during that window.

### 11.2. Migrating from Public Numeric IDs to UUIDs

Do not simply change the column type and start returning UUIDs in responses. Clients may store numeric URIs in integration databases, webhooks, background jobs, or reconciliation documents.

A migration plan can include:

1. Issue public UUIDs and store a one-to-one mapping with existing resources.
2. Maintain numeric URIs under a compatibility contract during the transition period.
3. Return the new canonical URIs in responses and published links.
4. Update documentation, SDKs, and integration flows that store identifiers.
5. Retire old URIs only after an announced deprecation/sunset policy.

If accepting both ID forms on the same route, define an unambiguous disambiguation rule that does not conflict with other routes. Supporting aliases is a planned compatibility decision, not an excuse for endpoints to emit inconsistent identifiers arbitrarily.

### 11.3. Never Reuse Stable IDs

After an order is deleted, its ID should never be issued to another order. Stale references, caches, and stored events could cause clients to mistake the new entity for the old one.

When importing data or restoring from backups, preserve unique constraints and ID mappings. Avoid regenerating public IDs arbitrarily, as doing so changes identity for all clients referencing them.

## 12. Applying This to a Concrete Design

Suppose a system has multiple sellers, each managing its own SKUs; orders are created across multiple nodes; and order codes must be readable by support staff.

A viable plan could be:

| Resource or attribute | Decision | Reason |
| --- | --- | --- |
| Order | Public UUID, URI `/orders/{orderId}` | Can be issued across multiple nodes, decoupled from storage layout |
| Display order number | `orderNumber` in the representation | Supports reconciliation without forcing clients to parse it as an ID |
| Product offered by a seller | `(sellerId, sku)` if this relationship is stable | SKU is unique only within a seller's scope |
| Independent product that can switch sellers | Dedicated public ID | Keeps URI stable when business relationships change |
| Order line item | `(orderId, lineNumber)` if line numbers do not change | Identity scoped within the order |
| Country | Business code such as `VN` | Short, meaningful, and has a well-defined scope |

For order line numbers, distinguish the identifying number from display order. If deleting line `2` renumbers all remaining lines, `/orders/{orderId}/lines/3` could end up pointing to a different item. When order can change, use a stable line ID with a separate `position` field, or specify that identifying line numbers are never renumbered.

Scenarios to verify when implementing an identification contract include: malformed IDs, out-of-range numeric IDs, non-canonical UUIDs, missing resources, identical child keys under two parents, cross-tenant access, and old links after changing business keys. For large numbers, also test clients to catch JSON precision loss. These scenarios validate API behavior, not merely whether a parser turns a string into a value.

Good decisions start by asking which resource must preserve identity over time. Only then do you select integers, UUIDs, business keys, or tuples to represent that identity, and align URIs, data contracts, unique constraints, and permission checks around that single decision.
