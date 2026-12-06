# HAL and Spring HATEOAS as an Implementation Option

## 1. From Fixed-URL REST APIs to Hypermedia Navigation

A REST API often begins with URIs published in documentation:

```text
GET    /orders/123
GET    /orders/123/items
POST   /orders/123/cancellation-requests
GET    /cancellation-requests/cr-901
```

Clients can hardcode all URLs or concatenate them from IDs: `"/orders/" + orderId + "/items"`. This is simple for small APIs, yet creates **coupling to path layout**; whenever resource design or workflows evolve, multiple clients must upgrade.

**Hypermedia as the Engine of Application State (HATEOAS)** lets clients discover resources and valid state transitions via **links and metadata returned in server representations**, rather than knowing every path ahead of time. Clients still usually need an entry point, media types, link relation meanings, and action execution rules.

**HAL (Hypertext Application Language)** is a lightweight hypermedia representation over JSON or XML; this lesson focuses on **HAL JSON** with media type `application/hal+json`. In the Java/Spring ecosystem, **Spring HATEOAS** helps build representation models, links, and several hypermedia formats. It is **one implementation option**, neither the only technology nor a mandatory requirement for every REST API to succeed.

This lesson belongs to the **Hypermedia** chapter of the **INTEGRATION_API_REST** module. It connects resource design, URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, authentication, authorization, error handling, OpenAPI, and testing with Java/Spring or equivalent tools.

### Learning Outcomes

After this lesson, learners can:

1. Explain HAL, HATEOAS, link relations, and **affordances** in the REST model.
2. Read and design `application/hal+json` representations with `_links`, `_embedded`, `self`, and pagination links.
3. Build links safely with `EntityModel`, `CollectionModel`, `WebMvcLinkBuilder`, and Spring HATEOAS primitives.
4. Distinguish **navigation links** from **action execution contracts** such as HTTP methods, request bodies, and validation.
5. Emit state- and permission-dependent links while still enforcing authorization on every request.
6. Evaluate when HAL adds value over plain JSON or other hypermedia formats; test contracts and manage caching/versioning.

## 2. What Problem Does Hypermedia Solve?

Suppose a client reads an order awaiting payment. The server may return:

```http
GET /orders/123 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "123",
  "status": "AWAITING_PAYMENT",
  "totalMinor": 850000,
  "currency": "VND",
  "_links": {
    "self": {"href": "/orders/123"},
    "collection": {"href": "/orders"},
    "payment": {"href": "/orders/123/payments"}
  }
}
```

The client can follow `_links.self.href` to reload the order or `_links.collection.href` to return to the list. An application understanding the `payment` relation can direct the user to the payment-related resource.

**Key point:** the HAL link `payment` **does not tell whether to send GET or POST**. Custom relations like `payment` must also be defined clearly in contracts/profiles; for custom relations, prefer a relation URI rather than assuming the string `payment` carries universal semantics. Clients wanting to create a payment still need semantics, methods, bodies, statuses, permissions, and idempotency rules from contracts or richer affordance formats.

### What About Without Hypermedia?

Clients can build URLs manually while still using proper HTTP statuses and methods:

```javascript
const response = await fetch("/orders/123");
const order = await response.json();
const paymentUrl = "/orders/" + order.id + "/payments";
```

The drawback is tight coupling to path layout. HAL lets the server control **link addresses and presence**, reducing part of that coupling. Yet it **does not remove all coupling**: clients still need to know what `payment` means and follow action contracts.

### HATEOAS Does Not Mean "Slapping _links on Everything"

Adding `_links.self` to JSON improves self-descriptiveness, yet **does not prove** clients can navigate the application via state and relations. Real value depends on whether clients **read and follow links** instead of continuing to concatenate URLs, and whether relations stay stable.

## 3. Core Concepts

| Term | Meaning | Example |
|---|---|---|
| **Resource** | Identifiable entity/concept in the API | Order `/orders/123` |
| **Representation** | Serialization of resource state in an HTTP response | JSON containing `id`, `status` |
| **Link** | Navigable target, typically with `href` and relation | `self → /orders/123` |
| **Link relation (rel)** | Meaning of the relationship from current resource to target | `self`, `next`, `collection` |
| **Affordance** | Action capability described to/executable by the client | Update fields, create cancellation request |
| **Entry point** | Initial URL for discovering the API | `/api` |
| **HAL representation** | Representation with domain properties and HAL structure | `_links`, `_embedded` |
| **Embedded resource** | Related representation embedded inside current response | Page containing orders with links |
| **URI template** | Parameterized URI expanded by clients per contract | `/orders{?status,page,size}` |
| **Profile** | Documentation/definition adding semantics to representations or relations | `profile` link to docs |

Distinctions:

- **Links** supply addresses and relations.
- **Relations** supply link semantics.
- **Affordances** can describe **methods, parameters, and inputs**, though plain HAL representations do not carry full action details.
- **Authorization** is a server decision; link presence **never grants permissions**.

## 4. HAL JSON Structure

HAL JSON reserves two special property groups:

- **`_links`**: object mapping relations to navigable links.
- **`_embedded`**: object holding related resource representations embedded to save round-trips.

Domain properties like `id`, `status`, `name`, and `totalMinor` sit **at the same top level** as `_links`, without requiring a `data` or `attributes` wrapper.

### 4.1 — Single Link

```json
{
  "id": "123",
  "status": "PAID",
  "_links": {
    "self": {"href": "/orders/123"},
    "collection": {"href": "/orders"},
    "receipt": {"href": "/orders/123/receipt"}
  }
}
```

`self` normally points to the represented resource. `collection` locates the related collection. `receipt` here is an example app-defined relation name; in public contracts define relations explicitly, especially since custom short names can clash with library conventions.

### 4.2 — Multiple Links Under One Relation

A relation may hold **a single link object** or **an array of link objects**:

```json
{
  "id": "123",
  "_links": {
    "self": {"href": "/orders/123"},
    "related": [
      {"href": "/orders/123/invoice"},
      {"href": "/orders/123/shipment"}
    ]
  }
}
```

Clients must handle value shapes per the HAL spec; never assume every relation is always a single object, especially multi-target relations. Applications can document conventions such as "this relation is always one link" or "always an array" to simplify SDKs, as long as it matches the format and is explicitly specified.

### 4.3 — Link Metadata

A HAL link can carry `title`, `type`, `hreflang`, or `templated` per the HAL definition:

```json
{
  "_links": {
    "receipt": {
      "href": "/orders/123/receipt",
      "type": "application/pdf",
      "title": "Receipt"
    },
    "search": {
      "href": "/orders{?status,page,size}",
      "templated": true
    }
  }
}
```

`type` here hints at the target representation's media type; **it is not the HTTP method**. `templated: true` indicates `href` is a URI template requiring expansion. If clients do not support template expansion, offer simpler navigation or matching SDK/docs.

### 4.4 — Embedding Resources via _embedded

```json
{
  "_links": {
    "self": {"href": "/orders?page=0&size=2"},
    "next": {"href": "/orders?page=1&size=2"}
  },
  "_embedded": {
    "orders": [
      {
        "id": "123",
        "status": "PAID",
        "_links": {"self": {"href": "/orders/123"}}
      },
      {
        "id": "124",
        "status": "PENDING",
        "_links": {"self": {"href": "/orders/124"}}
      }
    ]
  }
}
```

`_embedded.orders` delivers order representations inline instead of forcing clients to send an extra GET per order.

However, **embedding is not free**: larger payloads, higher query/serialization costs, N+1 query risks, and embedded copies can go stale before the user opens details. Bound depth, fields, item counts, and access checks.

### Basic Shape

```text
{
  "<domain properties>": "...",
  "_links": {
    "<relation>": {"href": "target-URI"}
  },
  "_embedded": {
    "<relation>": {"<resource fields>": "..."}
  }
}
```

Not every representation needs `_embedded`; a single resource may contain only `_links`. For empty collections, ensure clients still receive a predictable shape, such as `_embedded.orders: []` or a consistent empty representation. Spring HATEOAS may require explicit collection/metadata declarations to preserve relation names when empty.

## 5. Relations Are Contracts, Not Random UI Labels

A link relation answers **how does this target relate to the current representation?** Clients should rely on relations, not array position or guessing from URL strings.

### Conventional vs. Custom Relations

Common relations:

| Relation | Typical Meaning | Scenario |
|---|---|---|
| `self` | Current representation | Link to the order |
| `next` | Next slice/page in a series | Pagination |
| `prev` | Previous slice/page | Pagination |
| `first`, `last` | First/last of a series if known | Bounded pagination |
| `collection` | Collection associated with resource | Navigating from order to list |
| `item` | Member of a collection when contracted | Linking to list elements |
| `profile` | Supplementary semantic/format description | API profile document |
| **Custom relation URI** | API-defined relationship | `https://api.example.test/rels/cancellation-requests` |

Never assume arbitrary short words are globally registered relations. For custom relations, use a **full identifying URI**, for example:

```json
{
  "id": "123",
  "_links": {
    "self": {"href": "/orders/123"},
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/orders/123/cancellation-requests"
    }
  }
}
```

`href` is the target resource URI; the **relation key** is the URI identifying the relation type. Document clearly how clients interpret this relation and interact with the target.

### CURIEs Shorten Relation URIs

HAL supports **Compact URIs (CURIEs)** to use prefixes instead of repeating full relation URIs:

```json
{
  "_links": {
    "self": {"href": "/orders/123"},
    "curies": [
      {
        "name": "shop",
        "href": "https://api.example.test/rels/{rel}",
        "templated": true
      }
    ],
    "shop:cancellation-requests": {
      "href": "/orders/123/cancellation-requests"
    }
  }
}
```

`shop:cancellation-requests` expands to the full URI via the CURIE template. Clients must understand CURIE expansion to consume this shorthand. For small APIs, full relation URIs or a simple contracted relation set can be easier to maintain.

**Do not introduce CURIEs merely to prove an API uses HATEOAS.** Match complexity to client capabilities and team needs.

## 6. Entry Point and Navigation: Clients Need Not Know Every URL Up Front

An entry point like `GET /api` can return links to collections the caller may access:

```http
GET /api HTTP/1.1
Accept: application/hal+json
```

```json
{
  "_links": {
    "self": {"href": "/api"},
    "orders": {"href": "/orders"},
    "products": {"href": "/products"},
    "profile": {"href": "/profiles/shop-api"}
  }
}
```

The client knows **one starting URL** and a set of meaningful relations. If orders later move from `/orders` to `/sales/orders`, the server updates `orders.href`; clients **following links** continue working without code changes to hardcoded paths.

However, changing **relation meanings**, resource shapes, or required methods/actions can still break clients. HATEOAS does not eliminate versioning, documentation, and contract testing.

### Sample Navigation Flow

```mermaid
sequenceDiagram
  participant C as Client
  participant API as REST API
  C->>API: GET /api (Accept: application/hal+json)
  API-->>C: _links.orders = /orders
  C->>API: GET /orders?size=20
  API-->>C: _embedded.orders + _links.next
  C->>API: GET /orders?page=1&size=20
  API-->>C: _embedded.orders + self link per item
  C->>API: GET /orders/123
  API-->>C: Order + _links.collection/receipt
```

In an ideal hypermedia application, clients follow returned `href` values rather than fabricating next-page URLs from `page + 1`. Reliable relation contracts matter more than illustrative URL formatting.

## 7. HAL and Business State Transitions

An order system may define these states:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PAID: payment confirmed
    PENDING --> CANCELLED: valid cancellation request
    PAID --> FULFILLING: fulfillment started
    FULFILLING --> SHIPPED: handed to carrier
    SHIPPED --> DELIVERED: delivery confirmed
    PAID --> REFUND_REQUESTED: valid refund request
    DELIVERED --> REFUND_REQUESTED: refund request if eligible
```

The server emits links only when the resource is **in an eligible state**. For instance, a `PENDING` order links to cancellation requests, whereas a `DELIVERED` order omits that link:

```json
{
  "id": "123",
  "status": "PENDING",
  "_links": {
    "self": {"href": "/orders/123"},
    "collection": {"href": "/orders"},
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/orders/123/cancellation-requests"
    }
  }
}
```

### Two Separate Layers

1. **Discoverability:** clients see relevant links when the server deems an operation potentially available.
2. **Execution authorization and validation:** when the client sends an actual request, the server re-checks caller, state, version, quantities, and business rules.

Links can **appear or disappear** as permissions or state change. Absence of a link does not prove a resource does not exist; it may reflect lacking permissions, disabled features, or profile rules.

Suppose a client reads an order at T1 while `PENDING` and sees the cancellation link. By T2, the order is `SHIPPED`. When the client POSTs to that link, the server returns **409 Conflict** because the current state forbids cancellation. **Seeing a link is never a guarantee that the action will succeed**.

### HAL Describes Links, Not Full HTTP Actions

`href: "/orders/123/cancellation-requests"` specifies only an address. It **does not carry a standard `method: "POST"` field in plain HAL**, nor does it describe request JSON schemas, headers, or idempotency rules.

Three practical options:

- Clients learn **relation semantics** and HTTP contracts from docs/OpenAPI.
- Provide **profiles/ALPS** or link documentation explaining actions.
- Use a richer affordance format like **HAL-FORMS** or **Siren** to embed methods/forms directly in representations.

Avoid inventing a custom `method` field inside HAL links claiming every HAL client understands it; that is a **custom extension** requiring docs and tests.

## 8. HAL-FORMS and Richer Affordance Alternatives

**HAL-FORMS** extends HAL to express **action templates**, including HTTP method and request properties. Its typical media type is `application/prs.hal-forms+json`, distinct from `application/hal+json`.

This example **illustrates the concept**; verify exact profiles and versions if adopting it in production:

```json
{
  "id": "123",
  "status": "PENDING",
  "_links": {
    "self": {"href": "/orders/123"}
  },
  "_templates": {
    "default": {
      "title": "Create cancellation request",
      "method": "POST",
      "target": "/orders/123/cancellation-requests",
      "contentType": "application/json",
      "properties": [
        {"name": "reason", "required": true}
      ]
    }
  }
}
```

HAL-FORMS tells clients more about constructing requests, yet templates still never grant execution permissions. Authorization, idempotency, and validation remain server responsibilities.

### Quick Comparison of Options

| Option | Strengths | Limitations / Considerations |
|---|---|---|
| **Plain JSON + OpenAPI** | Easy adoption, familiar tooling, explicit contracts | Clients typically hardcode URLs; link relations less prominent |
| **HAL JSON** | Compact; easy link/embedded navigation by relation | Links alone do not describe forms/actions completely |
| **HAL-FORMS** | Method/property templates fit action affordances | Consumers must support the media type/format; extra complexity |
| **Siren** | Represents entities, links, and actions | Different model from HAL; requires shared SDK/tooling |
| **JSON:API** | Standardized resources, relationships, includes, pagination links | Different structure/contract from HAL; lacks native action metadata |
| **HTTP Link header** | Separates link relations from JSON body; fits HEAD/minimal responses | Cannot carry rich embedded payloads or form specs |

Not every API should combine all formats. Pick one matching your consumers, keeping media types and semantics consistent.

## 9. Essential Spring HATEOAS Components

Spring HATEOAS supports hypermedia models in Spring applications. Common abstractions:

| Component | Role |
|---|---|
| `Link` | Holds `href` and link relation, plus optional metadata |
| `EntityModel<T>` | Wraps a single domain object/DTO with links |
| `CollectionModel<T>` | Wraps a collection with collection-level links |
| `PagedModel<T>` | Paginated collection model with page metadata and links |
| `RepresentationModel<T>` | Base type for link-bearing representation models |
| `WebMvcLinkBuilder` | Builds links from Spring MVC controller mappings |
| `methodOn(...)` | Captures controller method mappings to avoid hardcoded paths |
| `RepresentationModelAssembler` | Converts domain/DTO objects into hypermedia models |
| `PagedResourcesAssembler` | Converts Spring Data `Page<T>` into `PagedModel` with pagination links |
| `Affordances` | API for attaching action metadata in supported media types |

**Hypermedia models should rarely wrap JPA entities directly** in public APIs. DTOs control exposed fields, prevent lazy-loading/N+1 surprises, and decouple API contracts from database schema changes.

## 10. Setting Up Spring Boot and HAL

With Spring Boot dependency management, add the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
```

Or in Gradle:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

This snippet omits pinned versions; use the **compatible Spring Boot/Spring HATEOAS version** managed by your project. With Spring MVC and Jackson present, the starter configures HAL JSON serialization for `EntityModel`/`CollectionModel`.

**Do not assume adding the starter automatically converts every response to HAL.** Controllers must return link-bearing models and content negotiation must be designed. Verify actual `Content-Type` and JSON output in integration tests.

### Content Negotiation

Clients may send:

```http
GET /orders/123 HTTP/1.1
Accept: application/hal+json
```

Server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Vary: Accept
```

`Vary: Accept` matters when a URI serves different representations based on `Accept` alongside caching. If an endpoint only ever produces HAL, `Vary` may be unnecessary; align with actual negotiation and cache policy.

If a client accepts only unsupported media types, return **406 Not Acceptable** per negotiation rules instead of returning arbitrary JSON disguised as HAL.

## 11. Building Links with EntityModel and WebMvcLinkBuilder

Java/Spring example representing an order resource where the service returns only DTOs visible to the caller. Class/service names are illustrative.

```java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(
    String id,
    String status,
    long totalMinor,
    String currency
) {}
```

Controller:

```java
import java.util.List;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.*;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.*;

@RestController
@RequestMapping("/orders")
public class OrdersController {

    private final OrderQueryService orders;

    public OrdersController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderView> get(@PathVariable String id) {
        OrderView view = orders.getVisibleOrder(id);

        return EntityModel.of(
            view,
            linkTo(methodOn(OrdersController.class).get(id)).withSelfRel(),
            linkTo(methodOn(OrdersController.class).list()).withRel("collection")
        );
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderView>> list() {
        List<EntityModel<OrderView>> content = orders.firstVisiblePage()
            .stream()
            .map(view -> EntityModel.of(
                view,
                linkTo(methodOn(OrdersController.class).get(view.id()))
                    .withSelfRel()))
            .toList();

        return CollectionModel.of(
            content,
            linkTo(methodOn(OrdersController.class).list()).withSelfRel()
        );
    }
}
```

### Explanation

- `getVisibleOrder(id)` and `firstVisiblePage()` are **illustrative service methods** that must enforce authorization in real code.
- `EntityModel.of(view, links...)` pairs domain data with links.
- `linkTo(methodOn(OrdersController.class).get(id))` derives the URI from controller mappings; prefix or path refactors update links without manual string edits.
- `@Relation` sets item/collection relation names for `_embedded` serialization; empty collections may require additional metadata configuration depending on case.
- `CollectionModel` wraps collections; this snippet fetches only the first page and **omits next/prev**. Production endpoints need pagination, default/max page sizes, and bounds checks.
- `produces = MediaTypes.HAL_JSON_VALUE` declares the HAL response media type; multi-representation APIs must define clear negotiation rules.

**This illustrative code is not standalone runnable**: it lacks `OrderQueryService`, error handling, security, authorization, seed data, and tests. Never wrap JPA entities directly inside `EntityModel` without checking serialization, schemas, and security.

### Link Builders and URL Architecture

Compare:

```java
// Hardcoded: drifts easily on route changes
Link selfA = Link.of("https://api.example.test/orders/" + id).withSelfRel();

// Derived from Spring MVC mapping
Link selfB =
    linkTo(methodOn(OrdersController.class).get(id)).withSelfRel();
```

`selfB` avoids duplicating route strings, yet **does not automatically guarantee accurate public URLs** behind reverse proxies, API gateways, or custom context paths. Configure trusted forwarded headers, public base URLs, prefixes, and TLS properly. Never trust arbitrary client-sent `X-Forwarded-Host` headers, which cause host-header/link poisoning.

## 12. Moving Representation Logic into an Assembler

When multiple endpoints return orders (GET by ID, collections, search, job results), duplicating link logic in controllers breeds inconsistency. **RepresentationModelAssembler** isolates representation assembly from routing and business logic.

Example:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.*;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        return EntityModel.of(
            order,
            linkTo(methodOn(OrdersController.class).get(order.id()))
                .withSelfRel(),
            linkTo(methodOn(OrdersController.class).list())
                .withRel("collection")
        );
    }
}
```

Controllers call `assembler.toModel(view)`. When relations depend on state or permissions, pass the **authorization context** or a trusted policy service to the assembler rather than burying `SecurityContextHolder` calls everywhere; design clean boundaries tested across roles.

### Avoiding N+1 Queries for Links

Assemblers must not query the database per item solely to decide link visibility. Querying 100 times for 100 orders to check cancellation eligibility triggers severe N+1 latency on collections.

Mitigations:

- Use DTOs/projections that already carry required state flags.
- Evaluate permissions/transitions in batches or precompute where suitable.
- Apply consistent policies with safe permission caching when appropriate.
- Measure query counts and serialization time, not just repository query duration.

## 13. Links Driven by Permissions and Business State

Adding a cancellation-request link only when permitted and order is `PENDING`:

```java
public EntityModel<OrderView> toModel(
        OrderView order, VerifiedPrincipal principal) {

    EntityModel<OrderView> model = EntityModel.of(
        order,
        linkTo(methodOn(OrdersController.class).get(order.id()))
            .withSelfRel()
    );

    if (policy.canRequestCancellation(principal, order)) {
        model.add(Link.of(
            "/orders/" + order.id() + "/cancellation-requests",
            "https://api.example.test/rels/cancellation-requests"
        ));
    }

    return model;
}
```

`policy` and `VerifiedPrincipal` are illustrative project types. The snippet uses a hardcoded path to stay clear; production code can derive links from the cancellation-requests controller mapping to avoid route coupling.

**Crucial rules:**

- Link conditions help clients discover sensible actions, **never granting authorization**.
- When `POST /orders/{id}/cancellation-requests` arrives, the server must **re-authenticate, re-authorize**, check current state, and guard concurrency.
- User-dependent links make representations **authorization-context dependent**; caching and ETags must account for this scope.
- Never expose relations or metadata revealing sensitive resources the caller cannot view.

### Race Condition Example

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Orders API
  participant D as Database
  C->>A: GET /orders/123
  A-->>C: 200 PENDING + cancellation link
  Note over A,D: Order transitions to SHIPPED via another workflow
  C->>A: POST /orders/123/cancellation-requests
  A->>D: Check permissions + current state
  D-->>A: SHIPPED, ineligible
  A-->>C: 409 Conflict + Problem Details
```

Clients handle `409` by refreshing the resource instead of relying on an outdated link.

## 14. How Do Hypermedia and HTTP Methods/Statuses Work Together?

HAL **does not alter** HTTP semantics. Fundamental REST rules remain intact:

| Behavior | Typical Method/Status | Hypermedia Addition |
|---|---|---|
| Read order | `GET → 200` | `self`, `collection`, related relations |
| List orders | `GET → 200` | `_embedded.orders`, `next`/`prev` |
| Create order | `POST /orders → 201` | `Location` and response with `self` |
| Start long-running job | `POST → 202` | Link to job for tracking |
| Conditional update | `PATCH/PUT` with `If-Match` | Link to current resource, profile/form template |
| Create cancellation request | `POST /.../cancellation-requests` | Relation to cancellation-requests collection |
| Delete resource | `DELETE → 204` if completed | Client navigates to collection/other resource |
| Resource absent | `404` | Problem Details may include support links where useful |
| Conflict | `409` or `412` depending on rule | Link to resource to fetch fresh state |

### 201 Created and Location

When creating resources, preserve `201` and `Location` semantics:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{"items":[{"sku":"A1","quantity":1}]}
```

```http
HTTP/1.1 201 Created
Location: /orders/125
Content-Type: application/hal+json

{
  "id": "125",
  "status": "PENDING",
  "_links": {
    "self": {"href": "/orders/125"},
    "collection": {"href": "/orders"}
  }
}
```

Returning a body on `201` is optional, yet returning HAL with `_links.self` lets clients continue immediately. `Location` retains its own HTTP meaning; never drop it just because the body has `self`.

### 202 Accepted and Job Monitoring

```http
HTTP/1.1 202 Accepted
Location: /report-jobs/j-22
Content-Type: application/hal+json

{
  "id": "j-22",
  "status": "QUEUED",
  "_links": {
    "self": {"href": "/report-jobs/j-22"}
  }
}
```

Once the job completes, `GET` on the job can expose a `result` relation to the file/report, sparing clients from hardcoding download paths.

## 15. HAL Pagination: next/prev and Bounding Item Counts

Hypermedia excels at **collection pagination**. Clients follow `_links.next.href` rather than computing `page + 1` or constructing cursor queries.

```json
{
  "_links": {
    "self": {"href": "/orders?status=PAID&page=1&size=2"},
    "first": {"href": "/orders?status=PAID&page=0&size=2"},
    "prev": {"href": "/orders?status=PAID&page=0&size=2"},
    "next": {"href": "/orders?status=PAID&page=2&size=2"}
  },
  "_embedded": {
    "orders": [
      {
        "id": "125",
        "status": "PAID",
        "_links": {"self": {"href": "/orders/125"}}
      },
      {
        "id": "124",
        "status": "PAID",
        "_links": {"self": {"href": "/orders/124"}}
      }
    ]
  }
}
```

Only emit `next` when the server confirms more items exist. When filters or sorts apply, **the next link must preserve them**. Never emit a generic `next` pointing to an unfiltered set.

### Total Counts Are Optional

An API needing only `hasNext` can query `size + 1` rows and emit `next`, skipping expensive `COUNT(*)` queries. HAL never requires `totalItems` or `totalPages`.

If clients genuinely need exact totals via Spring Data `Page<T>` + `PagedResourcesAssembler`, measure `COUNT` cost on large datasets first. With `Slice<T>` or keyset/cursor pagination, build `next` from opaque tokens or last-row anchors.

### Cursor URLs and Security

```json
{
  "_links": {
    "next": {
      "href": "/orders?status=PAID&size=20&cursor=opaque-signed-token"
    }
  }
}
```

Clients should **follow the exact returned href** with proper URL encoding, never decoding/altering cursors to switch tenants or skip pages. Servers must re-verify authorization, bind tokens to filters/sorts, validate token integrity/TTL, and handle stale cursors per contract.

## 16. PagedModel and PagedResourcesAssembler in Spring

With Spring Data, repositories/services often return `Page<OrderView>`, converted to paginated hypermedia models.

Sketch:

```java
import org.springframework.data.domain.Page;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.data.web.PagedResourcesAssembler;

@GetMapping(value = "/paged", produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<EntityModel<OrderView>> paged(
        Pageable pageable,
        PagedResourcesAssembler<OrderView> pageAssembler) {

    Page<OrderView> page = orders.findVisiblePage(pageable);
    return pageAssembler.toModel(page, orderModelAssembler);
}
```

This **illustrative method** belongs inside a controller injecting `orders` and `orderModelAssembler` with proper route mappings and Spring Data Web/Spring HATEOAS setup. `orders.findVisiblePage` must enforce tenant/access filters and page-size caps. `PagedResourcesAssembler` comes from Spring Data Web integration rather than core HAL.

**Do not assume this is cost-free:** `Page<T>` carries totals, causing `COUNT` queries in many repositories. For "load more" UIs, prefer `CollectionModel` with `next` driven by `Slice`/cursor instead of paying unnecessary count costs.

### Page Bounds Remain a Server Responsibility

- Publish `defaultSize`, `maxSize`, and permitted sorts/filters.
- Validate parameters at the API boundary, not solely in HAL links.
- Avoid deep offsets or adopt cursors where needed.
- Never embed thousands of JPA entities in `_embedded`.
- Test that `next` disappears when data ends and `prev`/`first` match pages accurately.

## 17. HAL _embedded and Performance Trade-Offs

Embedding reduces network round-trips at the expense of server load. Choose **balanced embedding levels**.

### Two Strategies

**Link only:**

```json
{
  "id":"123",
  "_links":{
    "self":{"href":"/orders/123"},
    "shipment":{"href":"/shipments/sh-7"}
  }
}
```

The client GETs shipment only if needed. Payload stays small, and shipment retains independent caching/ETag and authorization.

**Embed shipment:**

```json
{
  "id":"123",
  "_links":{
    "self":{"href":"/orders/123"},
    "shipment":{"href":"/shipments/sh-7"}
  },
  "_embedded":{
    "shipment":{
      "id":"sh-7",
      "status":"IN_TRANSIT",
      "_links":{"self":{"href":"/shipments/sh-7"}}
    }
  }
}
```

The client gets shipment status immediately, yet responses grow larger and may require extra joins/calls. **Never embed unbounded nested relationships**; that triggers cyclic graphs, bloated payloads, and data leaks.

### Pragmatic Guidelines

- Embed small resources frequently rendered together and permitted for the caller.
- Link to large, rarely accessed resources or those with distinct lifecycles/caching.
- If supporting request-driven include/embed parameters, cap depth and allowlisted relations.
- Use DTOs/projections and batch queries to prevent N+1 issues.
- Measure payload bytes, DB query counts, p95 latency, serialization CPU, and memory.

## 18. Link Headers and HAL Can Complement Each Other

HTTP provides the `Link` response header to express relationships even when bodies are not HAL.

```http
GET /orders?page=1&size=20 HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </orders?page=2&size=20>; rel="next"
Link: </orders?page=0&size=20>; rel="prev"
```

APIs already using HAL bodies typically treat `_links` as their primary navigation source. If using both `Link` headers and `_links`, **never let them contradict each other**. Headers are especially useful for `HEAD` requests or non-hypermedia response bodies.

Never rely on `Link` headers to bypass authentication/authorization or disclose sensitive URLs. Target endpoints still verify permissions when clients follow links.

## 19. Caching, ETag, and User-Dependent Representations

With HAL, responses carry not only domain data, but also **links conditioned on state, permissions, feature flags, or locale**. Cache keys and validators must reflect the exact served representation.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-123-v8-policy-r3"
Cache-Control: private, no-cache
Vary: Accept

{
  "id": "123",
  "status": "PENDING",
  "_links": {
    "self": {"href": "/orders/123"},
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/orders/123/cancellation-requests"
    }
  }
}
```

The `ETag` above is illustrative, not a fixed hashing rule. If links change due to user permissions or order status while the ETag stays unchanged, caches may serve stale representations. Likewise, misconfigured shared caches can expose links or properties to unauthorized users.

Key considerations:

1. `Cache-Control: private` restricts shared caches; `no-cache` forces revalidation before reuse. Use `no-store` for sensitive data that must not be stored.
2. `Vary` lists request headers that actually alter representations, such as `Accept`; never use `Vary` as a substitute for per-user authorization/cache partitioning.
3. `ETag` validators must match specific representation variants; `If-None-Match` can yield `304 Not Modified` per HTTP rules.
4. Permissioned links are **navigation hints**, not security boundaries; cache cross-contamination remains a privacy risk.
5. Link freshness is never guaranteed post-response. Clients must handle `409`, `412`, `403`, or `404` when following links.

## 20. Authentication, Authorization, and Security Boundaries

### A Link Is Not a Capability Token

```json
{
  "_links": {
    "admin": {"href": "/admin/orders"}
  }
}
```

Seeing a path never grants access. Emitting an admin link to an unprivileged user is a UX bug or **information disclosure**, yet even with links hidden, endpoints must enforce security.

### Security Principles

- **Authenticate every protected request**, even when clients follow links from authenticated resources.
- **Authorize per resource and action** at execution time.
- **Never trust client-built or tampered URIs/hrefs** as authority.
- **Restrict links to sensitive resources** when disclosing existence or IDs is unauthorized.
- **Never embed access tokens or secrets in URLs**: URLs leak into logs, browser history, referrers, and telemetry.
- **Guard external URLs** if automated clients/agents follow links; prevent SSRF, open redirects to untrusted hosts, and data exfiltration.
- **Avoid building absolute URLs from untrusted `Host`/`X-Forwarded-*` headers** behind proxies.
- **Control embedding**: permission to read a parent resource never automatically grants reading all related resources.
- **Test cross-tenant isolation** across fields, `_links`, and `_embedded`.

### Caution with Automated Link-Following Clients

Hypermedia guides link selection, yet an automated agent blindly invoking state-changing methods across links causes unintended side effects. Before POST/PATCH/DELETE, require business logic, validation, idempotency keys where needed, and explicit confirmation. Never treat every link as an executable command.

## 21. Versioning: Links Reduce URI Coupling Without Eliminating Breaking Changes

Different changes carry different impacts:

| Change | Compatibility Potential | Conditions |
|---|---|---|
| Moving `/orders/123` to `/sales/orders/123` while keeping entry point/rel | Easier compatibility for link-following clients | Clients genuinely follow `href` instead of hardcoding URLs |
| Adding a new relation to `_links` | Additive change | Clients ignore unknown relations |
| Renaming `self` to `item` | Potentially breaking | Clients expect the old relation |
| Renaming custom relations or relation URIs | Potentially breaking | Clients rely on documented relations |
| Changing `_embedded.orders` from array to object | Breaking risk | Contracts and parsers must align |
| Switching media type from plain JSON to HAL | Potentially breaking | Old clients do not understand `_links`/`_embedded` |
| Omitting a link due to revoked role or state change | Normal runtime behavior if contracted | Clients handle optional relations |
| Changing the HTTP method required by an action | Breaking for acting clients | Requires docs/profiles, migration, and tests |
| Adding `ETag` or `profile` relation | Usually additive | Preserves existing representation |

**Design tolerant consumers**: match relations semantically, ignore unknown relations, handle absent links, and rely on HTTP status codes for flow control.

Avoid cramming versions into every link arbitrarily; manage versions of **representations/profiles, relation semantics, endpoint contracts, and compatibility** under a published API strategy.

## 22. Using OpenAPI Alongside HAL

HAL focuses on **representations and navigation links**. OpenAPI supplies **endpoint contract definitions**: paths, methods, query/body parameters, security, statuses, content types, and schemas.

They complement each other.

Illustrative OpenAPI 3.1 excerpt:

```yaml
openapi: 3.1.0
info:
  title: Orders Hypermedia API
  version: 1.0.0
paths:
  /orders/{orderId}:
    get:
      summary: Fetch an order with hypermedia links
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Accessible order
          content:
            application/hal+json:
              schema:
                $ref: "#/components/schemas/OrderHal"
        "404":
          description: No visible resource
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"

components:
  schemas:
    HalLink:
      type: object
      required: [href]
      properties:
        href:
          type: string
          format: uri-reference
        templated:
          type: boolean
        type:
          type: string
        title:
          type: string
    OrderHal:
      type: object
      required: [id, status, _links]
      properties:
        id:
          type: string
        status:
          type: string
        _links:
          type: object
          properties:
            self:
              $ref: "#/components/schemas/HalLink"
          additionalProperties: true
```

This is an **illustrative snippet** omitting `Problem` and security schemes. In real HAL APIs, a relation can be **an object or an array of links**; if both are permitted, model it accurately with `oneOf` or matching schema rules. If `self` is guaranteed to be a single link, tighten its schema accordingly.

### OpenAPI Does Not Automatically Make Clients Follow Links

OpenAPI describes operations without turning clients hypermedia-driven. Also document:

- Entry point and relation definitions.
- Required vs. state/permission-optional links.
- Method/body contracts for actions.
- Pagination and URI template rules.
- Handling absent links, vanished links, `403/409/412`, and validation.
- Consumer tests verifying actual link-relation traversal.

## 23. Testing HAL with Spring MockMvc

### What to Verify

| Scenario | Key Assertion |
|---|---|
| GET valid order | `200`, `Content-Type: application/hal+json` |
| Order resource | `_links.self.href` exists and targets the right resource |
| Collection | `_embedded.orders` includes only permitted items |
| Paginated with more items | `_links.next.href` preserves filter/sort/size |
| Final page | Does not emit an invalid `next` link |
| Order eligible for cancellation | Cancellation-request relation present when authorized |
| Ineligible order | Relation omitted |
| Unauthorized user | No leaked data, IDs, or links; 403/404 per policy |
| Following link after state change | POST/PATCH re-checks permissions and returns 409/412 |
| Reverse proxy | Links use safe, accurate public scheme/host/base path |
| Unsupported media type | Negotiated per contract; never plain JSON disguised as HAL |
| Per-user caching | Never serves another user's private links |
| Older client version | Ignores new relations and keeps working |

### MockMvc Example

```java
import org.springframework.hateoas.MediaTypes;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/orders/{id}", "123")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value("123"))
    .andExpect(jsonPath("$._links.self.href").exists());

mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

Test suites must run against real controllers/services/security fixtures or proper mocks. These assertions check only a slice; verify specific `href` values (or path/rel pairs), `_embedded` shape, state-based link shifts, and that clients **follow links** rather than fabricating URLs.

### Relation Traversal Test

Consumer test pseudocode:

```text
entry = GET("/api", Accept="application/hal+json")
ordersHref = entry._links.orders.href

page = GET(ordersHref, Accept="application/hal+json")
assert page._links.self.href exists

if page._links.next exists:
    nextPage = GET(page._links.next.href)
    assert nextPage is a valid HAL collection

for each embeddedOrder in page._embedded.orders:
    detail = GET(embeddedOrder._links.self.href)
    assert detail.id == embeddedOrder.id
```

The strongest verification: when the server changes paths while preserving relations and contract payloads, link-following clients keep working seamlessly.

## 24. Avoiding Domain Exposure and Link-Generation Overhead

A HAL controller can tempt learners into thinking "just wrap everything in EntityModel." Before production, review:

- **DTOs:** expose only authorized fields; never return JPA entities.
- **Lazy loading:** serializers/assemblers can trigger extra queries, causing N+1 issues.
- **Link generation:** building thousands of absolute URLs increases CPU and payload size.
- **Embedding depth:** avoid circular references like order → customer → orders.
- **Media type negotiation:** avoid inconsistent plain JSON vs. HAL responses when clients specify Accept.
- **Pagination bounds:** cap collection sizes before assembling `_embedded`.
- **Cache integration:** permission- and feature-flag-dependent links need accurate invalidation/variance.
- **Traceability:** capture API/profile versions and request IDs when debugging broken links.
- **Resilience:** links pointing to other services may return 503; build fallback UX without guessing fallback URLs.

Benchmark **query count, serialization time, response bytes, p95 latency, and link-follow success rates**, not just `EntityModel` construction time.

## 25. When to Choose HAL and Spring HATEOAS

### When HAL Is Worth Considering

1. **Clients traverse multi-state business workflows** and discover valid relations/actions per state.
2. **Routes may evolve** and decoupling multiple consumers from URL paths matters.
3. **Related resources** benefit from bounded embedding to trim round-trips.
4. Teams already use Spring MVC/Boot and want `WebMvcLinkBuilder`, assemblers, and HAL serialization.
5. API and client teams are ready to invest in **link relation contracts**, profiles, and contract tests.
6. Public/multi-channel APIs need entry points and relation-driven navigation on high-value flows.

### When Simpler Alternatives Make More Sense

- Small CRUD APIs with few consumers, stable URIs, and no dynamic workflows.
- Clients/code generators with poor HAL support, where adding a relation layer only adds friction.
- Large payloads, deep nesting, or strict performance budgets where `_embedded` bloats traffic.
- Simple backends with rare route shifts where OpenAPI + typed SDKs deliver acceptable coupling.
- Workflows needing rich runtime **forms/actions**, where plain HAL lacks metadata and HAL-FORMS or Siren fits better.
- Organizations lacking ownership of relation semantics; emitting `_links` while clients still hardcode URLs adds zero value.

### Architectural Decision Matrix

| Criterion | JSON + OpenAPI | HAL + Spring HATEOAS | HAL-FORMS / Action Formats |
|---|---|---|---|
| Initial complexity | Low | Medium | Higher |
| Relation-driven navigation | Custom if added | Natural, explicit | Explicit |
| Embedded resources | Custom | Built-in `_embedded` | Format-dependent |
| Runtime method/body descriptions | Primarily via OpenAPI | Not complete with `_links` alone | Described in templates/actions |
| Client tooling | Broad | Needs HAL-aware clients | Depends on format support |
| Reducing hardcoded URIs | Low unless links returned | High when clients follow links | High when clients understand actions |
| Payload/serialization overhead | Schema-dependent | Adds links/embedded | Adds action metadata |
| Contract governance effort | Paths/schemas | Paths/schemas + rels/profiles | Adds methods/forms/runtime affordances |

**No single choice fits every application.** Trade-offs depend on client experience, workflow volatility, team skills, performance, and need for runtime discovery.

## 26. Plan for Introducing HAL to an Existing Plain JSON API

An existing API returns:

```json
{
  "id": "123",
  "status": "PAID",
  "totalMinor": 850000
}
```

When adding HAL, pay close attention to **content negotiation and backward compatibility**. Abruptly flipping `application/json` to `application/hal+json` or wrapping a collection array in `_embedded.orders` will break legacy parsers.

### Controlled Rollout Roadmap

1. **Audit clients:** which SDKs or apps depend on old shapes, Accept headers, and caching?
2. **Set goals:** do you need route flexibility, pagination, state-driven relations, or merely self links?
3. **Define profile/relation contract:** specify entry point, relation URIs, presence states, and optionality rules.
4. **Build representation models/assemblers:** enforce permissions, DTO projections, and N+1 guards.
5. **Run HAL alongside plain JSON** if contracted: clients sending `Accept: application/hal+json` receive HAL while legacy clients receive plain JSON with accurate `Content-Type`; or introduce an approved versioned endpoint/representation.
6. **Update OpenAPI and SDKs:** clients follow link relations and errors instead of concatenating URLs.
7. **Contract-test both variants:** negotiation precedence, security, caching, and proxy-generated links.
8. **Canary and monitor adoption:** measure which clients actually send Accept HAL and follow links.
9. **Deprecate legacy formats on a schedule** once consumers migrate, communicating timelines and versioning clearly.

### Two Representations for the Same Resource

```http
GET /orders/123
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"123","status":"PAID","totalMinor":850000}
```

```http
GET /orders/123
Accept: application/hal+json

HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id":"123",
  "status":"PAID",
  "totalMinor":850000,
  "_links":{"self":{"href":"/orders/123"}}
}
```

This is an **implementation choice**, not automatic behavior from adding the Spring HATEOAS starter. It requires controllers/message converters or configuration supporting both variants, plus `Vary: Accept` caching.

## 27. Case Study: State-Driven Refund Workflow

### Context

An e-commerce API supports refunds:

1. Client views the order.
2. If paid and eligible, client submits a refund request.
3. Server creates a `refund-request` resource with ID, status, and tracking links.
4. Once processed, the refund resource can link to a receipt or related transaction.

### HAL Design

Step 1 — View order:

```http
GET /orders/123
Accept: application/hal+json
```

```json
{
  "id": "123",
  "status": "PAID",
  "_links": {
    "self": {"href": "/orders/123"},
    "https://api.example.test/rels/refund-requests": {
      "href": "/orders/123/refund-requests"
    }
  }
}
```

Step 2 — The client knows from the contract/profile that **creating a refund request** is a POST to this collection with required body, authorization, and idempotency key:

```http
POST /orders/123/refund-requests
Content-Type: application/json
Idempotency-Key: refund-order-123-01

{"amountMinor":250000,"reason":"PARTIAL_RETURN"}
```

```http
HTTP/1.1 201 Created
Location: /refund-requests/rf-901
Content-Type: application/hal+json

{
  "id": "rf-901",
  "status": "PENDING_REVIEW",
  "amountMinor": 250000,
  "_links": {
    "self": {"href": "/refund-requests/rf-901"},
    "order": {"href": "/orders/123"}
  }
}
```

Step 3 — Client follows `self` to monitor progress:

```json
{
  "id": "rf-901",
  "status": "APPROVED",
  "_links": {
    "self": {"href": "/refund-requests/rf-901"},
    "order": {"href": "/orders/123"},
    "receipt": {"href": "/refund-requests/rf-901/receipt"}
  }
}
```

Clients navigate via links, yet **must never assume** seeing a link grants refund permission, skips idempotency, or guarantees success. Servers re-check state and permissions and return `403/409/412` if conditions changed.

### Design Trade-Offs

- **Pros:** clients discover refund/receipt resources by relation; URLs can change with minimal impact to link-following clients.
- **Cons:** requires a relation catalog, action contracts, serializers, SDK compatibility, cache management, and auth checks.
- **HAL limitation:** POST method/body stays outside plain HAL links; use OpenAPI, profiles, or HAL-FORMS if needed.
- **Acceptance criteria:** clients follow links accurately, authorization runs on POST, retries never create duplicate refunds, and responses carry proper statuses/Location.

## 28. Practice Exercises

### Exercise A — Representation Analysis

Given response:

```json
{
  "id": "p-44",
  "name": "USB-C Hub",
  "_links": {
    "self": {"href": "/products/p-44"},
    "category": {"href": "/categories/accessories"},
    "related": [
      {"href": "/products/p-45"},
      {"href": "/products/p-46"}
    ]
  }
}
```

Answer:

1. Which fields are domain properties and which are hypermedia?
2. Why is `related` an array while `self` is an object?
3. If `/products/p-44` moves to `/catalog/products/p-44`, does a client following `self.href` need code changes?
4. Can a client send `DELETE` to `self.href` solely because the link exists?
5. Should the two related products be embedded in `_embedded` if the UI always renders their names/prices? When should they not be?

### Exercise B — Spring HATEOAS Implementation

Write a `GET /books/{id}` controller returning `EntityModel<BookView>` with:

- `self` pointing to the current resource.
- `collection` pointing to `GET /books`.
- `author` pointing to `GET /authors/{authorId}` when the caller may view the author.
- If `status=AVAILABLE` and the user may reserve, add a relation to the reservation-requests collection.

Then write tests verifying HAL media type, self/collection links, and reserve relation presence/absence by state and role. **Do not stop at testing links while skipping authorization on the reservation POST.**

### Exercise C — Choosing HAL vs. Plain JSON

An enterprise has three client groups:

- Mobile app using OpenAPI-generated SDKs expecting stable endpoints.
- Internal dashboard managing approval workflows where step transitions change frequently.
- Batch system periodically pulling order lists.

Select plain JSON, HAL, or a richer affordance format for each group. Explain parser/relation maintenance cost, backward compatibility, and practical hypermedia benefits.

### Exercise D — Pagination and Caching Considerations

Design `GET /orders?size=20&cursor=...` returning HAL:

1. `_embedded.orders` holds at most 20 items, each with `self`.
2. `next` exists only when another page remains.
3. Omit `totalElements` if the UI does not need it.
4. Cursors never grant permissions and cannot be tampered with to read other tenants.
5. Caching never leaks permission-dependent links across users.
6. Test order state changing between GET and POST on an emitted link.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding `_links.self` and claiming full HATEOAS | Clients still hardcode all URLs/actions | Design entry points, relations, and link-following consumers |
| Undocumented custom relation names | Clients cannot determine link meaning | Publish relation URIs/profiles |
| Treating HAL links as HTTP method specs | Clients do not know how to send POST/PATCH | Use OpenAPI, profiles, HAL-FORMS, or action formats |
| Treating links as access grants | Unauthorized access when routes omit re-checks | Enforce auth and business rules on every request |
| Generating links from untrusted Host headers | Link/redirect poisoning | Configure trusted proxies/base URLs |
| Embedding deep multi-level relationships | N+1 queries, cycles, bloated payloads | Embed selectively with bounded depth |
| Paging with `Page` when clients only need next | Unnecessary COUNT query overhead | Use Slice/size+1/cursor appropriately |
| `next` dropping filters or tenant scope | Wrong results or data leaks | Preserve query/scope and enforce permissions |
| Shared caching on user-specific link responses | Leaks permissions/identity | Use private/no-store and scoped cache keys |
| Hardcoding `href` after initial discovery | Loses hypermedia flexibility | Follow links each time needed and tolerate absence |
| Sudden media type switch | Older clients fail parsing | Negotiation/migration/versioning |
| Skipping tests for `_links` and `_embedded` | Broken response links ship undetected | Contract-test structure and traversal |
| Calling custom `links` JSON `application/hal+json` | HAL clients fail to read links | Follow HAL schema and content negotiation |
| Embedding tokens in URIs for "easy link following" | Tokens leak in logs/history/referrers | Pass credentials via proper auth mechanisms |
| Ignoring HTTP status because body has links | Clients mishandle errors | Preserve 201/202/204/4xx/5xx semantics |

## 30. Pre-Release Checklist for a HAL API

- [ ] Concrete benefits of hypermedia over JSON + OpenAPI are established.
- [ ] `Content-Type`/`Accept` align with `application/hal+json` or chosen media type.
- [ ] HAL resources carry appropriate `_links` with documented, stable relations.
- [ ] `self` and other relations resolve to accurate public URIs, including through gateways/context paths.
- [ ] Clients have an entry point and genuinely navigate via relations.
- [ ] Links can be absent due to state/permissions; clients handle absence gracefully.
- [ ] Every endpoint/action re-checks auth, business state, and concurrency.
- [ ] HAL links are never confused with POST commands; action contracts specify methods/bodies clearly.
- [ ] Collection `_embedded` enforces size limits, DTOs, and access control.
- [ ] `next/prev` preserve filters/sorting/cursors; counts omitted if unneeded by UI.
- [ ] ETags/caching reflect representations and permission-varying links.
- [ ] URLs are never constructed from untrusted proxy headers and never embed tokens in hrefs.
- [ ] OpenAPI/profiles document statuses, methods, requests/responses, and link relations.
- [ ] Spring HATEOAS serializers, assemblers, and relation metadata are tested.
- [ ] Tests cover HAL JSON, link traversal, auth, state races, pagination, and proxy URLs.
- [ ] Migration path avoids breaking older consumers via media type or schema shifts.
- [ ] Payload size, query counts, p95 latency, and client link-following adoption are measured.

## 31. Conclusion

**HAL is a lightweight hypermedia representation format; Spring HATEOAS is a toolkit helping Spring applications build links and representation models.** Together they make APIs discoverable, reduce hardcoded URIs, and express resource relationships—especially across collections and stateful workflows.

However, **HAL does not fully describe arbitrary actions, grant permissions, or replace HTTP methods/statuses, OpenAPI, or concurrency controls**. To deliver value, clients must follow real relations/hrefs, API teams must govern relations stably, and servers must maintain strict security, pagination, caching, and testing.

Adopt HAL/Spring HATEOAS when **navigation links and affordances** genuinely solve consumer problems. For small APIs with stable URIs where JSON + OpenAPI suffice, a simpler design is often the better architectural choice.
