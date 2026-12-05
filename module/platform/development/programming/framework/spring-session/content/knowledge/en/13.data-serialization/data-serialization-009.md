# Avoid Storing Connections, Requests, Open Resources, and Context-Bound Entities

Spring Session allows an application to retain data across multiple HTTP requests via `HttpSession` or `WebSession` attributes. When using Redis, JDBC, or another shared repository, session data must be converted into a form that the repository can store and restore. Consequently, a session attribute must not merely work inside the current request; it must also be serializable, exist independently of the request lifecycle, and be safely readable from another instance.

Never directly store objects tied to open resources or execution contexts, such as `HttpServletRequest`, `HttpServletResponse`, JDBC `Connection`, `EntityManager`, Hibernate `Session`, streams, sockets, file handles, threads, or ORM entities still bound to a persistence context. These objects are usually non-serializable; even if a library manages to serialize part of them, they may still carry references to a container, transaction, connection pool, or process-local resource. Store identifiers and small, stable data; when a new request arrives, use those identifiers to load resources or entities inside the proper request and transaction.

## 1. Why Does Session Data Need to Exist Independently?

In a single-server application, developers sometimes inadvertently rely on objects remaining on a single process's heap. With Spring Session, sessions can be stored in Redis or JDBC and restored by a different instance. This makes the requirement explicit: session attributes must be data capable of crossing request, process, and time boundaries.

For example, request A loads an `OrderEntity` from a JPA repository. The entity may contain lazy proxies, a reference to the persistence context, or bidirectional relationships to many other entities. Storing the raw entity in the session means request B could land on another instance where request A's `EntityManager` no longer exists. When code accesses a lazy attribute, the application can throw `LazyInitializationException`; if the serializer attempts to traverse the object graph, it may load excessive data or hit circular references.

Similarly, a `Connection` borrowed from a connection pool is only valid for its allocated span and must normally be closed/returned to the pool once the transaction or operation completes. Storing a connection in the session can hold the resource too long, fail serialization, and cannot be used safely on another instance.

The design principle is:

- Sessions hold small business state needed across requests, such as a cart ID, UI preference, or workflow identifier.
- Databases and dedicated services hold durable data, transactions, and resources with their own lifecycles.
- Each request opens, uses, and releases resources within the framework-managed scope.
- The next request reloads required data by ID, then maps it to a DTO suited to the screen or operation.

## 2. Categories of Objects That Should Not Be Placed in Sessions

| Object Category | Examples | Why Unsuitable |
| --- | --- | --- |
| Servlet request/response | `HttpServletRequest`, `HttpServletResponse`, `ServletInputStream` | Tied to a specific request/response and container-managed lifecycle |
| JDBC resources | `Connection`, `Statement`, `ResultSet` | Tied to a single process's pool, transaction, and connection state |
| JPA/Hibernate context | `EntityManager`, Hibernate `Session`, `PersistenceContext` | Manages identity map, dirty checking, and lazy loading within one transaction/context |
| Context-bound ORM entities | Entities with lazy proxies or large graphs | Can carry proxies, large object graphs, stale state, or non-serializable references |
| Open I/O | `InputStream`, `OutputStream`, `Reader`, `Writer`, `Socket`, channels | Represents active live resources, not state restorable from a session |
| OS resources | `File`, file descriptors, locks, process handles | Dependent on host machine, paths, permissions, and current process lifecycle |
| Concurrency primitives | `Thread`, `ExecutorService`, `Future`, locks, semaphores | Execution semantics cannot be safely restored on another request or instance |
| Per-request framework objects | Request context, transaction synchronization, temporary security helpers | Can retain references to threads, containers, or short-lived resources |

Do not use whether a class implements `Serializable` as the sole criterion. An object can implement `Serializable` yet still contain meaningless state when restored, excessive payload size, references to external resources, or a structure incompatible across application versions.

Spring Security may store `SecurityContext` in the session as part of session-based authentication. This is an integration designed for the framework to manage. Do not manually copy custom authentication objects or raw tokens into the session outside the configured security mechanism; use `SecurityContextRepository` and appropriate Spring Security components.

## 3. Requests and Responses Exist Only for One Processing Turn

`HttpServletRequest` and `HttpServletResponse` are created by the Servlet container per request. They expose headers, parameters, body, cookies, client address, and response writing. When the request finishes, the container may reuse or release internal structures. Never treat request/response objects as data objects that can be retained for later requests.

Incorrect example:

```java
@PostMapping("/remember-request")
public void rememberRequest(HttpServletRequest request) {
    request.getSession().setAttribute("lastRequest", request);
}
```

This example places a container-bound object into the session. The repository may fail during serialization; even if a custom mechanism kept the reference in memory, the subsequent request has no valid way to use the old request as the current request.

Extract only the values you need to keep as simple data:

```java
@PostMapping("/remember-search")
public String rememberSearch(@RequestParam String keyword,
                              HttpSession session) {
    session.setAttribute("lastSearchKeyword", keyword);
    return "redirect:/search";
}
```

If you must keep information about a request for later processing, store only selected and normalized fields, such as a correlation ID, a validated internal URI, or a search parameter. Never store full headers, cookies, request bodies, or credentials in the session. Those can contain secrets, personal data, or large payloads.

For asynchronous processing, do not pass request/response into background tasks and store them in the session. Copy required values into an immutable command/DTO, then pass the DTO to the task. If a workflow must continue after the request finishes, store job state and job ID in a database or job store; subsequent requests look up status by that ID.

## 4. Never Store Connections, Transactions, or EntityManager

A JDBC `Connection` is normally borrowed from a pool for the scope of a transaction or data operation. Upon completion, the application returns the connection to the pool. A connection object is not data; it is a handle to a live resource inside one process. Storing it in a session can hold connections across requests, causing pool exhaustion, deadlocks, or serialization failures.

Similarly, `EntityManager` and Hibernate `Session` manage the persistence context: tracked entities, dirty state, first-level cache, and lazy relationships. A persistence context is designed around transaction/unit-of-work scope, not a user's login lifetime. Keeping it in a session causes stale entities, retains large references, and violates transaction boundaries.

Incorrect example:

```java
@Transactional
public void saveContextInHttpSession(HttpSession httpSession) {
    EntityManager entityManager = ...;
    httpSession.setAttribute("entityManager", entityManager);
}
```

Even when code can obtain an `EntityManager`, storing it in the session violates its lifecycle. Let Spring manage transactions and persistence contexts via `@Transactional` and dependency injection.

Correct example: store the ID of the object to continue working on, then reload the entity in a fresh transaction:

```java
@Service
class OrderQueryService {

    private final OrderRepository orderRepository;

    OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    OrderSummary loadSummary(Long orderId) {
        OrderEntity order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        return new OrderSummary(
                order.getId(),
                order.getStatus().name(),
                order.getTotal());
    }
}
```

The session only needs to store `orderId` if the user needs to return to that order. Each request invokes the service, which opens an appropriate transaction, loads the entity, and maps it to `OrderSummary`. The transaction finishes once the required data has been converted into a DTO.

## 5. ORM Entities and Lazy Proxies

A JPA entity may implement `Serializable`, yet that does not make an entity a good session DTO. Entities typically model persistence structures and can contain:

- `@OneToMany`, `@ManyToOne`, `@ManyToMany` associations creating large object graphs or circular references.
- Lazy proxies tied to the ORM provider and persistence context.
- Dirty tracking state or snapshots managed by Hibernate.
- ORM-specific collection wrappers.
- Sensitive attributes or internal fields unnecessary for session transport.

Serializing an entity can fail on unserializable proxies, trigger unintended data loading, or bloat the session. Even if deserialization succeeds, the entity remains detached from the old persistence context. Mutating that object will not automatically persist to the database; the application must load the entity inside a current transaction and update it through a repository/service.

Anti-pattern:

```java
OrderEntity order = orderRepository.findById(orderId).orElseThrow();
session.setAttribute("currentOrder", order);
```

Replace with one of two options:

```java
session.setAttribute("currentOrderId", orderId);
```

Or if the UI needs a small, non-sensitive snapshot:

```java
OrderSummary summary = orderQueryService.loadSummary(orderId);
session.setAttribute("currentOrderSummary", summary);
```

A DTO snapshot should only be used for temporary display information. When updating an order, reload the entity by ID inside a transaction to verify ownership, current status, and business rules. Never trust an old session snapshot as the source of truth for prices, inventory counts, payment status, or access permissions.

## 6. Open Resources Must Have Clear Ownership and Closing Points

Resources like streams, sockets, file handles, and locks have distinct lifecycles. They must normally be opened, used, and closed within the same execution flow or bounded management scope. A session can live for minutes or hours; open resources should never be held that long.

File reads should use try-with-resources:

```java
byte[] preview;
try (InputStream input = fileStorage.open(documentId)) {
    preview = input.readNBytes(4096);
}

session.setAttribute("documentPreview", preview);
```

Here only a small preview payload is kept; `InputStream` closes before the request finishes. For larger files, store `documentId` or an object key and read from storage again when needed rather than placing raw byte arrays into the session.

Never store a `Socket` to resume communication on a later request. Use a messaging service or connection manager with its own lifecycle and reconnect logic. Never store a `Lock` or `Semaphore` in a session to synchronize across instances; in-JVM synchronization primitives do not create distributed locks. If business logic needs distributed locking, use a dedicated mechanism with leases, timeouts, and disconnect handling.

## 7. Choosing Between IDs, DTOs, and Small State

When deciding whether an attribute belongs in a session, identify precisely what the next request needs to know.

| Data to Retain | Suitable Storage | How Next Request Uses It |
| --- | --- | --- |
| Currently viewed order | `orderId` | Loads order and checks ownership |
| Small cart being edited | List of product IDs and quantities | Verifies products/prices/stock from database before checkout |
| Search filters | Small DTO with keyword, sort, page | Builds a new query from saved criteria |
| File being processed | Storage key or job ID | Reopens file or checks job status |
| Temporary display result | Small snapshot DTO | Displays as snapshot; reloads primary source for actions |
| JDBC connection | Do not store | Borrows from data source inside a fresh transaction |
| `HttpServletRequest` | Do not store | Reads current request; extracts only needed fields |
| JPA entity/proxy | Do not store directly | Reloads entity by ID inside a transaction |

A sound session DTO typically has these characteristics:

- Contains only data genuinely needed across requests.
- Small size, holding no large object graph.
- Contains no resource handles or short-lived framework objects.
- Stable structure compatible with the active serializer.
- Free of unnecessary secrets or sensitive data.
- Readable by other instances running the same version or within a rolling deployment window.

## 8. Example: Storing Compact Cart State Instead of Entities and Resources

The following example uses simple DTOs for a session. Types are marked `Serializable` to work with Java-serialization-based configurations; if the application uses JSON or another serializer, ensure these types are compatible with that serializer.

```java
import java.io.Serializable;
import java.util.List;

public record CartLineState(Long productId, int quantity)
        implements Serializable {
}

public record CartState(List<CartLineState> lines)
        implements Serializable {
    public CartState {
        lines = List.copyOf(lines);
    }
}
```

Controller storing compact state:

```java
@PostMapping("/cart/items")
public String addItem(@RequestParam Long productId,
                      @RequestParam int quantity,
                      HttpSession session) {
    CartState current = (CartState) session.getAttribute("cartState");
    if (current == null) {
        current = new CartState(List.of());
    }

    List<CartLineState> updated = new ArrayList<>(current.lines());
    updated.add(new CartLineState(productId, quantity));
    session.setAttribute("cartState", new CartState(updated));

    return "redirect:/cart";
}
```

When displaying or checking out, the service must reload product data from the database to verify that products still exist, check current prices, and validate quantities. Never treat browser-submitted prices or session snapshots as authoritative for payment decisions.

In a real application, merge duplicate product IDs, cap line count and quantities, validate inputs, and prevent unbounded session growth. For carts with long-term business significance or cross-device persistence, store the cart in the database keyed by user/cart ID; keep only the cart ID or reference info in the session.

## 9. Request Scope, Session-Scoped Beans, and MVC Annotations

Spring MVC offers convenient mechanisms that place data into sessions. For instance, `@SessionAttributes` preserves specified model attributes across multiple requests in a controller flow; `@SessionAttribute` reads an existing session attribute. These mechanisms do not make objects safe to serialize. If a model attribute is an entity, request, stream, or connection, the problem remains.

Example:

```java
@Controller
@SessionAttributes("checkoutState")
class CheckoutController {

    @ModelAttribute("checkoutState")
    CheckoutState checkoutState() {
        return new CheckoutState();
    }
}
```

`CheckoutState` must be a small DTO holding values such as checkout step, delivery option, or reference IDs. Do not add `EntityManager`, `OrderEntity` with lazy relations, or the current request to this object.

Similarly, a `session`-scoped bean outlives a single request and may be retained in the session context. Its fields must not hold requests, responses, transactions, or open resources. If you need a request-scoped dependency, let Spring resolve that dependency in the active request's scope; never copy a request-scoped target object into a session-scoped bean.

When a workflow finishes, use the appropriate cleanup mechanism such as `SessionStatus#setComplete()` for `@SessionAttributes`, or remove unneeded session attributes. Clearing stale state reduces session size and keeps old data from lingering longer than necessary.

## 10. Serialization, Rolling Deployments, and Multi-Instance Setups

With Redis/JDBC, one instance writes the session and another may read it back. Session attributes must therefore remain compatible across process boundaries. An object that works only because a class or resource lives on Instance A's heap has no meaning on Instance B.

Common errors include:

- `NotSerializableException` when a Java serializer encounters a non-serializable object or field.
- Serialization failures because the object graph contains proxies, connections, streams, or complex circular references.
- Deserialization failures after deploy due to renamed packages, structural changes, or serializer format mismatches.
- `LazyInitializationException` when code accesses lazy relations after the persistence context has closed.
- Oversized session payloads increasing latency, Redis memory, or JDBC record sizes.

During rolling deployments, old and new instances may read sessions written by each other. Use versioned DTOs if structures must evolve, preserve backward-reading support during transition, and avoid storing fast-changing internal classes. When an incompatible format change is unavoidable, version the DTO, convert on read, or proactively invalidate old sessions according to an announced plan.

Never assume Redis serialization automatically keeps objects compatible across versions. JSON serializers also need governance for type metadata, field renames, enum values, and schema evolution. Run round-trip tests against data created by the previous version before deploying.

## 11. Error Handling and Observability

When errors occur while saving a session, distinguish data-store connectivity errors from attribute serialization errors. Redis may time out while the object is completely valid; conversely, Redis may be healthy while the serializer fails on an incompatible attribute.

Investigation steps:

1. Identify which request created or updated the failing attribute.
2. Inspect the stack trace to separate serialization, deserialization, lazy loading, and Redis/JDBC connectivity failures.
3. List session attributes written during that request; check for framework objects, entities/proxies, or resources.
4. Inspect object graph size and active serializer configuration.
5. Replace unsuitable objects with IDs or compact DTOs, then test reading them on a new request.
6. If the error began after a deployment, check class/schema compatibility across running versions.

Never log full session attributes just to locate a failing object. Log the attribute name, minimal class info, correlation ID, and error type; avoid printing sensitive payloads, cookies, or full session IDs.

## 12. Testing Safe Session Attributes

Tests should verify that data persists and restores across a new request rather than merely inspecting an object within one method.

| Scenario | Outcome to Verify |
| --- | --- |
| Storing a small DTO in session | Next request reads back accurate data |
| Storing an entity ID | Next request loads the entity in a fresh transaction and verifies permissions |
| Attempting to store request/response | Design or tests catch improper object storage before production |
| Attempting to store JDBC connection or stream | Open resources are not stored; resources close within scope |
| Entity with lazy relations | Application does not rely on stale proxies or persistence contexts |
| Reading session on another instance | DTO deserializes cleanly without the original instance's heap |
| Rolling deployment | New version reads old data or follows clear migration/invalidation |
| Workflow completion | Temporary attributes are removed to minimize leftover data |

Using real Redis/JDBC or Testcontainers, create a session via HTTP, capture the cookie from the response, send a subsequent request, and verify state. To test multi-instance behavior, create the session on Instance A and replay that cookie against Instance B. Add serializer round-trip tests and tests using payloads generated by the prior application version if rolling deployments are supported.

## 13. Checklist Before Storing an Attribute in a Session

- Does this data genuinely need to survive across multiple requests?
- Is it small, stable, and serializable by the active serializer?
- Does it hold references to requests, responses, threads, transactions, connections, streams, sockets, file handles, or locks?
- Is it a persistence-context-bound entity/proxy or a large object graph?
- Can an ID or DTO be stored instead?
- Can the next request reload authoritative data from the database/storage in its own transaction?
- Can different instances and application versions deserialize the data?
- Is the data sensitive, or should it be deleted when the workflow finishes?
- Are the attribute's size and lifetime appropriate for session limits?

In Spring Session, the session is a place for compact state spanning requests. Connections, requests, open resources, and persistence contexts belong to distinct lifecycles and must be created and released within their proper scopes. Storing IDs or stable DTOs and reloading data on subsequent requests keeps sessions serializable, shareable across instances, and safe to operate with Redis or JDBC.
