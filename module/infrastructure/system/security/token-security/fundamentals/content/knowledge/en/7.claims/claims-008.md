# Role or Authority Claim

A resource server receives an access token with a valid signature and the claim `"roles": ["ADMIN"]`. Should the API allow the caller to delete any order? **No.** First, the API must verify the token has the right issuing authority, right audience, and is still valid. Next, the API must interpret the `roles` claim under a trusted contract, map it to application permissions, and check policy against the **specific action and resource**.

This lesson belongs to the **Claims** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on how to interpret **role claims** and **authority claims** in JWT/opaque access tokens, distinguish them from OAuth 2.0 `scope`, build safe authorization rules in OAuth 2.0/OIDC and Spring Security, and handle changing permissions and stolen or replayed tokens.

## 1. A Claim Is an Assertion, Not an Allow Decision

A **claim** is a name–value pair carrying information about a subject, token, or context. In a JWT, claims live in the payload—for example, `iss` (issuer), `sub` (subject), `aud` (audience), `exp` (expiration time), and permission-related claims.

Claims such as `roles` or `authorities` can describe permissions associated with a principal, yet they are only meaningful when **the issuer and consumer agree on how to interpret them**. You cannot infer that someone is allowed to perform any action merely because the payload contains the string `ADMIN`.

Suppose the following token was issued for an orders API:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "iat": 1795410000,
  "exp": 1795410900,
  "scope": "orders.read",
  "roles": ["ORDER_MANAGER"],
  "tenant_id": "tenant-vn"
}
```

This is an **illustrative payload**, not a complete signed JWT; `roles` and `tenant_id` are claims defined by a hypothetical system's convention. An API must answer three separate questions:

1. **Is the token trustworthy and intended for this API?** Verify signature or introspection status, `iss`, `aud`, `exp`, and token type.
2. **What do the claims mean?** What role does `ORDER_MANAGER` play in `orders-api`, within which tenant, granted by whom, and is it still trusted right now?
3. **Is the specific action permitted?** Are `orders.read`, the appropriate role, and the record's ownership/tenant/policy conditions simultaneously satisfied?

**Successful authentication does not imply successful authorization.** A token may be valid while the principal is not allowed to read someone else's order or approve a transaction above a threshold.

## 2. Distinguishing Role, Authority, Permission, and Scope

Four terms frequently appear together yet are not identical:

| Concept | Meaning | Example | Key Point to Remember |
|---|---|---|---|
| **Role** | A grouping of responsibilities/privileges in an organization's or application's RBAC model. | `ORDER_MANAGER`, `SUPPORT_AGENT` | Role names and applicability boundaries are defined by the system. |
| **Permission** | The capability to perform a specific action under a permission model. | `orders.approve`, `invoices.export` | May be granted via a role or directly via policy. |
| **Authority** | A mapped permission/attribute concept evaluated by a framework when making decisions. | `ROLE_ORDER_MANAGER`, `SCOPE_orders.read` | In Spring Security, typically `GrantedAuthority`; can represent a role, scope, or other privilege. |
| **OAuth 2.0 scope** | Access scope granted by the authorization server to a client/token in an OAuth flow. | `orders.read` | Scope does not necessarily reflect all business permissions on individual records. |

**Role** typically describes **the principal's role**; **scope** typically bounds **the access granted to the client/token**. For example, if an employee holds the `ORDER_MANAGER` role while the client was only granted `orders.read`, you cannot infer that the current token is permitted to perform `orders.approve`.

Conversely, a client granted the `orders.approve` scope does not mean every user of that client is a manager authorized to approve orders. An API can require **both scope and role**, then check tenant, approval limits, order state, and object-level permissions.

In Java/Spring Security, `GrantedAuthority` is an internal permission representation used by the framework for evaluation. It is **not a mandatory standard JWT claim named `authorities`**. Deciding which claim maps to `GrantedAuthority` is a resource server configuration decision.

## 3. Are Role Claims Standardized in OAuth 2.0/OIDC?

**OAuth 2.0 does not require access tokens to be JWTs** and does not mandate that every issuer include a `role` or `authorities` field. For JWT access tokens, the **RFC 9068** profile permits claims representing groups, roles, and entitlements such as `groups`, `roles`, and `entitlements` where appropriate, yet the recipient must still define exact semantics and processing policies.

**OIDC** uses the **ID token** to communicate identity authentication results to the **client**. An ID token may contain extended claims depending on the system, yet OIDC Core does not define a universal mandatory list of roles/authorities for all applications. **Never send an ID token to a resource API in place of an access token**, even if it contains `roles` or has a valid signature.

Names and formats can vary by issuer or product:

| Representation | Example | Proper Handling |
|---|---|---|
| Top-level roles array | `"roles": ["ORDER_MANAGER"]` | Only read when the configured token profile and issuer support it. |
| Authorities array | `"authorities": ["orders:approve"]` | Requires an explicit mapping table/semantics; never assume a universal standard. |
| Groups | `"groups": ["team-finance"]` | Group membership is not automatically equivalent to permission without a mapping policy. |
| Specific permissions | `"permissions": ["orders.read"]` | A system extension claim; validate source and scope of applicability. |
| Nested role structure | `resource_access.orders-api.roles` | Decode only per a schema agreed upon with the issuer/provider. |

Example of a **provider-style structure**, not a required format for all JWTs:

```json
{
  "realm_access": {
    "roles": ["offline_access", "user"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["ORDER_MANAGER"]
    }
  }
}
```

If an API uses roles dedicated to `orders-api`, pulling every role from `realm_access` or another client's `resource_access` and merging them into API admin rights is unsafe. Select the exact namespace, audience, and configured profile. Never guess claim schemas from an arbitrary token.

## 4. Claim Provenance and the Trust Chain

A safe verification pipeline looks like this:

```mermaid
flowchart TD
    A[API Policy: trusted issuer, audience, and token profile] --> B[Receive access token]
    B --> C{Verify signature or introspection}
    C -- Invalid --> X[401 Unauthorized]
    C -- Valid --> D{Right issuer, audience, token type, and expiration}
    D -- No --> X
    D -- Yes --> E[Read scope and role claims per trusted schema]
    E --> F[Controlled mapping to authorities]
    F --> G{Sufficient action privileges and right tenant/resource}
    G -- No --> Y[403 Forbidden or 404 per policy]
    G -- Yes --> Z[Allow operation]
```

For **JWT access tokens**, the API must verify the signature using keys bound to a trusted issuer, restrict algorithms to an allowlist, and validate `iss`, `aud`, `exp`, `nbf` if present, and **token type** semantics. Base64URL decoding and reading `roles` **is not token verification**. When using JWT access tokens per RFC 9068, `typ` such as `at+jwt` helps distinguish token types per profile; never assume every provider emits the exact same header.

For **opaque access tokens**, the API has no JWT payload to read directly. It typically validates the token via **OAuth 2.0 Token Introspection** (RFC 7662) at a trusted authorization server:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900,
  "roles": ["ORDER_MANAGER"]
}
```

`roles` in the response above is an **illustrative extension field**, not a mandatory RFC 7662 field. The API must check `active`, response source, audience, and permissions; if critical metadata is missing, do not guess permissions. Introspection must use HTTPS, appropriate resource server authentication, and endpoint protection policies.

A validly signed claim only proves it came from a **verified source**. If the authorization server pulls roles from a profile attribute that users can edit themselves, a valid signature still does not make that role trustworthy authority. Therefore, governing **the source of roles** at the IdP/AS and the allowlist of claims permitted to map into authorities is just as critical as the signature.

## 5. Rules for Mapping Claims to Authorities

A system should maintain an **explicit mapping contract** between the issuer and the API. Example:

| Verified Input | Mapped Authority in `orders-api` | Condition |
|---|---|---|
| Scope `orders.read` | `SCOPE_orders.read` | Scope was issued for an access token with `aud = orders-api`. |
| Scope `orders.approve` | `SCOPE_orders.approve` | Client/token was granted the approval operation scope. |
| Role `ORDER_MANAGER` | `ROLE_ORDER_MANAGER` | Role appears in the approved claim for this issuer and resource. |
| Role `SUPPORT_AGENT` | `ROLE_SUPPORT_AGENT` | Support permissions and tenant/object boundaries are explicitly defined. |
| Unrecognized role | **Do not map to privileged rights** | Default deny for undefined permissions. |

Mapping rules must specify **data types** (array of strings vs. space-delimited string), **casing**, **authority prefixes**, **namespaces**, and how invalid values are handled. Never automatically grant elevated authority for arbitrary strings in an array.

Common mistakes:

- Double-prefixing `ROLE_`: the claim already contains `ROLE_ADMIN`, and the converter turns it into `ROLE_ROLE_ADMIN`.
- Calling `hasRole("ADMIN")` when only `SCOPE_admin` was issued. These two authorities are different.
- Treating `groups=["admin"]` from an arbitrary issuer as equivalent to the application's `ROLE_ADMIN`.
- Arbitrarily stripping prefixes or lowercasing strings, causing two distinct permissions to collide.
- Merging roles across **multiple clients, APIs, or tenants** into a single boundary-free global set.
- Assigning a sensitive default role when a claim is missing "for backward compatibility."

**Default principle:** unknown claims, malformed values, or undefined roles **must not automatically grant permissions**. Some applications assign basic baseline capabilities to authenticated principals under explicit policy, yet must never infer elevated privileges from missing or malformed data.

## 6. Scope and Role Working Together in an Authorization Decision

Consider a scenario where `user-an` holds the `ORDER_MANAGER` role, yet the token only has scope `orders.read`. When calling `POST /orders/42/approve`, the API can enforce:

```text
Order approval requirements:
  - Token is a valid access token, aud = orders-api.
  - Token was granted the orders.approve scope.
  - Principal holds the ORDER_MANAGER role in the target tenant.
  - Order falls under the manager's assigned scope.
  - Order is currently in an approvable state.
  - Amount does not exceed the principal's approval limit.
```

Having the role alone is insufficient if **the current grant does not permit the approval scope**. Having the scope alone is insufficient if **the principal lacks the business role/permission**. The subject must satisfy all conditions required by actual policy.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API
    participant POL as Policy / Order data
    U->>C: Request approval
    C->>API: POST /orders/42/approve + Bearer access token
    API->>API: Check issuer, audience, expiration, token type
    API->>API: Map scopes and roles to authorities
    API->>POL: Check tenant, assignment, limit, status
    POL-->>API: Insufficient permission on order
    API-->>C: 403 Forbidden
```

For read operations, RBAC can be combined with ABAC or ReBAC:

- **RBAC:** role `ORDER_READER` or `SUPPORT_AGENT` qualifies for evaluating read access.
- **ABAC:** read allowed only if `order.tenantId` belongs to a valid tenant and `order.status` permits it.
- **ReBAC:** a manager may read orders belonging to members of teams they supervise.

**Never use route-level role checks as a complete substitute for object-level permission checks.** A classic flaw is an API verifying `ROLE_SUPPORT_AGENT` and then executing `findById(orderId)` without constraining tenant or ownership. This creates a broken object-level access vulnerability (BOLA/IDOR).

## 7. Claim Mapping Example in Spring Security

In Spring Security, `Authentication` typically holds the principal and a set of `GrantedAuthority`. With OAuth2 Resource Server JWT, the default converter maps the `scope`/`scp` claim to `SCOPE_<scope>` authorities. A custom `roles` claim is **not automatically interpreted as `ROLE_...`** unless the application configures an appropriate converter.

Suppose a trusted issuer emits a `roles` array as in the opening example. The illustrative configuration below preserves both scopes and roles:

```java
@Configuration
@EnableMethodSecurity
public class TokenAuthoritiesConfig {

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtGrantedAuthoritiesConverter scopeConverter =
                new JwtGrantedAuthoritiesConverter();

        JwtGrantedAuthoritiesConverter roleConverter =
                new JwtGrantedAuthoritiesConverter();
        roleConverter.setAuthoritiesClaimName("roles");
        roleConverter.setAuthorityPrefix("ROLE_");

        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(jwt -> {
            List<GrantedAuthority> authorities = new ArrayList<>();
            authorities.addAll(scopeConverter.convert(jwt));
            authorities.addAll(roleConverter.convert(jwt));
            return authorities;
        });
        return converter;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            JwtAuthenticationConverter jwtConverter) throws Exception {

        http.authorizeHttpRequests(requests -> requests
                .requestMatchers("/orders/**").authenticated()
                .anyRequest().denyAll());

        http.oauth2ResourceServer(oauth2 -> oauth2.jwt(
                jwt -> jwt.jwtAuthenticationConverter(jwtConverter)));

        return http.build();
    }
}
```

The code above illustrates **configuration** in Spring Security 6.x (`import` statements are omitted), assuming dependencies are present and the resource server has trusted issuer/JWK configured. **The `orders-api` audience must be validated per the application's validator configuration**; never assume the default setup checks your desired audience. If the project uses opaque tokens, introspection and appropriate authority mapping are needed instead of the JWT converter above.

Once the token is verified and mapped, authorities may include:

```text
scope = "orders.read"          -> SCOPE_orders.read
roles = ["ORDER_MANAGER"]      -> ROLE_ORDER_MANAGER

hasAuthority("SCOPE_orders.read")  -> checks mapped scope
hasRole("ORDER_MANAGER")           -> checks ROLE_ORDER_MANAGER
```

In Spring Security, `hasRole("ORDER_MANAGER")` looks for the authority `ROLE_ORDER_MANAGER` by default, whereas `hasAuthority("ORDER_MANAGER")` looks for exact `ORDER_MANAGER`. That is **framework semantics**, not a JWT format rule.

Method security example separating operation permissions from resource permissions:

```java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView getOrder(UUID id, JwtAuthenticationToken auth) {
        String subject = auth.getToken().getSubject();
        // Query must be scoped by verified principal and tenant.
        Order order = repository.findReadableByIdAndSubject(id, subject)
                .orElseThrow(() ->
                    new ResponseStatusException(HttpStatus.NOT_FOUND));
        return OrderView.from(order);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.approve') and hasRole('ORDER_MANAGER')")
    public void approveOrder(UUID id, JwtAuthenticationToken auth) {
        // Must still verify tenant, managerial assignment, approval limit,
        // and order state within the business transaction.
        // Perform approval only after authorization passes.
    }
}
```

This is an illustrative example with hypothetical `OrderRepository`, `OrderView`, and `Order`; `approveOrder` intentionally only marks where checks occur and is **not a complete approval implementation**. In production, implement full object and policy checks rather than mistaking comments for active defenses. With multiple issuers or tenants, never match `sub` alone without binding to the issuer or a trusted internal principal identifier.

## 8. Role Claims in Multi-Tenant and Multi-Issuer Systems

One person may be `ADMIN` in **tenant A** while being an ordinary member in **tenant B**. If a token contains:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "roles": ["ADMIN"],
  "tenant_id": "tenant-a"
}
```

The API must not infer system-wide administrative privileges. Questions to clarify:

1. Is `ADMIN` a **global role or a tenant-scoped role**?
2. Is `tenant_id` a trusted claim from the issuer or a caller-modifiable parameter?
3. If a request targets a tenant B resource, does the API block cross-tenant access?
4. Does this role apply to `orders-api` or to another client/application?
5. With multiple issuers, is `user-123` from issuer A the same account as `user-123` from issuer B?

In many systems, the **(issuer, subject)** pair serves as the baseline identity, which is then mapped to an internal principal and tenant boundary. For multi-tenant data, APIs should enforce tenant checks at both the policy layer **and** resource queries—e.g., `findByIdAndTenantId(...)` alongside required ownership/relationship checks.

Structuring roles by resource/tenant reduces confusion, provided the token profile, data source, and mapping rules are tightly controlled. Avoid mapping every claim containing `admin` to `ROLE_ADMIN` regardless of namespace.

## 9. Service Accounts and Client Credentials

Not every access token represents a human user. The OAuth 2.0 `client_credentials` flow is commonly used between services; the principal may be a **client/service**. If a token carries `roles=["ORDER_PROCESSOR"]`, the API must recognize this as a role granted to a **service client** and constrain it to the service's exact audience, endpoints, and workflows.

Policy examples:

| Principal | Token Scope | Role / Authority | Operations to Evaluate |
|---|---|---|---|
| User `user-123` | `orders.read` | `ROLE_ORDER_READER` | Read orders within authorized scope. |
| Service `shipping-worker` | `orders.shipment.update` | `ROLE_SHIPPING_SERVICE` | Update shipment status per service contract. |
| Service `billing-worker` | `invoices.write` | `ROLE_BILLING_SERVICE` | Write invoices within processing scope. |

A service role **must never be treated as a human user's role**. When a service calls on behalf of a user, distinguish the **actor** (executing service) and the **subject** (represented user) according to the active token profile/delegation contract. Never attach client roles to a user or vice versa.

## 10. Roles and Permissions Changing After Token Issuance

A JWT access token can carry roles as of issuance time:

- 09:00: `user-123` holds `ROLE_ORDER_MANAGER`; an access token is issued valid for 15 minutes.
- 09:05: an administrator revokes the manager role.
- 09:07: the token is still unexpired and still carries the old role claim.
- 09:15: the token expires, yet expiration is **not an instant revocation mechanism**.

If the API only validates the signature and roles inside the JWT, an authorization decision at 09:07 relies on a **stale permission snapshot**. Strategies depending on sensitivity:

| Approach | Benefit | Limitation |
|---|---|---|
| Short-lived access tokens | Limits how long stale roles survive in tokens. | Does not guarantee immediate updates. |
| Live role/ACL lookup for sensitive operations | Reflects permission changes closer to execution time. | Increases dependency on policy data stores and latency. |
| Opaque tokens / introspection | AS can return status/permissions per current policy. | Freshness depends on response contents, caching, and AS config. |
| Denylist / versioning / supplemental introspection | Supports rapid invalidation in some architectures. | Requires distributed state management and operational overhead. |
| Refresh token revocation/rotation | Prevents or limits minting new access tokens. | Does not inherently invalidate already-issued access tokens. |

Authorization must consider **current permissions on the resource**, not merely roles at login time. For sensitive actions, checking up-to-date roles, resource state, and whether the user remains authorized can matter more than whether the token has expired.

## 11. Security Risks and Mitigations

| Design Flaw | Risk | Protection |
|---|---|---|
| Reading `roles` from an unverified JWT. | Attackers tamper payload to `ADMIN`. | Verify signature/issuer/audience/token type before trusting claims. |
| Using ID tokens as access tokens because ID tokens contain roles. | Audience confusion; crossing authentication/authorization boundaries. | Clients consume ID tokens; APIs accept only matching access tokens. |
| Trusting roles sourced from user-editable profile attributes. | Privilege escalation despite valid token signature. | Govern role provisioning at IdP/AS and trusted claim sources. |
| Merging roles across multiple APIs or tenants. | Privileges from resource A used at B. | Namespace by resource/tenant, map explicitly, and validate audience. |
| Checking only `ROLE_ADMIN` without owner/tenant checks. | BOLA/IDOR; unauthorized record access. | Enforce resource-level policies and scoped data queries. |
| Ignoring role revocation. | Stale privileges persist until token expiry/cache refresh. | Shorten TTLs and verify live policy at high-risk points. |
| Logging raw bearer tokens to debug roles. | Credentials leaked in logs and replayable. | Log only decision codes, reference issuer/subject, and policy version as needed. |
| Assuming bearer token holder is the account owner. | Stolen tokens can still call APIs. | HTTPS, secure storage, minimal scopes, short tokens, DPoP/mTLS sender binding where appropriate. |

**Entropy and signatures do not prevent replay by themselves.** Even with a validly signed JWT or high-entropy opaque token, anyone acquiring a bearer token can reuse it while valid. The broader the role claim, the larger the potential damage; prioritize least privilege, narrow audiences, token protection, and anomaly detection.

## 12. Verifying Behavior, Error Codes, and Audit Logging

For APIs using Bearer tokens, common scenarios lead to:

| Scenario | Typical Outcome | Notes |
|---|---|---|
| Missing token on an authenticated endpoint. | `401 Unauthorized` | Principal cannot be authenticated. |
| Wrong signature, issuer, audience, token type, or expired. | `401 Unauthorized` | Credential not accepted for this API. |
| Valid access token lacking required scope. | `403 Forbidden` | Can return `insufficient_scope` per RFC 6750. |
| Valid token and scope, lacking required role. | `403 Forbidden` | Principal authenticated, operation denied. |
| Sufficient scope and role, resource in another tenant. | `403` or `404` per policy | Avoid disclosing record existence if hiding it is required. |
| Role/policy source failing and unable to evaluate. | Deny under fail-safe policy | Never default to `PERMIT` on error. |

When testing claim mapping in Spring Security, verify meaningful cases:

1. Token with only `scope=orders.read` yields `SCOPE_orders.read` and does **not** automatically yield `ROLE_ORDER_MANAGER`.
2. Token with `roles=["ORDER_MANAGER"]` from a trusted issuer yields `ROLE_ORDER_MANAGER`, and `hasRole("ORDER_MANAGER")` behaves as configured.
3. Tokens missing `roles`, carrying unknown roles, or with invalid `roles` formats never grant sensitive permissions.
4. Token with valid signature but wrong `aud` is rejected **before** role mapping.
5. Tenant A manager accessing a tenant B record is denied.
6. Revoked tokens / changed permissions reflect the expected latency of the chosen cache/token strategy; never assume instant propagation without verification.
7. Service accounts are not granted human user privileges due to a `roles` claim.
8. Logging/audit pipelines **never emit raw access tokens, refresh tokens, or ID tokens**.

For authorization audits, log at minimum the **verified reference issuer and subject**, principal type, action, resource type, required tenant, policy/version, `PERMIT`/`DENY` decision, and reason code. Clearly distinguish roles read from tokens vs. roles looked up from live policy; logging entire JWTs or unnecessary PII only increases risk.

## 13. Application Scenarios and Self-Assessment

**Scenario A — Valid token, insufficient permissions:** An employee has `roles=["ORDER_MANAGER"]`, the access token only carries scope `orders.read`, and they call `POST /orders/42/approve`. If policy requires both `orders.approve` and the manager role, the API must **deny** despite the valid role.

**Scenario B — Claim belonging to another client:** A JWT has `resource_access.billing-api.roles=["ADMIN"]`. The orders API must not map `billing-api`'s role into orders admin privileges just because they share an issuer.

**Scenario C — Record-level permissions:** A token has scope `orders.read` and role `SUPPORT_AGENT`, yet the order belongs to another tenant; policy only allows support within the user's own tenant. The API must **deny** unless an explicitly approved cross-tenant rule applies.

**Scenario D — ID token carrying roles:** A client receives an ID token upon login containing `roles=["ORDER_MANAGER"]`. The client must not send the ID token to a resource API as an access token; the API must validate token type and audience.

**Scenario E — Revoked role:** The manager role is removed at 09:05, while the JWT expires at 09:15. Explain why successful signature verification does not guarantee current permissions, and propose a policy for a high-value approval transaction.

Self-check questions:

1. How does a role differ from an authority in Spring Security? Which authority name does `hasRole("ADMIN")` look for?
2. Why is `scope=orders.read` not automatically equivalent to `ROLE_ORDER_MANAGER`?
3. When is `roles` a trusted source, and when is it merely unverified data?
4. Why must `aud` and token type be checked before using a role claim?
5. What else must a multi-tenant API check beyond the `ADMIN` role?
6. Why does shortening access token lifetimes not completely solve stolen bearer token reuse?

## 14. Key Takeaways

- **Role** describes an organizational/app role; **permission** describes an action; **scope** constrains OAuth-granted access; **authority** is the representation evaluated by a framework during authorization.
- `roles`, `authorities`, and `permissions` claims **do not share universal semantics across all issuers**. Define the token profile, provisioning source, and mapping rules.
- Only use claims after an **access token** is verified for source, audience, token type, and lifetime. **ID tokens** are for OIDC clients, not API access passes.
- **Scope and role do not replace object-level authorization**: owner, tenant, state, and limits must still be checked per policy.
- **Roles have a lifecycle**: permissions can change before a token expires; choose update/revocation and re-check strategies aligned with risk.
- A leaked bearer token can still be **replayed** even with valid role claims; apply least privilege, HTTPS, secure storage, and sender-binding mechanisms where appropriate.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access tokens, refresh tokens, and access delegation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, audience, scopes, and authorization claims where applicable.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): status and metadata of opaque/access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, identity authentication, and validation rules.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): secure issuance, usage, revocation, and defense against stolen/replayed tokens.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) and [Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): mapping JWTs to `GrantedAuthority` and enforcing access control.
