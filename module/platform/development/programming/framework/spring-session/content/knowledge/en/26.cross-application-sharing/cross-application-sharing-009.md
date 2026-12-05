# Avoid Using Data Written by One Application as Unverified Authorization Proof

When multiple Spring applications share Redis, JDBC, or session cookies, data written by application A can be read by application B. This sharing capability is useful for user state and a seamless experience, yet it does not mean every attribute in the session is trustworthy authorization proof.

An attribute like `isAdmin=true`, `tenantId=...`, `mfaPassed=true`, or `paymentApproved=true` is just data. Application B must know who wrote it, how it was protected, whether it is still fresh, which application it was issued for, and whether the writer had authority to make that decision. If provenance and scope cannot be verified, do not use that attribute to grant permissions.

Spring Session provides the mechanism to save and load sessions from a shared repository; it does not define trust boundaries between applications, does not sign every session attribute, and does not replace cross-application authentication protocols. This lesson covers how to partition sessions, verify shared data, design secure SSO/authorization, and test scenarios where one application writes data that another application attempts to treat as authorization evidence.

## 1. Server-Side Data Is Not Inherently Trustworthy

### 1.1. Shared Sessions Widen the Impact Scope

In a Servlet application, `SessionRepositoryFilter` integrates `HttpSession` with the Spring Session repository. When multiple applications share a Redis namespace, JDBC tables, or the same session cookie, they can access the same session ID and a shared set of session attributes.

For example:

1. Application A authenticates the user and writes `userRole=ADMIN` into the session.
2. Application B receives the same cookie and loads the session from the shared store.
3. B reads `userRole` and grants access to administrative functionality.
4. If A wrote that value from an unverified source, or another application can modify the session, B has turned untrusted data into access privileges.

The fact that data lives in Redis/JDBC instead of the browser only proves the data is stored server-side. It does not prove the writer was authorized, that the payload has not been altered, or that the data is valid for the reading application's decision.

### 1.2. Types of Data That Should Not Automatically Become Privileges

| Session attribute or shared data | Risk if used directly for authorization |
|---|---|
| `isAdmin`, `role`, `authorities` | The writing application may lack authority to assign roles in the reading application |
| `tenantId`, `organizationId` | Could be altered to access another tenant's data or mismatch the current principal |
| `mfaPassed`, `verified=true` | Lacks verified timestamp, method, assurance level, or transaction scope |
| `accountEnabled`, `accountStatus` | Stale data can continue permitting access after an account is locked |
| `paymentApproved`, `refundAllowed` | A session flag does not prove a transaction was confirmed by the payment system |
| `isOwner`, `canEdit` | Does not guarantee the current user owns a specific resource |
| `userId` or email | Does not prove identity on its own unless bound to a verified `Authentication` |

Sessions can hold UI state, language preferences, draft IDs, or workflow references. Security decisions must rely on a verified `Authentication` and authoritative policies/data sources.

### 1.3. Four Questions Before Trusting Shared Data

Before using an attribute from another application, answer:

1. **Provenance:** Who created the data? Does the writer have authority to issue this kind of assertion?
2. **Integrity:** Can tampering or forgery of the payload be detected?
3. **Scope:** Which subject, tenant, application, and action is the data intended for?
4. **Freshness:** Does the data have an expiration, version, or revocation mechanism?

If any of these questions cannot be answered, treat the data as informational reference rather than authorization proof.

## 2. Spring Session Is a State Store, Not an Inter-Application Authorization Protocol

### 2.1. Repositories Only Provide Save and Read Operations

`SessionRepository` and implementations such as `RedisIndexedSessionRepository` or `JdbcIndexedSessionRepository` expose APIs to create, find, save, and delete sessions. The repository does not know the business meaning of `isAdmin`, `mfaPassed`, or `paymentApproved`.

When application B reads a session attribute, Spring Session does not automatically call an IdP or authorization service to verify that application A was authorized to issue that attribute. Verification is the responsibility of the application security architecture.

### 2.2. Sharing `SecurityContext` Can Implicitly Share Trust

In standard Servlet integration, Spring Security stores `SecurityContext` in `HttpSession` via `HttpSessionSecurityContextRepository`. If two applications read the same session and use compatible keys/formats, application B can restore the `Authentication` saved by application A.

This may be intentional within a uniformly governed security domain, yet it poses a risk if two applications have different trust levels or authentication policies. For example, application A only requires a password whereas application B requires MFA; B must not infer `MFA` merely because A created an `Authentication`.

A shared `SecurityContext` also does not replace per-endpoint permission checks. Application B must still determine which authorities are meaningful inside B and verify access to each specific resource.

### 2.3. Same Redis Does Not Mean Same Security Domain

Two applications can share a Redis cluster for caches, queues, and sessions. Do not grant both applications read/write access to every key merely because they share infrastructure. Redis namespaces separate logical data, yet do not create a security boundary if ACLs/credentials still permit access to the entire keyspace.

Similarly, sharing a JDBC database does not mean every application should share a database user with read/write privileges over all session tables. Store permissions must be scoped to each application and its actual needs.

## 3. Partitioning Sessions by Application and Trust Domain

### 3.1. Use Separate Namespaces by Default

If two applications do not intentionally share a single session, use distinct namespaces. For example, each application declares its own Redis namespace:

```java
// Orders application
@Configuration
@EnableRedisHttpSession(
    redisNamespace = "orders:session",
    maxInactiveIntervalInSeconds = 1800
)
class OrdersSessionConfiguration {
}
```

```java
// Billing application
@Configuration
@EnableRedisHttpSession(
    redisNamespace = "billing:session",
    maxInactiveIntervalInSeconds = 900
)
class BillingSessionConfiguration {
}
```

Both applications can still share the same Redis deployment, while session keys are separated by namespace. Real configurations must ensure each application uses only its intended repository and namespace; avoid creating duplicate session configuration beans that conflict with auto-configuration.

With JDBC, consider separate table prefixes/schemas or dedicated database users depending on repository and database capabilities. Ensure application A cannot modify B's session tables merely because both applications share a database server.

### 3.2. Separating Cookies Is Also Part of the Boundary

If two applications sit on different subdomains, a cookie with `Domain=.example.com` can be sent to multiple subdomains. Cookies sharing name, path, and domain can collide or cause the browser to send a session ID to an unintended application.

If session sharing is unnecessary, prefer host-only cookies and distinct names such as `ORDERS_SESSION` and `BILLING_SESSION`. Maintain appropriate `Secure`, `HttpOnly`, `SameSite`, and `Path` attributes. Do not set a parent domain merely for cookie convenience when two applications belong to different trust domains.

### 3.3. Restricting Permissions in Redis

Create a dedicated Redis ACL user for each application, allowing only the required commands and key patterns. Conceptual key pattern example:

```text
orders-user  -> ~orders:session:*
billing-user -> ~billing:session:*
```

Actual key names depend on the Spring Session version and namespace configuration; verify the exact key patterns before deploying ACLs. Never grant `orders-user` write access to `billing:session:*`, and never grant Redis admin privileges to application accounts.

If using Redis Cluster, ACLs must align with the keys and commands the repository actually executes. Thoroughly test reads/writes, expiration, indexing, and cleanup after tightening permissions.

### 3.4. Restricting Permissions in JDBC

With JDBC, use separate database users/schemas whenever possible. If multiple applications share session tables, each application's credentials may hold overly broad privileges. Separate schemas/tables or introduce an intermediary service so only authorized applications read/write corresponding data.

Do not grant an application `UPDATE` permission across another application's entire session table if it only needs to look up public info. Enforce least privilege and audit administrative operations.

## 4. Designing Secure Login Sharing

### 4.1. Prefer an Identity Provider and OIDC

When multiple applications need to recognize the same user, OpenID Connect (OIDC) is usually a better boundary than directly sharing a session store. Each application acts as a separate relying party/client, redirects the browser to the Identity Provider (IdP), and receives the login result via the authorization code flow.

The IdP issues an ID Token so the client knows the user's identity and can issue access tokens for APIs/resource servers. Each application validates tokens against its own configuration, including signature, issuer, audience, expiration, and required claims. Application B does not need to read session attributes written by A to know the user is logged in.

OIDC SSO can still provide a seamless login experience because the IdP maintains its own SSO session. Each application keeps its own local Spring Session with appropriate timeout and logout.

### 4.2. Verify Issuer, Signature, Audience, and Expiration

For APIs using JWT bearer tokens, Spring Security Resource Server can verify signatures via issuer/JWK metadata and validate standard claims. Example issuer configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com/issuer
```

Issuer validation alone is insufficient if tokens can be issued for multiple APIs. The resource server must verify `aud` contains the exact identifier of the current API. Never accept a token merely because its signature is valid if the token was issued for a different application.

Example adding an audience validator:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Bean
NimbusJwtDecoder jwtDecoder(
        @Value("${security.issuer-uri}") String issuer,
        @Value("${security.audience}") String audience) {

    NimbusJwtDecoder decoder = NimbusJwtDecoder.withIssuerLocation(issuer).build();
    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);
    OAuth2TokenValidator<Jwt> audienceCheck = jwt ->
        jwt.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Token audience is not intended for this API", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audienceCheck));
    return decoder;
}
```

Verify this sample snippet against your Spring Security/BOM version. Beyond `iss`, `aud`, `exp`, and `nbf`, the application may need to validate `azp`, `client_id`, scope, tenant, or assurance claims per the token contract. Never Base64-decode a JWT yourself and trust the payload while skipping signature verification.

### 4.3. Authorize by Scope and Application Policy

Once the token is verified, the API can require the corresponding scope:

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public Order getOrder(UUID orderId) {
    // Load and check permissions on this specific resource.
}
```

Scopes define coarse permissions granted to the token. The application must still verify permissions on the specific resource, tenant, and ownership relationship. A token with `orders.read` does not imply the user can read every order.

### 4.4. Tokens Have Distinct Audiences

Do not forward an access token issued for API A to API B if `aud` does not include B. If B needs to call A, B should use OAuth2 client credentials or token exchange per the IdP architecture, never using a browser session cookie as a service-to-service credential.

## 5. When Is Direct Session Sharing Acceptable?

### 5.1. A Single Uniformly Governed Security Domain

Direct session sharing can fit when multiple applications genuinely belong to the same security domain, share operational ownership, share authentication standards, and share a session lifecycle. For example, web modules deployed as one unified product that trust the same authentication pipeline.

Before enabling sharing, clarify:

- Which applications are permitted to create `Authentication` and authorities?
- Which applications are only allowed to read verified state?
- Which authorities have global meaning versus local-only meaning?
- Do the applications share the same MFA, re-authentication, and session timeout requirements?
- Are Spring Security versions, serializers, and principal classes compatible?
- What is the revocation mechanism and incident response if one application is compromised?

If these cannot be answered clearly, do not share `SecurityContext` directly.

### 5.2. Data Contracts Must Be Versioned and Scoped

If some attributes must still be shared, use an envelope with an explicit schema:

```json
{
  "schemaVersion": 2,
  "issuer": "identity-gateway",
  "subject": "user-4821",
  "audience": "orders-web",
  "issuedAt": "2026-11-26T10:00:00Z",
  "expiresAt": "2026-11-26T10:05:00Z",
  "claims": {
    "displayName": "Nguyen A",
    "locale": "en"
  }
}
```

This example only illustrates data structure; it is not signed proof. `issuer`, `audience`, `issuedAt`, and `expiresAt` only carry security value when protected by a signature/MAC or retrieved from a server-side source the reader can verify. Never trust a JSON object simply because it contains those fields.

Share only essential claims. `displayName` and `locale` are typically display data; do not stuff all roles, admin privileges, or sensitive data into a shared object.

### 5.3. Writer Privileges Must Match the Claim

One application may be allowed to update `locale` yet must not be allowed to write `role=ADMIN`. If every application has write access to the entire session hash, separating namespaces is not enough to enforce claim-level authority.

A better solution stores profile data in the profile-owning service, permissions in an authorization service or IdP, and keeps only verified references/claims in the session. If a shared store is mandatory, separate keys by data type and assign separate ACLs; never let a lower-trust application modify permission data.

## 6. Signature Verification for Authorization Assertions

### 6.1. When Assertions Beyond Access Tokens Are Needed

In some legacy systems, one application issues an assertion for another application. The assertion must be signed by an authoritative issuer and verified by the reader. Do not share one HMAC key across all applications if each application has a different trust level: any application holding the shared secret can forge assertions as the issuer.

Prefer asymmetric signatures: the issuer holds the private key while readers hold only the public key. Readers can verify signatures without being able to mint new claims themselves.

### 6.2. Required Assertion Attributes

An assertion used for authorization decisions must specify:

- `iss`: trusted issuer.
- `sub`: subject the assertion describes.
- `aud`: exact target application/API receiving the assertion.
- `iat` and `exp`: issuance time and short expiration.
- `jti`: unique identifier for replay protection if required.
- `scope`/`permissions`: narrow permissions, sufficient only for the requested action.
- `tenant`: verified tenant bound to the subject.
- `auth_time`/`acr`/`amr`: authentication timestamp or assurance if required by business logic.

The reader must verify signature, issuer, audience, expiration, allowed algorithms, key ID, and required claims. Never accept `alg=none`, weak algorithms, or keys supplied inside the payload outside trusted sources.

### 6.3. Key Rotation and Revocation

The issuer should rotate signing keys on a defined schedule. Readers fetch public keys from a configured JWKS endpoint, cache with bounded lifetimes, and handle unknown `kid` values per security policy. Retain old public keys across a transition window long enough to verify unexpired tokens, then retire them.

Short-lived assertions narrow the risk window, yet do not replace revocation when privileges are urgently revoked. For sensitive operations, check account/permission status directly or use token introspection/denylists.

### 6.4. Replay Protection

If an assertion authorizes a one-time action, store consumed `jti` values in a replay cache with TTL extending past token expiration. For requests needing idempotency, bind an idempotency key to subject, audience, and operation. Never use `jti` as a session ID.

## 7. Authorization in the Reading Application

### 7.1. Use Verified `Authentication`

Application B should obtain the principal from the `SecurityContext` authenticated through the security filter chain, rather than reading `userId` from an arbitrary attribute and treating it as identity.

Example using method security:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    public Order getOrder(UUID orderId) {
        return this.orders.findById(orderId).orElseThrow(OrderNotFoundException::new);
    }
}
```

`OrderAuthorization` must verify the subject–tenant–resource relationship against an authoritative source rather than merely reading `canRead=true` from the session. When using a custom bean in SpEL, enable method security with `@EnableMethodSecurity` and test permissions at the service layer.

### 7.2. Example ACL Check at the Data Source

```java
@Component("orderAuthorization")
public class OrderAuthorization {

    private final OrderAclRepository aclRepository;

    public OrderAuthorization(OrderAclRepository aclRepository) {
        this.aclRepository = aclRepository;
    }

    public boolean canRead(Authentication authentication, UUID orderId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }
        String subject = authentication.getName();
        return this.aclRepository.existsActiveGrant(subject, orderId, "ORDER_READ");
    }
}
```

The repository must verify active grants and constrain tenant/subject per the actual schema. Never pass a permission name from a request or session attribute as a trusted parameter if the caller can alter it.

### 7.3. Verify Tenant and Resource Ownership

Do not accept `tenantId` from a request and trust it directly. Determine the tenant from the verified principal or look up the subject's membership. When loading resources, constrain the tenant directly in the query or ACL check to prevent IDOR/cross-tenant access.

Example query including both resource ID and verified tenant ID:

```sql
SELECT *
FROM ORDERS
WHERE ORDER_ID = :orderId
  AND TENANT_ID = :verifiedTenantId;
```

If no record is found in the current tenant, return an appropriate response without leaking whether the resource exists in another tenant.

## 8. Profile Data and Permissions Need Separate Sources of Truth

### 8.1. Data Classification

| Data category | Recommended source of truth | Can the session store it? |
|---|---|---|
| Display name, locale, theme | Profile service/database | Can be cached temporarily for display |
| System-wide admin roles | Identity/authorization service | Only cache verified claims with explicit expiration if needed |
| Tenant membership | Tenant/organization service | Do not rely on stale copies for final decisions on sensitive operations |
| Resource-level permissions | ACL/policy service or resource-owning database | Never use arbitrary boolean flags |
| MFA status | Authentication provider or verified record with timestamp/scope | Can retain verified assurance claims, but check age and assurance level |
| Payment status | Payment/order service | Never use a session flag as payment proof |

### 8.2. Permission Caches Must Have TTLs and Invalidation

If performance requires caching entitlements, document the cache TTL and invalidation policy when permissions change. For admin privileges, membership revocation, or account locks, stale caches can create an invalid access window.

You can use a permission version/epoch: every permission change increments `authorizationVersion`; caches/sessions are only valid when their version matches the current source. If using events for invalidation, include reconciliation because messages can be missed.

### 8.3. Permissions Can Depend on Time and Action

A claim like `mfaPassed=true` omits crucial context: when MFA occurred, by which method, for which audience, and whether it is strong enough for the current action. For sensitive operations, check `auth_time`, `acr`, `amr`, or require step-up authentication per policy.

## 9. Handling Serializers and Untrusted Data

### 9.1. Serialization Is Not a Signature

Jackson JSON, Java serialization, or custom serializers merely convert objects to bytes and back. They do not prove the writer had authority or that the payload was not modified. A safe serializer also does not replace authorization.

Never enable unrestricted polymorphic deserialization just to share objects across applications. Prefer DTOs with explicit schemas, type allowlists, and versions. Avoid serializing whole framework object graphs or domain entities into the session.

### 9.2. Protecting Data in Transit and at Rest

- Use TLS between applications and Redis/JDBC endpoints.
- Enable Redis ACLs or database least privilege.
- Restrict network access to the session store.
- Use encryption at rest per infrastructure capabilities if sensitive data requires protection.
- Never log full cookies, session IDs, tokens, or session attributes.
- Purge sensitive data when no longer needed and set reasonable timeouts.

Encryption at rest protects data on storage media/volumes, yet does not stop an authorized application from reading decrypted data. Access control and provenance verification remain essential.

## 10. Revoking Sessions and Permissions When an Application Is Compromised

### 10.1. Deleting Sessions by Principal

If using a repository supporting `FindByIndexNameSessionRepository`, the application can look up sessions by principal and delete session IDs:

```java
Map<String, ? extends Session> sessions =
    sessionRepository.findByPrincipalName(principalName);

for (String sessionId : sessions.keySet()) {
    sessionRepository.deleteById(sessionId);
}
```

Perform this operation only after verifying the principal and administrative authority. If applications share the same session namespace, deleting sessions may log the user out of multiple applications simultaneously. That behavior must be intentionally designed and clearly communicated.

### 10.2. Credential Versions to Block Stale Sessions

When an application or credential is compromised, deleting existing sessions may not suffice if an in-flight request already loaded the session or a session is recreated during processing. A `credentialVersion` or `authorizationVersion` on the user record helps block sessions carrying older versions.

During an incident, increment the version at the source of truth; every reading application must compare the version before allowing sensitive operations. This works system-wide only if every application enforces the same contract. If one application skips the version check, it can still trust stale sessions.

### 10.3. Revoking Tokens and IdP Sessions

Deleting a Spring Session does not automatically revoke OAuth2 refresh tokens, API keys, or IdP SSO sessions. Incident response must enumerate each credential, revoke it at its issuing source, and confirm other applications stop accepting old tokens.

### 10.4. Partitioning the Blast Radius

If application A is compromised, A must not have permission to write all of B's sessions or claims. Separating namespaces, ACLs, database credentials, and issuer keys shrinks the blast radius. An application should not hold a shared issuer's private signing key unless it is authorized to issue assertions for all applications.

## 11. Reference Architecture Examples

### 11.1. SSO with Separate Local Sessions

```mermaid
flowchart TD
    Browser[Browser]
    IdP[OIDC Identity Provider]
    AppA[Orders application]
    AppB[Billing application]
    StoreA[(Orders Spring Session Redis namespace)]
    StoreB[(Billing Spring Session Redis namespace)]
    Authz[Authorization / policy service]
    Browser --> AppA
    AppA -->|OIDC redirect| IdP
    IdP -->|Authorization response| AppA
    AppA <--> StoreA
    Browser --> AppB
    AppB -->|OIDC redirect| IdP
    IdP -->|Authorization response| AppB
    AppB <--> StoreB
    AppA -->|Validated token / policy query| Authz
    AppB -->|Validated token / policy query| Authz
```

Each application has its own local Spring Session. The IdP provides SSO; an authorization service or business data store provides permissions. Orders and Billing do not need to write directly to each other's sessions.

### 11.2. Controlled Session Sharing Within One Security Domain

If a technical requirement mandates session sharing, establish a shared contract:

- List of trusted applications and each application's role.
- Compatible namespace/cookie/serializer.
- Redis ACLs/JDBC permissions granting only necessary privileges.
- Schema version and migration rules.
- Unified principal format and authority mapping.
- Shared revocation, audit, and incident response mechanisms.
- Tests verifying applications cannot escalate privileges beyond their authority.

Never allow a profile-only application to write admin authorities. If `Authentication` must be shared, every application must trust the authentication pipeline that issued it while still enforcing local authorization.

## 12. Testing Trust Boundaries

### 12.1. Forged Attribute Test

1. Application A writes `isAdmin=true` into the session from untrusted input.
2. Access application B using the same session cookie.
3. Verify B does not grant admin privileges based solely on that attribute.
4. Verify B relies on verified `Authentication` and its own policy/ACL.

### 12.2. Namespace and ACL Test

1. Verify Orders only reads/writes `orders:session:*`.
2. Attempt to use Orders' credentials to read or write `billing:session:*`; the operation must be denied.
3. Verify Orders' cookie is not sent to Billing unless sharing is intentional.
4. Verify an application cannot modify another application's session tables/records.

### 12.3. Token Audience Test

1. Issue a valid token for the Orders API.
2. Send that token to the Billing API.
3. Verify Billing rejects it because `aud` is not intended for Billing.
4. Send a token with matching issuer, signature, audience, and scope; verify the request only accesses resources allowed by its scope and ownership.
5. Test expired tokens, wrong issuers, invalid signatures, and future `nbf` values.

### 12.4. Stale Authorization Test

1. Create a session containing the current permission version.
2. Revoke membership or bump `authorizationVersion` at the source of truth.
3. Send requests to each application.
4. Verify stale caches/sessions do not continue granting access beyond the allowed window.
5. Simulate missed invalidation events to test fallback TTL/reconciliation.

### 12.5. Serializer and Payload Test

Test payloads with missing fields, older schema versions, disallowed types, and corrupted data. Applications must reject or handle compatibility per policy; never escalate privileges when decoding fails. Never deserialize arbitrary classes taken from the payload.

### 12.6. Cross-Application Revocation Test

If applications intentionally share sessions, create a session at A then revoke it at B. Verify logout behavior across both applications matches policy. If each application has its own namespace, verify revocation at A does not affect B unless global logout is requested.

## 13. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution steps |
|---|---|---|
| Application B grants admin access based on a session attribute | Trusting `isAdmin`/`role` written by A without verification | Use verified `Authentication`/tokens and B's own policy |
| Two applications accidentally share `SecurityContext` | Matching cookie, namespace, and session keys | Separate namespaces/cookies or explicitly define a shared security domain |
| Redis ACL fails to block A from reading B's sessions | Overly broad ACL key pattern or shared credentials | Create separate ACL users and verify actual key patterns |
| Valid token accepted by the wrong API | Checking only signature/issuer without checking audience | Require `aud` to match the target resource server |
| Revoked privileges still allowed by session | Cache/session holds stale claims | Short TTLs, version checks, invalidation, and authoritative permission sources |
| Cross-tenant access occurs | Trusting `tenantId` from request/session | Derive tenant from verified principal and constrain in queries/ACLs |
| Stale MFA flag still trusted | Not checking timestamp/method/assurance | Verify `auth_time`, `acr`, `amr`, or trigger step-up |
| Another application alters session attributes | Shared store credentials have overly broad write access | Least privilege, separate keys/schemas, and audit writers |
| JSON decodes into an unexpected type | Uncontrolled schema/type metadata | Versioned DTOs, type allowlists, and fail closed |
| Deleting session does not log out of IdP | Local session differs from IdP SSO session | Use OIDC RP-Initiated/Single Logout per provider support |

## 14. Secure Design Checklist

Before sharing sessions or data across applications:

1. Clearly identify which applications belong to the same security domain and which are separate trust boundaries.
2. Default to separate namespaces, cookies, and database/Redis permissions.
3. Never use `role`, `isAdmin`, `tenantId`, `mfaPassed`, or approval flags from a session as proof without verifying provenance and scope.
4. Prefer OIDC/OAuth2 for inter-application authentication and authorization; each resource server verifies issuer, signature, audience, timestamps, and scope.
5. Enforce resource/tenant permissions inside the resource-owning application.
6. When using signed assertions, verify issuer, audience, expiration, keys, scope, and replay policy.
7. When sharing `SecurityContext`, ensure the authentication pipeline, authority mapping, and session lifecycle are uniformly governed.
8. Use Redis ACLs/JDBC least privilege and TLS; namespaces do not replace access control.
9. Version schemas/claims, set TTLs, and invalidate when permissions change.
10. Test forged session attributes, wrong audiences, stale permissions, ACLs, and revocation across applications.
11. Never log raw session IDs, cookies, or bearer tokens.
12. Maintain credential revocation and blast-radius containment procedures when an application is compromised.

Spring Session helps share session state via Redis/JDBC, yet data written by one application does not automatically become authorization proof for another application. Partition sessions by trust domain, restrict store access, verify tokens/assertions by issuer and audience, and enforce authorization in the resource-owning application. Only share sessions or `SecurityContext` directly when the applications share an explicitly aligned authentication, authority, and operational model.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)
- [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
