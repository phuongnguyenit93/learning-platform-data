# Namespace, Repository, and Data Format Must Be Compatible When Intentionally Sharing

Two Spring applications can read the same HTTP session if they are configured to share a session store, the same namespace or database tables, the same attribute serialization mechanism, and the same mechanism for exchanging the session ID with the browser. Simply connecting to the same Redis server or the same database is not enough. If the namespace, schema/table, cookie, or serializer differs, the other application may fail to find the session, fail to read attributes, or read malformed data.

Sharing sessions between applications is an architectural decision with major security implications. Two applications reading the same session can see each other's attributes; logging out or invalidating from one application can invalidate the session in the other. Therefore, sharing must be intentional, technical configurations must be aligned, shared data must be minimized, and cross-version compatibility must be tested.

## 1. Conditions for Two Applications to Truly Share a Session

For application A to create a session and application B to restore that exact session, all of the following conditions must be met simultaneously:

1. The browser sends the same session ID to both applications. Cookie name, domain, path, Secure, and SameSite must allow requests to application B to carry the right cookie.
2. Both applications read the same datastore and the same session data region. With Redis, the namespace and Redis logical database/cluster must match; with JDBC, the database, schema, table name, and table structure must match.
3. The two repositories must be compatible in session model and how data is read/written. Using Redis on both sides with different repositories or key formats does not guarantee they can read each other's data.
4. Both applications must serialize/deserialize session attributes in a compatible format and understand the stored data types.
5. Timeout, persistence behavior, security context, and lifecycle rules must be aligned or have a clearly compatible design.

```mermaid
flowchart TD
    C[Browser holds SESSION cookie] --> A[Application A]
    C --> B[Application B]
    A --> RA[Session repository A]
    B --> RB[Session repository B]
    RA --> D[(Same namespace / schema / tables)]
    RB --> D
    D --> X[Session ID and attributes stored]
    X --> A
    X --> B
```

The cookie only carries the session ID; the session data lives in the repository. Both applications must agree on both the identifier and the server-side data. If you only share the cookie while using two separate repositories, application B receives the ID but cannot find the session. If you share the repository while the cookie is not sent to B, B does not know which session ID to load either.

## 2. Distinguishing Infrastructure Sharing from Session Sharing

Two applications connecting to the same Redis endpoint does not mean they share sessions. A Redis namespace can isolate each application's keyspace. Similarly, two applications connecting to the same database server while using different schemas or tables still store sessions independently.

| Configuration | Outcome |
| --- | --- |
| Same Redis server, different namespaces | Separate sessions |
| Same Redis server and same namespace, compatible serializer | Can share sessions if repository/key format are also compatible |
| Same database server, different database/schema/table | Separate sessions |
| Same database/schema/table and compatible repository | Can share sessions if cookie and serialization are also compatible |
| Same cookie name, separate repositories | B receives ID but has no corresponding session |
| Same repository, incompatible cookie path/domain | Browser does not send the same ID to both applications |

Do not share a namespace or table just to save resources. If the goal is merely to share a Redis cluster, configure a separate namespace for each application. Only match namespaces when you genuinely want two applications to manage the same set of sessions together.

## 3. Sharing Sessions via Redis Namespace

Spring Session Redis places session keys under a namespace. The namespace distinguishes one application's session data from another's within the same Redis instance. If two applications need to share the same sessions, they must use the same namespace, the same Redis database/cluster, and repositories with compatible key formats.

Example Spring Boot configuration for two applications intentionally sharing sessions:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD}
  session:
    timeout: 30m
    redis:
      namespace: company:shared-web-session
```

Applications A and B need the same `namespace`, Redis endpoint, database index, serializer, and repository settings that affect data structure. Property prefixes can vary by Spring Boot version; use the exact configuration metadata of the version you are running.

If each application uses its own namespace, such as `app-a:sessions` and `app-b:sessions`, sessions remain isolated despite sharing the same Redis server. That is usually the right choice when the two applications have independent logins or different security boundaries.

Do not read or write Spring Session's internal Redis keys directly to simulate sharing. Key structure, expiration keys, principal indexes, and serialization are implementation details that can change across versions. Use the repository API and test through real HTTP requests.

## 4. Sharing Sessions via JDBC Schema and Table Name

With Spring Session JDBC, applications need access to the same database, schema, and session tables. The standard schema typically includes the metadata table `SPRING_SESSION` and the attributes table `SPRING_SESSION_ATTRIBUTES`. The repository uses these tables to look up sessions by ID, store metadata, and read/write attributes.

Example skeleton configuration:

```yaml
spring:
  datasource:
    url: ${SESSION_JDBC_URL}
    username: ${SESSION_JDBC_USERNAME}
    password: ${SESSION_JDBC_PASSWORD}
  session:
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
    timeout: 30m
```

Both applications must point to the same schema/table and the same column definitions, primary keys, indexes, and data types. If application A uses `APP_A_SESSION` while B uses `APP_B_SESSION`, they do not share sessions. If one application sets `currentSchema=app_a` and the other uses `currentSchema=app_b`, connecting to the same PostgreSQL server still does not share the data.

In production, create the schema once via Flyway/Liquibase or a DBA process, then configure applications with `initialize-schema: never`. Do not let two applications race to initialize schemas at startup. When changing the schema, migrations must remain compatible with all applications sharing the tables.

## 5. Repository Implementations Must Be Compatible

`SessionRepository` is the abstraction for creating, finding, saving, and deleting sessions. However, not every implementation targeting the same backend shares the same data layout or capabilities.

For example, Redis repositories can differ in principal index support, key layout, and event handling. The indexed JDBC repository has schemas and columns dedicated to principal lookups. A custom repository may use its own structure. Therefore, you must align on the implementation and compatible versions, not just the technology name Redis/JDBC.

For two applications sharing sessions, verify:

- Whether both use Servlet `HttpSession` integration or WebFlux `WebSession` integration.
- Which concrete repository bean is created in each application.
- Matching key/table layout and session ID conventions.
- Consistent save/flush policies that affect how data is updated.
- Consistent expiration mechanisms and event handling.
- Whether principal indexing is used; if so, resolvers and index semantics must be compatible.

Do not mix a Servlet repository with a reactive repository and assume they automatically read the same data just because both use Redis. Servlet uses `HttpSession` and blocking repositories; WebFlux uses `WebSession`, `WebSessionStore`, and reactive repositories. Sharing sessions between the two stacks requires verifying explicit integration and format support in your exact Spring Session version. Never assume the two models are directly interchangeable.

## 6. The Cookie Must Be Sent to Both Applications

For the browser to send the same session ID to both applications, the cookie needs the right name and scope. If two applications run on the same host under different context paths, the default cookie path may restrict it to one context. If two applications run on different subdomains, a host-only cookie from one subdomain will not automatically be sent to the other subdomain.

For example:

- Application A: `https://app-a.example.com`
- Application B: `https://app-b.example.com`
- The cookie must be configured so it can be sent to both hosts, typically via shared domain `example.com` and path `/`.

Example `DefaultCookieSerializer` configuration for Servlet Spring Session:

```java
@Bean
DefaultCookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setDomainName("example.com");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

This is an example for Servlet applications using the same cookie serializer. If configured via Spring Boot properties or a custom resolver, ensure the resulting `Set-Cookie` headers are equivalent across both applications. Do not create two cookies with the same name but different paths/domains when the goal is to share one session ID; the browser can send multiple cookies with the same name and the server may behave unexpectedly.

Only set a shared domain when all subdomains belong to the same trust zone. A broad cookie domain increases the number of hosts receiving the bearer session ID. If two applications do not share the same trust level, do not expand the cookie domain to share sessions.

## 7. SameSite, Secure, HttpOnly, and CSRF

Cookie domain/path determines which host/path receives the cookie; `SameSite` partially governs cookie transmission in cross-site contexts. Two subdomains of the same site usually differ from two completely different sites. If a flow is genuinely cross-site and requires cookies, `SameSite=None; Secure` may be needed alongside specific CORS credentials and origin configuration. Do not use `SameSite=None` broadly when unnecessary.

Attributes to align:

| Attribute | Meaning | Considerations when sharing |
| --- | --- | --- |
| `Domain` | Host scope receiving cookie | Parent domain shares with subdomains, but widens credential exposure |
| `Path` | Path scope receiving cookie | Use `/` if multiple context paths on the same host need the cookie |
| `Secure` | Sent only over HTTPS | Must be enabled in production; check TLS termination/proxy |
| `HttpOnly` | JavaScript cannot read cookie directly | Does not prevent the browser from sending the cookie or stop XSS from executing requests |
| `SameSite` | Restricts sending cookies on cross-site requests | Choose per flow; `None` requires `Secure` in modern browsers |
| `Max-Age`/`Expires` | How long the browser retains the cookie | Does not determine server-side session TTL |

Sharing cookies does not automatically make CSRF protection work across applications. Each application must protect state-changing endpoints. If two applications share a session cookie, a malicious page could attempt requests against either host; you need CSRF tokens, SameSite policy, origin checks, and proper authorization.

If TLS terminates at a reverse proxy, the application must recognize the HTTPS scheme properly or explicitly configure secure cookies. Only trust forwarded headers rewritten by a trusted proxy.

## 8. Serialization Format Must Be Compatible

Session attributes are usually Java objects serialized by the repository before storage. When application B reads a session written by A, B must be able to deserialize every attribute it needs. Having the same Redis namespace or JDBC table with different serializers can make data unreadable or trigger runtime errors.

With Redis, serializer configuration can be provided via the `springSessionDefaultRedisSerializer` bean in supported versions/integrations. If application A uses Java serialization while B uses a JSON serializer, the two cannot read the same payload by default. Even with the same serializer, differences in type metadata, class names, modules, or naming policies can cause failures.

With JDBC, the repository stores attributes using its implementation's serialization/conversion mechanism. Both applications need consistent conventions and compatible data types. Do not assume a BLOB column containing Java objects can be read by any Java version or classpath.

Safety principles:

- Store only small, stable DTOs designed for sharing.
- Avoid storing ORM entities, Hibernate proxies, requests/responses, streams, connections, or framework-internal objects.
- Keep class/package/type metadata compatible during rolling deployments.
- Version DTOs explicitly when schema changes are needed.
- Test deserializing old payloads in each application before deployment.
- Never change the serializer independently in a single application sharing a namespace/table.

## 9. Share DTOs Instead of Sharing Application-Internal Objects

Suppose application A stores a `com.company.appa.UserProfile` object in the session. Application B either lacks that class or has a class with the same name but a different structure. Deserialization can fail, or succeed with different semantics.

It is better to create a neutral contract, such as `SharedUserContext` in a versioned contract library or using a stable data format:

```java
public record SharedUserContext(
        String userId,
        String tenantId,
        String displayName,
        int schemaVersion) implements Serializable {
}
```

This example only illustrates a small DTO. Both applications must use the same compatible definition and a serializer supporting records/corresponding types. Do not store permissions or make authorization decisions based solely on `displayName`; applications must load permissions from a trusted source or verify claims per security policy.

Namespace attribute names to prevent collisions:

```java
session.setAttribute("com.example.shared.user-context.v1", context);
```

Do not use overly generic keys like `user`, `profile`, or `cart` when multiple applications share the same session. Namespaced and versioned keys reduce collisions while making the data contract explicit.

## 10. SecurityContext Is Not an Arbitrary Shared DTO

Spring Security can store `SecurityContext` in the HTTP session. When two applications read the same session, application B can see the security attribute if the repository/serializer allows it. However, being able to deserialize `SecurityContext` does not mean application B should trust it as a valid login session.

Issues to evaluate:

- Do both applications run compatible versions of Spring Security and related classes?
- Does `Authentication` contain a custom principal class that exists in only one application?
- Do both applications share the same trust boundary, issuer, tenant, and authorization rules?
- Could one application grant higher privileges than the other?
- When one application changes roles or locks an account, does the other application reload the updated state?
- Do session fixation, ID rotation, and logout share the same semantics across both applications?

Do not share `SecurityContext` between two independent applications just to achieve SSO. If single sign-on across multiple applications is needed, you should generally use OAuth 2.0/OpenID Connect or a shared identity provider. Each application receives tokens/assertions and builds its own security context based on its own audience, issuer, scope, and authorization policy.

Direct session sharing fits better when two applications are components designed as one unified system sharing a trust boundary, contract, and security lifecycle. This creates tight coupling: changing a security class or serializer on one side can affect the other.

## 11. Timeout, Idle Time, and Save/Flush Modes Must Be Aligned

Two applications updating the same session with different timeout settings can produce unpredictable behavior. One application may expect sessions to expire after 30 minutes while the other expects 8 hours. Session metadata and last-access time refreshes are managed by the repository; requests to one application can extend the lifetime of the shared session according to the implementation's semantics.

You should align:

- Idle timeout and absolute lifetime policy, if any.
- `lastAccessTime` refresh rules.
- SaveMode and FlushMode suited to the shared workload.
- Session expiration handling, cleanup, and event listeners.
- Rules for changing the session ID after authentication.

`SaveMode`/`FlushMode` determines which attributes are written and when; they are not a merge mechanism across two applications. If A and B write to the same attribute concurrently, last-write-wins or race conditions can still occur. Use versioning/transactions for data requiring consistency rather than relying on session sharing for business synchronization.

Cookie `Max-Age` must also be distinguished from server session timeout. The browser may keep the cookie longer than the session, yet the repository will reject the expired session. Conversely, if the server session still exists but the browser has deleted the session cookie, the client has no ID left to send.

## 12. Logout and Session Destruction Affect Both Applications

When two applications share the same session ID and repository, invalidation by application A can prevent B from restoring the session. This consequence must be deliberately accepted when sharing.

Scenarios to define:

- User logs out at A: should they also be logged out of B?
- Session expires due to inactivity at B: can A still continue using the session?
- A rotates the session ID after login: is the updated cookie sent to B?
- A removes an attribute: does B still assume that attribute exists?
- Do both applications share a logout URL or cookie name with different domains/paths?
- Are session destroy events handled in both applications, especially if each holds WebSockets or long-lived resources?

Cookie deletion only affects the browser response; repository invalidation is what terminates the shared session. If independent remember-me tokens, refresh tokens, or JWTs exist, invalidating the shared session does not automatically revoke those credentials.

Do not assume an application event in JVM A is automatically broadcast to application context B. If both sides need to close WebSockets or revoke resources, you need an event distribution mechanism or appropriate revocation checks.

## 13. Attribute Namespacing and Data Ownership

When multiple applications write to the same session, clearly define which application owns each attribute. Otherwise, one application might accidentally overwrite or delete data used by the other.

Example contract:

| Attribute key | Owner | Format | Mutation rules |
| --- | --- | --- | --- |
| `com.example.identity.context.v1` | Identity gateway | DTO version 1 | Written only by gateway; read-only for other apps |
| `com.example.checkout.cart-ref.v1` | Checkout | String ID | Updated by Checkout; other apps do not modify |
| `com.example.portal.locale.v1` | Portal | String locale | May be updated per user request |

Do not share the entire session object as an unversioned API. Clearly specify keys, data types, versions, owners, null/removal semantics, and compatibility windows. If an application does not understand a new key, it should ignore it safely rather than deserializing or overwriting unknown data.

If two applications need to share complex business state, build an explicit API/service or database contract instead of using the session as a message bus or shared database. A session is short-lived state tied to a browser; it is not a durable inter-service data exchange store.

## 14. Rolling Deployments and Serializer Changes

During a new version rollout, old application A and new application B may read/write the same session simultaneously. If the new version writes an attribute that the old version cannot deserialize, requests routed back to the old version can fail. The same situation occurs when two independently deployed applications share a namespace/table.

Safe rollout strategy:

1. Identify all consumers of the session contract.
2. Add new fields in a backward-compatible manner; do not immediately change existing field types.
3. Allow older versions to ignore new fields if the serializer supports it.
4. Deploy compatible readers first before enabling writers to produce the new format.
5. If an incompatible format change is unavoidable, use a new versioned namespace/table with a planned migration, or perform a controlled session invalidation.
6. Preserve rollback capability while old sessions remain active.
7. Test payloads written by each version against every running version.

With Java serialization, class changes can cause `InvalidClassException`, `serialVersionUID` mismatches, or errors when an object graph references removed classes. With JSON, changes to type metadata, property names, polymorphic typing, or nested object structure can also break older readers. Never assume JSON is automatically backward-compatible; enforce explicit schema evolution.

## 15. Security Risks When Sharing a Namespace

Any application with read/write access to a shared namespace can affect the other application's sessions. If one application has a vulnerability or leaked datastore credentials, the blast radius can extend to all shared sessions.

Countermeasures:

- Share only between applications within the same trust boundary and trusted operational ownership.
- Use Redis ACLs/database credentials or database roles restricted to the minimum required permissions.
- Do not grant full Redis/database read access to applications that do not need to share sessions.
- Protect cookies with HTTPS, `Secure`, `HttpOnly`, `SameSite`, and the narrowest possible domain/path.
- Never log session IDs, cookies, serialized payloads, or `SecurityContext`.
- Do not store secrets, long-lived access tokens, or unnecessary sensitive data in the session.
- Verify authorization in each application; do not trust a role attribute that another application could write.
- Maintain a global logout and credential revocation procedure in case one application is compromised.

If two applications have different trust levels, use separate namespaces and an SSO/token exchange mechanism. Sharing the same cookie domain and namespace can significantly widen the blast radius.

## 16. Testing Session Sharing Between Two Applications

Tests should run two independent applications, not just two controllers inside the same Spring context. Each application must initialize its own repository pointing to the shared datastore configured for sharing.

| Scenario | What to verify |
| --- | --- |
| Login/create session at A | Browser receives cookie with the right name/domain/path |
| Request to B with same cookie | B finds the session ID in the same repository |
| A writes shared DTO | B deserializes properly and reads fields/version |
| B writes B-owned attribute | A's owned keys are not overwritten |
| Using different namespaces | B does not read A's session, confirming namespace isolation |
| Using different serializers | Test catches deserialization error or contract mismatch before production |
| Different timeouts | Verify expiration and last-access policy as designed |
| Logout at A | B cannot restore the old session as required |
| Session ID rotation at A | Browser sends new ID to B and B restores the right session |
| Rolling deployment | Old/new version payloads are readable per the compatibility matrix |
| Redis/JDBC failure | Repository errors are distinguished from nonexistent sessions |

A practical test workflow:

1. Start a test Redis instance or database.
2. Start applications A and B with matching repository config, namespace/schema, serializer, and cookie policy.
3. Send a login or session-creating request to A, retaining the cookie jar without printing the session ID.
4. Send the cookie jar to B and verify B reads a shared DTO.
5. Write an attribute from B and read it back in A.
6. Trigger logout/invalidation from A and send the old cookie to B.
7. Test a mismatched namespace or serializer in a separate test profile to confirm tests detect configuration drift.
8. Repeat with old/new application versions if rolling deployments are used.

For Redis, you can use Testcontainers and verify both applications connect to the same logical database/namespace. For JDBC, use the same schema and migrations. Do not read or modify internal keys/rows directly as a substitute for testing via the Spring Session API.

## 17. Troubleshooting Common Issues

**Application B receives the cookie but cannot find the session.** Verify the cookie contains the right ID, both applications share the same Redis database/namespace or JDBC schema/table, the repository implementations are compatible, and requests pass through the Spring Session filter.

**B finds the session but deserialization fails.** Compare serializers, type metadata, classpath, packages, `serialVersionUID`, and DTO versions. Check whether application A stored an object that exists only in its own module.

**Both applications use Redis yet sessions remain isolated.** Check `spring.session.redis.namespace`, Redis database index, cluster endpoints, and repository key format. Same host/port does not mean same namespace.

**Same database yet B cannot see sessions.** Check JDBC URL, current schema, table name, case sensitivity, transaction visibility, and database privileges. Confirm migrations created the right tables for both applications.

**Cookie is not sent to application B.** Check cookie domain, path, name, HTTPS, `Secure`, `SameSite`, browser third-party cookie policies, and proxies. A host-only cookie from A is not automatically sent to subdomain B.

**Logout at A does not log out B.** Check whether both sides truly use the same repository/namespace/table, whether logout invalidates the server-side session rather than just deleting the cookie, and whether B reads from a stale replica.

**B corrupts A's attributes.** Check for colliding attribute keys, inconsistent data types or serializers, `SaveMode`/`FlushMode`, and concurrent writes to the same snapshot. Define an owner and version for each attribute.

**One app writes successfully while the other fails during a new deployment.** Check rolling compatibility of DTOs, serializers, SecurityContext, and schemas. Do not introduce incompatible class/format changes while old sessions are still active.

## 18. When to Use SSO Instead of Session Sharing?

Direct session sharing creates runtime coupling between applications: shared cookies, repository, serializer, session lifecycle, and potentially classpath. This fits when applications form one unified system operated under a single contract.

If applications have different release lifecycles, operations teams, security domains, or platforms, consider SSO using OpenID Connect/OAuth 2.0:

- The identity provider manages authentication centrally.
- Each application receives tokens/assertions scoped to its audience.
- Each application creates its own local session or uses stateless access tokens.
- Logout/central logout is handled through the corresponding protocol and token/session mechanisms.
- There is no need to share serialized `SecurityContext` or all session attributes.

SSO does not automatically solve every global logout challenge, but it provides clearer protocol boundaries than two applications reading and writing the same session object. Do not share a Redis namespace as a substitute for an identity protocol when applications are independent.

## 19. Intentional Sharing Design Workflow

1. Confirm the business need for sharing sessions; if only SSO is needed, evaluate OIDC/OAuth 2.0 first.
2. Identify which applications may read/write and whether they share the same trust boundary.
3. Choose a Redis or JDBC repository and standardize implementation/versions.
4. Standardize the Redis namespace or JDBC database/schema/table name.
5. Standardize the serializer, DTOs, type metadata, and versioning.
6. Standardize cookie name/domain/path/SameSite/Secure and the session ID resolver.
7. Standardize timeout, SaveMode/FlushMode, session ID rotation, logout, and expiration events.
8. Namespace session attributes and define ownership and write permissions for each key.
9. Test two independent applications, logout, timeout, serializer mismatch, and rolling deployments.
10. Monitor repository errors, deserialization failures, and session lifecycle; never log credentials.

## 20. Production Readiness Checklist

- [ ] Session sharing is an intentional requirement and both applications share the same trust boundary.
- [ ] Both applications use the same repository implementation and compatible versions.
- [ ] Redis namespace/database or JDBC schema/table names are identical.
- [ ] Cookie name/domain/path allow the browser to send the same session ID to both applications.
- [ ] `Secure`, `HttpOnly`, `SameSite`, and CSRF policies are configured appropriately.
- [ ] Serializers and DTO contracts are compatible; no fragile internal objects are stored.
- [ ] Attribute keys are clearly namespaced, versioned, and owned.
- [ ] Timeout, SaveMode/FlushMode, and expiration semantics are aligned.
- [ ] Logout behavior in one application is explicitly defined for the other application.
- [ ] SecurityContext is shared only with an explicit trust and compatibility design.
- [ ] Tests cover login A → request B → update B → read A → logout.
- [ ] Tests cover rolling deployments and serializer compatibility.
- [ ] A plan exists to separate namespaces/revoke access if one application is compromised.

Cross-application session sharing works reliably only when browser identity transport, repository, namespace/schema, serializer, and security lifecycle are all compatible. Connecting to the same Redis or database is not enough. Clearly define what data is shared, which application owns each attribute, how logout/timeout affects all parties, and how compatibility is preserved across new releases. When applications are independent in trust boundary or lifecycle, using SSO via standard protocols with separate sessions usually provides safer, easier-to-operate boundaries.
