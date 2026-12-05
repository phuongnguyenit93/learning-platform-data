# Trust Boundaries When Multiple Applications Can Read and Modify the Same Session

Spring Session allows multiple instances or multiple applications to share a session store such as Redis or JDBC. When applications receive the same session ID and access the same session record, they can read or modify attributes written by another application. This technical capability does not automatically create a valid security boundary: any application that can read the session can access another application's data, and a compromised application can modify or revoke state trusted by the remaining application.

Before sharing sessions, verify whether the applications truly belong to the same trust domain. If you only need single sign-on across multiple applications, OpenID Connect or an SSO protocol typically establishes cleaner boundaries than letting every application read and modify the same session store. If session sharing is mandatory, you must align cookies, namespaces, attribute schemas, serializers, timeouts, datastore access permissions, concurrent update rules, and logout behavior.

## 1. Sharing a Session Means Sharing Read and Write Access to State

A server-side session typically holds `SecurityContext`, the principal or user reference, workflow state, preferences, and temporary data. When applications A and B use the same session ID and the same repository, both can access the same session state according to the repository permissions.

For example, application A writes:

```java
session.setAttribute("checkout.currentStep", "PAYMENT");
session.setAttribute("checkout.cartId", "CART-204");
```

Application B can read those values if it restores the right session and its serializer understands the data types. However, if B has write access to the same session, it can also modify or remove them:

```java
session.removeAttribute("checkout.currentStep");
session.setAttribute("checkout.currentStep", "CONFIRMED");
```

Therefore, sharing a session store is equivalent to sharing a mutable state area. Attribute prefixes only prevent name collisions; they are not an authorization mechanism. One application can read or write another application's keys if it has read/write access to the session containing those keys.

## 2. Distinguishing Infrastructure Sharing from Session Sharing

Two applications can share the same Redis cluster or the same database while keeping separate sessions. What matters is keeping the repository namespace, tables, and cookies isolated.

| Model | Physical store | Namespace/table | Cookie | Level of sharing |
|---|---|---|---|---|
| Shared infrastructure, separate sessions | Shared Redis/database | Different | Separate name or path | Do not read the same session by default |
| Shared session store | Shared Redis/database | Same namespace or same tables/session schema | Same cookie name, matching domain and path | Applications can restore the same session |
| SSO via OIDC | Can use separate stores | Separate per application | Separate session cookie per application | Share identity via tokens/protocol, not session records |

For example, A uses the `app-a:session` namespace and B uses `app-b:session`; both applications can connect to Redis without sessions appearing in each other's repository. If both configure the same namespace, the same session ID resolution, and compatible serializers, they can access the same session data.

Do not treat sharing a Redis host or database as sufficient reason to share sessions. Choosing separate namespaces and cookies is usually safer when applications have different lifecycles, operations teams, or trust levels.

## 3. Technical Conditions for Two Applications to Restore the Same Session

For applications A and B to restore the same session, at least the following elements must be compatible:

1. **Session ID:** both read the same value from a cookie or header.
2. **Cookie scope:** cookie name, domain, and path allow the browser to send the ID to both applications.
3. **Repository:** both connect to the same session store and the same namespace/table.
4. **Schema:** metadata fields and attributes have structures understood by both.
5. **Serializer:** data written by A can be safely deserialized by B, and vice versa if B writes.
6. **Timeout:** both sides agree on inactivity timeout and expiration semantics.
7. **Security policy:** both sides know which attributes are trusted data, who has permission to mutate them, and how revocation works.

If the cookie is sent to B while B uses a different namespace, B will not find the session. Depending on the request flow, B may treat the request as having no session and create a new one; that is not SSO. If the namespace matches but serializers are incompatible, B may hit deserialization errors or ignore unreadable data.

## 4. Intentionally Configuring Shared Redis Sessions

Example of two Servlet applications sharing a Redis namespace and session cookie:

```java
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "company:shared-session",
        maxInactiveIntervalInSeconds = 1800)
class SharedSessionConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("COMPANY_SESSION");
        serializer.setCookieDomain("example.com");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

If both A and B use this same configuration, the same Redis deployment, and the same serializer/schema, the `COMPANY_SESSION` cookie can carry the same session ID to both subdomains under `example.com`.

This configuration illustrates a Servlet application. Different Spring Session versions may offer different annotations/properties or customizers; verify the API for your exact version. Never register two repository creation mechanisms in the same application. With JDBC, both applications must use the same schema/table and compatible SQL; two separate tables will not automatically share sessions.

Do not expand the cookie domain to `example.com` if the subdomains do not share the same trust level. A broad cookie domain causes the browser to send the session ID to more hosts. A weak or compromised subdomain expands the attack surface for the shared credential.

## 5. The Session ID Cookie Is a Bearer Credential

The cookie typically contains only a random session ID, not the full attributes. Nevertheless, the session ID is a bearer credential: any party holding a valid ID can attempt to use that session.

When sharing sessions across subdomains, evaluate:

- `Secure`: send the cookie only over HTTPS.
- `HttpOnly`: restrict JavaScript from reading the cookie, though it does not stop compromised scripts from issuing requests on the user's behalf.
- `SameSite`: choose according to navigation/SSO flows. `Lax` usually fits many web applications; `None` should only be used when cookies are genuinely needed in cross-site contexts and must be paired with `Secure`.
- `Domain`: restrict hosts receiving the cookie. A parent domain expands sharing to subdomains.
- `Path`: restrict paths receiving the cookie; `/` shares across the whole application on the host.
- `Max-Age`/`Expires`: controls how long the browser retains the cookie; does not replace server-side session timeout.

`SameSite` is not an authorization mechanism between same-site applications and does not replace CSRF protection. CORS also does not turn a cookie into a per-application credential; CORS primarily governs whether JavaScript can read cross-origin responses. If A and B share a cookie, each application still needs an appropriate CSRF policy for state-changing operations.

## 6. The Most Critical Trust Boundary: SecurityContext

Do not share `SecurityContext` between applications by default simply because they can read the same session. `SecurityContext` can contain `Authentication`, principal, authorities, and details tied to one application's Spring Security configuration.

For example, A authenticates a user with authority `ROLE_CUSTOMER`, while B has roles `ROLE_OPERATOR` and `ROLE_ADMIN`. If B trusts authorities saved by A as-is, a mapping bug or incompatible principal class could lead to incorrect privilege grants. B may also enforce different tenant, audience, or authentication strength rules than A.

Principles to apply:

- Each application enforces authorization independently for its own resources.
- Never treat an attribute like `authenticated=true` as proof of authentication.
- Do not accept a username or roles written by another application unless a trust mechanism has been established.
- Do not use a shared `SecurityContext` as an unspecified SSO protocol.
- If sharing authentication state, define issuer, subject, audience, lifetime, authorities/scopes, and revocation mechanisms.

In many architectures, a safer approach is OIDC: the identity provider authenticates the user; each application receives a token with the proper audience and scope, then constructs a local `Authentication`. Sessions for A and B remain independent.

## 7. Sharing Identity via OIDC Instead of Sharing the Entire Session

SSO does not require every application to read the same session record. With OpenID Connect:

1. The user visits application A and is redirected to the identity provider.
2. The identity provider authenticates the user and produces login results/tokens per protocol.
3. A receives a token with verified issuer, audience, subject, and expiration.
4. The user visits B; B also redirects to the identity provider.
5. The identity provider can use its own login session to complete SSO without prompting for credentials again.
6. B receives a token intended for B, verifies it independently, and creates a local session if needed.

Each application manages its own cookies and sessions. Tokens share structured identity with explicit audience/scope and expiration. This avoids granting application A read/write access to all of B's attributes.

OIDC does not automatically solve every global logout or revocation problem. You must choose front-channel/back-channel logout, token expiry, or introspection according to requirements. Still, it provides a clearer protocol than storing `SecurityContext` in a shared arbitrary session.

## 8. Define an Attribute Contract If Sharing Is Mandatory

If applications genuinely must exchange state via a session, define a shared schema. Each attribute should specify:

- Namespaced and versioned name.
- Stable data type.
- Write owner (writer) and allowed readers.
- Validation and authorization rules.
- Lifetime and behavior when missing/incompatible.
- Change rules during rolling deployments.

Example convention:

```text
identity.subject.v1
identity.tenant.v1
checkout.reference.v1
checkout.state.v1
preferences.locale.v1
```

Prefixes help prevent name collisions between applications A and B. Version suffixes enable controlled schema evolution. However, a prefix does not stop application B from writing `identity.subject.v1`; write control remains governed by repository permissions and application design.

Store small, stable data such as a verified user ID, tenant ID, or reference ID. Avoid storing ORM entities, objects holding services, requests/responses, lazy collections, or redundant personal data. When an application does not understand a new version, its behavior must be to reject or ignore the attribute per contract—never arbitrarily deserialize into a similar-looking class.

## 9. Serializers and Version Compatibility

Both applications must agree on the serialization format. If A uses Java native serialization and B uses a JSON converter, B cannot read bytes written by A by default. Even when both use Java serialization, class names, packages, `serialVersionUID`, dependencies, and classloaders must be compatible.

Measures to consider:

- Use small DTOs with a schema version and a type ID allowlist.
- Prefer explicit data formats with strict type checking and validation.
- Never enable broad polymorphic deserialization on session data.
- Never allow deserializing arbitrary classes simply because the session comes from a shared Redis instance.
- Test data written by A and read by B; written by B and read by A; and old/new versions running concurrently.
- Have a plan for incompatible attributes: safe ignoring, controlled migration, or requiring users to start a new session.

A compromised application can write malicious payloads into the session store if it has write access. Therefore, the serializer must treat data read from a shared store as requiring validation. Redis residing on an internal network does not make its payload unconditionally trustworthy.

## 10. Partitioning Datastore Access Permissions

When multiple applications share Redis, ACLs or network policies should restrict permissions to what is needed. However, if both use the same namespace and must read/write the same session keys, key-pattern-level Redis ACLs cannot distinguish write permissions per attribute inside a hash. Redis does not natively provide per-application field-level authorization inside a session hash.

This creates an important limitation: if A and B both need write access to the entire session key, a compromise of A can allow altering state that B trusts. Attribute prefixes do not fix that limitation.

Options:

- Use separate session stores per application and share identity via OIDC.
- Move shared data into an intermediary service/API with explicit authorization.
- If still sharing sessions, allow only applications within the same trust domain and grant minimal Redis permissions scoped to that exact namespace.
- Use separate Redis instances/services when strong isolation is required; do not treat Redis logical databases as a sufficient security boundary.
- Protect connections with TLS, dedicated secrets, ACLs, and network isolation.

With JDBC, you can use separate databases/schemas/tables and database principals per application. Still, if two applications must read/write the same session rows, SQL privileges may allow one application to alter the entire row and its attributes. Analyze table/row-level privileges and consider an intermediary API when fine-grained control is needed.

## 11. Separate Namespaces and Cookies for Non-Sharing Applications

If there is no need to share sessions, configure separate namespaces and cookies. For example:

```java
// Application A
@EnableRedisHttpSession(redisNamespace = "app-a:sessions")
class AppASessionConfiguration {
}

// Application B
@EnableRedisHttpSession(redisNamespace = "app-b:sessions")
class AppBSessionConfiguration {
}
```

And configure distinct cookie names such as `APP_A_SESSION` and `APP_B_SESSION` with appropriate paths. This illustrates the configuration; in Boot projects you can use properties/customizers instead of annotations. The goal is to avoid two applications accidentally reading the same session merely from sharing Redis and the default cookie name.

If two applications share a host under different context paths, the cookie path can help separate cookies. If two applications live on different subdomains, host-only cookies normally isolate them; only use a parent domain when sharing is genuinely required.

## 12. Timeout and Logout When Sharing Sessions

A shared session has a shared lifecycle. If A and B both update last-access time or timeout, activity in one application can keep the session alive longer than the other application expects. If business timeouts differ, a shared session is usually the wrong abstraction.

When A calls `invalidate()` or deletes the session via the repository, B will also fail to restore that session on new requests if both truly share the store/namespace. This may be desirable for global logout, or it may cause unintended disruption if B only meant to end a local workflow.

Define clearly:

- Does logout mean signing out of all applications or only the current application?
- Is timeout measured by activity in A, B, or both?
- Is one application allowed to delete a session created by another application?
- Are remember-me tokens shared, or does each application manage its own?
- When a user switches tenants or permissions, how do other applications learn about the change?

If timeout/logout requirements differ, separating sessions and using an identity provider or revocation service to coordinate is usually easier to control.

## 13. Concurrent Updates from Multiple Applications

Two applications can read the same snapshot concurrently, modify attributes, and save. For example, A updates `checkout.state` while B updates `preferences.locale`. If the repository writes all attributes from the stale snapshot, one write can overwrite the other's changes. If the repository only writes dirty attributes, distinct updates can coexist, yet conflicts on the same attribute can still be last-write-wins.

Do not assume `SaveMode.ON_SET_ATTRIBUTE`, `FlushMode.ON_SAVE`, or JDBC transactions provide a distributed lock over the whole session. Those modes control when and which attributes are written; they do not automatically make every read-modify-write sequence atomic.

To reduce conflicts:

- Each application writes only attributes it owns.
- Use prefixes and schema versions.
- Avoid having multiple applications mutate the same mutable object.
- Move business data with critical concurrent updates into dedicated tables/services using optimistic locking or transactions.
- Use versioning/ETags or compare-and-set at the business layer if overwrites must be detected.
- Write tests forcing the schedule A-read, B-read, A-save, B-save and inspect the final state.

For example, shopping carts, account balances, or payment statuses should not depend on a session attribute concurrently mutated by multiple applications without dedicated synchronization.

## 14. Cookie Scope and Applications Across Subdomains

For the browser to send the same session cookie to `app-a.example.com` and `app-b.example.com`, the cookie usually needs `Domain=example.com` and an appropriate path. A host-only cookie issued by `app-a.example.com` will not be sent to `app-b.example.com`.

Widening the cookie domain widens where the credential is sent. If a subdomain is managed by another team, hosts untrusted plugins, or faces takeover risk, a shared cookie increases incident impact. `HttpOnly` reduces cookie reading via JavaScript, but does not stop a host from receiving valid cookies and making requests.

If applications live on completely different domains, the browser cannot send one shared-domain cookie to both. Never try to copy session IDs via query strings or URLs. Use an OIDC redirect/token flow or a signed credential exchange with explicit audience instead.

## 15. CSRF and Cross-Application Requests

When the same cookie is sent to multiple applications, each application can receive requests carrying the session ID without needing JavaScript on that origin to read the response. Therefore, CSRF must still be evaluated independently in each application.

- Keep CSRF protection enabled for cookie-authenticated state-changing requests.
- Do not rely on `SameSite=Lax` as the sole defense.
- Do not use GET requests to mutate data or perform logout.
- Check Origin/Referer per appropriate policy, without replacing CSRF tokens where required by the framework.
- Ensure CSRF tokens are not improperly shared or mis-verified across applications with different boundaries.
- Verify CORS independently; CORS is not a mechanism to stop browsers from sending cookies.

If A and B share the same site on different subdomains, requests may still be considered same-site by browser definitions. `SameSite` does not create isolation between two same-site applications.

## 16. Do Not Allow One Application to Escalate Privileges in Another

A dangerous design flaw occurs when B trusts an attribute written by A, for example:

```java
session.setAttribute("isAdmin", true);
session.setAttribute("roles", List.of("ROLE_ADMIN"));
```

If B uses those values directly to grant privileges, application A effectively becomes a privilege grantor for B. This is only valid when A is a trusted authority, data is authenticated, and the authorization contract is explicitly designed.

Instead of trusting arbitrary boolean flags or role lists, each application should:

- Verify the principal itself via an identity provider or authorization service.
- Validate audience/tenant/scope appropriate for the application.
- Verify signatures and expiration of assertions/tokens if using an exchange mechanism.
- Never use session values as the sole proof for sensitive operations.
- Enforce permissions on the specific resource at execution time.

A shared session store is not a trust broker. Redis/JDBC only stores bytes and metadata; it does not verify which application wrote an attribute or whether the user is authorized to use that value.

## 17. Events, Session Deletion, and Cross-Application Effects

When one application deletes a session via the Spring Session repository, the other application will not restore that session on new requests if both share the same store. However, event listeners inside each JVM do not necessarily receive the same application event merely because the repository matches.

With Redis, some repositories can use Pub/Sub and keyspace notifications to propagate session creation, deletion, or expiration events. You must configure notifications properly, check topology, and understand that Pub/Sub/keyspace notifications are not durable event logs. With JDBC, application events may be published only within the process executing the operation depending on implementation; do not assume other nodes automatically receive them.

If B needs to close WebSockets or clean up resources when A logs out, use an intentional broadcast mechanism or have B check session/revocation state. Listeners should be idempotent because duplicate deliveries can occur. New requests must rely on repository state, never assuming an event is guaranteed to arrive.

## 18. When Should Sessions Be Separated Instead of Shared?

Keep sessions separate if any of the following conditions apply:

- Applications belong to teams or organizations with different trust levels.
- One application may be deployed or operated by a third party.
- Applications have different permissions, tenants, or login lifecycles.
- Serializers, principal classes, or framework versions are incompatible.
- One application should not have permission to alter another application's state.
- Timeout or logout policies differ.
- Impact must be isolated if one application is compromised.

In these cases, use separate session stores and cookies; share identity via OIDC/SAML or a controlled identity API. If a subset of business data must be shared, build a dedicated API/service returning only authorized fields instead of granting read access to the entire session.

## 19. Testing Trust Boundaries Between Two Applications

An integration test suite should verify both intentional sharing and mandatory isolation:

1. **Namespace isolation:** A and B use different namespaces; verify A's session is not restored by B despite sharing a Redis host.
2. **Cookie isolation:** check name/domain/path so the browser does not unintentionally send A's session cookie to B.
3. **Shared session:** if shared, A creates a session; B restores the exact same ID and reads only attributes belonging to the contract.
4. **Attribute ownership:** B does not write or delete keys owned by A per application rules.
5. **Schema compatibility:** A writes the current version; B reads; B writes; A reads; verify rolling versions.
6. **Serialization rejection:** payloads with disallowed type IDs or classes must be safely rejected.
7. **SecurityContext boundary:** logging into A does not automatically grant admin privileges in B without a valid assertion/authority.
8. **Logout:** A invalidates the session; new requests to B with the old ID are unauthenticated.
9. **Concurrent writes:** force A and B to read then write different attributes and the same attribute; verify invariants.
10. **Expiration:** verify whether activity in one application extends the shared session, and confirm behavior matches policy.
11. **CSRF:** state-changing requests to each application require valid tokens/checks.
12. **Event propagation:** if cross-node cleanup is needed, verify events propagate and listeners are idempotent; simulate an offline subscriber.

Run tests with two real application contexts backed by Testcontainers Redis/JDBC and real HTTP cookies. Tests using only mock repositories do not verify cookie scope, serializers, key namespaces, or datastore permissions.

## 20. Troubleshooting Common Issues

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| B always creates a new session despite receiving cookie from A | Differing cookie domain/path/name or Redis namespace | Inspect `Set-Cookie`, request cookies, namespace, and repository |
| B reads session but deserialization fails | Incompatible serializer or DTO/class | Compare converters, class versions, and attribute schemas |
| Logging into A makes B treat user as authenticated | `SecurityContext` shared without defining trust boundary | Check repository and B's authentication/authorization policies |
| A updates attribute yet B sees stale data | Snapshot cache, flush timing, or B loaded before A saved | Re-read with a fresh request, inspect SaveMode/FlushMode |
| A logs out yet WebSocket in B stays active | Event not broadcast or B does not track connections by session | Check event transport, registry, and revocation checks |
| Session extended by activity in another application | Both applications share inactivity timeout/last-access semantics | Align shared timeout or separate sessions |
| Cookie sent to unintended subdomain | Cookie domain too broad | Narrow Domain/Path, separate cookies, and review subdomain trust |
| One application writes roles causing another to grant access | Trusting unauthenticated attributes | Use an identity/authorization service and audience-scoped assertions |

When investigating, record application/node, namespace, operation type, and correlation ID. Never log raw session IDs, cookies, `SecurityContext` payloads, or intact tokens. Use aggregated metrics and masked identifiers to avoid creating another sensitive data store inside logs.

## 21. Decision and Implementation Workflow

1. Clarify whether the goal is sharing identity, sharing a few data items, or truly sharing the entire session.
2. If only SSO is needed, prefer OIDC and separate sessions per application.
3. If session sharing is needed, confirm the applications belong to the same trust domain and have clear operational ownership.
4. Configure the same repository, namespace, cookie name/domain/path, serializer, and timeout.
5. Define an attribute contract with prefix, version, writer, reader, validation, and retention.
6. Never share `SecurityContext` or authorities implicitly; define issuer/audience/scope and revocation mechanisms.
7. Restrict Redis/JDBC permissions; understand that key/table-level ACLs do not necessarily isolate individual attributes within the same session.
8. Test CSRF, cookie scope, logout, expiration, concurrent writes, and rolling compatibility.
9. Monitor deserialization errors, session misses, session sizes, cleanup, and cross-application logout behavior.
10. Maintain a plan to split namespaces/sessions if application trust levels or lifecycles diverge.

## 22. Official Documentation References

APIs and configurations vary by Spring Session, Spring Security, and Spring Data Redis version. When implementing, consult the documentation for the exact release line in use:

- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — HttpSession integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)

Sharing sessions across multiple applications is a trust boundary decision, not merely configuring the same Redis and cookies. When sharing a namespace and session ID, each application can affect the state read by the other. Prefer separate sessions and protocol-based SSO when only identity needs to be shared. If sharing is mandatory, specify the attribute contract, secure the datastore, limit privileges, validate `SecurityContext`, handle concurrent writes, and test logout/expiration across every application before going to production.
