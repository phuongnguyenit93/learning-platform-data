# Checking Permissions Based on Authentication Instead of Client-Supplied Attributes

Spring Session saves and restores `HttpSession` or `WebSession` state from a shared store such as Redis or JDBC. When integrated with Spring Security, the session can hold a `SecurityContext` containing an authenticated `Authentication`. On each request, Spring Security restores the security context and uses that identity and those authorities to decide what the caller is allowed to do.

Access permissions must be determined from the `Authentication` established by Spring Security after authentication, combined with server-side authorization policies. Do not read roles, user IDs, an `isAdmin` flag, permission lists, or login status from the request body, query parameters, arbitrary cookies, or client-set headers. Clients can tamper with those values. A session ID is an identifier the client sends back for the server to look up a session; it does not allow the client to choose trusted `Authentication` contents.

## 1. Authentication and SecurityContext

Spring Security represents a request's identity with `Authentication`. This object typically holds:

- `principal`: the authenticated identity, usually `UserDetails`, an application principal object, or user info from an identity provider.
- `credentials`: data used for authentication, such as a password before authentication finishes. Providers typically erase sensitive credentials after authentication when possible.
- `authorities`: permissions granted to the principal, such as `ROLE_ADMIN`, `ORDER_READ`, or `ORDER_APPROVE`.
- authentication status and other auxiliary metadata.

`SecurityContext` holds the current `Authentication`. In Servlet applications, Spring Security typically exposes the context via `SecurityContextHolder` while processing a request. `SecurityContextRepository` is responsible for loading and saving the context per configuration.

When using Spring Session with Servlet, `HttpSessionSecurityContextRepository` can store `SecurityContext` in `HttpSession`. Spring Session replaces the default session storage with a Redis/JDBC repository, so the security context can be shared across instances. In WebFlux, Spring Security uses reactive security context and `WebSessionServerSecurityContextRepository` to integrate context with `WebSession`.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant S as Spring Security
    participant R as Spring Session Repository
    participant A as Application
    C->>F: Request with session ID
    F->>R: Restore session
    R-->>F: Session with SecurityContext
    F->>S: Request with session wrapper
    S->>S: Load SecurityContext and Authentication
    S->>S: AuthorizationManager checks permissions
    alt Allowed
        S->>A: Forward request
        A-->>C: Response
    else Denied
        S-->>C: 401 or 403
    end
```

The session repository stores session data server-side. The client only sends the session ID via a configured cookie or header; the server uses that ID to look up the stored context. If the ID is invalid, expired, or revoked, the request has no authenticated `Authentication` from that session.

## 2. Why Are Client-Supplied Attributes Untrustworthy?

Clients control request data. If an API accepts `role`, `isAdmin`, `userId`, or `permissions` from JSON and uses them directly for authorization, a caller can modify the payload to grant themselves privileges.

Dangerous example:

```java
public record UpdateProfileRequest(
        String displayName,
        String role,
        boolean admin) {
}

@PostMapping("/profile")
public void update(UpdateProfileRequest request) {
    if (request.admin() || "ADMIN".equals(request.role())) {
        adminService.performPrivilegedAction();
    }
}
```

A request can be sent with `admin: true` or `role: "ADMIN"`. Placing data in JSON, hidden form fields, local storage, custom cookies, or headers does not make it more trustworthy.

Client-supplied attributes can still be used for display purposes or non-sensitive business inputs, yet must be validated and checked. For example, `displayName` is data the user wants to update; the server must still validate its length, characters, and permission to edit the profile. `role` or `ownerId` must not be used as the source for determining the caller's identity or permissions.

## 3. Authenticate First, Authorize Second

Authentication answers the question "who does the request belong to?". Authorization answers "what actions is that identity allowed to perform on which resources?".

Typical flow:

1. The user submits credentials or a credential issued by a trusted system.
2. `AuthenticationManager` delegates the request to an appropriate `AuthenticationProvider`.
3. The provider verifies credentials against a trusted identity source and returns an authenticated `Authentication`.
4. Spring Security sets the current context and saves it via `SecurityContextRepository` when the authentication mechanism requires.
5. Subsequent requests carry the session ID; the server restores the context from the session.
6. `AuthorizationManager` or method security compares `Authentication` authorities against endpoint/method policies.

Never construct an authenticated `Authentication` directly from a username or role sent in the request. Only an authentication provider or a trusted authentication mechanism that has verified credentials may produce an authenticated result.

## 4. Configuring Permissions on HTTP Requests

For Servlet applications using Spring Security, rules can be declared in `SecurityFilterChain`:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/assets/**", "/login").permitAll()
                    .requestMatchers("/admin/**").hasRole("ADMIN")
                    .requestMatchers(HttpMethod.POST, "/orders/**")
                            .hasAuthority("ORDER_WRITE")
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
```

In this example:

- `/assets/**` and `/login` are permitted without logging in.
- `/admin/**` requires authority `ROLE_ADMIN` because `hasRole("ADMIN")` automatically prepends `ROLE_` by default.
- POST `/orders/**` requires the exact authority `ORDER_WRITE`.
- Remaining requests require authentication.

`hasRole("ADMIN")` and `hasAuthority("ROLE_ADMIN")` typically check the same authority when using the default prefix. `hasAuthority("ADMIN")`, on the other hand, looks for the exact string `ADMIN` without prepending `ROLE_`. Keep authority naming consistent across your authentication provider, database/identity provider, and authorization rules.

More specific rules should be placed before broad rules like `.anyRequest()`. Do not add administrative endpoints to `permitAll` just to avoid UI errors; fix the policy to match access requirements.

## 5. Retrieving Authentication in a Controller

Spring MVC can inject `Authentication` directly into a controller method:

```java
@GetMapping("/api/me")
public Map<String, String> currentUser(Authentication authentication) {
    return Map.of("username", authentication.getName());
}
```

If you need a strongly typed principal, you can use `@AuthenticationPrincipal`:

```java
@GetMapping("/api/me/profile")
public ProfileView profile(@AuthenticationPrincipal AppPrincipal principal) {
    return profileService.findView(principal.userId());
}
```

`AppPrincipal` here is an application-defined principal type placed into `Authentication` by the authentication provider. Do not cast from a request body value or a session attribute manually read by the controller. If an endpoint permits anonymous access, handle the case where no authenticated principal is present rather than assuming every request has a user.

Never return credentials or the entire `Authentication` object in responses. Only return fields needed by the UI, such as display name or publicly allowed profile details.

## 6. Protecting Business Operations with Method Security

Rules at the HTTP layer protect endpoints, yet services can be called from many places: other controllers, message listeners, schedulers, or internal flows. Method security places policies close to business operations.

Enable method security:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Then use `@PreAuthorize`:

```java
@Service
public class OrderApprovalService {

    @PreAuthorize("hasAuthority('ORDER_APPROVE')")
    public void approve(UUID orderId) {
        // Check status and update the order.
    }
}
```

Method security reads the current `Authentication` from the Spring Security-managed `SecurityContext`. A caller cannot grant `ORDER_APPROVE` by adding a field of the same name to a JSON request.

Ensure calls pass through the Spring proxy so method security is applied. Self-invocation within the same object may bypass the proxy and thus not trigger the interceptor as expected. For critical operations, test from the actual entry point and keep permission checks at appropriate service boundaries.

## 7. Authorizing by Resource, Not Only by Role

Having the `ORDER_READ` authority does not necessarily allow a user to read every order. Applications often need to check both general permissions and resource ownership.

For example, using an authorization bean to check ownership based on the authenticated principal:

```java
@Component("orderAuthorization")
public class OrderAuthorization {

    private final OrderRepository orders;

    public OrderAuthorization(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication authentication, UUID orderId) {
        if (authentication == null
                || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        if (authentication.getAuthorities().stream()
                .anyMatch(a -> a.getAuthority().equals("ORDER_READ_ALL"))) {
            return true;
        }

        if (!(authentication.getPrincipal() instanceof AppPrincipal principal)) {
            return false;
        }

        return orders.findById(orderId)
                .map(order -> order.ownerId().equals(principal.userId()))
                .orElse(false);
    }
}
```

Usage in a service:

```java
@PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
public OrderView readOrder(UUID orderId) {
    return orderQuery.loadView(orderId);
}
```

`orderId` can be supplied by the client because it identifies the resource the client wants to access; the server must check permissions on that resource. `principal.userId()` comes from `Authentication`, not from a client-declared `ownerId` parameter. If someone has permission to read all orders, the `ORDER_READ_ALL` authority must be granted by a trusted authorization source.

In large systems, ownership checks can be pushed into the query to avoid loading the resource before checking. For example, querying by both `orderId` and `ownerId` taken from the principal reduces unauthorized access risk and can be more efficient.

## 8. Do Not Read Permissions from Arbitrary HttpSession Attributes

Spring Security can store `SecurityContext` in the session. That does not mean the application should manually store `isAdmin`, `roleName`, or `permissions` and use them to make access decisions.

Unsafe example:

```java
Boolean admin = (Boolean) request.getSession()
        .getAttribute("isAdmin");

if (Boolean.TRUE.equals(admin)) {
    adminService.deleteUser(userId);
}
```

That value could be set accidentally in another flow, become staler than current permissions, or be written by unchecked code. If a client has an endpoint allowing arbitrary session attributes to be written, the risk is even higher. Use `Authentication.getAuthorities()` or `@PreAuthorize` to check permissions.

Session attributes can hold UI state such as the active tab, cart ID, or wizard state. Even when caching non-sensitive data in the session, treat it as a potentially stale cache and re-verify permissions on critical actions.

## 9. Session ID Is a Bearer Credential, Not a Source of Roles

The session ID is typically sent by the client in a cookie or header. Anyone holding a valid ID can try using that session, so the ID must be protected like a credential:

- Transmit only over HTTPS.
- For browser cookies, configure `Secure`, `HttpOnly`, and `SameSite` appropriately.
- Never log session IDs in logs, URLs, analytics, or error reports.
- Rotate the session ID after authentication to prevent session fixation.
- Invalidate the session on the server on logout or revocation.
- Set appropriate TTLs and test cookie/session expiration.

The server does not trust roles sent by the client alongside the session ID. The server uses the ID to look up the stored session, then retrieves the `SecurityContext` created by the authentication mechanism. If a session is modified directly in Redis/JDBC by an actor with unauthorized write access, that is a session store security breach; protect the backend with network isolation, ACLs/roles, secret management, and auditing.

## 10. Saving SecurityContext Properly

With login mechanisms provided by Spring Security, the framework typically establishes and saves `SecurityContext` via an appropriate `SecurityContextRepository`. When writing a custom authentication filter, merely setting the context on `SecurityContextHolder` may only identify the current request; without saving the context per the configured mechanism, the next request may no longer be logged in.

Conceptual example for a custom Servlet authentication flow:

```java
Authentication authenticated = authenticationManager.authenticate(
        new UsernamePasswordAuthenticationToken(username, password));

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authenticated);
SecurityContextHolder.setContext(context);

securityContextRepository.saveContext(context, request, response);
```

`securityContextRepository` must match the application's repository, typically configured to integrate with `HttpSession`/Spring Session if login is to persist across sessions. Custom filters also need to coordinate session authentication strategy, session fixation protection, and error handling. Never store passwords or raw credentials in the session.

Spring Security 6 uses deferred context loading and requires authentication flows to save the context under the explicit-save policy. When changing `requireExplicitSave`, custom authentication mechanisms must honor the corresponding save contract. Prefer built-in form login, OAuth2 login, or existing authentication filters whenever they meet requirements to avoid missing steps in custom implementations.

## 11. Order of SessionRepositoryFilter and Spring Security

In Servlet applications, `SessionRepositoryFilter` must run before `springSecurityFilterChain` so Spring Security sees the `HttpSession` wrapped by Spring Session. That allows `HttpSessionSecurityContextRepository` to read/write `SecurityContext` through the Redis/JDBC repository.

Spring Boot and Spring Session typically register filters in the proper order when using auto-configuration. If registering filters manually or configuring multiple filter chains, check the actual order. A filter running before Spring Session that creates a native container session can leave data outside the shared store, causing other nodes to fail to restore context.

In a multi-instance environment, all nodes must share the same session repository, namespace, serializer, and cookie configuration. If node A saves `SecurityContext` in Redis while node B uses a different repository or incompatible classpath, users may be randomly logged out or encounter context restoration errors.

## 12. Roles Can Become Stale Once Stored in Session

`Authentication` usually contains authorities as of authentication time. When `SecurityContext` is stored in the session, that list of permissions can persist until the session expires or is revoked. If an administrator removes a user's `ADMIN` role in the database, active sessions may still retain the old authority.

For high-risk permissions, maintain a refresh or revocation policy:

- Invalidate the user's sessions when roles change or an account is locked.
- Use a session version/credential version to detect stale contexts.
- Check current permissions against a trusted data source for especially sensitive actions.
- Use appropriate TTL/absolute session lifetimes and require re-authentication for critical actions.
- Monitor permission-change events and ensure all instances observe the updated state.

Never resolve stale authorities by trusting new roles sent by the client. The client is not an authorization source. If using `FindByIndexNameSessionRepository` or a corresponding indexed repository, you can look up a principal's sessions for revocation, while verifying index completeness and handling in-flight requests.

## 13. Logout and Session Revocation

Logout must terminate both security state and the server-side session. A Spring Security logout flow can clear `SecurityContext`, invalidate `HttpSession`, and delete cookies as configured. With Spring Session, the invalidation propagates to the shared repository so other instances do not restore the session.

Do not only delete the cookie in the browser. If the server-side session still exists, a stolen copy of the session ID can still be used. Conversely, if the server has invalidated it while the client retains the old cookie, the next request must be rejected and the client should discard the identifier per the logout/expiry response.

For administrative revocation of multiple sessions, verify admin permissions via `Authentication`, identify the target principal from trusted data, and use the repository index to find sessions. Audit the reason, actor, and result without logging plaintext session IDs or tokens.

## 14. WebFlux Uses Reactive Security Context

In WebFlux applications, do not use Servlet's `ThreadLocal`-based `SecurityContextHolder` to read identity inside a reactive pipeline. Use `ReactiveSecurityContextHolder` or method arguments supported by WebFlux/Spring Security.

Example:

```java
public Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
}
```

The reactive security context travels in Reactor Context rather than being pinned to a thread. Keep operations inside the `Mono`/`Flux` chain; do not call `block()` or manually `subscribe()` to read permissions and continue outside the pipeline.

Spring Session WebFlux uses `WebSession` and `WebSessionServerSecurityContextRepository` to persist the context in a reactive session. Authorization rules still must rely on framework-verified `Authentication`; only context access and asynchronous composition differ.

## 15. CSRF and Authorization Are Two Different Layers

Authority checks do not prevent CSRF by themselves. If a browser automatically sends session cookies to another site, an attacker can attempt to trigger requests on the user's behalf. Spring Security CSRF protection validates the corresponding token/policy; authorization checks whether the user is permitted to perform the action.

Do not disable CSRF simply because an endpoint uses sessions or already checks `Authentication`. For cookie-based browser apps, keep CSRF protection on state-changing requests unless another suitable protection design is in place. For stateless APIs using bearer tokens in the `Authorization` header, evaluate CSRF based on whether credentials are automatically sent by the browser and the actual client architecture.

## 16. Distinguishing 401 and 403

| Status | Common Meaning | Client-Side Behavior |
|---|---|---|
| `401 Unauthorized` | Request lacks a valid authenticated identity, or credentials/session are no longer valid | Log in or re-authenticate |
| `403 Forbidden` | Identity is established, but lacks permission to perform the action | Display insufficient-permissions notice; do not mechanically prompt to re-login |

An expired session typically leads to an unauthenticated state; a logged-in user missing `ORDER_APPROVE` typically receives 403. Exact response details depend on the entry point, access denied handler, and app type (browser/API). Do not expose internal details about other users' roles in authorization errors.

## 17. Testing Permissions Based on Authentication

Tests should verify both authorization rules and saving/restoring the session context:

| Test Case | How to Execute | What to Confirm |
|---|---|---|
| Unauthenticated | Call a protected endpoint without a session | Authentication required, typically 401 or login redirect |
| Valid authority | Log in as user with `ORDER_WRITE`, call POST order | Request permitted |
| Missing authority | Log in as user without `ORDER_WRITE` | Receives 403 |
| Client sends `role=ADMIN` | Add fake role in body/query/header | No privilege escalation |
| Client sends different `ownerId` | Attempt to access another user's order | Principal-based ownership check denies access |
| Shared session | Log in on instance A, send cookie to B | B restores the exact Authentication and authorities |
| Logout | Log out then resend old cookie | Session is no longer accepted |
| Revoked permission | Remove role and revoke/refresh session per policy | Next request does not use old authority |
| CSRF | Send state-changing request missing CSRF token when protection is enabled | Request is rejected |
| Multiple instances | Call privileged endpoint alternately across nodes | Consistent policy and context applied |

With MockMvc, authorization rules can be tested using `@WithMockUser` or the `user()` request post-processor. Example:

```java
mockMvc.perform(post("/orders")
        .with(user("alice").authorities(
                new SimpleGrantedAuthority("ORDER_WRITE")))
        .with(csrf()))
    .andExpect(status().isOk());
```

This test checks the endpoint's authority and CSRF rules; it does not prove a real login saved `SecurityContext` in Spring Session. Add integration tests that perform login, capture the cookie from the response, and call the endpoint on the next request—even better, route the request to another instance sharing the repository.

Do not test only authorized users. Test unauthorized users, anonymous access, clients spoofing roles/owner IDs, expired sessions, logout, and revoked roles. For resource ownership, create two users and two resources to prove one user cannot read the other's resource.

## 18. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Client changes `role` and accesses admin endpoint | Controller uses role from request instead of `Authentication` | Switch checks to `hasRole`, `hasAuthority`, or method security |
| Login succeeds but next request loses Authentication | Custom filter sets `SecurityContextHolder` without saving context | Use `SecurityContextRepository.saveContext` per configuration |
| One instance recognizes login, another treats as anonymous | Session store/namespace/serializer not shared or wrong filter order | Check `SessionRepositoryFilter`, `SecurityContextRepository`, and node config |
| User keeps old permissions after role removal | Authorities stored in session's SecurityContext | Revoke/refresh session or check current permissions for sensitive actions |
| `hasRole("ADMIN")` always denies | Granted authority is `ADMIN` instead of `ROLE_ADMIN` with default prefix | Align role prefix or use exact `hasAuthority` |
| User can view another user's resources | Only checking general role without ownership check | Check resource owner against authenticated principal |
| Logout only deletes cookie while session stays active | Server-side session not invalidated | Use Spring Security logout handlers and verify repository |
| State-changing request rejected despite valid Authentication | Missing CSRF token when CSRF protection is enabled | Send valid token and maintain proper CSRF policy |
| WebFlux fails to read Authentication | Using ThreadLocal `SecurityContextHolder` in reactive flow | Use `ReactiveSecurityContextHolder` and keep reactive chain |

## 19. Implementation Principles

- Use `Authentication` and `SecurityContext` established by Spring Security as the source of request identity.
- Read authorities from `Authentication.getAuthorities()` or use `hasRole`, `hasAuthority`, `@PreAuthorize`.
- Never trust roles, user IDs, owner IDs, admin flags, or permission lists sent by the client.
- Check permissions on resources using the authenticated principal and server-fetched ownership data.
- Let `SecurityContextRepository` store context in the session; custom authentication flows must save context per contract.
- Ensure `SessionRepositoryFilter` runs before the Spring Security filter chain in Servlet apps.
- Share the same session repository and compatible serializers across instances.
- Maintain a session revocation or refresh policy when user permissions change.
- Logout must invalidate the server-side session, not only delete the client-side cookie.
- Keep CSRF protection suited to cookie-based applications.
- For WebFlux, use reactive security context instead of `ThreadLocal` and do not block the event loop.
- Test allowed cases, denied cases, spoofed client attributes, logout, and node switching.

Spring Session enables sharing sessions across instances; Spring Security establishes user identity and permissions inside `Authentication`. When both components are integrated properly, the client only supplies a session identifier for the server to restore the authenticated context. Every access decision is made from authorities and resource relationships controlled by the server, so tampering with an attribute in a request can never escalate privileges.
