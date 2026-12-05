# Choosing Session Separation When Applications Have Different Lifecycles or Security Requirements

Multiple applications in the same organization may need to recognize the same user, yet that does not mean they should share a single `HttpSession`. A storefront application, admin portal, partner portal, and support system can have very different login lifetimes, sensitivity levels, access permissions, and release cycles. Sharing the entire session delivers a seamless login experience, yet also tightly couples applications across cookies, serializers, schemas, timeouts, logout, and security configurations.

Spring Session enables storing sessions in a shared store such as Redis or JDBC, allowing multiple instances or applications to access the same state when they share cookie identifiers, repository namespaces/schemas, and compatible data formats. However, technical capability does not automatically decide that sharing is the right choice. When applications have differing lifecycles or security requirements, it is usually better to share identity via an SSO mechanism while keeping separate local sessions per application.

## 1. Distinguishing Identity Sharing from Session Sharing

Two concepts are frequently confused:

| Concept | What is shared | Goal |
|---|---|---|
| HTTP session sharing | Same session ID and same `HttpSession` data | Applications access the same server-side state |
| SSO (Single Sign-On) | Authentication proof or identity issued by an IdP | User logs in once and accesses multiple applications |
| Business data sharing | Profiles, carts, orders, or permissions from APIs/databases | Applications consume shared business data |
| Cookie sharing | Browser sends one cookie to multiple matching hosts/paths | Transport a session identifier or token within cookie scope |

SSO does not require applications to share a session ID. In the common model, an Identity Provider (IdP) authenticates the user; each application receives the authentication result, creates its own session, and issues its own cookie. When the user opens another application, that application redirects to the IdP; the IdP can recognize the user is already signed in and return the result without prompting for a password again.

Direct session sharing makes applications depend on the same session data structure. SSO shares identity via protocol and lets each application manage its own session, timeout, local permissions, and deployment lifecycle.

## 2. When Should You Share Spring Session?

Session sharing can make sense when applications are genuinely parts of the same product, sit within the same trust boundary, and require the same session state.

For example:
- A web application split into multiple modules or deployments sharing the same session contract version.
- Two internal applications with the same owning team, authentication policy, and upgrade cycle.
- An application split into Servlet frontend/backend components needing to maintain a single HTTP session under a tested design.
- Multiple instances of the same application needing to share sessions when a load balancer routes requests to another node.

Essential conditions:
- Shared trust in the session datastore and the same operations team.
- Same cookie name, domain, path, and session ID resolution.
- Same Redis namespace or JDBC schema/table.
- Same serializer, classpath, and attribute contract.
- Same handling for timeout, logout, session fixation, and revocation.
- Same security policy for all attributes readable across applications.

If an application cannot satisfy these conditions, session sharing turns local differences into cross-application failures.

## 3. When Should You Separate Sessions?

Consider separating sessions when applications differ in one or more of the following ways:

| Difference | Why separate |
|---|---|
| Different idle timeouts | One application could extend or prematurely expire the other application's session |
| Different sensitivity levels | Admin sessions should not depend on cookies from a public-facing site |
| Different permissions and principals | One application may misinterpret or over-grant privileges from a shared `SecurityContext` |
| Different release cycles | Serializer or DTO changes in one application can break the other application's sessions |
| Different operations teams | Redis/JDBC incidents or configuration changes on one side impact the other |
| Different audit requirements | Sessions must be recorded, revoked, and investigated per application |
| Different tenants or data regions | Prevent session leakage across tenants, environments, or systems |
| Different security regulations | May require separate cookies, encryption keys, ACLs, or retention |

For example, an admin portal may require a 10-minute idle timeout, multi-factor authentication, and immediate session revocation when an employee leaves. A customer storefront might use a 30-minute timeout and a different login flow. Sharing a single session record creates conflicts between those two timeout and authentication policies.

Separating sessions does not prevent an SSO user experience. It simply places separate session boundaries after identity has been established.

## 4. Layers to Align If Sharing Sessions

For two applications to truly share a session, multiple layers must stay synchronized:

1. **Cookie resolver:** the browser must send the same session identifier to both applications.
2. **Session repository:** both applications must look up the same record by ID.
3. **Namespace/schema:** Redis keys or JDBC tables must match.
4. **Serializer:** attribute data must decode compatibly.
5. **Session attributes:** both applications must agree on meaning and data types.
6. **Timeout:** all parties must share compatible expiration policies.
7. **Security context:** principal, `Authentication`, and authorities must share semantics.
8. **Lifecycle events:** logout, expiration, and session ID rotation must have expected effects on both sides.

Matching the cookie name alone is insufficient. If two applications use different Redis namespaces, the same cookie resolves to two separate sessions or fails lookup altogether. Conversely, accidentally sharing a namespace and cookie can allow one application to unexpectedly read the other's session data.

## 5. Cookie Scope Determines Where the Browser Sends the Session ID

Cookies are bounded by domain, path, secure context, and other attributes. With a default host-only cookie, the cookie is sent only to the host that created it. If `Domain=example.com` is set, the cookie can be sent to matching subdomains such as `app.example.com` and `admin.example.com`.

Example Spring Session cookie configuration:

```java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("ORGSESSION");
    serializer.setDomainName("example.com");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

This configuration illustrates a cookie shared across subdomains of `example.com`. Only use a parent domain if all subdomains lie within the same trust boundary. A weak or takeover-vulnerable subdomain could receive the shared session cookie.

There is no need to share a cookie domain merely because applications belong to the same organization. Host-only cookies and SSO redirects generally provide safer boundaries.

## 6. Cookie Name, Path, and Cross-Application Collisions

Cookies are distinguished by at least name, domain, and path. If two applications both issue cookies with the same name, domain, and path, the browser may send multiple values with the same name or overwrite cookies unpredictably.

For example:
- Application A issues cookie `SESSION` for path `/`.
- Application B also issues cookie `SESSION` for path `/`.
- Both use domain `example.com`.

In that situation, the browser cookie jar can hold conflicting cookies between the two applications. The server may read the wrong ID or handle cookies unexpectedly.

When separating sessions, use distinct cookie names such as `APPASESSION` and `ADMINSESSION`. Use the `__Host-` prefix where appropriate: the cookie must set `Secure`, `Path=/`, and omit `Domain`, binding it strictly to the issuing host. This is useful for narrowing cookie scope, provided each application has its own host and HTTPS.

The `Path` attribute helps limit which request paths receive the cookie, yet is not a strong enough security boundary between applications on the same host. Do not rely on different paths as the sole mechanism to isolate sessions.

## 7. SameSite, Secure, HttpOnly, and CSRF

A session cookie is a bearer credential: anyone holding a valid session ID can attempt to use that session. Protect the cookie with:

- `Secure`: transmit only over HTTPS.
- `HttpOnly`: client-side JavaScript cannot read the cookie directly.
- `SameSite`: governs certain scenarios where the browser sends cookies on cross-site navigations/requests.
- Domain/Path: restricts which hosts and paths receive the cookie.
- Sufficiently random session IDs containing no predictable user data.

`SameSite=Lax` usually fits many web applications; `Strict` further restricts cross-site cookie transmission, though it can impact external navigation flows; `None` permits cookies in cross-site contexts and requires `Secure` in modern browsers.

`SameSite` does not replace CSRF protection. Applications using cookie sessions must still configure CSRF tokens and origin checks according to an appropriate model. CORS also does not expand cookie domains: CORS controls JavaScript response reading and cross-origin credential sending per browser policy, without causing host-only cookies to be automatically shared across domains.

## 8. Separating Redis Namespaces per Application

Spring Session Redis allows configuring a namespace. If two applications share a Redis cluster yet require separate sessions, use distinct namespaces.

Example with Spring Boot:

```yaml
spring:
  session:
    store-type: redis
    redis:
      namespace: app-a:sessions
```

Application B uses a different namespace:

```yaml
spring:
  session:
    store-type: redis
    redis:
      namespace: admin:sessions
```

With explicit Java configuration, `@EnableRedisHttpSession` or its indexed variant accepts a namespace attribute per your version's API. Verify property names and annotations against your actual dependencies; do not mix auto-configuration with explicit annotations if both register repositories.

Namespaces separate keyspaces, yet do not automatically create independent access control. If security isolation is needed, configure appropriate Redis ACLs/credentials restricting key patterns and network access. Two namespaces accessed under one Redis user without ACL restrictions still share read/write permissions.

## 9. Separating JDBC Schemas, Tables, and DataSources

With Spring Session JDBC, two applications can share a database server while using separate tables/schemas.

For example:
- Application A uses schema `APP_A` or table `APP_A_SESSION`.
- Application B uses schema `ADMIN` or table `ADMIN_SESSION`.

Spring Session JDBC supports table-name configuration and can use a dedicated `DataSource`. If an application has multiple `DataSource` beans, `@SpringSessionDataSource` can designate the connection source for Spring Session. Configure migrations, runtime permissions, and queries to target the exact schema/table.

Separating tables while sharing a DB account with schema-wide access creates only a logical boundary. When isolation is needed, use separate DB roles with least-privilege access to each application's session tables. For highly sensitive applications, consider separate databases or clusters.

## 10. Do Not Share `SecurityContext` Unconditionally

Spring Security saves `SecurityContext` into the session via `HttpSessionSecurityContextRepository`. When two applications share a session, the second application can read the `SPRING_SECURITY_CONTEXT` attribute.

This is only safe when both applications share identical understanding of:
- Principal class and principal identifier.
- `Authentication` implementation.
- Authorities and role semantics.
- Authentication assurance level, such as whether MFA was completed.
- Tenant, organization, and data scope.
- Serializers and required modules.
- Revocation, re-authentication, and session fixation policies.

An admin application should not trust an `Authentication` created for a customer application unless it verifies the corresponding authentication level and permissions. The same username may carry completely different privileges in the two applications.

Typically, each application should construct its local `SecurityContext` from IdP-issued assertions/tokens and enforce its own authorization. Do not share the `SecurityContext` object merely to avoid re-implementing login.

## 11. Timeout Differences Cause Conflicts

Spring Session stores `maxInactiveInterval` inside the session. When the same session record is accessed by multiple applications, each application can read or update timeout settings according to its own configuration.

For example:
- Application A wants a 15-minute idle timeout.
- Application B wants a 2-hour idle timeout.
- A and B share one session ID and one repository record.

A request to B can refresh `lastAccessedTime` or overwrite the interval with B's policy. That can keep a session alive longer than A intended. Conversely, A can expire B's session sooner than required.

Cookie `Max-Age` or `Expires` governs browser cookie lifetime; it does not replace server-side idle timeout. Absolute login lifetime is also a separate policy, usually requiring storing the initial authentication timestamp and checking it explicitly.

If timeouts differ, separating sessions is the simpler and easier-to-verify option. SSO can maintain a separate session at the IdP while each application enforces its own local idle timeout.

## 12. Local Logout vs. System-Wide Logout

When two applications share the exact same session ID and repository record, one application invalidating the session causes the other application to lose the session as well. This becomes a full-session logout even if the user only clicked logout in one application.

If each application keeps its own session, logging out of A only deletes A's session. For system-wide logout, use an SSO logout mechanism or back-channel/front-channel logout so the IdP notifies relying parties to revoke local sessions.

Distinguish:
- **Local logout:** ends one application's session.
- **IdP logout:** ends the login session at the Identity Provider.
- **Global logout:** revokes related local sessions across multiple applications per protocol and policy.
- **Token revocation:** invalidates tokens or refresh tokens according to IdP/resource server capabilities.

Do not assume deleting a cookie on one host deletes cookies on every host or invalidates the server-side session record. Logout must clear/revoke server-side state and cookies appropriately for each application.

## 13. SSO with Separate Local Sessions per Application

An architecture that usually fits better when lifecycles differ:

```mermaid
flowchart TB
    U["Browser"] --> A["Application A"]
    U --> B["Application B"]
    A -->|"Redirect / OIDC"| IDP["Identity Provider"]
    B -->|"Redirect / OIDC"| IDP
    IDP -->|"Authentication result"| A
    IDP -->|"Authentication result"| B
    A --> SA[("Session store A")]
    B --> SB[("Session store B")]
```

Flow:
1. User accesses application A.
2. A redirects to the IdP if no local session exists.
3. The IdP authenticates the user and returns an authorization response.
4. A validates the response, maps the principal/claims, and creates session A.
5. User accesses B.
6. B redirects to the IdP; if the IdP session is still valid, the user does not have to re-enter credentials.
7. B validates the response and creates session B with its own timeout/permissions.

OIDC Authorization Code Flow with PKCE is a common choice for browsers/public clients and modern applications. For server-side web apps/BFFs, confidential clients can use appropriate client authentication. Every application must verify issuer, audience/client, signature, state, nonce, and redirect URI per protocol.

Do not share the IdP's session cookie directly with applications. The IdP keeps its cookie on its own domain; applications receive authentication results via redirects and create local sessions.

## 14. Different Cookie Domains or Applications on Different Domains

If applications live on `app-a.example.com` and `admin.example.com`, A's host-only cookie is not automatically sent to B. You could set `Domain` to the parent domain, but doing so widens the cookie to matching subdomains and expands the trust boundary.

If applications sit on two different registrable domains, such as `shop.example` and `admin.example.net`, browsers will not allow a standard first-party cookie to be shared across both domains. Third-party cookies are also restricted by browser policies and should not serve as the foundation for SSO.

Use redirects to an IdP on its own domain to establish identity and local sessions per domain. Never pass session IDs in query strings or URL fragments to "share" across domains; URLs appear in browser history, logs, referrers, and analytics.

## 15. CORS Is Not a Session-Sharing Mechanism

A frontend at `https://portal.example.com` can call an API at `https://api.example.com`. This is a cross-origin request, though it may be same-site depending on scheme and registrable domain. For the browser to send cookies, the frontend must configure credentials properly, and the server must return `Access-Control-Allow-Credentials: true` and specify the exact origin rather than a wildcard.

Even then, requests carry cookies only if domain/path/SameSite/Secure permit it. CORS does not change a cookie's Domain or Path, does not share a session repository, and does not verify user permissions.

When using cross-origin cookie credentials:
- Never combine `Access-Control-Allow-Origin: *` with credentials.
- Allowlist only necessary origins.
- Enforce CSRF protection.
- Configure cookies properly with SameSite and HTTPS.
- Verify `Origin` or anti-CSRF checks on sensitive endpoints.

If the API belongs to another application with a separate trust boundary, consider audience-scoped tokens or a BFF instead of broadly sharing session cookies.

## 16. BFFs and Gateways Can Narrow Cookie Scope

A Backend-for-Frontend (BFF) can hold the session cookie at a dedicated frontend/backend host. The BFF authenticates the user, stores tokens server-side, and calls downstream APIs using appropriate credentials.

Advantages:
- The browser only needs one host-only cookie to the BFF.
- API access tokens do not have to be stored in JavaScript/browser storage.
- Each backend service maintains its own authorization.
- Services do not need to share `HttpSession`.
- The BFF can manage refresh tokens and logout under a centralized policy.

A gateway can validate tokens and forward identity claims to services, yet should never treat a client-supplied header as trusted identity. The gateway must strip forged external headers and inject verified claims over trusted connections.

A BFF does not eliminate CSRF when the browser uses cookies. It also does not replace service-side authorization for sensitive data operations.

## 17. Share a Subset of Data Instead of the Entire Session

Sometimes applications only need a few shared pieces of state, such as locale, cart ID, or onboarding progress. There is no need to share the whole `HttpSession`.

Options:
- Store business data in a shared service/API.
- Use a profile service to provide user preferences.
- Store carts in a cart service keyed by user ID.
- Use token claims for stable, non-sensitive identity attributes.
- Use messages/events to synchronize state that does not require synchronous reads.
- Use a separately namespaced and TTL-scoped cache for shared data.

Keep local sessions small, holding reference IDs and temporary interaction state. This reduces serializer and lifecycle coupling between applications. Business data requiring transactions or auditing belongs in an authoritative domain service/database.

Do not periodically replicate all of session A into session B. Copying creates stale state and complicates logout, revocation, and concurrent updates.

## 18. If Session Sharing Is Still Needed: Create a Shared Contract

When session sharing is an intentional requirement, define a versioned session contract:

```java
public record SharedUserContext(
        int schemaVersion,
        String subject,
        String tenantId,
        List<String> applicationScopes,
        Instant authenticatedAt,
        Instant mfaAuthenticatedAt
) implements Serializable {
}
```

The contract should:
- Contain few fields and stable data types.
- Exclude JPA entities, request objects, or dependency-specific objects.
- Include `schemaVersion` and compatibility rules.
- Distinguish identity, authentication level, and per-application permissions.
- Exclude raw credentials or refresh tokens unless explicitly required.
- Enforce serializer allowlists and deserialization constraints.
- Be versioned alongside rolling deployments.

Namespace session attribute names, such as `appA.userContext` and `appB.workflow`, to avoid key collisions. Attribute namespacing only reduces naming conflicts; it does not establish a security boundary if both applications can read the whole session.

## 19. Configure Compatible Serializers and Classpaths

When sharing Redis/JDBC sessions, both applications must be able to read data written by the other. With Java Serialization, classes, packages, `serialVersionUID`, and object graphs must remain compatible. With JSON, both sides must use matching type IDs, schemas, and Jackson modules.

One application updating a principal class can break session deserialization in the other application. One application adding a class to its allowlist before the other application has that class can also cause failures.

Before sharing:
1. List all session attributes written by each application.
2. Identify the concrete Java types and serializers.
3. Verify every application can deserialize valid payloads.
4. Use logical type IDs and versioned DTOs if using polymorphic JSON.
5. Test rolling deployments with old and new versions running concurrently.
6. Plan revocation/migration of old sessions when schemas change.

If two applications release independently, maintaining a shared serialization contract can cost more than using SSO and local sessions.

## 20. Isolate Session Store Access Permissions

Sharing a Redis cluster does not mandate sharing the same access permissions. You can separate:
- Redis namespaces/key prefixes.
- ACL users and key patterns.
- Credentials/secrets.
- Network policies.
- Databases/schemas/tables.
- DataSources and connection pools.
- Encryption keys if applications encrypt payloads at the application layer.

With JDBC, app A's runtime account should only hold privileges on A's session tables; app B's account only on B's session tables. A migration user can hold separate DDL rights while runtime users hold only required read/write rights.

With Redis, ACLs must restrict key patterns and permitted commands. Separate namespaces sharing a single credential with `~*` permission provide no real isolation.

If applications differ in sensitivity, consider separate stores or clusters to isolate blast radius, capacity, and maintenance windows.

## 21. Session ID Rotation, Fixation, and Cross-Application Logout

A session ID is a bearer credential. When users log in, Spring Security must protect against session fixation by rotating the ID using an appropriate strategy. If two applications share a session, understand how ID rotation on one side affects the other.

Scenarios:
- App A rotates the ID after login; App B holds the old cookie.
- App A invalidates the session; App B still has an open socket or in-flight request.
- App B updates an attribute and overwrites state just modified by A.
- One application uses a different cookie resolver or cookie name.
- One application executes a local logout that actually deletes the shared session record.

With shared sessions, these operations must be treated as global changes to the session. If each application must be able to log out independently, use separate sessions. If global logout is required, use SSO logout and revocation mechanisms designed for multiple applications.

## 22. Testing the Share-vs.-Separate Decision

An integration test suite should verify the chosen boundaries.

**If sharing sessions:**
1. Log in through application A.
2. Send the cookie to B in a same-domain test environment.
3. Verify B resolves the same session record.
4. Verify B reads only permitted attributes.
5. Update an attribute in A and read it in B.
6. Log out or invalidate in A and verify B exhibits the expected behavior.
7. Test timeouts when the two applications have differing configurations.
8. Test serializers and rolling deployments.

**If separating sessions and using SSO:**
1. Log in at A via the IdP.
2. Verify A creates its own cookie/session.
3. Open B and verify redirecting to the IdP does not re-prompt while the IdP session is active.
4. Verify B creates a local session ID distinct from A's.
5. Perform local logout at A and verify B keeps working per policy.
6. Perform IdP/global logout and verify local sessions are revoked per protocol.
7. Test cookie domain, SameSite, CSRF, and CORS.

Use browser integration tests or `WebTestClient`/`MockMvc` suited to each application. Tests mocking only `SessionRepository` do not prove the browser sends cookies with the right domain/path or that CORS/SameSite behave properly.

## 23. Decision Workflow

Use the following questions:

1. Do both applications share the same owner and trust boundary?
2. Do they need the same server-side session state, or only to know the same identity?
3. Are idle timeout and absolute lifetime identical?
4. Should logging out of one application terminate the session in the other?
5. Can both applications keep serializers, principals, and schemas aligned across every release?
6. Does the cookie domain need to extend to another subdomain?
7. If one application is compromised, is it acceptable for it to read the other application's sessions?
8. Are audit, MFA, or permission revocation requirements different?
9. Can OIDC/SAML or a BFF share identity while keeping sessions separate?
10. Is the operational cost of maintaining a shared session contract lower than the benefit gained?

If answers diverge on timeouts, logout, trust boundaries, or serializers, favor separating sessions. If only a seamless login experience is needed, favor SSO.

## 24. Selection Matrix

| Scenario | Recommended option | Reason |
|---|---|---|
| Multiple replicas of the same application | Shared Spring Session repository | Same contract and lifecycle |
| Two modules of one product, same trust boundary | Can share sessions | Only when cookies, schemas, timeouts, and logout align |
| Customer storefront and admin portal | Separate sessions + SSO | Different permissions, MFA, and timeouts |
| Applications on two different domains | Separate sessions + IdP | First-party cookies cannot be shared across domains |
| Two teams releasing independently | Separate sessions + SSO/API | Avoids serializer and schema coupling |
| Need to share cart or profile | Use a shared data service | Shares business data instead of the entire session |
| Need global logout | SSO logout + local session revocation | Revokes per application via protocol |
| Applications with differing sensitivity levels | Separate stores, namespaces, and cookies | Reduces blast radius and cross-access risk |

## 25. Secure Implementation Checklist

- Decide explicitly between sharing sessions vs. sharing only identity.
- If sharing, confirm a shared trust boundary and operational owner.
- Align cookie name, domain, path, `Secure`, `HttpOnly`, and `SameSite`.
- Do not widen the cookie domain to all subdomains unless required.
- Use separate cookie names and namespaces when separating applications.
- Explicitly configure Redis namespaces or JDBC schemas/tables.
- Scope credentials and ACLs per application.
- Keep serializers, principals, and schemas compatible if sharing.
- Do not share `SecurityContext` if permission semantics differ.
- Establish unified rules for timeout, absolute lifetime, and logout.
- Never treat CORS as a session-sharing or session-protection mechanism.
- Enforce CSRF protection for cookie-based authentication.
- Prefer OIDC/SAML SSO when applications have different lifecycles.
- Test browser cookie behavior, login, logout, timeout, and rolling deployments.
- Maintain procedures for session revocation and store failure handling.

Spring Session allows multiple applications to share a session repository, yet sharing is only appropriate when they share a trust boundary, data contract, and lifecycle policy. When applications differ in timeouts, permissions, MFA, logout, serializers, or operations teams, keep sessions separate and share identity via SSO. This approach preserves a seamless login experience while letting each application control cookies, `SecurityContext`, timeouts, and session revocation according to its own requirements.
