# Reference Identifiers, Derived Data, and Avoiding Excessive Data Duplication

When using Spring Session, session data can be stored in Redis or JDBC so multiple application instances can read and update it together. Every attribute placed in `HttpSession` therefore becomes data that must be serialized, transmitted over the network or written to the store, and read back on subsequent requests. Good design usually keeps the session small: store the necessary identifiers and a bit of UI state; query business data from wherever that data is managed.

This article focuses on how to choose data to place in the session, how to use reference identifiers safely, how to evaluate derived data, and how to avoid copying entire business objects. These principles apply to Spring Session when using a shared store such as Redis or JDBC, even though specific Servlet, cookie, and repository configurations may vary by application.

## 1. Distinguishing session ID, reference identifiers, and session data

These three concepts are related, not interchangeable.

| Component | Example | Purpose | Where it should be managed |
|---|---|---|---|
| Session ID | Opaque value in the session cookie | Helps the server locate the browser's session | Cookie and Spring Session repository |
| Reference identifier | `userId`, `cartId`, `workflowId`, `tenantId` | Points to a business record or context | Session can hold the ID; business store holds the record |
| Derived data | Display name, locale, current step, permission summary | Helps avoid repeated computation or queries | Can be temporarily stored in the session if staleness is acceptable |

**The session ID is not a user identifier or business data.** The browser sends the session cookie; Spring Session uses that value to look up the session in the repository. When running multiple instances, whichever instance receives a request can load the same session from the shared store. Do not parse, modify, reuse, or treat the session ID as a business identifier.

**A reference identifier is a value the application stores inside the session.** For example, the session can hold the ID of the currently selected shopping cart. The cart itself remains in the business database. When displaying the cart, the application uses the ID to load the data and verify whether the current user has permission to access it.

**Derived data is a copy or result computed from other data.** For example, a display name derived from the user profile; effective permissions derived from roles and policies; totals computed from line items. Such values can be helpful for optimizing certain flows, but require a refresh and validation strategy.

An easy rule to apply is: the session holds the context of an interaction session; the database or domain service holds the authoritative business state.

## 2. Prefer storing reference identifiers

Instead of storing the entire `Cart` object, the session only needs to hold `cartId`. This reduces session size, avoids serializing an entire object graph, and ensures the freshest data is always retrieved from the authoritative source.

For example, when a user selects a cart, the application verifies access permissions first and then stores the reference:

```java
public final class SessionAttributeNames {
    private SessionAttributeNames() {
    }

    public static final String ACTIVE_CART_ID = "app.activeCartId";
}
```

```java
@PostMapping("/cart/select")
public void selectCart(
        @RequestParam UUID cartId,
        HttpSession session,
        @AuthenticationPrincipal AppPrincipal principal) {

    // Must verify that the cart is accessible by the current user.
    Cart cart = cartService.requireAccessible(cartId, principal.userId());

    session.setAttribute(
            SessionAttributeNames.ACTIVE_CART_ID,
            cart.id().toString());
}
```

When handling a subsequent request, the application reads the ID, validates the format, and asks the business service to load the cart for the current user:

```java
@GetMapping("/cart")
public CartView currentCart(
        HttpSession session,
        @AuthenticationPrincipal AppPrincipal principal) {

    Object value = session.getAttribute(
            SessionAttributeNames.ACTIVE_CART_ID);

    if (!(value instanceof String cartIdText)) {
        throw new IllegalStateException("No active cart");
    }

    final UUID cartId;
    try {
        cartId = UUID.fromString(cartIdText);
    } catch (IllegalArgumentException ex) {
        session.removeAttribute(SessionAttributeNames.ACTIVE_CART_ID);
        throw new IllegalStateException("Invalid cart identifier in session", ex);
    }

    // The service must verify ownership or access rights on every load.
    return cartService.getViewForUser(cartId, principal.userId());
}
```

`AppPrincipal`, `CartService`, and the return types in the example are illustrative application types. The key point is that `getViewForUser` must perform authorization checks against the current data. The mere presence of an ID in the session does not prove the user is permitted to read that record.

### Principles when using references

- **Check permissions where data is loaded.** Checking when storing the ID is necessary, but permissions can change afterward. Every read or write operation must still verify the user, tenant, and record state.
- **Do not treat hard-to-guess IDs as an authorization mechanism.** UUIDs or opaque IDs reduce guessability, but they do not replace access control checks.
- **Handle stale or invalid references.** A record may be deleted, closed, transferred to another owner, or expired while the session remains active. The application should remove invalid attributes and respond according to business rules.
- **Use stable formats.** UUID strings, short status codes, or simple scalar types generally serialize more easily and remain more compatible across application versions than complex objects.
- **Namespace attribute names.** Names like `app.activeCartId` or `app.checkout.step` reduce the risk of colliding with attributes set by libraries or other parts of the application.

For users logged in with Spring Security, identity is typically already present in the session-integrated `SecurityContext`. Before adding a separate `userId` to the session, establish a clear reason. If you only need to know the current user, retrieve the identity from the principal or active security service. Duplicating an authoritative value in two places introduces inconsistency risk.

## 3. Use derived data intentionally

Not all non-authoritative data has to be excluded from the session. Certain small values that change infrequently and carry meaningful computation or query cost can be stored as a snapshot. This decision should be based on three questions:

1. Does the value change frequently?
2. If an older value continues to be used for a period of time, what is the impact?
3. Is there a simple and reliable way to refresh or invalidate the value?

Examples:

| Data | Suitable to store in session? | How to handle |
|---|---|---|
| UI locale or theme | Usually suitable | Update when the user changes preferences |
| Current step of a short wizard | Suitable if state is small | Validate the step; store important long-term data durably |
| Display name | Possible, if delay is acceptable | Refresh when the profile changes or when loading the profile |
| Permission list | Only with a clear snapshot policy | Include version or short lifetime; re-check when permissions change |
| Balance, price, inventory, payment status | Should not use snapshots for decisions | Read from the authoritative business source during processing |
| Large search results | Not suitable | Store search criteria or a query ID; load results on demand |

Example storing locale:

```java
session.setAttribute("app.uiLocale", locale.toLanguageTag());
```

This value is small, non-sensitive, and typically changes only when the user explicitly selects a language. By contrast, if storing a permission list in the session, the application must account for an administrator revoking permissions while an older session remains active.

### Refreshing snapshots and handling stale data

If a snapshot is genuinely needed, explicitly record its validity conditions. You can use a creation timestamp, a data version, or both:

```java
session.setAttribute("app.permissionSnapshot.version", permissionVersion);
session.setAttribute("app.permissionSnapshot.createdAt", Instant.now().toString());
```

Before using a snapshot for a sensitive operation, the application can compare the version against the current data source or re-query permissions. If it cannot determine whether the snapshot is still valid, discard the snapshot and recompute.

The snapshot's lifetime should be shorter than or aligned with the business tolerance for stale data. Session TTL only controls how long the session can exist; it does not automatically ensure every attribute inside is fresh. A still-valid session can hold outdated display names, settings, or permissions.

When source data changes, choose an appropriate invalidation mechanism: remove the attribute in the update flow, increment the data version so old snapshots are detected, or avoid caching that value in the session altogether. If users can log in across multiple devices, removing an attribute in one session does not necessarily refresh other sessions. For security-related data, determine the invalidation scope across all affected sessions.

## 4. Avoid copying business objects into the session

Storing an entire object often seems convenient because a controller can retrieve it immediately without calling a repository. However, business objects typically contain far more data than the current screen needs, have nested relationships, and change over time.

Cases to avoid:

- **JPA or Hibernate entities.** Entities can carry proxies, lazy associations, circular references, or persistence state. Serializing them can fail, trigger unexpected queries, or store an outdated snapshot.
- **Large lists or search results.** They inflate session size, read/write cost, and serialization time. Results may also become wrong after underlying data changes.
- **Objects holding open resources.** Do not store `HttpServletRequest`, `EntityManager`, database connections, streams, services, or objects tied to the request lifecycle in the session.
- **Files and large binary payloads.** Store object keys in object storage or record IDs in the database; do not stuff file contents into the session.
- **Credentials or secrets.** Do not store passwords. Avoid copying access tokens, refresh tokens, or secrets into arbitrary attributes; if the authentication architecture requires holding tokens, use a dedicated mechanism with appropriate protection, expiration, and revocation policies.

A small, stable DTO can make sense if it accurately represents session-specific context and holds no large or sensitive data. Even then, the DTO must have a structure compatible with the serialization mechanism and running application versions. Changing an attribute's type from `String` to a new class while older sessions still exist can cause session reads to fail.

### Comparison example

Avoid storing the entire cart:

```java
// Avoid: the entire data graph is tied to the session lifecycle.
session.setAttribute("app.cart", cart);
```

Prefer storing a small reference:

```java
// Prefer: store ID as a string; load fresh data when needed.
session.setAttribute("app.cartId", cart.id().toString());
```

If wizard state must be stored, store only the small fields genuinely needed to continue the flow, such as `app.checkout.step` and `app.checkout.draftId`. If the draft contains addresses, prices, payment choices, or data that needs to survive across devices, store the draft in the business store and keep only `draftId` in the session.

## 5. Account for serialization and multi-instance deployments

Spring Session persists session attributes through a repository. With Redis or JDBC, data passes through the corresponding serialization and storage mechanisms. The simpler the data types, the easier multi-instance deployment and application upgrades are to manage.

Prefer:

- Strings, numbers, booleans, and enums represented by stable codes and small values.
- IDs normalized to strings when a clear interchange format is needed.
- Small DTOs with managed structure and a compatibility strategy for changes.
- Limited collections; if needed, enforce element count and size bounds.

Do not assume every Java class can be serialized safely merely because it can be placed into `HttpSession`. Readability also depends on the serializer and repository configuration. If using Java serialization or a class-name-dependent serializer, changing packages, field types, or class versions can break sessions still alive after deployment.

When changing attribute structures:

1. Determine how long old sessions can remain alive under configured timeout and TTL.
2. Prefer backward-compatible changes, such as supporting both old and new formats during a transition period.
3. If the old format can no longer be used, introduce a versioned key name such as `app.v2.activeCartId`, or proactively purge the old key.
4. Test reading sessions created by the previous application version.
5. Monitor deserialization errors and session load failures after deployment.

In a multi-instance environment, nodes must understand the same attribute format. Rolling updates can result in a session written by a new-version node and read by an old-version node. Design changes to remain compatible while both versions run concurrently.

## 6. TTL, logout, and reference lifecycles

The session and the referenced record have independent lifecycles. The session may expire while the cart still exists; the cart may be deleted while the session remains active. Therefore, every use of a reference must handle cases where the record no longer exists or the user lost access.

When a user switches context, remove the old attribute if it is no longer relevant:

```java
session.removeAttribute(SessionAttributeNames.ACTIVE_CART_ID);
```

On logout, Spring Security's logout flow normally handles terminating the session according to security configuration. If the application performs custom cleanup, make sure that cleanup is safe to run repeatedly. Do not rely on the browser having deleted its cookie to conclude that data in the session store has been removed.

Spring Session's session created, deleted, or expired events can be useful for releasing auxiliary resources or recording activity. Listeners should execute quickly and be idempotent, meaning receiving the same event multiple times causes no inconsistencies. Do not use a session expiration listener as the sole mechanism for executing critical business transactions; critical changes must be persisted using the business domain's own durable mechanisms.

If an account is locked, permissions are revoked, or a tenant changes, establish a strategy to invalidate affected sessions or re-check state at sensitive access points. Simply shortening TTL does not replace checking current state and permissions.

## 7. Be careful with concurrent requests

A user may send multiple requests nearly simultaneously from multiple tabs or different browsers and devices. Those requests may read the same session state and write back different changes. A shared session store lets instances see the same data, but does not automatically turn every read-modify-write sequence into an atomic business transaction.

For example, two requests read a collection in the session, each adds an item, and both write it back. Depending on how the object is mutated and how session saving is configured, one update can overwrite the other's result. Counters, balances, inventory, order status, or payment operations should not rely on mutating objects in the session.

For data requiring consistency:

- Store state in the business database.
- Use transactions, optimistic locking, or synchronization mechanisms appropriate for the business domain.
- Use atomic data store operations when an atomic update is genuinely required.
- Reserve the session for references or UI selections; reload business state before confirming operations.

If the session stores only an ID and each request loads current state from the business service, the risk of overwriting a large copy in the session drops substantially. However, the business service must still handle concurrency properly.

## 8. Testing and observability

Tests should not only confirm that `setAttribute` and `getAttribute` work within a single request. Verify how the application handles lifecycle and data changes.

Scenarios to include in tests:

- A subsequent request reads a reference stored in the session.
- Another session cannot use an ID to read data belonging to another user or tenant.
- A deleted or invalidated referenced record is handled gracefully.
- An attribute with the wrong type or format is discarded so subsequent requests do not keep using bad data.
- A stale snapshot is refreshed or rejected according to policy.
- When the session expires or the user logs out, the application flow requires re-authentication and does not continue using the old reference.
- Sessions created by the previous application version remain readable during a compatible upgrade window.
- Two concurrent requests do not lose important business updates.

At the integration level, use a Spring Session repository backed by a test Redis/JDBC store to confirm sessions persist across requests handled by different instances. `MockHttpSession` is helpful for controller tests, but by itself does not prove Redis/JDBC configuration, serializers, or multi-node behavior work correctly.

Monitor attribute or session sizes, repository read/write latency, serialization errors, session load errors, invalid reference counts, and snapshot refresh frequency. When logging, never log full cookies or session IDs; log only controlled correlation IDs and necessary diagnostic information.

## 9. Process for selecting data before adding it to the session

Before calling `session.setAttribute`, walk through these steps:

1. **Define the purpose.** Does this value describe state specific to the interaction session? If it is purely business data, let the business service manage it.
2. **Identify the authoritative source.** If the value is an ID, identify which repository or service will load the record and check permissions.
3. **Evaluate size and sensitivity.** Prefer small values; exclude secrets and unnecessary data.
4. **Evaluate staleness.** If it is a snapshot, define its lifetime, version, or refresh event.
5. **Evaluate compatibility.** Check the serializer and ability to read older sessions during multi-instance upgrades.
6. **Evaluate concurrency.** If the value needs atomic updates, place it in a business store with appropriate consistency guarantees.
7. **Test the lifecycle.** Include expiration, logout, deleted records, revoked permissions, and concurrent requests.

A typical flow using a reference can be visualized as follows:

```mermaid
flowchart TD
    A[Browser sends session cookie] --> B[Spring instance receives request]
    B --> C[Spring Session loads attributes from Redis or JDBC]
    C --> D[Read cartId from session]
    D --> E[Business service loads cart]
    E --> F{Current user has permission?}
    F -->|Yes| G[Return current data]
    F -->|No| H[Reject and handle invalid reference]
```

In this model, the session helps the application remember which cart the user is working with. The business store still determines what data the cart currently contains and whether the user is allowed to access it. This is an essential boundary when deploying Spring Session across multiple instances: sharing sessions lets nodes continue an interaction together, while data correctness and access control must still be guaranteed at the business layer.
