# Authenticating Workloads Calling Internal APIs

Services within the same private network still need to verify identity when calling each other's APIs. A request originating from an internal subnet, Kubernetes cluster, or service mesh does not automatically prove that the caller is a legitimate workload. If a service is compromised, an attacker can use that network position to probe endpoints, spoof headers, or invoke internal APIs with overly broad privileges.

In the `SECURITY_API_SECURITY` module, API security is designed per endpoint, data object, and business flow. Therefore, the receiving service must verify which workload is calling, whether the credential is valid and intended for the right target service, and only then decide which operations that workload may perform on which resources. Workload authentication is the foundation of service-to-service security; it does not replace authorization.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish workload identity from user identity and application/client identity.
- Explain why private networks, IP allowlists, or self-declared headers are insufficient to authenticate a service.
- Select and implement mTLS, OAuth 2.0 Client Credentials, or workload identity federation as appropriate.
- Verify certificates, tokens, issuer, audience, expiration, and scopes at the receiving service.
- Manage the lifecycle of certificates, tokens, and trust bundles; revoke credentials when a workload is compromised.
- Enforce authorization by workload, endpoint, action, tenant, and resource after successful authentication.
- Test for identity spoofing, wrong-audience tokens, lateral movement, replay, and misconfigurations.

## 1. What Is Workload Identity?

A workload is a running software component performing work on behalf of the system, such as a Kubernetes pod, container, VM, serverless function, batch worker, or host-based service. Workload identity is the identity issued to that component so other systems can verify it.

For example, `order-service` needs to call `inventory-service` to reserve stock. `order-service` must prove that it is an identified workload. Only after verification does `inventory-service` check whether that identity is authorized to call the `inventory:reserve` operation.

Workload identity differs from the following identities:

| Identity Type | Represents | Example | Question to Answer |
|---|---|---|---|
| Workload identity | Service or process making the request | `spiffe://prod.example/ns/orders/sa/order-service` | Which workload is connecting? |
| User identity | End user initiating the business action | `user-1842` | Which user requested the action? |
| Application/client identity | Integrating application or partner | `partner-reporting-prod` | Which application is using the API? |
| Tenant context | Organization or customer scope | `tenant-42` | Within which data scope is the request operating? |

A request can carry both a workload identity and a user context. For example, `order-service` calls `payment-service` on behalf of user `user-1842`. The target service needs to know both the calling workload and the originating user if the business logic requires delegation. Do not turn a workload identity into a user identity, and do not trust a self-asserted `X-User-Id` or `X-Service-Name` sent by the caller.

## 2. Why Is an Internal Network Not Proof of Authentication?

A private network helps reduce direct exposure from the Internet, but it does not prove that the process sending a request is the legitimate service. Common risks include:

- A public workload is exploited and uses internal network access to call other services.
- Multiple services share the same service account, API key, or certificate, making it impossible to distinguish callers.
- An administrative endpoint only checks IP or subnet, allowing any workload in that network zone to access it.
- A proxy or gateway forwards identity headers controlled by an external client.
- A token issued for service A is also accepted by service B because audience validation is missing.
- Long-lived credentials are leaked in container images, environment variables, logs, configuration files, or pipelines.
- A compromised service uses its own privileges to move laterally to other services.

IP allowlists, network policies, and service meshes are layers that reduce the attack surface. They do not replace identity verification on the receiving side. A request from an internal IP can still carry spoofed credentials, stolen tokens, or inappropriate permissions.

## 3. Workload-to-Workload Authentication Flow

An internal call flow should have clear steps:

1. The source workload obtains a credential or identity assertion from a trusted platform.
2. The workload sends the request over a protected channel, typically TLS; mTLS can be used for mutual authentication.
3. The receiving service verifies the certificate or access token, including issuer, audience, expiration, and required conditions.
4. The receiving service maps the credential to a stable workload principal.
5. Authorization checks whether the principal is permitted to call the endpoint and perform the action on the resource.
6. The request is validated, executed within resource limits, and audited.

```mermaid
sequenceDiagram
    participant O as order-service
    participant I as Identity Provider / CA
    participant V as inventory-service

    O->>I: Obtain workload credential
    I-->>O: Short-lived certificate or access token
    O->>V: HTTPS request + credential
    V->>V: Verify peer/token, issuer, audience, expiry
    V->>V: Map to workload principal
    V->>V: Check scope, endpoint, resource, and context
    alt Allowed
        V-->>O: Filtered response
    else Denied
        V-->>O: 403 or policy error
    end
```

The key point is that the receiving service must verify the credential itself. Do not rely on an upstream gateway having already authenticated the request if traffic can take another path, the gateway does not forward trustworthy proof, or the receiving service does not bind the request to the verified identity.

## 4. Common Workload Authentication Mechanisms

There is no single mechanism suited to every environment. You can use one mechanism or combine multiple layers, provided responsibilities and trust boundaries are clearly defined.

| Mechanism | How It Verifies | Suitable When | Key Considerations |
|---|---|---|---|
| Mutual TLS (mTLS) | Both parties verify certificates during the TLS handshake | Services connect directly or a service mesh manages certificates | CA management, SAN, rotation, trust bundle, and revocation |
| OAuth 2.0 Client Credentials | Client workload authenticates to an authorization server to obtain an access token | Scopes, audience, centralized policy, and API tokens are needed | Client authentication, token lifetime, audience, and key rotation |
| Workload identity federation | Trusted platform issues an assertion to exchange for target-system credentials | Kubernetes/cloud/serverless environments avoiding static secrets | Tight binding of issuer, subject, audience, and trust policy |
| Signed request (e.g., HMAC) | Receiving service verifies signature, timestamp, and nonce | Specialized integrations or protocols requiring request signing | Canonicalization, replay protection, shared secret management |
| API key/service secret | Receiving service looks up the issued credential | Simple systems or legacy integrations with narrow scope | Static secrets leak easily, hard to distinguish instances, requires scoping and rotation |

For production workloads, prefer dedicated identities and automatically provisioned short-lived credentials. Avoid a static API key shared across an entire cluster or multiple services.

## 5. Authenticating with Mutual TLS (mTLS)

### 5.1. How Does mTLS Work?

Standard TLS lets the client verify the server and encrypts the connection. With mTLS, the server also requires the client to present a certificate to verify the caller's identity. Both sides establish the TLS channel after validating certificates against their trust configuration.

When `order-service` calls `inventory-service`:

1. `order-service` connects to the TLS endpoint of `inventory-service`.
2. `inventory-service` presents its server certificate; the client verifies the certificate chain, hostname/SAN, and validity period.
3. The server requests a client certificate.
4. `order-service` presents its workload certificate.
5. The server verifies the chain, trust anchor, validity period, key usage/EKU, and identity in the SAN according to policy.
6. If valid, the TLS handshake completes and the server binds the request to the verified workload principal.

Certificates need an identity specific enough to distinguish workloads, typically using a URI SAN or DNS SAN per the trust model. Do not rely solely on a legacy Common Name or an arbitrary name string sent by the caller. When using SPIFFE, workload identity is commonly represented as a SPIFFE ID in the URI SAN, such as `spiffe://prod.example/ns/orders/sa/order-service`.

### 5.2. A Certificate Does Not Automatically Grant Business Permissions

mTLS proves that the peer holds the private key corresponding to a certificate issued by a trusted CA. That does not automatically grant permission to read every database table or call every endpoint. After verifying the certificate, the receiving service must map the identity to a policy:

```text
principal = verifyClientCertificate(tlsPeer)
require(principal == "spiffe://prod.example/ns/orders/sa/order-service")
require(policy.allows(principal, "inventory:reserve", inventoryItem))
```

The example above is illustrative only. In large systems, policies can live in an authorization service or managed configuration; do not hardcode workload lists across multiple controllers.

### 5.3. Certificate Lifecycle Management

Certificates must be issued, renewed, rotated, and revoked through automated processes:

- Issue dedicated certificates per workload or identity unit; avoid sharing private keys across multiple services.
- Generate and store private keys in an appropriate environment, restricting export if the platform supports it.
- Use short lifetimes and renew automatically before expiration.
- Distribute and update trust bundles/CA roots in a controlled manner; support an overlap period when rotating CAs.
- Verify that new certificates are trusted by receiving services before retiring old certificates.
- When a workload is compromised, revoke the identity/credential and bound cache lifetimes or revocation status checks.

Do not accept expired certificates or mismatched SANs simply because a request comes from an internal subnet. Do not disable client certificate validation to work around deployment issues.

### 5.4. Where Does a Service Mesh Help?

A service mesh can automatically issue certificates, enforce mTLS between sidecars/proxies, apply communication policies, and emit telemetry. This reduces the need for each service to implement its own TLS plumbing. However, mesh policies still need to be designed per identity and endpoint; namespace-wide or cluster-wide allow rules can create overly broad access.

Applications must understand the mesh's trust boundary. If a proxy terminates mTLS and forwards requests to the application over internal HTTP, only trust identity headers set by the proxy when:

- The application only accepts traffic from trusted proxies.
- The proxy strips client-supplied identity headers before setting the verified value.
- The proxy-to-application channel is protected and cannot be spoofed by other workloads.
- Proxy bypass or direct pod access is blocked by design.

If those conditions are not guaranteed, the application should not treat headers like `X-Forwarded-Client-Cert` as independent proof.

## 6. Authenticating with OAuth 2.0 Client Credentials

### 6.1. When to Use Client Credentials?

OAuth 2.0 Client Credentials is appropriate when a workload calls an API on its own behalf, with no end user directly involved in the grant. The workload is a confidential client and must authenticate to the authorization server using a supported method, such as private key JWT, mTLS client authentication, or a securely managed client secret.

High-level flow:

```mermaid
sequenceDiagram
    participant O as order-service
    participant A as Authorization Server
    participant I as inventory-service

    O->>A: Token request (client authentication, grant_type=client_credentials, scope)
    A->>A: Verify client and issuance policy
    A-->>O: Access token, audience=inventory-service
    O->>I: Request + Authorization: Bearer token
    I->>I: Verify signature/introspection, iss, aud, exp, scope
    I->>I: Authorize by endpoint and resource
    I-->>O: Response or error
```

A Client Credentials token represents the client/workload, not a user. Do not add a `userId` claim and treat it as delegation without a clear authorization flow and verified claim provenance.

### 6.2. Access Tokens Must Be Bound to the Target Service

A token intended for `inventory-service` should not be accepted by `admin-service`. The receiving service must verify at least:

- `iss` (issuer) is a trusted authorization server.
- `aud` (audience) includes the exact receiving API/service.
- `exp` has not expired; check `nbf` if present and handle clock skew within a small bound.
- Valid signature using an allowed algorithm and a key belonging to the configured issuer.
- `scope`, `roles`, or permission claims satisfy the operation, if the system uses those claims.
- `client_id`/`azp` or an equivalent claim identifies the workload per the token contract.
- Appropriate token type and profile; do not accept an ID token in place of an access token.

Do not merely decode a JWT and trust its claims. You must verify the signature and required claims. If using opaque tokens, the resource server can introspect them with the authorization server and must handle timeouts/caching according to policy. Token validation must not dynamically fetch keys from a URL supplied by the token or request; only use the configured issuer/JWKS endpoint and validate `kid` against the trusted key set.

### 6.3. Scopes Should Be Narrow and API-Aligned

Scopes should describe permissions at the operation level, such as `inventory:read` or `inventory:reserve`. Do not grant `admin:*` just because a workload needs one operation. The receiving service must still check the resource and context; a scope of `inventory:read` does not mean reading inventory across all tenants if policy also restricts by tenant.

Illustrative JWT payload example:

```json
{
  "iss": "https://identity.example.internal",
  "sub": "order-service",
  "aud": ["inventory-service"],
  "client_id": "order-service",
  "scope": "inventory:reserve",
  "iat": 1795000000,
  "exp": 1795000300
}
```

The payload above is only an example of claims. It has no authentication value if the signature is invalid and does not replace authorization checks on the item, tenant, or inventory state.

### 6.4. Protecting Tokens

An access token is a bearer credential if anyone possessing it can use it. Therefore:

- Transmit tokens over TLS and do not log full tokens in logs, traces, or exceptions.
- Keep tokens in memory only as needed and avoid storing them in files or insecure shared caches.
- Use short lifetimes appropriate to the risk and issuance cost.
- Do not send tokens to services outside their audience.
- Limit token forwarding; each service should obtain downstream-targeted tokens using client credentials or token exchange by design.
- Have procedures to rotate signing keys, handle key compromise, and perform invalidation within system capabilities.

## 7. Workload Identity Federation

Workload identity federation allows a workload to prove its identity to an identity provider based on the platform it runs on, and then exchange that assertion for credentials for the target API. The goal is to avoid storing long-lived client secrets in pods, VMs, or pipelines.

For example, a Kubernetes workload has a service account token signed by the cluster issuer. A cloud identity provider or broker verifies the token's issuer, subject, and audience, and then issues a short-lived access token for the API. Similarly, cloud workloads can use instance identity or managed identity to obtain credentials.

A trust policy must bind:

- Specific issuer of the cluster/platform.
- Exact subject, such as allowed namespace and service account.
- Dedicated audience for the federation target.
- Environment, project/account, or workload pool conditions where applicable.
- Assertion lifetime and how revoked tokens or compromised clusters are handled.

Do not trust every service account in a cluster simply because tokens are signed by the same cluster issuer. If a federation policy checks only the issuer without checking subject and audience, any workload could exchange assertions for another service's privileges.

## 8. Signed Requests and API Keys in Internal Integrations

Some protocols use HMAC or digital signatures on requests. This mechanism can verify that a request was created by the key holder and that the content was not altered according to canonicalization rules. To mitigate replay, signatures are typically bound to a timestamp, nonce, or request ID; the server must store/query nonce state within the allowed time window.

HMAC requires both parties to share a secret. If multiple services share a secret, source attribution and revocation become difficult. Asymmetric signatures require only the public key on the verifying side, but still require private key, key ID, and trust registry management. Both approaches still require separate scoping and authorization.

Static API keys can identify simple clients, but should not be used as cluster-wide credentials. If forced to support legacy systems:

- Issue distinct keys per workload and environment.
- Generate high-entropy random keys and store derived hashes on the server when only verification is needed.
- Set scopes and expiration; assign an owner and a rotation/revocation schedule.
- Do not pass keys in URLs or log them.
- Plan a migration to mTLS, workload identity, or OAuth client credentials.

## 9. Authorization After Workload Authentication

Authentication answers "which workload is the caller?". Authorization answers "what is that workload allowed to do?". The two steps must remain separate.

For example, `order-service` may be allowed to call `inventory-service`, but only to:

- Read available stock quantities for a valid order flow.
- Create reservations within authorized limits and tenants.
- Not modify actual stock levels, warehouse configuration, or read administrative data.

The receiving service must check:

| Policy Layer | Example Check |
|---|---|
| Workload identity | Is the caller actually production `order-service`? |
| Endpoint/action | Does it have the `inventory:reserve` scope/permission and does the endpoint allow this action? |
| Resource | Are the requested item/warehouse within the workload's permitted scope? |
| Tenant/context | Does the request have an authorized tenant context consistent with the resource? |
| Business state | Is the order still in a state eligible to reserve inventory? |
| Resource limits | Are quantity, batch size, timeout, and concurrency within limits? |

Do not use a generic `INTERNAL_SERVICE` role to grant all permissions to all workloads. Require distinct identities and policies per caller-callee pair, endpoint, and operation. A valid workload without a rule for a specific operation must be denied.

### 9.1. Requests on Behalf of a User

If a service calls downstream to complete a user-initiated request, preserve both principals:

- Workload principal identifying the service making the connection.
- User/delegated principal identifying the initiator and the authorized scope.

You can use OAuth Token Exchange or a signed, verified delegation mechanism. Tokens for the target service should have minimal audience and scope. The target service must check both the workload's permissions and the user's permissions on the object. Do not forward the original token to every service by default.

If a background task is system-initiated, use a dedicated system principal with clear permissions and purpose; do not create a fake user to bypass policy.

## 10. Common Attacks and Misconfigurations

### 10.1. Header-Based Identity Spoofing

An application that trusts `X-Service-Name: order-service` or `X-Internal-Caller: trusted` without verifying the header's origin allows callers to self-assert identities. Identity headers are trustworthy only when overwritten by an authenticating proxy inside a protected trust boundary, or when signed/verified under a defined protocol.

### 10.2. Wrong-Audience or Wrong-Issuer Tokens

If a service accepts any validly signed JWT from an issuer without checking `aud`, tokens intended for other services can be reused. Always verify issuer, audience, expiration, algorithm, key, and token type according to the API's profile.

### 10.3. Lateral Movement After Workload Compromise

If every workload can call every service and shares credentials, attackers can move laterally. Reduce risk through dedicated identities, caller-callee allowlists, least-privilege scopes, network policies, egress control, authorization at the receiving service, and monitoring anomalous call paths.

### 10.4. Credential Theft and Replay

Stolen tokens or private keys can be used from another workload. Reduce the window of exposure with short-lived credentials, protected private keys, narrow token audiences, mTLS or appropriate sender-constrained mechanisms, rotation, and anomaly detection. For signed requests, prevent replay with timestamps/nonces and tracking used nonces.

### 10.5. SSRF Creating Internal Call Paths

An endpoint accepting arbitrary URLs can cause the backend to call internal services or metadata endpoints using the workload's own network privileges. Do not let users control the host/port of internal HTTP clients; enforce destination allowlists, validate DNS/IPs, block loopback/private/link-local addresses, and control redirects/egress. Workload authentication at the target service remains necessary because SSRF can originate requests from within the internal network.

### 10.6. Overly Broad Trust Bundles or CA Policies

If a CA issues certificates for many workload types and a receiving service trusts any certificate from that CA, identities may be accepted too broadly. Bind SAN/SPIFFE ID, trust domain, namespace, and workload attributes; separate CAs/trust domains where security boundaries require.

### 10.7. Fail-Open When the Identity Provider Fails

If the application lets requests proceed when it cannot fetch tokens or validate certificates, attackers can exploit dependency failures to bypass authentication. For sensitive APIs, failure to verify identity must deny the request. Verified credentials may be cached for a clearly bounded duration, but never use cache to sustain access indefinitely.

## 11. Configuration and Implementation Examples

### 11.1. Spring Security Resource Server with JWT

Abbreviated configuration example for a service receiving JWT access tokens:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfig {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}))
            .build();
    }
}
```

The resource server must be configured with a trusted issuer/JWK set and an audience validator suited to `inventory-service`; a configuration that only enables a JWT decoder without audience validation is insufficient. Never derive `jwk-set-uri` or issuer from the request. Specific endpoints continue checking scopes and resources:

```java
@PostMapping("/inventory/{itemId}/reservations")
@PreAuthorize("hasAuthority('SCOPE_inventory:reserve')")
ReservationResponse reserve(
        @PathVariable UUID itemId,
        @Valid @RequestBody ReserveRequest request,
        JwtAuthenticationToken authentication) {
    WorkloadPrincipal caller = workloadPrincipal(authentication.getToken());
    return inventoryService.reserve(caller, itemId, request);
}
```

Inside the service, verify that the workload principal matches the authorized caller-callee pair and granted resource scope. Scope annotations are functional checks; they do not automatically validate the item, tenant, quantity, or reservation state.

### 11.2. mTLS at Ingress or Service Mesh

If mTLS is terminated at a proxy/mesh, the configuration must:

- Require client certificates on listeners dedicated to internal services.
- Verify the certificate chain and SAN identity against the trust domain.
- Allow only authorized workload identities to connect to the target service.
- Strip client-supplied identity headers before generating verified metadata.
- Protect the connection from proxy to application and block proxy bypass.
- Synchronize certificate rotation and trust bundles.

Do not treat a sample mesh configuration or annotation as a complete policy. Verify the actual runtime behavior of the dataplane, gateway, and service when requests hit pods/VMs directly.

## 12. Testing Workload Authentication

Testing must include valid, invalid, and unexpected paths:

| Test Category | Scenario | Expected Result |
|---|---|---|
| Identity | Valid workload calls intended target service | Authentication succeeds; principal is recorded |
| Unknown workload | Unissued certificate/token or untrusted subject | Rejected |
| mTLS | Expired certificate, wrong SAN, wrong EKU, or untrusted chain | TLS handshake or policy validation fails |
| JWT | Invalid signature, issuer, audience, token type, `exp`, or `nbf` | Rejected |
| Scope | `order-service` has a token but lacks `inventory:reserve` | Rejected at the endpoint |
| Resource authorization | Valid workload requests a warehouse outside its scope | Cannot access out-of-scope resource |
| Header spoofing | Client sends spoofed `X-Service-Name` | Header ignored/stripped; principal taken from verified credential |
| Lateral movement | Workload A calls an API meant only for workload B | Rejected and audited |
| Federation | Assertion has valid issuer but wrong subject or audience | Cannot exchange for credentials |
| Replay | Signed request reuses nonce or has stale timestamp | Rejected |
| Revocation | Certificate/key/token is revoked | Credential is no longer accepted within designed bounds |
| IdP outage | Authorization server or identity provider is unavailable | Sensitive APIs fail closed; failure is observable |
| Direct path | Calling pod/instance directly bypassing gateway/mesh | Cannot bypass authentication and authorization |
| Delegation | Valid workload but originating user lacks permission on object | Rejected per user/object policy |

Check both responses and side effects. Rejected requests must not create reservations, write data, emit messages, or call downstream services. Tests should run across network paths and proxies close to production to uncover misconfigured trust boundaries.

## 13. Logging, Monitoring, and Incident Response

Logs and traces should show which workload called which service, using which identity, for which endpoint/action, and with what outcome. Useful fields include:

- Verified workload principal/SPIFFE ID or client ID.
- Target service, endpoint, action, and resource ID as appropriate.
- Issuer, audience, or key ID as non-secret metadata.
- Authentication and authorization outcome, with safe reason codes.
- Correlation ID/trace ID, latency, response status, and retry count.
- Events for issuance, rotation, revocation of certificates/tokens, or trust policy changes.

Do not log private keys, client secrets, full access tokens, or raw authorization headers. If token correlation is needed, use a token ID or fingerprint that cannot be reused as a credential.

Monitor these signals:

- A new workload calling a sensitive service or endpoint for the first time.
- Spikes in authentication failures, wrong-audience tokens, or invalid certificates.
- A workload calling services outside its allowlist or operating on unusual tenants/resources.
- Credentials used after rotation/revocation time.
- Increases in egress to unexpected internal hosts/ports, retries, timeouts, or request fan-out.
- A service account or workload identity used from locations inconsistent with its deployment model.

When workload compromise is suspected, identify affected identities and credentials, revoke or rotate them, isolate call paths, review services the workload could reach, inspect data and side effects, and restore policies to a minimal allowlist. Update trust policies and threat models after the incident.

## 14. Pre-Release Checklist

- [ ] Every workload has a dedicated identity, clear owner, and documented purpose.
- [ ] Receiving services verify credentials; private networks or IPs are never treated as sole proof.
- [ ] mTLS verifies chain, SAN/SPIFFE ID, validity period, and trust domain; or tokens verify signature, issuer, audience, expiry, and scope.
- [ ] Credentials are automatically provisioned, short-lived where possible, and have rotation/revocation processes.
- [ ] Workload federation binds exact issuer, subject, and audience.
- [ ] Service-to-service authorization is restricted by caller-callee, endpoint, action, and resource.
- [ ] User context is delegated in a controlled manner when services call on behalf of users.
- [ ] Self-declared identity headers are stripped or untrusted across trust boundaries.
- [ ] Network policies and egress controls restrict paths; direct paths cannot bypass authentication.
- [ ] Internal APIs enforce appropriate timeouts, quotas, payload limits, and retry storm protections.
- [ ] Tests cover wrong-audience tokens, wrong-SAN certificates, header spoofing, lateral movement, replay, and revocation.
- [ ] Logs/traces track workloads and actions without exposing credentials.

## Conclusion

Workload authentication enables services to know accurately which component is calling an internal API. mTLS, OAuth 2.0 Client Credentials, and workload identity federation offer different ways to establish identity; the choice depends on platform, trust boundaries, and operational requirements. After verifying credentials, the receiving service must still authorize by endpoint, action, resource, and business context. Dedicated identities, short-lived credentials, audience/SAN verification, least-privilege policies, rotation, and monitoring limit blast radius when a workload is compromised.
