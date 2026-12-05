# Concurrent session limits per account protection requirements

> **Chapter:** Sessions and cookies  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses in Spring Security (CSRF, CORS, headers, CSP, HSTS, HTTP firewall, session/cookie) across both Servlet and Reactive.  
> **Focus:** limiting the number of **authenticated login sessions** for an account, defining policies when logins exceed the limit, tracking the session registry, handling logout/timeout, operating across multiple nodes, and testing account takeover scenarios.  
> **Audience:** Spring Security applications using session cookies (`HttpSession` or `WebSession`); not applicable by default to all types of bearer JWTs.

An account may sign in on a phone, a laptop, and a public browser. If the policy requires **at most two active sessions**, what happens when a third device signs in? Keep the first session and block the new device, or let the new device in and revoke the least recently used session? When a user closes a tab without logging out, is the account locked out of signing in forever? When two login requests run concurrently across two backend instances, is the limit still enforced accurately?

This lesson builds the solution in the order **account protection requirements -> session model -> Spring Security mechanism -> registry/store choice -> tests -> operations and recovery**. Merely setting `maximumSessions(1)` is not enough if principal identity is unstable, session lifecycle events are missed, or the application runs across multiple nodes with isolated registries.

## 1. How is a "concurrent session" actually counted?

An **authenticated login session** is typically a session ID currently bound to a `principal` in the registry that can restore `Authentication` on a request. A limit of `N` in Spring Security does not automatically mean a limit on:

| Subject | Is it a concurrent session? | Why is it easy to confuse? |
| --- | --- | --- |
| Two windows in the same browser profile sharing a session cookie | **Usually one session** | Multiple tabs/windows do not automatically create multiple session IDs. |
| Incognito/private profile with a separate cookie jar | **Usually a different session** | Does not share session cookies with the regular profile. |
| Two separate browsers/devices | **Usually two sessions** | Each browser holds its own cookies. |
| Two HTTP requests running in parallel within the same session | **Not two sessions** | These are *concurrent requests*, not *concurrent logins*. |
| A pre-login session whose ID changes due to fixation protection | **Should not be counted as two authenticated sessions** | The registry must manage the ID after rotation. |
| OAuth2 login on the same app after signing in at the IdP | **Two separate session systems** | The RP registry does not automatically know about or revoke the SSO session at the IdP. |
| Mobile app bearer access token without a server session | **Not automatically counted** | Requires a separate token issuance/revocation system. |
| An `HttpSession` created to hold CSRF before login | **Not automatically an authenticated session** | The concurrent-login registry by principal typically registers after successful auth. |

**Key point:** Count **authenticated sessions by a trustworthy user identifier**, not tabs, IPs, User-Agents, or request counts. One user may use multiple devices behind the same NAT/IP; an attacker can rotate User-Agents, proxies, and IPs. Such signals only help **assess risk** and should not serve as the sole key in the session registry.

### 1.1. Browser cookie != registry record

A browser may hold cookie `SESSION=A`, while session A's record in the store has already expired by TTL. Conversely, an in-memory registry on node A may still remember A after the browser cleared its cookie without sending a logout event. **Both actual session state in the store and the registry must be synchronized/cleaned up properly**.

```mermaid
flowchart LR
    B["Browser 1: SESSION=A"] --> S["Spring Security"]
    C["Browser 2: SESSION=B"] --> S
    S --> R["SessionRegistry / ReactiveSessionRegistry"]
    S --> Store["HttpSession / WebSession store"]
    R --> P["Principal: user-42 -> A, B"]
    Store --> A["Do A/B exist, not timed out, valid SecurityContext?"]
    P --> D["Policy maximumSessions = 2"]
    A --> D
```

The registry tells *who has how many tracked sessions*; the store and security filters verify the actual privilege of each request. Do not infer from a registry table alone that every session is still authenticated, nor rely on `Set-Cookie` as the sole data source for policy decisions.

## 2. Threat model: what problem does session limiting solve?

**Account protection goals may include:**

1. **Reducing the number of active privileged sessions after password sharing or compromise:** if the victim can revoke unfamiliar sessions, impact is contained.
2. **Detecting unusual logins:** emitting a "new session caused another session to expire" event and sending non-sensitive security notifications.
3. **Enforcing business requirements:** for example, a student account limited to at most two devices; a financial operations account limited to one session.
4. **Supporting device management:** letting users view and sign out of sessions they are no longer using.
5. **Lifecycle control after password changes, account lockouts, or intrusion detection:** revoking registered sessions.

**However, session limits do not replace:**

- MFA/WebAuthn, adaptive login authentication, password management, and rate limiting.
- CSRF protection for requests where the browser automatically sends session cookies.
- `Secure`/`HttpOnly`/`SameSite`, HTTPS/HSTS, CSP/XSS defense, and HTTP firewall.
- Session fixation protection (rotating the ID at login).
- TTL/idle timeout, absolute max lifetime, and server-side invalidation.
- Revoking **JWT/access tokens/refresh tokens** if the application also uses tokens independent of sessions.
- Revoking sessions at the **Identity Provider** (OIDC/SAML SSO) or other applications.

**Choosing `maximumSessions(1)` does not automatically block hijacking:** if an attacker **steals cookie ID A itself** and replays it, both victim and attacker may be using **one** session A, and the registry still counts only one session. Separate ID protection, anomaly detection, and revocation/multi-factor mechanisms are required.

### 2.1. Overly strict limits can increase UX and support risk

With a "reject new login" policy, a user who forgets to log out on an old machine may be unable to access their account even with a valid password/MFA. If the application lacks a **safe self-recovery mechanism**, they may stay locked out until the old session times out or contact support. Conversely, "new login replaces old session" can be abused by an attacker to repeatedly kick out the legitimate user.

Therefore, **choosing the session-overflow strategy must be based on protection goals**, not simply picked because an API is available.

## 3. Two strategies: replace the old session or block the new login?

| When the limit is exceeded | **Allow new login, expire old session** | **Keep old session, block new login** |
| --- | --- | --- |
| Spring Security Servlet | `maximumSessions(N)`; does not prevent new logins by default. | `maximumSessions(N).maxSessionsPreventsLogin(true)`. |
| Spring Security Reactive (6.3+) | `maximumSessions(SessionLimit.of(N))`; invalidates least recently used session by default. | `maximumSessionsExceededHandler(new PreventLoginMaximumSessionsExceededHandler())`. |
| Session A on old device | Marked expired/invalidated per the stack mechanism; subsequent requests are not authenticated. | Remains valid unless timed out or revoked for another reason. |
| Session B on new login | Authenticated and saved in registry upon success. | Auth attempt is rejected per the handler; no new authenticated session is granted. |
| Advantages | Users switch devices easily; reduces lockouts from forgetting to log out. | Protects active sessions; fits strict policies or registered devices. |
| Risks/UX | An actor knowing credentials can "kick" the user; requires alerts and MFA. | Can cause login denial-of-service; requires a recovery/revoke workflow. |
| Suitable for | Consumer apps, frequent device switching, transparent support. | Sensitive administration, fixed operational devices, strong control requirements. |

### 3.1. Single-session limit example

```mermaid
sequenceDiagram
    participant A as Browser A
    participant B as Browser B
    participant S as Spring Security
    participant R as Session registry
    A->>S: POST /login + valid CSRF
    S->>R: Register A for user-42
    S-->>A: Login succeeded; cookie A
    B->>S: POST /login + valid CSRF
    S->>R: User-42 currently has A; limit=1
    alt Evict old / allow new
        S->>R: Expire/Invalidate A, register B
        S-->>B: Login succeeded; cookie B
        A->>S: GET /account with A
        S-->>A: Session expired / redirect / unauthorized
    else Prevent new login
        S-->>B: Login failed due to maximum sessions
        A->>S: GET /account with A
        S-->>A: Still authenticated
    end
```

The exact HTTP status **is not always 401/403/429**: form login typically redirects to a login error page, Servlet expired sessions may redirect to `expiredUrl`, and JSON APIs may use a custom strategy. Do not automatically map "limit exceeded" to `429 Too Many Requests` as a rule of Spring Security: this is an **auth/session policy**, not necessarily rate limiting.

### 3.2. Which session gets replaced?

When allowing a new login, Spring Security typically selects the **least recently used** (LRU) session based on last-request information. It is not always the earliest-created session, nor necessarily the "offline device". Timestamps can be affected by polling/background requests; test against real usage flows.

If policy requires **approved devices**, **trusted sessions**, or **priority roles**, design custom rules with full auditing rather than treating LRU as a security classification.

## 4. Turning business requirements into a testable policy

Before writing code, specify concretely:

| Segment | Example limit | Strategy | Support requirements |
| --- | --- | --- | --- |
| Individual users | 2–3 (illustrative, not a standard recommendation) | Replace least recently used or allow active management. | "Signed-in devices" page, session-replaced notification. |
| Internal support accounts | 1–2 (example) | Block new session or step-up authentication. | Recovery mechanism without waiting on helpdesk when a device is lost. |
| Sensitive administration | 1 (example) | Block new login + MFA; revoke when needed. | Audit, privileged support roles, emergency access policy. |
| Service account / machine-to-machine API | **Do not mechanically attach browser session counts** | Separate token/service credentials policy. | Rotation, mTLS, token revocation, and secrets management. |

Illustrative numbers must be determined by the organization based on **risk, usability, regulations, and operational capacity**. Define a *principal key* that is stable (unique `userId`/subject), not based on a display name that can collide or change.

### 4.1. Questions that must have answers

- Count by **account ID**, identity provider subject, or username? If tenant A and tenant B share a username, are they counted together?
- Does the limit apply to **form login**, OAuth2 login, remember-me, HTTP Basic, custom authentication, mobile clients, or only certain flows?
- Is one browser with **two tabs** just one session, or does the product demand **per device**? If device enrollment is needed, a session registry is insufficient.
- **When** does an old session expire, what notification does the user see, and can they save unsent data?
- What are the idle timeout, absolute lifetime, logout events, and browser-crash handling?
- Can the user revoke **all sessions except the current one**? Who is allowed to call it?
- Does the app have multiple replicas/regions? Do the registry/store have a **consistent view**?
- If the registry/store is unavailable, is **fail-open or fail-closed** accepted?
- Do APIs using bearer tokens/JWTs have a matching revocation mechanism?

Failing to answer these questions upfront leads to discovering in production that "opening two tabs counts as two sessions" or "shared Redis still allows four sessions across two nodes."

## 5. General processing flow in Spring Security

In **Servlet**, configured authentication mechanisms invoke `SessionAuthenticationStrategy` upon successful authentication. Concurrent control uses `SessionRegistry` and `ConcurrentSessionControlAuthenticationStrategy`; session registration coordinates with the session fixation strategy and `RegisterSessionAuthenticationStrategy`. `ConcurrentSessionFilter` checks sessions marked expired on matching requests.

In **Reactive WebFlux** (Spring Security 6.3+), concurrent session control integrates via `ServerAuthenticationSuccessHandler`, with `ConcurrentSessionControlServerAuthenticationSuccessHandler` and `RegisterSessionServerAuthenticationSuccessHandler`, storing data in `ReactiveSessionRegistry`.

| Component | Servlet | Reactive WebFlux |
| --- | --- | --- |
| Security DSL | `HttpSecurity.sessionManagement(...)` | `ServerHttpSecurity.sessionManagement(...).concurrentSessions(...)` |
| Session object | `HttpSession` | `WebSession` |
| Active session tracking | `SessionRegistry`; default in-memory `SessionRegistryImpl` | `ReactiveSessionRegistry`; `InMemoryReactiveSessionRegistry` |
| Limit-reached handling | `ConcurrentSessionControlAuthenticationStrategy` | `ConcurrentSessionControlServerAuthenticationSuccessHandler` |
| Session registration on auth success | `RegisterSessionAuthenticationStrategy` | `RegisterSessionServerAuthenticationSuccessHandler` |
| Expiring old session | `SessionInformation.expireNow()`, `ConcurrentSessionFilter` | `InvalidateLeastUsedServerMaximumSessionsExceededHandler` and store/session registry |
| Blocking new login | `maxSessionsPreventsLogin(true)` | `PreventLoginMaximumSessionsExceededHandler` |
| Multi-node session registry | `SpringSessionBackedSessionRegistry` or distributed implementation | `SpringSessionBackedReactiveSessionRegistry` or distributed implementation |
| Cookie sent to client | Servlet container/Spring Session serializer | `CookieWebSessionIdResolver` |

**Spring Security 6+ note:** `SessionManagementFilter` is no longer added to the chain by default as in older versions. Authentication mechanisms must integrate session strategies when completing login. **A custom authentication filter/controller that sets `SecurityContext` manually without invoking the strategy and persisting context appropriately can bypass session limits.**

## 6. Servlet — configuring to allow a new session and expire the old session

For Spring Security Servlet, `maximumSessions(1)` sets a limit of **one authenticated session per principal**. When login on cookie jar B succeeds, session A is marked expired; A's next request is handled as an expired session.

Form-login application example over HTTPS:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.session.HttpSessionEventPublisher;

@Configuration
class ServletEvictOldSessionSecurity {

    @Bean
    SessionRegistry sessionRegistry() {
        // Only suitable for a single node or simple tests.
        return new SessionRegistryImpl();
    }

    @Bean
    HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http, SessionRegistry registry) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/session-expired", "/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .sessionFixation(fixation -> fixation.changeSessionId())
                .maximumSessions(1)
                .expiredUrl("/session-expired")
                .sessionRegistry(registry))
            .build();
    }
}
```

In this example, `HttpSessionEventPublisher` publishes lifecycle events from the Servlet container so the registry knows which sessions have been destroyed/expired; `SessionRegistryImpl` tracks sessions in the **current node's memory**. The `/session-expired` page is an application URL you must provide (e.g., a page guiding the user to sign in again)—it does not exist automatically just from calling `expiredUrl(...)`.

### 6.1. When two logins actually occur

| Event | Registry and session | Result seen by user |
| --- | --- | --- |
| Browser A POST login (valid CSRF) | A is registered. | A enters the account. |
| Browser B POST login same principal | Limit 1 -> A is marked expired; B is registered. | B enters the account. |
| Browser A GET /account with cookie A | `ConcurrentSessionFilter` sees expired and applies strategy. | A redirects to `/session-expired`/logout depending on design. |
| Browser B GET /account with cookie B | B remains active. | B is served if Authentication and permissions remain valid. |

**Do not promise "A is disconnected immediately" on every channel:** in-flight requests, established WebSockets, long-polling/streams, or asynchronous tasks are not necessarily aborted at the instant B logs in. Additional policies are required for realtime channels/long-running transactions if strict protection is needed.

### 6.2. Choosing the expired-session URL and frontend experience

Safe notification template:

> This login session ended because the account was signed in on another session. If you do not recognize this activity, change your password, review active sessions, and contact support.

Do not include session B's device name or detailed IP address in A's message without verification and a privacy policy. Avoid messages that reveal account existence on public endpoints.

**JSON APIs** should not rely solely on an HTML redirect `expiredUrl`: a `fetch` call may receive a `200` login HTML page after redirect instead of an error JSON. Use `expiredSessionStrategy(...)` for `401` and an explicit application error code, while form login uses its own UX.

### 6.3. JSON expired-session strategy for Servlet APIs

Example if the **entire protected API** needs JSON when a session is evicted:

```java
import java.nio.charset.StandardCharsets;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.MediaType;
import org.springframework.security.web.session.SessionInformationExpiredStrategy;

// Use INSTEAD OF .expiredUrl("/session-expired") on the concurrency DSL:
SessionInformationExpiredStrategy jsonExpired = event -> {
    HttpServletResponse response = event.getResponse();
    response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
    response.setContentType(MediaType.APPLICATION_JSON_VALUE);
    response.setCharacterEncoding(StandardCharsets.UTF_8.name());
    response.setHeader("Cache-Control", "no-store");
    response.getWriter().write(
        "{\"code\":\"SESSION_REPLACED\","
        + "\"message\":\"Session has ended\"}");
};

// Inside .maximumSessions(1) ... :
// .expiredSessionStrategy(jsonExpired)
```

This is an **integration snippet** inside Java config with proper dependencies, not a standalone complete class. **Do not configure both `expiredUrl` and `expiredSessionStrategy` expecting both to always run**: choose the strategy matching the response content. Do not include session IDs, principal names, or stack traces in JSON. `401` here is **an API contract chosen by the application**, not a mandatory default HTTP status whenever any limit is exceeded.

## 7. Servlet — blocking new logins and keeping the current session

If policy requires "the active device must remain intact unless the account owner explicitly revokes it," use:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.session.HttpSessionEventPublisher;

@Configuration
class ServletPreventNewSessionSecurity {

    @Bean
    SessionRegistry sessionRegistry() {
        return new SessionRegistryImpl();
    }

    @Bean
    HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http, SessionRegistry registry) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .maximumSessions(1)
                .maxSessionsPreventsLogin(true)
                .sessionRegistry(registry))
            .build();
    }
}
```

**This completely replaces Section 6**; do not register both `SecurityFilterChain` beans with the same matcher. When B tries to log in, Spring Security may throw `SessionAuthenticationException` and redirect to form login's *authentication failure URL*; A remains authenticated.

### 7.1. Must have an escape hatch for lost devices

A policy that only blocks new logins without a recovery path can be abused to cause **account lockout**:

- A is on a lost device and cannot click logout.
- The user changes their password, but the current mechanism does not automatically invalidate all sessions.
- A stops working, yet the session store has not timed out due to heartbeats.
- An actor knowing the password/MFA signs in and occupies the sole slot.

Design a **safe revocation flow**: re-authenticate with MFA/WebAuthn/step-up, allow the user to revoke the old session (or revoke-all); enforce auditing and notifications; never allow anonymous callers to arbitrarily revoke sessions for any username.

### 7.2. Distinguishing policy login errors from credential errors

Do not display "wrong password" when credentials are valid but rejected due to the session limit. Nor reveal existing sessions for an unauthenticated account, avoiding account enumeration. You can return a generic error code on the form **after valid authentication**, guiding to a device management page; any detailed messages must be protected against CSRF, rate limiting, and abuse.

**Do not "fix" this by lowering `server.servlet.session.timeout` to a few seconds**: tiny timeouts ruin UX and introduce more race windows, and do not substitute for a properly designed recovery flow.

## 8. Servlet — SessionRegistry and session lifecycle

`SessionRegistry` is the abstraction tracking principal -> list of `SessionInformation`. `SessionRegistryImpl` is an **in-memory** implementation; it must receive lifecycle events so it does not keep counting ended sessions forever.

### 8.1. Inspecting and expiring a principal's sessions (only in a controlled service)

```java
import org.springframework.security.core.session.SessionInformation;
import org.springframework.security.core.session.SessionRegistry;

public final class AccountSessionService {
    private final SessionRegistry registry;

    public AccountSessionService(SessionRegistry registry) {
        this.registry = registry;
    }

    public long countActiveSessions(Object principal) {
        return registry.getAllSessions(principal, false).stream()
            .filter(session -> !session.isExpired())
            .count();
    }

    public void expireAllRegisteredSessions(Object principal) {
        for (SessionInformation session :
                registry.getAllSessions(principal, false)) {
            session.expireNow();
        }
    }
}
```

**Warning:** `expireNow()` **marks expired in the registry**; it does not guarantee physical destruction in the session store or immediate termination of open connections. With an in-memory Servlet registry, the next request for that session is detected by `ConcurrentSessionFilter`. If **immediate backend revocation** or multi-node enforcement is needed, coordinate with the session repository/invalidation and test the implementation's semantics.

Do not expose `POST /admin/revoke?username=...` to arbitrary authenticated users. Session management services must enforce **ownership checks, CSRF, step-up authentication, auditing, and rate limiting**; the registry may store principal objects with custom `equals/hashCode`.

### 8.2. `HttpSessionEventPublisher` and the "slots never free up" bug

Bean example:

```java
@Bean
HttpSessionEventPublisher httpSessionEventPublisher() {
    return new HttpSessionEventPublisher();
}
```

Spring Boot normally auto-registers an `HttpSessionListener` bean in the Servlet container. Do not both declare the bean **and** register an equivalent listener in `web.xml` without checking for duplicate lifecycle events. With `SessionRegistryImpl`, the session destroyed event is essential so old sessions do not remain counted; in Spring Session/Redis, event delivery and indexing have their own mechanisms that must be tested.

### 8.3. Unstable principal equality is a logic bug

`SessionRegistryImpl` uses the principal as a key in a map structure. If each login returns a new `UserDetails` instance whose `equals()`/`hashCode()` relies on object identity, two logins of the **same account** may be treated as two different principals and evade the limit.

For custom `UserDetails`, ensure equality reflects a **stable and immutable identifier**; avoid using mutable role lists, display names, or mutable fields in `hashCode`. For multi-tenant apps, the key should include **tenant + account ID** so accounts in two tenants that happen to share a username are not counted together.

**Never include password/hash, OTP, or sensitive data in `equals/hashCode/toString`**. If principal objects are used to expose a device list, redaction is a separate requirement.

### 8.4. Session fixation and concurrency must use the post-login ID

When a user has anonymous session A and logs in successfully, Spring Security may rotate the ID to B via `changeSessionId()`. The registry must record the rotated ID rather than counting A and B as two authenticated sessions. If building a custom login filter, the critical sequence is **authenticate -> apply session authentication strategy including limit check/fixation/registration -> save SecurityContext** per the Spring Security version in use.

Do not manually create an `HttpSession` and call `registry.registerNewSession(...)` separately while bypassing strategies/cookies/CSRF: doing so can leave ghost sessions, skip session ID rotation, or invert check ordering.

## 9. Multi-node Servlet — Spring Session backed registry

A deployment with two pods A and B:

```mermaid
flowchart TB
    UA["Browser A login"] --> LB["Load Balancer"]
    UB["Browser B login"] --> LB
    LB --> N1["Spring Security node 1"]
    LB --> N2["Spring Security node 2"]
    N1 --> S["Spring Session Redis/JDBC store"]
    N2 --> S
    N1 --> R1["In-memory SessionRegistryImpl node 1"]
    N2 --> R2["In-memory SessionRegistryImpl node 2"]
    R1 -. "Not automatically synchronized" .- R2
```

Even when `HttpSession` is stored in the **same Redis**, **`SessionRegistryImpl` on the two nodes are still two separate registries** unless replaced with a shared implementation. When B logs in on node 2, node 2 may not see session A registered by node 1; `maximumSessions(1)` is therefore **not guaranteed cluster-wide**.

### 9.1. Using `SpringSessionBackedSessionRegistry` when appropriate

Spring Session provides `SpringSessionBackedSessionRegistry` to query sessions from `FindByIndexNameSessionRepository`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
class SharedServletSessionRegistryConfig {

    @Bean
    <S extends Session> SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<S> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }
}
```

**Prerequisites:** an actual Spring Session module/repository supporting `FindByIndexNameSessionRepository` must be present and the principal index must be populated correctly; use **this registry bean** in the Servlet security chain `.maximumSessions(...).sessionRegistry(registry)`. Do not also declare a `SessionRegistryImpl` bean of the same type and create ambiguous injection.

**Important API limitation:** `SpringSessionBackedSessionRegistry.getAllPrincipals()` is unsupported because Spring Session does not maintain full principal enumeration for that API. If you want an admin page listing all accounts/sessions, do **not** rely on this method: build a separate management index with authorization, data minimization, and a deletion policy.

### 9.2. The principal index must be reliable

Spring Session looks up sessions by principal name. With Redis/JDBC, the index depends on the repository and Spring Security integration. If you save `Authentication` manually, alter serialization, or produce an unstable principal name, a session may exist yet **not be returned by `findByPrincipalName(...)`**.

Test:

- User logs in on node 1 -> session is indexed by a stable account key.
- Query the repository from node 2 -> session is found.
- Log in on node 2 -> limit policy sees the active session on node 1.
- Logout/expiry on one node -> the other node does not count a ghost session.
- Accounts in tenant A and B with the same username are not merged if policy is per-tenant.

**Never populate the principal index from client-supplied values** (`?username=...`, cookie `USER_ID`). The registry must take identity from the **verified `Authentication`**.

### 9.3. "Having shared Redis" is not an absolute guarantee against races

Even when the registry is backed by a distributed store, **two simultaneous logins on two nodes** can read the same session count before either writes. If the system requires a **hard limit accurate at every millisecond**, review atomic check-and-register, per-account transactions/locks, idempotency, replication lag, and failover handling for the implementation in use.

Do not add system-wide Redis locks without TTL or run `KEYS *` scans in production: this stalls the store and can lock out accounts. Use atomic designs with timeouts/fencing and test real concurrency races when legal/business guarantees require it.

### 9.4. Idle timeout, registry cleanup, and cookie expiry

`server.servlet.session.timeout`/Redis TTL affects the session store, whereas cookie `Max-Age` is how long the browser keeps the ID. A session may expire by server TTL while the browser still holds the cookie; that ID must be treated as unauthenticated.

When using Spring Session, evaluate session-expired events, principal indexing cleanup, and how the store handles deletions/invalidations. **Do not treat Servlet event publishers as the sole fix for ghost sessions in a cluster**; inspect the exact repository type and event pipeline your application uses.

## 10. Reactive WebFlux — single-session limit in Spring Security 6.3+

Spring Security supports **Reactive concurrent sessions control starting in 6.3**. This API **differs** from Servlet: do not call `HttpSecurity.maximumSessions(int)`, do not use `HttpSessionEventPublisher`, and do not use `SessionRegistryImpl`.

Example **allowing new login, invalidating the least recently used session**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.session.InMemoryReactiveSessionRegistry;
import org.springframework.security.core.session.ReactiveSessionRegistry;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.SessionLimit;

@Configuration
@EnableWebFluxSecurity
class ReactiveEvictOldSessionSecurity {

    @Bean
    ReactiveSessionRegistry reactiveSessionRegistry() {
        // Only suitable for single node/demo; multi-node requires a shared registry.
        return new InMemoryReactiveSessionRegistry();
    }

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .concurrentSessions(concurrent -> concurrent
                    .maximumSessions(SessionLimit.of(1))))
            .build();
    }
}
```

Spring Security uses `ReactiveSessionRegistry` to track registered sessions. By default, reaching the limit invokes **`InvalidateLeastUsedServerMaximumSessionsExceededHandler`**, which invalidates least recently used sessions per framework semantics and removes them from the corresponding `WebSessionStore`.

**Do not copy into Spring Security 6.2 or earlier:** `SessionLimit`, `ReactiveSessionRegistry`, and the `concurrentSessions(...)` DSL above require 6.3+ support. Check the actual Spring Boot BOM/Spring Security dependencies used by the project.

### 10.1. Reactive session cookies need their own policy

Example session properties supported by Spring Boot Reactive:

```yaml
server:
  reactive:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

Cookie flags **do not replace session limits**. `HttpOnly` restricts JS from reading the ID, `Secure` requires HTTPS, and `SameSite=Lax` helps certain navigation flows; the limit is enforced when authentication is written into `WebSession` and the registry. Setting `__Host-SESSION` requires `Path=/` and **no `Domain`** in the actual header.

Do not set `server.servlet.session.cookie.*` on a pure WebFlux app assuming you configured `WebSession`. With Spring Session Reactive, verify the actual `WebSessionIdResolver`/`WebSessionManager`.

## 11. Reactive — blocking new logins when at the limit

To preserve the old session and reject login B, use **`PreventLoginServerMaximumSessionsExceededHandler`**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.session.InMemoryReactiveSessionRegistry;
import org.springframework.security.core.session.ReactiveSessionRegistry;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.SessionLimit;
import org.springframework.security.web.server.authentication.PreventLoginServerMaximumSessionsExceededHandler;

@Configuration
@EnableWebFluxSecurity
class ReactivePreventNewLoginSecurity {

    @Bean
    ReactiveSessionRegistry reactiveSessionRegistry() {
        return new InMemoryReactiveSessionRegistry();
    }

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .concurrentSessions(concurrent -> concurrent
                    .maximumSessions(SessionLimit.of(1))
                    .maximumSessionsExceededHandler(
                        new PreventLoginServerMaximumSessionsExceededHandler())))
            .build();
    }
}
```

**API name note:** some prose examples shorten the name to `PreventLoginMaximumSessionsExceededHandler`; the actual Javadoc class in package `org.springframework.security.web.server.authentication` is **`PreventLoginServerMaximumSessionsExceededHandler`**. Pick the exact class for your dependency version and inspect imports via IDE/Javadoc rather than copying an incomplete name.

The handler's `handle(...)` method returns an error `Mono` with `SessionAuthenticationException` when the limit is exceeded. How the error is rendered to the client depends on the authentication failure handler and request; do not assume every SPA receives JSON `409`/`429`.

**Do not enable both Reactive configurations in Sections 10 and 11 simultaneously.** They are **two alternatives**, not two filter chains matching all requests.

### 11.1. Keeping the reactive pipeline non-blocking

When customizing `ServerMaximumSessionsExceededHandler` or the registry, use Reactor `Mono`/`Flux` and reactive repository APIs; never call blocking JDBC/`Thread.sleep`/`Mono.block()` on the Netty event loop. Do not call `subscribe()` manually just to record a session event, as that can drop errors, break ordering, and prevent the policy from being enforced properly.

### 11.2. Controlling login flows with custom success handlers

Spring Security Reactive wires concurrent-control handlers into standard authentication mechanisms such as form login, OAuth2 login, and HTTP Basic **when their success handler is not replaced in a way that discards the integration**. Calling:

```java
// WARNING: replacing the entire success handler may prevent
// concurrent-session control from being wired into form login.
.formLogin(login -> login.authenticationSuccessHandler(
    new RedirectServerAuthenticationSuccessHandler("/")))
```

can **bypass concurrent control** even though `sessionManagement().concurrentSessions(...)` is still present. Prefer overloads that append a success handler to the framework list (if supported by your version) or compose the concurrent/register handlers in the proper order; always test real login across **two browser contexts**.

## 12. Reactive — dynamic limits by Authentication

Reactive's `SessionLimit` API is a function from `Authentication` to `Mono<Integer>`; `Mono.empty()` represents unlimited. Different policies can apply per account group:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.server.authentication.SessionLimit;
import reactor.core.publisher.Mono;

// Method called inside a @Configuration class.
private SessionLimit accountSessionLimits() {
    return authentication -> {
        var authorities = authentication.getAuthorities();

        if (authorities.contains(
                new SimpleGrantedAuthority("ROLE_SERVICE_UNLIMITED"))) {
            return Mono.empty(); // UNLIMITED under this rule.
        }
        if (authorities.contains(
                new SimpleGrantedAuthority("ROLE_ADMIN"))) {
            return Mono.just(1); // Admin: only one session.
        }
        return Mono.just(3); // Regular user: maximum three sessions.
    };
}

// Replace .maximumSessions(SessionLimit.of(1)) with:
// .maximumSessions(accountSessionLimits())
```

This is an **illustrative policy example**, not a recommendation to grant all service accounts unlimited sessions. Limit decisions must follow actual protection requirements rather than treating roles as trusted device proof. **Never** read limits from a client-sent cookie `MAX_SESSIONS=999` or `?role=admin`.

### 12.1. Authority changes during an existing session

If a user is promoted mid-session, **the dynamic limit may be evaluated at authentication success time**, not re-checked automatically on every request. A policy requiring "admins must immediately drop to one session upon role change" requires event-driven session revocation or reauthentication/step-up and tests verifying old sessions are revoked.

### 12.2. Principal identity must still remain consistent

`ReactiveSessionRegistry` also tracks sessions by principal. When constructing a custom `Authentication`, do not make the principal key depend on mutable fields or differing object identities across login requests; for OAuth2 principals, consider `issuer + subject + tenant` as a stable identity. Display names/OIDC emails can change or collide; do not use them and accidentally merge two users.

## 13. Multi-node Reactive — Spring Session backed registry

`InMemoryReactiveSessionRegistry` **does not share state between pods**, even though `WebSession` may be stored in Redis. Spring Session provides `SpringSessionBackedReactiveSessionRegistry` (Spring Session 3.3+ per Javadoc) integrated with an indexed reactive session repository:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.session.ReactiveSessionRegistry;
import org.springframework.session.ReactiveFindByIndexNameSessionRepository;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedReactiveSessionRegistry;

@Configuration
class SharedReactiveSessionRegistryConfig {

    @Bean
    <S extends Session> ReactiveSessionRegistry reactiveSessionRegistry(
            ReactiveSessionRepository<S> sessionRepository,
            ReactiveFindByIndexNameSessionRepository<S> indexedRepository) {
        return new SpringSessionBackedReactiveSessionRegistry<>(
            sessionRepository, indexedRepository);
    }
}
```

**Prerequisites:** the repository must implement the required interfaces; the principal index must reflect the identity from `Authentication`; nodes must use the same configuration/namespace and compatible session serialization/versions. In this deployment, **do not also declare `InMemoryReactiveSessionRegistry`**.

A Spring Session backed registry provides cluster-wide session visibility, but you must test simultaneous logins on two nodes, last-access refresh, revocation, TTL, eventual consistency, and behavior when Redis fails. If the product demands an absolute hard limit, appropriate atomic coordination is required rather than assuming "Redis handles it."

### 13.1. Do not mix Servlet and Reactive repositories

| Servlet | Reactive |
| --- | --- |
| `FindByIndexNameSessionRepository<S>` | `ReactiveFindByIndexNameSessionRepository<S>` |
| `SpringSessionBackedSessionRegistry<S>` | `SpringSessionBackedReactiveSessionRegistry<S>` |
| `SessionRegistry` | `ReactiveSessionRegistry` |
| `HttpSession` | `WebSession` |
| `HttpSecurity` | `ServerHttpSecurity` |

These are two separate stacks; having both `spring-webmvc` and `spring-webflux` on the classpath does not mean Boot runs both types of session infrastructure. Check the actual web application type and active filters.

### 13.2. Revoking registered Reactive sessions

Per the Spring Security guide, invalidating a user's sessions requires coordinating `ReactiveSessionRegistry` with the store rather than just editing browser cookies:

```text
load registered sessions for authenticated principal
    -> invalidate each ReactiveSessionInformation
    -> remove corresponding session from WebSessionStore
    -> ensure subsequent requests do not restore SecurityContext
    -> record audit event without raw session ID
```

Depending on runtime and Spring Session integration, use the corresponding store/repository API (see `WebSessionStore` in the official guide). **Do not** call `session.invalidate()` without chaining the publisher; in Reactive you must **return/compose the `Mono`** so operations actually execute. For revoke-by-user, restrict authorization using the verified principal/step-up rather than accepting an unverified query username as target.

## 14. Which authentication mechanisms actually enforce the limit?

A common vulnerability lies not in `maximumSessions` itself, but in **authentication paths**.

| Mechanism | Servlet | Reactive | What to verify |
| --- | --- | --- | --- |
| Default form login | Supported via session authentication strategy. | Integrated with concurrent success handlers on supported versions. | Real login with two cookie jars. |
| OAuth2/OIDC login at RP | Must invoke the authentication strategy upon success. | Built into the mechanism per docs unless the success handler is replaced in a way that drops handlers. | Does the RP session registry record B after the OAuth2 callback? |
| HTTP Basic | Depends on filter/security context persistence and version. | Reactive docs describe HTTP Basic integration when auth success is handled. | Is there a real stateful session, or does every request produce an auth success? |
| Remember-me | Can trigger session authentication control per chain/strategy. | Depends on authentication mechanism and handlers in use. | Does auto-relogin bypass CSRF/cookies/limits? |
| Custom login controller | **Not guaranteed** if it only sets `SecurityContext`. | **Not guaranteed** if it only calls `ReactiveAuthenticationManager`. | Do strategy/registry, context persistence, and session ID rotation execute? |
| Stateless JWT bearer resource server | **Not limited by session registry.** | **Not limited by reactive session registry.** | Requires separate token issuance, refresh token, and grant revocation management. |
| SAML2 login | Depends on specific version/authentication integration. | Depends on stack/support. | Validate protocol, registry, and logout; do not infer from one generic `SecurityFilterChain`. |

### 14.1. OAuth2/OIDC: RP session vs. IdP session

When a user logs into `app.example.test` via IdP `login.identity.test`, there may be **two cookies/sessions**:

```mermaid
flowchart LR
    Browser["Browser"] --> RP["Relying Party app.example.test"]
    Browser --> IdP["Identity Provider login.identity.test"]
    RP --> R["RP session registry: A/B"]
    IdP --> I["IdP session store: SSO-C"]
    R -. "Does not auto-revoke" .- I
```

`maximumSessions(1)` on the RP **does not destroy SSO session SSO-C at the IdP**. When A is kicked out of the RP, the IdP may still hold SSO and let the user sign back in seamlessly depending on OIDC prompt/policy. If the protection requirement is **ecosystem-wide logout**, implement OIDC back-channel/front-channel logout or an appropriate revocation protocol, verify issuer/audience/signature, and coordinate across RPs. Do not expose auth codes/`state`/session IDs in logs.

**Strict/Lax/None warning:** `SameSite=Strict` may withhold the RP cookie on cross-site top-level GET OAuth callbacks, losing the `state` request; `Lax` typically works for GET callbacks. Cross-site `form_post` POST is a different case requiring dedicated cookie + CSRF + protocol validation design. Cookie scope errors must never be "fixed" by disabling `state`/PKCE/nonce.

### 14.2. Custom authentication success handlers can disable limits

In Reactive, if you configure `authenticationSuccessHandler(...)` replacing the entire `formLogin` handler, the handlers installed by the concurrent session DSL may **no longer execute**. Spring Security docs explicitly illustrate this pitfall; when extra logic is needed, use overloads that add a success handler to the list (if supported by your version) rather than blindly replacing it.

In Servlet, a custom `UsernamePasswordAuthenticationFilter` must invoke the valid `SessionAuthenticationStrategy` and persist `SecurityContext` with the proper `SecurityContextRepository`. Custom logout/login handlers must likewise stay synchronized with registry/store. Test **every authentication entry point**: login form, OAuth2 callback, custom login API, remember-me, and account recovery paths.

### 14.3. WebSocket/SSE and in-flight requests

Limiting HTTP browser sessions is not limiting **WebSocket connections**. Session A may establish STOMP/WebSocket before B logs in; marking A expired does not mean every open socket immediately closes. For sensitive business actions, verify permissions/revocation status at the message boundary, implement disconnect handling, and test it directly rather than checking only at HTTP handshake time.

**Streaming/long-running transaction systems** may need per-operation token/permission checks, cancellation, and idempotency so transactions do not finish after the session has been revoked.

## 15. Device management: designing the "Active Sessions" page

A product enforcing limits should give account owners an interface to understand and control sessions:

| Displayed field | Safe collection method | Avoid |
| --- | --- | --- |
| Approximate device/browser type | Parse User-Agent into generic labels at login time. | Treating User-Agent as an immutable device identity. |
| Login time / last activity | Controlled registry/store metadata. | Exposing unnecessarily precise sensitive event details. |
| Approximate location (if truly needed) | Optional IP-based estimate with privacy policy/bounded precision. | Labeling an IP change as "attacker" automatically. |
| "This session" | Compare against the current request's server-side session ID. | Sending the raw ID to the frontend for JS comparison. |
| Revoke action | Opaque internal token/ID mapped server-side with ownership check. | Public unauthenticated/unauthorized `DELETE /sessions/{rawSessionId}`. |
| Reason session ended | Event codes `SESSION_REPLACED`, `REVOKED_BY_OWNER`, `EXPIRED_IDLE`. | Messages leaking account/device info to anonymous callers. |

### 15.1. Revoking another session: protection principles

A `POST /account/sessions/revoke` endpoint should:

1. Require an authenticated user and a **valid CSRF token** when cookie-based.
2. Check **ownership**: the target session truly belongs to the current `Authentication`'s account.
3. For "revoke all sessions," require **reauthentication/step-up MFA** commensurate with risk; never accept a self-supplied username as authorization.
4. Revoke **server-side** in the registry/session store, not merely setting `Max-Age=0` on the current browser (other browsers will never receive that deletion header).
5. Support idempotency if the session already expired, handle races with new logins, and log audit events **without session IDs**.
6. Never delete sessions belonging to other service accounts/tenants due to matching display names.

**Never expose raw session IDs:** the frontend only needs an **opaque management handle** issued on the authenticated page and mapped backend-side with TTL/ownership checks, or a short-lived signed reference for device selection. Even if handles are sequential/guessable, ownership checks and rate limiting are still mandatory.

### 15.2. Password reset and security events

"Changing password" **does not automatically make all existing authenticated sessions vanish** in every setup. If policy requires revoke-all on password change, account disablement, MFA device revocation, or detected credential breach, invoke the appropriate session registry/store APIs and revoke independent tokens explicitly. If using an OAuth2 Resource Server or refresh tokens, manage those token grants separately.

Under a *prevent new login* strategy, the **recovery flow must not leave an attacker holding the slot**: require step-up, verify ownership, and trigger alerts/notifications. Under *evict old*, new-login alerts notify the user that a session was replaced while avoiding leaking sensitive details to untrusted devices.

## 16. Testing Servlet with two real sessions in MockMvc

**Do not use `@WithMockUser`/`mockUser()` to test concurrent login**: those helpers inject Authentication directly into the test request and bypass form login and authentication success strategies. Perform **real POST logins** from two cookie jars and verify access afterward.

### 16.1. Protected controller target for verification

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProtectedAccountController {

    @GetMapping("/account")
    String account(Authentication authentication) {
        return authentication.getName();
    }
}
```

In tests, define users with `UserDetailsService` or the app's real authentication provider. Never use production accounts in CI.

### 16.2. Test "login B evicts A"

Configure **`ServletEvictOldSessionSecurity`** from Section 6 in the test context, with `MockMvc` and Spring Security Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class EvictOldSessionMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void secondLoginExpiresFirstSession() throws Exception {
        MvcResult first = mvc.perform(
                formLogin().user("alice").password("test-password"))
            .andExpect(authenticated())
            .andReturn();

        MockHttpSession a =
            (MockHttpSession) first.getRequest().getSession(false);

        mvc.perform(get("/account").session(a))
            .andExpect(authenticated());

        mvc.perform(
                formLogin().user("alice").password("test-password"))
            .andExpect(authenticated());

        // A new request on A is required for ConcurrentSessionFilter to process.
        mvc.perform(get("/account").session(a))
            .andExpect(unauthenticated());
    }
}
```

This is an illustrative test based on the **Spring Security Test `formLogin` request builder**; it requires user fixture `alice/test-password`, the appropriate `SecurityFilterChain`, and the `/account` endpoint. If the test project enables custom CSRF, the builder/test client must supply the token. Do not send two form login requests by **reusing the same `MockHttpSession`**: doing so may simply re-authenticate within one session.

### 16.3. Test "B is rejected, A stays intact"

Place **`ServletPreventNewSessionSecurity`** from Section 7 into **a separate test application context**, without loading both security configs:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

// Inside a test class with MockMvc mvc.
@Test
void secondLoginIsPrevented() throws Exception {
    MvcResult first = mvc.perform(
            formLogin().user("alice").password("test-password"))
        .andExpect(authenticated())
        .andReturn();

    MockHttpSession a =
        (MockHttpSession) first.getRequest().getSession(false);

    mvc.perform(
            formLogin().user("alice").password("test-password"))
        .andExpect(unauthenticated());

    mvc.perform(get("/account").session(a))
        .andExpect(authenticated());
}
```

Tests need an **isolated application context** or a session registry reset between cases so leftover sessions do not remain. Do not run parallel tests logging in as the same user `alice` against a shared registry; tests will flake due to interfering state.

### 16.4. Testing the difference between one cookie jar and two cookie jars

**Important negative test:** a user opens two tabs in the same browser profile, both sharing cookie `SESSION=A` -> the registry only has one session. When the user opens Incognito/a separate Firefox profile with a different cookie jar -> login creates B, and only then is the policy triggered.

A test that calls `POST /login` twice within the same `MockHttpSession` cannot verify multi-device session counting; two independent clients/sessions must be used.

## 17. Reactive: testing the registry and real login flows

### 17.1. StepVerifier testing registry save/read

This is a **registry unit test**, not a replacement for testing `ServerHttpSecurity` authentication:

```java
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.session.InMemoryReactiveSessionRegistry;
import org.springframework.security.core.session.ReactiveSessionInformation;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveRegistryUnitTest {

    @Test
    void registryAssociatesSessionsWithPrincipal() {
        var registry = new InMemoryReactiveSessionRegistry();
        var a = new ReactiveSessionInformation(
            "alice", "session-A", Instant.now());
        var b = new ReactiveSessionInformation(
            "alice", "session-B", Instant.now());

        StepVerifier.create(registry.saveSessionInformation(a)
                .then(registry.saveSessionInformation(b))
                .thenMany(registry.getAllSessions("alice"))
                .collectList())
            .assertNext(sessions -> assertEquals(2, sessions.size()))
            .verifyComplete();

        StepVerifier.create(registry.removeSessionInformation("session-A"))
            .expectNextCount(1)
            .verifyComplete();

        StepVerifier.create(registry.getAllSessions("alice").count())
            .expectNext(1L)
            .verifyComplete();
    }
}
```

When the registry is wired into a real app, Spring Security's concurrent login handlers take responsibility for **enforcing limits and invalidating sessions**. The unit test above only checks `saveSessionInformation`/`getAllSessions`/`removeSessionInformation`.

### 17.2. WebTestClient integration — separate cookie jars

With `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an app running `ReactiveEvictOldSessionSecurity`, create **two independent clients** or two cookie jars. Flow to execute:

```text
Client A:
  GET /login              -> CSRF token + session A cookie (if created)
  POST /login             -> valid credentials + CSRF, receives authenticated cookie A
  GET /account            -> 200 "alice"

Client B:
  GET /login              -> separate CSRF token/cookie
  POST /login             -> same user "alice" + valid CSRF
  GET /account            -> 200 "alice" (evict old policy)

Client A:
  GET /account            -> no longer has Authentication (evict old policy)

Prevent new policy:
  Client B POST /login    -> fails due to limit
  Client A GET /account   -> still authenticated
```

**Do not rely only on `mutateWith(mockUser("alice"))`**: mock authentication may bypass session registration handlers. Perform real logins and preserve `Set-Cookie` per client. With `WebTestClient`, test code must **manage cookie jars explicitly or use browser E2E**; do not assume every `WebTestClient` automatically stores/sends cookies across exchanges.

### 17.3. Playwright with two browser contexts

Two `browser.newContext()` calls provide two isolated cookie jars. Example for a test app with `Username`/`Password` labels, a `Sign in` button, and redirects to `/account` and `/session-expired` upon eviction:

```typescript
import { test, expect } from "@playwright/test";

async function signIn(page: import("@playwright/test").Page) {
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("alice");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/account/);
}

test("new login replaces session from another browser context",
  async ({ browser }) => {
    const contextA = await browser.newContext();
    const contextB = await browser.newContext();
    const pageA = await contextA.newPage();
    const pageB = await contextB.newPage();

    await signIn(pageA);
    await signIn(pageB);

    await pageA.goto("https://app.example.test/account");
    await expect(pageA).toHaveURL(/\/session-expired/);

    await pageB.goto("https://app.example.test/account");
    await expect(pageB).toHaveURL(/\/account/);

    await contextA.close();
    await contextB.close();
  });
```

This is an **E2E template for Servlet `expiredUrl`** in Section 6, not applicable verbatim to WebFlux or prevent-new policies; different stacks have different failure UX. Real form logins must have CSRF tokens and test accounts. Do not dump cookies from Playwright into logs/screenshots because `HttpOnly` only blocks page JavaScript—**the test runner can still see cookie ID values**.

### 17.4. Testing WebFlux when the registry is on different nodes

For multi-node Reactive, configure a shared session store and `SpringSessionBackedReactiveSessionRegistry`, arrange the test LB so login A hits node 1 and login B hits node 2, then call A again across both nodes. Verify no extra Authentication exceeds the limit; running tests against a single node cannot prove distributed behavior.

## 18. Session limits in practice: race conditions, consistency, failure modes

### 18.1. Two simultaneous logins may both see "an open slot"

A naive policy "read session list -> check count -> insert session" is vulnerable to races:

```mermaid
sequenceDiagram
    participant A as Login request A
    participant B as Login request B
    participant R as Registry/store
    A->>R: Count sessions: 0 (limit=1)
    B->>R: Count sessions: 0 (limit=1)
    R-->>A: 0
    R-->>B: 0
    A->>R: Register session A
    B->>R: Register session B
    Note over R: Without atomic coordination, count may become 2
```

This illustrates **a race in a non-atomic implementation model**, not a claim that every Spring Session implementation behaves identically. For a hard limit requirement in a clustered environment, **stress test your exact repository and version**, then add per-principal transactions/locks, conditional updates, or a reconciler as needed.

Avoid holding transaction locks across the time a user spends entering MFA/passwords; **synchronize only the brief decision/registration critical section**. Enforce lock timeouts/TTLs, handle failures, and analyze deadlock risk. If using eventual consistency, define the acceptable window for exceeding the threshold and a cleanup policy.

### 18.2. Registry unavailable: fail-open or fail-closed?

| When registry/store errors occur | Fail-open | Fail-closed |
| --- | --- | --- |
| New login | Admitted temporarily; limit may be exceeded. | Login rejected to protect the limit. |
| Impact | "At most N" guarantee weakens; harder to revoke all sessions. | Legitimate users may lose login access. |
| Suitable use case | Applications prioritizing availability with reconciliation. | Systems with strict compliance or high-risk requirements. |
| Accompanying requirements | Auditing, alerting, short TTLs, reconcile when store recovers. | Recovery flow, store SLOs, avoiding mass lockouts. |

**There is no one-size-fits-all choice.** Security/product/compliance must decide explicitly and run chaos/failure tests rather than silently catching exceptions and letting logins through when Redis is down.

### 18.3. Eventual invalidation and in-flight requests

When A is expired by login B, A's in-flight requests may have already passed the authentication filter and be executing business logic; execution does not necessarily stop instantaneously. For high-risk operations:

- Check session status/authorization **at transaction boundaries** or sensitive actions.
- Use idempotency keys, transaction authorization, and replay protection.
- When revoking a sensitive privilege, prefer server-side permission checks rather than trusting a stale context snapshot alone.
- Close WebSocket/SSE channels if policy requires it, and handle already-spawned background tasks.

**Never claim "logging out all sessions takes effect on every connection instantly"** unless specifically tested across HTTP, WebSocket, tokens, and tasks on all nodes.

### 18.4. Session timeout vs. heartbeats/polling

Last-request timestamps can be refreshed by AJAX polling/heartbeats, making an abandoned tab appear "active" and causing surprises during LRU eviction. Configure idle timeout/absolute lifetime per the threat model, distinguishing `session idle` from `business user activity`. Do not extend TTLs indefinitely just because the frontend polls `/health` or background endpoints.

When using Spring Session Redis, verify TTLs, cleanup, session expiration events, and data-index refresh. Monitoring should detect **drift between registry counts and session store counts** rather than logging only "last login success."

## 19. Observability, security logging, and audit

To operate session limits safely, emit at least these events:

| Event | Safe log data to record | Never log |
| --- | --- | --- |
| `SESSION_REGISTERED` | pseudonymized account key, auth flow, policy limit, timestamp, request ID. | Raw session ID, cookie value, password, access token. |
| `SESSION_LIMIT_EXCEEDED` | policy name, count before/during event, evict/reject action. | List of cookie IDs, unverified sensitive device names. |
| `SESSION_EVICTED` | reason enum, account pseudonym, source flow, node. | Another user's session ID or detailed IP exposed in UI. |
| `SESSION_REVOKED_BY_OWNER` | actor/target ownership verified boolean, policy, timestamp. | Reset/recovery tokens, OAuth `state` contents. |
| `SESSION_EXPIRED_IDLE` | TTL/timeout type, store type, node. | Raw `Set-Cookie`/`Cookie` or stack traces containing credentials. |
| `SESSION_REGISTRY_ERROR` | repository/operation, error class, fail-open/closed status. | Redis secrets, connection strings with passwords. |

Measure **aggregated metrics**, avoiding metric labels keyed by session ID or user ID to prevent unbounded cardinality:

- `security_session_active_count` by application/tenant bucket.
- `security_session_limit_rejections_total` by policy/flow.
- `security_session_evictions_total` by reason.
- `security_session_registry_lookup_errors_total` and latency.
- `security_session_revoke_failures_total`.
- `security_session_count_drift` from reconciliation tests/ops when available.

These names are **application-defined metric suggestions**, not emitted automatically by Spring Security/Actuator. Applications must instrument intentionally rather than assuming an empty dashboard means zero session evictions occurred.

### 19.1. Security notifications to users

When a new session or replaced session is detected:

1. Send notifications **without cookie/session IDs**.
2. Provide sufficient context: time, approximate browser type, "new sign-in" or "previous session ended."
3. If the user does not recognize it, direct them to the first-party sign-in/password change/MFA page and session revocation.
4. Never embed a "revoke all" action via an un-CSRF-protected GET request or long-lived high-privilege token link.
5. Rate-limit alerts to prevent attackers from causing notification storms via repeated logins/evictions.

### 19.2. Audit events are not "absolute forensic proof"

A User-Agent can be spoofed; IPs change behind NAT/VPN; last-access timestamps have lag. If the product displays "Windows device in city X," state clearly that this is only an **estimate**. If the organization has no geolocation need, do not collect it merely to populate a session management page.

## 20. Account protection regression test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| S01 | Limit 1, first login A | A authenticated, registry counts one session. |
| S02 | Limit 1, B logs in with same principal, evict policy | B authenticated, A expired/invalidated per stack. |
| S03 | After S02, A sends new protected GET | A no longer authenticated; appropriate expired-session UX. |
| S04 | After S02, B GET protected | B remains authenticated. |
| S05 | Limit 1, B logs in, prevent policy | B rejected; A remains authenticated. |
| S06 | Limit 2, login A and B | Both active. |
| S07 | Limit 2, C logs in, evict policy | Only sessions per LRU selection expire; at most two active. |
| S08 | Limit 2, C logs in, prevent policy | C blocked; A/B remain active. |
| S09 | Two tabs sharing browser cookie A | Do not automatically count as two sessions. |
| S10 | Two independent browser contexts | Separate session IDs/registry records. |
| S11 | GET `/login` or `/csrf` creates anonymous session | Not counted by default as an authenticated session. |
| S12 | Session fixation A-guest -> B-auth | Registry does not retain two authenticated sessions from A->B rotation. |
| S13 | Custom `UserDetails` with stable equality | Same account is limited across logins. |
| S14 | `UserDetails` using object identity (negative test) | Detects false multiple principals / session cap bypass. |
| S15 | Tenant A and B share username | Not counted together if policy is per tenant+account. |
| S16 | Servlet session destroyed event/logout | `SessionRegistryImpl` cleans record; slot freed. |
| S17 | Browser closed without logout, session store not yet timed out | Registry may still count session until TTL/event; recovery works. |
| S18 | A hits idle timeout | New login not blocked by ghost session after proper cleanup. |
| S19 | A sends continuous heartbeats | Analyzes LRU/TTL against real request activity, not assuming absolute idleness. |
| S20 | Servlet HTML `expiredUrl` | Browser A sees clear guidance page; APIs do not receive unexpected HTML. |
| S21 | Servlet JSON `expiredSessionStrategy` | Returns `SESSION_REPLACED` code + `no-store`, no credential leakage. |
| S22 | Reactive 6.3+ `SessionLimit.of(1)` | Limit handler runs after real form login. |
| S23 | Reactive prevent handler | B blocked; A retains privilege. |
| S24 | Reactive custom success handler | Concurrent handlers are not accidentally skipped. |
| S25 | Reactive custom `SessionLimit` by role | 1/3/unlimited policies computed from trusted `Authentication`. |
| S26 | Custom Servlet authentication filter | `SessionAuthenticationStrategy` and context persistence invoked. |
| S27 | OAuth2 login on RP | RP registry counts session accurately; does not assume IdP logged out. |
| S28 | Invalid OAuth2 callback state/PKCE | Login fails closed; no authenticated session registered. |
| S29 | Stateless JWT resource server | Cookie session registry not treated as JWT revocation. |
| S30 | Spring Session backed registry nodes 1/2 | Node 2 sees sessions from node 1 and enforces limit. |
| S31 | Two racing logins on one account across two nodes | Measures oversubscription and meets atomicity policy. |
| S32 | Redis/session registry outage | Fail-open/fail-closed per approved policy with alert/audit. |
| S33 | Revoke own other session | Only session belonging to current principal revoked, with CSRF/step-up. |
| S34 | Revoke another user's session via forged handle | Rejected even if handle is guessed/known. |
| S35 | Revoke all after password change | Server-side sessions revoked; old browser cookie cannot restore `Authentication`. |
| S36 | Long-running task/WebSocket after session revoke | Behavior complies with transaction/message-boundary policy. |
| S37 | User holds mobile session A and web session B | Counted accurately as two sessions if both stateful and sharing registry scope. |
| S38 | Lost device under prevent-new policy | Verified recovery flow exists; user not locked out indefinitely. |
| S39 | Anonymous caller attempts to list sessions | No account/device enumeration leakage. |
| S40 | Session/cookie ID appears in CI/debug logs | Redaction test catches and prevents credential exposure. |

**Do not run all 40 cases against a single cookie jar, test account, and registry** and assume stability. Cases changing policy must use **separate test contexts/profiles**, distinct fixture user IDs, session store cleanup, and distributed tests only when at least two real backend nodes exist.

## 21. Troubleshooting: session limits not working

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| B logs in successfully but A is not expired | DSL not enabled, different principal key, custom success handler skips registration, isolated per-node registries. | Inspect matched security chain, auth flow, registry bean, and registered sessions after login. |
| B rejected despite only one browser tab | Browser never logged out and server still holds session; stale registry ghost record, anonymous/account principal confusion. | Inspect active sessions/TTL, event publisher, and recovery. |
| Opening another Chrome tab does not raise count | Two tabs share one cookie jar. | Use Incognito/Firefox/separate context for concurrency tests. |
| B logs into node 2 and misses A on node 1 | Per-node `SessionRegistryImpl`/`InMemoryReactiveSessionRegistry`. | Use stack-appropriate Spring Session backed registry and test via LB. |
| Simultaneous A/B logins exceed limit | Check-then-register race / replication lag. | Multi-node stress tests; atomic coordination if hard limit is required. |
| Still shows "device limit reached" after logout | Missing session destroyed event, registry not cleaned up, stale principal index. | Check `HttpSessionEventPublisher` or session store expiry events/index. |
| App repeatedly logs user out on a single machine | Session ID rotated too often, misconfigured reverse proxy/cookie scope, session store not persisting, auth success handler re-running. | Inspect cookie name/scope, `SecurityContext` persistence, login events, registry. |
| `maxSessionsPreventsLogin(true)` fails to block custom login | Custom filter/controller does not invoke `SessionAuthenticationStrategy`. | Wire strategy, request cache, fixation, and registry properly; test real login. |
| WebFlux `maximumSessions` fails to compile | Spring Security older than 6.3 or wrong `SessionLimit` package. | Check BOM, import `org.springframework.security.web.server.authentication.SessionLimit`. |
| WebFlux PreventLogin handler not found | Shortened class name copied from prose or older version. | Import `PreventLoginServerMaximumSessionsExceededHandler` from `web.server.authentication`. |
| Spring Session backed registry missing principal | `FindByIndexNameSessionRepository` missing index or inconsistent principal key. | Inspect server-side index/security context; never trust query params. |
| Calling `getAllPrincipals()` on `SpringSessionBackedSessionRegistry` fails | Method is unsupported. | Avoid enumeration dependency; build a separate management index. |
| Reactive sessions not actually revoked | `Mono` not composed/subscribed by framework; store record undeleted. | Return the publisher; use appropriate registry + `WebSessionStore` APIs. |
| WebSocket still receives messages after A expired | Realtime connection is not automatically closed by HTTP session limits. | Check authorization at message/action boundaries and trigger disconnect. |
| Login rejected after password change | Password update did not invalidate sessions; prevent policy keeps old slot occupied. | Revoke sessions with step-up before allowing new login. |
| OAuth2 logs back in immediately after RP session A expires | IdP SSO cookie still valid. | Design OIDC logout/back-channel; do not assume RP clears IdP sessions. |
| API receives `302`/HTML instead of JSON when A is replaced | Servlet `expiredUrl` is intended for browsers. | Use `expiredSessionStrategy` API and test content type/status. |
| Session ID A/B appears in logs | HTTP header logging, exception bodies, or CI dumps. | Redact `Cookie`/`Set-Cookie`, never log raw IDs, avoid per-user metric labels. |

### 21.1. Systematic debugging order

1. **Verify authentication flow**: form login, OAuth2, custom filter, Basic, remember-me, or stateless JWT?
2. **Inspect two cookie jars**: do sessions A and B truly have distinct IDs and rotate after login?
3. **Check principal key**: are accountId/tenant and `equals/hashCode` stable?
4. **Confirm security DSL applies** to the exact `SecurityFilterChain`/`SecurityWebFilterChain` handling the login request.
5. **Inspect registry/store**: active count, expired flag, session TTL, cleanup events, and node scope.
6. **Check handler response**: evict or reject, expired URL/JSON, how users are notified and recover?
7. **Check distributed concurrency**: can two simultaneous logins bypass a hard limit; is Redis outage/failover handled per policy?
8. **Check complementary defenses**: CSRF, session fixation, MFA, authorization, cookie flags, CORS/SSO.

Never start by disabling CSRF, flushing all Redis session keys, or removing `HttpOnly` from cookies: those actions **do not fix the registry model** and can introduce new vulnerabilities.

## 22. Hands-on labs from basic to production-like

**Context:** build an account management app with `GET /account` for authenticated users only, `POST /login`, and `POST /logout` via Spring Security; CSRF enabled and session cookies configured with `Secure; HttpOnly; SameSite=Lax` over HTTPS.

### Lab 1 — Prove two tabs are not two sessions

1. Log in using a regular Chrome profile and open another tab to `/account`.
2. Observe the **same session cookie** automatically sent by the browser when scope matches.
3. Open an Incognito window or Firefox with a separate cookie jar and sign in to the same account.
4. Compare the registry count in a test service, **without logging raw cookie values**.

**Pass criteria:** two tabs sharing a jar normally constitute one authenticated session; only a new context with separate cookies counts as another session.

### Lab 2 — Servlet allowing new login, evicting old session

1. Declare `HttpSessionEventPublisher` and `SessionRegistryImpl` in **one test application context**.
2. Enable `maximumSessions(1)`, `expiredUrl("/session-expired")`, `csrf`, and `formLogin`.
3. Log in A and B using two independent contexts.
4. `GET /account` from B is authenticated; A is handled as expired on a new request.
5. Log out B, ensuring session state is revoked and the registry is cleaned up.

**Pass criteria:** A loses access after B logs in; B retains access; notifications contain no IDs/passwords.

### Lab 3 — Servlet blocking new logins

1. Switch to a separate context configuring `maxSessionsPreventsLogin(true)`.
2. Log in A successfully.
3. Login B with the same account is rejected; A can still access `/account`.
4. Via a **verified** management mechanism or after A logs out/times out, confirm B can log in.
5. Simulate the user losing device A; test recovery via step-up without support reading their cookie.

**Pass criteria:** the policy does not lock out the account indefinitely, nor allow anonymous users to arbitrarily revoke another user's sessions.

### Lab 4 — Spring Session Redis/JDBC Servlet

1. Replace `SessionRegistryImpl` with `SpringSessionBackedSessionRegistry` backed by a repository supporting principal indexing.
2. Run **two backend nodes** sharing a session store, with a test load balancer able to route to specific nodes.
3. A logs in via node 1, B logs in via node 2, and verify policy from both nodes.
4. Log out/time out on node 1 and verify node 2 frees the slot.
5. Intentionally run simultaneous A/B logins repeatedly; measure races and evaluate store implementation guarantees.

**Pass criteria:** limits apply across nodes, index/TTL issues are caught, and `getAllPrincipals()` is not used for arbitrary enumeration.

### Lab 5 — WebFlux 6.3+ allowing new login, evicting old

1. Use `ServerHttpSecurity.sessionManagement().concurrentSessions(...)` with `SessionLimit.of(1)`.
2. Use `InMemoryReactiveSessionRegistry` for single-node tests.
3. Write a `StepVerifier` test for the registry, then run **real form logins** from two `WebTestClient` cookie jars/Playwright contexts.
4. Verify A is invalidated when B logs in per the default handler.
5. Verify `Mono` pipelines in custom handlers/revocation are properly composed with no `block()` on the event loop.

**Pass criteria:** both unit tests and browser/integration tests pass without equating `mutateWith(mockUser())` to real login.

### Lab 6 — WebFlux blocking new logins and per-user limits

1. Run a separate profile with `PreventLoginServerMaximumSessionsExceededHandler`.
2. Test that B cannot log in while A remains active.
3. Replace `SessionLimit.of(1)` with a function per roles/tenants according to protection requirements.
4. Test principals with different usernames sharing the same internal account ID (if multiple identities exist) and verify limits cannot be bypassed.
5. If using Spring Session Reactive, replace the in-memory registry with `SpringSessionBackedReactiveSessionRegistry` and repeat two-node testing.

**Pass criteria:** limits rely on trusted `Authentication`, not client-controlled cookies/roles.

### Lab 7 — Password change, device revocation, and alerts

1. User has sessions A/B, changes password, and completes step-up authentication.
2. Revoke all sessions per policy (optionally excluding the current session if product allows).
3. Attempt to replay A/B from two independent clients: neither retains privilege.
4. Test a user attempting to revoke another account's session using a forged management handle.
5. Verify audit/metrics **log no credentials** and alert emails omit raw IDs.

**Pass criteria:** ownership/CSRF/step-up/rate limiting hold; old cookies cannot resurrect `Authentication`.

### Lab 8 — OAuth2, realtime, and failure injection

1. Log in via OIDC Authorization Code Flow and confirm the **RP** session is counted by the registry.
2. Log in a second time B causing A to expire, while verifying the SSO session at the IdP **may still exist**; define a dedicated logout policy.
3. Open a WebSocket on A, log in B, then send a sensitive message; verify message-boundary rules block A from acting outside policy.
4. Simulate registry/store unavailability and confirm fail-open/fail-closed matches the organization's decision.
5. Deliberately trigger concurrent login races on one account, measure consistency, and confirm no privilege escalation.

**Pass criteria:** gaps outside default limits are explicitly identified without claiming "`maxSessions` already revokes JWTs, IdPs, and WebSockets."

### Self-assessment

1. Why do two tabs in the same browser profile usually remain a single session?
2. Why does `maximumSessions(1)` fail to stop an attacker from replaying the **same stolen session cookie A**?
3. How does `maxSessionsPreventsLogin(true)` differ from the default regarding **displaced users** and **login lockout risk**?
4. In what scenario does `SessionRegistryImpl` need `HttpSessionEventPublisher`? Why does multi-node Spring Session still require a shared registry?
5. How can principal `equals/hashCode` allow session limits to be bypassed?
6. Why is `SpringSessionBackedSessionRegistry.getAllPrincipals()` unsuitable for building an enumeration dashboard?
7. Why does Reactive require `SessionLimit.of(1)` and `ReactiveSessionRegistry` rather than Servlet `HttpSecurity`?
8. In WebFlux, why might a custom authentication success handler bypass concurrent session control?
9. Why does OAuth2 logout at the RP not automatically log out the IdP SSO session?
10. Why does marking a session expired not necessarily terminate WebSockets and in-flight requests immediately?
11. If Redis loses connectivity, is fail-open or fail-closed a security decision or purely a technical one?
12. How does race testing across two pods differ from MockMvc testing inside one JVM?

## 23. Pre-production checklist

| Acceptance question | Evidence required |
| --- | --- |
| Are per-user/tenant limit policies finalized by security/product? | Policy docs, use cases, exception rules, and UX specs. |
| Are all primary authentication mechanisms subject to the limit? | Login tests for form/OAuth2/custom login/remember-me if used. |
| Are two independent sessions created properly? | Two cookie jars, not two tabs in one cookie jar. |
| Do Servlet session events and principal equality work? | Logout/timeout tests and accurate registry counts. |
| Does the Reactive version support the concurrency DSL and right handler? | BOM/Javadoc and compile tests on the target version. |
| Does the multi-node registry have a shared view? | Login/expire tests across 2+ replicas and indexed session store. |
| Do hard limits have atomic guarantees if required? | Load/race tests and transaction/coordination strategy. |
| Are cookie flags, HTTPS, SameSite, Path/Domain valid? | Real `Set-Cookie` browser/network responses through gateway. |
| Are session fixation, CSRF, and authz still active? | Rejected on bad CSRF/authz; session ID A has no B privilege. |
| Do password resets and revoke-all handle out-of-session tokens? | Separate tests for sessions + OAuth/refresh tokens if used. |
| Does a lost device have a recovery path? | E2E test with step-up and auditing. |
| Are WebSocket/async/IdP covered per policy scope? | Integration tests beyond HTTP sessions. |
| Are limit hits and registry failures observable? | Metrics, alerts, and failure injection. |
| Are raw IDs/credentials absent from logs? | Redaction tests across app, proxy, APM, and CI. |

If any row lacks evidence, the truthful conclusion is **"unverified,"** not "protected" merely because the DSL contains `maximumSessions`.

## 24. Summary

- **Concurrent session limits count authenticated sessions by principal**, not tabs, request counts, IPs, or devices with absolute reliability.
- There are two policies: **allow new login and evict least recently used**, or **block new login and keep old session**. The choice must weigh UX, denial-of-service, and recovery.
- **Servlet:** `HttpSecurity.sessionManagement().maximumSessions(N)`; `maxSessionsPreventsLogin(true)` to block logins; `HttpSessionEventPublisher` and `SessionRegistry` track lifecycle. `SessionRegistryImpl` is in-memory.
- **Reactive WebFlux 6.3+:** `ServerHttpSecurity.sessionManagement().concurrentSessions(...maximumSessions(SessionLimit.of(N)))`; `ReactiveSessionRegistry`/`InMemoryReactiveSessionRegistry`; `PreventLoginServerMaximumSessionsExceededHandler` to block new logins.
- **Multi-node:** Spring Session offers `SpringSessionBackedSessionRegistry` and `SpringSessionBackedReactiveSessionRegistry`; requires an indexed repository, stable principal keys, cleanup testing, and race testing. A shared session store **does not automatically make an in-memory registry shared**.
- **Custom login and OAuth2:** verify the right authentication success handlers/strategies participate in the registry. RP session limits **do not automatically revoke IdP sessions**; JWT/WebSocket/async require separate policies.
- **Account protection spans the full lifecycle:** session fixation protection, `Secure`/`HttpOnly`/`SameSite`, HTTPS, CSRF, authorization, timeouts, MFA, revocation, and auditing. A single-session limit **does not block an attacker replaying the stolen session ID itself**.
- **Layered testing:** MockMvc/WebTestClient with real logins, `StepVerifier` for the registry, two-cookie-jar browsers, multi-node Redis/JDBC, and failure/race tests. Never use `@WithMockUser` as proof of concurrency control.
- **Responsible operations:** never log session IDs; never lock users out over lost devices; send alerts without disclosing other sessions' sensitive account data.

## Official references

- [Spring Security — Servlet Authentication Persistence and Session Management (Concurrent Sessions Control)](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Reactive Concurrent Sessions Control (Spring Security 6.3+)](https://docs.spring.io/spring-security/reference/reactive/authentication/concurrent-sessions-control.html)
- [Spring Security — SessionManagementConfigurer.ConcurrencyControlConfigurer API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.ConcurrencyControlConfigurer.html)
- [Spring Security — ConcurrentSessionControlAuthenticationStrategy API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/ConcurrentSessionControlAuthenticationStrategy.html)
- [Spring Security — SessionRegistry and SessionRegistryImpl APIs](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionRegistryImpl.html)
- [Spring Security — HttpSessionEventPublisher API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/session/HttpSessionEventPublisher.html)
- [Spring Security — Reactive SessionLimit API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/SessionLimit.html)
- [Spring Security — ReactiveSessionRegistry API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/ReactiveSessionRegistry.html)
- [Spring Security — PreventLoginServerMaximumSessionsExceededHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/PreventLoginServerMaximumSessionsExceededHandler.html)
- [Spring Security — ReactiveSessionInformation API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/ReactiveSessionInformation.html)
- [Spring Session — Common Configurations, ReactiveSessionRegistry integration](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Session — SpringSessionBackedSessionRegistry API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html)
- [Spring Session — SpringSessionBackedReactiveSessionRegistry API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedReactiveSessionRegistry.html)
- [Spring Session — FindByIndexNameSessionRepository API and Principal Index](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session — Spring Boot with Redis](https://docs.spring.io/spring-session/reference/guides/boot-redis.html)
- [Spring Security — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — FAQ: Session Management and browser windows](https://docs.spring.io/spring-security/reference/servlet/appendix/faq.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
