# Service-to-Service Scope and Audience

In a multi-service architecture, one service often has to call another service's API to complete a business flow. For example, `checkout-service` calls `inventory-service` to reserve stock and `payment-service` to create a transaction. These internal requests still require authentication and authorization: a compromised workload should not implicitly be able to call every API or read all data in the system.

Two critical components of an access token are **scope** and **audience (`aud`)**. Scope describes the actions or permissions that the token grants; audience identifies the API or resource server for which the token was issued. Scope limits what the token may do, while audience limits where the token may be used. Both must be verified at the service receiving the request.

In API Security, service-to-service authorization must combine workload identity, narrowly scoped access tokens, least privilege, and business checks on specific resources. mTLS protects and authenticates the connection between workloads; scope and audience constrain the token's authority; the application must still enforce permissions on objects and business state.

## 1. Distinguishing Workload Identity, Scope, and Audience

When one service calls another, three separate questions must be answered:

1. **Which workload is opening the connection?** This is the identity of the calling service or workload, typically authenticated via an mTLS certificate, workload identity, or OAuth client credentials.
2. **What is the token allowed to do?** This is the permission boundary expressed via scopes or equivalent permission claims.
3. **Which API is the token intended for?** This is the audience of the access token, allowing the resource server to determine whether the token was issued for it.

| Component | Role | Example |
| --- | --- | --- |
| Workload identity | Identifies the calling service | `spiffe://prod.example/ns/checkout/sa/checkout` or OAuth client `checkout-service`. |
| Scope | Constrains actions | `inventory:reserve`, `orders:read`. |
| Audience (`aud`) | Constrains where the token can be used | `https://inventory-api.example.internal`. |
| Object authorization | Constrains specific objects | Reserve stock only for orders belonging to an authorized tenant and valid checkout flow. |

Do not treat these values as interchangeable. Successful mTLS does not prove a service is authorized to call every endpoint. A scope of `orders:read` does not mean the token can be sent to `payment-api`. A valid audience does not automatically grant permission to read every order.

## 2. OAuth 2.0 Client Credentials Flow

For machine-to-machine communication not representing an end user, a confidential client can use the OAuth 2.0 Client Credentials Grant to obtain an access token from an authorization server. The client authenticates to the authorization server, requests the required scopes, and receives a token intended for the target resource server.

For example, `checkout-service` needs to call `inventory-api` to reserve stock. The authorization server issues a token with scope `inventory:reserve` and audience `inventory-api`.

```mermaid
sequenceDiagram
    participant C as checkout-service
    participant AS as Authorization Server
    participant I as inventory-api
    C->>AS: Client authentication + grant_type=client_credentials
    Note over C,AS: Request scope inventory:reserve and resource inventory-api
    AS-->>C: Access token (aud=inventory-api, scope=inventory:reserve)
    C->>I: POST /reservations + Bearer token
    I->>I: Verify token, audience, scope, and object policy
    I-->>C: Reservation result or error
```

Client Credentials is appropriate when permissions belong to the calling service itself. It does not inherently represent an end user. The token typically reflects the client or workload, not the user logged in at the start of the flow.

### 2.1. Example Token Request

An authorization server might receive a request such as:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.internal
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory:reserve&resource=https%3A%2F%2Finventory-api.example.internal
```

`resource` is a parameter defined in Resource Indicators (RFC 8707) to specify the target resource if supported by the authorization server. Some providers use a proprietary parameter such as `audience`; follow the authorization server's exact contract rather than assuming parameter names are identical across products.

The client must authenticate using a method appropriate for the environment, such as `private_key_jwt`, mTLS, or a securely stored client secret. For production systems, prefer credentials that can be rotated and revoked, limit client permissions, and avoid storing secrets in source code or container images.

### 2.2. Illustrative Access Token

A JWT access token after decoding might contain claims similar to:

```json
{
  "iss": "https://identity.example.internal/",
  "sub": "checkout-service",
  "aud": "https://inventory-api.example.internal",
  "client_id": "checkout-service",
  "scope": "inventory:reserve",
  "iat": 1795000000,
  "exp": 1795000300
}
```

This is only an example of decoded claims, not a validly signed token. The resource server must verify the signature or introspect the token using the configured mechanism. Never trust data merely because a JWT can be base64-decoded.

## 3. Scope: Constraining Service Actions

Scopes are permission strings requested by a client and granted by the authorization server in an access token. The resource server uses scopes to decide which functional capabilities the client may invoke. Scopes typically align with API-level or functional permissions, such as:

| Scope | Action That May Be Granted |
| --- | --- |
| `inventory:read` | Read inventory data exposed by the API. |
| `inventory:reserve` | Create or hold stock reservations. |
| `inventory:release` | Release previously reserved stock. |
| `orders:read` | Read order details within permitted scope. |
| `orders:status:update` | Update specific order statuses according to business rules. |
| `payments:authorize` | Initiate payment authorization step. |

Scopes should express permissions in business terms, have clear boundaries, and follow least privilege. Avoid overly broad scopes like `admin`, `all`, `internal:full-access`, or `service:invoke-anything` without exceptional justification and additional controls.

### 3.1. Requested Scope vs. Granted Scope

A client may request one or more scopes, but the authorization server decides which scopes are granted based on client registration, policy, resource, and other conditions. The resource server must use only the permissions actually present in the token. Never infer that because a client requested `inventory:reserve`, it was granted that permission.

If a token lacks a required scope, the receiving service must deny the action. Depending on the API contract, the response may be `403 Forbidden` or an appropriate OAuth error. Never elevate privileges by reading roles from client-supplied headers.

### 3.2. Scopes Do Not Replace Object-Level Authorization

Scopes are usually functional permissions. A token with `orders:read` only indicates that the client is allowed to use the read-orders capability within the token's scope; it does not prove the client is allowed to read every object.

For example, `reporting-service` holds scope `orders:read` to generate reports. `orders-service` must still check the tenant, the data scope granted to reporting, the report type, and business restrictions. If a service is allowed to read all orders for a specific tenant, that tenant scope must be explicitly granted and verified.

Scopes should also not be used as a substitute for property-level authorization. Permission to read an order does not mean a service should see payment tokens, internal notes, or unnecessary personal data.

## 4. Audience: Constraining Which API Accepts the Token

Audience (`aud`) identifies one or more intended recipients of the token. In a JWT access token, the resource server must verify that the token's audience includes its own identifier. If a token was issued for `inventory-api`, `payment-api` must not accept that token merely because its signature and expiration are valid.

Example:

| Token | Resource Server | Audience Check Result |
| --- | --- | --- |
| `aud=inventory-api` | `inventory-api` | May proceed to check scope and policy. |
| `aud=inventory-api` | `payment-api` | Reject token. |
| `aud=payment-api` | `inventory-api` | Reject token. |
| `aud=orders-api` | `orders-api` | May proceed to check scope and policy. |

Audience prevents token confusion and reduces the risk of tokens being reused against other APIs. If every service accepts a single shared audience like `internal-api`, a token can be used in far more places than intended. Resource servers should have distinct, stable identifiers aligned between the authorization server and each API.

A JWT may have `aud` as a string or a list depending on the token profile and authorization server. The resource server must perform exact matching against trusted configuration; do not use substring checks or partial matching. When a token carries multiple audiences, verify why multiple resource servers are allowed to accept the token and whether each genuinely needs that privilege.

### 4.1. Audience Is Neither Issuer Nor Client ID

These three claims have distinct meanings:

- `iss` (issuer): the authorization server that issued the token.
- `sub` or `client_id`: the subject or client the token represents per the token profile.
- `aud` (audience): the resource server permitted to accept the token.

A service should not accept a token just because `iss` matches or `client_id` is a familiar service. It must validate audience, scope, and all other required claims. Similarly, a matching `aud` does not prove the token came from a trusted issuer.

## 5. Combining Scope and Audience

A basic decision at the resource server can be described as follows:

```text
ALLOW when:
  token is verified successfully
  AND issuer is in the trusted list
  AND audience contains the current API's identifier
  AND token is not expired and satisfies time claims
  AND required scope for the endpoint is present
  AND workload/caller satisfies communication policy
  AND object authorization and business rules permit
```

For example, the endpoint `POST /internal/inventory/reservations` might require:

- Audience `inventory-api`.
- Scope `inventory:reserve`.
- Workload identity belonging to `checkout-service` or another equivalently authorized client.
- Request referencing a valid order in a tenant the caller is permitted to process.
- Positive reservation quantity not exceeding stock or quota.

These conditions create layered controls. If a token has the right scope but wrong audience, the request is denied. If audience and scope are valid but the object lies outside the granted tenant, the request is still denied.

## 6. Implementing Token Validation in Spring Security

With Spring Security Resource Server, `JwtDecoder` can verify signatures and issuer; you must add audience validation and other checks per API policy. The configuration example below illustrates requiring a specific issuer and audience:

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://identity.example.internal/";
    String audience = "https://inventory-api.example.internal";

    NimbusJwtDecoder decoder = NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> issuerValidator =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceValidator = token ->
        token.getAudience().contains(audience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        issuerValidator, audienceValidator));

    return decoder;
}
```

This is a simplified example; production applications must also configure reasonable clock skew, trusted algorithms and keys per library guidance, required claim checks, and error handling. Never accept weak algorithms or fetch keys from a URL provided in the token. If using opaque tokens, the resource server can introspect tokens via the authorization server and verify active status, audience/resource, and permissions per the introspection contract.

### 6.1. Mapping Scopes to Authorities

Spring Security commonly maps scopes in the `scope` or `scp` claim to authorities prefixed with `SCOPE_`. For example, the `inventory:reserve` scope can be checked as follows:

```java
@RestController
@RequestMapping("/internal/inventory")
class InventoryReservationController {

    @PostMapping("/reservations")
    @PreAuthorize("hasAuthority('SCOPE_inventory:reserve')")
    ReservationView reserve(@Valid @RequestBody ReserveRequest request,
                            Authentication authentication) {
        return reservationService.reserve(request, authentication);
    }
}
```

Claim names and mapping conventions may differ across authorization servers. Inspect actual tokens in test environments and configure `JwtGrantedAuthoritiesConverter` if the issuer uses a different claim. Never extract scopes from arbitrary request headers.

`@PreAuthorize` checks functional permission. `reservationService` must still verify the object, tenant, order relationship, and inventory state before writing data.

## 7. When a Service Calls on Behalf of a User

Not every service-to-service call is purely machine-to-machine. In a user flow, one service may call another service on behalf of Alice. In that case, distinguish:

- **Workload identity:** the service opening the connection, e.g., `checkout-service`.
- **User identity:** the end user who initiated the flow, e.g., Alice.
- **Delegated authority:** the permissions the service is allowed to exercise on Alice's behalf at the target API.

Client Credentials represents only the client/service; it does not carry end-user permissions. If `checkout-service` uses its own token to call `orders-service`, the target service knows the caller is checkout; it cannot infer which orders Alice may access without additional trustworthy context.

Several ways exist to pass user context:

1. **Token exchange / delegated token:** the service exchanges the incoming token for a new token carrying the target API's audience and minimal delegated permissions. OAuth 2.0 Token Exchange (RFC 8693) is a standard mechanism that authorization servers may support.
2. **Provider on-behalf-of flow:** some platforms offer equivalent flows to issue a downstream token representing the user with appropriate audience and scopes.
3. **Signed context from a trusted component:** use only when the architecture clearly defines issuer, audience, expiration, integrity, and how the target service verifies the context. Unsigned free-form headers are not sufficiently trustworthy.

For example, the gateway authenticates Alice and issues a token for `checkout-service`. Checkout needs to call `orders-api` to read an order. The authorization server can issue a downstream token with `aud=orders-api` and scopes constrained by Alice's permissions. `orders-api` still checks whether Alice is allowed to read that exact order ID and tenant.

Do not forward the original access token to every service by default. The original token may have an audience or scope inappropriate for the target service. Never use an OpenID Connect ID token in place of an access token; the ID token is for the client to confirm login results, not a credential for accessing resource servers.

## 8. Combining with mTLS and Workload Identity

mTLS lets both ends of a connection verify each other's certificates and encrypts traffic. A service mesh or workload identity platform can issue identities to each workload, for example based on namespace, service account, or SPIFFE ID.

Combining mTLS with OAuth access tokens provides two control layers:

- mTLS confirms which workload opened the connection and protects the transport channel.
- The access token specifies granted permissions for the resource server, including audience and scope.
- Runtime policy checks objects and business context.

For example, `inventory-api` accepts mTLS connections only from workloads in a managed trust domain while also requiring a token with audience `inventory-api` and scope `inventory:reserve`. If `reporting-service` holds a valid certificate but lacks that scope, the request is still rejected.

If a gateway or service mesh propagates workload information via headers, the backend may trust those headers only when the source is authenticated, external client headers are stripped, and the transport is protected. Do not treat a self-declared `X-Service-Name: checkout` on a request as proof of service identity.

## 9. Token and Credential Lifecycle Management

Service tokens and credentials must be managed as security assets:

- **Short lifetimes:** access tokens should live only as long as needed for API calls; higher-privilege tokens or sensitive data require shorter lifetimes.
- **Least privilege:** each client is granted only the scopes and audiences required for its responsibilities.
- **Secure credentials:** store client secrets or private keys in a secret manager/KMS, restrict read access, and avoid writing them to logs, images, or repositories.
- **Rotation:** rotate secrets, private keys, and certificates on schedule or upon signs of exposure; support controlled transition periods.
- **Revocation:** maintain processes to revoke clients, keys, certificates, and tokens; with self-contained JWTs, immediate revocation is harder, so use short TTLs or denylists/introspection when business requirements demand.
- **Environment separation:** client IDs, issuers, audiences, keys, and scopes for dev/test/staging/production must be separated.
- **No long-lived token caching as sessions:** services obtain fresh access tokens via standard flows when needed; never store tokens indefinitely in configuration.

If a service is compromised, you must be able to revoke its credentials and contain the blast radius. A client authorized for `inventory:reserve` should not simultaneously hold `payments:refund` just because both are internal APIs.

## 10. Common Design Mistakes

- **Skipping audience checks:** every API accepts any validly signed token, leading to token misuse at other resource servers.
- **Using one shared audience system-wide:** reduces permission isolation across services and increases impact if a token leaks.
- **Overly broad scopes:** granting `admin` or `internal:*` to every service, letting one workload perform unnecessary actions.
- **Confusing client credentials with user permissions:** treating a service token as if an end user authorized the action.
- **Checking only scopes:** allowing access to all objects whenever the scope matches, bypassing tenant and ownership checks.
- **Relying solely on mTLS:** allowing any workload with a valid connection to invoke every endpoint.
- **Trusting identity headers:** backend accepts self-declared service names or user IDs from the client.
- **Forwarding original tokens:** sending tokens meant for API A directly to API B without checking audience or exchanging tokens.
- **Using ID tokens to call APIs:** confusing login tokens with access tokens.
- **Failing to revoke credentials:** leaving old keys and permissions active after a service is retired or compromised.

## 11. Testing Service-to-Service Scope and Audience

Testing must verify both allowed and denied cases. Do not test only validly signed JWTs.

| Case | Token or Connection | Expected Result |
| --- | --- | --- |
| Valid audience, valid scope | `aud=inventory-api`, `scope=inventory:reserve` | May proceed to policy and business checks. |
| Wrong audience | `aud=payment-api` sent to `inventory-api` | Reject token. |
| Missing scope | Valid audience but missing `inventory:reserve` | Deny action. |
| Wrong issuer | Token from untrusted issuer | Reject token. |
| Expired token | `exp` in the past | Reject token. |
| Invalid signature or disallowed algorithm | Token cannot be verified | Reject token. |
| Unexpected multiple audiences | Token includes unnecessary additional resource servers | Reject or evaluate against defined allowlist and policy. |
| Unauthorized workload | mTLS identity not in allowlist | Reject connection or request. |
| Valid scope and audience, wrong tenant/object | Object outside caller scope | Deny via object authorization. |
| Client credentials token used in user flow | Lacks delegated user context | Do not infer user permissions; require appropriate delegated token/context. |

Include integration tests for resource servers, object policy tests, and tests across gateway/mesh paths. Verify side effects too: denied requests must not create reservations, mutate state, or leak data. When scopes or audiences change, run contract tests with integrating clients to catch breaking changes.

## 12. Monitoring and Auditing

The resource server should log route template, client/workload identity, issuer, verified audience, required scopes, allow/deny decision, appropriate object or tenant identifier, policy version, and correlation ID. Never log raw access tokens, client secrets, private keys, or full sensitive payloads.

Signals to monitor:

- A client calling an API outside its token's audience or repeatedly sending wrong-audience tokens.
- Unusual spikes in `401` and `403` rates by client, scope, or route.
- A service using scopes outside its normal profile or calling new APIs.
- Tokens carrying multiple audiences or broader privileges than baseline configuration.
- mTLS errors, expiring certificates, invalid workload identities, or connections bypassing the mesh.
- Sudden spikes in request volume or number of accessed objects.

When credential exposure or anomalous service behavior is detected, identify affected tokens/clients/keys, revoke or rotate them, restrict scopes and audiences, inspect downstream resource server logs, and assess accessed data. Afterward, update policies and add regression tests.

## 13. Service-to-Service Authorization Design Checklist

- [ ] Each workload has a distinct identity and securely managed credentials.
- [ ] Client Credentials is used only for pure service-to-service actions, not confused with user delegation.
- [ ] Each access token carries an explicit audience for the target resource server.
- [ ] Resource servers verify signature/introspection, issuer, audience, and time claims.
- [ ] Scopes are action-specific and granted with least privilege per client.
- [ ] Resource servers enforce scope checks at endpoints and object authorization on specific data.
- [ ] When calling on behalf of a user, verified token exchange or delegation context is used.
- [ ] ID tokens are never used as access tokens, and original tokens are not arbitrarily forwarded.
- [ ] mTLS/workload identity is combined with tokens where architecture requires.
- [ ] Credentials have TTLs, rotation, revocation, and environment separation.
- [ ] Tests cover wrong audience, missing scope, wrong issuer, expired tokens, invalid workloads, and unauthorized objects.
- [ ] Logs, metrics, and alerts support investigation without exposing tokens or secrets.

Scope and audience address two different constraints of an access token: permitted actions and permitted receiving resource servers. When combined with workload identity, mTLS, least privilege, and object authorization at the target service, service-to-service communication is bounded to its exact responsibility and business flow instead of relying on implicit trust among internal services.
