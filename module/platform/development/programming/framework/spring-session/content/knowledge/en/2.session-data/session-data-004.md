# Values Suitable for Session Storage vs. Data Belonging in the Business Database

When using Spring Session, an application can store `HttpSession` in Redis, JDBC, or another shared data store. That enables multiple application instances to read the same session, but it does not mean all user data should be placed into the session. You must clearly distinguish **temporary interaction state** from **business data that must be preserved**. This decision directly affects reliability, security, scalability, and how the application recovers after a session expires.

## 1. What role does the session play in Spring Session?

HTTP does not inherently remember state between two requests. A session provides a state area tied to a user's interaction session. With Spring Session, application code continues working through the familiar `HttpSession` API, while Spring Session replaces the default session storage mechanism with a repository. The repository can use Redis or JDBC so instances access session data together.

The browser usually holds only a cookie containing the session identifier. Attributes such as `checkout.step` or `checkout.cartId` are stored in the server-side repository. Cookies are not the place to store full business payloads. When the browser sends back the cookie, Spring Session looks up the corresponding session and provides the attributes to the current request.

```mermaid
flowchart LR
    B[Browser] -->|Cookie with session ID| A[Application Instance A]
    B -->|Next request| C[Application Instance B]
    A --> R[(Spring Session Repository<br/>Redis or JDBC)]
    C --> R
    A --> D[(Business Database)]
    C --> D
```

A shared repository solves sharing session state across multiple instances. It does not turn the session into a business database. Sessions usually have short lifetimes and can expire from inactivity, be deleted on logout, or be lost when the repository is cleaned up. Data that needs to survive those situations must have a more suitable storage location.

## 2. Criteria for deciding where to store data

A value suitable for the session generally meets most of the following conditions:

- Serves only a single user or an ongoing interaction flow.
- Has a short lifecycle, tied to the session or a step in a workflow.
- Is small in size and does not need to be queried, aggregated, or shared like a business record.
- Can be recreated, re-entered by the user, or restored from authoritative data when the session expires.
- Is not the authoritative source of data for critical business decisions.

Conversely, data belongs in the business database if it needs to exist independently of the session, requires transactions, auditing, querying, data relationships, or needs to be accessible across multiple devices and authorized users. The following table provides a quick comparison:

| Criterion | Session | Business database |
|---|---|---|
| Lifecycle | Typically short, based on inactivity time | Follows business retention policies |
| Scope | One interaction session | Can span multiple sessions, devices, or authorized users |
| Purpose | Holds context to handle the next request | Stores long-lived business state and events |
| Durability | Can be lost on expiration or deletion | Preserved under backup and retention policies |
| Querying, reporting | Not suitable | Suitable for queries, constraints, and reporting |
| Transactions | Does not replace business transactions | Supports transactions and consistency control |
| Size | Should be small with clear limits | Can store larger data structures by design |

Ask yourself: "If the user closes the browser, logs out, switches devices, or comes back tomorrow, does this data need to remain intact?" If the answer is yes, that data usually belongs in the business database. If the answer is no and the data only helps continue the ongoing request or workflow, the session can be a reasonable choice.

## 3. Types of values suitable for storing in the session

### 3.1. Context of an in-progress workflow

The session can hold small pieces of information that tell the application which step of a short workflow the user is on:

- The current step of a multi-step form, such as `checkout.step = DELIVERY`.
- The ID of the cart or draft currently being edited, such as `checkout.cartId`.
- The selected delivery method ID or option for the current checkout attempt.
- A temporary unconfirmed choice, provided the server re-validates it when executing the business operation.

Store identifiers or a few compact values instead of entire business objects. When displaying the cart, the application uses `cartId` to read the latest data from the database and checks whether the cart belongs to the current user.

### 3.2. Short-lived UI context

Choices that only assist navigation within a session can be stored in the session, such as the active tab, a temporary filter, or the current page in an interaction flow. However, if users expect that choice to be remembered long-term or synchronized across multiple devices, store the preference in the user profile in the database. For filters that should be shareable or bookmarkable, URL parameters are sometimes even more suitable than the session.

### 3.3. Authenticated identity and security context

When integrating Spring Security, `SecurityContext` is typically stored in the session via Spring Security's integration mechanism. Applications should use that mechanism rather than copying passwords, credentials, or entire user objects into arbitrary session attributes. When a user ID is needed, retrieve it from the authenticated principal.

Do not treat roles or permissions stored in the session as an immutable source of truth. If permissions can be revoked while a session remains active, the application needs a refresh strategy or re-validation aligned with security requirements. Sensitive operations must still be authorized on the server at execution time.

## 4. Data that belongs in the business database

The following categories of data typically need to be stored in the business data model:

- **User profile:** name, address, contact information, persistent preferences, and details users expect across future logins.
- **Long-lived shopping cart:** line items, quantities, owner, update timestamps, and cart state if recovery after logout or device switching is needed.
- **Orders and payments:** order ID, items, price at time of purchase, payment status, invoices, and processing history. Sessions cannot substitute for order records.
- **Inventory and pricing:** sellable quantities, price lists, and active promotions. This data must be read and re-verified from an authoritative source when confirming a transaction.
- **Auditable data:** terms acceptance, change history, approval status, and events requiring traceability.
- **Drafts or workflows to resume later:** multi-day applications, approval requests, or forms that must be recoverable after the session expires.
- **Shared permissions and configurations:** roles, access policies, organization settings, and data accessible by multiple requests or users.

If data must be retained for business or legal reasons, retention periods and deletion mechanisms must be designed in the business data layer. Session TTL only governs session lifecycle, not retention policies for profiles, orders, or user consents.

## 5. Handling commonly confused cases

### Shopping cart

The shopping cart is a frequent source of confusion. If a cart is purely a temporary selection in an anonymous guest session and is allowed to disappear when the session expires, a small state representation may live in the session. However, for a store where users expect carts to persist across logins, across devices, or be recoverable after failures, line items must be stored in the database. The session then only needs to hold `cartId` or the current context identifier.

Even when the session holds `cartId`, the application must verify cart ownership and re-read prices, promotions, and inventory before creating an order. Do not trust totals or product prices submitted by the browser or a stale copy stored in the session.

### Checkout workflow

The session can hold the current step, chosen delivery method, and selected address ID. When the user confirms, the application reads the cart and address from the database, checks access permissions, re-verifies pricing and inventory, and creates the order inside a business transaction. Upon completion, checkout attributes can be removed from the session.

If the user needs to leave the page and resume checkout hours later or from another device, store the checkout draft in the database with its own status and expiration. Do not extend the session indefinitely to mimic a business draft.

### Multi-step forms

A short form that only needs to be completed within a single session can keep the current step and a few temporary selections in the session. If the form contains important data, needs step-by-step saving, needs editing, requires auditing, or must recover after connection loss, store the draft in the database. Both can be combined: the database holds the draft contents, while the session holds the draft ID and the user's current position.

### Post-redirect messages

Messages displayed once after a redirect usually fit flash attributes or the framework's request-scoped temporary storage. Avoid keeping a one-time message in the session longer than necessary. Choose the smallest storage scope that matches the data's lifecycle.

## 6. Example: storing checkout context in the session while keeping cart data in the database

The following example illustrates keeping the cart ID, delivery method ID, and current step in the session. `CartService` and `CheckoutService` represent the application's business services; they must verify ownership and read authoritative data from the database.

```java
import java.security.Principal;

import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/checkout")
class CheckoutSessionController {
    private static final String CART_ID = "checkout.cartId";
    private static final String DELIVERY_OPTION_ID = "checkout.deliveryOptionId";
    private static final String STEP = "checkout.step";

    private final CartService cartService;
    private final CheckoutService checkoutService;

    CheckoutSessionController(
            CartService cartService,
            CheckoutService checkoutService) {
        this.cartService = cartService;
        this.checkoutService = checkoutService;
    }

    @PostMapping("/context")
    void saveContext(
            @RequestBody CheckoutContextRequest request,
            Principal principal,
            HttpSession session) {
        // Verify that the cart belongs to the authenticated user.
        cartService.assertOwnedBy(request.cartId(), principal.getName());

        session.setAttribute(CART_ID, request.cartId());
        session.setAttribute(DELIVERY_OPTION_ID, request.deliveryOptionId());
        session.setAttribute(STEP, "DELIVERY");
    }

    @PostMapping("/confirm")
    OrderResponse confirm(Principal principal, HttpSession session) {
        String cartId = (String) session.getAttribute(CART_ID);
        String deliveryOptionId =
                (String) session.getAttribute(DELIVERY_OPTION_ID);

        if (cartId == null || deliveryOptionId == null) {
            throw new IllegalStateException("Checkout context has expired");
        }

        // Service re-reads the cart, checks price/inventory, and creates the order in DB.
        OrderResponse order = checkoutService.createOrder(
                cartId, deliveryOptionId, principal.getName());

        session.removeAttribute(CART_ID);
        session.removeAttribute(DELIVERY_OPTION_ID);
        session.removeAttribute(STEP);
        return order;
    }

    @DeleteMapping("/context")
    void clearContext(HttpSession session) {
        session.removeAttribute(CART_ID);
        session.removeAttribute(DELIVERY_OPTION_ID);
        session.removeAttribute(STEP);
    }
}

record CheckoutContextRequest(String cartId, String deliveryOptionId) {}
```

In this example, the session holds only a few small strings. Values received from the request must still be validated: the cart ID must belong to the current user, and the delivery option must still be valid and applicable to the address/order. When creating the order, `CheckoutService` computes from current business data and persists the order in a transaction. Clearing the checkout context after completion avoids reusing stale state on the next attempt.

This is an example of data boundaries, not a complete implementation for every application. Service names, return types, and error policies must be adapted to the actual business model. When using Spring Security, `Principal` must come from the configured security context and the endpoint must be appropriately protected.

## 7. Data that should not be put in the session

Avoid storing the following types of data unless there is a clearly evaluated security design and technical justification:

- Passwords, authentication secrets, private keys, recovery codes, or broadly scoped access tokens. Do not duplicate credentials into arbitrary attributes; let dedicated security mechanisms manage them.
- Payment card numbers, card security codes, or sensitive payment data. Use a payment provider and appropriate reference tokens.
- Full JPA entities, large object graphs, lazy proxies, or collections containing many records. They bloat the session, complicate serialization, and can carry stale data.
- Uploaded files, large payloads, large search results, or re-queryable data. Store files in an appropriate store and keep only a reference ID if genuinely needed.
- Prices, inventory, quotas, permissions, or state where business decisions must be verified at operation time. The session may hold a stale copy and is not guaranteed to stay synchronized with the authoritative data source.
- Records requiring auditing or preservation after the user logs out.

Do not treat the session as a general-purpose cache. Caches have dedicated consistency, refresh, and eviction policies; sessions have lifecycles tied to users and cookies. Using the session for reproducible data that is large or shared across flows increases storage cost and makes application behavior harder to predict.

## 8. Operational considerations with Redis or JDBC

**TTL and expiration.** Session timeout is typically based on inactivity duration. When a session expires, its attributes may no longer exist. Handle missing attributes as a normal state: ask the user to start over or restore from a draft in the database. Do not use session TTL as the TTL for orders, carts, or profiles.

**Serialization and version compatibility.** The repository must serialize attributes for storage. Prefer simple, small, and stable data types such as strings, numbers, enums, or well-structured DTOs. Avoid JPA entities and objects tied to runtime state. When deploying a new application version, consider whether existing sessions created by the previous version can still be read; changing class names or object structures can cause deserialization errors.

**Size and write frequency.** Each additional attribute increases storage volume and may increase Redis or JDBC read/write overhead. Set reasonable bounds for session data, avoid storing large lists, and only update when state actually changes. With JDBC, sessions also add read/write load to the database; with Redis, account for memory capacity and eviction policies.

**Multiple concurrent requests.** A user can open multiple tabs and send multiple requests at the same time. Two requests that read and write back a mutable object in the session may overwrite each other's changes. Keep attributes independent and avoid complex read-modify-write patterns in the session. If a business change must happen only once or update atomically, use constraints, transactions, optimistic locking, or appropriate synchronization in the business layer.

**Logout and cookies.** On logout, ensure Spring Security or the application's logout mechanism deletes the session and cookie as configured. Session cookies should be configured appropriately with HTTPS, `Secure`, `HttpOnly`, and `SameSite`; do not place session IDs in URLs. Because session attributes can contain private context, restrict access to the repository and protect stored data.

**Do not assume sessions live forever.** Redis can restart, data can be evicted, or sessions can expire; JDBC can also experience connection errors or data cleanup. Requests must respond cleanly when a session is gone. Confirmed business changes must be recorded in the business database with proper transactions and error handling so losing a session never loses orders or committed state.

## 9. Process for classifying a new attribute

When designing an attribute, walk through these questions in order:

1. Does the value need to survive logout, session expiration, or switching devices? If yes, store it in the business database.
2. Is the value the source of truth for pricing, permissions, inventory, payments, or a business decision? If yes, store and validate it in the business layer; the session may only hold a reference ID or temporary choice.
3. Is the value small, short-lived, and used only within a single interaction session? If yes, the session is a suitable candidate.
4. Can the value be recreated from the URL, request, cache, or database? Choose the storage location with the shortest and simplest lifecycle that satisfies the required experience.
5. If the session is lost or two requests update concurrently, what is the consequence? If it causes lost business data or inconsistent transactions, the design must rely on the database and appropriate consistency mechanisms.

Quick classification examples:

| Attribute | Suitable storage | Reason |
|---|---|---|
| Current step of a short wizard | Session | Temporary context of a single interaction flow |
| `cartId` during checkout | Session can hold ID; cart in DB | Session holds reference, DB holds authoritative data |
| Line items needing recovery tomorrow | DB | Must persist across multiple sessions |
| Confirmed order total | DB | Business data requiring transactions and auditing |
| Active UI tab | Session or URL | Depends on whether sharing/bookmarking is needed |
| Delivery address in user profile | DB | Long-lived reusable profile data |
| Address ID selected during checkout | Session can hold ID | Only a temporary choice; must verify permissions and data in DB |
| One-time notification message | Flash attribute/request | Shorter lifecycle than a typical session |

## 10. Pre-production design verification

For each type of session data, clearly specify the attribute name, data type, expected size, reason for storage, creation point, deletion point, and behavior on session expiration. Test the following scenarios in the application:

- A subsequent request is handled by another instance yet still resolves the same session when using the same cookie and shared repository.
- The session expires mid-workflow; the application notifies appropriately or restores data from a business draft.
- The user logs out and logs back in; no sensitive context remains from the old session.
- The user modifies the cart in another tab; the confirmation operation re-reads authoritative data and detects necessary changes.
- Two concurrent requests update the same workflow; business data is not overwritten and duplicate transactions are not created.
- Upgrading the application while sessions created by the previous version still exist; data can be read or is handled safely when incompatible.

A good design uses the session to hold short-term context and uses the business database as the source of truth for data that must be preserved. With Spring Session, Redis or JDBC enables sharing sessions across multiple instances; they do not change this boundary principle. When in doubt, store a small reference ID in the session and let the business service read, validate, and update the authoritative data in the database.
