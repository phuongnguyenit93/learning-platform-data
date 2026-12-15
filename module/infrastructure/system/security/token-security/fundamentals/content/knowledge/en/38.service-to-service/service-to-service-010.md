# Credential Rotation in Service-to-Service Communication

> **Chapter:** Service to service  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Secure token lifecycles, JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, claims, scopes, audiences, storage, revocation, and preventing credential theft or replay.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **credential rotation** and why a service-to-service system must replace keys/secrets while maintaining service availability.
2. Distinguish rotation of **OAuth client secrets, API keys, JWT signing keys, `private_key_jwt`, mTLS certificates, access tokens, and refresh tokens**.
3. Design a time-bounded process to provision, distribute, cut over, observe, and revoke old versions.
4. Verify **issuer, audience, scope, claims, lifetime**, and resource server policies after rotation.
5. Analyze credential compromise scenarios, handle still-existing tokens, and prevent reuse of stolen tokens.
6. Apply these principles with Java/Spring Boot, secret managers, multiple replicas, and proxy/service mesh infrastructure.

## 1. What Is Credential Rotation?

A **credential** is proof used to authenticate a party or establish a trust relationship. It may be a secret string, a private key, a certificate, or an ephemeral credential such as an access token. **Credential rotation** is the process of introducing a new credential into service and retiring the old credential per policy.

For example, Payment Service uses **client ID + client secret** to obtain an **access token** from the Authorization Server via the OAuth 2.0 **`client_credentials` grant**, then calls Orders API. If the client secret leaks in logs or configs, anyone holding that secret can attempt to obtain access tokens. Rotating v1 to v2 limits how long the old secret remains usable.

~~~mermaid
flowchart LR
    S["Secret Manager<br/>client secret v1 -> v2"] --> P["Payment Service"]
    P -->|"OAuth client authentication<br/>client_credentials"| AS["Authorization Server"]
    AS -->|"Access token: aud=orders-api"| P
    P -->|"Bearer access token"| O["Orders API"]
    O --> V["Token validation<br/>Scope + resource authorization"]
~~~

A critical requirement: replacing a **client secret** does not automatically replace cached **access tokens**, and rotating **JWT signing keys** is a separate operation altogether. Therefore, you must clearly identify **which credential is being rotated**, **who issues it**, **who uses it**, **who verifies it**, and **when the old version expires**.

### Purpose of Rotation

- Shrink the window during which a copied or stolen secret/key can be abused.
- Automatically renew short-lived credentials and prevent unexpected expiration outages.
- Replace keys/certificates when cryptographic policies, environments, or CAs change.
- Replace workload credentials after permission changes, service account migrations, or incident response.
- Ensure zero-trust models between services continue authenticating each workload's exact identity.

Rotation is one part of the credential lifecycle; it cannot replace least privilege, secret management, token validation, and authorization at the resource server.

## 2. Distinguishing Credential Types and How Each Rotates

| Artifact | Who Issues/Holds It? | Verifying Party | Common Rotation Approach |
|---|---|---|---|
| **OAuth client secret** | Managed by Authorization Server; held secretly by OAuth client | Token endpoint | Issue new secret, switch active client, disable old secret |
| **API key** | Issued by API provider/gateway; stored by calling service | API gateway or backend | Create new key, migrate requests, revoke old key |
| **`private_key_jwt`** | OAuth client holds private key, registers public key | Authorization Server | Register public key v2, sign assertions with private key v2, remove key v1 |
| **JWT access token signing key** | Authorization Server holds private key | Resource server trusting public key/JWKS | Publish new public key, sign with new key, retain old verification key until valid tokens expire |
| **mTLS certificate + private key** | Issued by PKI; workload holds private key | TLS peer | Issue new cert/key, update trust, reopen connections, remove old cert |
| **CA/trust anchor** | PKI operator | TLS client/server or token validator | Distribute new trust bundle first, swap certs, remove old CA afterward |
| **JWT access token** | Authorization Server | Resource server verifying signature and claims | New token issued and old token expires naturally or is invalidated per policy |
| **Opaque access token** | Authorization Server | Resource server introspection | Check active/metadata; new token issued per lifecycle |
| **Refresh token** (if present) | Authorization Server | Token endpoint | May use refresh-token rotation: redeem current token to get next token, old token invalidated |
| **Database/broker password** | Database/broker or secret controller | Database/broker | Issue new password, refresh connection pools, revoke old password |

**Points to remember:**

- **Access tokens** carry granted permissions to APIs; APIs must verify issuer, audience, scope, lifetime, and business policies.
- **Client secrets** authenticate OAuth clients when requesting tokens, never to call Orders API directly.
- **JWT signing private keys** belong to the token issuer; backends should only need trusted public keys.
- **Refresh tokens** must never be used directly as credentials to call resource APIs. The **Client Credentials grant** normally does not issue refresh tokens because the client can re-authenticate on its own to obtain a new access token.
- **mTLS certificates** authenticate connection peers; they do not inherently confirm user identity or permissions on a specific order.

## 3. Trust Model and Stakeholders

Example communication model:

~~~mermaid
flowchart TD
    PKI["PKI / CA<br/>Workload certificates"] --> P["Payment Service"]
    PKI --> O["Orders API"]
    SM["Secret Manager<br/>credential version"] --> P
    P -->|"mTLS + OAuth client credential"| AS["Authorization Server"]
    AS -->|"JWT or opaque access token"| P
    P -->|"mTLS + Bearer token"| O
    O -->|"JWKS or introspection"| AS
    O --> POL["Authorization policy<br/>scope/tenant/order"]
~~~

Distinguish the authentication checkpoints:

1. **TLS/mTLS:** identifies the connection partner via certificate chain and private-key proof.
2. **OAuth client authentication:** identifies the client allowed to request tokens—e.g., via secret, `private_key_jwt`, or mTLS client authentication.
3. **Access token validation:** the API checks that the token has the right issuer, right API audience, has not expired, and carries appropriate permissions.
4. **Resource authorization:** even with a valid scope, the application still decides whether the caller may act on the specific object, tenant, and business state.

Rotation must preserve consistency across all boundaries above. For example, if Payment Service rotates its mTLS certificate while still holding an access token bound to the old certificate, the TLS connection succeeds yet the token will be rejected for a binding mismatch.

## 4. Standard Lifecycle: Create -> Distribute -> Cut Over -> Revoke

~~~mermaid
flowchart LR
    A["1. Build inventory<br/>where is v1 used?"] --> B["2. Create v2<br/>store in secret manager"]
    B --> C["3. Activate v2<br/>keep accepting v1 if supported"]
    C --> D["4. Canary / rollout<br/>verify tokens and APIs"]
    D --> E["5. Observe<br/>verify all replicas use v2"]
    E --> F["6. Revoke v1<br/>negative test + audit"]
~~~

### Technical Constraints

- **Inventory:** list production/staging, replicas, cronjobs, workers, service accounts, connection pools, DR/failover, and partner integrations.
- **Least privilege:** credential v2 receives only the required scopes, roles, and audiences; never expand permissions opportunistically during rotation.
- **Versioning:** store credentials by controlled version ID or alias, protecting every version with ACLs and auditing.
- **Overlap:** many providers permit v1 and v2 simultaneously for a window; some allow only one active secret. Check real capabilities before selecting a plan.
- **Atomic switch:** when changing client ID, secret, and endpoint together, a single request must read one consistent configuration snapshot.
- **Observability:** measure token issuance failures, TLS handshakes, 401/403s, token/JWKS validation, active replicas, and credential versions in use.
- **Rollback:** revert to v1 only if v1 remains valid and is not suspected of compromise. Once v1 is revoked, you need a procedure to issue a new authorized credential if errors occur.

### Transition Timeline

The timeline can be described with:

- **`T_create`:** timestamp when credential v2 is created.
- **`T_accept`:** issuer/API begins accepting v2.
- **`T_switch`:** workloads switch requests to v2.
- **`T_revoke`:** issuer/API stops accepting v1.
- **`T_exp`:** timestamp when the last token/certificate associated with v1 expires.

For credentials supporting overlap, the order is usually **`T_create` <= `T_accept` <= `T_switch` <= `T_revoke`**. However, **`T_exp`** of issued access tokens, JWTs, or TLS sessions can extend past `T_revoke` of the client secret. Account for each artifact's lifecycle independently.

## 5. Rotating an OAuth Client Secret in `client_credentials`

Suppose Payment Service runs replicas **A, B, C** using OAuth client **payment-service** to call **orders-api**.

### Step 1: Pre-Creation Preparation

Identify the client ID, grant type, token endpoint, client authentication method (e.g., **`client_secret_basic`**), scope, audience, and environment. Check whether the Authorization Server permits **multiple simultaneously active secrets** for one client and provides reliable versioning/auditing.

In systems with many workload groups, account for rarely run batch jobs, manual tasks, standby services, and unrolled deployments. Checking live traffic alone does not prove every instance has rotated its secret.

### Step 2: Provision v2 and Keep v1 During the Overlap Window

If the provider supports it, create secret v2, store it in the secret manager, and temporarily allow both v1 and v2 for OAuth client authentication. Never send secrets via email/chat, and never hardcode them in Git, manifests, or issue trackers.

~~~mermaid
sequenceDiagram
    autonumber
    participant Op as Operator
    participant AS as Authorization Server
    participant SM as Secret Manager
    participant P as Payment Service
    participant O as Orders API

    Op->>AS: Create v2, temporarily keep v1 valid
    Op->>SM: Store v2 with restricted access
    SM-->>P: Distribute v2
    P->>AS: client_credentials, authenticate with v2
    AS-->>P: access token for orders-api
    P->>O: API call using new access token
    O-->>P: Valid response
    Op->>Op: Confirm every replica uses v2
    Op->>AS: Disable v1
    P->>AS: New token request using v2
    AS-->>P: Success
~~~

### Step 3: Canary and Rolling Update

Have replica A load v2, call the token endpoint for a new token, and call Orders API with it; verify **audience/scope/exp** and authorization behavior. Once the canary passes, roll out B and C.

If the service reads environment variables only at startup, perform a rolling restart. If the secret provider supports dynamic reloading, test a fresh token request after reload to confirm the **active credential actually switched**.

### Step 4: Revoke v1

Before revoking, verify all replicas, workers, scheduled jobs, DR instances, and relevant third-party software have loaded v2. After disabling v1, attempt token issuance with v1 and confirm it fails, while v2 continues issuing tokens and calling APIs.

### When Providers Do Not Support Two Concurrent Client Secrets

Never assume overlap exists. You can coordinate a cutover during a controlled window or create a **new client registration** with matching permissions and migrate gradually. However, a new client registration may alter **`client_id`**, subject, policies, audit logs, and permission mappings; test all downstream constraints before rolling out.

If forced to swap secrets at a single point in time, evaluate short-lived token issuance failures, bounded retries, pre-warmed token caches, and recovery steps. Never use token caches to mask an application that cannot actually authenticate with v2.

### Client Secret Rotated, Yet Old Access Tokens Still Work?

**They may still work.** Access tokens have independent lifecycles:

- With **JWT access tokens**, resource servers may validate only the signature and claims like **iss**, **aud**, **exp**, **nbf**, **scope**; already-issued tokens can remain valid until expiry.
- With **opaque access tokens**, APIs introspect **active** status, yet whether disabling a client secret invalidates previously issued tokens depends on the Authorization Server.
- With **sender-constrained** tokens, proof of key/certificate possession is required in addition to token validity.

If secret v1 **was compromised**, assess already-issued tokens and apply revocation/denylists/introspection or policy changes if risk demands. Rotating the secret alone does not guarantee every existing access grant is erased.

## 6. Rotating JWT Signing Keys and JWKS

The Authorization Server signs JWTs with a **private signing key**. Resource server APIs verify with the corresponding **public key** fetched from a trusted key set, typically **JWKS**.

JWT headers may include **kid**:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "jwt-signing-2026-v2"
}
~~~

**kid** merely selects a key within the trusted issuer's key set. Resource servers must explicitly configure the issuer, permitted algorithms, and audience; never follow self-declared algorithms or key URLs inside a JWT to accept untrusted keys.

### Zero-Downtime Signing Key Rotation Sequence

1. Generate key pair v2, keeping the private key in KMS/HSM or an approved keystore.
2. **Publish public key v2** via JWKS alongside public key v1.
3. Have verifiers refresh JWKS or wait for caches to pick up v2; ensure zero **unknown kid** errors.
4. Switch the issuer to sign new JWTs with private key v2 and **`kid=v2`**.
5. Continue serving public key v1 so valid unexpired access tokens signed by v1 can still be verified.
6. After the last v1-signed token expires and verifiers synchronize, remove public key v1 per policy.

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant J as JWKS
    participant RS as Resource Server
    AS->>J: Publish v1 public key + v2 public key
    RS->>J: Refresh/observe v2
    AS->>AS: Start signing new JWTs with private key v2
    AS-->>RS: JWT kid=v2
    RS->>RS: Validate token with trusted v2 public key
    Note over AS,RS: Retain v1 public key for unexpired v1 JWTs
    AS->>J: Remove public key v1 once safe
~~~

How long v1 is retained must account for **maximum access token lifetime**, when the last token signed by v1 was issued, allowed clock skew, distribution lag, and verifier caching. For example, a 15-minute TTL does not mean you can drop public key v1 15 minutes after creating v2; measure from the **last token issued with v1**.

### When a Private Signing Key Is Compromised

If private key v1 is stolen, attackers can mint forged JWTs whose signatures verifiers will still accept. In that scenario, keeping v1 merely to avoid disruption is a major risk. Consider removing v1 from trusted keys immediately, forcing verifiers to flush caches, rotating keys, and handling active tokens, accepting potential disruption to valid v1-signed sessions.

**Distinction:** rotating the Authorization Server's signing key is **not** rotating an OAuth client's client secret. The two keys have different owners and blast radii.

## 7. Rotating `private_key_jwt`

With **`private_key_jwt`** in OAuth 2.0, the client sends a **client assertion JWT** signed with its private key to prove identity at the token endpoint. The Authorization Server verifies it using the registered public key.

Typical workflow:

1. The client generates key pair v2 without exporting the private key to logs or public files.
2. Register public key v2 at the Authorization Server; if supported, keep public key v1 during an overlap window.
3. The client emits new assertions signed by private key v2; verify **`iss`, `sub`, `aud`, `exp`, `jti`** match token endpoint requirements.
4. Call the token endpoint to confirm the new assertion is accepted.
5. Ensure all replicas have switched to signing with v2, then remove public key v1.

Client assertions must have **short lifetimes** and appropriate anti-replay protections. Never forward assertions through logs, message queues, or other APIs. If the provider does not support multiple keys, plan a synchronized cutover or register a new client where appropriate.

## 8. Rotating mTLS Certificates, Trust Bundles, and Token Binding

mTLS authenticates **both ends of a connection** using certificates and proof of private key possession. A workload may hold a certificate with a SAN identity (e.g., a SPIFFE ID URI SAN), a trust bundle, and automated renewal.

### Certificate Replacement Sequence

1. Authenticate the workload requesting a new certificate; issue key/cert v2 with appropriate SAN, lifetime, and Extended Key Usage.
2. If rotating the CA, distribute the **new trust anchor** to peers before switching to certs issued by the new CA.
3. Reload TLS material in the service or open fresh connections with v2; for long-lived connection pools/gRPC channels, proactively manage existing connections.
4. Peers verify chain, SAN, certificate usage, and **workload authorization policy**.
5. Once all new connections use v2, disable cert v1 and update trust bundles accordingly.

**Note:** Replacing keystore/certificate files on disk does not guarantee the JVM, proxy, or service mesh is using the new contents. TLS contexts may have been loaded at startup. Verify reloading behavior for your framework version and perform rolling restarts when needed.

### Certificate-Bound Access Tokens

OAuth 2.0 defines **certificate-bound access tokens** (RFC 8705). A token can contain binding metadata:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "payment-service",
  "aud": "orders-api",
  "scope": "orders.capture",
  "cnf": {
    "x5t#S256": "<sha256-thumbprint-client-certificate-v1>"
  }
}
~~~

This is illustrative JSON; real JWTs must be properly signed and fully validated.

When Payment Service rotates **client certificate v1 -> v2** while continuing to send an access token bound to **certificate v1**, the resource server must reject it because **`cnf.x5t#S256`** does not match the certificate on the active mTLS connection.

The fix is to **acquire a new access token bound to v2** and call the API over a connection using cert v2. Never disable **`cnf`** verification to make rotation “succeed”, as that undermines protection against stolen token reuse.

### TLS Termination at Gateways/Service Meshes

If a gateway terminates mTLS and passes identity context to a backend via headers, the backend should trust only headers generated by a trusted gateway **after verifying the client certificate**. The gateway must strip any client-supplied headers of the same name; the gateway -> backend link must be protected, and the backend must not be reachable via bypass network paths. Trusting **`X-Client-Cert`** or **`X-Service-Name`** self-supplied by Internet clients is an identity spoofing vulnerability.

## 9. How Does Refresh Token Rotation Differ from the Access Token Lifecycle?

In pure **`client_credentials`** service-to-service communication, clients normally receive access tokens and re-authenticate themselves when new tokens are needed. Never assume refresh tokens exist.

If a backend holds refresh tokens in user-delegated flows or other OAuth grants, the Authorization Server may enforce **refresh-token rotation**:

1. Client sends the current refresh token.
2. Authorization Server verifies it and issues a new access token plus a **new refresh token**.
3. The old refresh token is invalidated upon use.
4. Client persists the new refresh token **durably and atomically**.
5. If the old refresh token is reused, the Authorization Server may detect **reuse** and enforce policies locking the token family/session.

Two replicas using refresh token v1 concurrently can race: one receives v2 while the other reuses v1 and triggers reuse detection. Enforce **single-flight/locking per session**, atomic persistence, and recovery for network errors when the token endpoint rotated the token yet the response was lost.

### Do Not Conflate Concepts

- Acquiring a new access token because the old one is nearing expiry is **access token renewal**.
- Replacing an OAuth client secret is **client credential rotation**.
- Issuing the next refresh token and invalidating the prior one is **refresh-token rotation**.
- Replacing private signing keys/JWKS is **issuer signing key rotation**.

These activities can happen close in time yet must be monitored and tested under their respective mechanisms.

## 10. Spring Boot Configuration and Key Considerations

Example Payment Service registering an OAuth 2.0 client using **`client_credentials`**:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-client:
            provider: internal-idp
            client-id: payment-service
            client-secret: ${ORDERS_OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope: orders.capture
        provider:
          internal-idp:
            token-uri: https://auth.internal.example/oauth2/token
~~~

At runtime, **`ORDERS_OAUTH_CLIENT_SECRET`** should be supplied by a secret management system with RBAC, auditing, and secure injection. Never place real values in YAML, Git, Dockerfiles, CI logs, or exceptions.

**Key point during rotation:** updating a secret in the secret manager **does not automatically** reload values inside a running Java/Spring Boot process. If secrets are injected via environment variables at startup, perform a **rolling restart** or use an implemented and verified dynamic config refresh mechanism. After reloading, actively trigger a **new token request** to confirm v2 is actually in use; cached access tokens can keep API calls succeeding with old tokens and hide client secret failures.

### Decoupling Secret Reading from Business Logic

~~~java
// Illustrates architectural contract, not a complete OAuth client.
public interface ClientCredentialProvider {
    ClientCredentialSnapshot current();
}

public record ClientCredentialSnapshot(
        String clientId,
        char[] clientSecret,
        String versionId
) {}

// Flow at the token client layer:
// 1. Read a consistent snapshot from the provider.
// 2. Send token request over TLS using a trusted OAuth library.
// 3. Validate token response, cache per expires_in with safety margin.
// 4. When versionId changes, request a new token using the new snapshot.
// 5. Redact secret, Authorization header, and access token from logs.
// 6. Monitor invalid_client errors and token issuance by version ID.
~~~

This snippet illustrates architectural responsibilities. In practice, use the Spring Security OAuth2 Client version matching your project and tested runtime credential management. Using **`char[]`** does not automatically scrub every copy of a secret from the heap or library logs; still protect process access, crash dumps, swap files, and secret permissions.

### How Three Replicas Transition

| Phase | Replica A | Replica B | Replica C | Issuer Accepts |
|---|---|---|---|---|
| Before rotation | v1 | v1 | v1 | v1 |
| v2 provisioned | v1 | v1 | v1 | v1 + v2 |
| Canary | v2 | v1 | v1 | v1 + v2 |
| Rolling update | v2 | v2 | v2 | v1 + v2 |
| Revoked | v2 | v2 | v2 | v2 only |

Pay special attention to **scheduled jobs, rarely invoked workers, and DR/failover**, which may not surface errors until they need a fresh token. Proactively test token issuance across all such workload groups.

## 11. Actionable Rotation Runbook

### Phase A — Preflight

1. Identify credential v1, owner, issuer/provider, scope, audience, lifetime, storage locations, and dependent systems.
2. Confirm whether the provider accepts two versions concurrently; if not, design cutover or parallel registration.
3. Schedule the transition window, canary, rollback, monitoring metrics, and rollout abort thresholds.
4. Capture baseline rates for token endpoint errors, API 401/403s, TLS handshake failures, and instance health.
5. Ensure negative tests exist and zero secrets are recorded in operational tooling.

### Phase B — Create v2

1. Issue the new credential through an approved system.
2. Store v2 in the secret manager with enforced ACLs and auditing.
3. Configure verifiers to accept v2; for JWT signing keys, publish **public key v2** first.
4. Run canary smoke tests: OAuth client authentication, access token with right **aud/scope/exp**; mTLS verifies right peer/SAN.

### Phase C — Shift Traffic

1. Shift a subset of instances to v2, actively requesting new tokens or opening fresh mTLS connections.
2. Watch for `invalid_client`, `unknown kid`, 401/403, TLS errors, and latency.
3. Expand rollout to all instances/batch jobs/DR.
4. Confirm no essential workloads remain on v1.
5. For JWTs and certificate-bound tokens, account for token lifetimes, JWKS caches, connection lifetimes, and bindings.

### Phase D — Finalize

1. Disable v1 once transition criteria and safety policies are met.
2. Verify v1 fails while v2 succeeds; verify API authorization still behaves properly.
3. Remove v1 copies from storage, update metadata/audit records, and schedule the next rotation.
4. Document any gaps or incidents uncovered in the inventory.

**Rollback:** Before revoking v1, you may revert to v1 if it remains valid and uncompromised. After revocation, rollback normally requires issuing a new authorized credential. If the old credential was compromised, never restore v1 merely for convenience to recover availability.

## 12. Scheduled Credential Rotation vs. Compromised Credential Response

| Aspect | Scheduled Rotation | Suspected Credential Compromise |
|---|---|---|
| Goal | Limit credential age and maintain lifecycle hygiene | Immediately block attacker access |
| Overlap | Short overlap acceptable to avoid downtime | Minimize as much as possible; sometimes disable immediately |
| Old access tokens | May remain valid until `exp` per policy | Evaluate revocation/introspection/denylists or policy updates |
| Old JWT signing key | Retain verification public key until v1 tokens expire | May force verifiers to distrust old key immediately |
| Old mTLS cert | Rotate systematically per trust/connection plan | Cut permissions, revoke cert, or block identity/connection paths |
| Additional checks | Canary, rollout, availability | Audit logs, blast radius, token issuance, other co-exposed keys |

For example, if client secret v1 leaks in CI logs, creating v2 and revoking v1 is insufficient if the attacker still has read access to CI logs or the secret manager. You must fix the **leak source** and review previously issued access tokens. If the Authorization Server's private signing key is compromised, rotating an OAuth client secret alone will not stop forged JWTs.

## 13. Monitoring and Fault Diagnosis

| Symptom | Cause to Investigate |
|---|---|
| Token endpoint reports **`invalid_client`** | Secret v1 disabled, ID/secret mismatch, `private_key_jwt` wrong key/audience |
| API reports **401** | Invalid/expired access token, wrong issuer/audience, revoked, bad signature |
| API reports **403** | Caller authenticated but lacks scope/role or violates resource authorization |
| **`unknown kid`** | JWKS verifier hasn't fetched new public key or issuer/key config mismatch |
| **`signature verification failed`** | Wrong signing key, wrong issuer, or tampered token |
| **`TLS handshake failed`** | Missing client cert, wrong CA/SAN/EKU, expired cert, private key mismatch |
| mTLS succeeds but token is rejected | Token may be bound to another cert, wrong audience, or missing scope |
| Secret store updated yet app still fails | JVM/process hasn't reloaded config, or missed replica/job |
| Refresh token rotation triggers reuse error | Two replicas refreshed concurrently or client failed to persist new refresh token |

Causes cannot be inferred from HTTP status codes alone. TLS handshake failures occur **before HTTP**, so there may be no 401/403 at all. Use trace IDs, deployment versions, rotation timestamps, and secret-free events to verify.

### Common Operational Mistakes

- Creating secret v2 without **confirming applications actually loaded and used v2**.
- Deleting client secret v1 before cronjobs/DR switch over.
- Signing JWTs with key v2 before verifiers refresh JWKS.
- Removing public key v1 while valid v1-signed JWTs are still active.
- Replacing certificates while connection pools keep reusing old TLS sessions.
- Rotating an mTLS cert while continuing to send certificate-bound tokens tied to the prior cert.
- Enabling HTTP header logging on the token endpoint, inadvertently recording client secrets or access tokens.
- Disabling hostname/certificate verification or token-binding checks to “fix” rotation errors.
- Failing to distinguish compromised credentials from credentials simply due for scheduled rotation.

## 14. Practical Scenarios

### Scenario A — Secret Rotated, Yet Only Some Replicas Fail

Payment Service runs 12 replicas. v2 is saved in the secret manager, yet only 8 replicas were restarted. Once v1 is revoked, the 4 older replicas send token requests with v1 and receive **`invalid_client`**. During the first few minutes, APIs still succeed using cached tokens.

**Analysis:** The bug lies in rollout and per-instance version verification. Fix by verifying v2 loading, completing the rolling update, forcing token-issuance checks, and revoking only after confirming scheduled jobs/DR too.

### Scenario B — Valid JWT Rejected After Key Rotation

The Authorization Server begins signing with v2, while several resource servers still hold a cached JWKS containing only v1. Tokens with **`kid=v2`** fail with **`unknown kid`**.

**Analysis:** Publish public key v2 early, wait for verifiers to synchronize or support reliable key refresh before switching signing keys. Never disable JWT verification.

### Scenario C — New mTLS Cert, Old Token

Payment Service uses cert v2 successfully during the TLS handshake, yet sends a bearer access token with **`cnf.x5t#S256`** matching cert v1. Order Service rejects it.

**Analysis:** Issue a new token bound to cert v2 and send it over a connection using cert v2. That mismatch rejection is the security control working as designed.

### Scenario D — Client Secret Compromised, Yet JWTs Still Call APIs

Client secret v1 has been disabled. However, a properly signed, unexpired JWT access token issued earlier is still accepted by the API's offline validator.

**Analysis:** Client credential rotation and token revocation are independent. Apply token lifetime policies, denylists/introspection, or sender-constrained mechanisms alongside matching incident response.

## 15. Pre-Completion Testing Matrix

| Test Scenario | Expected Result |
|---|---|
| v2 requests access token at token endpoint | Succeeds with granted permissions, audience, and expiry |
| v1 requests new token **after revocation** | Rejected |
| Wrong secret or client assertion signed by unregistered key | Cannot authenticate OAuth client |
| Access token with wrong issuer/audience/exp | Resource server rejects |
| New JWT with **`kid=v2`** | Verified by all target verifiers |
| Unexpired v1 JWT during scheduled overlap | Verified per defined policy |
| mTLS cert v2 with exact SAN | TLS handshake succeeds |
| Certificate from untrusted CA or hostname mismatch | TLS client/server validation rejects |
| Client holds valid cert but insufficient permissions | Authorization rejects; does not rely on TLS alone |
| Token bound to cert v1 sent with cert v2 | Rejected due to **`cnf`** mismatch |
| Low-traffic replicas, batch jobs, DR | Actively acquire new tokens/open new connections with v2 successfully |
| Old refresh token reused after rotation | Reuse detection and defined policy enforced |
| Logging/tracing on failure | Contains no client secrets, private keys, or bearer/refresh tokens |
| Rollback/cutover when a replica restarts mid-flight | Uses a consistent versioned credential |

### Final Checklist

- Have you distinguished client secrets, API keys, signing keys, mTLS certs, access tokens, and refresh tokens?
- Does credential v2 carry the right **scope**, **audience**, workload identity, SAN, and lifetime?
- Have all replicas, workers, infrequent jobs, and failover paths been tested with v2?
- For JWTs: did the new public key reach verifiers before signing with the new key, and is the old key retained long enough for valid tokens to expire?
- For certificate-bound tokens: were tokens re-issued for the new certificate?
- For refresh-token rotation: are refreshes synchronized and new tokens persisted atomically?
- Have you verified v1 fails after revocation while v2 keeps working?
- Does the compromised-credential procedure evaluate already-issued tokens, audits, and leak sources?
- Do metrics and logs support investigation without inadvertently disclosing credentials?

## 16. Summary

**Credential rotation** in service-to-service systems is a coordinated workflow across **issuers**, **consuming workloads**, and **verifiers**—encompassing provisioning new credentials, secure distribution, monitored cutover, and revoking old versions. Overlap windows and revocation behavior vary by credential type.

OAuth client secrets authenticate clients to obtain tokens; JWT signing keys attest that tokens came from the issuer; access tokens carry permissions to resource APIs; refresh tokens (when issued) have dedicated rotation and reuse-detection mechanisms; mTLS certificates authenticate connection peers. Never conflate them or assume rotating one secret invalidates every access token.

Rotation is complete only when **all dependents actively use the new credential**, **old credentials are disabled per policy**, and the system continues enforcing **claims, issuer, audience, scope, workload identity, authorization, and defenses against stolen token reuse**.
