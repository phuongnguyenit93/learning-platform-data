# Spring Session, Spring Security, and JWT Have Different Responsibilities

When building a web application running across multiple instances, three concepts—Spring Session, Spring Security, and JSON Web Token (JWT)—often appear together. They can work together in one system, but they solve three different problems:

- **Spring Session manages the lifecycle and storage of HTTP sessions.** It lets the application continue using the `HttpSession` API while session data is stored in a shared store such as Redis or JDBC.
- **Spring Security manages application security.** It authenticates users, enforces access control, maintains `SecurityContext`, and applies safeguards around login, sessions, and logout.
- **JWT is a token format.** A token carries claims about the subject and permissions, signed so the recipient can verify integrity and issuer. JWT is commonly used as a bearer credential for APIs.

Therefore, Spring Session does not replace Spring Security; nor is JWT an alternative version of Spring Session. To pick the right solution, first determine whether the application needs to store session state, enforce security policies, or pass verifiable credentials across systems.

## 1. Three Components Solving Three Problems

| Component | Question It Answers | Key Data or Mechanism | What It Does Not Handle on Its Own |
|---|---|---|---|
| Spring Session | Where are HTTP sessions stored, how long do they live, and how are they shared across instances? | `HttpSession`, `SessionRepository`, Redis/JDBC, session ID, session timeout, and session events | Login, authorization, or JWT signature verification |
| Spring Security | Who is sending the request and what are they allowed to do? | Security filter chain, `Authentication`, `SecurityContext`, authorization rules, and session management | Providing an independent distributed session store |
| JWT | How can verifiable authentication details be carried across each request or between services? | Header and payload containing claims, signature, expiration, and token verification rules | Server-side session storage, automatic token revocation, or enforcing permissions inside the app |

You can picture the relationship like this: Spring Security determines identity and permissions; if the application uses stateful login, Spring Security can store the security context in `HttpSession`; Spring Session determines how that `HttpSession` is stored and shared. If the application uses JWT in a stateless style, Spring Security verifies the token on each request and typically does not need to store `SecurityContext` in an HTTP session.

## 2. Spring Session: Managing HTTP Sessions

### 2.1. Session ID and Session Data

In the traditional session model, the server creates a session when a user visits or logs in. The browser holds a cookie containing the session ID. On subsequent requests, the browser sends back the cookie so the server can look up the matching session data.

The Session ID is a reference key to server-side stored data. The cookie does not usually contain all session data. The exact cookie name depends on configuration; Spring Session typically uses the `SESSION` cookie, and both the name and cookie attributes can be configured.

Spring Session integrates into Servlet via `SessionRepositoryFilter`. This filter wraps the `HttpSession` mechanism so application code and libraries continue working with the familiar Servlet API, while read, create, update, and delete operations are delegated to `SessionRepository`.

An application using Spring Session with Redis can run multiple instances as follows:

```mermaid
flowchart LR
    B[Browser] -->|Cookie with session ID| A[Instance A]
    B -->|Cookie with session ID| C[Instance B]
    A -->|Read or update session| R[(Shared Redis)]
    C -->|Read or update session| R
```

If the first request is handled on instance A and the next request is routed to instance B, both instances can still read the same session from Redis. Consequently, the application no longer depends on session data residing solely in one server's memory. This deployment pattern typically reduces the need for sticky sessions at the load balancer tier.

### 2.2. Storage Backends and Session Lifetime

Spring Session provides repository implementations for different data stores. Two common options are:

- **Redis:** suitable when fast access and cross-instance session sharing are needed. Requires configuring connectivity, namespace or key prefix, Redis access security, and store availability policies.
- **JDBC:** stores session details in a relational database. This approach can fit when the system already operates a stable database and wants to manage session data on that same infrastructure. Requires preparing the schema, indexes, and expired session cleanup policies.

Session lifetime is a critical part of configuration. For a session with a 30-minute inactivity timeout, each valid access can refresh the expiration timestamp depending on the repository and configuration. Distinguish between:

- **Session inactivity timeout:** how long the server allows a session to go unused before expiring.
- **Cookie lifetime:** how long the browser keeps the cookie. The cookie may be a browser session cookie or have a configured `Max-Age`/`Expires`.
- **Store TTL:** how long the session record remains in Redis or is retained by the JDBC cleanup mechanism.

These three milestones must be designed consistently. A cookie surviving after session data has expired will not revive the session; conversely, deleting a browser cookie does not necessarily delete the server-side session record.

Example session timeout configuration in Spring Boot:

```yaml
spring:
  session:
    timeout: 30m
```

When adding the Spring Session starter for Redis or JDBC, Spring Boot can auto-configure the repository and filter based on the version and application configuration. Redis connection property names, JDBC schema initialization options, and how repositories are enabled depend on the Spring Boot/Spring Session version in use; consult the documentation for your exact version before deploying configurations to real environments.

### 2.3. Cookies and Protecting the Session ID

A cookie containing a session ID is sensitive information: someone obtaining the ID could attempt to use another person's session. For browser applications, consider the following attributes:

| Attribute | Purpose |
|---|---|
| `HttpOnly` | Prevents browser-side JavaScript from reading the cookie via standard APIs, reducing the risk of cookie theft via certain XSS attacks. |
| `Secure` | Sends the cookie only over HTTPS connections. |
| `SameSite` | Controls sending cookies in cross-site requests, helping reduce CSRF risk. Choose `Lax`, `Strict`, or `None` based on actual login and integration flows. |
| `Path` and `Domain` | Restricts the URL path or domain scope receiving the cookie. |
| `Max-Age` or `Expires` | Controls how long the cookie is retained by the browser. |

Do not write session IDs into logs, URLs, or error messages. After successful authentication, the application must also prevent session fixation by rotating the session ID or creating a new session via Spring Security's supported mechanisms. Avoid storing excessive data or unnecessary objects in the session; session data may be serialized and transferred over the network across instances.

### 2.4. Session Events and Lifecycle

Spring Session can publish events related to session creation, deletion, and expiration, such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. Applications can use listeners to update metrics, log activity, or perform related cleanup tasks.

Receiving events depends on the repository and store configuration. Particularly with Redis, expiration detection relates to Redis expiration notification configuration and how Spring Session tracks sessions. Therefore, do not treat a listener as the sole guarantee for a critical business task; verify actual repository behavior, redelivery capabilities, and handling when the application temporarily stops.

Spring Session manages the lifecycle of session data. It does not decide on its own which features a user is authorized to access. That decision belongs to Spring Security and the business layer.

## 3. Spring Security: Authentication, Authorization, and Session Integration

### 3.1. Authentication and Authorization

Spring Security places filters in the Servlet request processing chain. Depending on configuration, filters can read credentials, verify them, create an `Authentication`, place it into `SecurityContext`, and then check access permissions.

Two responsibilities to distinguish:

- **Authentication:** determining who is sending the request and whether the credentials are valid.
- **Authorization:** determining whether the authenticated subject is permitted to perform a specific action or access a specific resource.

For example, successful authentication indicates the request belongs to user `alice`; the subsequent authorization step decides whether `alice` has the `REPORT_READ` permission to read the report. Holding a valid session does not mean a user is allowed to perform every action.

### 3.2. How Does Spring Security Store Authentication State?

For stateful web applications, Spring Security typically uses a `SecurityContextRepository` to save and load `SecurityContext`. One option is `HttpSessionSecurityContextRepository`, which allows storing the security context in `HttpSession`. When the application uses Spring Session, `HttpSession` is provided by Spring Session so the security context can be shared via Redis or JDBC alongside session data.

Typical processing flow:

1. The user logs in through the mechanism configured by the application.
2. Spring Security verifies credentials and builds an `Authentication`.
3. `SecurityContext` is saved according to the application's security policy; in stateful configurations, the context can be stored in `HttpSession`.
4. Subsequent requests send the session ID cookie. Spring Session locates the session data; Spring Security loads the corresponding security context.
5. Spring Security checks permissions before allowing the request to proceed.

This is the key integration point: Spring Session provides the shared session, while Spring Security decides how to use that session for security state. Simply installing Spring Session does not create login or authorization mechanisms on its own.

### 3.3. Session Creation Policies

Spring Security allows declaring `SessionCreationPolicy` to describe how the security chain uses HTTP sessions:

| Policy | Meaning |
|---|---|
| `ALWAYS` | Always creates an HTTP session. |
| `IF_REQUIRED` | Creates a session when needed. This is the common choice for stateful web applications. |
| `NEVER` | Does not proactively create a session, but can use an already existing session. |
| `STATELESS` | Spring Security does not create an `HttpSession` and does not use `HttpSession` to obtain `SecurityContext`. |

Example configuration for an application with form login using sessions when needed:

```java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED));

    return http.build();
}
```

In this application, Spring Session can be used to store sessions in Redis or JDBC. The configuration above only illustrates the session policy; a real application also needs user configuration, authentication mechanisms, CSRF, cookies, HTTPS, and appropriate authorization rules.

`STATELESS` describes only how Spring Security handles sessions for security. Another part of the application can still call the Servlet API to create an `HttpSession`. If the goal is a truly stateless API, inspect the entire application to ensure no component inadvertently relies on sessions.

### 3.4. Logout and Concurrent Session Management

With session-based authentication, logout typically needs to clear `SecurityContext`, invalidate `HttpSession`, and instruct the browser to delete the session cookie. When using Spring Session, session invalidation propagates to the repository so other instances can no longer continue using the deleted session.

Spring Security also supports policies limiting a user's concurrent sessions. In a multi-instance deployment, a registry residing solely in each server's memory may fail to reflect all sessions across the cluster. When using Spring Session, you can integrate `SpringSessionBackedSessionRegistry` so session tracking relies on the shared repository. Test behavior during concurrent logins, logouts, and expirations across multiple instances.

## 4. JWT: Token Carrying Authentication Claims

### 4.1. Structure and How It Works

JWT is a compact token format, typically having three parts separated by dots:

```text
header.payload.signature
```

- **Header** describes the token type and signing algorithm.
- **Payload** contains claims, such as `iss` (issuer), `sub` (subject), `aud` (audience), `iat` (issued at), `exp` (expiration time), `nbf` (not valid before), and `scope` or permission claims depending on the system.
- **Signature** enables the recipient to verify whether the token was tampered with and whether it was signed by a trusted key.

The header and payload are normally only Base64URL-encoded for representation. Anyone holding the token can decode and read the payload; a signature does not make the payload secret. Never put passwords, secret keys, or sensitive data into claims unless the token is encrypted using an appropriate mechanism.

A JWT with a valid signature still must be validated thoroughly. The recipient needs to verify allowed algorithms, signature, issuer, audience, `exp` expiration, `nbf` condition, and system claim rules. Never trust claims merely because the payload can be decoded.

### 4.2. Stateless API Model

In the common model, clients send an access token in a header:

```http
Authorization: Bearer <access-token>
```

The API verifies the token on every request. If the token is valid, Spring Security constructs an `Authentication` for the current request and applies authorization rules. Instances can verify tokens independently if they share trust in the issuer's keys or JWK endpoint. There is no need to look up a shared HTTP session solely to identify the requester.

Example Spring Security configuration for an API using JWT:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .oauth2ResourceServer(resourceServer -> resourceServer
            .jwt(Customizer.withDefaults()));

    return http.build();
}
```

Example issuer URI configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com
```

This is an illustrative configuration for a resource server that fetches metadata and verification keys from an issuer. A system can also configure a JWK Set URI or custom JWT decoder as needed. When using Spring Security OAuth2 Resource Server, let the framework perform decoding and verification against trusted configuration rather than writing a simplistic token parser yourself.

### 4.3. Token Revocation and Logout

JWT access tokens are typically designed so APIs can verify them without looking up server-side session state. In trade-off, an issued and unexpired JWT usually remains usable until it expires, even if the user clicked logout in a UI.

Removing the token from client memory only stops that client from sending it. It does not invalidate a stolen copy of the token. If early revocation is needed, the system must add mechanisms such as a `jti`-based denylist, token versioning or server-side revocation state, or use short-lived access tokens paired with revocable, rotating refresh tokens. Such state-lookup mechanisms introduce additional storage and operational overhead.

Therefore, distinguish logging out of a UI from revoking a bearer token system-wide. If a JWT is placed in a cookie sent automatically with browser requests, the application still must evaluate CSRF risks and configure cookie attributes appropriately. Using JWT does not automatically eliminate CSRF across all deployment styles.

## 5. Common Combination Patterns

| Scenario | Spring Session | Spring Security | JWT |
|---|---|---|---|
| Web app with form login, running one instance | Optional; container default session can also work | Authenticates, authorizes, and stores context in session | Usually not needed |
| Stateful web app running multiple instances | Uses Redis/JDBC to share `HttpSession` | Manages login, permissions, fixation, logout, and concurrent sessions | Not required |
| Stateless REST API | Usually not used for auth state | Verifies tokens and enforces permissions; `STATELESS` policy | Uses access tokens to carry credentials |
| BFF serving browser and multiple internal APIs | Can keep browser session at BFF | Protects BFF and APIs under respective policies | Can use tokens between BFF and services or service-to-service |

### Pattern A: Stateful Web Application Across Multiple Instances

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant App as App Instance
    participant Redis as Redis
    participant Security as Spring Security
    Browser->>App: Login
    App->>Security: Verify login credentials
    Security-->>App: Authentication and SecurityContext
    App->>Redis: Save session with security context
    App-->>Browser: Cookie with session ID
    Browser->>App: Subsequent request with cookie
    App->>Redis: Load session
    App->>Security: Load SecurityContext and check permissions
    App-->>Browser: Authorized response
```

In this pattern, Spring Security handles identity and permissions; Spring Session stores sessions in Redis so instances share them. The cookie carries only the session ID. There is no need to add JWT solely to handle load balancing across instances.

### Pattern B: Stateless API Using JWT

```mermaid
sequenceDiagram
    participant Client as Client
    participant API as API Instance
    participant IdP as Identity Provider/JWK
    Client->>API: Request with Bearer JWT
    API->>IdP: Fetch public keys when needed
    API->>API: Verify signature and claims
    API->>API: Build Authentication for request
    API-->>Client: Result per granted permissions
```

In this pattern, JWT carries credentials; Spring Security verifies them and enforces policies. If there is no other need for sessions, Spring Session does not need to participate in the API authentication flow.

## 6. Choosing a Solution Based on Requirements

Start from how clients interact with the application:

1. **Traditional web app where the browser holds cookies and the server needs to remember login state:** use Spring Security with sessions. If sessions need to be shared across multiple instances, add Spring Session and a shared repository.
2. **API receiving bearer tokens from mobile apps, SPAs, or other services:** consider OAuth 2.0/OIDC and JWT access tokens. Use Spring Security Resource Server to verify tokens; set `STATELESS` policy if the API does not need HTTP sessions for security.
3. **A system with both a web UI and APIs:** sessions can be used for browser flows and JWTs for service communication. Each flow must have clear authentication boundaries, credential storage, and CSRF policies.
4. **The primary need is simply running multiple instances:** do not pick JWT just because there are multiple servers. Spring Session with Redis/JDBC directly solves sharing HTTP sessions. JWT fits when tokens need independent verification across multiple APIs or services.

Helpful questions to validate the decision:

- Does the server need to proactively invalidate a session immediately? Server-side sessions are usually more convenient; JWTs need extra revocation mechanisms if waiting for expiration is unacceptable.
- Does the browser automatically send credentials via cookies? If yes, design CSRF protection and cookie attributes.
- Do instances need to share shopping carts, workflow state, or user data outside `SecurityContext`? That may justify using Spring Session even when another API uses JWT.
- Does the system need to limit concurrent login sessions or force remote logout? Determine where session state lives and whether the session registry works cluster-wide.
- Can token-receiving services reliably verify issuer, audience, signature, and expiration? If not, key issuance and management design must be completed before adopting JWT.

## 7. Testing and Operating in a Multi-Instance Environment

A configuration that works on one machine does not prove sessions work correctly in a cluster. Test at least the following scenarios:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Log in on instance A, send request to instance B | Pin or observe which instance handles each request; reuse the same cookie | B reads the valid session and `SecurityContext` from the shared store |
| Session expires due to inactivity | Wait past timeout or shorten timeout in test environment | Subsequent request is no longer treated as logged in |
| Log out on instance A, continue calling instance B | Log out, then resend the old cookie | Invalidated session is rejected |
| Two logins with the same account | Log in from two browsers or two clients | Concurrent session policy is enforced consistently |
| Session store temporarily unavailable | Disrupt Redis/JDBC in test environment | App handles error clearly; does not fall back to trusting an unverified session |
| Expired JWT or wrong audience | Send a token with invalid claims | API rejects request; does not create a valid `Authentication` |
| Tampered JWT payload or signature | Alter a claim without re-signing | API rejects the token |

In operations, monitor active session counts, created/deleted/expired session counts, repository connection errors, read/write latency, and data store capacity. For Redis, monitor memory, eviction, replication, persistence, and network connections; for JDBC, monitor query load, indexes, locks, and expired record cleanup jobs.

Instances must align on cookie configuration, repository namespace, serializer, and session timeouts. If multiple applications share Redis, assign separate namespaces to avoid key collisions. When changing the structure of data stored in sessions, account for compatibility between application versions running concurrently during rolling deployments.

For JWT, track verification failures by cause such as invalid signature, wrong issuer/audience, or expired token; manage signing and public key lifecycles; support key rotation; and synchronize server clocks for reliable time-claim checks. Never log full tokens to logs or error-tracking systems.

## 8. Pitfalls to Avoid

- **"Using Spring Session gives you secure login."** False. Spring Session stores and manages sessions; Spring Security or another security mechanism performs authentication and authorization.
- **"Spring Security always requires Spring Session."** False. Spring Security can use the Servlet container's default HTTP session, or stateless bearer token authentication. Spring Session is useful when a centrally managed, shareable session repository is needed.
- **"JWT is a serverless session."** Inaccurate. JWT is a claim-bearing token. Applications may still store revocation state, refresh tokens, or business data server-side; an unexpired token does not become invalid simply because a user deletes it in the browser.
- **"Switching to JWT removes the need for CSRF protection."** Only true in token-transmission patterns where the browser does not automatically attach credentials. If a JWT lives in a cookie, evaluate CSRF just like other cookie-based mechanisms.
- **"Storing sessions in Redis shares everything in the app."** Only data persisted in the session repository is shared via that mechanism. Local memory, private caches, or static variables remain bound to each instance.
- **"Deleting the cookie means the session is revoked."** Deleting a cookie on the client does not guarantee the server-side record is deleted. For cluster-wide logout to take effect, invalidate the session in the repository and handle client-side cookies.

## Conclusion

Spring Session handles storing and sharing HTTP sessions; Spring Security handles authentication, authorization, and security policies; JWT provides a token format to carry credentials verifiable via signatures and claims. An application can pair Spring Session with Spring Security for stateful logins, pair Spring Security with JWT for stateless APIs, or combine both patterns across different flows. The right decision depends on how clients transmit credentials, revocation needs, what data must be shared, and the system's operational requirements.
