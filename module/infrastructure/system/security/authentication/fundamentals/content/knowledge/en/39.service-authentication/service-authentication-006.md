# Short-lived credentials — Issuing and operating short-lived credentials for services

An invoice-processing service needs to call a storage API to fetch PDF files. Previously, the dev team created a static access key, placed it in an environment variable, and shared it across every deployment. That key lived for months, was copied across pipelines, developer laptops, and debug logs. When one container was compromised, an attacker could use the key anywhere it remained valid.

A better design verifies the identity of the running workload, then issues a credential with a short lifetime, restricted permissions, and a specific audience. The service uses the credential to call the intended API, automatically refreshes it before expiry, and receives a fresh credential when redeployed. If the credential leaks, the usable exposure window is bounded; if the workload is revoked, the system can block new issuance or invalidate credentials per policy.

A **short-lived credential** is a credential with a brief validity period, issued to a specific principal for a specific purpose. It can be an access token, client certificate, JWT-SVID/X509-SVID, signed assertion, or temporary credential minted by a Security Token Service (STS). Short lifetimes narrow the abuse window, yet are only effective when credentials are bound to the right workload, audience, scope, timestamps, keys, and revocation policies.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects service identities, credentials, tokens, certificates, trust boundaries, and lifecycle management. Learners will understand how to issue short-lived credentials for workloads, verify identity sources, choose tokens or certificates, constrain permissions, cache and refresh safely, handle rotation/revocation, and avoid turning temporary credentials into a new long-lived secret.

## 1. What problem do short-lived credentials solve?

Long-lived credentials are often created once and distributed across many environments. They are easily copied, hard to inventory, hard to rotate, and frequently hold broader permissions than individual workloads need. Short-lived credentials limit how long an attacker can use a leaked value and allow systems to grant permissions reflecting the workload's current state.

| Credential | Example | Typical lifecycle |
| --- | --- | --- |
| Static API key | Key stored in secret store or environment | Can persist for months until rotated |
| OAuth access token | Token from authorization server/STS | Minutes to roughly an hour depending on policy |
| Client certificate | X.509 certificate used for mTLS | Hours, days, or short spans per PKI |
| SPIFFE SVID | X.509-SVID or JWT-SVID for workloads | Typically short-lived and automatically renewed |
| Cloud temporary credentials | STS role credentials for workloads | Bounded per cloud provider policy |
| Signed client assertion | JWT signed by private key to authenticate client | Valid only within a very short window |

Lifetime is not the sole property. A 5-minute token carrying system-wide admin privileges and usable from any machine still carries severe risk. A 24-hour certificate whose private key sits in an HSM, scoped to one workload, and revocable may be safer in certain environments.

### 1.1. Security objectives

- Credentials are issued only to workloads verified via a trusted identity source.
- Credentials work only for the intended audience/service, never shared system-wide.
- Scopes, roles, and permissions follow least privilege by task.
- Short lifetimes with automated, bounded refresh/rotation.
- Secrets/private keys are never packaged in images, source code, or logs.
- Stolen credentials cannot easily be reused from another workload when sender-constraining applies.
- Deleted, status-changed, or out-of-domain workloads cease receiving credentials.
- Issuance, renewal, denial, revocation, and credential usage are audited.

## 2. Workload identity and credentials are two separate layers

Before issuing a credential, the system must know which workload is requesting it. **Workload identity** identifies the service, job, container, VM, or process; the **credential** is the proof issued so the workload can authenticate its identity or call resources.

Example:

- Workload identity: `spiffe://prod.example.org/ns/billing/sa/invoice-worker`
- Credential: access token with audience `https://files.example.org` and scope `invoice.read`
- Key: private key held within the workload or protective hardware
- Trust source: orchestrator, cloud metadata identity, node attestation, or SPIFFE Workload API

Do not confuse a self-declared service name with a verified identity. A container can send an `X-Service-Name: billing` header, yet that header does not prove it is genuinely the billing service.

### 2.1. Workload identity sources

| Source | Verification method | Risks to control |
| --- | --- | --- |
| Cloud instance/workload identity | Metadata service, instance identity document, or STS federation | SSRF to metadata endpoint, overly broad role permissions |
| Kubernetes service account | Projected service account token with audience and pod/SA binding | Overly broad default token mounts, weak RBAC, copied tokens |
| SPIFFE/SPIRE | Node/workload attestation and trust domain | Overly broad selectors, node compromise, misconfigured entries |
| Client certificate | CA/trust bundle, SAN, and certificate policy | Leaked private keys, overly broad CA trust, slow revocation |
| CI/CD workload federation | OIDC assertion from pipeline identity provider | Overbroad trust conditions, unbound branch/repository |
| Hardware-backed attestation | TPM/TEE or managed device proving state | Attestation freshness, firmware, and trust roots |

Identity sources require clear trust boundaries: who issues, who can spawn workloads, which claims are trusted, how revocation works, and how auditing happens. Never use self-declared workload claims in place of verified attestation or metadata.

### 2.2. Bootstrap trust and the "secret zero" problem

A workload needs an initial way to obtain its first credential. If bootstrapping relies on a long-lived static secret inside the image or environment, the system merely shifts risk from the primary credential to the bootstrap secret.

Prefer:

- Platform-provisioned instance identity or workload identity.
- Projected service account tokens with narrow audience and short TTL.
- Node attestation or SPIFFE Workload API.
- CI/CD OIDC federation with allowlisted issuer, subject, and audience.
- Hardware-backed keys or certificate bootstrapping when appropriate.

If a bootstrap secret is unavoidable, restrict its permissions, bind it to one workload, store it in a secret manager, rotate it, and plan its retirement. Never share one bootstrap key across dev, staging, and production.

## 3. Short-lived credential issuance lifecycle

A standard workflow can look like this:

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity source / attestor
    participant S as STS / credential issuer
    participant R as Resource API
    W->>I: Prove workload identity
    I-->>W: Identity assertion with audience/expiry
    W->>S: Send assertion and request credential
    S->>S: Verify issuer, subject, audience, policy
    S-->>W: Short-lived token/certificate
    W->>R: Call API with credential
    R->>R: Verify issuer, audience, expiry, scope/binding
    R-->>W: Result per granted permissions
    W->>S: Renew before expiration
    S-->>W: New credential if workload remains valid
~~~

Key steps:

1. The workload starts in an environment with a trusted identity source.
2. The workload retrieves an identity assertion or proves key possession.
3. The issuer validates subject, issuer, audience, attestation, tenant, and policy.
4. The issuer mints a credential with specific TTL, scope, audience, and subject.
5. The workload uses the credential over TLS/mTLS to call the resource server.
6. The resource server independently validates the credential and authorization.
7. The workload refreshes/rotates before expiry using its initial identity source.
8. When the workload is revoked, the issuer stops minting new credentials and resource servers enforce revocation policy.

Credential issuance is not final authorization. The resource server still checks account/workload state, scope, tenant, resource ownership, and action policies.

## 4. Forms of short-lived credentials

### 4.1. OAuth 2.0 client credentials access tokens

Service-to-service APIs commonly use the OAuth 2.0 Client Credentials Grant when a workload calls resources under its own identity without representing an end user. The client authenticates to the authorization server and requests a token for a specific resource/audience and scope.

Client authentication can use:

- Client secret, if well-protected and paired with short lifetimes/rotation.
- `private_key_jwt`, where the client signs an assertion with its private key.
- Mutual TLS client authentication.
- Workload identity federation or platform identity mechanisms.

Prefer asymmetric mechanisms or federation when supported by the platform, avoiding distribution of shared secrets across many places. Client Credentials must not be used to fake user delegation; if a service must act on behalf of a user, use a flow/token exchange with explicit subject delegation and policy.

### 4.2. JWT access tokens vs. opaque tokens

| Type | How the resource server validates | Advantages | Trade-offs |
| --- | --- | --- | --- |
| JWT access token | Verifies signature, issuer, audience, expiry, and claims | Local verification, reduces introspection dependency | Immediate revocation is harder; stale claims live until expiry |
| Opaque access token | Calls introspection or server-side state lookup | Centralized invalidation and faster policy updates | Depends on authorization server/cache availability and latency |

JWTs do not automatically prevent replay. A stolen bearer JWT remains usable until expiry or rejection by additional controls. The `jti` claim is merely a token ID; it only prevents replay if the resource server stores and checks used state within an appropriate scope. For multi-request access tokens, reuse is normal behavior; sender-constraining binds the token so it works only with the workload's key/certificate.

### 4.3. Client certificates and mTLS

Workloads can receive short-lived X.509 certificates to authenticate at the TLS layer. The resource server checks the chain to a trusted CA, validity, SAN/URI identity, EKU/key usage, and policy. mTLS proves the peer holds the matching private key; the server must still map certificate identity to a service principal and enforce authorization.

Private keys should be generated and retained within the workload or protective hardware; certificates are not secrets, while private keys are sensitive assets. Never share one private key across multiple services, as that destroys per-workload distinction and revocation.

### 4.4. SPIFFE SVIDs

SPIFFE defines workload identity per trust domain and issues SVIDs (SPIFFE Verifiable Identity Documents). Two common forms:

- X.509-SVID: a certificate carrying a SPIFFE ID in its URI SAN, commonly used for mTLS.
- JWT-SVID: a signed JWT with audience and expiry; suitable for communications unable to use mTLS.

SVIDs are typically short-lived and re-issued via the SPIFFE Workload API while the workload still passes attestation. Verifiers must validate trust bundles, SPIFFE IDs, audiences (for JWT-SVIDs), expiry, and policies. Never accept a JWT-SVID on signature validity alone if its audience or trust domain is wrong.

### 4.5. Cloud STS credentials

Cloud providers can mint temporary access keys/secrets/session tokens for workloads after verifying instances, service accounts, or federated identities. These credentials must:

- Bind to a specific role and trust policy.
- Carry the shortest session duration needed for the task.
- Hold minimum permissions and resource conditions.
- Never be written into images, source, or logs.
- Refresh through a protected metadata/identity endpoint.
- Be revocable or blocked from re-issuance if the workload/role is compromised.

Never allow workloads to arbitrarily pick roles or subjects. Trust policies must constrain issuer, subject, audience, repository/branch, namespace/service account, or required claims.

## 5. Claims and credential bindings

An access token may include these claims:

| Claim | Meaning | Validation |
| --- | --- | --- |
| `iss` | Issuer that minted the token | Must belong to trusted issuer configuration |
| `sub` | Subject/workload principal | Map to a known service identity |
| `aud` | Permitted target resource or service | Must match the API's audience |
| `exp` | Expiration | Reject after expiry, with small clock skew |
| `nbf` | Not valid before this timestamp | Check against clock policy |
| `iat` | Issued-at timestamp | Used to assess token age and policy |
| `jti` | Token identifier | Useful for auditing/denylists if stateful |
| `scope` / `roles` | Granted permissions | Enforce least privilege and resource policy |
| `client_id` | Client that requested the token | Check client registration/policy |
| `tenant` | Organizational scope | Enforce tenant isolation |
| `cnf` | Confirmation key/certificate binding | Verify proof-of-possession if sender-constrained |

Do not invent arbitrary claims and trust them blindly at the resource server. Issuers must sign tokens, and resource servers need clear schemas and policies. Avoid placing PII or secrets inside tokens unnecessarily; JWT payloads are readable by any holder even though signatures cannot be forged.

### 5.1. Audience and token confusion

A token meant for service A must not be accepted at service B just because both trust the same issuer. Validate audience strictly, avoid overly broad wildcards, and avoid sharing a single token across unrelated resources.

If service A must call service B, issue a token with audience B or use policy-governed token exchange. Never forward a token with audience A to B hoping B will understand. Audience binding mitigates confused deputy and token substitution attacks.

### 5.2. Scopes and authorization

Scopes should express minimal permissions, such as `invoice.read` instead of broad admin rights. Resource servers must enforce object-level authorization: a token with invoice-reading scope does not grant reading every tenant or every invoice.

Scopes are part of policy, not a substitute for checking tenant, ownership, state, and business rules. Prevent clients from requesting scopes broader than their registration or workload entitlements.

## 6. Credential lifetimes: how short is right?

Overly long TTLs widen the abuse window if credentials leak. Overly short TTLs cause frequent refreshes, increase issuer dependency, elevate load, and risk outages if the credential service becomes unavailable.

Choose TTLs based on:

- Asset value and sensitivity.
- Workload privileges and potential blast radius.
- Strength of private key/token cache protection.
- Automated refresh reliability and issuer availability.
- Clock skew, network latency, and cross-region delays.
- Emergency containment needs upon compromise.
- Ability to revoke or introspect credentials.

| Workload type | TTL guidance |
| --- | --- |
| Short job running a few minutes | Credential TTL covering the job plus a small retry margin; no multi-hour tokens needed |
| Continuous online service | Reasonably short TTL, automated pre-expiry refresh with jitter |
| Admin automation | Very short TTL, narrow scope, approval/step-up for sensitive operations |
| Long batch processing | Periodic renewal; each re-issuance still verifies workload identity and policy |
| Cross-region service | Factor in clock skew and network delays without endlessly stretching TTLs |
| Offline/air-gapped workload | Requires its own threat model; longer credentials may be unavoidable, so tighten permissions and rotation plans |

No single TTL fits every service. Aim to shrink the abuse window while preserving operational resilience.

### 6.1. Clock skew and refresh timing

Workloads should not wait until the exact second of expiration to refresh. Refresh early with a safety margin and jitter so thousands of instances do not hit the issuer simultaneously. Resource servers may allow small clock skew, yet must never accept heavily expired tokens to mask sync failures.

### 6.2. Refresh does not mean long-lived credentials

Refresh tokens or bootstrap credentials can outlive access tokens. If a refresh token can mint new tokens without re-attestation, it becomes a high-value long-lived credential. Ensure you:

- Protect refresh credentials as critical secrets.
- Bind them to the client/workload and sender key if possible.
- Constrain privileges and apply rotation/reuse detection.
- Enforce idle and absolute lifetimes.
- Revoke when workloads are disabled, secrets leak, or trust policies change.
- Prefer fetching fresh credentials via the workload identity source rather than storing durable refresh tokens in applications.

## 7. Safe credential caching and refresh

Caching tokens avoids calling the issuer on every request, yet improper caching can cause tokens to be reused for the wrong audience, scope, or tenant.

### 7.1. Cache keys

Cache keys should include at least:

- Workload principal or client identity.
- Issuer/authorization server.
- Audience/resource.
- Requested scopes or permissions.
- Tenant/realm.
- Sender-constraining key/certificate identity if applicable.

Never cache solely by service name or a global `currentToken` variable when a service calls multiple resources. Tokens with different scopes or audiences are not interchangeable.

### 7.2. Early refresh and single-flight

- Refresh ahead of expiry using a safety margin.
- Add random jitter to prevent thundering herds.
- Use single-flight/locking so multiple threads do not refresh the same cache entry concurrently.
- Retain old tokens only until expiry or revocation; never use expired tokens when the issuer fails.
- If refresh fails transiently, retry with backoff and jitter.
- If the issuer returns `invalid_grant`/identity revoked, purge credentials and stop resource requests.
- Never leak tokens into logs or exceptions.

### 7.3. Stale credentials

Never use stale tokens indefinitely just because the credential issuer has a transient outage. You may continue using the current credential while it remains valid and allowed by policy; past expiry, fail closed for sensitive operations. For low-risk reads, a policy-approved degraded mode may exist, provided it is strictly bounded and audited.

## 8. Rotation, revocation, and compromise

Short-lived credentials narrow exposure windows, but do not eliminate the need for revocation. An attacker can use a credential immediately while it remains valid; private keys or workload identities themselves might be compromised.

### 8.1. Rotation

Rotation issues a new credential before the old one expires:

1. Workload re-verifies identity or proves key possession.
2. Issuer mints a new certificate/token.
3. Workload safely updates caches/connection pools.
4. Resource server accepts the new credential per trust policy.
5. Old credential expires or is revoked after an appropriate overlap window.

For certificates, avoid rotating private keys without updating trust chains, or swapping certificates before clients/servers receive updated trust bundles. For issuer signing keys, use key IDs, publish updated JWKS first, maintain an overlap, and keep old public keys until existing valid tokens expire.

### 8.2. Revocation

Revocation mechanics vary by credential:

- Opaque tokens: introspection can return `inactive` immediately once state updates.
- JWT access tokens: rely on short TTLs, token versions, denylists, introspection, or policy epochs when rapid revocation is needed.
- mTLS certificates: CRL/OCSP, serial/SAN denylists, or trust bundle updates depending on architecture.
- SPIFFE SVIDs: halt new issuance, remove from bundles/policies, and terminate connections as needed.
- Cloud STS credentials: disable roles/sessions or revoke sessions via provider-supported mechanisms.

Short TTLs do not guarantee instant revocation. If a JWT has 10 minutes left, offline-validating resource servers may keep accepting it without denylists or policy updates.

### 8.3. Compromise response

When a workload compromise is suspected:

1. Identify the principal, token/certificate serial, key ID, and accessed resources.
2. Halt new credential issuance for the affected workload or identity.
3. Revoke active tokens/sessions or certificates per issuer/resource server capabilities.
4. Isolate the workload/node/pod and preserve forensic evidence.
5. Rotate private keys, service secrets, and any exposed downstream credentials.
6. Audit token exchanges, delegations, role assignments, and accessed data.
7. Restore workloads from trusted images/configs and re-attest.
8. Monitor credential issuance and access after containment.

Do not just rotate tokens if the attacker still controls the private key or attestation source; the attacker will simply request fresh credentials.

## 9. Sender-constrained credentials and proof of possession

Bearer tokens can be used by anyone holding the token string. If leaked, an attacker can replay it from another machine within its validity window. Sender-constrained tokens tie the token to a key or certificate that the client must prove it possesses.

### mTLS certificate-bound tokens

The authorization server binds the access token to the client certificate's thumbprint. The resource server validates both the token and the certificate on the matching TLS connection. Copying the token to another host fails without the certificate's private key.

### DPoP

Demonstrating Proof of Possession (DPoP) uses a client key pair and per-request proof JWTs. The resource server verifies the proof, HTTP method, URI, timestamp, nonce when applicable, and binding to the access token. DPoP reduces standalone token reuse, though implementations must handle proof JWT replay and never trust unvalidated claims.

### Limitations

- If the private key leaks alongside the token, sender-constraining fails.
- Keys must be protected and have a rotation lifecycle.
- Proxies or TLS termination must forward identity proofs over trusted architectures; never trust client-supplied headers.
- Resource servers must actually verify the binding, not merely observe a `cnf` claim.
- Workload identities and key bindings must be managed together.

## 10. Service identity is not user delegation

A service can call an API under its own identity or on behalf of a user. These two cases carry different security semantics:

| Model | Subject | Evaluated permissions |
| --- | --- | --- |
| Service-to-service | Workload/service principal | Service's permissions on the resource |
| User-delegated | User subject alongside client/service actor | User's permissions and delegated permissions for the service |
| On-behalf-of/token exchange | New token reflecting issuer-authorized delegation | Audience, actor, subject, scope, and delegation policy |

Never use client credentials to pretend to hold a user's identity. Never let a service receive a user token and forward the exact same token downstream everywhere. Use explicit token exchange or delegation flows that constrain audience and scope per hop.

This mitigates confused deputy issues: services receive only the privileges required for the task, explicitly track who they act for, and cannot escalate privileges by forwarding tokens across resources.

## 11. Java/Spring: fetching and caching short-lived access tokens

The example below shows an abstraction for a service calling another API. In real Spring Security apps, use OAuth2 Client with Client Credentials and appropriate client authentication like `private_key_jwt` or mTLS. Never build token protocols manually via string concatenation in production.

~~~java
record TokenRequest(
    String issuer,
    String clientId,
    String audience,
    Set<String> scopes,
    String tenant
) {}

record AccessCredential(
    String value,
    Instant expiresAt,
    String audience,
    Set<String> scopes
) {}

class WorkloadCredentialProvider {
    private final TokenIssuerClient issuerClient;
    private final WorkloadIdentitySource identitySource;
    private final ConcurrentMap<TokenCacheKey, AccessCredential> cache;
    private final Clock clock;

    AccessCredential get(TokenRequest request) {
        TokenCacheKey key = TokenCacheKey.from(request, identitySource.identity());
        AccessCredential current = cache.get(key);

        if (current != null && isUsable(current)) {
            return current;
        }

        return refreshSingleFlight(key, () -> {
            WorkloadAssertion assertion =
                identitySource.createAssertion(request.audience());

            AccessCredential fresh = issuerClient.exchange(
                request,
                assertion
            );

            validateIssuedCredential(fresh, request);
            cache.put(key, fresh);
            return fresh;
        });
    }

    private boolean isUsable(AccessCredential credential) {
        Instant refreshBefore = credential.expiresAt()
            .minusSeconds(refreshMarginWithJitter());
        return clock.instant().isBefore(refreshBefore);
    }

    private void validateIssuedCredential(
            AccessCredential credential,
            TokenRequest request) {
        if (!credential.audience().equals(request.audience())) {
            throw new SecurityException("Unexpected token audience");
        }
        if (!credential.scopes().containsAll(request.scopes())) {
            throw new SecurityException("Token scope is insufficient");
        }
        if (!clock.instant().isBefore(credential.expiresAt())) {
            throw new SecurityException("Issuer returned expired credential");
        }
    }
}
~~~

This is pseudocode; in real implementations:

- Cache keys must include issuer, principal, tenant, audience, scope, and key binding.
- Single-flight must use a thread-safe/distributed mechanism suited to your topology.
- Never cache tokens past expiry and never use stale tokens after expiration.
- Never log access tokens or assertions.
- Identity sources must verify the workload; never accept service names from untrusted inputs.
- Token issuers must enforce trust policy, subject, audience, attestation, and granted permissions.
- Resource servers must still verify signature/issuer/audience/expiry/scope or introspection.
- Use TLS and mTLS/DPoP when sender-constraining is required.

### 11.1. Validating JWT access tokens at the resource server

~~~java
ValidatedPrincipal validateAccessToken(String compactJwt) {
    Jwt jwt = jwtDecoder.decode(compactJwt); // signature + allowed algorithms

    requireTrustedIssuer(jwt.getIssuer());
    requireAudience(jwt, expectedAudience);
    requireNotExpired(jwt, clock.instant(), allowedClockSkew);
    requireNotBeforeIfPresent(jwt, clock.instant(), allowedClockSkew);
    requireExpectedClientAndTenant(jwt);
    requireAllowedScopes(jwt, requiredScopes);
    requireSenderBindingIfConfigured(jwt, currentTlsPeerOrDpopProof);

    return principalMapper.fromValidatedClaims(jwt);
}
~~~

Decoders must enforce algorithm allowlists, configured key sets/issuers, and protocol claim checks. Never choose algorithms from the token header and accept any type; never equate JSON decoding with signature verification. For opaque tokens, replace decoding with introspection/state lookup featuring appropriate caching and timeouts.

## 12. Observability, audit, and privacy

Short-lived credentials must be tracked across issuance, refresh, and usage, without turning logs into a credential store.

### Events to record

| Event | Required data |
| --- | --- |
| Credential issued | Principal ref, issuer, audience, scope, TTL, key ID, policy version |
| Credential renewed | Principal ref, credential family/serial reference, outcome, expiry |
| Credential denied | Reason code, subject/client ref, issuer, timestamp |
| Authentication success | Workload principal, target service, method/binding |
| Authorization denied | Principal, resource ref, action, scope/policy reason |
| Credential revoked | Principal, token/certificate reference, actor, reason |
| Attestation failure | Node/workload reference, trust policy version, reason |
| Rotation | Old/new key or certificate reference, overlap window, result |

Never log raw access tokens, refresh tokens, private keys, client secrets, JWT assertions, or raw certificate private material. Public certificates may require recording serials/fingerprints; avoid logging unnecessary PII. Use correlation IDs and pseudonymous principal references.

### Operational metrics

- Issuance success/failure and latency by issuer/tenant.
- Token/certificate age at time of use.
- Refresh rate, refresh failures, and expired credential requests.
- Credential cache hits/misses and concurrent refresh counts.
- Audience/scope mismatches and sender-binding failures.
- Revocation propagation delay.
- Attestation failures and workload identity drift.
- Sudden spikes in credential issuance or unexpected workloads requesting privileged scopes.

Alert when a workload repeatedly requests new credentials, uses abnormal TTLs, broad audiences, or calls out-of-baseline resources. Monitor not just logins, but also credential issuance and credential usage.

## 13. Common design mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Static secrets in container images | Every image copy shares the same secret; hard to revoke per workload | Workload identity and dynamic credential issuance |
| Short-lived tokens with overly broad scopes | Attacker holds high privileges within the short window | Least privilege, audiences, and resource policies |
| Same token used across multiple services | Token substitution and confused deputy | Dedicated audiences or token exchange |
| Decoding JWTs without verifying signatures | Attacker forges arbitrary claims | Trusted issuers, algorithm allowlists, and signature validation |
| Skipping audience validation | Service A's token accepted by service B | Exact audience validation |
| Caching tokens solely by service name | Wrong tenant/scope/audience token reused | Complete cache keys |
| Simultaneous refresh from thousands of instances | Thundering herd overloads issuer | Jitter, single-flight, backoff |
| Using expired tokens when issuer fails | Invalid credentials keep being sent | Fail closed after expiry, policy-approved degraded mode |
| No revocation plan | Leaked tokens remain valid until expiry | Introspection, denylists, short TTLs, key/cert revocation |
| Shared private keys | Cannot isolate or revoke per workload | Per-workload keys, HSM/TPM where appropriate |
| Long-lived bootstrap secrets | Old risk merely shifts to another secret | Federation/attestation, bootstrap TTLs, and rotation |
| Trusting client-declared service names | Workloads impersonate other services | Verify identity sources |
| Conflating service identity with user delegation | Services can act beyond user bounds | Token exchange/delegation policies |
| Not monitoring issuance | Attackers mint new credentials repeatedly | Auditing and anomaly detection for issuance |
| Disabling anti-replay on cache failure | Tokens/assertions can be replayed | Fail closed or retry with fresh challenges |

## 14. Short-lived credential testing matrix

| Scenario | Expected outcome |
| --- | --- |
| Valid workload requests token for intended audience | Issuer mints credential with policy-defined scope and TTL |
| Workload declares another service name | Not granted the other service's identity |
| OIDC assertion with untrusted issuer | Rejected |
| Assertion with subject/branch/namespace outside trust policy | Rejected |
| Assertion with wrong audience | Rejected |
| JWT with invalid signature or disallowed algorithm | Rejected |
| JWT with untrusted issuer | Rejected |
| Token with service A audience sent to service B | Rejected |
| Expired token or before `nbf` | Rejected per clock policy |
| Token missing required scope | Authorization denied |
| Token requesting scope beyond client registration | Issuer refuses or resource policy denies |
| Bearer token copied to another workload | Sender-constrained check rejects when binding is enabled |
| Expired mTLS certificate or wrong SAN | TLS/identity validation fails |
| Certificate private key shared across multiple workloads | Inventory test flags shared keys |
| SPIFFE JWT-SVID with wrong audience | Verifier rejects |
| SPIFFE workload registration removed | Cannot get new SVID; old credential handled per revocation policy |
| Cloud role trust policy matches another subject | STS rejects |
| Reused refresh token or changed client identity | Rotation/reuse policy detects and revokes appropriately |
| Concurrent thread refreshes | Single-flight prevents burst token issuance |
| Concurrent instance refreshes | Jitter/distributed coordination prevents thundering herd |
| Issuer temporarily unavailable before expiry | Retries with backoff; current token used only while still valid |
| Issuer unavailable past expiry | Expired tokens never used for sensitive operations |
| Workload disabled while active | Halts new issuance and enforces revocation/containment |
| JWT signing key rotated | JWKS overlap validates legitimate tokens during transition |
| Raw token appears in logs | Redaction/security tests detect and block |
| Anomalous spike in credential issuance | Alerts by principal, audience, scope, and rate |
| Service needs downstream call on behalf of user | Uses policy-compliant delegation/token exchange, not fake client credentials |

### Practice scenario

A platform runs 300 replicas of a billing service. Each replica reads a static API key from the environment to call a file service and a database. The key holds read/write access to all buckets and lives for 180 days. When nearing expiry, all replicas refresh simultaneously. The file service checks only the JWT signature without verifying the audience. Operations discovers a token works from another pod inside the same cluster.

**Task:** redesign service authentication.

**Analysis guidance:**

1. Define workload identities per service account/namespace or workload role; never trust client-sent service names.
2. Use workload identity federation or STS to mint short-lived access tokens for billing, with a file-service-specific audience and read/write scope restricted to the exact required buckets.
3. If supported by infrastructure, use mTLS/SPIFFE SVIDs or sender-constrained tokens so tokens copied to another pod cannot be reused.
4. The file service validates issuer, audience, expiry, scope, tenant, and sender binding; a valid signature alone is insufficient.
5. Cache by principal/audience/scope, refresh early with jitter and single-flight; prevent all 300 replicas from refreshing simultaneously.
6. Separate credentials for the database and file service; avoid multi-audience tokens or wildcard permissions.
7. Establish a revocation/incident path: disable workload identity, halt token issuance, revoke credentials, and inspect access logs.
8. Monitor issuance, renewal, token age, scopes, and resource access; never log tokens or private keys.

## 15. Self-check questions

1. **What risk do short-lived credentials reduce?** They narrow how long a leaked credential can be exploited, provided TTLs and revocation are enforced properly.
2. **How does workload identity differ from a credential?** Identity specifies the workload; a credential is the proof issued so the workload can prove identity or access resources.
3. **Why can short-lived tokens still be dangerous?** Stolen bearer tokens remain usable until expiry; broad scopes and missing sender binding increase impact.
4. **Why is audience needed?** It prevents tokens minted for one resource/service from being accepted at another resource.
5. **Do JWTs inherently prevent replay?** No. Signatures and expiry do not stop a bearer token from being reused; sender-constraining or appropriate state is needed.
6. **When should mTLS/SPIFFE SVIDs be used?** When service-to-service needs connection-layer identity, short-lived certificates, and clear trust domains.
7. **Why can a refresh token become a long-lived credential?** It can mint new access tokens; it must be protected, bound, rotated, and revoked like a high-value secret.
8. **When the issuer is unavailable, should expired tokens be used?** Never for sensitive actions; keep using still-valid credentials per policy with approved fallbacks.
9. **What does a service calling downstream on behalf of a user need?** Delegation or token exchange binding subject/actor, audience, and scope; never use client credentials to impersonate users.

**Remember:** Short-lived credentials are only secure when issued to verified workloads with narrow audiences and scopes, appropriate TTLs, context-aware caching, and controlled refreshes. Combine workload identity, STS/federation, mTLS, or SVIDs where appropriate; validate issuer/audience/expiry/binding at the resource server; and maintain rotation, revocation, and auditing. Never let static bootstrap secrets, refresh tokens, or private keys become a new long-lived credential.
