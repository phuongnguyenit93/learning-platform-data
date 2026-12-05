# Shared Datastore Does Not Automatically Mean Shared Session or Shared Login

Two Spring applications can connect to the same Redis server, use the same JDBC cluster, or even share the same database/schema while still not sharing sessions and not automatically logging users in across each other. Sharing infrastructure only means that the two applications can access the same storage service. To actually read the same session, they must also agree on the key/table scope, the session ID sent by the browser, the cookie name/domain/path, the data format, and how the session is interpreted. To mutually recognize an authenticated user, Spring Security in each application must also restore and trust the same `SecurityContext`/principal contract.

These are independent layers: datastore, session repository, HTTP session cookie, session object, and authentication state. Sharing Redis does not automatically share cookies across two hosts; sharing a cookie name does not make two repositories look up the same key; and sharing a session ID does not guarantee that the second application understands the serialized authentication data. Conversely, if you intentionally share all of these layers, the session ID becomes a credential usable across multiple applications, widening the blast radius of a security vulnerability.

In `SPRING_SESSION`, this lesson helps distinguish infrastructure sharing from session sharing and SSO, identify the technical prerequisites when intentionally sharing sessions, and choose the right integration approach for multiple independent applications.

## 1. Five Layers to Distinguish

| Layer | Question to answer | Example |
|---|---|---|
| Datastore | Do the applications connect to the same storage service? | Same Redis cluster or same PostgreSQL server |
| Repository/keyspace | Do they read and write the same session data region? | Same Redis namespace/key prefix or same JDBC session tables/schema |
| Browser cookie | Does the browser send the same session ID to both applications? | Matching cookie name, domain, path, and SameSite policy |
| Session contract | Do both applications deserialize and understand the same session attributes? | Same serializer, data types, version, and attribute names |
| Authentication contract | Does the second application restore and accept the same identity? | Compatible `SecurityContextRepository`, principal, and authorities |

Sharing at one layer does not automatically imply sharing at the next layer. You can visualize this as follows:

```mermaid
flowchart TD
    A[Two applications use the same Redis/JDBC] --> B{Same repository and key/table scope?}
    B -- No --> X[Independent sessions]
    B -- Yes --> C{Does the browser send the same session cookie?}
    C -- No --> Y[Cannot look up the same session via browser]
    C -- Yes --> D{Are serializer and session contract compatible?}
    D -- No --> Z[Read/deserialization error or differing semantics]
    D -- Yes --> E{Are SecurityContext and authentication contract compatible?}
    E -- No --> F[Can read session but do not share login state]
    E -- Yes --> G[Can share session and authentication state]
```

The diagram outlines the general conditions. Each application must still enforce authorization per resource; restoring the same `Authentication` does not grant access to every endpoint of every application.

## 2. Same Redis Server but Different Namespaces

Redis can serve multiple applications and multiple kinds of data. Spring Session Redis uses a namespace to create a separate key region for sessions. For example:

| Application | Redis endpoint | Namespace |
|---|---|---|
| `orders.example.com` | `redis.internal:6379` | `orders:session` |
| `billing.example.com` | `redis.internal:6379` | `billing:session` |

The two applications share the same Redis host/cluster, but their repositories look up keys with different prefixes. A session created by the Orders application will not be found by Billing through Billing's repository.

Example of separate configurations for the two applications:

```java
// In the Orders application
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "orders:session",
        maxInactiveIntervalInSeconds = 1800)
class OrdersSessionConfiguration {
}
```

```java
// In the Billing application
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "billing:session",
        maxInactiveIntervalInSeconds = 1800)
class BillingSessionConfiguration {
}
```

Two distinct namespaces are a sound way to isolate data. Both applications can still share the Redis cluster, ACL infrastructure, and operational procedures without sharing sessions.

If you intentionally want them to share sessions, both applications must use the same namespace and the same repository contract. Simply changing the namespace to an identical string is not enough: the cookie, session ID, serializer, and authentication state must also be compatible.

Do not share a namespace accidentally just because both applications keep the default value. Configure the namespace explicitly, name it after the application/session domain, and verify the actual configuration of each environment.

## 3. Same JDBC Database Does Not Necessarily Mean Same Session Tables

Two applications can connect to the same PostgreSQL/MySQL database while using different schemas or tables:

```text
database: platform
  schema orders:
    SPRING_SESSION
    SPRING_SESSION_ATTRIBUTES
  schema billing:
    SPRING_SESSION
    SPRING_SESSION_ATTRIBUTES
```

In this example, the two repositories read/write tables in different schemas, so their sessions remain independent. Having the same JDBC URL or the same database name does not mean they share session data.

With `JdbcIndexedSessionRepository`, you need to verify the actual configured schema/table, access permissions, primary key, indexes, and serializer. If two applications intentionally use the same session tables and the same session ID, they can read the same records provided the structure, data types, and mappings are compatible. However, sharing tables does not automatically create a shared authentication flow.

Do not arbitrarily modify the Spring Session schema directly to add tenant/application partitions. If you need to separate data, use a separate database/schema/table or a supported, tested repository mechanism. If you need sharing, there must be a clear operational and migration contract for both applications.

## 4. Cookies Determine Where the Browser Sends the Session ID

A session cookie typically holds the session ID. Cookies are sent by the browser according to their attributes, specifically:

- **Name:** the cookie name, for example `SESSION` or `JSESSIONID`.
- **Domain:** which hosts may receive the cookie. A host-only cookie is sent only to the host that set it; a cookie with `Domain=example.com` can be sent to matching subdomains.
- **Path:** the request path must match, for example `/orders` or `/`.
- **Secure:** sent only over HTTPS when enabled.
- **HttpOnly:** JavaScript cannot read the cookie directly.
- **SameSite:** controls cookie transmission in cross-site contexts.
- **Max-Age/Expires:** cookie lifetime in the browser; distinct from the session TTL in the repository.

Example of two applications:

```text
https://orders.example.com/
https://billing.example.com/
```

A host-only cookie created by `orders.example.com` is not automatically sent to `billing.example.com`, even though both hosts share a parent domain. For a cookie to be sent to both hosts, it needs an appropriate domain scope, such as `example.com`, and an appropriate path such as `/`. This widens the credential reception scope to subdomains under that domain, so only do this when those subdomains belong to the same trust boundary.

Two applications with the same cookie name but different domains/paths can still receive different cookies. Conversely, two cookies with the same name/domain/path can collide or overwrite each other if two independent applications issue their own session IDs. Do not use matching cookie names as a way to share sessions.

## 5. Shared Cookie Configuration When You Truly Want to Share Servlet Sessions

In the Servlet stack, Spring Session can configure cookies via `DefaultCookieSerializer`. Illustrative example for a session domain intentionally shared across applications within the same trust boundary:

```java
@Bean(name = "springSessionDefaultCookieSerializer")
DefaultCookieSerializer springSessionCookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("PLATFORM_SESSION");
    serializer.setCookiePath("/");
    serializer.setDomainName("example.com");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

Participating applications must agree on the cookie name, domain, path, and related attributes. `Secure=true` requires an HTTPS deployment. `SameSite=Lax` is usually appropriate for same-site applications across subdomains; if a cookie is truly needed in a cross-site context, `SameSite=None` requires `Secure=true` and is still subject to browser third-party cookie blocking policies.

This is a configuration example for Servlet session cookies. The bean name and API must match the project's Spring Session version. With WebFlux, use the corresponding cookie/session integration of the reactive stack; do not assume a Servlet serializer bean controls WebFlux cookies.

### 5.1. Same-Site Does Not Mean Same-Origin

The two subdomains `orders.example.com` and `billing.example.com` are different origins because their hostnames differ, but they are typically same-site under schemeful same-site rules when they share the same scheme and registrable domain. That affects SameSite cookies, but does not bypass CORS when JavaScript makes cross-origin API calls.

If the frontend at `orders.example.com` calls an API at `billing.example.com` using `fetch`, the client may need `credentials: "include"`; the server must allow the specific origin and enable credential support in CORS. You cannot use `Access-Control-Allow-Origin: *` with credentialed requests. CORS controls permission for JavaScript to read the response; it is not an authentication mechanism and does not replace CSRF protection.

### 5.2. A Broad Cookie Domain Increases Risk Exposure

A cookie with `Domain=example.com` is sent to all matching subdomains. If one subdomain is compromised, misconfigured, or operated by a third party, requests to that host can carry the session cookie. `HttpOnly` prevents JavaScript from reading the cookie, but does not prevent the subdomain's server from receiving the cookie in HTTP requests.

Only use a domain-wide session cookie when all subdomains receiving the cookie belong to the same trust boundary and are governed and protected to an equivalent standard. If applications have different owners or trust levels, prefer host-only cookies and SSO via an identity provider.

The `__Host-` cookie prefix requires `Secure`, `Path=/`, and no `Domain`, so it cannot be shared across subdomains. This is a good choice for host-only cookies when strict binding to a single host is needed; it is incompatible with a domain-wide shared cookie model.

## 6. Sharing a Cookie Is Still Not Enough to Share a Session

Suppose the browser sends the same cookie `PLATFORM_SESSION=abc...` to two applications. Each application extracts the cookie value and queries its own repository. If the repositories use different namespaces or different JDBC tables, they will look in two different data regions and will not find the same session.

To read the same session, you need at minimum:

1. The same session ID sent by the browser to both applications.
2. The same Redis namespace or the same JDBC session tables/schema per the repository contract.
3. The same repository type and compatible session creation/reading behavior.
4. The same serializer and compatible attribute data types.
5. The same timeout, expiration, and session lifecycle rules.
6. The same policy for session fixation, session ID rotation, and logout.

If one application uses Redis and the other uses JDBC, having the same cookie name will not help them find the same session. To use two different backends while sharing sessions, you need a custom-designed session synchronization/translation layer; Spring Session does not automatically synchronize two independent repositories.

## 7. Sharing a Session Does Not Guarantee Sharing a Login

A session object might contain only UI state, a shopping cart, or a saved request. Session-based login also requires authentication state that Spring Security can restore.

In the Servlet stack, `SecurityContext` is typically persisted via `SecurityContextRepository` into `HttpSession` when an application uses session-based authentication. For application B to restore the same login state, B needs:

- A session repository that reads the same session.
- A serializer capable of reading the `SecurityContext`, `Authentication`, principal, and authorities types.
- A Spring Security configuration that loads the context from the session.
- Understanding of the same principal contract, issuer/tenant, and authority interpretation.
- Not configuring stateless security or a non-persisting context repository if session-based login is expected.
- Compatible session fixation, logout, and context invalidation policies.

For example, application A stores a `SecurityContext` whose principal is `com.example.orders.UserPrincipal`, while application B lacks that class or has a different version of it. B may encounter deserialization errors, class incompatibility, or an inability to interpret authorities. Even if both read the object, differing role mappings can still result in different authorization outcomes.

Do not serialize complex principal implementations containing Hibernate entities, lazy proxies, passwords, or internal dependencies of one application and expect another application to understand them. If you genuinely share authentication state, define a small, stable principal contract without unnecessary secrets; version changes and test rolling deployments.

## 8. SessionCreationPolicy Can Prevent an Application from Using Sessions for Login

Spring Security provides `SessionCreationPolicy` to control `HttpSession` usage:

| Policy | General meaning |
|---|---|
| `ALWAYS` | Always create a session if one does not exist |
| `IF_REQUIRED` | Create a session when security needs it; commonly used for session-based web applications |
| `NEVER` | Do not create a session proactively, though an existing session may still be used |
| `STATELESS` | Security does not use `HttpSession` to store/restore `SecurityContext` |

If application A uses `IF_REQUIRED` and stores `SecurityContext` in the session, while application B uses `STATELESS`, B may still read some session attributes through other code, but Spring Security will not restore the login from the session. Therefore, "same repository" does not mean "same authentication behavior".

For bearer token APIs, `STATELESS` is usually an intentional choice. For web apps using form login and session cookies, `IF_REQUIRED` with a session-based `SecurityContextRepository` is more appropriate. Do not change the policy just to force two applications to share login if the authentication architecture was not designed for it.

## 9. Three Common Architectural Patterns

### 9.1. Shared Infrastructure, Separate Sessions

```mermaid
flowchart LR
    A[Orders application] --> R[(Redis shared cluster)]
    B[Billing application] --> R
    A -. namespace orders:session .-> R
    B -. namespace billing:session .-> R
```

Both applications share Redis, but use different namespaces and separate host-only cookies. This is usually a strong choice when applications are independent, released separately, and have different security boundaries.

Advantages:

- Isolates session lifecycles and access permissions.
- Logging out of one application does not accidentally delete the other application's session.
- Serializers or session attributes can be upgraded independently.
- Limits blast radius if one application is compromised.

Users can still have a single sign-on experience through SSO at an identity provider; each application creates its own local session after authentication.

### 9.2. Intentional Shared Session Domain

```mermaid
flowchart TD
    Browser[Browser with shared session cookie] --> A[Orders application]
    Browser --> B[Billing application]
    A --> R[(Shared Spring Session repository)]
    B --> R
    A --> S[Compatible SecurityContext contract]
    B --> S
```

The two applications are designed as parts of a single trust boundary, sharing the cookie, repository/keyspace, serializer, and authentication contract. This is true session sharing. Deployments, session fixation, logout, timeouts, schemas, and compatibility must be coordinated; a change in one application can render sessions unreadable by the other.

This model fits certain legacy systems or web modules governed as a unified product. It introduces tighter coupling and requires strict control over the subdomains receiving the cookie.

### 9.3. SSO via Identity Provider, Local Session per Application

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Orders application
    participant B as Billing application
    participant I as Identity Provider
    U->>A: Access Orders
    A->>I: OIDC Authorization Request
    I-->>U: Authenticate user
    U->>A: Authorization response
    A->>A: Create local session A
    U->>B: Access Billing
    B->>I: OIDC Authorization Request
    I-->>B: SSO session still valid
    I-->>B: Authorization response
    B->>B: Create local session B
```

Each application maintains its own session, while the identity provider authenticates the user centrally. Once the user has an active login session at the IdP, accessing another application can complete without re-entering a password, depending on IdP policy and flow.

This generally provides cleaner separation between identity and each application's session runtime. Local logout, IdP logout, and token revocation are distinct concepts; logout propagation must be designed according to OIDC/provider support.

## 10. Why Does SSO Not Require Sharing a Spring Session Repository?

SSO shares authentication results or identity via an identity protocol, typically OpenID Connect/OAuth 2.0. Each application can:

1. Redirect the browser to the identity provider.
2. Receive the authorization response over a protected flow.
3. Verify the issuer, audience, signature, state, nonce, and related conditions.
4. Create a local `Authentication` according to the application's mapping.
5. Create a local session in its own Spring Session repository.

Thus, a user can sign in once at the IdP level while Orders and Billing keep separate session IDs and session data. If the Orders session is deleted, the Billing session is not necessarily deleted; the application can re-authenticate with the IdP and obtain an SSO response if the IdP session remains valid.

Do not share session IDs or `SecurityContext` across applications just to achieve an SSO experience. Using a standard identity protocol allows each application to control permissions and session lifetimes independently.

## 11. Logout with Separate Sessions vs. Shared Sessions

The two models behave differently:

| Action | Separate sessions + SSO | Shared Spring Session |
|---|---|---|
| Logout from Orders | Deletes local Orders session | May delete the shared session, causing Billing to lose its session too |
| Logout from Billing | Deletes local Billing session | May invalidate the session that Orders is using |
| Logout at IdP | May affect subsequent authentication; propagation depends on OIDC/provider | Does not automatically delete all shared sessions unless logout propagation is integrated |
| Revoking a session ID | Affects only the application owning that session | Affects every application reading that session ID |
| Changing session schema | Can upgrade applications individually | Requires compatibility across all consumers simultaneously |

In the shared session model, logging out of one application can invalidate the session another application is actively using. If this is the desired behavior, it must be explicitly specified and tested. Otherwise, use separate session domains and SSO.

In the SSO model, logging out of one application usually deletes only the local session. To log out of all applications, you need front-channel/back-channel logout or a revocation mechanism supported by both the IdP and the applications. Do not claim "logout everywhere" merely because a local session was invalidated.

## 12. Session Fixation, Cookie Rotation, and Session ID

Spring Security includes session fixation protection to change the session ID or create a new session after successful authentication. If multiple applications share the same session domain, they must understand ID rotation behavior and how the browser receives the new cookie.

Scenarios to handle:

- The user logs in via application A and the session ID is rotated.
- The browser sends the new cookie to A and B according to domain/path.
- Application B must not continue using the old ID if the old session has been invalidated.
- If application B has an in-flight request, that request may hold an old session snapshot.
- Logging out from A may delete the shared session; B must treat subsequent requests as unauthenticated.

A session ID is a bearer credential. Do not put it in URLs, JSON, analytics, or logs. Use HTTPS, appropriate `Secure`, `HttpOnly`, `SameSite`, and restrict the cookie domain. Do not use a session ID as an integration token between backend services; service-to-service authentication requires its own mechanism.

## 13. Serializer and Session Attribute Contract

If multiple applications read the same session, the serializer is part of the integration contract. You must agree on:

- Serializer type (Java serialization, JSON, or another serializer).
- Representation of the principal, authorities, and session attributes.
- Attribute names and schema version.
- Handling missing classes or changed fields.
- Charset, date/time format, enum representation, and null semantics.
- Maximum size and permitted data types.

Do not store full entities, Hibernate proxies, request objects, servlet objects, or service objects directly in the session. Those types are tightly coupled to one application's implementation and are generally unsafe to serialize/share.

If you must share sessions, prefer small, stable, versioned DTOs. However, Spring Security's `SecurityContext` remains an object with its own contract; you cannot arbitrarily switch to JSON and assume Spring Security will restore it properly. You must configure compatible serializers/repositories and context contracts, and test logging in at A and restoring at B.

### 13.1. Rolling Deployment and Version Compatibility

When application A deploys a new version before B, sessions may be written with a new schema that B cannot yet read. Conversely, B may write an old field that A has removed.

The rollout strategy should include:

1. Making backward-compatible changes first: new consumers can read old data.
2. If needed, supporting reading both versions during the transition period.
3. Avoiding changing the serializer and principal class simultaneously without a migration plan.
4. Keeping compatibility for at least the maximum session TTL or having a plan to invalidate sessions.
5. Testing old app/new app concurrent reads and writes during a rolling deployment.

If compatibility cannot be maintained, you can proactively terminate old sessions and require users to log in again. This is usually safer than letting an application misread authentication data.

## 14. Authorization Still Belongs to Each Application

Even when two applications restore the same principal, each application still needs to make its own resource access decisions.

For example, a principal has authority `ROLE_USER` in the identity system. The Orders application may allow viewing the user's own orders; Billing may require an additional `BILLING_VIEW` permission. Do not infer Billing permissions from the fact that the user logged into Orders.

Principles:

- Verify the principal/tenant in each application.
- Map authorities according to the target application's policy.
- Do not trust roles or user IDs sent by the client in headers/body.
- Check ownership of each resource (IDOR/BOLA prevention).
- If using tokens from an IdP, verify issuer/audience/scope and do not accept a token intended for API A at API B if the audience does not match.
- Do not use session sharing as a service-to-service delegation mechanism.

Authentication answers "who is the caller"; authorization answers "what is that caller allowed to do in this application." Two applications can share authentication state while maintaining different authorization policies.

## 15. Security Risks When Sharing Sessions Across Subdomains

Sharing cookies across a parent domain increases the number of hosts receiving the session credential. Consider:

- Subdomain takeover or DNS/configuration errors.
- A weaker application becoming an entry point to the session of a more sensitive application.
- XSS in one application can make same-origin requests and exploit the session, even though an `HttpOnly` cookie prevents direct value reading.
- CSRF on any application using automatically sent cookies.
- Cookie tossing/cookie shadowing caused by multiple hosts issuing cookies with the same name under different domains/paths.
- Logout/rotation in one app affecting other apps.
- Overly broad Redis/JDBC permissions exposing sessions of multiple products.

Mitigation measures:

1. Only share cookies when applications share the same trust boundary and operational owner.
2. Restrict the cookie domain/path to the minimum needed by the architecture.
3. Enable HTTPS, `Secure`, `HttpOnly`, appropriate SameSite, and CSRF protection.
4. Use separate ACLs/databases/schemas and least-privilege datastore permissions.
5. Separate session namespaces per application if there is no genuine need to share.
6. Never return session IDs or serialized sessions in APIs.
7. Test logout, session fixation, and revocation across all consumers.

## 16. Configuring Two Applications with Separate Sessions Using Shared Redis

This is a common pattern when you want to save on infrastructure while preserving session boundaries. Both applications connect to the same Redis endpoint, but use separate namespaces and cookie names.

```java
// Orders
@Configuration
@EnableRedisHttpSession(redisNamespace = "orders:session")
class OrdersSessionConfiguration {
}
```

```java
// Billing
@Configuration
@EnableRedisHttpSession(redisNamespace = "billing:session")
class BillingSessionConfiguration {
}
```

Cookie serializers can also use different names:

```java
// In Orders
serializer.setCookieName("ORDERS_SESSION");
serializer.setCookiePath("/");
serializer.setUseHttpOnlyCookie(true);
serializer.setUseSecureCookie(true);
```

```java
// In Billing
serializer.setCookieName("BILLING_SESSION");
serializer.setCookiePath("/");
serializer.setUseHttpOnlyCookie(true);
serializer.setUseSecureCookie(true);
```

Make cookies host-only by omitting `Domain` configuration if subdomain sharing is not required. The two applications can still share the Redis cluster, while session IDs and session data remain independent. The examples only illustrate key properties; actual configuration must match your Spring Boot/Spring Session version and how the application registers beans.

## 17. Testing: Proving What Is Shared?

Do not merely verify that two applications point to the same Redis host. Write layer-by-layer integration tests:

| Test | How to run | Expected result when sessions are separate |
|---|---|---|
| Same datastore | Both A and B connect to the same Redis endpoint | Shared infrastructure, but not proof of shared sessions |
| Different namespaces | A creates a session; B looks up the same ID in its own namespace | B does not find A's session |
| Different cookies | Browser keeps separate cookies for A and B | Each app receives its own session ID |
| Host-only cookie | A is on a different subdomain from B | A's cookie is not sent to B |
| Different JDBC schemas | A/B use different schemas or tables | Sessions remain isolated despite sharing the database server |
| Local logout | Logout at A | B's session remains intact if repositories/cookies are separate |

If you intentionally build shared sessions, test additionally:

| Test | How to run | Result to verify |
|---|---|---|
| Shared repository | A creates a session, B reads the same session ID in the same namespace/table | B reads the exact session attributes |
| Shared cookie | Browser sends the matching cookie to A and B | Both receive the same ID; no cookie collision |
| Serializer compatibility | A writes, B deserializes; then B writes and A reads | Bidirectional compatibility with schema/version |
| Shared authentication | Log in at A, call auth-required endpoint at B | B restores the principal per the defined contract |
| Authorization isolation | Same principal calls endpoints at A and B | Each app still enforces its own policy |
| Session fixation | Log in/rotate ID at A then request B | B uses the new ID from the cookie and rejects the old session |
| Logout | Log out at A then call B | B handles the invalidated session according to policy |
| Concurrent requests | A and B update the session concurrently | Define semantics and handle lost updates |
| Rolling deploy | App A/B run two different versions | Session schema remains compatible during transition |
| Cookie security | Inspect Domain, Path, Secure, HttpOnly, SameSite | Browser sends cookie to intended hosts/sites and protects per policy |

Use browser automation or an HTTP client with a cookie jar to verify actual cookie behavior; use Redis/JDBC integration tests to verify the repository. Unit tests mocking `HttpSession` do not prove that the browser sends cookies or that two apps deserialize the same data.

## 18. Common Issues and Troubleshooting

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Two apps share Redis but do not see each other's sessions | Different namespaces or JDBC tables/schemas | Check key prefixes, repositories, and actual schemas/tables |
| Same cookie name, yet sessions remain separate | Different cookie domain/path or different repositories | Inspect browser cookie jar and repository scope |
| App B receives cookie but cannot find session | Cookie ID does not exist in B's keyspace/table | Align repositories only if sharing is intended; otherwise keep cookies separate |
| App B finds session but fails to deserialize | Incompatible serializer or principal/attribute classes | Standardize schema/serializer, migrate, or separate sessions |
| App B reads session but remains anonymous | `SecurityContext` not saved/restored or stateless policy | Check `SecurityContextRepository`, `SessionCreationPolicy`, and authentication flow |
| Login at A logs out B | A rotates/invalidates session or cookie collision | Clarify session domain, cookie name/path, and rotation strategy |
| Logout at A does not log out B as expected | Separate session repositories/cookies or missing logout propagation | If global logout is needed, design IdP logout/revocation or an explicit shared-session contract |
| Cookie sent to unintended subdomain | Domain scope too broad | Use host-only cookies or narrow domain/path |
| CORS request does not include cookie | Client does not send credentials or invalid CORS response | Use `credentials: include`, allow specific origin, and allow credentials |
| Cross-site cookie dropped by browser | SameSite/third-party cookie policy | Evaluate site boundaries, `SameSite=None; Secure`, and browser restrictions |
| Two apps overwrite session attributes | Same session updated concurrently or differing schemas | Minimize shared state, use versioning, and test concurrency |

## 19. Architecture Selection Process

Before sharing sessions across multiple applications, answer in order:

1. Is the goal to share Redis/JDBC to save on infrastructure, or do we truly need the same session ID and login state?
2. Do the applications share the same owner, trust boundary, security policy, and deployment lifecycle?
3. Can we use SSO via OIDC/identity provider so each application keeps its own local session?
4. If session sharing is mandatory, can repository/keyspace/table, cookie, serializer, principal, and `SecurityContext` be unified?
5. How will logout, session fixation, timeout, concurrent updates, and rolling deployments work?
6. Does the cookie domain/path expose credentials to untrusted hosts?
7. Can we revoke sessions and handle failures in one application without affecting the remaining applications?
8. Do we have end-to-end integration tests from the browser through both applications and the real datastore?

If you only need shared infrastructure, share Redis/JDBC while separating namespaces/schemas and cookies. If you need a single sign-on experience across independent applications, prefer an identity provider and SSO so each application maintains a local session. Only share Spring Session directly when the applications are designed as a unified session domain within the same trust boundary and accept coupling across cookies, serialization, security context, logout, and deployment.

Sharing a datastore is an infrastructure decision; sharing a session is a repository, cookie, and data decision; sharing a login is an identity and authentication contract decision. Keeping these three decisions distinct helps avoid the misconception that two applications using the same Redis or JDBC will automatically share each other's sessions. For most systems composed of multiple independent applications, SSO via an identity provider combined with separate local sessions typically provides clearer security boundaries and deployment independence than directly sharing session IDs and `SecurityContext`.
