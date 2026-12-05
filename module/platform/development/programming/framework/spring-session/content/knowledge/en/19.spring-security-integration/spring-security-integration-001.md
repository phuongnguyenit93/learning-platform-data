# Stateful Sessions and Authentication Have Distinct Responsibilities

In a Spring Servlet application, HTTP session and authentication are two mechanisms that work together but solve two different problems. A session holds interaction state across multiple requests; authentication determines which principal is making the request and what authority information has been verified. Spring Session changes where `HttpSession` is stored, while Spring Security manages the authentication process, stores the `SecurityContext`, and checks access permissions.

Distinguishing these two responsibilities helps avoid mistakes such as treating every session as logged in, storing all business state inside `SecurityContext`, or thinking that moving sessions to Redis automatically makes authentication more secure. Spring Session can help multiple instances restore a session together; Spring Security still has to verify `Authentication` and authorization on every request.

This lesson focuses on Servlet applications using Spring Session with Redis or JDBC and integrating Spring Security in a stateful model. WebFlux uses `WebSession` and separate reactive APIs, and does not directly use the `HttpSession` configurations in this lesson.

## 1. Two Different Questions: Session State and Authenticated Identity

A web application may need to remember many kinds of information across requests:

- A visitor's temporary shopping cart.
- Language or UI preferences.
- Progress of a multi-step workflow.
- Verified login information.
- CSRF state or other security-supporting data.

Those pieces of data are not of the same kind. A session is a state storage area tied to an HTTP session. `Authentication` is an object describing the authenticated identity and granted authorities. `SecurityContext` is where Spring Security holds the current `Authentication` during request processing.

| Concept | Question Answered | Example |
|---|---|---|
| HttpSession | What state does the application need to remember across this client's requests? | Shopping cart, locale, wizard state |
| Authentication | Who does the current request represent and what authorities does it have? | Principal alice with ROLE_USER |
| SecurityContext | Where does Spring Security place the current Authentication during processing? | SecurityContext containing Authentication |
| SecurityContextRepository | How is SecurityContext restored/saved across requests? | HttpSessionSecurityContextRepository |
| Spring Session's SessionRepository | From which store is HttpSession data saved and loaded? | Redis or JDBC |

A session can exist without an authenticated `Authentication`. For example, an unauthenticated user adds items to a shopping cart; the application creates a session to store the cart. Conversely, an application can authenticate each request using a bearer token and not use `HttpSession` to store login state.

Therefore, you must not infer that having a session ID means the user is logged in, or that without a session the request is definitely unauthenticated. You must check `Authentication` according to the Spring Security mechanism configured.

## 2. Role of Spring Session

Spring Session manages the lifecycle and data of `HttpSession`. In Servlet integration, `SessionRepositoryFilter` wraps the request and response so that Servlet API calls such as `request.getSession()` work with the session managed by Spring Session.

With Redis or JDBC, the repository stores session data in a shared store. When a subsequent request carries a valid session ID, the repository reloads the data so the current instance can continue processing.

Spring Session is responsible for concerns such as:

- Creating, finding, updating, and deleting sessions.
- Storing `HttpSession` attributes in Redis or JDBC.
- Managing inactivity expiration according to repository configuration.
- Exchanging the session ID via cookie or configured resolver.
- Supporting session sharing across multiple instances.
- Publishing lifecycle events according to repository capabilities.

Spring Session does not verify passwords on its own, does not decide whether a user has an admin role, and does not replace Spring Security's `AuthenticationManager` or authorization rules.

## 3. Role of Spring Security

Spring Security handles authentication and authorization. When a user submits credentials, an authentication mechanism passes those credentials to `AuthenticationManager` or the corresponding authentication component. If successful, the application receives an `Authentication` containing a principal and authorities.

Main components:

| Component | Responsibility |
|---|---|
| AuthenticationManager | Coordinates the authentication process |
| AuthenticationProvider | Checks credentials according to a specific mechanism |
| Authentication | Represents the authenticated identity or authentication request |
| SecurityContext | Holds the current Authentication |
| SecurityContextHolder | Provides SecurityContext to request-handling code |
| SecurityContextRepository | Restores and saves SecurityContext across requests |
| AuthorizationFilter / authorization manager | Checks resource access permissions |

Spring Security places `SecurityContext` into `SecurityContextHolder` within the request scope. With a stateful configuration, `SecurityContextRepository` can save the context into `HttpSession` so subsequent requests restore `Authentication`.

Spring Security also handles related policies such as session fixation protection, logout management, CSRF, concurrent session control, and authorization. These features operate on the session when properly configured, but are not provided by Spring Session itself.

## 4. How Is SecurityContext Stored in HttpSession?

In a typical stateful Servlet configuration, Spring Security uses `HttpSessionSecurityContextRepository` as part of `SecurityContextRepository`. In modern configurations, the default repository may be `DelegatingSecurityContextRepository` combining `RequestAttributeSecurityContextRepository` and `HttpSessionSecurityContextRepository`.

General flow:

    Request with session ID
             |
             v
    SessionRepositoryFilter
             |
             | Restores HttpSession from Redis/JDBC
             v
    Spring Security filter chain
             |
             | SecurityContextRepository reads context
             v
    SecurityContextHolder
             |
             | Authentication is restored
             v
    Authorization checks permissions
             |
             v
    Controller / Service handles business logic

When authentication succeeds, the authentication mechanism creates or updates `SecurityContext`. The context is saved through `SecurityContextRepository` according to the save policy of the Spring Security configuration. With a model using `HttpSession`, `HttpSessionSecurityContextRepository` places `SecurityContext` into the session.

Conceptual configuration example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/public/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

When appropriate default stateful configuration is in place, Spring Security can store `SecurityContext` in `HttpSession`. Spring Session replaces the container's `HttpSession` storage mechanism with its repository. Controllers do not need to manually serialize `Authentication` to Redis or JDBC.

You should not write custom code to store passwords, raw tokens, or arbitrary `Authentication` objects into the session. Let the authentication mechanism and `SecurityContextRepository` manage the context according to Spring Security configuration.

## 5. Distinguishing SecurityContextHolder from Persistent Storage

`SecurityContextHolder` is the place to access the context during request processing. It is not a persistent data store. In the traditional Servlet model, the context is typically bound to the thread handling the request and cleared when the request ends.

`SecurityContextRepository` is the component that decides where the context is restored from or saved to. For example:

- `HttpSessionSecurityContextRepository` stores `SecurityContext` in `HttpSession`.
- `RequestAttributeSecurityContextRepository` keeps the context within request scope and can share it across dispatches.
- `NullSecurityContextRepository` does not save the context into the session.
- `DelegatingSecurityContextRepository` combines multiple repositories according to configuration.

In modern Spring Security, the `SecurityContext` saving mechanism can require an explicit save. This gives the application clear control over when the context is persisted. Built-in authentication mechanisms generally perform the appropriate save; if you write a custom authentication filter, you need to check the `requireExplicitSave` configuration and call `SecurityContextRepository.saveContext(...)` when needed.

Example illustrating explicit context saving:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);

SecurityContextHolder.setContext(context);
securityContextRepository.saveContext(context, request, response);
~~~

This is an example for a custom authentication flow. You do not need to add this save operation to every controller; use Spring Security's standard authentication mechanisms whenever possible. After the request completes, `SecurityContextHolder` is cleared according to the filter lifecycle; data meant to survive into the next request must be saved via an appropriate repository.

## 6. Configuring Spring Session and Spring Security to Work Together

For a Spring Boot Servlet application using Redis, dependencies typically include starter web, Spring Security, Spring Session Redis, and starter Redis. For JDBC, use the Spring Session JDBC module along with starter JDBC and the database driver.

Redis configuration example:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: shop:session
  data:
    redis:
      host: localhost
      port: 6379
~~~

JDBC configuration example:

~~~yaml
spring:
  session:
    store-type: jdbc
    timeout: 30m
  datasource:
    url: jdbc:postgresql://localhost:5432/app
    username: session_app
    password: ${SESSION_DB_PASSWORD}
~~~

Redis connection property names may vary across Spring Boot releases. Use the configuration metadata for the project's version. For JDBC, the Spring Session schema must be created and migrated before the application writes sessions.

In both cases, Spring Security still works with `HttpSession` and `SecurityContextRepository`. Spring Session handles storing `HttpSession` in Redis/JDBC. You do not need to write a separate `AuthenticationProvider` just because you changed the session store.

## 7. Filter Order: The Condition for Security to Use the Right Session

`SessionRepositoryFilter` must run before filters that need access to `HttpSession`, including the Spring Security filter chain. As a result, when Spring Security reads or creates `HttpSession`, it works with Spring Session's wrapper.

If a filter running before `SessionRepositoryFilter` creates a session via the underlying container, the application may inadvertently create two session contexts: a container-local session and a session managed by Spring Session. The consequence can be that `SecurityContext` is stored in a non-shared location, or requests routed to another instance fail to restore authentication state.

When using Spring Boot auto-configuration, filter order is usually configured appropriately. If you register filters manually or modify `FilterRegistrationBean`, verify the final order:

1. `SessionRepositoryFilter` applies first.
2. Spring Security `FilterChainProxy` processes afterward.
3. Custom filters reading `HttpSession`/`SecurityContext` are placed in appropriate positions.
4. Do not register `SessionRepositoryFilter` twice.
5. Do not create `HttpSession` in a filter running before Spring Session.

Testing across multiple instances is a good way to detect wrong filter order: log in on instance A and then send an authenticated request to instance B.

## 8. SessionCreationPolicy Decides Whether Spring Security Uses a Session

Spring Security provides `SessionCreationPolicy` to control creating and using `HttpSession` during security processing.

| Policy | Behavior |
|---|---|
| ALWAYS | Always create an HttpSession if needed for security |
| IF_REQUIRED | Create an HttpSession only when required |
| NEVER | Do not actively create an HttpSession, but may use an existing session |
| STATELESS | Do not create and do not use an HttpSession to obtain SecurityContext |

Stateful configuration example:

~~~java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
);
~~~

`IF_REQUIRED` is typically suitable for form login or web applications that need to maintain login across sessions. When authentication succeeds, `SecurityContext` can be stored in the session.

Stateless configuration example:

~~~java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
);
~~~

`STATELESS` is suitable for APIs that authenticate each request with a bearer token or a mechanism not relying on `HttpSession`. Under this policy, Spring Security does not use `HttpSession` to restore `SecurityContext`. Spring Session can still be used for another stateful need of the application, but that session does not automatically become the storage for `Authentication` of a stateless `SecurityFilterChain`.

Distinguish Spring Security's session policy from whether Spring Session is enabled. The two configurations control two different layers.

## 9. Having a Session Does Not Mean Authenticated

An application can create a session for an unauthenticated user. For example:

~~~java
@GetMapping("/cart")
public CartView cart(HttpServletRequest request) {
    HttpSession session = request.getSession();

    Cart cart = (Cart) session.getAttribute("cart");
    return cart == null ? CartView.empty() : CartView.from(cart);
}
~~~

This endpoint can create a session to store an anonymous shopping cart. The existence of a session does not mean `Authentication` is authenticated.

When protecting endpoints, use authorization rules or check `Authentication` in the way Spring Security provides. Do not write logic like "if the SESSION cookie exists, grant access".

Endpoint protection example:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/cart/**", "/public/**").permitAll()
    .requestMatchers("/account/**").authenticated()
    .requestMatchers("/admin/**").hasRole("ADMIN")
);
~~~

Spring Security restores `Authentication` from `SecurityContextRepository` if a valid context exists. Authorization then checks the endpoint's requirements. The session only provides the storage context; access permissions are still decided by the security configuration.

## 10. Having Authentication Does Not Necessarily Require HttpSession

A REST application can use a bearer token on every request. Spring Security verifies the token, creates `Authentication` for the current request, and then processes authorization. If configured as `STATELESS`, `SecurityContext` is not stored in `HttpSession`.

This is typically appropriate when:

- API clients send a bearer token in the `Authorization` header.
- Each request carries its own credentials and is verified independently.
- The backend does not need to keep login state in `HttpSession`.
- Instances do not need to share `SecurityContext` through a session store.

Conversely, traditional form login typically uses a session to maintain login state across requests. Do not enable `STATELESS` for a form login flow and still expect `SecurityContext` to be restored from `HttpSession`.

Also do not confuse a session ID with an access token. A session ID is a lookup key for state data on the server. A JWT or access token has its own format, signature, claims, and verification workflow.

## 11. Session Fixation and Changing the Session ID After Login

If an attacker knows the victim's session ID beforehand and the victim logs in using that ID, the attacker can attempt to continue using the session. This is the session fixation risk.

Spring Security provides session fixation protection. Depending on the Servlet container and configuration, the strategy may change the current session ID or create a new session and migrate valid attributes.

With Spring Session, the ID change operation is reflected in the repository and the resolver sends the new ID back to the client. If using a cookie, the response updates the cookie; if using a header resolver, the response header contains the new ID according to the resolver mechanism.

Several points to verify:

- Which session fixation strategy is being used.
- Whether the ID is changed after successful authentication.
- Whether the client receives and sends back the new ID.
- Whether session attributes that need to be preserved are migrated properly.
- Whether the old ID can no longer be used to restore the session.
- Whether behavior is the same when requests are handled on another instance.

Do not generate session IDs yourself in controllers or JavaScript. Rotation must be performed by Spring Security/Spring Session through supported APIs.

## 12. Logout Must Handle Both Authentication and Session

Logging out is the process of revoking authentication state and the session according to application policy. A Spring Security logout flow can:

- Clear `Authentication` from `SecurityContext`.
- Remove `SecurityContext` from the repository.
- Invalidate `HttpSession`.
- Delete the cookie or instruct the resolver to discard the session ID.
- Invoke logout handlers to perform additional business logic.

Logout configuration example:

~~~java
http.logout(logout -> logout
    .logoutUrl("/logout")
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("SESSION")
);
~~~

The cookie name must match the actual resolver. With Spring Session's default configuration, the cookie is typically `SESSION`; if renamed, update the configuration accordingly. If using a header resolver, deleting cookies does not apply; the client needs to handle the expired header.

Do not merely delete the cookie in the browser while leaving the session in the repository. If the session ID was leaked, the server-side record can still be used until it expires or is revoked. Conversely, if you only invalidate on the server while the client does not receive the response, the client may keep sending the old ID, but the server must reject the deleted session.

If the application needs to log out all devices, logging out the current session is not enough. You need to find and revoke other sessions belonging to the principal according to repository/index support, while also handling cases where a new session is created while revocation is running.

## 13. CSRF in Session-Authenticated Applications

When browsers automatically send session cookies, requests can carry credentials without the user explicitly attaching them to each action. A malicious page can attempt to cause the browser to send requests on the user's behalf. This is the basis of Cross-Site Request Forgery (CSRF).

Spring Security enables CSRF protection for appropriate configurations and can store the CSRF token in `HttpSession`. Spring Session stores that session in Redis/JDBC, but does not replace the mechanism for generating, verifying, or distributing CSRF tokens.

Principles:

- Do not disable CSRF just because sessions are stored in Redis or JDBC.
- For forms, include the CSRF token in requests according to Spring Security's mechanism.
- For SPAs, configure an appropriate way to obtain and send the token.
- `SameSite` cookies are an additional defense layer, not a replacement for full CSRF protection.
- Clearly distinguish which endpoints use cookies/sessions and which endpoints use stateless bearer tokens.

If the application uses a header resolver, custom headers can change the ability to send credentials from cross-site forms, but do not automatically eliminate CSRF. XSS and overly permissive CORS configurations can still allow credentials to be abused.

## 14. Managing Multiple Sessions and Account State

A principal may log in across multiple devices. Each device typically has its own session ID, even though the `Authentication` inside those sessions represents the same principal.

Spring Security can configure a limit on concurrent sessions. Spring Session provides session registry integration for certain repositories and use cases; for example, `SpringSessionBackedSessionRegistry` uses the repository's session lookup capability. Specific capabilities and configuration depend on the repository, index support, and version.

Conceptual session limit configuration example:

~~~java
http.sessionManagement(session -> session
    .maximumSessions(2)
);
~~~

For the configuration to work properly, you need to register an appropriate `SessionRegistry` and verify that the repository supports querying sessions by principal. Do not assume every `SessionRepository` supports concurrent session management operations identically.

You also need a policy for when an account is locked, a password is changed, or permissions are revoked. `Authentication` stored in the session is a snapshot at authentication time; if permissions or account state change, the application needs a mechanism to refresh or revoke sessions to avoid continuing to use stale information for too long.

## 15. What Data Should Be Stored in a Session?

A session is a short-lived state area. Only store data necessary to continue interactions across requests.

| Data | Typically Appropriate Storage |
|---|---|
| SecurityContext in stateful authentication | Spring Security SecurityContextRepository, typically using HttpSession |
| Temporary guest shopping cart | HttpSession or cart service depending on requirements |
| Locale, theme, wizard state | Session if data is small and short-lived |
| User profile, source roles, account status | Database/domain service; do not treat session as the source of truth |
| Orders, payments, inventory | Business database with appropriate transactions |
| Passwords, private keys, long-lived refresh tokens | Do not store arbitrarily in session; use dedicated security mechanisms |

Do not store large entities, connections, servlet request/response objects, service beans, or framework-dependent object graphs in the session. Session data must be serializable if the repository stores outside the JVM; across multiple instances, application versions must also understand the same format.

In particular, do not use session attributes as the sole source of truth for long-lived business permissions. Authorization must rely on authoritative policies and data, or have an appropriate refresh/revocation mechanism.

## 16. Multi-Instance Operation: Spring Session Shares State, Spring Security Enforces Policy

In a multi-instance system, a load balancer may send the first request to instance A and the next request to instance B. Spring Session enables B to restore `HttpSession` from Redis/JDBC. Spring Security then reads `SecurityContext` from the session and enforces authorization rules.

Flow:

    Client
      |
      | SESSION cookie
      v
    Load balancer
      |
      +------> Instance A
      |           |
      |           | Spring Session filter
      |           v
      |        Redis/JDBC
      |           |
      |           v
      |        HttpSession + SecurityContext
      |
      +------> Instance B
                  |
                  | Spring Session filter
                  v
               Redis/JDBC
                  |
                  v
           Restores the same session
                  |
                  v
           Spring Security authorization

For stable operation:

- All instances share the same session repository and namespace.
- Same cookie/resolver configuration, timeout, and compatible serializer.
- Spring Session filter runs before the Spring Security filter chain.
- Instances use consistent `SecurityContextRepository` configuration.
- Classes serialized in the session are compatible across versions.
- Logout and ID rotation are tested across multiple instances.
- Do not rely on sticky sessions to replace a shared session store.

Spring Session helps share session state, but does not automatically synchronize all security data outside the session. For example, permission changes in the database or token revocation in another service require separate mechanisms.

## 17. Diagnosing Common Integration Errors

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Session exists but endpoint still returns 401 | No valid SecurityContext or context was not saved | Check Authentication flow and SecurityContextRepository |
| Cookie is present but user is treated as anonymous | Session not logged in, ID expired, or context not restored | Check repository, cookie, and SecurityContext |
| Login succeeds but next request loses authentication | Context was not saved, session ID not returned, or wrong filter order | Check explicit save, response cookie, and filter order |
| Request routed to instance B loses login | Instances do not use the same repository/namespace or serializer is incompatible | Check node configuration and session store |
| After logout, old ID still works | Only cookie was deleted, session was not invalidated on server | Check logout handlers and repository |
| Password changed but old session still has permissions | Authentication snapshot still exists in session | Revoke sessions or refresh authentication per policy |
| Session created for public endpoint | Endpoint calls getSession() or security config creates session | Check SessionCreationPolicy and session-accessing code |
| Bearer token API accidentally creates HttpSession | Stateful configuration or business code creates session | Check STATELESS and filters/controllers |
| CSRF fails after switching to Redis | Token repository or frontend flow not configured properly | Check CSRF token lifecycle, cookie, and request header |

When investigating, divide the problem into four layers: is the client sending the session ID; is Spring Session restoring `HttpSession`; is Spring Security restoring `Authentication`; and is authorization allowing the endpoint. Do not conclude Redis/JDBC is broken just because a request receives 401.

## 18. Integration Testing Across the Authentication Lifecycle

A test that only checks that the login endpoint returns 200 is not enough. You need to verify that the session and `Authentication` are properly maintained across requests.

Cases to test:

1. Unauthenticated request accesses a public endpoint successfully.
2. Unauthenticated request accesses a protected endpoint and is rejected or redirected as configured.
3. Public endpoint creates an anonymous session; confirm that session is not treated as authenticated.
4. Successful login; confirm the response sends the session ID.
5. Send a subsequent request with the cookie/header and confirm the principal is restored.
6. Confirm an endpoint requiring a role is only accessible when authorities match.
7. Verify the session ID changes after authentication per the session fixation strategy.
8. Logout; confirm the session is invalidated and the old ID cannot restore `Authentication`.
9. Password change/account lock; confirm the session revocation policy works.
10. Send a request to another instance and confirm `SecurityContext` is restored.
11. Run two concurrent requests on the same session and check that `SecurityContext`/session updates are not unexpectedly overwritten.
12. With `STATELESS`, confirm `SecurityContext` is not saved to or read from `HttpSession`.
13. Test CSRF tokens with state-changing requests.
14. Check that logs do not contain session IDs, cookies, or sensitive credentials.

Use `MockMvc` for Servlet security chain tests; with Redis/JDBC, include integration tests using a real repository or compatible test environment. To verify multiple instances, run two instances or a test environment capable of routing requests through both nodes.

## 19. Design and Configuration Process

When integrating Spring Session with Spring Security, follow this order:

1. Identify whether the application is Servlet or WebFlux.
2. Choose an appropriate Spring Session repository, such as Redis or JDBC.
3. Determine whether the application needs stateful session authentication or stateless bearer authentication.
4. For stateful, configure `SecurityContextRepository` using `HttpSession` according to the desired policy.
5. Choose an appropriate `SessionCreationPolicy`; do not use `STATELESS` if you want to restore `Authentication` from `HttpSession`.
6. Verify `SessionRepositoryFilter` runs before Spring Security.
7. Configure cookies, timeout, CSRF, and session fixation protection.
8. Decide whether logout applies only to the current session or all sessions of the account.
9. Test login, authenticated requests, roles, logout, expiration, and multiple instances.
10. Monitor session counts, `SecurityContext` restoration errors, repository errors, and revocation activity.

If the application has multiple client types, you can split security filter chains by endpoint or authentication type. For example, web pages use session/cookie while machine-to-machine APIs use stateless bearer tokens. Make the path of each request clear so you do not accidentally apply the wrong session policy.

## Conclusion

Spring Session and Spring Security have two distinct responsibilities that collaborate in a stateful authentication model. Spring Session manages `HttpSession` and stores state in Redis/JDBC; Spring Security authenticates the principal, saves/restores `Authentication` via `SecurityContextRepository`, and checks access permissions. A session can exist when unauthenticated, and stateless authentication can work without `HttpSession`. When implementing, choose a clear `SessionCreationPolicy`, ensure filter order, use an appropriate `SecurityContextRepository`, protect against session fixation/CSRF, invalidate sessions on logout, and test flows across multiple instances.
