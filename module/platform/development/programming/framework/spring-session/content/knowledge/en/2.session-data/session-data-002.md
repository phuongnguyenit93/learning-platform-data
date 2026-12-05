# Session Attributes and Modeling User State

In a Servlet-based web application, a **session** is a server-side state area associated with a browser or an interaction flow. Each session has an identifier; the browser sends this identifier via a cookie in subsequent requests so the server can look up the corresponding session. The application can store attributes in `HttpSession` to hold a small amount of data needed across multiple requests, such as UI locale, cart ID, or a draft of a multi-step workflow.

With Spring Session, the application still interacts through the familiar Servlet API such as `HttpSession`, while session data is stored in a repository shareable across multiple instances, such as Redis or JDBC. Therefore, designing session attributes must account for lifecycle, serializability, security, and concurrent access. A good session attribute bridges requests; it should not become the place to store an entire user profile or act as the primary source of truth for business data.

## 1. Where do session attributes live?

`HttpSession` provides a collection of attributes as name–value pairs. Names are strings; values are Java objects. The application reads, adds, replaces, or removes values using methods such as `getAttribute`, `setAttribute`, and `removeAttribute`.

In a deployment using only a single servlet container's built-in session, state usually resides in that instance's memory. When integrating Spring Session with Redis or JDBC, `SessionRepositoryFilter` provides a repository-backed `HttpSession` implementation. Application code continues using the Servlet API, while Spring Session loads and saves session data to the shared store.

```mermaid
flowchart LR
    B[Browser] -->|Cookie containing session ID| A[Spring Instance A]
    B -->|Cookie containing session ID| C[Spring Instance B]
    A --> F[Spring Session filter]
    C --> F2[Spring Session filter]
    F --> R[(Redis or JDBC)]
    F2 --> R
```

The cookie typically carries only the **session identifier**. Attributes such as `userContext`, `cartId`, or `checkoutDraft` are stored server-side in the repository. When the next request is routed to another instance, that instance can still read the same session if it shares the repository and compatible configuration.

This creates two distinct layers of data to distinguish:

- **Session ID**: identifying information sent back by the browser via a cookie. This ID must be protected like a credential because anyone possessing the session ID can use the corresponding session.
- **Session attributes**: server-side data associated with the session ID, accessed by the application through `HttpSession`.

## 2. Working with `HttpSession` attributes

The following example illustrates storing a language preference. Use `getSession(true)` when you intentionally want to create a session; use `getSession(false)` when you only want to read an existing session without creating a new one.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class LocaleController {

    private static final String LOCALE_ATTRIBUTE = "app.ui.locale";

    @PostMapping("/preferences/locale")
    public void saveLocale(
            @RequestParam String locale,
            HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute(LOCALE_ATTRIBUTE, locale);
    }

    @GetMapping("/preferences/locale")
    public String readLocale(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return "vi-VN";
        }

        Object value = session.getAttribute(LOCALE_ATTRIBUTE);
        return value instanceof String locale ? locale : "vi-VN";
    }
}
```

In a real application, `locale` should be validated against a list of supported languages before storing. The example above focuses solely on the session API.

Some basic rules:

- `getSession()` is equivalent to requesting a session to be created if the request does not already have one. Calling it in every read endpoint can inadvertently create many empty sessions and cookies.
- `getSession(false)` returns `null` if no session exists yet. This fits endpoints that only read optional state.
- Use namespaced attribute names, such as `app.ui.locale` or `app.checkout.draft`, to avoid collisions with other libraries or modules.
- Use `removeAttribute(name)` when a piece of state is no longer needed. When finishing the entire session, call `invalidate()` according to the logout or session termination flow.
- Do not retain an `HttpSession` reference in a singleton service, static field, or background task. Obtain the session from the current request and use it only within the appropriate request-handling scope.

## 3. Choosing what data should live in the session

Sessions are best suited for small, short-lived data needed to connect requests. Before adding an attribute, answer three questions: does the data need to survive to the next request, can it be reconstructed from the primary data source, and what happens when the session expires or is deleted?

| State category | Suitable examples | Storage approach to consider |
|---|---|---|
| UI context | Language, timezone, display preferences | Simple values such as strings or enum codes |
| User context | User ID, tenant ID, active profile ID | Small DTO containing identifiers; verify permissions on each business operation |
| Multi-step workflow | Form draft, current step, temporary transaction ID | Small DTO or reference ID to a separately stored draft |
| Shopping cart | Cart ID, some temporary display information | Persist cart durably in the business store; keep Cart ID in session |
| Primary business data | Orders, balances, latest access permissions | Database or business service; do not use session as source of truth |

### 3.1. Storing minimal user context

A session context model can contain only identifiers and UI preferences. Example using a Java record to represent an immutable DTO:

```java
import java.io.Serializable;

public record UserSessionContext(
        String userId,
        String tenantId,
        String localeTag,
        int schemaVersion
) implements Serializable {
}
```

Attribute names should be centralized in one place to avoid typos across controllers and services:

```java
public final class SessionAttributeNames {
    public static final String USER_CONTEXT = "app.user.context";
    public static final String CART_ID = "app.cart.id";

    private SessionAttributeNames() {
    }
}
```

After authentication, the application can build the context from the server-verified principal:

```java
UserSessionContext context = new UserSessionContext(
        principal.userId(),
        principal.tenantId(),
        "vi-VN",
        1
);

request.getSession(true).setAttribute(
        SessionAttributeNames.USER_CONTEXT,
        context
);
```

`principal` in the example is the object representing the application's authenticated user. Do not take `userId` or `tenantId` from client-submitted data and treat it as a trusted identity.

When an existing attribute needs to be read, Spring MVC provides `@SessionAttribute`:

```java
@GetMapping("/account/context")
public UserSessionContext accountContext(
        @SessionAttribute(
                name = SessionAttributeNames.USER_CONTEXT,
                required = false
        ) UserSessionContext context) {
    if (context == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }
    return context;
}
```

Setting `required = false` allows the controller to handle the case where the attribute is not yet present. For endpoints requiring login, redirect or return the appropriate error code per application policy.

The session context is merely a convenient copy of certain information. When handling sensitive requests, the application must still verify that the user still exists, the tenant is valid, and the user has permission to perform that action. Permissions may have changed since the session was created.

### 3.2. Keeping drafts for multi-step workflows

Spring MVC provides the `@SessionAttributes` annotation to keep certain model attributes in the session across a controller-scoped workflow. For example, a checkout flow may need to preserve a draft across steps:

```java
@Controller
@RequestMapping("/checkout")
@SessionAttributes("checkoutDraft")
public class CheckoutController {

    @ModelAttribute("checkoutDraft")
    public CheckoutDraft createDraft() {
        return new CheckoutDraft();
    }

    @PostMapping("/address")
    public String saveAddress(
            @ModelAttribute("checkoutDraft") CheckoutDraft draft,
            @Valid AddressForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "checkout/address";
        }
        draft.setAddress(form.toAddress());
        return "redirect:/checkout/payment";
    }

    @PostMapping("/complete")
    public String complete(
            @ModelAttribute("checkoutDraft") CheckoutDraft draft,
            SessionStatus sessionStatus) {
        checkoutService.createOrder(draft);
        sessionStatus.setComplete();
        return "redirect:/orders/confirmation";
    }
}
```

This is a condensed example; the application must declare the corresponding dependencies, form types, and data validation steps. `SessionStatus.setComplete()` tells Spring MVC to clear the attributes managed by the controller via `@SessionAttributes`.

`CheckoutDraft` must also be compatible with the session repository's serializer. If using Java serialization, the type and its internal fields must satisfy serialization requirements; if using a JSON serializer, its structure must be readable across all instances.

Distinguish three commonly confused mechanisms:

- `@ModelAttribute` populates data into the current request's model.
- `@SessionAttribute` reads an attribute that already exists in the session.
- `@SessionAttributes` marks controller model attributes so Spring MVC retains them in the session until the flow is marked complete.

For long workflows, large payloads, or flows that must be recoverable after the user closes the browser, store the draft in a database or business store with an expiration policy. The session should hold only a reference ID and short-term navigation state.

### 3.3. Storing a reference ID for the shopping cart

A shopping cart is typically business data that may need to survive session expiration, work across multiple devices, or be restored after login. Therefore, a suitable design is to store `cartId` in the session and store line items in the business store:

```java
request.getSession(true).setAttribute(
        SessionAttributeNames.CART_ID,
        cartId
);
```

When reading the cart, the service uses `cartId` to load data from the repository and verify ownership. When the user logs in, the application can merge the anonymous cart with the account's cart according to clear business rules. Keeping the entire cart solely in the session risks losing data when the session expires and complicates concurrent handling across devices.

## 4. Data type design and serializability

Spring Session can write session attributes to Redis or JDBC. As data passes through the repository, objects must be compatible with the serializer and configuration of all application instances. Specific requirements depend on the serializer in use:

- With Java serialization, the object and its entire object graph must meet serialization requirements, typically implementing `Serializable`.
- With a JSON serializer, data types, constructors, field names, and type metadata must be compatible with the conversion settings across instances.
- With a custom serializer, consistent read and write rules are needed, backed by round-trip tests.

Prefer simple types, small DTOs, and stable structures. Avoid placing the following objects directly into the session:

- JPA entities or Hibernate proxies with lazy associations; they can pull in large object graphs, depend on a persistence context, or fail to serialize.
- `HttpServletRequest`, `HttpServletResponse`, streams, connections, threads, executors, or objects tied to open resources.
- Service objects, repositories, Spring beans, or objects holding references to those beans.
- Full user profiles, large permission lists, large query results, or data that can be reloaded from the primary source.
- Passwords, OTP codes, long-lived access tokens, secret keys, or sensitive payment data.

### 4.1. Keeping session schemas compatible across deployments

With shared Redis or JDBC, a session may be created by an older application version and read by a newer version during a rolling update. If one instance writes a data type that another instance cannot read, requests may fail during deserialization.

To reduce risk:

1. Keep session DTOs small and infrequently changed; prefer storing identifiers instead of full business objects.
2. When structural changes are needed, design backward-compatible reading for old session data while those sessions remain valid.
3. You can add a `schemaVersion` field so the application recognizes the data version once the serializer has read the object. This field does not automatically fix deserialization failures caused by class renames or incompatible structural changes.
4. If compatibility cannot be maintained, plan to expire, purge, or migrate old sessions before releasing the new version.
5. Test reading data written by the previous version using the new version, especially when changing serializers or modifying DTO types.

Do not assume Redis and JDBC automatically convert every Java type. Check the actual serializer in your Spring Session configuration and verify behavior with integration tests.

## 5. Attribute lifecycle and session lifetime

An attribute exists for the lifecycle of the session unless explicitly removed by the application. When a session expires or is invalidated, attributes attached to that session are no longer available.

In Spring Boot, you can configure the maximum session inactivity time, for example:

```properties
server.servlet.session.timeout=30m
```

The specific value should be based on product requirements and application sensitivity. Timeout is typically measured by inactivity duration; how expiration is refreshed and when physical data cleanup occurs depend on the repository. Check your Spring Session and backing store configuration.

The timeout applies to the **entire session**, rather than creating an independent TTL per attribute. If an attribute needs to expire earlier than the session, store an expiration timestamp alongside it and check it on read, or move that data to a store supporting per-key/record TTL:

```java
public record TemporarySelection(
        String value,
        Instant expiresAt
) implements Serializable {
    public boolean isExpired(Instant now) {
        return !now.isBefore(expiresAt);
    }
}
```

On read, if `isExpired(Instant.now())` returns `true`, remove the attribute using `removeAttribute` and prompt the user to repeat the required action. Do not use client-side time as the sole source of truth for expiration.

Spring Session lifecycle events such as session creation, deletion, or expiration can help with logging, updating metrics, or cleaning up auxiliary data. Do not rely on a session event to complete a critical business transaction; such transactions must be stored and managed in the business store with their own consistency mechanisms.

## 6. Security when storing user state

The session is part of the authentication and user-context maintenance mechanism. If an attacker obtains a session ID, they can impersonate the browser owning that session. Therefore:

- Transmit session cookies only over HTTPS in production deployments; enable appropriate `Secure` and `HttpOnly` flags.
- Choose `SameSite` according to the application's navigation and login integration flows; test flows requiring cross-domain redirects.
- Do not put sensitive data into the session cookie. The cookie should carry only the identifier; session data lives on the server side.
- After authentication or privilege changes, rotate the session ID to mitigate session fixation risks. Spring Security provides session fixation protection; prefer the framework's standard configuration and flows.
- On logout, use Spring Security's logout flow or invalidate the session according to application design to clear authentication state and related attributes.
- Do not treat `userId`, `tenantId`, or roles stored in the session as sufficient proof to skip authorization checks. Always authorize against the specific resource and action.
- Minimize personal data stored in the session, limit session lifetime, and restrict access to Redis/JDBC as well as operational logs.

Spring Security can store `SecurityContext` in the session through Servlet integration. Consequently, applications usually do not need to invent custom attributes like `isLoggedIn=true` to replace authentication state. Use Spring Security's principal and authorization mechanisms; custom attributes should only hold genuinely needed supplementary context.

## 7. Multiple requests may update the same session concurrently

A user may open multiple tabs or send two requests nearly simultaneously. Those requests can be handled on two different threads or two different instances and read the same session concurrently. `HttpSession` does not provide business transactions or exclusive locking guarantees for a read–modify–write sequence.

For example, two requests both read a quantity as `1`, each increments it to `2`, and both write it back. The final result may be `2` instead of `3` because one update overwrites the other. With a shared repository, distributed session storage does not automatically make read–modify–write operations atomic.

Appropriate approaches:

- For low-impact UI state, accept last-write-wins if that matches product requirements.
- For carts, quantities, quotas, or business data, update in the database using transactions, optimistic locking, or appropriate atomic operations.
- If per-session serialization of operations is truly necessary, use a bounded distributed locking mechanism that handles lock expiration; apply this only when requirements and overhead are clearly understood.
- Avoid mutating a mutable object referenced concurrently by multiple requests in place. Immutable DTOs and full-attribute replacement make behavior easier to reason about, though read–write conflicts must still be addressed.

In addition, depending on Spring Session's `SaveMode`, the repository may persist only attributes marked as changed. With a mode that tracks `setAttribute` calls such as `ON_SET_ATTRIBUTE`, mutating a mutable object after reading it without calling `setAttribute` again may prevent changes from being saved. A safe, predictable practice is to construct a new value and call `setAttribute`, while verifying the `SaveMode` and flush behavior of your repository.

For example, instead of storing a cart entity and incrementing quantity directly on that object, call `cartService.addItem(cartId, productId, quantity)` so the service performs an atomic or version-checked update in the business data store.

## 8. Testing session attributes

Session tests should cover both single-application behavior and state sharing through the repository.

| Case | What to verify |
|---|---|
| First request creating an attribute | The attribute is written with the exact name and data type |
| Subsequent request in the same session | The saved value can be read back |
| Request without a session | The endpoint does not inadvertently create a session when only optional reading is needed |
| Removing an attribute | Subsequent reads no longer return the old value |
| Expiration or invalidation | The session is no longer usable; the application flow handles missing state |
| Two instances sharing a repository | Instance B reads changes saved by Instance A |
| DTO or serializer changes | Old session data is read safely or handled according to a migration plan |
| Two concurrent requests | Important updates are not lost; business logic handles conflicts |
| Logout | Authentication state and session are terminated per security configuration |

`MockHttpSession` or MockMvc-provided sessions are useful for controller tests and basic request flows. However, they do not prove that Redis or JDBC works properly. With a real repository, write integration tests backed by the actual store, creating a session in one application context and reading it back from another context or instance. Testcontainers can be used if the project has the appropriate test infrastructure.

## 9. Common design pitfalls

| Practice | Consequence | Adjustment |
|---|---|---|
| Storing full JPA entities in the session | Large object graphs, proxies, or serialization errors | Store IDs and load entities via service/repository |
| Using the session as the primary source of truth for orders | Data loss on expiration, difficult concurrency control | Store business data in the database |
| Creating a session on every read request | Unnecessary growth in sessions and cookies | Use `getSession(false)` or `@SessionAttribute` as appropriate |
| Storing roles and trusting them indefinitely | Permissions in the session may become stale | Use Spring Security and check current permissions |
| Putting secret tokens or passwords in attributes | Amplified impact if session store or logs are exposed | Store minimal information; use proper secret management |
| Changing DTOs without checking old data | New instances may fail to read existing sessions | Maintain compatibility or handle old sessions before release |
| Treating session updates as atomic operations | Concurrent requests may overwrite data | Use transactions or atomic operations in the business store |

## 10. Process for designing a session attribute

When adding new state, follow this sequence:

1. Define the purpose: which requests does the attribute bridge, and who needs to read it?
2. Choose where to store it: if the data is business truth or needs long-term persistence, store it in the business store; the session should only hold temporary data or reference IDs.
3. Define a small DTO with clear attribute names and types compatible with the serializer.
4. Use a namespaced attribute name; clearly identify where it is created, read, updated, and removed.
5. Define behavior when the attribute is missing, the session expires, the user logs out, or legacy data is no longer compatible.
6. Assess sensitive data, timeout, access permissions, and concurrent request behavior.
7. Test across multiple requests and, when using Spring Session, test read–write across the shared repository.

A well-modeled session attribute has a small scope, a clear lifecycle, and can be lost without corrupting core business data. For Spring Session applications running across multiple instances, these principles keep user state more consistent across requests while reducing bugs during session expiration, new version rollouts, and concurrent access.
