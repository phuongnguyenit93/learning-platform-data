# Post-Incident Token Revocation

## Learning Objectives

After this lesson, you can:

- Identify which credentials and authorization states must be revoked when a token is leaked, stolen, or misused.
- Distinguish revocation capabilities for JWT access tokens, opaque tokens, refresh tokens, sessions, client credentials, and signing keys.
- Plan a controlled response sequence: scoping, blocking new issuance, revoking, propagating revocation state, and verifying.
- Differentiate responses for a single leaked token, leaked refresh token, leaked client secret, and leaked signing key.
- Preserve forensic evidence, minimize service disruption, and document operational decisions.

## 1. What Is Post-Incident Revocation?

When a token leak or unauthorized use is detected, operations teams must ensure that credential can no longer grant access within the required scope and timeframe. This work is commonly called **token revocation**. However, a token incident rarely involves only a single token string. The token may have been used to mint other tokens, establish sessions, authorize clients, or access multiple resource servers.

For example:

~~~text
Leaked refresh token
       |
       v
Access tokens re-issued repeatedly
       |
       +------> Orders API
       |
       +------> Billing API
       |
       +------> Files API
~~~

Simply deleting a refresh token from a user's browser does not revoke already-issued access tokens. Revoking a single access token likewise does not stop a leaked refresh token from requesting new tokens. Responders must identify the **credential scope**, **relationships among grants/tokens**, **affected resources**, and **token validation mechanisms at each service**.

Token revocation is part of incident response. It must be coordinated across signing keys, client secrets, sessions, access permissions, caches, gateways, workloads, and dependent systems.

## 2. Start with Incident Triage

Before choosing revocation actions, determine what kind of information leaked and the impact scope. Not every incident requires rotating system-wide signing keys; conversely, if a private signing key genuinely leaked, revoking a single JWT is insufficient.

| Incident Indicator | Primary Risk | Actions to Consider |
| --- | --- | --- |
| Single access token leaked | Token replayed until expiration or blocked | Revoke token if stateful; denylist by token ID/hash; block at resource servers |
| Refresh token leaked | Attacker can keep obtaining access tokens | Revoke refresh token/family, sessions, and related grants; require re-authentication |
| Client secret leaked | Attacker can impersonate confidential client | Disable/rotate secret, audit client grants and issued tokens |
| Signing private key leaked | Attacker can forge arbitrary tokens | Stop trusting key, remove from JWKS/trust stores, rotate key, and flush caches |
| Opaque token leaked | Token may still be active in token store | Revoke at authorization server, verify introspection returns inactive |
| Device or session compromised | Multiple tokens/cookies may be exposed | Revoke session, refresh family, device grants, and related tokens |
| Workload credential leaked | Other services may be called on behalf of workload | Disable workload credential, block token issuance, and audit service-to-service grants |

Collect minimal triage details: detection time, issuer, subject/client, token type, audience/resource, safe token ID or fingerprint, tenant scope, expiration, where the token appeared, and observed anomalous activity. Never ask reporters to paste raw bearer tokens into tickets, chat, or email.

## 3. Revocation Models by Credential Type

### 3.1 Opaque Access Token

Opaque tokens typically carry state at the authorization server. Upon receiving a revocation request, the authorization server marks the token inactive or deletes the record according to its storage model. Resource servers check state using introspection or another trusted lookup mechanism.

After revocation:

- Introspection must return `active=false` for the revoked token.
- Resource servers must reject the token upon receiving an inactive status.
- Introspection caches and authorization caches must be invalidated or expire within a controlled window.
- Copies of the token on clients, gateways, and workers should be cleared from their respective storage.

If a resource server caches `active=true` results for 5 minutes, the token may still be accepted during that cache window. Cache duration is therefore part of **revocation latency** and must be accounted for in runbooks.

### 3.2 Refresh Token

Refresh tokens are often the most critical credential in an incident because they can continue minting access tokens. Revocation must identify:

- The specific leaked token.
- The token family if the system uses rotation.
- The session/grant that created the token family.
- Devices or clients associated with the subject.
- Access tokens already issued from that refresh token.

With refresh token rotation, if the authorization server detects an old token reused after rotation, it can revoke the token family per policy. When an incident confirms a refresh token leaked, disable not only the old token copy but the entire related branch so an attacker cannot keep using descendant tokens.

RFC 7009 defines the OAuth 2.0 Token Revocation endpoint. When revoking a refresh token, the authorization server may also revoke related tokens per policy and implementation; clients should not assume all issued access tokens are invalidated instantaneously unless the server guarantees it.

### 3.3 JWT Access Token

JWT access tokens are commonly verified locally by signature and claims. If a resource server checks only signature, issuer, audience, and expiration, it will not know the token was just revoked.

Approaches to enable early revocation include:

1. **Denylist/token status:** resource servers check a token ID like `jti` or token fingerprint against centralized revocation state.
2. **Introspection/stateful validation:** resource servers query the authorization server or a status service before accepting a token.
3. **Short lifetime:** limit how long a token remains valid when instant revocation is unavailable.
4. **Issuer/key-level block:** block an issuer or signing key when an incident affects all tokens signed by that key.

No client-side JWT deletion operation can invalidate every copy of a JWT. Without a denylist, introspection, or trust/key changes, self-contained tokens may continue to be accepted until `exp`.

### 3.4 Compromised Signing Key

This is more severe than a single token leak. An attacker can forge JWTs with arbitrary claims and sign them using the leaked private key. Required steps:

- Stop issuing tokens with the affected key.
- Mark the compromised key ID (`kid`) in the key management system.
- Remove the key from JWKS/trust sets under the emergency plan and distribute the update to resource servers.
- Generate a new key in KMS/HSM or an appropriately protected environment; never reuse a leaked private key.
- Verify verifiers have refreshed JWKS caches and reject tokens signed with the old key.
- Identify legitimate tokens issued prior to the incident and potential forged tokens created during the exposure window.

During routine key rotation, old keys may be kept during an overlap window to verify unexpired old tokens. **When a private key is compromised, overlap may allow forged tokens to continue being accepted.** The decision to remove the key must weigh incident severity, outage impact, and system scope, and must be communicated to all verifiers.

### 3.5 Client Secrets, Certificates, and Workload Credentials

If a client secret leaks, disable or rotate the secret at the authorization server/secret manager; audit which grants the client can use and revoke tokens/grants issued through that client. With mTLS, evaluate the certificate/private key and access token bindings. If workloads use cloud identity or service account credentials, disable the corresponding credential and audit descendant tokens.

Do not update a secret in just one place. Replicas, workers, sidecars, CI variables, secret caches, and older deployments may still hold the old credential. Verify rollout completion and confirm the old credential is rejected.

## 4. Ordered Response Procedure

A practical runbook can follow these steps:

~~~mermaid
flowchart TD
    A["Detect leaked token/credential"] --> B["Classify credential type and scope"]
    B --> C["Scope subject, client, tenant, audience"]
    C --> D["Block new issuance and revoke grants/sessions"]
    D --> E["Revoke tokens, families, or keys per scope"]
    E --> F["Propagate denylist/JWKS/cache invalidation"]
    F --> G["Verify old tokens rejected at resources"]
    G --> H["Monitor replay and anomalous token issuance"]
    H --> I["Preserve evidence, recover, and close incident"]
~~~

### Step 1: Confirm and Scope

Identify token type, issuer, subject/client, audience, tenant, issuance time, and expiration. Search for anomalous requests by token ID/fingerprint, subject, client, source network, and resource. If only one specific token leaked, scope to that token and its descendants. If a signing key or client credential leaked, expand the scope to all potentially affected tokens/grants.

### Step 2: Prevent New Issuance

Depending on incident type, disable the client, block refresh grants, pause token issuance for the subject/client, or stop signing with the compromised key. This step is critical to prevent the attacker from minting additional tokens while operations teams revoke existing ones.

Do not lock down the entire authorization server if only one credential is affected and can be cleanly isolated. However, if the blast radius of a leaked signing key is not yet determined, broader blocking measures may be needed to reduce risk.

### Step 3: Revoke Tokens and Related Permissions

Revoke refresh token families, sessions, authorization grants, opaque tokens, and related credentials. For JWTs, update denylists or validation state; if a key leaked, execute emergency key rotation and block the old key. Also evaluate tokens issued for service-to-service calls or delegated actors.

### Step 4: Propagate Changes

Push revocation state to authorization servers, resource servers, API gateways, introspection caches, JWKS caches, edge nodes, background workers, and services holding tokens. Define propagation SLAs; any node that has not received the update can still accept old credentials.

### Step 5: Verify Rejection

Retry with revoked tokens against every relevant resource server type. Verify access tokens can no longer access resources, refresh tokens cannot obtain new tokens, opaque tokens report inactive, JWTs hit the denylist, or verifiers reject the old key. Test both cache hits and cache misses across multiple replicas and deployment regions.

### Step 6: Monitor Post-Revocation

Monitor for replay attempts, anomalous token issuance, refresh reuse, client authentication failures, requests rejected by token ID/key ID, and nodes still holding stale configurations. If an attacker keeps trying old tokens, preserve logs/telemetry for investigation and update incident scope.

## 5. Action Decision Table by Scenario

| Scenario | Primary Action | Mandatory Verification |
| --- | --- | --- |
| Single opaque access token leaked | Revoke token record | Introspection returns inactive; API returns 401 |
| Single JWT leaked, key intact | Denylist by `jti`/fingerprint if available; consider revoking session/grant | All relevant verifiers reject the token |
| Refresh token leaked | Revoke token family, session/grant, and descendant access tokens where possible | Refresh fails; descendant tokens lose access per policy |
| Client secret leaked | Disable/rotate client credential, block grants, review client-issued tokens | Old secret fails auth; affected tokens/grants blocked |
| Signing private key leaked | Stop signing, remove key, issue new key, refresh trust caches | Forged/old tokens signed by compromised key are rejected |
| Workload credential leaked | Disable workload identity/secret/certificate and revoke grants | Service-to-service requests with old credential are rejected |
| Session/device compromised | Revoke session/device grant and refresh family | Old cookies/sessions and related tokens no longer work |

## 6. Building a Denylist for JWTs

If the architecture requires revoking JWTs before `exp`, resource servers need a checkable state signal. One option is a denylist keyed by issuer and `jti`:

~~~text
key = revoked:<issuer-id>:<jti>
value = incident-id
ttl = exp - now + clock-skew
~~~

The denylist TTL should cover at least until the token is no longer accepted, accounting for verifier clock skew. Once the token expires, the record can be evicted automatically. If no reliable `jti` exists, use a fingerprint/hash of the verified token; avoid storing raw bearer tokens in the denylist store.

Considerations:

- Extract `jti` from the JWT only after signature and claims have been verified.
- Combine issuer with `jti` because IDs may not be unique across issuers.
- Allow only authorized operational systems to write to the denylist; clients must not be able to mark arbitrary tokens revoked.
- Distribute the denylist to all verifiers or use a state store with appropriate consistency guarantees.
- Define behavior when the denylist store is unavailable: fail closed for sensitive resources or apply a clearly evaluated fallback policy.
- Apply rate limits and monitoring so the denylist cannot be abused as a memory-exhaustion vector.

Pseudocode example:

~~~java
boolean accept(VerifiedJwt token) {
    if (token.isExpired(clock.instant(), allowedClockSkew)) {
        return false;
    }

    String revocationKey =
            token.issuer() + ":" + token.jwtId();

    if (revocationStore.isRevoked(revocationKey)) {
        return false;
    }

    return true;
}
~~~

Here `VerifiedJwt` is a type constructed only after the JWT library has verified signature, issuer, audience, expiration, and other policies. Never pass a merely decoded payload into a denylist check and treat it as a trusted token.

## 7. Controlling Revocation Latency

**Revocation latency** is the time from when the system records a revocation until every policy enforcement point rejects the token. Latency can stem from:

- Introspection caches or authorization-result caches.
- JWKS caches at resource servers.
- Slow event buses or dropped events.
- Unsynchronized state across replicas.
- Workers/sidecars holding old credentials in memory.
- Clients continuing to send revoked tokens.

Set explicit targets based on sensitivity. For example, a payment system may require revocation propagation within seconds, whereas a lower-sensitivity internal environment may tolerate a longer window. This is a design SLA; there is no single universal number for all systems.

Metrics to track:

| Metric | Meaning |
| --- | --- |
| `revocation_requested_at` | Timestamp when operation started |
| `revocation_committed_at` | Timestamp when authorization server persisted revocation state |
| `last_verifier_ack_at` | Timestamp when the last verifier confirmed the update |
| `revocation_propagation_seconds` | State distribution duration |
| `post_revoke_accept_count` | Count of revoked tokens still accepted |
| `revocation_failure_count` | Count of failed revocation or verification operations |

If `post_revoke_accept_count` exceeds 0 past the SLA, the incident is not fully contained. Identify which verifiers still accept the token and block or update those nodes.

## 8. Evidence, Auditing, and Protecting Forensic Data

Record operational events with minimal data:

- Incident ID and acting operator/team.
- Identified subject/client/tenant/issuer.
- Token ID or safe fingerprint, key ID, and credential type.
- Revocation request timestamp, completion timestamp, and confirming verifiers.
- Result of each action, errors, retries, and approved exceptions.
- Resource servers tested against the token post-revocation.

Never write raw access tokens, refresh tokens, Authorization headers, client secrets, private keys, or session cookies into logs. Logs must have appropriate access control, retention, and integrity protection. If evidence of a leaked token must be preserved, store fingerprints and safe metadata per evidence-handling procedures without distributing real credentials through ticketing systems.

Do not delete security logs or audit trails during incident cleanup. Revoking credentials and preserving forensic evidence are separate responsibilities.

## 9. Runbook Example: Stolen Refresh Token

Suppose a refresh token for `user-42` in Tenant A appears in an untrusted system's logs. The authorization server uses refresh token rotation and issues JWT access tokens for the Orders API and Billing API.

**Scoping**

- Identify subject `user-42`, `tenant-a`, client ID, token family, and exposure timestamp.
- Use token family ID or safe fingerprint to locate refresh events.
- Identify descendant access tokens, audiences, `jti` values, and resource servers called.

**Containment**

- Revoke the refresh token family and related sessions/grants.
- If token reuse is detected, enforce reuse detection policy and preserve audit events.
- Prevent the client from using old refresh tokens to obtain new access tokens.
- Place descendant access JWTs onto the denylist if supported; otherwise assess remaining TTLs and blocking controls at gateways/resource servers.

**Verification**

- Retry refresh with the old token: must fail.
- Retry refresh with the latest token in the revoked family: must fail.
- Call Orders API and Billing API with descendant access tokens: must be rejected per deployed revocation controls.
- Verify all replicas and caches have received the revocation state.

**Recovery**

- Require the user to re-authenticate per policy and inspect device/session health.
- Issue new tokens only after credential compromise has been remediated.
- Monitor refresh reuse, anomalous logins, and rejected requests during the post-incident watch window.

## 10. Common Mistakes

1. **Deleting tokens only on the client:** copies held by attackers or in token stores still exist.
2. **Revoking only the refresh token:** already-issued access tokens may continue working until `exp` without blocking mechanisms.
3. **Assuming JWTs are always instantly revocable:** stateless verifiers do not automatically know revocation state.
4. **Deleting a private key while leaving public key caches intact:** verifiers can still accept tokens signed by the old key.
5. **Performing normal key rotation when a private key leaked:** overlap can let attackers keep signing forged tokens.
6. **Failing to check descendant tokens:** exchanged or downstream-issued tokens may remain valid.
7. **Updating only one replica:** nodes missing denylist/JWKS updates can still accept tokens.
8. **Pasting raw tokens into tickets/logs:** incident response inadvertently creates new credential leaks.
9. **Not measuring revocation latency:** operators do not know when all resource servers have updated.
10. **Closing the incident when the revoke API returns 200:** does not prove tokens are actually rejected at enforcement points.

## 11. Incident Closure Checklist

- [ ] Token/credential type, issuer, subject/client, audience, and tenant scope identified.
- [ ] Compromised credential blocked from issuing additional tokens or sessions.
- [ ] Related refresh families, sessions, grants, and opaque tokens revoked.
- [ ] JWTs blocked via denylist/stateful checks, or remaining lifetime and compensating controls explicitly documented.
- [ ] If a signing key leaked, signing halted, key replaced, old key removed, and JWKS/verifier caches flushed.
- [ ] Client secrets, certificates, or workload credentials rotated/disabled if affected.
- [ ] Old tokens verified rejected across all relevant resource servers.
- [ ] Confirmed no caches/replicas/workers still hold stale state.
- [ ] Revocation latency within SLA and zero post-revoke acceptances.
- [ ] Audit evidence stored securely without raw tokens or private keys.
- [ ] Post-containment monitoring active for replay, refresh reuse, and anomalous issuance.
- [ ] Root cause, impact scope, and preventive actions documented.

## Key Takeaway

**Post-incident revocation must block both the ability to use current tokens and the ability to mint new tokens from compromised credentials.** Opaque tokens are typically revoked at the token store; refresh tokens require evaluating the whole family and session; stateless JWTs need a denylist, introspection, key-level blocks, or waiting out expiration per policy; leaked signing keys require emergency rotation and trust update distribution. Close the incident only after verifying all relevant verifiers reject affected credentials and revocation latency meets operational targets.

### References

- IETF RFC 7009 — OAuth 2.0 Token Revocation: https://www.rfc-editor.org/rfc/rfc7009
- IETF RFC 7662 — OAuth 2.0 Token Introspection: https://www.rfc-editor.org/rfc/rfc7662
- IETF RFC 7517 — JSON Web Key (JWK), JWKS, and key identifiers: https://www.rfc-editor.org/rfc/rfc7517
- IETF RFC 7519 — JSON Web Token (JWT), claims such as `iss`, `aud`, `exp`, `jti`: https://www.rfc-editor.org/rfc/rfc7519
- IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security: https://www.rfc-editor.org/rfc/rfc9700
- OWASP Session Management Cheat Sheet — session invalidation and lifecycle: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
