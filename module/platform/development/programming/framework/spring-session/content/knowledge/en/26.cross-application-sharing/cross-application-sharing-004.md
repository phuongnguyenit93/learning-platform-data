# Sharing `SecurityContext` and Principal Type Compatibility Requirements

When multiple Spring applications share a session repository, one application can create a session after login and another application can read that session back using the same session ID. If the session contains a `SecurityContext`, the second application can restore `Authentication` and recognize the logged-in user. This approach only works reliably when the applications agree on session storage, cookies, serializer, and the principal data type stored inside `SecurityContext`.

Sharing Redis/JDBC does not automatically make every `SecurityContext` compatible. The session may be found while deserialization fails due to a missing principal class, differing `serialVersionUID`, or changed object structure. Even if deserialization succeeds, application code can still fail if application B casts the principal to its own class instead of the one application A stored. You must design a stable principal contract, deploy compatible versions across all applications, and test round-trips between real applications.

## 1. How Does `SecurityContext` Live in the Session?

Spring Security uses `SecurityContext` to hold the current authentication information. This object contains `Authentication`, which typically includes principal, authorities, details, and authenticated status. In the stateful Servlet model, `HttpSessionSecurityContextRepository` is the standard implementation for saving and loading `SecurityContext` from `HttpSession`.

```mermaid
flowchart TD
    A[Application A: login] --> B[Authentication]
    B --> C[SecurityContext]
    C --> D[HttpSessionSecurityContextRepository]
    D --> E[Spring Session HttpSession]
    E --> F[(Shared Redis/JDBC repository)]
    G[Application B: request with same cookie] --> F
    F --> H[Session and SecurityContext]
    H --> I[HttpSessionSecurityContextRepository]
    I --> J[Authentication principal + authorities]
    J --> K[Authorization in Application B]
```

In Spring Session, `HttpSession` is an abstraction backed by the shared store. A cookie usually carries the session ID so applications locate the same session. If applications A and B access the same repository and recognize the same session ID, B can load the `SPRING_SECURITY_CONTEXT` attribute saved by A.

This does not mean application B automatically trusts A. B is receiving an authentication object stored in the shared store. If the two applications do not share the same trust boundary or authentication policy, sharing `SecurityContext` can grant privileges beyond the original design.

## 2. Conditions for Two Applications to See the Same Session

Before examining the principal type, ensure both applications actually point to the same session:

- Same Redis deployment or same database/schema hosting Spring Session.
- Same Redis namespace or same JDBC table/schema name.
- Same session ID cookie name and matching cookie scope.
- Shared understanding of serialization and session structure version.
- Consistent timeout, invalidation, and session ID rotation policies.
- Spring Session filters properly registered in both applications.

For example, two applications `portal.example.com` and `billing.example.com` can use a shared cookie named `APPSESSION`, domain `example.com`, path `/`, and a shared Redis namespace. The browser sends that cookie to both hosts according to domain scope; each application uses the session ID to read the same session in Redis.

The cookie domain only decides which hosts receive the cookie from the browser. It does not connect two different repositories and does not guarantee application B can deserialize A's data.

### Cookie Configuration Example

With Servlet Spring Session, you can configure `DefaultCookieSerializer`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SharedSessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookieDomainName("example.com");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

This is an illustrative configuration for two applications under the same root domain running HTTPS. Only share cookies across a parent domain if all subdomains are permitted to receive this credential and reside within the same trust boundary. If a less-trusted subdomain is compromised, a domain-wide cookie can expand the blast radius.

## 3. `SecurityContextRepository` Must Be Compatible

In the Servlet stack, `HttpSessionSecurityContextRepository` saves `SecurityContext` to `HttpSession` and reloads it on subsequent requests. Two applications aiming to share the same `SecurityContext` must have compatible storage configurations.

You can declare the repository explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;

@Configuration
class SecurityContextConfiguration {

    @Bean
    SecurityContextRepository securityContextRepository() {
        return new HttpSessionSecurityContextRepository();
    }
}
```

Then attach the repository to the security chain configuration according to the API of your Spring Security version:

```java
http.securityContext(context -> context
        .securityContextRepository(securityContextRepository));
```

The example above illustrates using the same repository type. Real applications must check bean and filter chain rules, especially when there are multiple `SecurityFilterChain` beans, custom authentication filters, or explicit-save configurations. In modern Spring Security versions, custom authentication components may need to call `SecurityContextRepository.saveContext(...)` explicitly; merely setting `SecurityContextHolder` does not guarantee the context is persisted for the next request.

If one application uses `NullSecurityContextRepository`, `RequestAttributeSecurityContextRepository`, or another stateless repository, it will not share the behavior of saving `SecurityContext` to the session. Inspect the actual repository of each filter chain instead of assuming it from the fact that both applications include Spring Security.

## 4. The Principal Is the Most Error-Prone Compatibility Point

The principal is typically accessed via `Authentication.getPrincipal()`. Its runtime type depends on the authentication mechanism:

| Mechanism | Typical principal |
|---|---|
| Username/password | `UserDetails` implementation or username `String` |
| OAuth2 Login | `OAuth2User` implementation |
| OpenID Connect | `OidcUser` implementation |
| JWT resource server | `Jwt` or corresponding principal wrapper |
| Custom authentication | Application-defined class |

Suppose application A stores `com.acme.portal.PortalUserPrincipal`, while application B only has the class `com.acme.billing.BillingUserPrincipal`. B cannot automatically convert A's object into class B simply because both classes happen to have `id`, `username`, and `roles` fields.

With Java serialization, the class name and serialized object structure matter. With a JSON serializer, type metadata and structural mapping must also be explicitly defined. Compatibility is not merely two classes having similar fields; it requires a stable serialization contract and a mapping to types that application B understands.

## 5. Failure Modes When Principals Are Incompatible

| Scenario | Possible error | Cause |
|---|---|---|
| Application B lacks A's principal class | `ClassNotFoundException` on deserialization | Class exists only in artifact A |
| Same class name but incompatible serialized form | `InvalidClassException` | `serialVersionUID` or serialized structure changed |
| Deserialization succeeds but code casts to another class | `ClassCastException` | Runtime principal is not the type B expects |
| B uses a shared interface but A's principal does not implement it | `ClassCastException` or type check failure | Inconsistent principal contract |
| Authorities serialize but B interprets roles differently | Access denied or incorrect privilege grant | Incompatible authority conventions |
| JSON type metadata points to a class missing in B | Mapping/deserialization error | Desynchronized serializer and type registry |

These errors may appear only when a request is loaded in application B, so either application in isolation still runs fine. Perform cross-application testing before rollout.

## 6. Use a Stable Principal Contract

One solution is to place the shared principal type in a small contract library that all applications depend on. The contract should contain only the identity data and required attributes, without persistence entities or framework-specific objects.

For example:

```java
import java.io.Serializable;
import java.util.Set;

public record SharedPrincipal(
        String subjectId,
        String tenantId,
        Set<String> authorities,
        int contractVersion) implements Serializable {
}
```

Applications A and B depend on compatible versions of the contract library. Both interpret `subjectId` as the stable identifier, `tenantId` as the tenant scope, and `authorities` as the permission set following a unified convention.

If using Java serialization, you must manage serialized-form compatibility, including `serialVersionUID` for non-record classes or where explicit control is required. Even with records and Java serialization, schema/field changes must be managed and tested across supported JDK/runtime versions. `Serializable` only enables Java serialization; it does not automatically guarantee version compatibility or safety when deserializing untrusted data.

Do not include passwords, refresh tokens, private keys, or raw credentials in the principal contract. If `Authentication` holds temporary credentials, ensure they are erased after authentication according to Spring Security policy.

## 7. Using a Shared Interface Does Not Solve Serialization by Itself

You might define an interface:

```java
public interface SharedPrincipalView {
    String subjectId();
    String tenantId();
    Set<String> authorities();
}
```

An interface decouples business code from a concrete class. However, if the session contains a `PortalPrincipal` object, application B still has to deserialize the `PortalPrincipal` class before casting it to `SharedPrincipalView`. Therefore, an interface does not replace sharing the implementation class or using a serializer with explicit mapping.

Common options:

1. **Share the same principal class:** applications depend on the same library and compatible versions.
2. **Use a standard Spring Security principal:** only when every application genuinely uses the same implementation and semantics.
3. **Store stable DTOs/claims:** the serializer maps a shared schema into each application's internal type instead of deserializing application A's class directly.
4. **Do not share `SecurityContext`:** use OIDC/OAuth2 or an SSO mechanism so each application validates tokens and builds its own `Authentication`.

The last option usually reduces coupling when applications have independent release lifecycles and access models. Session sharing fits better when applications belong to one system, share a trust boundary, and can coordinate upgrades.

## 8. `Authentication` and `GrantedAuthority` Compatibility

More than just the principal needs to be compatible. The entire `SecurityContext` object graph may contain:

- `Authentication` implementation.
- Principal.
- Collection of `GrantedAuthority` instances.
- Authentication details.
- Principal attributes such as OAuth2 claims.
- Custom objects created by authentication providers or filters.

If a custom `GrantedAuthority` implementation exists only in application A, application B also needs that class or an appropriate serializer mapping. If application A uses authority `ROLE_BILLING_ADMIN` while B expects `BILLING_ADMIN`, deserialization may succeed while authorization decisions diverge.

You should standardize:

- Authority names and `ROLE_` prefix conventions.
- How scopes, permissions, and tenant roles are represented.
- Authority data types in the serialized form.
- How stale authorities are handled after user permissions change.
- Contract versioning and rollout steps when adding/removing permissions.

Application B should not blindly trust every authority just because it was stored in the shared session. Decide whether B accepts A-issued authorities or re-maps/re-validates them under its own policy.

## 9. Java Serialization and Classpath Requirements

If the repository uses Java serialization, the reading application must have the corresponding classes on its classpath matching the written serialized form. Common failure causes include:

- Principal class moved to another package or renamed.
- Fields removed or retyped without a compatibility strategy.
- `serialVersionUID` changed.
- A field referencing a class that exists only in application A.
- Applications A and B running different versions of the principal library during a rolling deployment.
- Classes with `readObject`/custom serialization changing behavior.

Do not serialize JPA entities or large object graphs directly as the principal. Entities may contain lazy proxies, circular references, class enhancements, or unnecessary fields. Map them to a small, stable principal DTO with minimal data.

### Rolling Deployments and Mixed Versions

During rollout, node A may write sessions using the new contract version while node B is still running the old version. If B cannot understand the new serialized form, requests routed to B will fail.

A safe process should follow expand/contract:

1. Release a version capable of reading both old and new schemas if necessary.
2. Deploy the compatible contract library across all nodes.
3. Only after every node can read the new format, start writing new fields/types.
4. Monitor old sessions and wait for them to expire or perform a controlled migration.
5. Remove support for the old format in a subsequent release once no old sessions remain.

If cross-version readability cannot be maintained, adopt a strategy to invalidate sessions during the upgrade and require users to log in again. This is a product/security decision that should be communicated upfront rather than letting random deserialization failures occur.

## 10. JSON Serializers and Type Metadata

JSON can make data sharing more explicit through clear schemas, but it does not automatically solve compatibility. If the JSON serializer embeds full class metadata, application B still needs to know how to map that type. If the serializer enables overly broad default typing, deserialization can expose polymorphic deserialization and gadget chain risks when the store can be written by untrusted sources.

When choosing a serializer:

- Prefer explicit schemas/DTOs and allowlist required types.
- Do not enable broad polymorphic default typing without understanding the risks.
- Do not deserialize session data from Redis/databases where multiple untrusted applications or users can write arbitrarily.
- Keep serializer versions and Java/Jackson modules compatible across applications.
- Test payloads written by the old version and read by the new version, and vice versa, during rollout.
- Plan ahead when changing serializers because existing data may not be readable by the new serializer.

Spring Session Redis allows configuring a custom serializer via the extension point of your version. Bean names and configuration APIs can vary across Spring Session/Spring Data Redis versions; follow the documentation for your exact release train instead of copying old configurations blindly.

## 11. Do Not Share Principals Containing Framework or Application Objects

The following types create unnecessary coupling:

- JPA entities or Hibernate proxies.
- Principal classes inside an application-specific package.
- OAuth2 client objects holding tokens or provider-specific structures.
- Objects holding references to services, repositories, servlet requests, or application contexts.
- Collections backed by unstable or non-serializable implementations.

A shared principal should be small, immutable, and contain minimal identity data. For example, `subjectId`, `tenantId`, `authorities`, and `contractVersion` are often enough for many flows. Applications needing detailed profile data should query a user service using the stable ID rather than stuffing the entire profile into the session.

## 12. Isolating Trust Boundaries Between Applications

Sharing `SecurityContext` means application B accepts the identity and authorities stored by application A. If A has a vulnerability allowing session writes or tampering, B can be impacted. If an application only needs a user ID and should not inherit administrative permissions from another application, do not share the full `SecurityContext`.

Before sharing, verify:

- Do the applications share the same owner and trust level?
- Do all applications enforce the same MFA, authentication freshness, and session timeout requirements?
- Do A's authorities carry equivalent meaning in B?
- Can one application arbitrarily write attributes or principals into the shared session?
- Should namespaces, Redis ACLs, or SQL permissions be partitioned per application?
- If one application is compromised, which sessions are affected?

Do not grant write access to all of Redis or the session schema to an application that only needs to read a subset of data. Use network policies, TLS, ACLs, and dedicated credentials following least privilege. Still, if both applications must write to the same session, permissions must cover repository operations; treat this as a single shared trust boundary.

## 13. Attribute Names and Cross-Application Collisions

Two applications sharing a session also share the attribute namespace. If both write attributes named `user`, `context`, `locale`, or `cart`, they may overwrite each other's data or interpret the same data differently.

To reduce collisions:

- Use namespaced attribute names, such as `portal.preferences` and `billing.workflow`.
- Reserve `SPRING_SECURITY_CONTEXT` for Spring Security; never manually write incompatible objects under this key.
- Explicitly define which application owns which attributes.
- Avoid storing application-specific objects unless sharing is required.
- Version attribute schemas when transitions are needed.
- Never allow one application to overwrite another application's `SecurityContext` outside a controlled authentication flow.

Even when the principal type is compatible, one application could write a new `SecurityContext` with different authorities and affect requests in the other application. Establish a single authoritative authentication source and a unified context update flow.

## 14. Logout and Permission Changes Across Applications

When A and B share a session repository and session ID, invalidating the session from A can prevent B from finding the session on subsequent requests. However, a request in B that already loaded `SecurityContext` before A logged out may continue executing until the request finishes. Deleting the session does not automatically abort in-flight requests.

Items to test:

- Log out at A, then send a new request to B with the old cookie.
- Revoke a session from a device management page and verify every application rejects the old ID.
- Change roles/authorities in the user service and verify when the session context updates.
- Verify whether password changes or account revocation invalidate sessions across all applications.
- Determine whether requests running concurrently with logout may complete or must be rejected at sensitive business steps.

If permissions may require urgent revocation, do not rely solely on a `SecurityContext` cached in the session. You may need to re-check account status or permission versions against an authoritative source for sensitive operations.

## 15. Shared Cookies and CSRF Across Applications

A domain-wide session cookie can be sent to multiple subdomains. This enables session sharing while expanding cookie scope. Applications must agree on `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and the cookie name.

CSRF tokens are not automatically shared correctly just because the session is shared. Each application may have its own CSRF repository, token format, or request matchers. Never assume a CSRF token issued by A is always valid at B.

If a frontend makes cross-origin API calls, CORS and cookie credentials must be configured explicitly. CORS does not replace CSRF protection. Allow only specific origins, never combine wildcards with credentials, and do not enable cross-site cookies more broadly than required.

## 16. Organizing Two Applications Around a Shared Principal Contract

A typical implementation may follow these steps:

1. An `identity-contract` library defines `SharedPrincipal` and authority conventions.
2. Application A authenticates the user and maps identity to `SharedPrincipal`.
3. Spring Security saves `SecurityContext` into `HttpSession` via `HttpSessionSecurityContextRepository`.
4. Spring Session persists the session to the shared Redis/JDBC repository.
5. Application B receives the same cookie, loads the session, and deserializes using the compatible contract.
6. B checks the principal type, tenant, and authorities against B's own policy before granting access.
7. Both applications roll out contract versions using a compatible upgrade process.

Do not let B blindly trust every role A sends if the two applications have different permission models. Map shared authorities to internal permissions or perform additional checks at an authoritative service.

## 17. Cross-Application Compatibility Testing

Unit tests inside individual applications cannot prove that `SecurityContext` sharing works. Write integration tests using the real serializers, repositories, cookies, and contract versions of both A and B.

### Round-Trip Test: A Writes, B Reads

1. Start the shared test Redis/JDBC repository.
2. Start application A with production-like Spring Session and `SecurityContextRepository` settings.
3. Log in through A and capture the session cookie.
4. Verify A stores `SecurityContext` with the expected principal contract.
5. Send that cookie to application B on the same domain scope in the test client.
6. Verify B restores `Authentication` and a principal matching the expected type/contract.
7. Verify B reads `subjectId`, `tenantId`, and authorities accurately.
8. Test that B endpoints enforce authorization according to B's policy.
9. Log out at A and resend the old cookie to B; confirm B does not restore the old context.

### Version Compatibility Tests

- A writes with contract version N, B reads with version N.
- A writes with version N, B reads with version N+1.
- A and B run mixed versions during a rolling deployment.
- Test missing classes, retyped fields, new authorities, and invalid serializer metadata.
- Verify deserialization errors are handled safely without silently degrading into anonymous authentication if policy requires failing loudly.

Tests must inspect response cookies, the session repository, and `SecurityContext`. A test that merely instantiates `MockHttpSession` does not verify real Redis/JDBC serialization.

## 18. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| B does not see user logged in at A | Cookie not sent, different repository/namespace, or B uses a stateless context repository | Check cookies, Redis namespace/JDBC schema, and `SecurityContextRepository` |
| B finds session but deserialization fails | Missing principal class, class version, or incompatible serializer | Inspect root cause for `ClassNotFoundException`, `InvalidClassException`, or mapping error |
| Deserialization succeeds but controller fails casting | B casts to its own principal class | Check the runtime class of `Authentication.getPrincipal()` |
| B receives principal but lacks roles | Differing authority contracts or inconsistent resolvers/mappings | Compare authority names and mappings |
| B does not persist context after custom login | Filter only sets `SecurityContextHolder` without saving to repository | Check explicit-save and `saveContext` calls |
| A logs out yet B finishes an in-flight request | B already loaded context before invalidation | Define in-flight request semantics and re-verify permissions on sensitive actions |
| After a new deployment, only some sessions fail | Mixed versions cannot read old/new serialized forms | Check contract versions and rollout sequence |
| Cookie is sent yet session is not found | Mismatched Domain/path/name or repositories | Compare `Set-Cookie`, namespace, and schema |

Never log full serialized `SecurityContext` objects, cookies, or session IDs during investigation. Log allowlisted class names, contract versions, error types, and correlation IDs; mask principal identifiers per data policy.

## 19. Design Checklist

- Confirm clearly whether applications share the same trust boundary and are permitted to share `Authentication`.
- Use the same session repository, namespace/schema, and appropriate cookie scope.
- Configure compatible `SecurityContextRepository` instances in every filter chain.
- Identify the runtime principal type and the entire serialized object graph.
- Prefer a small, stable, immutable principal DTO using a shared contract.
- Manage classpath, serializer, type metadata, and contract versions.
- Standardize authorities, tenants, and permission semantics across applications.
- Never store JPA entities, proxies, or sensitive credentials inside the principal.
- Partition Redis/JDBC permissions and cookie domains according to least privilege.
- Test round-trip A-write/B-read, mixed-version rollout, logout, and permission revocation.
- Prepare a plan to handle old sessions when changing the principal schema or serializer.
- If applications do not share a trust boundary, consider OIDC/OAuth2 SSO instead of sharing the full `SecurityContext`.

Sharing `SecurityContext` across Spring applications requires more than pointing them to the same Redis or JDBC store. Both must share the same session ID, repository, `SecurityContextRepository`, and a principal/authority contract that can be deserialized and interpreted consistently. A stable principal DTO, versioned serializer, least-privilege datastore access, and cross-application integration tests reduce classpath, casting, and mis-authorization errors. When applications have different trust levels or lifecycles, OIDC/OAuth2-based SSO typically provides cleaner boundaries than directly sharing the entire `SecurityContext`.
