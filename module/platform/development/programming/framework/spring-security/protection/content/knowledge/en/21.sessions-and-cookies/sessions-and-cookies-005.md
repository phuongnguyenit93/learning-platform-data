# Preserving necessary data when transitioning from an unauthenticated session

> **Chapter:** Sessions and cookies  
> **Focus:** Designing **anonymous-to-authenticated session data transition** in Spring Security on both **Servlet** and **Reactive WebFlux**. Retaining shopping carts, locale, and necessary navigation requests without accidentally carrying over privileges, sensitive data, stale CSRF tokens, or a previously fixated session ID.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session/cookie protection — for both Servlet and Reactive. This lesson tackles a practical problem: **a user browses as a guest, selects products, sets UI preferences, and then logs in; which data should be preserved and by what mechanism so you do not open a session fixation flaw or mistakenly attach someone else's data?**

## 1. The goal is not preserving the entire session

Users typically expect a seamless experience:

- A shopping cart created while logged out can carry over into the account after login.
- Locale, timezone, or valid display preferences can remain active.
- If the user just tried to open a **protected page**, they can return to that page after logging in.
- Temporary business-value data can be validated and persisted under the **authenticated user**.

However, an anonymous session can also hold **untrusted input**, one-time tokens, data from a prior account, incomplete transaction steps, or tampered navigation addresses. **Copying all session attributes into a new session is not a suitable default security policy for every system.**

Three operations must be separated:

1. **Rotating the session identifier:** Prevent *session fixation* by ensuring the old pre-login ID does not continue to carry new privileges.
2. **Selectively preserving application data:** Decide per attribute what should be kept, deleted, revalidated, or merged.
3. **Binding data to the account:** Transfer business objects from guest scope to the authenticated account using **explicit ownership and transaction rules**, not merely copying an ID string.

```mermaid
flowchart TD
    A["Guest browser: session A"] --> B["Temp cart, locale, saved request"]
    B --> C["POST /login + valid CSRF"]
    C --> D{"Authentication succeeds?"}
    D -- "No" --> E["Do not transfer data into account"]
    D -- "Yes" --> F["Spring Security session fixation protection: A -> B"]
    F --> G["Classify anonymous data"]
    G --> H["Keep safe values / merge cart via service"]
    G --> I["Clear old tokens, sensitive info, untrusted state"]
    H --> J["Complete transition, safe redirect"]
    I --> J
    J --> K["Cookie B: authenticated state"]
```

**Invariant to test:** the post-login session ID must never reuse an ID that an attacker could have known beforehand, and **the old ID cannot retrieve the logged-in user's `SecurityContext`**. Keeping the cart must never be traded off by disabling `session fixation protection`.

## 2. Evaluating each data category before transitioning

Classify clearly by business domain; a *session attribute* does not automatically become trusted data merely because it resides on the server. Its value might have originated from a query/form/header before being stored in the session.

| Pre-login data | Safe to keep? | Recommended security policy |
| --- | --- | --- |
| **Anonymous cart identifier** | **Yes, conditionally** | Store only an opaque reference; the service must check that the cart is still guest/unclaimed, unexpired, and not owned by someone else; merge post-authentication transactionally/idempotently. |
| **Locale / currency / timezone** | Usually yes | Allow only values in an approved set; prefer the account's profile setting if policy prioritizes it. |
| **Saved request to a login-required page** | Conditionally | Use the framework's `RequestCache`; restrict redirect targets to the same application, avoiding open redirects or replaying sensitive POSTs. |
| **Unsubmitted form data** | Domain-dependent | Keep only minimal fields, enforce TTL/size limits; revalidate after login; never treat a pre-login form step as already authorized. |
| **Promo/coupon code** | Conditionally | Revalidate expiration, eligible account, items, and usage limits before applying. |
| **Checkout/payment workflow step** | Do not carry over verbatim | Reinitialize sensitive steps; verify prices, addresses, ownership, permissions, and user intent. |
| **Old `Authentication` / roles / `SecurityContext`** | **Never copy manually** | Managed by Spring Security; never carry privileges from a prior account to a new account. |
| **Passwords, OTPs, reset tokens, MFA challenges** | **No** | Do not keep in session longer than needed; delete/rotate per flow and re-verify when required. |
| **Session ID, auth cookie, bearer token** | **No** | Do not transfer as business attributes or place in URLs/logs; session ID must rotate at the privilege boundary. |
| **Raw or masked CSRF token** | Do not copy/replace manually | Let the repository and authentication strategy handle it; when revoked, issue a fresh token to the client. |
| **User ID captured from a pre-login query** | **Untrusted** | Target identity must come from post-login `Authentication`, never from client/guest session data. |
| **Client-supplied `returnUrl` path** | Only after validation | Prefer standard request cache; restrict to allowed internal paths, rejecting external URLs and dangerous schemes. |

**Principle:** store minimally, validate at transition time, transfer **data** rather than **privileges**, delete unneeded copies, and test every step across multiple tabs/concurrent requests.

### Trust boundary: who owns the data?

A cart with `guestCartId` is not a logged-in account. If you simply do:

```java
// WRONG: directly trusting a session value as an ownership decision.
account.setCartId((String) session.getAttribute("GUEST_CART_ID"));
```

the application can suffer **data cross-binding** between guest and account, especially if the guest cart ID was guessed/supplied by the client or reused. You need a service enforcing rules: the cart exists, is in guest status, has a valid proof/association with the active session, is not claimed by another account, has not expired, and can be claimed/merged **only once**.

## 3. Session fixation and Spring Security Servlet's three strategies

On Servlet, session fixation is the risk of carrying a known ID from anonymous state into an authenticated session. Spring Security offers three protective options:

| Strategy | Mechanism | Old application data | When appropriate? |
| --- | --- | --- | --- |
| **`changeSessionId()`** | Servlet 3.1+ container changes the ID **of the same `HttpSession`**. | **Preserved** because it remains the same session. | **Modern default**; suitable when anonymous state is properly controlled. |
| `migrateSession()` | Invalidates session A, creates B, **copies attributes**. | **Transferred**; may trigger session lifecycle callbacks. | Legacy compatibility or verified migration requirements. |
| `newSession()` | Invalidates A, creates B, **does not copy most application attributes**. | **Does not automatically keep** cart/locale; internal Spring Security attributes may still transfer. | Wanting a clean slate and explicitly merging only required state. |

`none()` is an option that **disables fixation protection**, not a safe data-retention strategy; avoid using it to "fix" lost carts. On Servlet 3.1+ Spring Security defaults to `changeSessionId()`, while in older Spring Security lines supporting Servlet 3.0 and below the default was `migrateSession()`. Do not assume modern Spring Security supports every legacy container.

Spring Security's official reference confirms: when `newSession()` does not transfer application attributes, **internal Spring Security attributes may still be copied** (such as the request cache). Thus `newSession()` **does not mean a completely empty session**.

### 3.1. Basic Servlet configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SessionTransitionServletSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/cart/guest", "/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
    }
}
```

This configuration explicitly spells out the **modern Servlet default**; declaring `changeSessionId()` is unnecessary when the default policy already suffices. `permitAll()` on guest routes **does not disable CSRF** on POST requests: login and cookie-backed cart mutations still require a valid token per the CSRF matcher.

If `newSession()` is needed, replace only:

```java
// Replace the sessionFixation(...) expression inside the HttpSecurity builder:
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.newSession()))
```

Do not configure two different strategies on the same `SecurityFilterChain` expecting Spring to merge them. To **selectively retain data** with `newSession()`, add an appropriate migration strategy (section 7) or better yet persist temporary state via a bounded business token and process it in the success handler.

### 3.2. Notes on session-scoped beans and binding listeners

With `migrateSession()` or `newSession()`, `HttpSession.invalidate()` can invoke `HttpSessionBindingListener.valueUnbound(...)`. A session-scoped bean might be destroyed when detached from session A, and then copying the same reference into B causes a disposed object to be reused. `changeSessionId()` avoids that invalidate/copy path because it keeps the **same session**.

Before switching strategies, test shopping carts, request cache, session-scoped beans, bind/unbind callbacks, and Spring Session serialization. **Never fix issues by disabling rotation.**

## 4. Designing anonymous session data: small, explicit, with TTL

Instead of putting large mutable objects or payment details into `HttpSession`/`WebSession`, store minimal **references** and metadata:

```text
Guest session attributes:
  GUEST_CART_ID = "guest-cart-opaque-id"
  UI_LOCALE = "vi"
  LOGIN_FLOW_STARTED_AT = timestamp (only if genuinely needed)

Cart store:
  guestCartId, status=GUEST, createdAt, expiresAt
  lineItems, quantities, business validation data

Authenticated state:
  SecurityContext managed by Spring Security
  cart/account relationship managed by a transactional service
```

The displayed ID is illustrative; never log real IDs. **The cart store must verify its association with the guest session**; a `GUEST_CART_ID` string in the session is not enough to prove the user owns the cart if there is any way an attacker could inject that value.

### Cart merge rules after login

Suppose user `alice` already has an account cart, while the guest session holds a temporary cart. On successful login:

1. Identify **the authenticated account** from `Authentication` (prefer an immutable user ID over display name).
2. Read the guest cart identifier from the active session; accept only **server-issued** IDs bound to the guest session.
3. In the service, verify the guest cart is unclaimed, unexpired, and eligible to bind to that account.
4. Merge line items under explicit policies: duplicate SKUs, inventory, max quantities, coupons, pricing, availability. **Never take prices or ownership from the guest session.**
5. Commit the transaction or ensure the operation can retry safely; mark the cart claimed/merged.
6. Remove `GUEST_CART_ID` from the session after merge succeeds, or mark it consumed to prevent double execution.

```mermaid
sequenceDiagram
    participant Browser as Guest browser
    participant Security as Authentication filter
    participant Handler as Success handler
    participant Cart as CartMergeService
    participant DB as Database
    Browser->>Security: POST /login + CSRF + session cookie A
    Security->>Security: Authenticate + rotate session ID A -> B
    Security->>Handler: onAuthenticationSuccess(...)
    Handler->>Cart: mergeGuestCart(guestCartId, authenticatedUserId)
    Cart->>DB: Lock/validate/merge/mark claimed
    DB-->>Cart: Transaction success
    Cart-->>Handler: Merge complete
    Handler->>Handler: Remove GUEST_CART_ID from session
    Handler-->>Browser: Valid redirect + cookie B
```

**Idempotency is mandatory for retry-prone business actions**: double-clicking login, client retries, or multiple requests/tabs can trigger duplicate merges. Use unique constraints/claim markers or storage-level locking; delete the session attribute only after the service confirms completion.

## 5. Servlet: creating bounded guest data

The snippet below illustrates a controller writing **only a cart reference** into the session. In practice, the system must create a new cart via a server-side service, set a TTL, and enforce proper CSRF/authorization checks.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class GuestCartController {

    private final GuestCartService guestCarts;

    GuestCartController(GuestCartService guestCarts) {
        this.guestCarts = guestCarts;
    }

    @PostMapping("/cart/guest")
    ResponseEntity<Void> createGuestCart(HttpServletRequest request) {
        HttpSession session = request.getSession(true);

        // Service generates a random, opaque guest cart ID with a TTL and
        // unclaimed status; never use the session ID as a business key.
        String guestCartId = guestCarts.createGuestCart();
        session.setAttribute("GUEST_CART_ID", guestCartId);

        return ResponseEntity.noContent().build();
    }
}

// Illustrative domain contract; requires an implementation with persistence/TTL.
interface GuestCartService {
    String createGuestCart();
}
```

**Never use the session ID as a business key:** if a guest cart record is keyed by the pre-login `session.getId()`, matching against the post-login ID **will fail because of legitimate rotation**. Use a server-generated opaque guest cart ID with a TTL; store only this marker in `HttpSession` and let the service verify unclaimed status, validity, and merge eligibility. If business rules require explicit binding to the guest session, use an **internal nonce managed independently from the session ID** and check it in the service; never place real session IDs into business records or logs.

The guest cart ID must be unguessable and never client-modifiable inside the session; the service verifies the corresponding record transactionally. This value **does not replace the session ID** and must never act as a credential for other APIs. Treat it as a **sensitive capability**: do not print it to logs or share it across accounts.

## 6. Servlet: handling data transfer after authentication succeeds

With standard `UsernamePasswordAuthenticationFilter`, Spring Security invokes the session authentication strategy **after authentication**, and only then calls `AuthenticationSuccessHandler`. Thus the handler sees the active session with its rotated ID (when using `changeSessionId()`) or the migrated session B.

### 6.1. A success handler delegating to standard redirect

```java
import java.io.IOException;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.security.web.authentication.SavedRequestAwareAuthenticationSuccessHandler;

final class MergeGuestCartSuccessHandler
        implements AuthenticationSuccessHandler {

    private final CartMergeService cartMergeService;
    private final SavedRequestAwareAuthenticationSuccessHandler redirect =
        new SavedRequestAwareAuthenticationSuccessHandler();

    MergeGuestCartSuccessHandler(CartMergeService cartMergeService) {
        this.cartMergeService = cartMergeService;
    }

    @Override
    public void onAuthenticationSuccess(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication)
            throws IOException, ServletException {

        HttpSession session = request.getSession(false);
        if (session != null) {
            Object candidate = session.getAttribute("GUEST_CART_ID");
            if (candidate instanceof String guestCartId) {
                // In a real application, extract an immutable user ID from the principal.
                // merge must verify guest-cart association, TTL,
                // ownership, transactions, and idempotency.
                cartMergeService.mergeForAuthenticatedUser(
                    guestCartId, authentication.getName());

                // Remove only after the merge has committed successfully.
                session.removeAttribute("GUEST_CART_ID");
            }
        }
        redirect.onAuthenticationSuccess(request, response, authentication);
    }
}

interface CartMergeService {
    void mergeForAuthenticatedUser(String guestCartId, String userId);
}
```

This is an **integration pattern**, not a complete business service. Using `authentication.getName()` is illustrative; in production switch to the authenticated principal's **immutable account ID**, never a user ID supplied by a form, query, or anonymous session.

**Note on merge failures:** if the merge fails, the handler should neither delete the marker nor return a misleading success redirect. However, authentication **may already have been persisted** before the success handler runs, so do not assume throwing an exception rolls back the login. You can design a "logged in, cart sync pending" UX, an idempotent retry queue, or a controlled workflow as business rules require.

### 6.2. Attaching the handler to `HttpSecurity.formLogin`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class GuestCartLoginConfiguration {

    @Bean
    SecurityFilterChain guestCartChain(
            HttpSecurity http,
            CartMergeService cartMergeService) throws Exception {

        var mergeOnSuccess =
            new MergeGuestCartSuccessHandler(cartMergeService);

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/cart/guest", "/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(login -> login
                .successHandler(mergeOnSuccess))
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
    }
}
```

This is an **alternative configuration** for the `SecurityFilterChain` bean from section 3; do not create two chains matching the same requests without proper matchers/order. `SavedRequestAwareAuthenticationSuccessHandler` keeps standard saved-request redirection instead of substituting an arbitrary client-supplied `returnUrl`.

### 6.3. What if `newSession()` is chosen instead of `changeSessionId()`?

With `newSession()`, Spring Security does not copy most application attributes. Consequently, `GUEST_CART_ID` from session A **may not exist in session B when the success handler executes**. Do not write a failing handler and then "fix" it with `none()`.

There are two design options:

1. **Preferred:** transfer the guest cart via a separate workflow holding a bounded, well-scoped business token with a TTL, processed in a service right at the authenticated boundary; avoid relying on copying all session attributes.
2. **Advanced:** customize `SessionFixationProtectionStrategy.extractAttributes(HttpSession)` to transfer only an allowlist such as `GUEST_CART_ID`/`UI_LOCALE` alongside Spring Security's internal attributes. Wiring a custom strategy into the **actual authentication mechanism** must be tested carefully (section 7).

Never carry old `SecurityContext` objects, transaction state, payment details, or access tokens from an anonymous session into an account merely for business convenience.

## 7. Advanced Servlet: allowlisting when creating a new session

`SessionFixationProtectionStrategy` is the implementation that calls `HttpSession.invalidate()` and creates a new session. When configured with `migrateSessionAttributes(false)`, it still retains certain **internal Spring Security attributes** for authentication/request caching; ordinary application attributes are not copied. Via `extractAttributes(HttpSession)`, you can subclass it to include **only approved attributes**.

### 7.1. Selective strategy example

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import jakarta.servlet.http.HttpSession;
import org.springframework.security.web.authentication.session.SessionFixationProtectionStrategy;

final class AllowlistedSessionMigrationStrategy
        extends SessionFixationProtectionStrategy {

    private static final Set<String> SUPPORTED_LOCALES = Set.of("vi", "en");

    AllowlistedSessionMigrationStrategy() {
        // Superclass keeps only internal Spring Security attributes.
        setMigrateSessionAttributes(false);
    }

    @Override
    protected Map<String, Object> extractAttributes(HttpSession previous) {
        // Retain internal attrs chosen by Spring Security.
        Map<String, Object> selected =
            new HashMap<>(super.extractAttributes(previous));

        Object locale = previous.getAttribute("UI_LOCALE");
        if (locale instanceof String language
                && SUPPORTED_LOCALES.contains(language)) {
            selected.put("UI_LOCALE", language);
        }

        Object cart = previous.getAttribute("GUEST_CART_ID");
        if (cart instanceof String cartId
                && cartId.length() >= 16
                && cartId.length() <= 128) {
            // This is only a structural check; the service must verify
            // unclaimed status, guest/session binding, TTL, and ownership.
            selected.put("GUEST_CART_ID", cartId);
        }

        return selected;
    }
}
```

**This is an API study example**; do not interpret checking `length()` as validating the cart token: length proves nothing about origin, randomness, ownership, or unclaimed status. Real verification must live inside `CartMergeService`, after a fresh `Authentication` exists.

**Integration note:** In Spring Security 6+, the authentication mechanism is responsible for calling `SessionAuthenticationStrategy` on authentication success. Do not assume that declaring an `AllowlistedSessionMigrationStrategy` bean or placing it in a DSL unused by the mechanism automatically swaps the strategy for every form/OAuth2 login. When customizing deeply, wire the strategy **into the exact authentication mechanism**, preserve concurrency/session registry and logout hooks, and test login end-to-end.

### 7.2. Why not copy the entire attribute map?

A "copy everything" approach can accidentally preserve:

- `PENDING_PAYMENT_ID` from a prior session/account.
- `PREVIOUS_USER_ID` or stale role caches.
- Another user's authorization result/scope cache.
- One-time OTP/password-reset data.
- Large or non-serializable objects, risking errors in Redis/Spring Session.
- `HttpSessionBindingListener` beans that received `valueUnbound` on invalidation and are left in an invalid state after re-binding.

**Allowlisting is necessary but not sufficient**: even an allowlisted attribute must be evaluated at transition time. If a cart was already claimed in a parallel request, the handler cannot blindly claim it again just because the attribute remained in the session.

## 8. Saved requests and returning to the page being viewed

A common UX is a guest visiting `GET /orders`, getting redirected to login, and returning to `/orders` afterward. That is the job of the **request cache**, not a reason to store arbitrary client-controlled request bodies or URLs in the session.

In Servlet, Spring Security uses:

- `ExceptionTranslationFilter`: when a request lacks authentication, it can save the original request before sending the user to login.
- `HttpSessionRequestCache`: stores `SavedRequest` in `HttpSession` per configuration.
- `SavedRequestAwareAuthenticationSuccessHandler`: after authentication, consults the saved request to redirect to the proper target.

In WebFlux, `WebSessionServerRequestCache` and `RedirectServerAuthenticationSuccessHandler` serve the corresponding roles.

```mermaid
sequenceDiagram
    participant U as Browser
    participant Security as Security filters
    participant Cache as RequestCache
    participant Login as Login handler
    U->>Security: GET /orders (unauthenticated)
    Security->>Cache: Save request to protected page
    Security-->>U: Redirect /login
    U->>Login: POST /login + valid CSRF
    Login->>Login: Authenticate + session fixation protection
    Login->>Cache: Retrieve saved request
    Login-->>U: Redirect /orders (allowed target)
```

### Warning on open redirects and request replay

Never grab `returnUrl` from a query param and execute:

```java
// UNSAFE if returnUrl comes from the client:
response.sendRedirect(request.getParameter("returnUrl"));
```

This can open an **open redirect**, sending users to a phishing site after login. When custom destinations are needed, restrict to internal **relative paths**, validate canonicalization/encoding, and reject `//external.example`, arbitrary `https:` schemes, and control characters. Prefer Spring Security's request cache/redirect mechanisms.

Never automatically **replay POST requests that pay, transfer funds, or delete data** simply because that request happened before login. Saved requests are meant to return to resources; any sensitive operation must be actively re-submitted by the user after authenticating, with a fresh CSRF token and business idempotency key.

### When using `newSession()`

Spring Security documentation confirms that certain **internal attributes related to saved requests** may still be transferred under `newSession()`. However, exact behavior depends on version, security chain, and customized request caches. Test all cases:

1. Guest visits `GET /orders`, logs in successfully → returns to `/orders`.
2. No saved request → redirects to a safe landing page.
3. User sets `returnUrl=https://attacker.example` → does not redirect externally.
4. Redirect must not retain data from a previous user or different account.

## 9. Reactive: WebSession preserves attributes when rotating ID

In Spring WebFlux, `WebSession` replaces `HttpSession` and provides Reactive APIs:

```java
Mono<Void> WebSession.changeSessionId();
Mono<Void> WebSession.invalidate();
```

`changeSessionId()` changes **the ID of the same WebSession** and updates storage; attributes normally remain intact. `invalidate()` destroys the session and state; the two APIs are not equivalent.

When WebFlux form login uses `WebSessionServerSecurityContextRepository`, Spring Security Javadoc confirms **saving `SecurityContext` rotates the session ID to guard against session fixation**. Consequently, guest data in session attributes can survive rotation, yet **does not automatically become account data**.

### 9.1. Standard WebFlux configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionTransitionSecurity {

    @Bean
    SecurityWebFilterChain webFluxChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/csrf", "/cart/guest", "/public/**")
                    .permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` merely states explicitly what is already enabled by default. Never use Servlet's `sessionManagement().sessionFixation()` DSL on `ServerHttpSecurity`; rotation in WebFlux resides in `ServerSecurityContextRepository` and `WebSession` management components.

### 9.2. Accessing guest data before login

`ServerWebExchange.getSession()` returns `Mono<WebSession>`. Never use `block()` to read state on the Reactor Netty event loop:

```java
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

Mono<String> guestCartId(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(session -> {
            Object value = session.getAttribute("GUEST_CART_ID");
            if (value instanceof String guestId) {
                return Mono.just(guestId);
            }
            return Mono.empty();
        });
}
```

A publisher runs only when subscribed inside the HTTP pipeline. Creating a `Mono` and discarding it does not guarantee state reads/writes happen. Never call `subscribe()` manually and return an HTTP response before the merge service finishes.

### 9.3. Reactive success handler merging guest data

`ServerAuthenticationSuccessHandler` takes `WebFilterExchange` and `Authentication`, returning `Mono<Void>`. A handler can process the cart **after authentication** and then delegate to the default redirect handler:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.WebFilterExchange;
import org.springframework.security.web.server.authentication.RedirectServerAuthenticationSuccessHandler;
import org.springframework.security.web.server.authentication.ServerAuthenticationSuccessHandler;
import reactor.core.publisher.Mono;

final class ReactiveCartMergeSuccessHandler
        implements ServerAuthenticationSuccessHandler {

    private final ReactiveCartMergeService cartService;
    private final ServerAuthenticationSuccessHandler redirect =
        new RedirectServerAuthenticationSuccessHandler();

    ReactiveCartMergeSuccessHandler(ReactiveCartMergeService cartService) {
        this.cartService = cartService;
    }

    @Override
    public Mono<Void> onAuthenticationSuccess(
            WebFilterExchange webFilterExchange,
            Authentication authentication) {

        return webFilterExchange.getExchange().getSession()
            .flatMap(session -> {
                Object candidate = session.getAttribute("GUEST_CART_ID");
                if (!(candidate instanceof String guestCartId)) {
                    return Mono.empty();
                }

                // Non-blocking service verifies ownership/TTL, idempotency,
                // then merges into the account by immutable user ID.
                return cartService.mergeForAuthenticatedUser(
                        guestCartId, authentication.getName())
                    .then(Mono.fromRunnable(() ->
                        session.getAttributes().remove("GUEST_CART_ID")));
            })
            .then(redirect.onAuthenticationSuccess(
                webFilterExchange, authentication));
    }
}

interface ReactiveCartMergeService {
    Mono<Void> mergeForAuthenticatedUser(String guestCartId, String userId);
}
```

This way, **merging, removing the attribute, and redirecting all belong to the same Reactor pipeline**. If the merge fails, the publisher propagates the error instead of issuing a false success redirect or deleting the cart before commit. Production apps need an explicit error policy: authentication may already have succeeded/saved context before the success handler, and a merge failure does not automatically roll back login. For services backed by blocking relational databases, offload execution appropriately or use reactive drivers; **never run blocking JDBC directly on the Netty event loop**.

### 9.4. Attaching the handler to WebFlux form login

```java
// Inside the SecurityWebFilterChain bean with ServerHttpSecurity http
// and ReactiveCartMergeService cartService bean:
return http
    .authorizeExchange(auth -> auth
        .pathMatchers("/login", "/csrf", "/cart/guest").permitAll()
        .anyExchange().authenticated())
    .formLogin(login -> login.authenticationSuccessHandler(
        new ReactiveCartMergeSuccessHandler(cartService)))
    .csrf(Customizer.withDefaults())
    .build();
```

This snippet **replaces** the `SecurityWebFilterChain` in section 9.1 rather than adding a second bean with overlapping matchers. Overriding `authenticationSuccessHandler(...)` may replace default handlers registered in the chain depending on version/config; verify that saved-request redirects, concurrency handling, and custom policies still work. `RedirectServerAuthenticationSuccessHandler` retains standard redirect/request-cache mechanics, but does not automatically restore other security handlers dropped by custom code.

### 9.5. What happens when WebSession is invalidated?

If the application **invalidates session A and creates a new session B** instead of only rotating the ID, `GUEST_CART_ID` in A's attributes **is lost**. When data must survive an intentional session invalidation, do not assume object A can be read after invalidation. Use a **separate migration workflow** with a verified business token, TTL, and user authorization. Never let the browser pass an arbitrary guest cart ID to "recover" someone else's assets.

## 10. States that must be cleared or revalidated after login

**Preserving necessary data does not mean preserving old privileges and security decisions.**

| State present in session | Recommended handling | Reason |
| --- | --- | --- |
| Previous user's `SecurityContext`/`Authentication` | Use Spring Security mechanisms to authenticate/save new context; clear properly on logout/user switch | Prevents privilege confusion. |
| CSRF token issued before login | Let `CsrfAuthenticationStrategy`/CSRF repository manage per stack; fetch new token if revoked | Old token may no longer be valid after authentication. |
| MFA challenge, recovery/OTP, password-reset state | Clear/revoke per flow; never copy to unrelated accounts | Prevents reuse/step skipping. |
| Unauthenticated transaction ID | Never bind directly to account; service verifies state/ownership and requires reconfirmation | Prevents transaction hijack and confused deputy. |
| Prices/discounts calculated in guest session | Recalculate from trusted sources after login | Prevents applying expired prices/promotions. |
| Saved redirect or OAuth2 request state | Let framework manage and validate `state`/`nonce` and target allowlists | Do not copy/replay arbitrarily; prevents open redirects. |
| Locale and theme selection | Keep only valid values; sync with profile if present | Prevents XSS/format injection and preference conflicts. |

**Switching accounts in the same browser** requires special care: if user A logs out while guest/session attributes still carry A's data, and user B logs in, default attribute retention could expose A's data to B. Account switching requires an identity-scoped cleanup policy, not just ID rotation.

### CSRF at the session-transition boundary

`POST /login` uses cookie sessions and therefore still requires a CSRF token under default matchers; `permitAll()` does not exempt CSRF. After login, the browser must send a token matching the current session:

- **Servlet:** `CsrfAuthenticationStrategy` can clear the old token upon new authentication success, requiring a fresh token fetch.
- **Reactive:** the CSRF/session repository and request handler govern lifecycle; `WebSessionServerCsrfTokenRepository` may even rotate the session ID when saving/deleting tokens, so a cookie change does not by itself prove login.
- When XOR masking is active, the next rendered token can differ as text even if the raw token did not change. Never compare token strings naively to conclude the session lost state.
- Never disable CSRF to keep anonymous forms working. Re-fetch the token from the view/endpoint before the next unsafe request.

### Correct cookies must accompany state

`Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` control session cookie scope. When the session ID rotates A → B, the browser must receive cookie B; if it keeps sending cookie A, the server may start a fresh session lacking guest data. That is **distinct** from a merge service bug.

With HTTPS behind a reverse proxy, verify trusted forwarded headers and actual `Set-Cookie` headers; avoid duplicate cookies with identical names on different paths/domains. Never print cookies/session IDs into logs for debugging.

## 11. Transactions, idempotency, and multiple tabs when transferring carts

This is the easiest area to get wrong when keeping a `GUEST_CART_ID` string in the session. Even if a handler runs once per HTTP request, **different** requests can execute concurrently:

- The user double-clicks login.
- Two tabs share session A and both submit POST login.
- The client retries after a timeout even though the first request committed the merge.
- An async job and a synchronous request claim the guest cart at the same time.
- A multi-node app has a session store/cache that does not synchronize instantaneously.

**Removing an attribute from the session is neither a distributed lock nor an exactly-once guarantee.** Two requests can read the same ID before either removes it.

### 11.1. Designing the service with a transactional contract

Example business interface:

```java
interface CartMergeService {
    // If the guest cart was already validly merged by THIS SAME account,
    // return success/idempotently without duplicating items.
    void mergeForAuthenticatedUser(String guestCartId, String userId);
}
```

Required service logic:

1. **Trusted target:** `userId` must come from the authenticated principal.
2. **Trusted source:** `guestCartId` comes from the server-side session or a verified guest proof; never accept raw query input as an ownership claim.
3. **Atomic claim:** Transition `GUEST` → `CLAIMED` using transactions/optimistic locking/unique constraints so two accounts cannot both claim it.
4. **Idempotency:** Retrying the same cart/user must yield the same outcome without doubling item quantities or applying coupons twice.
5. **Business revalidation:** Prices, inventory, shipping options, coupons, purchase limits, and discontinued items must be recalculated after login.
6. **Failure handling:** If the merge fails, do not delete the temporary marker before the service confirms commit; provide safe retry or clear UX messaging.

Transaction pseudocode (not verbatim SQL for every DB):

```text
BEGIN TRANSACTION

guest = SELECT guest_cart WHERE id = guestCartId FOR UPDATE
ASSERT guest exists AND guest.status == GUEST
ASSERT guest.expiresAt > now()
ASSERT guest proof/association is valid

if guest already claimed by this account and merge completed:
    return success (idempotent)
if guest claimed by another account:
    reject

revalidate line items, product price, availability, coupon rules
merge into authenticated cart with a unique merge operation key
mark guest.status = CLAIMED, guest.claimedBy = authenticatedUserId

COMMIT
```

In a real implementation, the "already claimed" check must run **before** asserting `status == GUEST` to support idempotent retries by design, or use a dedicated status/operation table. When adapting pseudocode, do not accidentally error on a valid retry simply because the status is already `CLAIMED`.

### 11.2. Account switching scenario

Suppose user A logged in, logged out, the browser still held application attributes, and then user B logs in:

```text
Session retains A's data -> logout -> B logs in

DANGEROUS: cart or draft owned by A is copied into B's account
CORRECT:   classify data by owner, clear or reject carry-over
           when the target account does not match the owner
```

A valid `GUEST_CART_ID` is strictly for **unclaimed guest state**. Once bound to account A, it is no longer a guest cart eligible for transfer to B. On logout, clear A-related state per logout policy and never leave behind a re-claimable "guest pointer." Sensitive data (orders, invoices, payment methods, shipping addresses) must always be queried strictly under **the current user's** authorization, never inherited from session A.

## 12. Testing Servlet: allowlist and cart merge handler

To test the session strategy API, use `MockHttpServletRequest`, `MockHttpServletResponse`, and `MockHttpSession`. To test redirect/merge, use the real success handler with a fake service without starting a server.

### 12.1. Unit test transferring only permitted attributes

Place this test in the same package as `AllowlistedSessionMigrationStrategy` from section 7.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;

import static org.junit.jupiter.api.Assertions.*;

class AllowlistedSessionMigrationStrategyTest {

    @Test
    void migratesOnlyAllowlistedApplicationState() {
        var sessionA = new MockHttpSession();
        sessionA.setAttribute("GUEST_CART_ID", "guest-cart-token-12345678");
        sessionA.setAttribute("UI_LOCALE", "vi");
        sessionA.setAttribute("PENDING_PAYMENT_ID", "sensitive-old-data");
        sessionA.setAttribute("UNTRUSTED_RETURN_URL", "//external.example");

        var request = new MockHttpServletRequest("POST", "/login");
        request.setSession(sessionA);
        request.setRequestedSessionId(sessionA.getId());
        request.setRequestedSessionIdValid(true);
        var response = new MockHttpServletResponse();
        String oldId = sessionA.getId();

        var authenticated = UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));

        new AllowlistedSessionMigrationStrategy()
            .onAuthentication(authenticated, request, response);

        var sessionB = request.getSession(false);
        assertNotNull(sessionB);
        assertNotSame(sessionA, sessionB);
        assertNotEquals(oldId, sessionB.getId());
        assertEquals("vi", sessionB.getAttribute("UI_LOCALE"));
        assertEquals("guest-cart-token-12345678",
            sessionB.getAttribute("GUEST_CART_ID"));
        assertNull(sessionB.getAttribute("PENDING_PAYMENT_ID"));
        assertNull(sessionB.getAttribute("UNTRUSTED_RETURN_URL"));
    }
}
```

This is a unit test of the **migration policy**; it does not prove the strategy bean was invoked during real form login. Follow up with MockMvc login tests and session store tests. Nor does it verify guest cart ownership; that belongs to the service.

### 12.2. Unit test ensuring success handler clears marker only after merge

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;

import static org.junit.jupiter.api.Assertions.*;

class MergeGuestCartSuccessHandlerTest {

    @Test
    void mergesThenClearsGuestCartMarker() throws Exception {
        var merges = new ArrayList<String>();
        CartMergeService service = (cartId, userId) ->
            merges.add(cartId + ":" + userId);

        var request = new MockHttpServletRequest("POST", "/login");
        var session = new MockHttpSession();
        session.setAttribute("GUEST_CART_ID", "guest-cart-token-12345678");
        request.setSession(session);
        var response = new MockHttpServletResponse();
        var auth = UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));

        new MergeGuestCartSuccessHandler(service)
            .onAuthenticationSuccess(request, response, auth);

        assertEquals(
            List.of("guest-cart-token-12345678:alice"), merges);
        assertNull(session.getAttribute("GUEST_CART_ID"));
        assertTrue(response.getStatus() >= 300 && response.getStatus() < 400);
    }

    @Test
    void mergeFailureKeepsGuestMarkerForSafeRecovery() {
        CartMergeService failing = (cartId, userId) -> {
            throw new IllegalStateException("test merge unavailable");
        };
        var request = new MockHttpServletRequest("POST", "/login");
        var session = new MockHttpSession();
        session.setAttribute("GUEST_CART_ID", "guest-cart-token-12345678");
        request.setSession(session);
        var auth = UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));

        assertThrows(IllegalStateException.class, () ->
            new MergeGuestCartSuccessHandler(failing)
                .onAuthenticationSuccess(
                    request, new MockHttpServletResponse(), auth));

        assertEquals("guest-cart-token-12345678",
            session.getAttribute("GUEST_CART_ID"));
    }
}
```

The second test only shows the marker is not deleted when the service throws. **It does not mean authentication was rolled back**: in Spring Security, the strategy/session/context are typically updated before the success handler executes. Add integration tests handling merge errors according to application policy to avoid losing carts or emitting improper responses.

### 12.3. Testing real login with MockMvc

With Spring Security Servlet and a test user source, add a test **executing real form login**, not just calling the handler:

```java
// Test body excerpt (Spring Boot 3.x, @SpringBootTest + @AutoConfigureMockMvc).
// MockMvc mvc and a CartMergeService test double are configured in the context.
// Static imports: csrf(), post(), authenticated().

var anonymous = new MockHttpSession();
anonymous.setAttribute("GUEST_CART_ID", "guest-cart-token-12345678");
String idA = anonymous.getId();

var result = mvc.perform(post("/login")
        .session(anonymous)
        .with(request -> {
            request.setRequestedSessionId(idA);
            request.setRequestedSessionIdValid(true);
            return request;
        })
        .with(csrf())
        .param("username", "alice")
        .param("password", "test-password"))
    .andExpect(authenticated())
    .andReturn();

var sessionB = result.getRequest().getSession(false);
assertNotNull(sessionB);
assertNotEquals(idA, sessionB.getId());

// Also verify the merge service was called with the right cart and user,
// the guest marker was cleared after successful merge,
// and the saved request was not replaced with an external redirect.
```

When using `changeSessionId()`, the same `HttpSession` preserves the attribute across rotation until the success handler consumes it. When using `newSession()`, to test the handler seeing `GUEST_CART_ID`, you need a **selective migration mechanism** or a separate token workflow. `with(csrf())` is a test post-processor supplying a valid token; `@WithMockUser` or `with(user("alice"))` **does not replace real login** when the goal is verifying fixation protection and the success handler.

## 13. Testing Reactive with StepVerifier

Spring WebFlux uses `MockWebSession`, `MockServerWebExchange`, and `WebFilterExchange`. Test goals: **the same session retains the guest marker after ID rotation; reactive merge completes before clearing the marker and redirecting**.

### 13.1. `WebSession.changeSessionId()` preserves attributes

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.server.MockWebSession;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebSessionGuestTransitionTest {
    @Test
    void rotatingIdKeepsGuestDataInSameWebSession() {
        var session = new MockWebSession();
        session.getAttributes().put(
            "GUEST_CART_ID", "guest-cart-token-12345678");
        String before = session.getId();

        StepVerifier.create(session.changeSessionId())
            .verifyComplete();

        assertNotEquals(before, session.getId());
        assertEquals("guest-cart-token-12345678",
            session.getAttribute("GUEST_CART_ID"));
    }
}
```

This test verifies `WebSession`'s contract, **not** that the old ID was evicted from a distributed session store. To verify authentication rotation, add tests for `WebSessionServerSecurityContextRepository.save(...)` and HTTP login.

### 13.2. Unit testing the Reactive success handler

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.web.server.WebFilterExchange;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveCartMergeSuccessHandlerTest {

    @Test
    void mergeCompletesBeforeRemovingGuestMarker() {
        var session = new MockWebSession();
        session.getAttributes().put(
            "GUEST_CART_ID", "guest-cart-token-12345678");

        var exchange = MockServerWebExchange.builder(
                MockServerHttpRequest.post("/login"))
            .session(session)
            .build();
        var webFilterExchange = new WebFilterExchange(
            exchange, current -> Mono.empty());

        var merged = new AtomicInteger();
        ReactiveCartMergeService service = (cart, user) ->
            Mono.fromRunnable(() -> {
                assertEquals("guest-cart-token-12345678", cart);
                assertEquals("alice", user);
                merged.incrementAndGet();
            });

        var auth = UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));

        StepVerifier.create(
                new ReactiveCartMergeSuccessHandler(service)
                    .onAuthenticationSuccess(webFilterExchange, auth))
            .verifyComplete();

        assertEquals(1, merged.get());
        assertNull(session.getAttribute("GUEST_CART_ID"));
        assertNotNull(exchange.getResponse().getStatusCode());
        assertTrue(
            exchange.getResponse().getStatusCode().is3xxRedirection());
    }
}
```

The example verifies that **the merge publisher runs before attribute removal and redirection**. Extend tests with a `Mono.error(...)` case: the handler must emit an error, preserve the guest marker, and never commit a "merged" redirect. If the real service uses database transactions, add dedicated integration tests for rollback/idempotency.

## 14. HTTP end-to-end: guest cart → login → account cart

Unit tests reading only session objects do not prove cookies A/B, CSRF, or the session store. HTTP test suites must create guest data **before login**, perform real authentication, and query data bound to the user.

### 14.1. Request matrix

```text
Client A / cookie jar A:
  GET  /csrf           -> CSRF token + SESSION=A
  POST /cart/guest     -> creates guestCartId in session A
  POST /login          -> valid credentials + CSRF; receives SESSION=B
  GET  /cart/me        -> guest cart merged into current account

Client B / holding only OLD cookie A:
  GET  /cart/me        -> must not be authenticated as user A

Client C / another account:
  POST /login          -> different account logs in
  GET  /cart/me        -> must not see a cart it does not own
```

At `POST /cart/guest`, the browser must send the active CSRF token because the route is unsafe. If the server emits a fresh cookie while updating the session, **capture the latest cookie** from the response and use it on the next request. After login a new CSRF token may apply; fetch a fresh token before the next business POST instead of blindly reusing the pre-login token.

### 14.2. Minimum assertions

| Step | What must be proven |
| --- | --- |
| Create guest cart | Session holds only a minimal ID/marker; server-side cart has `GUEST` status. |
| Successful login | Fixation protection remains active: new ID B differs from A when valid session A existed. |
| Success handler | Merge service executes with **the authenticated account ID**, not from a query parameter. |
| After merge | `GUEST_CART_ID` is cleared; account cart is accurate without duplicate line items from retries. |
| Cookie B hits private page | Accesses under the newly logged-in user. |
| Old cookie A hits private page | **Does not** carry B's privileges. |
| Login with wrong password | Does not merge guest cart into any account. |
| Different user logs in | Cannot seize an already-claimed guest cart or another account's cart. |
| Using saved request | Redirects to a valid page; no open redirect or POST replay. |
| Logout then switch user | No sensitive data or prior-owner cart remains. |

### 14.3. GET endpoint issuing CSRF tokens for tests

In WebFlux, `CsrfWebFilter` exposes `Mono<CsrfToken>` via the attribute keyed by `CsrfToken.class.getName()`. To give the client the handler-processed token (possibly XOR-masked in Spring Security 6+), create this controller:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

record CsrfView(String headerName, String parameterName, String token) {}

@RestController
class CsrfViewController {
    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfView>> token(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());
        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CSRF token publisher has not been exposed by the filter"));
        }
        return publisher.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfView(
                token.getHeaderName(),
                token.getParameterName(),
                token.getToken())));
    }
}
```

The `Mono` must be **consumed in the HTTP pipeline** so the repository can generate/save the token and issue the appropriate session cookie. Do not call `subscribe()` inside the controller and return the response before saving finishes. `GET /csrf` must be permitted before login; the response should set `Cache-Control: no-store` and contain no authentication secrets beyond the needed token.

### 14.4. A WebTestClient skeleton for Reactive

Spring Security Test example with `WebTestClient` bound to the application context with `springSecurity()`; requires the `GET /csrf` controller in section 14.3 and the cart service/API above:

```java
// Integration test body excerpt; depends on the test application context.
// Client does not maintain a cookie jar automatically: pass cookies explicitly.
// Spring Security Test: .apply(springSecurity()) in setup.

var getToken = client.get().uri("/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectBody(CsrfView.class)
    .returnResult();

CsrfView csrf = getToken.getResponseBody();
var cookieA = getToken.getResponseCookies().getFirst("SESSION");
assertNotNull(csrf);
assertNotNull(cookieA);

// Call the guest cart creation API with the header token; carry forward the new cookie
// if the server emits another Set-Cookie after this POST.
var created = client.post().uri("/cart/guest")
    .cookie(cookieA.getName(), cookieA.getValue())
    .header(csrf.headerName(), csrf.token())
    .exchange()
    .expectStatus().isNoContent()
    .expectBody()
    .returnResult();

var currentCookie =
    created.getResponseCookies().getFirst(cookieA.getName());
if (currentCookie == null) currentCookie = cookieA;

var login = client.post().uri("/login")
    .cookie(currentCookie.getName(), currentCookie.getValue())
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData("username", "alice")
        .with("password", "test-password")
        .with(csrf.parameterName(), csrf.token()))
    .exchange()
    .expectStatus().is3xxRedirection()
    .expectBody()
    .returnResult();

var cookieB = login.getResponseCookies().getFirst("SESSION");
assertNotNull(cookieB);
assertNotEquals(currentCookie.getValue(), cookieB.getValue());

// Continue: GET /cart/me with cookieB must return merged data,
// GET with cookieA from another client must not be authenticated as alice.
```

This snippet is a **test skeleton**, not a standalone test class: import `MediaType`, `BodyInserters`, the models, and `assert*`; the test context must configure a persistence-backed `ReactiveCartMergeService` test bean and user `alice`. Do not use `mockUser()` to replace real POST login, because you need to verify **session rotation and the success handler**. For real/Redis session store tests, run HTTP against a real container, two independent cookie jars, and check old-ID aliasing across nodes.

## 15. Regression matrix for guest → authenticated data transition

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | Guest session has valid cart and locale, Servlet `changeSessionId` | ID rotates, attributes preserved; handler merges cart properly. |
| T02 | Guest session has cart, Servlet `migrateSession` | New session object; attrs copied per policy. |
| T03 | Servlet `newSession` without custom migration | Old application attrs do not automatically appear in the new session. |
| T04 | `AllowlistedSessionMigrationStrategy` | Valid locale and cart marker stay; sensitive payment/malicious returnUrl dropped. |
| T05 | Empty guest session | Normal login; no bogus cart created. |
| T06 | Expired or already-claimed guest cart | Merge rejected per policy; never bound to wrong account. |
| T07 | Login with wrong password | No merge; no authenticated privileges granted. |
| T08 | Login with right password and CSRF token | Both fixation protection and merge succeed. |
| T09 | POST login without CSRF token | Rejected by CSRF; merge does not run. |
| T10 | Guest cart belongs to another user/account | Cannot be claimed by the new user. |
| T11 | Two tabs log in simultaneously | Merged once via unique operation/idempotency. |
| T12 | Client retries after timeout | Does not double quantities/coupons. |
| T13 | Merge service fails before commit | Does not delete marker and claim success; recovery path exists. |
| T14 | Merge commits successfully but response times out | Retry still does not duplicate the cart. |
| T15 | User logs out then another user logs in | Data owned by the previous user never transfers mistakenly. |
| T16 | Internal GET saved request | Redirects to the right safe page after login. |
| T17 | `returnUrl` points to external site | No open redirect. |
| T18 | Only a pending transactional POST existed | Never auto-replays sensitive POSTs after login. |
| T19 | WebFlux `changeSessionId()` in pipeline | ID rotates, attributes kept; no manual `block()`/`subscribe()`. |
| T20 | WebFlux custom auth success handler | Merge `Mono` completes before removing marker and redirecting. |
| T21 | WebFlux login rotates cookie A → B | B is authenticated; old A has none of B's privileges. |
| T22 | Old CSRF token after login | Client fetches fresh token if repository revokes it. |
| T23 | Multiple nodes with Spring Session | Consistent cart/claim policy; old A does not map to authenticated state. |
| T24 | Input locale not on allowlist | Uses default/profile value; never copies strange input. |
| T25 | Cart holds stale SKUs, prices, coupons | Business revalidation runs before merging. |

**Layered testing:** unit-test attribute allowlist/strategy → fake service + success handler → MockMvc/WebTestClient real login → database/transaction integration → HTTP cookies and distributed session store. A test showing only that `GUEST_CART_ID` remained in the session **does not prove the cart was validly bound to the account**.

## 16. Diagnosing lost or misbound guest data

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Cart disappears right after login on Servlet | `newSession()` used without transferring guest marker, or handler cleared attr too early | Verify session strategy, migration policy, and success handler order. |
| Cart remains but contents are wrong | Merge copied prices/quantities/coupons from guest state without revalidation | Merge via domain service with validation instead of blindly copying session objects. |
| Account A's cart appears in B | Logout/account switch did not clear owned state, or service skipped ownership checks | Separate guest state from account state, block re-claim, and test account switching. |
| Wrong-password login still claimed the cart | Merge ran before authentication succeeded | Execute only in the success flow using the authenticated principal. |
| Cart duplicated when logging in across two tabs | Only removed session attribute without atomic claim/idempotency | Use database transactions/unique keys/locking; test concurrent requests. |
| Post-login redirect goes to another website | Trusted user-supplied `returnUrl` without validation | Use default `RequestCache` or allowlist relative paths. |
| Login succeeds without returning to previous page | Custom success handler skipped `SavedRequestAwareAuthenticationSuccessHandler` or request cache was cleared | Delegate to the right handler; test saved request and fallback redirects. |
| `migrateSession()` breaks session-scoped bean | `invalidate()` triggered unbind/destroy and copied the reference | Inspect listener lifecycle; prefer `changeSessionId()` on modern Servlets. |
| `newSession()` still contains some Spring Security attrs | Internal behavior of `SessionFixationProtectionStrategy` | Do not assume an empty session; test only permitted application attrs. |
| WebFlux succeeds yet guest marker remains | Built merge `Mono` and dropped the publisher, or called `subscribe()` manually | Use `flatMap`/`then` and return a single `Mono<Void>` in the success handler. |
| WebFlux login fails to restore authentication | Custom `ServerSecurityContextRepository` read/write mismatch | Align repositories between form login and the security chain. |
| Session cookie changes during GET for CSRF token | `WebSessionServerCsrfTokenRepository` can rotate ID when saving token | Compare cookies at the proper request checkpoints; do not infer login from cookie changes. |
| Next POST gets `403` | Old CSRF token, new session/cookie, or raw/masked token mismatch | Distinguish CSRF denial from authorization; fetch fresh token from the right repository. |
| Browser does not send cookie after login | `Secure`/HTTP, `SameSite`, `Domain`/`Path`, CORS, proxy | Inspect `Set-Cookie`/`Cookie` over HTTPS in dev tools without logging values. |
| Old ID A still accesses private pages | Missing session fixation protection or session store kept alias A | Test A/B via two real clients; fix strategy/store; never disable protection. |
| Cart not merged despite valid marker | Blocked by TTL/ownership/claim constraint, DB outage, or old-session-ID linkage | Diagnose domain rules; design a separate nonce surviving rotation. |
| Upgrading Spring Security/Spring Session changes behavior | Session strategy, request cache, auth success handler, or cookie resolver changed | Pin compatible BOM, read migration notes, re-run matrix T01–T25. |

**Investigation sequence:** HTTP method and security chain → did session A exist → did CSRF and authentication succeed → strategy rotates ID A→B → did guest data exist before/after rotation → did success handler run → domain merge/transaction outcome → when was marker removed → cookie on next request → verify current owner/account and session store.

### Logging without exposing credentials

Never put raw session IDs, a `GUEST_CART_ID` that could act as a bearer proof, access tokens, cookies, passwords, CSRF tokens, or secret-bearing exception messages into logs or test reports. Some test assertions automatically print cookie values on failure, so in production-like HTTP integration tests compare booleans and use static messages rather than printing both ID strings.

Safe structured event example:

```text
event=guest_cart_merge
method=POST
route=/login
result=SUCCESS
cart_claimed=true
session_rotated=true
request_id=<correlation-id-synthetic>
```

The dummy ID in the example only illustrates separating correlation IDs from session IDs. If you need to diagnose a specific cart, use an internal reference ID governed by access control and retention policies; never ship secret tokens to telemetry.

## 17. Hands-on exercise

Build a Spring Security application with `POST /cart/guest`, `GET /csrf` (for WebFlux), `POST /login`, `GET /cart/me`, and `POST /logout`, with test account `alice`. Satisfy:

1. **Data classification:** Allowlist `GUEST_CART_ID` and `UI_LOCALE`; reject `PENDING_PAYMENT_ID`, untrusted URLs, and client-supplied user IDs.
2. **Servlet default:** Use `changeSessionId()`. Create a guest cart, POST login with valid CSRF, assert ID A differs from B and the cart transfers properly to the logged-in user.
3. **Servlet `newSession()`:** Prove the guest attribute is absent by default; implement controlled migration or a separate token workflow without disabling session fixation.
4. **Reactive WebFlux:** Use `WebSession` and `ReactiveCartMergeSuccessHandler` returning `Mono<Void>`; test with StepVerifier that merge finishes before clearing the marker.
5. **Business data:** Implement an idempotent DB transaction; simulate two tabs/same guest cart, post-commit timeout, and retry; verify the cart is never duplicated.
6. **Navigation:** Test an internal GET saved request and a `returnUrl` pointing to an external site; never auto-replay sensitive transactional POSTs.
7. **Session security:** Wrong login does not merge; old cookie A carries no new `Authentication`; logout/user switch never leaks the previous account's data.
8. **Deployment:** Enable HTTPS-appropriate cookie flags, fetch fresh CSRF after login, and run against Spring Session/Redis if production uses a distributed session store.

**Self-check questions:**

- Why does `changeSessionId()` preserve the shopping cart attribute while still preventing session fixation?
- Why does `newSession()` avoid copying application attributes yet may still keep the internal request cache?
- Why is a `GUEST_CART_ID` inside a server-side session **not absolute proof** that the current account owns the cart?
- Why must the merge service be idempotent even though the success handler removes the attribute after merging?
- Why shouldn't `@WithMockUser`/`mockUser()` fully replace POST login in rotation tests?
- Why might the browser see the CSRF token change after login even when the cart attribute was preserved?
- In WebFlux, why is `merge().then(removeMarker)` right whereas calling `subscribe()` inside the handler is wrong?

## 18. Summary

- **Preserving necessary data** is a **selective policy**, not copying the entire anonymous session after login.
- **Session fixation protection must always remain active**: rotate ID A→B and ensure old A cannot be used to inherit B's privileges.
- **Servlet `changeSessionId()` keeps attributes** of the same session; `migrateSession()` copies attributes to a new session; `newSession()` does not carry application attributes by default, though some internal Spring Security attributes may remain.
- **Carts and business data must be verified in a domain service**: trusted guest source, account ID from `Authentication`, TTL, ownership, transactions, idempotency, revalidation, and post-commit cleanup.
- **Saved requests use the framework request cache**, never redirecting to arbitrary client-supplied URLs and never replaying sensitive POSTs after login.
- **WebFlux keeps attrs across `WebSession.changeSessionId()`**, but reactive handlers must return the complete publisher; never `block()` or manually `subscribe()`.
- **CSRF, cookie flags, HTTPS/HSTS, CORS, CSP, session timeout, and authorization** continue working together in `SPRING_SECURITY_HTTP_PROTECTION`. Never disable a defense layer merely to "keep guest data."

## Official references

- [Spring Security — Servlet Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security API — SessionFixationProtectionStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/SessionFixationProtectionStrategy.html)
- [Spring Security API — ChangeSessionIdAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/ChangeSessionIdAuthenticationStrategy.html)
- [Spring Security API — SessionManagementConfigurer.SessionFixationConfigurer](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.SessionFixationConfigurer.html)
- [Spring Security API — SavedRequestAwareAuthenticationSuccessHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/SavedRequestAwareAuthenticationSuccessHandler.html)
- [Spring Security API — HttpSessionRequestCache](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/savedrequest/HttpSessionRequestCache.html)
- [Spring Security — Servlet RequestCache](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security API — WebSessionServerSecurityContextRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/context/WebSessionServerSecurityContextRepository.html)
- [Spring Security API — ServerAuthenticationSuccessHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/ServerAuthenticationSuccessHandler.html)
- [Spring Security API — RedirectServerAuthenticationSuccessHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/RedirectServerAuthenticationSuccessHandler.html)
- [Spring Security API — ServerHttpSecurity.FormLoginSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.FormLoginSpec.html)
- [Spring Security API — WebSessionServerRequestCache](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/savedrequest/WebSessionServerRequestCache.html)
- [Spring Framework — WebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Security — Reactive CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Web Security Testing Guide: Session Fixation](https://wstg.owasp.org/latest/10-Session_Management/03-Session_Fixation/)
