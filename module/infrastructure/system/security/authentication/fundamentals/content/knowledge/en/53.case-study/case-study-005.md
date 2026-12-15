# Service-to-Service Auth

> **Chapter:** Case study  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Scenario:** Designing authentication among Order Service, Inventory Service, and Payment Service in an e-commerce platform.

## 1. Context

An e-commerce platform splits functionality across multiple services. Order Service receives orders, Inventory Service checks and reserves stock, and Payment Service creates payment requests. Services run across multiple instances, may be deployed across multiple regions, and communicate over internal networks.

When a customer places an order, Order Service must call Inventory Service to reserve stock and call Payment Service to initiate payment. Both target services must know which workload sent the request, whether it arrived over a trusted channel, and whether that workload is authorized to perform the specific action.

An initial design shared a single API key in the environment variables of all three services. This approach was simple but created an overly broad trust zone: if one container was compromised or logs accidentally leaked the key, an attacker could impersonate multiple services. The key did not identify the specific caller, lacked a clear audience, was hard to scope, and revoking it could disrupt the entire system.

The engineering team decided to migrate to workload identities, short-lived access tokens with specific audiences and scopes, and mTLS between services. The system must also distinguish service identities from user identities to avoid turning a valid Order Service request into unrestricted access on a customer's behalf.

This is a design, implementation, and testing case study for service-to-service authentication in the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module. The goal is to model trust boundaries, verify credentials, restrict privileges, prevent replay, and prepare the revocation lifecycle.

### Learning Outcomes

After this case study, learners can:

- Identify workload principals and trust boundaries in a multi-service architecture.
- Choose mechanisms to issue and verify workload credentials.
- Combine OAuth 2.0 Client Credentials with mTLS or strong client authentication.
- Bind tokens to issuer, audience, scope, and expiration.
- Distinguish service identity from user delegation.
- Design least privilege and authorization at target services.
- Handle rotation, revocation, outages, and replay.
- Build a test matrix, observability, and a controlled rollout plan.

## 2. Current Architecture and Issues

Current business flow:

1. Browser sends an order placement request to the API Gateway.
2. Gateway authenticates the user and forwards the request to Order Service.
3. Order Service calls Inventory Service to reserve stock.
4. Order Service calls Payment Service to create a payment intent.
5. Services return results to Order Service, which then responds to the gateway.

### System Diagram

~~~mermaid
flowchart LR
    U["Customer browser"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    I --> DBI[("Inventory DB")]
    P --> DBP[("Payment DB")]
    O --> DBO[("Order DB")]
~~~

### Problems with a Shared API Key

- Cannot identify which service actually called when all workloads share the same secret.
- A single leaked key opens access to multiple APIs.
- Hard to restrict the key by audience, action, or expiration.
- Rotation requires coordinating multiple workloads and easily leaves old keys alive long-term.
- No cryptographic proof binding the request to a specific workload when the key is merely sent as a bearer secret.
- Keys can be copied into images, build logs, environment dumps, or tickets.
- Target services may mistake authentication for authorization and allow any caller holding the key to perform broad actions.

API keys are not always wrong. They can fit certain narrow-scoped API integrations with clear lifecycles and strong protections. However, a shared secret across multiple internal workloads provides no individual identity and fails the isolation requirements of this architecture.

## 3. Security and Business Requirements

The team agreed on requirements before choosing technology.

### Authentication Requirements

- Each workload has its own principal, e.g., `order-service`, `inventory-service`, and `payment-service`.
- Target services verify caller identity from credentials issued by a trusted issuer.
- Credentials are short-lived and automatically provisioned to valid workloads.
- Tokens are usable only for the intended audience and API.
- Connections are protected with TLS; mTLS is used when peer verification at the transport layer is needed.
- Zero shared static secrets between services.

### Authorization Requirements

- Order Service may call Inventory Service's stock reservation endpoint.
- Order Service may create payment intents in Payment Service.
- Order Service must not read card data or call administrative refund endpoints.
- Inventory Service must not create payments.
- Payment Service must not impersonate Order Service to call order administration APIs.
- Each service independently checks permissions and business state at its own boundary.

### Operational Requirements

- Workload credentials can be rotated and revoked without rebuilding all images.
- Audits and metrics track by workload principal.
- Runbooks cover token issuer, certificate authority, or KMS/HSM failures.
- Testing covers multi-instance, multi-region, and cache propagation.
- Never write private keys, client secrets, or raw bearer tokens to logs.

## 4. Defining Workload Identity

A **workload identity** is an identity issued to a running application or workload, such as a service, job, container, VM, or function. It answers: which workload is communicating?

Examples:

| Workload | Illustrative Principal | Responsibility |
|---|---|---|
| Order Service | `spiffe://shop.example/ns/prod/sa/order` | Orchestrates orders |
| Inventory Service | `spiffe://shop.example/ns/prod/sa/inventory` | Reserves and releases stock |
| Payment Service | `spiffe://shop.example/ns/prod/sa/payment` | Creates and manages payment intents |
| Fulfillment Worker | `spiffe://shop.example/ns/prod/sa/fulfillment` | Handles fulfillment |

Principals should be stable per the workload identity contract, rather than relying on hostnames, IPs, or pod names that change on every deployment.

### Identity Issuers

Options include:

- Cloud provider workload identity.
- Kubernetes service accounts federated with an identity provider.
- SPIFFE/SPIRE and SPIFFE Verifiable Identity Documents (SVIDs).
- Certificates issued to workloads by an internal CA.
- An OAuth 2.0 authorization server issuing access tokens after verifying the workload.

Choose an issuer with clear authority, enrollment process, owner, rotation, and revocation. Never let a workload self-assert its principal name in a header and trust that value.

## 5. Choosing an Authentication Model

There are multiple ways to authenticate service-to-service traffic. No single option fits every environment.

| Mechanism | What It Provides | Considerations |
|---|---|---|
| OAuth 2.0 Client Credentials | Access token representing a client/workload | Needs secure client authentication, audience, and scope |
| `private_key_jwt` | Client proves possession of private key to authorization server | Key custody, assertion lifetime, `jti`/replay protection |
| mTLS client authentication | Client authenticates via certificate in TLS handshake | CA trust, SAN mapping, rotation, and revocation |
| SPIFFE/SPIRE SVID | Verifiable workload identity via X.509 or JWT SVID | Trust domain, attestation, and bundle rotation |
| Cloud workload identity | Workload identity bound to cloud infrastructure | Requires proper trust policy and audience configuration |
| Static API key | Shared secret identifying caller by key | Harder rotation, leakage, scoping, and attribution |

### Case Study Decisions

The team selected:

1. Deployment-platform workload identity as the source of principal identification.
2. OAuth 2.0 Client Credentials to obtain access tokens for specific APIs.
3. Client authentication via mTLS or `private_key_jwt` depending on authorization server capabilities.
4. TLS/mTLS for inter-service connections.
5. Resource servers verify tokens and enforce authorization independently.

In environments already running a well-managed service mesh with SPIFFE identities and mTLS, a workload SVID can anchor peer authentication. OAuth access tokens remain useful when API-layer scopes, audiences, and authorization contexts are needed. Avoid stacking redundant credential layers if they add no meaningful control.

## 6. Target Architecture

The Authorization Server issues access tokens to Order Service after verifying its workload credential. Order Service calls Inventory and Payment with tokens scoped to each specific audience. Each resource server validates tokens and permissions.

~~~mermaid
flowchart TD
    W["Order Service workload"] -->|Workload identity| A["Identity / Authorization Server"]
    A -->|Short-lived token: aud=inventory-api| OI["Order Service"]
    OI -->|mTLS + inventory token| I["Inventory API"]
    A -->|Short-lived token: aud=payment-api| OP["Order Service"]
    OP -->|mTLS + payment token| P["Payment API"]
    I -->|Verify identity, token, scope| DI["Inventory policy"]
    P -->|Verify identity, token, scope| DP["Payment policy"]
    DI --> RI["Hold inventory"]
    DP --> RP["Create payment intent"]
~~~

This diagram is conceptual. In practice, token acquisition typically happens through a token client/library or sidecar; services do not necessarily call the authorization server on every request. Token caches must respect expiry, audience, and rotation policies.

### Trust Boundaries

- Workload runtime: where workloads are attested and credentials are provisioned.
- Authorization Server: where clients are verified and tokens are issued.
- Network/TLS boundary: where peers are verified and data in transit is protected.
- Resource Server: where tokens are verified and authorization decisions are made.
- Business data boundary: where tenant, resource ownership, and business state are checked.

A workload authenticated at the TLS layer does not automatically gain permission on every endpoint. Similarly, a valid token does not prove a request carries valid business data.

## 7. Token Contracts per Service

Tokens must be issued for specific resources. Never use one broad-audience token across all APIs merely to reduce token fetches.

### Example Token Claims

Illustrative token for Order Service calling Inventory API:

~~~json
{
  "iss": "https://identity.shop.example",
  "sub": "spiffe://shop.example/ns/prod/sa/order",
  "aud": "inventory-api",
  "iat": 1795341600,
  "nbf": 1795341600,
  "exp": 1795341900,
  "jti": "tok-7f31",
  "scope": "inventory.hold inventory.release",
  "client_id": "order-service"
}
~~~

Values are illustrative. Real token profiles must conform to the authorization server and API contracts. When using JWT access tokens, resource servers must verify signatures and claims; never trust payloads solely because they can be decoded.

### Audience

- Tokens for Inventory API carry audience `inventory-api`.
- Tokens for Payment API carry audience `payment-api`.
- Inventory API rejects tokens intended for Payment API.
- Never use wildcard audiences without a threat model and strict controls.

### Scope

Scopes should express required actions:

- `inventory.hold`
- `inventory.release`
- `payment.intent.create`

Never grant `payment.refund` or `payment.admin` scopes to Order Service if business logic does not require them. Resource servers still validate order state and transaction limits after scopes check out.

### Lifetime and Claims

- Access tokens have short lifetimes matching the threat model.
- Never put passwords, private keys, or unnecessary personal data in tokens.
- `sub` identifies the workload principal per contract.
- `iss` and `aud` must be matched exactly.
- `exp`, `nbf`, and `iat` must be verified with small, bounded clock tolerance.
- `jti` can support correlation/revocation/replay controls, though alone it does not prevent replay unless servers maintain state or enforce sender constraints.

## 8. Token Issuance via Client Credentials

Order Service needs a token for Inventory API:

1. Workload is attested by the runtime and receives its own credential.
2. Token client connects to the authorization server over TLS/mTLS.
3. Client proves identity using mTLS or `private_key_jwt`.
4. Authorization server verifies client, status, allowed scopes, and audience.
5. Authorization server issues a short-lived access token.
6. Token client caches the token keyed by issuer, client, audience, and scope.
7. When the token nears expiry, the client fetches a new token per policy.
8. If the credential is revoked or client disabled, the authorization server rejects subsequent token requests.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant AS as Authorization Server
    participant I as Inventory API
    O->>AS: Client authentication + token request
    AS->>AS: Verify workload identity and allowed scope
    AS-->>O: Access token aud=inventory-api
    O->>I: Request + Bearer token over TLS/mTLS
    I->>I: Verify signature, iss, aud, exp, scope
    I->>I: Check inventory policy and order context
    I-->>O: Hold result
~~~

### No User Context in Client Credentials

Client Credentials represent the workload, not the end user. If a request was initiated by a customer, services may record actor and correlation in business context, but must never pretend a Client Credentials access token is a user token.

If Payment API needs to know which user initiated an operation, use a dedicated delegation/on-behalf-of mechanism, or pass signed actor information with verified provenance. Never trust an `X-User-Id` header self-asserted by the caller.

## 9. When to Use private_key_jwt vs. mTLS?

### private_key_jwt

The client builds a JWT assertion and signs it with its private key to prove identity to the token endpoint. The authorization server verifies the signature using the registered public key.

Controls:

- Assertion carries correct issuer/subject/audience per profile.
- Short assertion lifetime.
- Unique `jti` and replay cache if required by profile.
- Keys protected in KMS/HSM or an appropriate workload keystore.
- Rotation with overlap and revocation workflow.
- Never write assertions or private keys to logs.

### mTLS

The client presents a certificate in the TLS handshake. The server verifies the chain and maps certificate identity to a workload principal. When using OAuth mTLS client authentication or certificate-bound access tokens, comply with the applicable profile.

Controls:

- CA/trust bundle contains only authorized issuers.
- SAN/URI identity is matched exactly.
- Certificates have appropriate EKU/key usage.
- Validity and revocation checked per policy.
- Private keys never leave protected environments.
- Proxies/gateways do not drop or spoof client identity.

### Practical Decision

Choose based on infrastructure and threat model. mTLS authenticates the peer at the connection layer and can protect tokens from being used by a client lacking the certificate if tokens are properly bound. `private_key_jwt` proves the client to the token endpoint, though the returned access token may remain a bearer token without sender constraints. Both mechanisms can complement each other, weighed against certificate and key operational costs.

## 10. Verification at Resource Servers

Inventory API and Payment API must never trust a request merely because it arrived over the internal network. Every request must pass verification at the target service.

### Token Checks

- Accept only configured issuers.
- Verify signatures with trusted keys and allowlisted algorithms.
- Verify audience matches the current API.
- Check `exp`, `nbf`, and clock tolerance.
- Check required scopes/permissions.
- Check client/workload identity per contract.
- Check token revocation or key rejection if architecture supports it.
- Reject malformed tokens or missing claims.

### Transport Checks

- TLS is enabled and certificate chains are valid.
- With mTLS, peer certificates map to registered principals.
- Never trust forwarded certificates/headers from untrusted sources.
- If TLS terminates at a gateway, backends trust only identity context authenticated by the gateway and forwarded over a protected dedicated channel.

### Business Validation

Inventory API must verify:

- Scope `inventory.hold`.
- Order reference exists and belongs to the right tenant.
- Reserved quantity does not exceed limits.
- Order state permits reserving stock.
- Idempotency key bound to the appropriate operation.

Payment API must verify:

- Scope `payment.intent.create`.
- Order is valid and not cancelled.
- Amount/currency sourced from trusted server data, not solely from caller body.
- Idempotency and payment state validated.
- Caller cannot invoke refund/admin endpoints with a create-intent token.

Authentication only identifies the caller; authorization and business validation govern actions.

## 11. Service Identity Differs from User Identity

A common design mistake is forwarding a user identifier from the gateway as a header and treating it as an authenticated identity.

### Two Principal Types

| Type | Question Answered | Example |
|---|---|---|
| Workload principal | Which service is calling? | `order-service` |
| User principal | Which user initiated or is represented? | `customer-482` |

Order Service may authenticate as `order-service` while the request was initiated by `customer-482`. The two pieces of information have different provenance and permissions.

### Never Trust Self-Asserted Headers

Headers such as `X-User`, `X-Role`, or `X-Tenant` sent by clients can be spoofed unless the gateway strips and regenerates them from verified sources. Backends must:

- Block clients from supplying privileged identity headers.
- Have the gateway strip client-supplied headers before adding trusted context.
- Accept context only from the gateway over mTLS or equivalent verification.
- Bind context to request/correlation and preserve provenance.
- Still have authorization services verify user permissions and resource ownership.

## 12. Delegation and On-Behalf-Of

If Payment Service needs to know which user initiated a payment, two common patterns apply:

1. Order Service sends a user-delegated token issued by the authorization server for the exact audience and scope.
2. A token exchange/on-behalf-of mechanism exchanges the input token for a token scoped to Payment API per policy.

Never stuff a user ID into a workload token and call it delegation. Use a token or assertion that explicitly represents user subject, workload actor, audience, scope, and delegation chain per the chosen profile.

### Example Semantics

- Subject: `customer-482`, the represented user.
- Actor/client: `order-service`, the workload making the call.
- Audience: `payment-api`.
- Scope: `payment.intent.create`.
- Context: verified order reference and transaction context.

Payment API checks both user permissions, workload permissions, and transaction policy. A user's right to buy items does not mean Order Service can invoke every Payment API.

### When Delegation Is Unnecessary

If business logic only requires a service to perform an internal task under workload authority, Client Credentials suffice. Never pass user tokens across multiple services merely for convenience; doing so widens token blast radius and complicates audience control.

## 13. Threat Model for Service-to-Service Auth

The threat model must consider credentials, transport, tokens, runtime, and business authorization.

| Threat | Impact | Control |
|---|---|---|
| Shared API key leaked | Impersonation of multiple services | Individual workload identity, independent revoke/rotate |
| Token theft | Bearer token reused | TLS, short lifetime, sender constraints where suitable |
| Token replay | Requests re-sent | Idempotency, nonce/request ID, replay detection |
| Audience confusion | Token for API A accepted at API B | Mandatory audience validation |
| Scope overgrant | Service holds excessive permissions | Least privilege, scope reviews |
| Workload impersonation | Pod/service impersonates another workload | Runtime attestation, mTLS, identity binding |
| Header spoofing | Forged user/role/tenant | Strip untrusted headers, trusted channels |
| SSRF to metadata/token endpoint | Stealing workload credentials | Metadata endpoint protection, egress controls |
| Private key extraction | Client impersonation | KMS/HSM, workload isolation, key rotation |
| Compromised service | Lateral movement | Segmentation, per-service identity, narrow audience |
| Stale JWKS/cache | Revoked keys still trusted | Cache TTL, invalidation, emergency deny |
| Clock skew | Tokens accepted at invalid times | Time sync, bounded leeway |
| Confused deputy | Service misuses its privileges | Audience/scope, delegation semantics, resource checks |

### Blast Radius

If Order Service is compromised, an attacker can exercise Order Service's permissions. The goal is limiting damage to inventory holds and payment intents within necessary bounds—never allowing card data reads, refunds, or Payment administration.

A distinct workload identity per service allows revoking one principal without forcing credential revocation across all other workloads.

## 14. Token Theft, Replay, and Idempotency

Bearer access tokens can be used by anyone possessing the token. Therefore:

- Transmit tokens only over TLS.
- Never place tokens in URLs, query strings, or logs.
- Use short lifetimes aligned with risk.
- Never share tokens across audiences.
- Cache tokens securely by client/audience/scope.
- Limit where tokens can appear in crash dumps or traces.

### Business-Layer Replay Protection

For creating payment intents or reserving stock, network retries may resend the same operation. APIs should use idempotency keys or business request IDs:

~~~http
POST /v1/payment-intents
Authorization: Bearer <access-token>
Idempotency-Key: order-2026-00482-payment
Content-Type: application/json
~~~

The server stores idempotency state keyed by principal, endpoint, and request semantics. A repeated request with the same key and identical payload may return the prior result; the same key with a different payload must be rejected.

Idempotency does not authenticate callers and does not replace tokens. It controls repeated execution of business actions.

### Nonce and Request Signing

If a protocol signs individual requests, timestamps and nonces can bound freshness/replay. The nonce store must support atomic claim operations across the cluster. Checking timestamps alone does not guarantee single-use requests.

## 15. Key, Certificate, and Token Lifecycle

Workload credentials require automated and observable lifecycles.

### Issuance

- Workload is attested by the runtime or orchestrator.
- Identity provider issues short-lived credentials.
- Owner and trust domain are defined.
- Scopes/audiences are granted per policy.

### Rotation

- Generate new keys/certificates in a protected boundary.
- Update public keys/trust bundles or workload credentials.
- Allow a planned short overlap to avoid outages.
- Verify consumers have switched to the new credential.
- Revoke old credentials.
- Monitor requests still using old credentials past the deadline.

### Revocation

- Disable the workload principal or client.
- Revoke certificates/tokens/grants according to credential type.
- Update deny policies at verifiers/gateways.
- Invalidate caches and confirm across all regions.
- Investigate requests executed during the potential exposure window.

### Failure Modes

If the authorization server becomes unavailable, workloads may continue using already-issued tokens until expiry per policy, but must never self-issue credentials or skip verification. Once tokens expire and cannot be refreshed, requests must fail per safe policy and emit metrics/alerts.

## 16. Managing Secrets and Private Keys

Workload private keys should never reside in source code, container images, or shared configuration files.

Options:

- KMS/HSM to sign or decrypt without exporting private keys.
- Workload identity federation to avoid long-lived client secrets.
- Secret manager with access policies scoped to workload principals.
- Memory-backed credential delivery when supported by the platform.
- File permissions and rotation if file-based keys are unavoidable in constrained environments.

### Places to Audit

- Source repositories and commit history.
- Container image layers.
- Build logs and CI artifacts.
- Environment variable dumps.
- Crash dumps and heap dumps.
- Application logs and distributed traces.
- Tickets/chats/documents.
- Backups and snapshots.
- Local developer workstations.

If a key leaks, deleting the file from a new branch does not make the old key safe. It must be revoked/rotated and access history assessed.

## 17. Network Boundaries and Service Mesh

Internal networks do not equate to trusted networks. A compromised workload can send requests to many services if network policies are overly permissive.

### Controls

- TLS on every hop carrying authentication or sensitive business data.
- mTLS between workloads where appropriate.
- Network policies permitting only necessary routes.
- Service mesh identities verified at proxies and application boundaries per design.
- Gateways strip client-asserted identity headers.
- Egress controls restricting SSRF toward metadata endpoints or unnecessary token services.
- DNS/service discovery is not proof of identity.

### Service Mesh Does Not Replace Authorization

Mesh mTLS can verify peer workloads and encrypt connections. However, a valid certificate does not prove a service may call a refund endpoint. APIs still need to verify audience/scope or equivalent policy.

If a proxy terminates mTLS and forwards identity headers to the application, the backend must trust headers only over a protected channel from verified proxies. If clients can connect directly to the backend, controls must prevent proxy bypass.

## 18. Authorization Policy at Target Services

Each resource server enforces policy locally or calls a trusted policy engine. Never rely on the gateway checking once and skipping checks at the target service.

### Illustrative Policy

| Caller | Resource | Action | Result |
|---|---|---|---|
| `order-service` | inventory reservation | `inventory.hold` | Allow |
| `order-service` | inventory reservation | `inventory.release` | Allow per order state |
| `order-service` | payment intent | `payment.intent.create` | Allow |
| `order-service` | card data | `payment.card.read` | Deny |
| `inventory-service` | payment intent | `payment.intent.create` | Deny |
| `payment-service` | order administration | `order.admin.update` | Deny |
| unknown workload | any protected API | any action | Deny |

### Business Invariants

Even when a token carries `payment.intent.create`, Payment API must still verify amount/currency/order state against trusted data. A caller cannot send a low amount in token context while requesting a different charge amount in the body.

Policies must check:

- Workload principal.
- Audience and scope.
- User delegation if present.
- Tenant/resource ownership.
- Business state.
- Idempotency and transaction limits.
- Risk/step-up requirements for sensitive actions.

## 19. Reference Implementation

The examples below are pseudocode illustrating processing order. They are not copy-paste configurations for every framework.

### Token Acquisition in Order Service

~~~text
function getAccessToken(audience, scopes):
    cacheKey = (workloadPrincipal, audience, sorted(scopes))
    token = tokenCache.get(cacheKey)

    if token exists and token.expiresAt > now + refreshSkew:
        return token

    clientProof = workloadCredential.createClientProof(
        audience = authorizationServer,
        shortLifetime = true
    )

    response = authorizationServer.requestClientCredentials(
        clientAuthentication = clientProof,
        audience = audience,
        scopes = scopes
    )

    validateTokenResponse(response)
    tokenCache.store(cacheKey, response.accessToken, response.expiresAt)
    return response.accessToken
~~~

### Request to Inventory API

~~~text
token = getAccessToken(
    audience = "inventory-api",
    scopes = ["inventory.hold"]
)

response = httpClient.post(
    url = inventoryService + "/v1/reservations",
    headers = {
        "Authorization": "Bearer " + token,
        "Idempotency-Key": orderReservationKey
    },
    body = reservationRequest,
    tls = verifiedTlsConfiguration
)
~~~

The token client must handle timeouts, retries, and concurrent refreshes safely. Prevent multiple threads from refreshing concurrently and causing a request storm. Never log tokens when HTTP clients throw exceptions.

### Middleware in Inventory API

~~~text
function handleRequest(request):
    peer = verifyTlsPeerIfRequired(request.tlsSession)
    token = extractBearerToken(request)

    claims = verifyAccessToken(
        token,
        trustedIssuers = configuredIssuers,
        expectedAudience = "inventory-api",
        allowedAlgorithms = configuredAlgorithms,
        clockTolerance = boundedTolerance
    )

    requireScope(claims, "inventory.hold")
    requireWorkloadIdentity(claims.subject, "order-service")
    requireTenantAndOrderOwnership(request.body)
    requireValidOrderState(request.body.orderId)

    return createReservationIdempotently(request)
~~~

This illustrative sequence does not replace a threat review. Token verification libraries must be vetted; middleware must handle exceptions fail-closed and omit sensitive claims from responses.

## 20. Error Handling and Availability

Service-to-service auth requires deliberate error handling because a token failure can cascade into an outage across the entire request chain.

| Failure | Expected Behavior |
|---|---|
| Token endpoint timeout | Retry with backoff/deadline; never skip auth |
| Client credential revoked | Do not issue new tokens; alert owner |
| Access token expired | Refresh per policy; old requests cannot auto-extend privileges |
| Wrong issuer/audience | Reject request and log reason code |
| JWKS refresh failure | Use only verified cached keys within policy limits |
| mTLS certificate expired | Handshake fails; rotation/runbook handles |
| Slow revocation propagation | Mark containment not yet global and monitor verifiers |
| Missing session/user context | Do not guess user identity |
| Resource server unavailable | Return appropriate dependency error; do not grant fallback access |
| Clock skew beyond tolerance | Reject per policy; alert time service |

### Retries

- Enforce an overall deadline across the request chain.
- Exponential backoff with jitter for token acquisition.
- Never retry 4xx errors caused by credential/policy rejections indefinitely.
- Use idempotency keys for business requests.
- Circuit breakers must never bypass authentication.
- Never log bearer tokens or client assertions in error reports.

### Availability and Fail-Safe

If the token issuer loses connectivity, already-issued tokens may remain accepted until expiry per policy and cache semantics. Once tokens expire without refresh capability, services must fail per safe policy rather than stretching token lifetimes indefinitely to mask outages.

## 21. Logging, Auditing, and Monitoring

Every service needs visibility into workload identities and authorization decisions without logging secrets.

### Recommended Audit Events

- UTC timestamp.
- Event ID and correlation ID.
- Caller principal reference.
- Target service/API.
- Checked audience and scope at appropriate granularity.
- Authentication outcome and authorization outcome.
- Safe reason group.
- Region/node/service version.
- Idempotency reference if needed for investigation.

Never log raw access tokens, private keys, client assertions, certificate private material, or full request bodies containing sensitive data.

### Suggested Metrics

- Token issuance success/failure by client class.
- Token endpoint latency and error rate.
- Service request auth success/denial.
- Invalid issuer/audience/signature counts.
- mTLS handshake failures.
- Token expiry/refresh rates.
- Revocation propagation time.
- Request replay/idempotency conflict counts.
- Unrecognized workload principals.

Metric labels must be bounded. Never put token IDs, request IDs, or volatile workload instance IDs into high-cardinality labels.

### Alerts

- New or unauthorized workload principal appears.
- Unusual spikes in token issuance.
- A client requests scopes outside its baseline.
- Elevated audience mismatches.
- Certificates nearing expiry or revoked certificates still sending requests.
- Requests using old credentials past rotation deadlines.
- Prolonged token endpoint or JWKS refresh errors.
- A workload calling APIs outside the approved communication graph.

## 22. Rollout Plan

Migrating from a shared API key to workload identities requires staged transitions and verification.

### Phase 1: Inventory

- List service callers, target APIs, and data flows.
- Locate all shared keys and their owners.
- Classify endpoints by sensitivity.
- Identify dependencies, owners, and traffic baselines.

### Phase 2: Identity Foundation

- Set up workload identity providers/attestation.
- Register principals for every workload.
- Configure the authorization server and client authentication.
- Configure audiences, scopes, and token lifetimes.
- Establish CA/trust bundles if using mTLS.

### Phase 3: Shadow Validation

- Issue new tokens to test/staging workloads.
- Verify tokens and policies in observation mode if supported by architecture.
- Compare new decisions against current allowlists/legitimate traffic.
- Identify unregistered services or missing scopes.
- Never log tokens in shadow telemetry.

### Phase 4: Enforce per Service

- Enable enforcement on one target service first.
- Migrate a small cohort of callers.
- Verify denials, latency, dependencies, and rollback.
- Expand across services/regions as criteria are met.
- Maintain a time-boxed rollback path and never keep shared keys alive indefinitely.

### Phase 5: Revoke Shared Key

- Confirm all callers have migrated.
- Revoke the old key.
- Verify requests using the old key are rejected.
- Search for the key in source, images, CI artifacts, and secret stores.
- Record completion and close migration exceptions.

## 23. Test Matrix

Test in authorized environments using simulated workload principals, keys, certificates, and tokens.

| Case | Expected Result |
|---|---|
| Order Service with valid identity | Authorization Server issues token for the right client |
| Invalid client authentication | No token issued |
| Unregistered workload principal | Rejected |
| Token with valid issuer, audience, scope | Request proceeds to policy evaluation |
| Token with Payment audience sent to Inventory | Inventory rejects |
| Token missing `inventory.hold` scope | 403/deny per API contract |
| Expired token | Rejected |
| Token before `nbf` | Rejected |
| Invalid token signature | Rejected |
| Non-allowlisted algorithm | Rejected |
| Untrusted issuer | Rejected |
| Token payload tampered | Signature validation fails |
| Expired or replayed client assertion | Token endpoint rejects |
| mTLS certificate wrong SAN/CA | Handshake or identity mapping fails |
| Revoked certificate | Verifier enforces revocation policy |
| Private key rotated | New workload succeeds; old key revoked on schedule |
| Token issuer unavailable | No fail-open; retry/backoff and alert |
| Stale JWKS cache | Freshness policy applied; unverified new keys rejected |
| Token used from different workload when sender-constrained | Proof/peer mismatch rejected |
| Spoofed `X-User-Id` from client | Gateway strips or backend ignores |
| Order Service calls `payment.refund` | Authorization rejects |
| Inventory Service calls payment intent | Authorization rejects |
| Tenant/resource mismatch | Request rejected |
| Repeated payment request with same idempotency key | No duplicate payment intent created |
| Same nonce sent concurrently | Only one request claims nonce if protocol requires single-use |
| Old shared API key after cutover | Rejected |
| One region has not received revocation | Rollout/containment not yet confirmed complete |
| Token appears in logs/traces | Secret scan detects; pipeline must fail |
| Workload redeployed | New identity issued via attestation, no shared secret used |

## 24. Incident Scenario: Order Service Compromised

Suppose an attacker compromises an Order Service container. The attacker can read process memory, token caches, or call APIs using the container's workload identity.

### Potentially Affected Scope

- Tokens for `inventory.hold`.
- Tokens for `payment.intent.create`.
- Order data and request contexts readable by the service.
- User-delegated tokens if the service is allowed to exchange them.
- Workload identity credentials or metadata endpoint access.

### Containment

1. Isolate the compromised workload instance or deployment.
2. Disable/revoke the workload principal per incident policy.
3. Revoke associated tokens/grants and block new token issuance.
4. Revoke or rotate related certificates/private keys.
5. Verify Inventory and Payment reject old tokens/identities across all regions.
6. Audit requests and payment intents created during the incident window.
7. Review workload roles, scopes, audiences, and delegation grants.
8. Investigate metadata endpoints, secret managers, and runtime attestation.
9. Redeploy from verified images/configs with a fresh identity.
10. Monitor the old principal and anomalous requests post-containment.

### Why Per-Workload Identity Matters

If every service shared one API key, revoking the key could halt all integrations without indicating which service was compromised. With distinct identities, the team can isolate Order Service, keep Inventory and Payment safely operational, and accurately audit granted permissions.

## 25. Policy and Token Request Examples

Example JSON illustrating an authorization policy. This is a conceptual configuration requiring translation into real schemas and policy engines.

~~~json
{
  "client": "order-service",
  "workload_principal": "spiffe://shop.example/ns/prod/sa/order",
  "allowed_grants": ["client_credentials"],
  "resources": {
    "inventory-api": ["inventory.hold", "inventory.release"],
    "payment-api": ["payment.intent.create"]
  },
  "token_policy": {
    "max_lifetime_seconds": 300,
    "require_authenticated_client": true,
    "require_audience": true
  },
  "owner": "commerce-platform"
}
~~~

This policy does not grant `payment.refund` or `payment.admin`. Scope changes require review and approval, with auditing and tests.

### Illustrative Token Request

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.shop.example
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.hold&audience=inventory-api
~~~

Client authentication follows the chosen profile, such as mTLS or `private_key_jwt`. Never send client secrets in query strings, and never log request bodies containing assertions/secrets.

## 26. Service-to-Service Auth Design Checklist

- [ ] Each workload has its own principal and owner.
- [ ] Workload identities are issued from a source with clear attestation/trust.
- [ ] No shared static API keys across multiple services.
- [ ] Client authentication uses mTLS, `private_key_jwt`, or an appropriate strong mechanism.
- [ ] Access tokens have specific audiences, scopes, and lifetimes.
- [ ] Resource servers verify issuer, signature, audience, expiry, and scope.
- [ ] TLS is enabled; mTLS is used per the trust model.
- [ ] Client-supplied identity headers are not directly trusted.
- [ ] Service identity is distinguished from user identity.
- [ ] Delegation/on-behalf-of uses dedicated token semantics and audiences.
- [ ] Authorization and business validation occur at target services.
- [ ] Idempotency/replay controls match business actions.
- [ ] Keys/certificates/tokens have issuance, rotation, and revocation.
- [ ] Secrets/private keys are protected and absent from logs.
- [ ] Cache/JWKS/revocation propagation is tested.
- [ ] Network policies restrict routes and egress.
- [ ] Monitoring tracks principal, audience, scope, and necessary reason groups.
- [ ] Incident runbooks can isolate one workload without losing system-wide control.
- [ ] Tests cover negative, replay, concurrency, expiry, revocation, and multi-region cases.
- [ ] Old shared keys are revoked post-cutover and verified.

## Key Takeaway

Service-to-service authentication must accurately answer which workload is calling and whether its credential was issued by a trusted issuer. OAuth Client Credentials, workload identity, mTLS, or `private_key_jwt` can combine to provide distinct identities, short-lived audience/scope-bound tokens, and verified transport channels.

Authentication does not automatically grant business permissions. Target services must still check scope, resource, tenant, state, and idempotency. Distinguish workload principals from user principals; use delegation only when necessary and via verified mechanisms. Distinct identities, least privilege, rotation/revocation, and verification across every node limit blast radius when a workload is compromised.
