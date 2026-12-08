# Client, gateway, identity provider, and API service

A secure API architecture needs to clearly define what the client, API gateway, identity provider (IdP), and API service are responsible for, which data they trust, and where permissions are checked. These four components work together, but they do not replace one another's roles:

- **Client** initiates requests and holds credentials within the scope the application can protect; all input from the client must be treated as untrusted.
- **Identity provider / Authorization Server** authenticates the user or client, manages sessions, and issues tokens according to OAuth 2.0 / OpenID Connect (OIDC).
- **API gateway** is the centralized entry point for routing and enforcing edge controls such as TLS, rate limits, request size limits, and coarse-grained access policies.
- **API service** verifies the caller's identity, checks function-level and object-level permissions, validates data, enforces business rules, and protects data.

A request passing through the gateway does not mean it is automatically valid. The API service must still verify the access token or workload identity, check the appropriate audience/scope, and decide whether the caller is allowed to operate on the specific resource. This is a critical boundary to prevent BOLA/IDOR, broken function-level authorization, and direct access paths that bypass the gateway.

## 1. Overall architecture overview

Reference diagram for an API platform with external clients, a gateway, an IdP, and backend services:

```mermaid
flowchart LR
    C[Web / Mobile / Partner Client]
    IDP[Identity Provider / Authorization Server]
    GW[API Gateway]
    API[API Service / Resource Server]
    DB[(Service-owned Data Store)]
    KMS[Signing Key in KMS / HSM]
    JWKS[Public JWKS Endpoint]
    AUDIT[Audit / Monitoring]

    C -->|1. Authenticate / obtain token| IDP
    IDP <--> KMS
    IDP --> JWKS
    C -->|2. HTTPS + access token| GW
    GW -->|3. Route + edge controls| API
    API -->|4. Fetch / cache public signing keys| JWKS
    API -->|5. Scoped query / business operation| DB
    GW --> AUDIT
    API --> AUDIT
    IDP --> AUDIT
```

This diagram illustrates the logical components. In a real deployment, the gateway may verify tokens upfront to reject requests early; the API service still needs to verify credentials according to its trust model. For JWTs, the service can verify the signature using public keys cached from JWKS; for opaque tokens, the service can use introspection or an organization-approved verification mechanism.

### 1.1. Trust boundaries

The entire path should not be treated as a single trust zone. There are at least these boundaries:

1. Client and Internet.
2. Client and IdP.
3. Client and gateway.
4. Gateway and API service.
5. Service and another service.
6. Service and database/cache/object storage.
7. Service and broker/worker.
8. Workload and KMS/secret manager.

Each boundary must define mutual identity, channel protection mechanisms, data allowed to cross, and behavior when verification fails.

### 1.2. Two types of identity that often coexist

Within a single request, there may be:

- **End-user identity:** the user performing the action, for example user A.
- **Workload/client identity:** the application or service sending the request, for example a mobile app, partner integration, or orders API.

The two identities answer two different questions. The fact that a client application is allowed to call the API does not mean the current user is allowed to read every order. Similarly, the fact that a user has permission to read an order does not mean any arbitrary workload is allowed to impersonate that user.

## 2. Responsibilities and limits of each component

| Component | Primary responsibilities | Should not be treated as |
|---|---|---|
| Client | Store tokens securely, send requests per contract, handle sessions and errors | A trusted source to assert user ID, tenant, role, or permissions |
| IdP / Authorization Server | Authenticate principals, manage clients, issue/revoke tokens, provide signing keys | The place that decides every object-level business rule for each API |
| API Gateway | TLS, routing, request limits, coarse-grained access, rate limiting, WAF, and telemetry | The sole layer preventing BOLA or protecting the backend when bypass paths exist |
| API Service | Validate token/caller, function/object authorization, validation, business rules, and data protection | A component allowed to trust any header forwarded by the gateway/client |
| Database / Storage | Enforce credentials/roles, tenant isolation, constraints, and encryption by design | A layer that can rely on the gateway to skip service authorization |

Controls can be implemented across multiple layers. For example, both the gateway and the service verify the JWT, yet the service must still enforce its own policy on the object. Defense in depth is only effective when each layer has concrete responsibilities, not when every layer assumes another layer has already checked.

## 3. Client: the starting point of a request

A client can be a browser SPA, server-rendered web application, mobile app, desktop app, partner system, or a service calling an API. Each type differs in its ability to keep secrets and how it authenticates.

### 3.1. Browser SPA

An SPA running in the user's browser is a public client. A client secret embedded in a JavaScript bundle cannot be protected; a user or attacker can read it.

With OAuth 2.0 / OIDC, SPAs typically use the Authorization Code Flow with PKCE:

1. The client generates a random `code_verifier` with suitable entropy, computes `code_challenge` using S256, and generates a random `state` value.
2. For OIDC, the client also generates a `nonce` and stores the transaction values to verify on callback.
3. The client redirects the user to the IdP's authorization endpoint.
4. The IdP authenticates the user and performs consent/authorization if needed.
5. The IdP redirects back to the registered callback URI with the authorization code and `state`.
6. The client verifies `state` and exchanges the code along with `code_verifier` for tokens; the client verifies `nonce` in the ID token per OIDC.
7. The client sends the access token to the API over HTTPS.

PKCE binds the authorization code to the client that initiated the flow, helping reduce the risk of code interception. It does not turn an SPA into a confidential client and does not protect tokens if JavaScript/XSS has been compromised.

### 3.2. Web application with a backend

In the Backend for Frontend (BFF) model, the browser holds a BFF session cookie; the backend holds the tokens and calls the API on behalf of the browser. Cookies should have appropriate `Secure`, `HttpOnly`, and `SameSite` attributes along with CSRF protection matching how the application authenticates requests.

Advantages of a BFF:

- Access/refresh tokens do not need to reside in the browser's JavaScript runtime.
- The backend can manage refresh, rotation, and logout.
- The browser only communicates with the application's origin.

A BFF still requires authorization at the API service. A BFF session cookie does not by itself prove the user has permission on every object. CSRF protection, session fixation protection, XSS defense, and backend authorization are still required.

### 3.3. Native mobile app

A mobile app is also a public client; do not embed a fixed client secret in the app binary. Use the system browser and Authorization Code + PKCE following OAuth for native apps guidance. Redirect URIs must be registered and protected against another app hijacking the callback.

Tokens should be stored in the operating system's secure storage when persistence is needed. Avoid logging tokens or placing tokens in the clipboard, analytics events, or URLs. Do not treat a client-sent device ID or app version as proof of authentication.

### 3.4. Partner or machine client

A partner integration or backend workload can be a confidential client if it is capable of holding credentials securely. Use an appropriate mechanism such as `client_credentials`, `private_key_jwt`, mTLS, or workload identity federation according to the trust model. `client_credentials` represents the workload/client itself; it does not inherently create a user identity or delegated permissions on behalf of a user.

Do not grant broad permissions just because the client is a partner. Credentials must be tied to a specific partner/service, with a clear audience, least-privilege scopes, expiry/rotation, and audit logging.

### 3.5. Client input is always untrusted

The following values can be modified by a user or malware:

- `userId`, `tenantId`, `accountId`, `ownerId`.
- Role, permission, `isAdmin`, `isInternal`.
- Price, discount, payment status, or approval status.
- `X-Forwarded-*`, `X-User-*`, `X-Tenant-*` if not managed by the gateway under a trust contract.
- Resource ID, pagination, filter, sort, and callback URL.

The server must obtain identity from the verified authentication context and check object relationships on the server. The client may send a resource ID to indicate the target object to operate on; that ID does not prove access rights.

## 4. Identity Provider and Authorization Server

The IdP authenticates the user or client and provides tokens/identity assertions to other components. In OAuth 2.0, the authorization server issues access tokens; OIDC adds the ID token and user authentication claims.

### 4.1. Authentication and authorization

Distinguish between:

- **Authentication:** who is the principal, or which client is connecting?
- **Authorization:** which actions is that principal allowed to perform on which resources?

The IdP typically verifies passwords, passkeys, MFA, federated identity, or client credentials. It may include scopes/roles in the token, but the API service must still apply policies based on the resource and business context.

For example, a user with the `orders.read` scope may be allowed to call the order-reading API group. The service still needs to check whether the order belongs to that user's tenant/owner/share scope.

### 4.2. OAuth 2.0 and OpenID Connect

OAuth 2.0 is a resource access authorization framework; OIDC is an identity layer on top of OAuth 2.0. The ID token is intended for the client to learn the authentication result and user claims. The access token is intended for the resource server/API.

Do not send an ID token to an API instead of an access token. The API service must validate the access token against the audience and profile intended for that specific API.

### 4.3. Essential token claims

An access token may contain claims such as:

| Claim | Meaning | Check at resource server |
|---|---|---|
| `iss` | Issuer | Must be a trusted issuer |
| `sub` | Subject/principal | Map to user/client per contract |
| `aud` | Audience | Must include the API handling the request |
| `exp` | Expiration | Reject expired tokens |
| `nbf` | Not before | Reject tokens not yet valid |
| `iat` | Issued at | Used for time policies/investigation |
| `scope` or `scp` | Delegated permissions | Map according to an agreed convention |
| `client_id` / `azp` | Client application | Identify calling application per token profile |
| `tenant` / custom claim | Tenant context | Trust only if issuer and claim mapping are verified |

Not every token has the same claims or the same claim names. Define a token profile between the IdP and the resource server, and avoid guessing claims.

### 4.4. Token lifetime, refresh, and revocation

Access tokens should have a lifetime suited to the risk level and the client's ability to refresh. Long-lived tokens increase the window during which an attacker can use a stolen token. Refresh tokens need tighter protection than access tokens; apply rotation/reuse detection and revocation according to the IdP's capabilities.

With offline-verified JWTs, logging out or revoking at the IdP usually does not immediately inform every resource server that the token has been revoked. Options include short-lived access tokens, introspection, controlled denylist/revocation signals, or session/version claim mechanisms. Choose based on latency, availability, and acceptable revocation window requirements; do not claim JWTs can be revoked instantaneously if the service only checks signature and expiry.

With opaque tokens/introspection, active status can be checked centrally, but caching results still creates a revocation window. Cache TTL must be governed by policy.

### 4.5. Tokens must have the right audience

A token issued for API A should not automatically be accepted by API B. The resource server must check `aud` and issuer. If API B needs to be called, the client/service should obtain a token intended for API B via authorization server policy or token exchange.

Checking only that the signature is valid is not enough. A token can be properly signed yet issued for a different resource, an unaccepted issuer, or a client not permitted to call this API.

### 4.6. Signing keys and JWKS

For asymmetrically signed JWTs, the IdP holds the private signing key and publishes public keys via JWKS. The API service uses the public key to verify the signature.

Practices:

- Pin the issuer and configure the JWKS URI from a trusted source; do not fetch arbitrary key URLs from the token.
- Allow only algorithms in the token profile's allowlist.
- Handle unknown `kid` values per policy; allow bounded JWKS refresh when keys have just rotated.
- Cache public keys with a reasonable TTL, supporting overlap during rotation.
- Do not reuse keys between token signing and unrelated purposes.
- Monitor key rotation and propagation time to gateways/services.

Do not automatically fetch JWKS from a URL in a `jku` header or an attacker-controlled claim unless the profile allows it and enforces a strict allowlist.

### 4.7. Opaque tokens and introspection

Opaque access tokens do not contain self-verifiable claims like JWTs. The resource server can call the authorization server's introspection endpoint to learn whether the token is still active and retrieve required metadata.

The advantage is that token status can be checked centrally; the drawback is added network dependency and latency. Caching introspection results requires balancing performance against revocation speed. When the IdP/introspection endpoint is unavailable, the service must have a clear failure policy and must not treat tokens as valid by default.

## 5. API Gateway: entry point and edge controls

The gateway typically sits in front of multiple API services to route traffic and apply shared policies. It offloads repetitive controls and provides a point of traffic observability.

### 5.1. Appropriate gateway responsibilities

- TLS termination or TLS pass-through according to architecture.
- Routing by host/path/version.
- Request size, header size, timeout, and connection limits.
- Rate limiting/quotas by client, principal, IP, or route.
- WAF/bot protection and certain protocol checks.
- CORS policy if the gateway manages the browser edge.
- Preliminary token verification or coarse-grained request-level authorization.
- Standardized correlation IDs and telemetry.
- Blocking non-public routes and allowing only appropriate networks/workloads.

### 5.2. The gateway does not replace service authorization

The gateway typically lacks sufficient business context to decide:

- Is user A allowed to read a specific order ID?
- Is the user allowed to view an account belonging to another tenant?
- Can this payment be refunded in its current state?
- Does the caller have permission to modify the `riskStatus` field?
- Has a command already been executed previously?

These decisions belong to the API/domain service. Relying solely on the gateway allows bypass paths such as internal routes, misconfigurations, alternate ingresses, or message listeners to circumvent policy.

### 5.3. Direct backend access and network boundaries

Backend services should not be exposed directly to the Internet if the design requires the gateway as the ingress. However, a private network does not by itself prove a request is valid. A compromised internal workload can still call other services.

Controls should include:

- Private ingress/service networks and firewalls/security groups.
- Allowing only authorized gateways/workloads to connect to appropriate endpoints.
- mTLS or workload identity between the gateway and backend when caller verification is needed.
- Independent verification of end-user tokens or delegated identities by the API service per contract.
- Testing both the gateway path and permitted internal backend paths.
- Blocking unintended access paths at load balancers, service meshes, and cluster ingresses.

### 5.4. Gateway identity headers

Some gateways can add headers such as `X-Authenticated-User`, `X-Principal`, `X-Tenant`, or `X-Scopes`. Such headers are trustworthy only if:

1. The gateway strips any headers of the same name sent by the client before creating new values.
2. The backend accepts requests only from authenticated gateways/workloads.
3. The gateway-to-backend channel is protected and the gateway's identity is verified.
4. Header format, issuer, expiry, and semantics are clearly specified.
5. The backend does not accept the same headers from other ingresses or direct clients.

Even when these conditions are met, decide whether the header is an identity assertion or merely metadata. For critical permissions, a signed assertion or a token with an audience/service identity is usually easier to verify than plain headers.

Do not take `X-User-ID` or `X-Role` directly from the client as the authentication context.

### 5.5. Forwarding headers and proxy trust

`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` can be spoofed if the proxy chain is misconfigured. Only trust headers overwritten by proxies on a trusted proxy list. Do not use an IP from an arbitrary header as the sole basis for authorization or fraud decisions.

The gateway must normalize headers, strip disallowed values, enforce size limits, and avoid forwarding unnecessary credentials/secrets.

## 6. API Service as Resource Server and Policy Enforcement Point

The API service receives requests and is ultimately responsible for preventing unauthorized operations on the data and business logic it owns.

### 6.1. Credential verification at the service

For JWT access tokens, the resource server typically checks:

- Signature against trusted public keys/algorithm profile.
- `iss` matching a configured issuer.
- `aud` including this API/service.
- `exp`, `nbf`, and valid time window.
- Scope/authority according to the API's mapping.
- Token type/profile and client identity when required.

For opaque tokens, use introspection per policy and verify active status and audience/scope/client context per contract. Do not accept a token merely because the gateway claimed the request was authenticated if the backend lacks a secure trust contract for that assertion.

### 6.2. Spring Security Resource Server example

An illustrative configuration for JWT:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults())
        )
        .build();
}
```

Issuer/JWK configuration should be explicitly set via properties or a `JwtDecoder` bean. Example validating issuer and audience:

```java
@Bean
JwtDecoder jwtDecoder() {
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri("https://id.example.com/.well-known/jwks.json")
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer("https://id.example.com/issuer");

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Required audience is missing", null)
        );
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience)
    );
    return decoder;
}
```

This is an illustrative example for Spring Security Resource Server. The JWK Set URI and issuer must come from trusted IdP configuration; the validator above checks the default issuer and time validators along with a custom audience validator. Adjust URI, audience, claim mapping, and error handling according to your actual token profile. Do not copy illustrative URLs into production.

### 6.3. Mapping scopes to authorities

Spring Resource Server maps the scope claim to authorities with a `SCOPE_` prefix by default. For example, scope `orders.read` may become `SCOPE_orders.read`. If method policies use `hasAuthority('order:read')`, define an explicit converter/mapping between claims and authorities.

Do not assume scope names automatically match internal permission names. Maintain a mapping table and test with real tokens.

## 7. Authorization at the API service

After authentication, the service must decide what the caller is permitted to do.

### 7.1. Function-level authorization

Each action has an appropriate permission:

| Action | Illustrative permission |
|---|---|
| Read order | `order:read` |
| Update order | `order:update` |
| Cancel order | `order:cancel` |
| Refund payment | `payment:refund` |
| Export data | `customer:export` |
| Administer users | `user:admin` |

Avoid having only a coarse `USER` or `ADMIN` role when operations carry different levels of risk.

### 7.2. Object-level authorization

The `order:read` permission only states that the caller may read a type of resource. It does not grant permission to read every order.

Example:

```java
@PreAuthorize("hasAuthority('order:read')")
public OrderView getOrder(UUID orderId) {
    AppPrincipal principal = currentPrincipal.require();

    Order order = orders.findByIdAndTenantId(
        orderId,
        principal.tenantId()
    ).orElseThrow(OrderNotFoundException::new);

    return mapper.toView(order);
}
```

Tenant-scoped queries help avoid loading out-of-scope objects. If object sharing, delegation, or support access exists, the policy must check the corresponding relationship. Do not use a client-sent `tenantId` as the authoritative tenant context.

### 7.3. Business authorization

Having permission to call `order:cancel` does not mean every order can be canceled. The service/domain must check state, deadlines, payment status, ownership, and invariants before side effects.

Example:

```java
@PreAuthorize("hasAuthority('order:cancel')")
@Transactional
public void cancelOrder(UUID orderId) {
    AppPrincipal principal = currentPrincipal.require();
    Order order = orders.findByIdAndTenantId(orderId, principal.tenantId())
        .orElseThrow(OrderNotFoundException::new);

    order.cancelBy(principal.userId()); // domain checks state
    orders.save(order);
}
```

The method annotation checks function permission; the query enforces tenant scope; the domain method checks state transitions. These three controls complement one another.

### 7.4. Property-level authorization and output filtering

A caller permitted to read a customer is not necessarily allowed to see the tax ID, internal risk score, or payment credential reference. The API service should construct DTOs tailored to permissions and purpose, returning only necessary fields. Do not serialize entire entities and rely on the client to hide fields.

## 8. Token and identity propagation between gateway and service

This is one of the most important architectural decisions. When the gateway receives an access token from a client, there are several ways to propagate identity downstream to the backend.

| Approach | Description | Best suited when | Caveats |
|---|---|---|---|
| Forward original access token | Gateway forwards the original token to the API | Token audience includes the backend API and policy allows it | Backend must validate it independently; never forward ID tokens |
| Token exchange / on-behalf-of | Gateway/BFF exchanges token for one scoped to target service | Multiple services have distinct audiences or need delegated scopes | Authorization server must support and govern delegation |
| Signed internal assertion | Gateway issues a signed assertion with audience and short expiry | Backend trusts gateway as an identity broker | Backend must verify signature/issuer/audience/expiry |
| mTLS/workload identity | Service verifies gateway/workload at transport | Caller service authentication is needed | Does not carry end-user authorization by itself |
| Plain identity headers | Gateway sends user/tenant/role headers | Only when a very strict trust contract exists | Easily spoofed if not stripped/secured; avoid for sensitive decisions |

### 8.1. Forward original access token

If the API service is an intended audience of the token, the gateway may forward the original token. The service verifies signature, issuer, audience, expiry, and scopes as a standard resource server.

Do not forward the token if:

- The token was issued only for the gateway/BFF.
- The audience does not include the target service.
- The service does not have a policy accepting that issuer/client.
- The token contains broader permissions than the service needs.

Never send access tokens in URLs, query strings, or logs. Pass them only in the `Authorization: Bearer` header over TLS.

### 8.2. Token exchange and delegated identity

With multiple services, token exchange can issue short-lived tokens for a specific audience while retaining actor/subject information and the calling client/service. Service B receives a token meant specifically for B and does not need to accept arbitrary client tokens.

Distinguish between:

- **Subject:** the user or principal on whose behalf the action is performed.
- **Actor/client:** the actual workload calling the service.
- **Audience:** the resource server permitted to accept the token.
- **Scope/delegated permission:** the actions authorized for this flow.

The service must verify token exchange according to the authorization server's profile and must not trust arbitrary actor claims unless signed and defined.

### 8.3. mTLS does not replace end-user authorization

mTLS proves the workload/service at both ends of a connection via certificates/trust policies. It does not by itself prove the end user has permission to view an account or issue a refund.

A valid internal request may consist of:

1. Verifying the caller's workload identity via mTLS.
2. Verifying a delegated user token/assertion if the business operation requires user context.
3. Checking scope/action and object-level policy.

If only a service identity is present, the API must apply the service principal's permissions and perform only operations granted to that service.

### 8.4. Do not trust forwarded headers from clients

The gateway must strip all identity headers that a client could send and add fresh assertions only after verifying the token. The backend should accept assertions only from authenticated gateways/workloads. Whenever possible, use signed tokens/assertions with audiences instead of plain headers.

## 9. Service-to-service APIs

In a microservice architecture, one API service often calls another. This is a new trust boundary, not an automatic extension of the original request.

```mermaid
flowchart LR
    U[User / Client] --> GW[Gateway]
    GW --> O[Orders API]
    O -->|service identity + delegated context| P[Payment API]
    O -->|service identity| I[Inventory API]
    P --> DB1[(Payment DB)]
    I --> DB2[(Inventory DB)]
```

Principles:

- Each workload has its own identity.
- Use mTLS/workload identity or short-lived credentials.
- Internal tokens have the audience of the receiving service.
- Scopes are restricted to required actions.
- Do not use a cluster-wide superuser service account.
- Do not treat network location as authentication.
- The target service still enforces authorization on its own resources and business state.

### 9.1. Avoiding confused deputy

A service with broad privileges can be abused to act on behalf of an unprivileged user. For example, `orders-api` holds credentials to call a payment provider; if it accepts arbitrary requests and calls the provider without checking user/action/amount, it becomes a confused deputy.

The service must:

- Verify the caller and delegated context.
- Expose only narrow operations, never a generic proxy to a vendor.
- Enforce ownership/tenant checks and business constraints.
- Constrain amount, currency, account, and idempotency key per domain rules.
- Audit both the actor and the executing service.

### 9.2. Do not share database credentials between services

Each service should own its data and have its own credentials. If service A needs data from service B, call B's API using a service identity/delegated token instead of giving B's database password to A.

Database roles must be scoped to required schemas/tables/actions; secret store policies must restrict which workloads can retrieve those credentials.

## 10. Async messages and background workers

Asynchronous flows introduce an additional boundary because messages may be processed after the original request has finished.

```mermaid
flowchart LR
    C[Client] --> GW[Gateway]
    GW --> API[API Service]
    API -->|validated command/event| B[(Broker)]
    B --> W[Worker / Consumer]
    W --> DB[(Domain Store)]
    W --> AUD[Audit]
```

Do not place long-lived user access tokens into queues unless necessary. Messages can persist for a long time, be replayed, copied to a DLQ, or read by other consumers.

An event/job should carry minimal verified metadata:

- Message ID and correlation/causation ID.
- Event type/schema version.
- Issuer/producer identity.
- Actor/user ID and tenant context if needed for audit.
- Action/resource reference and issued time/expiry.
- Signature or integrity protection if required by the threat model.

The worker must verify message source, schema, tenant, and execution permissions. For delayed jobs, decisions may need to rely on current policy or an authorization snapshot with a clear expiry; do not assume the user still holds the permissions they had at enqueue time.

Idempotency and replay protection must be handled separately. A message with a valid signature can still be delivered multiple times.

## 11. Data plane and security controls

A reference architecture must also cover data after a request passes authorization.

### 11.1. Data ownership

A service should own its data and define access policies for its domain. Avoid multiple services directly accessing each other's databases, as this breaks authorization boundaries and audit trails.

### 11.2. Database isolation

- Separate database credentials per service/environment.
- Roles limited to required schemas/tables/actions.
- Queries always scoped by tenant/owner/relationship.
- Constraints/transactions used to protect invariants.
- Runtime accounts never given DDL/admin privileges unless necessary.
- Encryption at rest and key management aligned with data classification.

### 11.3. Cache

Cache keys must include authorization-differentiating dimensions when responses depend on user/tenant/role. A cache shared by URL without tenant/principal context can return another user's data.

Do not cache authorization decisions longer than policy/credential lifetimes if permissions can be revoked. Consider cache invalidation when membership, ownership, or permissions change.

### 11.4. File/object storage

Do not make buckets public merely because the API authenticates users. Use private storage, scoped access, or short-lived signed URLs bound to a specific object key, method, and expiry. Before issuing a URL, the API service must check permissions on the object.

### 11.5. Outbound integrations and SSRF

If an API service calls client-supplied URLs, implement SSRF controls: allowlist destinations where possible, validate DNS/IPs after resolution, block loopback/link-local/private/metadata ranges per the threat model, validate redirects, restrict schemes/ports, and enforce network egress controls. Do not let gateway authorization substitute for outbound request controls.

## 12. Network and workload trust

Network segmentation reduces the ability of a compromised component to call arbitrary services, but it does not replace authentication/authorization.

Reference layers:

- Public edge: only gateways/WAFs/load balancers need public exposure.
- Application network: API services accept traffic only from appropriate ingresses/workloads.
- Data network: databases/caches accept traffic only from owning services.
- Management plane: KMS, secret manager, control plane, and admin endpoints are isolated separately.
- Egress control: services connect only to required destinations.

In Kubernetes/service meshes, NetworkPolicy, mTLS, and workload identity must be configured consistently. A namespace or private IP alone is not proof of a valid caller.

## 13. Typical request flows

### 13.1. User reads data via browser

1. The browser redirects the user to the IdP via OIDC Authorization Code + PKCE or uses a BFF session.
2. The IdP authenticates the user and issues an access token for the API.
3. The client sends an HTTPS request to the gateway.
4. The gateway applies edge policies, rate limits, and routing.
5. The API service verifies the token: issuer, audience, signature, time, and scopes.
6. The service obtains subject/tenant from the verified authentication context.
7. The service queries objects within the permitted tenant/relationship.
8. The service returns a DTO containing only fields the caller is permitted to see.
9. The gateway/service records appropriate telemetry and audit events.

### 13.2. Partner machine calls API

1. The partner client authenticates with the authorization server using an approved confidential-client mechanism.
2. The authorization server issues a token with the API's audience and least-privilege scopes.
3. The partner calls the gateway over TLS.
4. The gateway checks client/rate/quota policies.
5. The API service verifies the token and maps client identity to the partner account.
6. The service checks whether the partner is permitted on the specific tenant/resource/action.
7. The service validates idempotency, payload, and business constraints.

A machine token without a user identity must still have a clear principal/service identity. Never assign a default admin user to a partner client.

### 13.3. API service calls another API service

1. Service A authenticates its own workload identity.
2. A obtains a token or assertion targeting B's audience.
3. If the action requires acting on behalf of a user, A uses token exchange/delegation per policy.
4. A calls B over mTLS/TLS.
5. B verifies workload identity and delegated context.
6. B enforces authorization on resources owned by B.
7. B audits both the actor and the calling service.

### 13.4. Gateway cannot reach IdP

Behavior depends on token type and key/cache configuration:

- For signed JWTs, the gateway/service can continue offline verification if trusted public keys are cached and the token has not expired.
- New tokens or new key IDs may fail verification if JWKS cannot be updated.
- For opaque tokens requiring introspection, an IdP outage directly impacts verification unless cache policy allows bounded caching.
- Never skip audience, expiry, or signature checks because the IdP is temporarily unavailable.
- Never turn a verification error into an anonymous allow.

Services need appropriate timeouts, circuit breakers, cache TTLs, and alerts. Bounded caching applies only under approved policy; expired tokens or keys confirmed compromised must always be rejected.

## 14. Failure modes and how to handle them

| Incident | Risk | Expected behavior |
|---|---|---|
| Missing/invalid token signature | Spoofed caller | Reject; never fall back to headers |
| Untrusted issuer | Token from another system | Reject |
| Wrong audience | Token meant for another API | Reject |
| Expired/not-yet-valid token | Credential no longer/not yet valid | Reject, require client to obtain a fresh token |
| Insufficient scope | Function access not granted | Deny before side effects |
| Out-of-tenant object | BOLA/cross-tenant leak | Deny or 404 per disclosure policy |
| Gateway bypassed | Edge policies skipped | Backend still verifies identity and authorization |
| Spoofed identity header | Impersonation | Strip at gateway; backend trusts only verified assertions |
| IdP/JWKS outage | Cannot update keys/token state | Use bounded cache; fail closed if unable to verify |
| Compromised service identity | Lateral movement | Revoke/rotate, restrict scopes, investigate service-to-service calls |
| Cache key missing tenant | Data leakage | Partition cache by authorization context |
| Worker processes replayed message | Duplicate side effects | Deduplicate/idempotency and verify event trust |
| Database unavailable | Failed requests or retry storm | Timeout, backoff, circuit breaker; never bypass policy |

Do not return a single generic error response for every case if doing so harms operability. The client receives a safe message while internal logs retain the reason code and correlation ID.

## 15. Deployment patterns

There is no single topology that fits every system. Choose based on client types, service count, isolation needs, and operational capability.

### 15.1. Single API behind gateway

```mermaid
flowchart LR
    C[Clients] --> GW[Gateway]
    IDP[IdP / OIDC] --> C
    GW --> API[API Monolith / Modular Service]
    API --> DB[(Database)]
```

Suitable for small systems or modular monoliths. Even with a single API service, still separate authentication, function authorization, object authorization, and data access policies.

### 15.2. Gateway with multiple resource servers

```mermaid
flowchart TB
    C[Clients] --> GW[Gateway]
    IDP[IdP / Authorization Server] --> C
    GW --> O[Orders API]
    GW --> P[Payments API]
    GW --> U[Users API]
    O --> ODB[(Orders DB)]
    P --> PDB[(Payments DB)]
    U --> UDB[(Users DB)]
    O <-->|service identity / delegated token| P
```

Suitable for microservices. Each service has its own audience, workload identity, policy, and data ownership. The gateway is the edge entry point; each service still protects its endpoints and resources.

### 15.3. BFF for web/mobile clients

```mermaid
flowchart LR
    B[Browser] -->|session cookie| F[BFF]
    F -->|token for API| GW[Gateway]
    GW --> API[API Services]
    F <--> IDP[IdP / OIDC]
```

The BFF keeps tokens server-side and reduces token exposure in the browser. Requires session security, CSRF protection, and full authorization at the API.

### 15.4. Internal APIs not behind a public gateway

Some services are called only internally via a service mesh or private ingress. They still require:

- Workload authentication.
- Audience or service identity validation.
- Authorization by caller/action/resource.
- Network policies and auditing.
- Testing direct and service-to-service call paths.

"Internal" does not mean "trusted".

## 16. End-to-end observability and auditing across the architecture

To investigate requests, components need to share correlation/trace context without carelessly sharing credentials.

Log in a controlled manner:

- Correlation ID/trace ID.
- Client application ID or partner ID.
- Subject/user ID, pseudonymized if necessary.
- Gateway route and API service/action.
- Issuer/audience or token key ID where appropriate; never log raw tokens.
- Workload identity of the calling service.
- Authorization decision and policy/reason code.
- Data-minimized tenant/resource reference.
- Outcome and latency of IdP/JWKS/introspection/KMS dependencies.

Do not log:

- Access tokens, refresh tokens, ID tokens.
- Passwords, client secrets, private keys, or cookies.
- Full sensitive payloads.
- Headers containing credentials.

Trace context may be supplied by the client; enforce size limits and treat it as untrusted metadata. Never use a trace ID as an identity or permission.

## 17. Testing architecture and trust boundaries

Testing each component individually is necessary but insufficient. End-to-end tests across boundaries are required.

### 17.1. Client and IdP

- Public clients do not embed client secrets in the app.
- PKCE verifier/challenge is properly bound to the flow.
- Redirect URIs are validated strictly.
- ID tokens are never sent in place of access tokens.
- Refresh tokens are protected with rotation/reuse detection per policy.
- Tokens never appear in logs, URLs, or analytics.

### 17.2. Gateway

- Clients cannot send `X-User-ID`/`X-Tenant-ID` to spoof identity.
- Gateway strips inbound identity headers before generating assertions.
- Rate limits apply appropriately by client/principal/route.
- Request size, timeout, and route allowlists are enforced.
- Backends are not publicly exposed outside the intended topology.
- Direct backend paths are blocked or backends still verify independently.

### 17.3. API service

- Tokens with wrong issuer/audience/signature/expiry are rejected.
- Valid tokens lacking required scopes are rejected.
- User A cannot read or modify objects belonging to tenant B.
- Users with read permission cannot invoke admin/approve/refund actions.
- Sensitive fields do not appear in responses without permission.
- Service-to-service callers with invalid audience/workload identity are rejected.
- Invalid business states produce no side effects.

### 17.4. Token propagation and service-to-service

- Original tokens are forwarded only to registered audiences.
- Token exchange produces the exact audience/scope for the target service.
- ID tokens are not used as service access tokens.
- mTLS service identity is not mistaken for end-user authorization.
- Spoofed forwarded headers are stripped/rejected.
- Service B verifies both the calling workload and delegated user context when needed.

### 17.5. Async and recovery

- Messages lacking valid producer identity/integrity are quarantined.
- Replays do not produce duplicate side effects.
- Workers verify tenant/action/resource.
- Jobs executing after permissions are revoked follow current policy.
- DLQ/replay tools do not bypass authorization.
- IdP/JWKS outages do not result in fail-open behavior.

### 17.6. Minimum architecture test matrix

| Scenario | Gateway | API service | Result |
|---|---|---|---|
| Valid token, right audience, sufficient scope, object in tenant | Allow | Allow | Success |
| Expired token | Reject or forward for service to reject | Reject | 401 |
| Wrong token audience | Reject if checked; otherwise service rejects | Reject | Not processed |
| Spoofed user header | Strip/overwrite | Untrusted | No impersonation |
| Request bypasses gateway | Not involved | Independent verification or network block | Policy not bypassed |
| Missing scope | Coarse deny if checked; otherwise forward | Function policy deny | 403 |
| Cross-tenant object | May not know | Object policy deny | 403/404 per policy |
| Invalid service identity | Blocked at network/mesh if configured | Workload auth deny | Not processed |
| Valid user but invalid business state | Request-level allow | Domain rule deny | No side effects |

## 18. Architecture design checklist

- [ ] Map trust boundaries across client, IdP, gateway, API service, data store, and broker.
- [ ] Identify public vs. confidential clients and select the appropriate OAuth/OIDC flow.
- [ ] Never embed client secrets in SPAs/mobile apps.
- [ ] Distinguish between ID tokens and access tokens.
- [ ] Define clear issuer, audience, expiry, and scope profiles for access tokens.
- [ ] API service verifies signature/issuer/audience/time and token type.
- [ ] Gateway enforces edge controls without being the sole authorization layer.
- [ ] Backend does not trust forwarded identity headers without a trust contract and caller verification.
- [ ] Strip client-sent identity headers before the gateway creates assertions.
- [ ] Network permits only required ingresses/workloads to reach the backend.
- [ ] Each service has its own workload identity and audience.
- [ ] Service-to-service calls use mTLS/workload identity and delegated tokens when needed.
- [ ] API service checks function, object, tenant, field, and business state.
- [ ] Queries/data access are scoped by tenant/owner/relationship.
- [ ] Cache keys differentiate principal/tenant when responses depend on permissions.
- [ ] Databases and storage have separate per-service credentials and permissions.
- [ ] Async workers verify producer, message context, replay, and idempotency.
- [ ] IdP/JWKS/introspection outages have explicit failure policies and do not fail open.
- [ ] Logs/audits include correlation and decisions without tokens/secrets.
- [ ] Test suites cover gateway bypass, spoofed headers, wrong audience, BOLA, and service identity.

## 19. Key takeaways

The client initiates requests but is never the authoritative source of permissions. The IdP authenticates principals and issues tokens scoped by audience and scope; the gateway manages ingress and edge controls; the API service verifies callers and enforces permissions over functions, objects, tenants, fields, and business state. Each component has distinct responsibilities and must be tested at trust boundaries.

The gateway centralizes routing, rate limiting, TLS, and coarse-grained policies. It cannot replace the API service's understanding of ownership, tenant relationships, or business state. The backend must independently verify tokens or an identity assertion protected by an explicit trust contract. Client-sent headers are never proof of user identity.

In service-to-service flows, workload identity and end-user identity must be kept distinct. mTLS verifies the calling service; delegated tokens or assertions carry user context when business logic requires it. Tokens must carry the exact target service audience. Async workers must verify message source and enforce permissions at execution time per policy.

A practical verification test is to send a valid request through the gateway, then try calling the backend directly while injecting fake `X-User-ID`/`X-Tenant-ID` headers. The backend must reject unauthorized access paths or independently verify the caller; fake headers must never alter the principal. Next, send a valid token with the wrong audience or missing scope and confirm the service produces no side effects. If any of these checks fail, the trust boundary between the gateway and API service is not yet properly designed.

## References

- RFC 6749 — The OAuth 2.0 Authorization Framework.
- RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE).
- OpenID Connect Core 1.0.
- RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens.
- RFC 8693 — OAuth 2.0 Token Exchange.
- RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens.
- RFC 8725 — JSON Web Token Best Current Practices.
- OWASP API Security Top 10 — Broken Object Level Authorization, Broken Authentication and Broken Function Level Authorization.
- OWASP API Security Cheat Sheet and Authorization Cheat Sheet.
- Spring Security Reference — OAuth2 Resource Server, JWT, Authorization and Method Security.
