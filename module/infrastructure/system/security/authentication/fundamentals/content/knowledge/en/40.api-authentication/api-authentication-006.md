# Service-to-service API authentication

> **Chapter:** API Authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — study identity verification principles from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity federation, and account recovery. Learners learn to model trust boundaries, defend against phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Designing how one service proves its identity when calling another service's API; using workload identity, OAuth 2.0 client credentials, access tokens, client authentication, and token-binding mechanisms; validating tokens and enforcing authorization by audience, scope, resource, and tenant; managing credentials, rotation, revocation, delegation, and monitoring in distributed environments.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish service identity, client authentication at the Authorization Server, and access-token validation at the API.
2. Describe the OAuth 2.0 Client Credentials flow and explain why it fits services acting on their own behalf.
3. Compare client secrets, `private_key_jwt`, mTLS, workload identity federation, and API keys.
4. Design access tokens with appropriate audiences and scopes; distinguish opaque tokens from JWTs.
5. Validate signatures, issuers, audiences, lifetimes, token types, and claims according to an agreed profile.
6. Enforce authorization by service, action, resource, and tenant instead of merely trusting that the client authenticated.
7. Distinguish autonomous service-to-service calls from services calling on behalf of a user; use token exchange or delegation when needed.
8. Manage secrets, keys, certificates, token caches, rotation, revocation, and compromise incidents.
9. Test wrong issuer/audience/scope tokens, replay, confused deputy attacks, credential leakage, and failure scenarios in distributed systems.

## 1. What is service-to-service authentication?

**Service-to-service authentication** is the process by which a workload proves its identity to another service/API before a request is processed. A workload may be a backend application, worker, scheduled job, API gateway, integration service, or code running inside a container/VM.

Examples in a learning platform:

- Order Service calls Payment API to create a payment intent.
- Enrollment Service calls Course API to check enrollment eligibility.
- Notification Worker calls Messaging API to deliver notifications.
- Reporting Service calls Analytics API to retrieve tenant-scoped metrics.

The target API needs to know which workload is calling and whether the request is permitted. Relying solely on internal IP addresses, pod names, or shared network residency does not verify identity.

### Three questions that must be answered

1. **Who is calling?** Which service, in which issuer/trust domain, environment, and tenant?
2. **Is the evidence valid?** Was the credential/token/certificate issued by a trusted authority, is it still valid, and does it carry the right audience?
3. **What is it allowed to do?** Does the service have permission to invoke this endpoint/action on the specific resource and tenant?

Authentication and authorization are related but distinct decisions. A service with a valid identity may still be unauthorized to issue refunds or read another tenant's data.

## 2. Distinguishing API authentication layers

| Layer | Question | Example |
| --- | --- | --- |
| **Workload identity** | Which process/service is running? | SPIFFE ID, cloud workload identity, service account. |
| **Client authentication** | How does the client prove its identity to the Authorization Server? | `client_secret_basic`, `private_key_jwt`, mTLS. |
| **Token issuance** | Which access permissions did the Authorization Server grant? | Access token for Payment API with narrow scope. |
| **Token validation** | How does the target API verify the token is valid for it? | Signature/introspection, `iss`, `aud`, `exp`. |
| **Authorization** | What operations may the caller perform on which resources? | Create payment intent only for orders in the granted tenant. |
| **Delegation** | Which actor is the service calling on behalf of? | Token exchange or on-behalf-of flow. |

### One flow can carry multiple identities

When Order Service calls Payment API on behalf of a learner, several identities may coexist:

- Workload identity: Order Service.
- Client identity at the Authorization Server: OAuth client representing Order Service.
- Subject: the learner initiating the order.
- Actor: Order Service executing the request on the learner's behalf.
- Resource server: Payment API.

Do not collapse these identities into a single user or client field. When the system needs to know both the workload and the user, tokens and request context must represent delegation in a verified way.

## 3. Common service authentication models

| Model | Evidence | Best suited when | Key limitations |
| --- | --- | --- | --- |
| OAuth 2.0 Client Credentials | Client authentication at Authorization Server and access token. | Service calls APIs on its own behalf. | Requires client credential and token policy management. |
| Private key JWT | JWT assertion signed by the client's private key. | Client can protect a private key and wants to avoid shared secrets. | Requires key, audience, assertion expiry, and replay management. |
| mTLS | Client certificate and private key proof in TLS. | Connection-layer workload auth or certificate-bound tokens are needed. | PKI, trust bundles, rotation, and TLS termination complexity. |
| Workload identity federation | Cloud/orchestrator identity exchanged for short-lived credentials/tokens. | Workloads run on cloud or platform with an identity provider. | Requires precise trust relationship and claim mapping configuration. |
| API key | Secret or key identifier issued by the API provider. | Simple integrations or legacy systems with limited scopes. | Typically a bearer/shared secret; easy to leak and poor for delegation. |
| Signed request / HMAC | Signature or MAC binding request elements. | APIs using custom request-signing protocols or webhooks. | Requires canonicalization, key lifecycle, nonces/timestamps, and replay stores. |

Systems can combine layers. For instance, a workload uses mTLS to authenticate connections, OAuth access tokens to carry audience/scope, and a policy engine to make resource-level decisions.

## 4. OAuth 2.0 Client Credentials Grant

The Client Credentials Grant is defined in OAuth 2.0 for confidential clients needing an access token to access resource servers under the client's own authority. This flow involves no interactive user in the authorization request.

### When to use it

- Background workers calling internal APIs.
- Services reading data or executing tasks within their own permissions.
- Scheduled jobs running under a service identity.
- Backend integrations registered with the Authorization Server.

Never use Client Credentials to simulate user login. The token represents the client/service; if business logic requires acting on a user's behalf, use a separately authorized and verified delegation model.

### General flow

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server
    W->>AS: Token request + client authentication
    AS->>AS: Verify client, status and policy
    AS-->>W: Access token + expires_in
    W->>API: API request + Bearer access token
    API->>API: Verify token and authorization
    API-->>W: Response per granted permissions
~~~

### Illustrative token request

~~~http
POST /oauth2/token HTTP/1.1
Host: id.example.edu
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=payments.intent.create
~~~

This illustrates structure only. Clients must use the token endpoint and authentication method registered with the Authorization Server. Never send client secrets in query strings or write credentials to logs.

### Illustrative token response

~~~json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "payments.intent.create"
}
~~~

Actual `expires_in` and `scope` are decided by the Authorization Server per client registration and policy. Clients must honor the granted scope in the response rather than assuming all requested scopes were approved.

### Key requirements

- The client must be confidential and properly protect its credentials.
- Tokens carry only necessary permissions and target the right API audience.
- Access tokens have bounded lifetimes—never non-expiring.
- The target API still validates tokens and enforces authorization.
- Client credentials must never be placed in browsers/public mobile apps as if they could remain secret.

## 5. Client authentication at the Authorization Server

Client Credentials is only the grant type. The client must still prove its identity at the token endpoint using a registered authentication method.

### Client secret

Supported methods may include:

- **`client_secret_basic`:** sends client ID/secret via HTTP Basic over TLS.
- **`client_secret_post`:** sends credentials in the form body; generally avoided when better methods apply due to logging or handling risks.
- Secrets are issued separately per client and environment.

Secrets must live in a secret manager or equivalent protection mechanism. Never put secrets in source code, container images, Git-committed config files, URLs, or logs.

### Private key JWT

The client builds a JWT assertion and signs it with its private key. The Authorization Server verifies the signature using the registered public key.

Claims typically required per profile:

- `iss`: client identifier.
- `sub`: client identifier.
- `aud`: token endpoint or audience required by the Authorization Server.
- `iat`: issuance time.
- `exp`: short expiration.
- `jti`: unique identifier to assist replay prevention.

JWT assertions must be short-lived, carry the exact audience, and follow the Authorization Server's one-time/replay rules. Never reuse a long-lived assertion indefinitely.

### mTLS client authentication

The client proves possession of its certificate's private key during the TLS handshake with the token endpoint. The Authorization Server maps the certificate to a registered OAuth client.

mTLS client authentication authenticates the client at the token endpoint and can also bind access tokens to certificates per RFC 8705. Simply enabling mutual TLS at the network layer without explicit client identity mapping and policy is insufficient.

### Choosing a method

| Condition | Potentially suitable option |
| --- | --- |
| Simple secret manager and client registration | Short-lived rotating client secrets. |
| PKI/key management available and avoiding shared secrets | `private_key_jwt`. |
| Mature workload certificate lifecycle | mTLS client authentication. |
| Cloud platform with workload identity provider | Federation/exchange for short-lived tokens. |

No method is automatically secure if private keys, secrets, issuer metadata, or client registrations are poorly managed.

## 6. Workload identity and federation

Workload identity is an identity assigned to a running service, typically grounded in its runtime environment and platform-verified attributes.

Sources can include:

- Kubernetes service accounts.
- Cloud workload identity.
- VM instance identity.
- SPIFFE/SPIRE.
- Cloud provider managed identities.
- Certificates issued by an internal CA.

### Why use workload identity?

A service can acquire short-lived credentials from its runtime identity without baking long-lived secrets into images or source code. An Authorization Server or identity broker validates the platform assertion and issues an API token.

~~~mermaid
flowchart TD
    W["Running workload"] --> P["Platform identity / attestation"]
    P --> B["Identity broker / STS"]
    B --> V["Verify issuer, subject and claims"]
    V --> T["Issue short-lived token for audience"]
    T --> API["Resource API"]
    API --> A["Validate token and authorization"]
~~~

### Federation requires strict bindings

- Trust only configured issuers.
- Validate subject/service account/workload attributes against an allowlist.
- Restrict audience so assertions cannot be replayed at other brokers/APIs.
- Check lifetimes and signatures.
- Never grant all pods in a cluster identical privileges.
- Separate trust across environments, tenants, and workload roles.
- Maintain incident response plans if a cloud identity, node, or control plane is compromised.

Never treat self-declared namespace names or labels as proof unless verified by the platform.

## 7. What is an access token and what does it represent?

An access token is a credential issued by an Authorization Server allowing a client to access a resource server within granted bounds. Tokens can be opaque or self-contained JWTs.

With Client Credentials, tokens typically represent the client/service. Claim names and subject representations depend on issuer and profile. Never assume every access token shares the same schema.

### Tokens should be constrained by

- **Issuer:** issuing authority trusted by the API.
- **Audience:** target API/resource server intended to receive the token.
- **Scope/permission:** permitted operations.
- **Subject/client:** principal the token represents.
- **Expiration:** validity window of the token.
- **Tenant/resource context:** data boundaries if used by the architecture.
- **Sender constraint:** certificate or proof-of-possession binding when needed.

A token issued for the Reporting API must not be accepted automatically at the Payment API. Audience restrictions prevent accidental or malicious cross-service token reuse.

### Never use ID tokens to call APIs

OIDC ID tokens are issued to clients to convey authentication event and subject details during login flows. Access tokens are for resource servers. APIs must never accept ID tokens in place of access tokens simply because both are JWTs.

## 8. JWT access tokens: profile-compliant validation

JWT is a token format verifiable via signature or MAC per profile. Decoding the payload never proves trustworthiness.

Resource servers must verify at minimum per issuer contract:

1. Signature with a key belonging to a configured issuer.
2. Algorithm in allowlist; never trust arbitrary algorithm selections from the header.
3. Exact `iss` match to a trusted issuer.
4. `aud` contains this API's identifier.
5. `exp` has not passed and `nbf` is active if present.
6. `iat` is within reasonable policy bounds.
7. Token type/profile matches what the API accepts for access tokens.
8. Scopes/permissions suffice for the action.
9. Required profile claims are present with expected types.
10. Token is not revoked or denylisted if stateful checks are required.

When using the RFC 9068 JWT Access Token Profile, resource servers must follow its requirements including `typ` and claim semantics. For other issuers, follow documented metadata and agreed contracts instead of generic assumptions.

### JWKS and key rotation

Authorization Servers typically publish public signing keys via a JWKS endpoint. Resource servers should:

- Configure issuer and JWKS URI from trusted sources.
- Cache keys per policy and support key rotation.
- On an unknown `kid`, rate-limit JWKS refreshes to prevent request storms.
- Never fetch arbitrary `jku` or `x5u` URLs from token headers.
- Never accept keys or issuers specified inside the token itself.
- Overlap old and new keys while previously issued valid tokens remain unexpired.

### Validation pseudocode

~~~text
token = extract_bearer_token(request)

claims = verify_signature_using_trusted_issuer_keys(token)
require_exact_issuer(claims.iss)
require_expected_audience(claims.aud, this_api)
require_valid_time(claims.exp, claims.nbf, allowed_clock_skew)
require_expected_access_token_profile(token.header, claims)
principal = map_client_or_subject(claims)
require_scope_for_action(principal, claims.scope, request.action)
require_tenant_and_resource_access(principal, claims, request.resource)
continue_request()
~~~

This is pseudocode. Production systems require vetted JWT/OAuth libraries, consistent error handling, and zero custom cryptography.

## 9. Opaque tokens and introspection

Opaque tokens expose no claims for local decoding by resource servers. The API sends the token to the Authorization Server's introspection endpoint (or trusted gateway) to check active status and retrieve policy-scoped metadata.

### Advantages

- Resource servers need not understand internal token formats.
- Authorization Server can reflect revocations more rapidly.
- Centralizes token validity logic and metadata.
- Prevents clients from directly inspecting claims inside the token.

### Limitations

- Each introspection adds a network dependency and latency.
- Authorization Server outages can impact APIs.
- Caching introspection responses delays revocation enforcement.
- Resource servers must authenticate to the introspection endpoint.

### Cache policy

Active result caches need TTLs matched to sensitivity and revocation requirements. Do not cache active results for long periods if tokens may be compromised or urgently revoked. When introspection is unavailable, fail-open/fail-closed behavior must be explicitly defined per API type and impact.

## 10. Authorization: scope does not replace resource checks

Scopes typically represent API/action-level permissions, such as:

- `enrollment.read`
- `enrollment.write`
- `payments.intent.create`
- `payments.refund`
- `reports.export`

Scopes alone do not authorize a service to access every record or tenant. The resource server must also check:

- Is the principal authorized for this tenant?
- Does the resource belong to a valid tenant/owner?
- Is the action valid for the business state?
- Are amount, quota, or transaction risk limits satisfied?
- Is the request exercising delegated permissions via an authorized actor?

### Policy examples

| Workload principal | Scope | Resource condition | Outcome |
| --- | --- | --- | --- |
| `order-service` | `payments.intent.create` | Order belongs to granted tenant | Allow |
| `order-service` | `payments.refund` | No refund privilege | Deny |
| `reporting-service` | `reports.read` | Tenant is in allowlist | Allow |
| `notification-worker` | `notifications.send` | Only messages created by trusted workflow | Allow |
| `unknown-client` | `payments.*` | Any | Deny |

Apply deny-by-default. Never grant broad `admin`, `internal`, or `all` scopes for convenience without explicit justification and controls.

## 11. Autonomous services vs. services acting on behalf of users

This distinction is fundamental in API design.

### Autonomous service (machine-to-machine)

Order Service calls Payment API to execute tasks under Order Service's own authority. Client Credentials typically fits. The token represents the service principal with its granted scopes.

### Service acting on behalf of a user (delegation)

A user signs in to the Learning Platform, and Learning API calls Enrollment API on that user's behalf. Never use Learning API's standalone client credentials to treat every user request as holding uniform service authority.

A delegation model requires:

- Subject: the user being represented.
- Actor/client: the service making the call.
- Audience: target API.
- Scope/permission: delegated authority.
- Context: tenant, transaction, and authentication assurance if required by business logic.

### Token exchange

OAuth 2.0 Token Exchange (RFC 8693) exchanges an input token for a new token tailored to a different audience, scope, or delegation context under Authorization Server policy.

~~~mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant A as Learning API
    participant AS as Authorization Server
    participant B as Enrollment API
    User->>A: Request with access token for Learning API
    A->>AS: Token exchange / delegation request
    AS->>AS: Verify subject, actor, audience and policy
    AS-->>A: New token with Enrollment API audience
    A->>B: Request with Enrollment API audience token
    B->>B: Verify token and delegated permissions
    B-->>A: Result
~~~

Never forward the exact same bearer token across every downstream service. Tokens should carry the receiving API's audience; when delegating, token exchange must preserve subject/actor accurately without escalating privileges outside policy.

## 12. API keys: when to use and limitations

An API key is typically a secret issued to an integration or client to call an API. While simple, it carries limitations:

- Usually a bearer secret: anyone holding it can use it.
- Typically outlives access tokens.
- Often lacks explicit audience, scope, or granular delegation.
- Easily leaked in source code, browsers, mobile apps, URLs, or logs.
- Rotation/revocation can be manual and slow.
- Hard to distinguish end users from the calling service.

If API keys are still used:

- Issue distinct keys per integration, environment, and tenant.
- Store hashes or suitable verifiers server-side; display the secret only once.
- Use a public key ID to look up records, never the secret as an identifier.
- Attach scope, quota, expiry, and owner.
- Never pass keys in URLs/query strings.
- Protect with TLS and secret managers.
- Support overlapping rotation, emergency revocation, and last-used telemetry.
- Never grant admin privileges by default.
- Plan migration toward OAuth client credentials or workload identity as the platform matures.

API keys should never act as permanent, lifecycle-free service account passwords.

## 13. mTLS, DPoP, and sender-constrained tokens

Bearer tokens work for anyone possessing them. If stolen, attackers can invoke APIs within the token's bounds until it expires or is blocked.

Sender-constrained tokens bind the token to a private key or certificate so an isolated stolen token is harder to misuse.

### Certificate-bound access tokens

RFC 8705 describes OAuth mTLS client authentication and certificate-bound access tokens. Tokens contain a confirmation claim referencing a certificate thumbprint; resource servers match that binding against the certificate presented on the verified TLS connection.

### DPoP

DPoP (RFC 9449) uses a per-request proof JWT signed by the client. The proof binds HTTP method, URI, timestamp, and unique identifier, and binds to the access token depending on flow. Resource servers verify proofs and detect replay per policy.

### Choosing a mechanism

| Mechanism | Binding | Operational considerations |
| --- | --- | --- |
| Bearer token | No sender binding by default. | TTL, audience, scope, secure storage, revocation. |
| mTLS-bound token | TLS client certificate. | PKI, certificate rotation, TLS termination, and thumbprint validation. |
| DPoP-bound token | Client key proof-of-possession per request. | Key lifecycle, `htm`/`htu`, `jti`, nonce, and replay detection. |

Never skip issuer, audience, scope, or authorization checks because DPoP or mTLS is enabled. If the private key leaks alongside the token, risk remains.

## 14. Token propagation across multiple services

A request may traverse API Gateway, Order Service, Pricing Service, Payment Service, and Audit Service. Every hop must receive the right identity and minimal authority.

### Anti-pattern: forwarding one token everywhere

Forwarding an access token whose audience is the Gateway or Order API to every downstream service widens token usability and increases the blast radius if any downstream service is compromised.

### Better design

- Each API verifies its own audience.
- Use token exchange to obtain audience-specific tokens downstream when needed.
- Keep subject and actor delegation explicit.
- Never widen scopes during token exchange.
- Pass separate correlation IDs for tracing—never use correlation IDs as credentials.
- If a gateway terminates mTLS, backends trust identity propagation only from authenticated, integrity-protected gateways.
- Restrict which services may call which services.

~~~mermaid
flowchart TD
    C["Caller workload"] --> A["Authorization Server"]
    A --> T1["Token: audience Order API"]
    T1 --> O["Order API"]
    O --> X["Policy-governed token exchange"]
    X --> T2["Token: audience Payment API"]
    T2 --> P["Payment API"]
    O --> AU["Audit API"]
    P --> AU
~~~

Not every hop requires token exchange. Internal service identities and policies can be used where trust boundaries are clearly defined; what matters is preventing uncontrolled proliferation of broad-authority tokens.

## 15. Credentials, token caching, and rotation

### Client credential lifecycle

- Every workload/client has a dedicated identity.
- Never share credentials across dev, test, and production.
- Store secrets/private keys in secret managers, HSMs, or platform identity agents.
- Restrict secret read access strictly to processes requiring it.
- Track last-used timestamps, expiry, owner, and environment.
- Maintain rotation, overlap, and revocation workflows.
- Decommissioned workloads must have their credentials revoked.

### Token cache

Tokens can be cached to reduce token endpoint load. Cache keys must include all factors affecting the token: client identity, audience/resource, scope, tenant, and sender-binding context.

Never share a cache entry across two distinct clients or audiences. Never serve expired cached tokens or already revoked tokens if immediate revocation state exists.

### Rotation

1. Provision the new credential.
2. Update workloads/secret providers.
3. Obtain a new token and verify API calls succeed.
4. Drain or roll older instances.
5. Revoke the old credential after the defined overlap window.
6. Confirm no workloads continue using the old credential.

Never rotate secrets by overwriting them globally without knowing which replicas have picked up the new config.

## 16. Revocation, expiry, and compromise response

Short-lived access tokens limit how long a leaked token remains usable, yet expiry is not the only control.

### Opaque tokens

Can be revoked at the Authorization Server and verified via introspection. Effective revocation speed depends on cache TTLs and resource server connectivity.

### JWT access tokens

Resource servers verify locally until `exp`. Earlier revocation requires:

- Denylist by `jti` or token reference.
- Subject/client version checks.
- Introspection or online state checks.
- Short token TTLs.
- Event-driven cache invalidation.
- Sender-constrained tokens.

### When a client credential is compromised

1. Identify affected client, key/secret, workload, audience, and tenants.
2. Disable or revoke the compromised credential.
3. Revoke associated tokens/grants where possible.
4. Block the client principal at APIs during containment.
5. Issue a new credential via a trusted provisioning authority.
6. Audit token issuance logs, API access, and executed actions.
7. Narrow scopes/audiences or fix policies if permissions were overly broad.
8. Monitor post-rotation traffic and document the incident audit.

Rotating a client secret while continuing to honor tokens already minted for an attacker is often insufficient. Evaluate token lifetimes, revocation design, and resource server behavior.

## 17. Trust boundaries at the API Gateway and service mesh

A gateway can validate access tokens at the edge, while the backend must know precisely what the gateway verified and what the backend itself must check.

### Gateway model

- Gateway validates token, audience, and edge policies.
- Gateway connects to the backend over mTLS.
- Backend authenticates the gateway on the internal hop.
- Verified identity/context is forwarded via integrity-protected tokens or metadata.
- Backend still checks business authorization for resources/actions it owns.

### Risks

- Backend reachable directly, bypassing the gateway.
- Client-supplied identity headers not stripped.
- Gateway checks token without propagating accurate audience/subject context.
- Backend blindly trusts all gateway traffic without checking tenant/resource.
- Service mesh mTLS enabled with overly permissive authorization policies.

Never use IP allowlists or network location in place of workload authentication. Network policies and mTLS complement each other; API-layer authorization remains essential.

## 18. Implementation in Java and Spring Security

### 18.1 Configuring OAuth2 client credentials

Illustrative Spring Boot configuration for a service client:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          enrollment-api:
            provider: internal-idp
            client-id: learning-api
            client-secret: CLIENT_SECRET_FROM_SECRET_MANAGER
            authorization-grant-type: client_credentials
            client-authentication-method: client_secret_basic
            scope:
              - enrollment.read
        provider:
          internal-idp:
            token-uri: https://id.example.edu/oauth2/token
~~~

Illustrative config only. Secrets must be injected from a secret manager or protected environment; placeholders are not real secrets. In production, choose `private_key_jwt` or mTLS if supported by the Authorization Server.

Clients should use `OAuth2AuthorizedClientManager` or equivalent to fetch and cache tokens by registration/audience/scope rather than hitting the token endpoint on every request unnecessarily.

### 18.2 Resource Server JWT validation

Illustrative Spring Security configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.edu";
        String jwkSetUri = "https://id.example.edu/.well-known/jwks.json";

        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(jwkSetUri)
                .build();

        decoder.setJwtValidator(
                JwtValidators.createDefaultWithIssuer(issuer)
        );

        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/internal/reports/**")
                        .hasAuthority("SCOPE_reports.read")
                        .requestMatchers("/internal/payments/**")
                        .hasAuthority("SCOPE_payments.intent.create")
                        .anyRequest()
                        .authenticated()
                )
                .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> { }))
                .build();
    }
}
~~~

This example requires adding per-API audience validation and claim mappings matching the actual token profile. Checking only issuer and signature is insufficient if a token was issued for another API. Spring Security can enforce audience, expiry, and claim policies via custom `OAuth2TokenValidator` or decoder configuration.

Never disable CSRF indiscriminately across all applications; stateless APIs using bearer tokens in the `Authorization` header have a different threat model than browser session/cookie authentication. Configuration must match credential transport and endpoint architecture.

### 18.3 Service-layer authorization

Do not guard only URLs. The service layer must enforce tenant/resource/action checks:

~~~java
public PaymentIntent createIntent(
        ApiPrincipal principal,
        Order order
) {
    if (!principal.hasAuthority("payments.intent.create")) {
        throw new AccessDeniedException("Insufficient permission");
    }

    if (!principal.allowedTenants().contains(order.tenantId())) {
        throw new AccessDeniedException("Tenant access denied");
    }

    return paymentRepository.createIntent(order);
}
~~~

Conceptual example only. The principal must come from a verified token or integrity-protected identity context; never accept tenant/authority lists from request bodies.

## 19. Common design flaws and threats

| Risk | How it happens | Mitigation |
| --- | --- | --- |
| **Shared client secret** | Multiple services share a single credential. | Separate client identities per workload/environment. |
| **Secret in source/image** | Credential exposed in Git, artifacts, or container layers. | Secret managers, key protection, and rotation. |
| **Overbroad audience** | Token accepted across unrelated APIs. | Dedicated audience per resource server. |
| **Overprivileged scope** | Client granted broader authority than needed. | Least privilege and scope/action policies. |
| **ID token accepted as access token** | API accepts wrong token purpose. | Check token type/profile and audience. |
| **JWT decode without validation** | API merely base64-decodes payload. | Verify signature, issuer, audience, timestamps, and claims. |
| **Algorithm confusion** | API trusts algorithm chosen by token header. | Allowlist algorithms and key types per issuer. |
| **JWKS key confusion** | API fetches keys from token-specified URLs. | Use only configured JWKS URIs from trusted issuers. |
| **Token forwarding** | Bearer token forwarded to out-of-audience APIs. | Token exchange or audience-specific tokens. |
| **Confused deputy** | High-privilege service tricked into acting for under-privileged caller. | Preserve actor/subject context, authorization, and resource binding. |
| **API key leakage** | Key placed in URLs, browsers, logs, or repositories. | Never put keys in URLs; scope, hash, rotate, and revoke. |
| **Replay/bearer theft** | Token copied and reused. | TTL, TLS, mTLS/DPoP binding, and revocation. |
| **Gateway trust bypass** | Backend reached directly or trusts spoofed headers. | Network policy, mTLS hops, header sanitization, backend checks. |
| **Tenant confusion** | Valid token used against another tenant. | API-level tenant/resource authorization. |
| **Stale token cache** | Client reuses expired or revoked tokens. | Context-keyed caching, expiry bounds, invalidation policy. |
| **Client credential rotation gap** | Old replicas continue using retired secret/key. | Bounded overlap, observable rollout, confirmed revocation. |
| **Token endpoint abuse** | Client credential abused to mint tokens continuously. | Rate limits, anomaly detection, client disablement. |
| **No incident revocation** | Secret leaks while APIs still honor old tokens/identities. | Emergency deny, revoke tokens/grants, and investigate. |

## 20. Monitoring and operations

### Useful telemetry

- Client/workload identity and issuer.
- Token audience, scope, or granted permissions (never log the token).
- Token issuance success/failure and grant type.
- API request principal, resource, action, tenant, and authorization outcome.
- Pseudonymized credential/key version or certificate fingerprint if needed.
- Token age, expiry, cache hit/miss, and introspection outcome.
- Unknown clients, invalid signatures, wrong issuers/audiences, and scope denials.
- Rotation/revocation events and propagation lag.

Never log complete access tokens, refresh tokens, client secrets, private keys, or assertions. For correlation, use request IDs and policy-protected token identifiers.

### Recommended alerts

- A client requesting tokens at an anomalous rate.
- Client credentials used from an unfamiliar workload/environment.
- Tokens carrying unexpected audiences or scopes relative to baseline.
- Rising wrong-audience/invalid-signature rates.
- Services calling endpoints outside their allowlist.
- Client secrets/keys nearing expiry or overdue for rotation.
- Tokens used after client disablement.
- Multiple tenants accessed by the same workload outside policy.

### Runbook for compromised service identity

- Identify workload, client ID, credential version, token family, and accessed APIs.
- Disable/revoke the credential and related tokens/grants.
- Apply temporary deny rules at resource servers for rapid containment if needed.
- Issue new credentials through a trusted provisioning flow.
- Inspect token caches and running replicas.
- Investigate data read/written and delegation chains.
- Verify whether granted roles, audiences, and scopes exceeded operational need.
- Restore traffic in a controlled manner and monitor post-incident behavior.

## 21. Real-world example: Learning Platform

Learning Platform includes Learning API, Enrollment Service, Payment API, and Reporting Service. Services run on a cluster using an internal Authorization Server.

### Order/Enrollment calling an API via client credentials

1. Enrollment Service runs with a platform-verified workload identity.
2. The service authenticates to the Authorization Server using `private_key_jwt` or managed client credentials.
3. The Authorization Server checks client registration, workload status, scopes, and policy.
4. The server issues a short-lived access token with audience Enrollment API.
5. Enrollment Service calls the API with the bearer token; mTLS may additionally authenticate the workload at the connection layer.
6. Enrollment API verifies signature/issuer/audience/time/token profile.
7. The API maps the principal and checks scopes and tenant/resource permissions.
8. The request is allowed or denied per policy; audit logs record principal and action.

### Learning API calling Enrollment on behalf of a learner

1. The learner holds an access token intended for Learning API.
2. Learning API does not forward that token directly to every downstream service.
3. Learning API sends a token exchange request to the Authorization Server under delegation policy.
4. The Authorization Server verifies subject, actor, audience, and scopes.
5. The server issues a new token targeting Enrollment API with narrow permissions.
6. Enrollment API validates the token, actor/subject, and tenant.
7. The API verifies the learner is eligible to enroll in that specific course.

### Compromised credential

If Reporting Service's client secret leaks:

- The security team disables the client credential and revokes related grants/tokens where possible.
- Reporting API denies the affected principal or tokens during containment.
- A new credential is provisioned once the workload is verified clean.
- The team audits exported reports and accessed tenants.
- Reporting Service's scopes are narrowed if overly broad privileges are found.

## 22. Testing service-to-service authentication

| Scenario | How to test | Expected result |
| --- | --- | --- |
| Valid client credentials | Request token with registered client and allowed scope. | AS issues token per policy. |
| Wrong client secret | Supply invalid credential in test environment. | Token endpoint rejects without issuing token. |
| Disabled client | Request token using disabled client. | AS rejects. |
| Invalid `private_key_jwt` signature | Send assertion mismatching public key. | AS rejects. |
| Assertion replay | Resend previously used assertion/`jti`. | AS rejects or detects replay per policy. |
| Assertion wrong audience | Use audience other than token endpoint. | AS rejects. |
| Wrong workload identity | Use subject/service account outside allowlist. | Federation/broker refuses token. |
| Wrong-issuer JWT | Present token from untrusted issuer. | Resource server rejects. |
| Wrong-audience JWT | Present token issued for another API. | Resource server rejects. |
| Expired JWT | Present token past `exp`. | Resource server rejects. |
| Not-yet-valid JWT | Present token with future `nbf` beyond clock skew. | Resource server rejects. |
| Wrong-algorithm/key JWT | Present token with disallowed algorithm or key. | Resource server rejects. |
| ID token sent to API | Send ID token instead of access token. | Resource server rejects per token profile/audience. |
| Missing scope | Valid token lacking permission. | Authentication succeeds; authorization denies action. |
| Tenant mismatch | Valid principal token targeting another tenant's resource. | API denies resource access. |
| Inactive opaque token | Introspect revoked/expired token. | API rejects. |
| Introspection outage | Make AS unresponsive. | Cache/fail policy matches risk level. |
| JWKS rotation | Rotate signing key and issue tokens with new key. | API refreshes keys; valid tokens pass, old key retired cleanly. |
| Unknown `kid` flood | Send tokens with many nonexistent `kid` values. | JWKS refresh is rate-limited without request storm. |
| Token forwarding | Send Order API audience token to Payment API. | Payment API rejects. |
| Token exchange scope escalation | Request higher scope than subject/actor holds. | AS rejects or narrows scope per policy. |
| API key rotation | Send old key after revocation. | API rejects; new key works. |
| Bearer token replay | Reuse stolen token in lab. | Follows TTL/binding/revocation design; sender constraints enforced if enabled. |
| Gateway header spoofing | Send forged service identity headers. | Gateway strips/overwrites; backend rejects direct callers. |
| Cross-service authorization | Service with valid token calls disallowed action. | API denies. |
| Client credential leak drill | Revoke credential and issue new one. | Old issuance blocked within SLA; new workload operates. |
| Token cache separation | Two clients/audiences request tokens concurrently. | Tokens never mixed across clients, tenants, or audiences. |
| Logging review | Inspect application, proxy, and audit logs. | No raw tokens, secrets, private keys, or assertions. |

## 23. Design checklist

- [ ] Service principals and workload identities defined for each caller.
- [ ] Client authentication, access-token validation, and authorization clearly separated.
- [ ] Client Credentials used only for services acting on their own behalf.
- [ ] Delegation/on-behalf-of preserves explicit subject, actor, audience, and scopes.
- [ ] Client secrets/private keys/certificates stored in secret managers or platform identity providers.
- [ ] No shared secrets embedded in source code, images, browsers, URLs, or logs.
- [ ] Separate client registrations per workload, tenant, and environment as needed.
- [ ] Access tokens carry exact API audience and minimal scopes.
- [ ] APIs reject ID tokens sent as access tokens.
- [ ] JWTs verified for signature, issuer, audience, timestamps, type/profile, and required claims.
- [ ] JWKS key rotation and unknown `kid` refreshes are bounded.
- [ ] Opaque token introspection defines clear cache and failure policies.
- [ ] Authorization enforces service, action, resource, and tenant checks.
- [ ] Tokens are not forwarded to out-of-audience APIs; use token exchange when required.
- [ ] Appropriate replay protection/sender constraints applied to sensitive tokens and requests.
- [ ] Any remaining API keys have scope, expiry, hashing, owner, rotation, and revocation.
- [ ] Token caches partitioned by client, audience, scope, tenant, and binding context.
- [ ] Credential rotation/revocation and incident response procedures established.
- [ ] Gateway/mesh identity propagation preserves integrity with no bypass paths.
- [ ] Telemetry avoids logging tokens/secrets and alerts on anomalous client behavior.
- [ ] Tests cover wrong issuer/audience, expired tokens, scope, tenant, replay, delegation, and key rotation.

## 24. Self-check

**Question 1.** When is the Client Credentials Grant appropriate?

**Answer:** When a confidential client/service accesses APIs using its own authority without representing an interactive user. If user delegation is required, use an appropriate delegation flow/context.

**Question 2.** Does client authentication at the token endpoint mean the API has authorized the request?

**Answer:** No. Client authentication proves the client to the Authorization Server. The resource server still validates the access token and checks resource/action permissions.

**Question 3.** Why does an access token need an audience?

**Answer:** Audience restricts which API/resource server is intended to accept the token. A token minted for one API should not be accepted at another.

**Question 4.** Should an API accept an ID token to call endpoints?

**Answer:** No. ID tokens are intended for clients in OIDC authentication flows; access tokens are for resource servers per token profile.

**Question 5.** Is decoding a JWT payload enough to validate a token?

**Answer:** No. You must verify the signature with trusted keys, issuer, audience, lifetimes, token type, and claims per profile.

**Question 6.** Do mTLS and OAuth access tokens solve the exact same problem?

**Answer:** Not entirely. mTLS authenticates peers at the connection layer; access tokens carry permissions and context for APIs. Both can be combined.

**Question 7.** When is token exchange needed?

**Answer:** When a service needs a new token for a downstream audience or must convey subject/actor delegation per policy instead of forwarding an unsuitable bearer token.

**Question 8.** Why should you avoid using one client secret for all services?

**Answer:** Shared secrets eliminate principal accountability and expand blast radius. Each workload needs its own credential to constrain permissions, rotation, and investigation.

**Question 9.** Are scopes enough to protect multi-tenant data?

**Answer:** No. Scopes express API/action-level permissions; the resource server must still check tenant, ownership, and resource state.

**Question 10.** When a client credential leaks, is rotating the secret alone enough?

**Answer:** Not necessarily. You must revoke related tokens/grants, block the principal, check token caches and executed activity, provision a new credential, and review granted permissions.

## Key takeaways

**Service-to-service authentication** must prove which workload/client is calling the API, which resource the token was issued for, and which actions the caller is allowed to execute. OAuth 2.0 Client Credentials suits services acting on their own behalf; `private_key_jwt`, mTLS, and workload identity federation are options for client authentication. Target APIs must validate access tokens against issuer, audience, lifetime, and profile, and then authorize by scope, resource, and tenant.

When a service calls on behalf of a user, keep subject/actor explicit and use policy-governed delegation or token exchange; never forward bearer tokens to every downstream API. Manage per-workload credentials, short-lived tokens, narrow audiences, rotation/revocation, context-aware caching, sender constraints, and safe telemetry. **A valid service identity is only the starting point; every API must still authorize each specific request before executing business logic.**
