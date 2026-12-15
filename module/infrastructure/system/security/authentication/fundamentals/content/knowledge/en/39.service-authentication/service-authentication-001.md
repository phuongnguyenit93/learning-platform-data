# Service-to-service authentication

## 1. What is service-to-service authentication?

**Service-to-service authentication** is the process by which a workload proves its identity to another workload before being allowed to call an API or exchange data. A workload can be a backend service, microservice, background job, worker, containerized application, function, or automated host. There is no human user directly entering a password on every request; the system uses machine identities and credentials issued and managed for the workload.

For example, `order-service` needs to call `payment-service` to create a transaction. `payment-service` must verify that the request actually comes from the `order-service` workload that has been issued an identity by the organization. Then, policy checks whether `order-service` has permission to call the `payments:create` operation in that tenant and environment. A request with a valid signature or token only proves the identity/credential according to the corresponding mechanism; it does not automatically grant all permissions to the caller.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, service-to-service authentication extends the principles of credentials, certificates, tokens, trust boundaries, replay protection, and authorization to the machine-to-machine environment. The goal is to ensure each workload has its own identity, uses credentials with a controllable lifecycle, and receives only the minimum permissions required.

### Learning objectives

After this lesson, learners can:

- Distinguish workload identity, authentication, and authorization.
- Choose between mTLS, OAuth 2.0 Client Credentials, private-key JWT, and workload identity federation.
- Design issuance, storage, rotation, and revocation of service credentials.
- Validate certificates, token issuer, audience, expiry, signature, and scope.
- Protect tokens from replay, theft, confused deputy, and identity header spoofing.
- Design trust boundaries between workloads, gateways, service meshes, IdPs, and resource servers.
- Build testing and auditing for service-to-service call flows.

## 2. Why do services need their own identities?

In a distributed system, each service may run on multiple instances across different nodes or cloud accounts. An internal request can still originate from:

- A legitimate workload performing its intended function.
- A compromised workload or one running unauthorized code.
- A container/job impersonating another service name.
- An attacker who has obtained a token, private key, or API key.
- A misconfigured proxy/gateway forwarding requests from an untrusted boundary.

A request should not be treated as trusted solely because it comes from a private network, Kubernetes cluster, VPC, or internal IP address. Network locations can change, be overly broadened by mistake, or be compromised by an attacker. Each service must verify the caller's identity using a cryptographic mechanism and check permissions per API/action.

### Human identity vs. workload identity

| Identity type | Subject | Common credentials |
|---|---|---|
| Human identity | Users, administrators | Password, passkey, MFA, certificate |
| Workload identity | Service, job, process, device, or application | X.509 certificate, OAuth client assertion, workload token, private key |

Do not use personal user accounts or employee passwords as fixed credentials for services. When an employee leaves the organization, the workload credential may lose its owner or be revoked by mistake. Workloads need their own principal, owner, environment, and lifecycle.

### Authentication does not replace authorization

A service call flow must answer two questions:

1. **Authentication:** which workload is the caller, verified by which credential/issuer?
2. **Authorization:** is that workload allowed to call the specific resource/action with the current scope, tenant, and conditions?

For example, `reporting-service` may authenticate successfully but only be allowed to read aggregated reporting data. It must not be allowed to call refund endpoints or read payment card data. The resource server must check permissions on every request, even when the mTLS handshake or token validation has already succeeded.

## 3. Workload identity and trust boundaries

A workload identity should have a stable and unique identifier within a trust domain. For example:

- `spiffe://corp.example/ns/payments/sa/order-service`
- `urn:service:prod:payments:order-service`
- An OAuth client ID bound to a service registration.
- A URI SAN in an X.509 certificate issued by an internal CA.

The identity name must be issued and managed by a trusted control plane. Do not let callers send a self-declared `X-Service-Name: order-service` header and have the resource server treat it as authentication proof.

### Components in the trust model

- **Workload/caller:** the process that needs to call an API and holds or obtains a credential.
- **Identity provider (IdP) / workload identity provider:** verifies the workload and issues an assertion/token/certificate.
- **Credential issuer/CA:** signs certificates or tokens according to policy.
- **Secret/key manager:** stores or provides private keys, secrets, and rotation mechanisms.
- **Gateway/service mesh:** may perform TLS termination, mTLS, or forward verified identities.
- **Resource server/callee:** verifies the caller and makes authorization decisions.
- **Audit/telemetry:** records identity, resource, action, outcome, and correlation ID.

```mermaid
flowchart LR
    W["Caller workload"] -->|mTLS / token / assertion| G["Gateway or service mesh"]
    G -->|Authenticated request| R["Resource service"]
    W -->|Request identity| I["Workload IdP / CA"]
    I -->|Certificate / access token| W
    K["Key and secret manager"] --> W
    R --> P["Authorization policy"]
    R --> L["Audit and telemetry"]
    I --> L
    P --> L
```

Every arrow is a boundary that requires verification. A gateway may only forward the caller's identity if it has authenticated the caller, and the resource server must only trust metadata from the gateway over a protected channel. If requests can reach the resource server directly, the resource server must verify credentials itself or block bypass paths.

### Do not trust identity headers from clients

Headers such as `X-Forwarded-Client-Cert`, `X-Authenticated-Service`, `X-User-Identity`, or `X-Principal` can be spoofed if sent directly by a client. If a gateway uses headers to propagate identity:

- The gateway must strip inbound headers of the same name sent by the client before adding the verified value.
- The backend must only accept traffic from the gateway over a defined network policy/mTLS.
- Headers must be protected on the gateway-to-backend hop.
- The backend must verify the gateway's identity and only accept headers from trusted proxies.
- Direct routes bypassing the gateway must not be permitted if policy depends on that metadata.

## 4. Service-to-service authentication models

No single mechanism fits every system. Choose based on deployment environment, identity issuance capabilities, trust boundaries, revocation requirements, sensitivity, and operational cost.

| Model | How it proves identity | Strengths | Management considerations |
|---|---|---|---|
| API key / shared secret | Caller sends an issued secret | Simple, compatible with legacy systems | Static secret, easy to copy, scope/rotation/revocation |
| Mutual TLS (mTLS) | Both sides verify certificates in the TLS handshake | Mutual authentication, channel protection, can bind tokens to certificates | CA, private key, certificate rotation, and TLS termination |
| OAuth 2.0 Client Credentials | Client authenticates with the authorization server to get an access token | Scope/audience, TTL, centralized token issuance and revocation | Protecting client credentials and validation at the resource server |
| Private-key JWT client authentication | Client signs a JWT assertion with a private key | Avoids sharing a client secret with the token endpoint | Key lifecycle, assertion audience/expiry/jti, and replay protection |
| Workload identity federation | Exchanges an identity assertion from a trusted environment for a token/certificate | Reduces long-lived secrets in workloads | Trust policy, issuer/audience/subject binding |
| SPIFFE/SPIRE identity | Workload receives an SVID from a workload identity control plane | Standardized workload identity, short-lived credentials | Trust domain, attestation, and operating the control plane |

### Choosing a model by environment

- In a service mesh with a well-managed CA and control plane, mTLS with short-lived certificates is a common choice.
- When centralized scopes, audiences, and policies are needed across many APIs, OAuth 2.0 Client Credentials may fit well.
- When workloads run on cloud/container platforms with identity federation, prefer obtaining short-lived credentials via federation instead of embedding long-lived secrets.
- For legacy systems that only support API keys, restrict scope, owner, TTL, rate, and rotation processes; plan a migration to a mechanism with clearer identity.
- mTLS and OAuth access tokens can be combined: mTLS protects the channel and identifies the client, while the token expresses API scopes and permissions.

## 5. Mutual TLS (mTLS)

Standard TLS authenticates the server to the client. With **mutual TLS**, both client and server present certificates during the handshake and verify the other party's certificate against a trust store/policy. This lets the server verify the calling workload by certificate and the client verify the target server.

### Basic flow

1. The caller connects to the endpoint using TLS.
2. The server presents its certificate; the caller verifies the chain, hostname/SAN, validity, and trust.
3. The server requests a client certificate.
4. The caller presents its certificate and proves possession of the corresponding private key via a signature in the handshake.
5. The server verifies the certificate chain, validity period, EKU, trust anchor, and identity according to policy.
6. The server maps the identity in the certificate to a service principal and checks authorization.
7. The request is processed over the authenticated TLS channel.

```mermaid
sequenceDiagram
    participant C as Caller workload
    participant S as Resource service
    participant CA as Internal CA
    C->>CA: Request certificate for workload identity
    CA-->>C: Certificate and chain
    C->>S: TLS ClientHello
    S-->>C: Server certificate + CertificateRequest
    C->>S: Client certificate + proof of private key
    S->>S: Verify chain, validity, EKU, identity
    S->>S: Authorize service principal and API action
    S-->>C: Response
```

### Certificate verification

The resource server or TLS terminator needs to check:

- The certificate chain leads to a configured trust anchor.
- Validity period (`notBefore`/`notAfter`).
- Extended Key Usage includes the appropriate client authentication purpose.
- Key usage and algorithm/key are allowed by policy.
- Subject Alternative Name (SAN) contains the expected service identity.
- The certificate has not been revoked according to CRL/OCSP policy or an internal status mechanism.
- Issuer and trust domain match the environment; do not accept dev certificates in production.

Do not rely solely on matching the Common Name (CN) or trusting any certificate signed by a broad CA. Identify workloads via SAN according to the chosen profile—for example, a URI SAN for a SPIFFE ID—and map precisely to the authorized principal.

### Private key and certificate lifecycle

Private keys should be generated and kept in an appropriate secret manager, HSM, TPM, or workload keystore. When possible, generate keys inside the workload environment so the private key never has to traverse a pipeline. Certificates should have a short lifetime sufficient to reduce the exposure window, while maintaining automated renewal and expiration monitoring.

When rotating:

1. Issue a new certificate for the same workload identity according to policy.
2. Allow a bounded overlap window so instances can transition to the new certificate.
3. Verify handshakes and authorization work with the new certificate.
4. Stop issuing or revoke the old certificate.
5. Verify all instances have switched and no longer use the old certificate.

If a private key is compromised, revoke the certificate and investigate all connections that used it. Replacing the certificate without handling already-issued sessions/tokens may allow an attacker to keep access.

### TLS termination

If a load balancer/service mesh terminates mTLS, the backend does not directly see the client certificate at the TLS layer. The gateway must verify the certificate and forward the identity over a protected internal channel. The backend must authenticate the gateway, trust only gateway-generated headers, and block direct requests from untrusted sources.

## 6. OAuth 2.0 Client Credentials

The OAuth 2.0 Client Credentials Grant (RFC 6749, Section 4.4) is designed for confidential clients accessing resources on behalf of the client itself. No user resource owner participates in this grant. The access token represents the client/workload and the permissions granted to the client according to authorization server policy.

### Basic flow

1. The calling service is registered with the authorization server.
2. The caller authenticates as a client using the configured method.
3. The caller sends `grant_type=client_credentials` along with the required scope/resource.
4. The authorization server verifies the client, policy, tenant, and granted permissions.
5. The server issues an access token with an appropriate lifetime and audience.
6. The caller sends the token to the resource server over TLS.
7. The resource server validates the token and checks permissions for the API/action.

```mermaid
sequenceDiagram
    participant C as Client service
    participant AS as Authorization server
    participant RS as Resource server
    C->>AS: Token request: client_credentials
    C->>AS: Client authentication
    AS->>AS: Verify client and allowed scopes
    AS-->>C: Access token
    C->>RS: API request + Bearer token over TLS
    RS->>RS: Verify issuer, signature, audience, expiry
    RS->>RS: Check scope and resource policy
    RS-->>C: API response
```

Example form request:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.internal
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=client_credentials&scope=payments.create
```

This is an illustrative request. Do not record client secrets or assertions in logs, traces, or deployment documentation. Client secrets should be sent using the configured client authentication method; do not invent custom mechanisms to pass secrets in the body when the server supports a more appropriate standard method.

### Client authentication methods

- **Client secret:** a shared secret issued to a confidential client. Easy to implement, but must be stored and rotated securely; avoid sharing secrets across environments or multiple services.
- **`private_key_jwt` (RFC 7523):** the client signs a JWT assertion with its private key. The authorization server verifies the signature using the registered public key. The assertion must have the proper client issuer/subject, the token endpoint as audience, a short lifetime, and a `jti` to support replay protection.
- **Mutual-TLS client authentication (RFC 8705):** the client proves its identity with a certificate in the TLS handshake. Can be combined with certificate-bound access tokens so the token can only be used when the client possesses the corresponding private key.

Sending a client secret via HTTP Basic does not make it secure if the transport does not use TLS. Always use TLS and protect logs/proxies/telemetry at the token endpoint.

### Access tokens must be scoped to the right resource

Tokens should express specific permissions and targets:

- `iss`: trusted issuer.
- `aud`: target resource server/API.
- `exp`, `nbf`, `iat`: validity window and timestamps.
- `scope` or equivalent permission claims: granted actions.
- `client_id`/subject per profile: represented workload/client.
- `jti` or `sid` if the architecture requires token/session identifiers.

Do not issue a token with a broad audience for all APIs when resource-specific tokens can be issued. Scopes must follow the least privilege principle and must not be interpreted more broadly by the resource server than policy allows.

### Refresh tokens in Client Credentials

Client Credentials typically use short-lived access tokens and obtain new tokens by having the client re-authenticate. Do not assume an authorization server will issue a refresh token for this grant. If a system uses a custom refresh-token extension, rotation, binding, revocation, and lifecycle must be clearly defined.

## 7. Client authentication with private_key_jwt

`private_key_jwt` allows a client to send a JWT assertion signed with a private key registered with the authorization server. It is a client authentication method at the token endpoint; it does not replace an access token and does not directly grant API permissions.

An assertion typically includes these claims:

| Claim | Purpose |
|---|---|
| `iss` | Client identifier |
| `sub` | Client identifier per profile |
| `aud` | Token endpoint or audience required by the authorization server |
| `exp` | Short expiration timestamp |
| `iat` | Issued-at timestamp |
| `jti` | Unique ID to detect replayed assertions |

The authorization server needs to:

- Verify the signature using the public key registered for that specific client.
- Accept only allowlisted algorithms; do not trust an arbitrary `alg` chosen by an attacker.
- Validate `iss`, `sub`, `aud`, `exp`, and `iat`.
- Enforce one-time `jti` usage or an equivalent replay-prevention mechanism within the validity window.
- Bind the key to the client registration and support key rotation/revocation.
- Never log raw assertions in full.

If an assertion is replayed within its validity window and the server does not track `jti`, an attacker can attempt to authenticate as the client using a stolen assertion. A short TTL narrows the window but does not replace replay detection.

## 8. Workload identity federation

Workload identity federation allows a workload to use an identity verified by a trusted platform to exchange for credentials on a target system, instead of embedding a long-lived client secret in an image or source code.

For example, a job running in CI/CD can receive a short-lived OIDC token from the pipeline platform. The cloud identity provider verifies the token's issuer, audience, subject, and conditions; if the trust policy matches, the provider issues an access token or short-lived credential for the workload.

### Identity exchange flow

1. The workload obtains an identity assertion from its execution environment.
2. The workload sends the assertion to a token exchange/STS endpoint over TLS.
3. The provider verifies the signature, issuer, audience, subject, expiry, and trust policy.
4. The provider maps the assertion to an allowed service principal.
5. The provider issues a short-lived credential with restricted scope/resource.
6. The workload uses that credential to call the resource server.
7. When the credential expires, the workload requests a new one while still satisfying the trust policy.

### Trust policy conditions

- The issuer must be a registered and trusted identity source.
- The audience must match the token exchange purpose.
- The subject/repository/namespace/service account must match precisely.
- Allow only the necessary branch, environment, cluster, or workload.
- The source token must be unexpired and its signature valid.
- Never allow an untrusted CI job to obtain the identity of a production workload.

Do not check only a generic issuer and accept every subject issued by that issuer. Overly broad trust policies can allow workloads in another repository/namespace to impersonate a production service.

### Federation reduces long-lived secrets, but does not eliminate risk

If an attacker compromises the workload runtime, they can obtain short-lived assertions/tokens while the workload is running. Therefore, sandboxing, least privilege, audience restrictions, short TTLs, auditing, and the ability to revoke/disable trust bindings are still required.

## 9. SPIFFE and workload identity

SPIFFE defines how to represent workload identities and SVIDs (SPIFFE Verifiable Identity Documents). Two common forms are:

- **X.509-SVID:** an X.509 certificate with a SPIFFE ID in the URI SAN, commonly used with mTLS.
- **JWT-SVID:** a JWT carrying a SPIFFE ID, used where token identity is needed; must restrict audience and lifetime.

SPIRE is an implementation/control plane that can verify workload attestation and issue SVIDs based on registration entries. A workload proves its environment/identity attributes to the SPIRE agent; the agent retrieves SVIDs from the server according to trust policy.

### SPIFFE ID and trust domain

Example:

```text
spiffe://corp.example/ns/finance/sa/invoice-worker
```

This URI describes the trust domain and identity path. The resource server must match the SPIFFE ID against registered policy, rather than merely checking that the certificate was signed by any CA. Do not share the same trust domain between production and development environments if policy requires separation.

### X.509-SVID vs. JWT-SVID

| Criterion | X.509-SVID | JWT-SVID |
|---|---|---|
| Proof | Private key in TLS handshake or signature | JWT signature |
| Binding | TLS/mTLS channel | Audience in token |
| Common use | Service-to-service mTLS | Cases requiring token-based identity assertions |
| Primary risks | Compromised private key/certificate, misconfigured trust bundle | Token replay or overly broad audience |

A bearer JWT-SVID can be replayed if stolen; use narrow audiences, short TTLs, and transport protection. Do not treat a SPIFFE ID in a payload as a valid identity without verifying the signature and trust domain.

## 10. Combining mTLS and OAuth access tokens

These two mechanisms can complement each other:

- mTLS verifies the client certificate at the connection layer and encrypts the channel.
- An OAuth access token carries the scope/audience and permissions granted by the authorization server.
- A certificate-bound access token binds the token to the client certificate, reducing the chance that the token can be used from another machine lacking the corresponding private key.

In this model, the resource server checks both the TLS client identity and the token binding. Validating only the bearer token while ignoring the binding forfeits the anti-replay benefit of the certificate-bound model.

If TLS terminates at a proxy, ensure the forwarded certificate identity is authenticated and cannot be spoofed by clients via headers. If the backend cannot verify the binding, place controls at the trusted proxy and restrict direct access paths.

## 11. Token validation at the resource server

The resource server decides whether to accept a token for the current request. For a JWT access token, at a minimum it must:

1. Select the issuer/trust configuration from trusted configuration—never fetch keys using an arbitrary issuer from the token.
2. Verify the signature using a key belonging to the issuer and an allowlisted algorithm.
3. Verify `iss` matches exactly.
4. Verify `aud` includes the current resource server.
5. Check `exp`, `nbf`, and timestamps against a bounded clock skew policy.
6. Verify the token type/profile if enforced by the system.
7. Verify client/workload identity and scope/permissions.
8. Check revocation/session/version state if required by policy.
9. Enforce authorization per resource, tenant, and action.

Never accept a token just because it Base64URL-decodes. JWT payloads are not encrypted by default; do not place secrets or sensitive data in claims.

### JWKS and key rotation

If the issuer provides a JWKS:

- Fetch JWKS only from a configured, trusted endpoint.
- Cache keys appropriately and refresh on an unknown `kid` with rate/bounds limits.
- Do not let an attacker craft an arbitrary `kid` that causes the server to fetch a token-specified URL.
- Support overlap between old and new keys during rotation windows.
- When a key is compromised, have a procedure to remove the key from the trust set and handle tokens signed with that key.

### Opaque tokens and introspection

With opaque tokens, the resource server queries the authorization server via an authenticated introspection endpoint. It must check `active`, audience, scope, and returned metadata. Caching introspection results reduces latency but widens the acceptance window for revoked tokens; set TTLs according to risk and SLA.

## 12. Authorization between services

Workload identity should not map directly to broad permissions. Policies should restrict:

- Caller service identity.
- Target service/resource.
- Action or HTTP method/route.
- Scope/permission.
- Tenant or data partition.
- Environment (dev, staging, production).
- Additional conditions such as mTLS identity, token audience, or approval.

Example policy:

| Caller | Target/action | Permission |
|---|---|---|
| `order-service` | `payment-service:payments:create` | Allow |
| `order-service` | `payment-service:payments:refund` | Deny unless separately granted |
| `reporting-service` | `customer-service:reports:read` | Read aggregated data only |
| `ci-deploy-prod` | `deployment-api:release:write` | Only during production deployment window |
| `analytics-job` | `identity-api:users:read` | Deny without appropriate scope |

Avoid wildcards like `service:*` or `admin` for all workloads just because they share the same cluster. Separate roles by responsibility, environment, and data sensitivity.

### Confused deputy

A confused deputy occurs when a service with broad permissions is tricked by a less-privileged caller into performing an action on the caller's behalf. For example, `document-service` has permission to read all tenants; a calling service passes an arbitrary `tenantId` and `document-service` trusts that value. Services must bind tenant/subject to the verified identity and authorization context, rather than using caller-controlled input as the source of authority.

## 13. Protecting workload credentials and secrets

### Do not embed secrets in code or images

Avoid:

- Hard-coding API keys/client secrets in source code.
- Baking secrets into Docker image layers or public build artifacts.
- Committing `.env`, kubeconfig, private keys, or certificate passwords to repositories.
- Passing secrets via command line, URLs, or logs.
- Sharing a single secret across multiple services or environments.

Prefer secret managers, workload identities, HSM/TPM, or runtime credential issuance mechanisms. Restrict secret read permissions by workload identity; audit access and rotate secrets when ownership changes or compromise occurs.

### Secret delivery

A secret manager must authenticate a workload before issuing a secret. If the bootstrap identity is also a static secret, there must be a plan to protect, rotate, and recover that bootstrap credential itself. Avoid creating a root secret with permission to read every secret.

### Least privilege and blast radius

- Each workload has its own identity.
- Separate production from staging/development.
- Separate keys by service and purpose.
- Grant minimum scopes/resources.
- Restrict network egress and destinations.
- Prevent services from reading unrelated secrets.
- Revoke credentials when a workload is deleted, changes owner, or is no longer used.

## 14. Rotation, expiry, and revocation

Service credentials need an automated lifecycle:

1. Provision an identity and credential for a verified workload.
2. Store private keys/secrets in an appropriately protected location.
3. Track expiry, last-used, owner, and consumers.
4. Rotate before expiration with a bounded overlap window.
5. Verify the new credential is in use by all instances.
6. Revoke the old credential and invalidate related caches/tokens.
7. Reconcile to find instances still using the old credential.
8. When a workload is offboarded, revoke the identity binding and issued credentials, sessions, and tokens.

### Short-lived credentials

Short-lived credentials reduce the time an attacker can use them after theft. However, short lifetimes are only effective when:

- Workloads can automatically and securely obtain new credentials.
- Both issuers and verifiers enforce expiry.
- Clock synchronization is sufficiently accurate.
- New credentials are not issued to disabled workloads.
- Old tokens are not cached beyond their permitted TTL.

### Rotation is not revocation

Issuing a new key does not invalidate the old key. During the overlap window, both keys may remain active. Monitor migration and revoke the old key at a clear cutover point. Upon compromise, prioritize containment and emergency revocation over long overlap windows.

## 15. Attack patterns and defenses

| Attack | Goal | Defense |
|---|---|---|
| Credential theft | Obtain API keys, secrets, or private keys | Secret manager, short TTL, HSM/TPM, audit, rotate/revoke |
| Service impersonation | Impersonate another workload | mTLS, workload identity, issuer/subject/SAN verification |
| Bearer token replay | Reuse a stolen access token | TLS, narrow audience, short TTL, sender-constrained tokens |
| Assertion replay | Replay `private_key_jwt` | One-time `jti`, `aud`, short `exp`, replay cache |
| Confused deputy | Trick a privileged service into acting on caller's behalf | Authorization by caller/resource/action/tenant |
| SSRF to metadata service | Steal workload/cloud credentials from metadata endpoint | Egress controls, metadata protection, identity binding, never let user URLs control arbitrary fetches |
| Header spoofing | Forge identity via proxy headers | Strip inbound headers, trusted proxy, hop-to-hop mTLS |
| Token audience confusion | Use a token against a different API | Exact `aud` validation and resource-specific tokens |
| Algorithm/key confusion | Trick verifier into picking the wrong key/algorithm | Algorithm allowlist, issuer-bound JWKS, key type validation |
| Long-lived secret persistence | Maintain access after an incident | Credential inventory, rotation, revocation, offboarding |
| Service mesh bypass | Call backend directly bypassing mTLS/gateway | Network policy, independent backend authn/authz |
| Over-privileged workload | Abuse an overly broad service identity | Least privilege, environment isolation, policy review |

### Replay and proof-of-possession

Bearer tokens can be used by anyone possessing the token within its validity window. TLS protects the token in transit, but does not prevent replay after the token is extracted from memory, logs, or a compromised endpoint. Risk can be reduced with:

- Short access token TTLs.
- Audience restricted strictly to the target resource server.
- mTLS-bound access tokens or DPoP when supported by profile/client.
- Refresh token rotation and reuse detection if refresh tokens are used.
- One-time `jti`/nonce for assertions or signed requests.
- Business-layer idempotency keys and replay protection for transaction-creating operations.

DPoP is an application-layer proof-of-possession mechanism; it does not replace TLS. mTLS-bound tokens bind the token to the client certificate according to the RFC 8705 profile.

## 16. Java example: verifying workload identity from URI SAN

The example below illustrates mapping a certificate's URI SAN to a service principal. It should run **only after the TLS stack has verified the chain, validity, key usage/EKU, and trust policy**. This function does not replace certificate path validation, CRL/OCSP, or authorization.

```java
import java.security.cert.CertificateParsingException;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

final class WorkloadCertificateIdentity {

    static String requireExpectedSpiffeId(
            X509Certificate clientCertificate,
            String expectedSpiffeId) {
        if (clientCertificate == null
                || expectedSpiffeId == null
                || expectedSpiffeId.isBlank()) {
            throw new SecurityException("client certificate or expected SPIFFE ID is missing");
        }

        try {
            Collection<List<?>> names =
                    clientCertificate.getSubjectAlternativeNames();
            if (names == null) {
                throw new SecurityException("certificate has no SAN");
            }

            for (List<?> entry : names) {
                if (entry.size() < 2 || !(entry.get(0) instanceof Integer type)) {
                    continue;
                }

                // GeneralName uniformResourceIdentifier has type 6.
                if (type == 6 && entry.get(1) instanceof String uri
                        && uri.equals(expectedSpiffeId)) {
                    return uri;
                }
            }
        } catch (CertificateParsingException ex) {
            throw new SecurityException("cannot parse certificate SAN", ex);
        }

        throw new SecurityException("expected workload identity was not found");
    }
}
```

Notes:

- `expectedSpiffeId` must be a full SPIFFE ID taken from a trusted policy. This exact string comparison example should be paired with URI validation/canonicalization when configuring identities; never accept only a trust domain prefix or a caller-supplied string.
- The certificate must have its chain verified by the TLS stack against a configured trust bundle. Do not call this function on a certificate sent by a client in an unauthenticated HTTP header.
- Also verify certificate validity, `clientAuth` EKU, key usage, algorithm, and revocation status per policy.
- After extracting the identity, proceed with authorization checks for resource/action/tenant.

## 17. Java example: authorization policy for a service principal

The following snippet illustrates separating verified identity from granted permissions. The identity must come from a trusted mTLS verifier or token verifier, not directly from the request body.

```java
import java.util.Set;

record ServicePrincipal(
    String serviceId,
    String environment,
    Set<String> scopes,
    String audience,
    Set<String> tenantIds
) {}

record ServiceRequest(
    String resource,
    String action,
    String tenantId
) {}

final class ServiceAuthorizationPolicy {

    boolean isAllowed(ServicePrincipal principal, ServiceRequest request) {
        if (principal == null || request == null
                || principal.serviceId() == null
                || principal.environment() == null
                || principal.scopes() == null
                || principal.audience() == null
                || principal.tenantIds() == null
                || request.resource() == null
                || request.action() == null
                || request.tenantId() == null) {
            return false;
        }

        if (!"production".equals(principal.environment())) {
            return false;
        }
        if (!"payment-api".equals(principal.audience())) {
            return false;
        }
        if (!principal.tenantIds().contains(request.tenantId())) {
            return false;
        }

        if ("order-service".equals(principal.serviceId())
                && "payments".equals(request.resource())
                && "create".equals(request.action())) {
            return principal.scopes().contains("payments:create");
        }

        return false;
    }
}
```

This example is intentionally deny-by-default and allows only one caller/resource/action combination. Production systems need to add tenant binding, policy stores, auditing, policy versioning, service identity provenance, and token/certificate verification before constructing `ServicePrincipal`.

## 18. Testing service-to-service authentication

| Test case | Expected result |
|---|---|
| Caller with valid certificate, matching SAN, and valid trust chain | TLS authenticates caller successfully |
| Expired or not-yet-valid certificate | Handshake rejected |
| Certificate signed by untrusted CA | Handshake rejected |
| SAN belongs to a different service | Identity mapping rejected |
| Valid certificate, but caller lacks scope | Authentication succeeds, authorization denied |
| Token with wrong issuer or audience | Resource server rejects |
| Expired or not-yet-valid JWT | Resource server rejects |
| JWT using non-allowlisted algorithm | Resource server rejects |
| `private_key_jwt` assertion with wrong `aud` | Token endpoint rejects |
| Already-used assertion `jti` | Token endpoint rejects replay |
| Workload federation subject outside trust policy | Token exchange rejected |
| Bearer token used against a different resource | Audience check rejects |
| mTLS-bound token used with a different certificate | Binding validation rejects |
| Caller sends spoofed `X-Authenticated-Service` header | Gateway strips/ignores; identity comes from verified credential |
| Backend called directly bypassing gateway | Network/authentication policy denies |
| Old API key used after rotation/revocation | Request rejected |
| Secret manager unreachable | Workload does not fall back to default credentials |
| Token/JWKS endpoint timeout | Fail-closed or fallback per policy; never skip signature checks |
| Credential rotated mid-verification | Do not issue tokens/permissions from revoked credentials |
| Staging workload calls production API | Environment/audience policy denies |
| Offboarded service still has running instances | Identity binding/credential revoked; new requests rejected |

### Operational testing

- Measure issuance, rotation, and revocation times for certificates/tokens.
- Verify all instances renew automatically before expiry.
- Run drills for CA/JWKS rotation and key compromise.
- Verify cache status and propagation across all resource servers.
- Confirm logs contain service identity, target, action, result, and correlation ID, but no secrets.
- Attempt cross-tenant, cross-environment access, and API calls with scopes broader than policy.

## 19. Implementation checklist

- [ ] Every workload has its own identity, owner, environment, and lifecycle.
- [ ] Do not rely on private networks or self-declared headers to authenticate services.
- [ ] Choose mTLS, OAuth Client Credentials, private_key_jwt, or federation based on the trust model.
- [ ] Prefer short-lived credentials with automated issuance/rotation.
- [ ] Private keys/secrets reside in an appropriate secret manager, HSM/TPM, or workload keystore.
- [ ] mTLS verifies chain, SAN, EKU, validity, and trust domain.
- [ ] Tokens verify issuer, audience, signature, algorithm, expiry, and scope.
- [ ] Assertions enforce audience, short expiry, and replay protection.
- [ ] Authorization checks caller, resource, action, tenant, and environment.
- [ ] Backends do not trust identity headers from clients or unauthenticated proxies.
- [ ] Block gateway/service mesh bypass paths if policy depends on them.
- [ ] Rotation, revocation, expiry monitoring, and offboarding workflows are in place.
- [ ] Replay/token-theft protections and handling for already-issued sessions/tokens exist.
- [ ] Audit logs never record passwords, API keys, private keys, client secrets, or bearer tokens.
- [ ] Test negative cases, trust boundaries, cross-tenant isolation, and credential compromise.

## 20. Summary

Service-to-service authentication allows a workload to prove its identity before calling another service. Common mechanisms include mTLS, OAuth 2.0 Client Credentials, private-key JWT, workload identity federation, and SPIFFE/SPIRE. Each mechanism requires a clear trust anchor, credentials with a managed lifecycle, and verification at the right boundary.

Authentication only verifies the caller against a credential/issuer; authorization must still constrain the caller by resource, action, audience, scope, tenant, and environment. Secure designs favor dedicated workload identities, short-lived credentials, protected private keys, propagation-aware rotation/revocation, replay protection, and bypass-path testing. Never assume services inside a private network are trusted by default, and never use a single shared secret to represent multiple workloads.
