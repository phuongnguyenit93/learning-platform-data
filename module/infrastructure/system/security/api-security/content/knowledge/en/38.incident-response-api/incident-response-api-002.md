# Revoking Credentials and Rotating Signing Keys

## 1. Why Must Credentials Be Revoked and Signing Keys Rotated?

Credentials are the proof an API uses to identify a caller or verify a message. API keys, access tokens, refresh tokens, session cookies, client certificates, and signing keys can all become entry points if exposed, misused, or no longer authorized for trust.

When a credential is exposed, removing the secret from one file or changing a password on one system does not guarantee the attacker is blocked. The credential may be used across multiple services, caches, jobs, devices, or deployment regions. A signed JWT can continue to be accepted until expiration if the resource server only checks its signature and claims. An API key may remain valid on nodes that have not received the revocation state. A refresh token can mint new access tokens if the token family has not been revoked.

Common scenarios:

- An API key appears in a repository, log, CI output, or ticket.
- An access token is extracted from a browser, device, log, or memory dump.
- A refresh token is stolen and used to maintain access.
- A service account or client secret is exposed in a pipeline or deployment.
- A private signing key is accessed without authorization.
- A workload certificate is exposed or nearing expiration.
- An employee, vendor, or integration is no longer authorized for access.
- An old credential is still used after a migration or sunset completes.

Within the scope of **SECURITY_API_SECURITY**, revoking credentials and rotating signing keys protect APIs by principal, client, tenant, token issuer, and business flow. The goal is to cut off access in a controlled manner, limit the time an attacker can continue using the credential, restore the trust chain, and prove every consumer has transitioned to the new credential.

After this lesson, learners can:

1. Distinguish credential revocation from signing-key rotation.
2. Identify which credentials need revocation and their blast radius.
3. Revoke API keys, OAuth tokens, sessions, service accounts, and mTLS certificates.
4. Understand the revocation limitations of self-contained JWTs.
5. Rotate signing keys on schedule and during compromise incidents.
6. Manage `kid`, JWKS, caches, and safe overlap periods.
7. Verify that revocation/rotation has propagated to all enforcement points.
8. Write runbooks, audit evidence, and credential lifecycle tests.

## 2. Distinguishing Credentials, Tokens, and Signing Keys

These concepts are related but not interchangeable.

| Component | Role | Incident Action |
|---|---|---|
| API key | Identifies a client/integration and may carry quota/scope | Revoke the specific key, issue a new key, inspect usage |
| Access token | Grants access to resources within lifetime and scope | Revoke/introspect/denylist or wait for expiry per design |
| Refresh token | Issues new access tokens | Revoke the token or entire token family/session |
| Session cookie | References an authenticated session | Invalidate the session server-side and clear client-side cookies |
| Client secret | Authenticates an OAuth client with the authorization server | Rotate secret, invalidate old secret, and inspect client usage |
| mTLS certificate | Authenticates a workload/client at the TLS layer | Revoke certificate/trust mapping and issue a new certificate |
| Signing key | Signs JWTs or messages so verifiers confirm origin | Stop signing with old key, switch to new key, update verifier trust |
| Encryption key | Encrypts/decrypts data | Rotate/re-wrap per key management process; do not confuse with signing key |

### 2.1. Revoking a Credential

Revocation changes the trust state of a credential or identity. After the effective timestamp, new requests using that credential must be rejected at all relevant enforcement points.

### 2.2. Rotating a Credential

Rotation replaces an old credential with a new one. The workflow typically involves creating a new credential, distributing it to consumers, confirming consumers have switched, and then revoking the old credential.

Not every incident can afford an overlap period. If the old secret was compromised, an overlap period can create additional opportunity for an attacker.

### 2.3. Rotating a Signing Key

Signing-key rotation replaces the key used to sign tokens/messages. With asymmetric signing, the issuer holds the private key to sign while resource servers use the public key to verify. Verifiers must receive the new public key before tokens signed with the new key appear.

Signing-key rotation has a broader impact than an individual API key: a single key can sign tokens for many clients, users, tenants, or services.

### 2.4. Signing Keys Are Not TLS Certificates

TLS certificates protect the transport channel and authenticate endpoints at the TLS layer. JWT signing keys verify tokens at the application layer. Replacing a TLS certificate does not automatically revoke JWTs; rotating a JWT signing key does not replace a TLS certificate.

Maintain separate inventories and runbooks for each key type.

## 3. When Is Revocation or Rotation Required?

Common triggers:

- A secret, token, or private key is exposed or suspected exposed.
- A credential appears in a public repository, artifact, or log.
- A principal or service account is compromised.
- An employee/vendor departs the organization or an integration ends.
- A credential expires, exceeds its scope, or loses its owner.
- A signing key shows signs of unauthorized access.
- A cryptographic algorithm or key size no longer meets policy.
- Scheduled periodic rotation.
- Token replay, refresh-token reuse, or anomalous client behavior is detected.
- Tenant, issuer, environment, or trust boundary changes.

### 3.1. Urgency Levels

| Level | Example | Response |
|---|---|---|
| Routine | Scheduled rotation, owner has prepared consumers | Create new key, switch consumers, revoke old key as planned |
| Elevated | Credential shared in wrong place without evidence of misuse | Verify exposure, restrict scope, rotate early, and monitor |
| Emergency | Private signing key/API key/token confirmed compromised | Block old credential/key immediately per incident plan, rotate, invalidate caches, investigate usage |
| Administrative | User/service account/vendor no longer authorized | Revoke per offboarding and audit, check related credentials |

Do not delay containment when evidence shows a key is actively used by an attacker merely to preserve a convenient migration overlap.

### 3.2. Scope Assessment Before Action

Determine:

- Which credential ID or `kid` is involved?
- Which principal, client, tenant, or service owns the credential?
- Which APIs, audiences, scopes, and resources accept it?
- How many instances/regions/clusters validate the credential?
- Is the credential cached at gateways, sidecars, SDKs, or services?
- Were tokens/sessions issued from that credential?
- Are any key backups or replicas also affected?
- Which consumers depend on the current credential?

When full scope is not yet clear, prioritize containment measures that narrow the blast radius and expand gradually based on evidence. Do not automatically revoke an entire tenant or issuer if an individual key can be safely isolated.

## 4. Inventory and Ownership Before Revocation

A credential cannot be reliably revoked if the system does not know where it exists and who owns it.

A credential inventory should contain:

- Non-secret credential ID.
- Credential type.
- Principal/client/service account owner.
- Tenant or environment.
- Allowed issuer, audience, scope, and routes.
- Created-at, expiry, and last-used-at timestamps.
- Status: active, pending rotation, revoked, or expired.
- Key version or `kid`.
- Consuming services/clients.
- Storage/secret manager reference.
- Revocation mechanism and propagation SLA.
- Approver/owner and review schedule.

Never place raw secrets, private keys, bearer tokens, or refresh tokens into the inventory.

### 4.1. Key Identifiers Must Be Non-Secret

API keys should typically have a separate public identifier and secret. The `key_id` is used to look up the record; the secret proves possession. In logs/audits, record the `key_id` or a pseudonymized reference, never the secret.

The JWT header `kid` is also only an identifier to select a public key from a trusted key set; it is not proof of a trusted key and must not be used to access arbitrary files or paths.

### 4.2. Tracking Last-Used-At

Last-used-at helps locate active consumers and detect continued use of old credentials. Timestamps must come from trusted enforcement points with synchronized clocks, not self-reported by clients.

Do not assume a credential with no recent usage is safe to delete immediately: it could belong to a monthly/quarterly batch job or a disaster recovery path. Confirm with the owner before routine revocation.

### 4.3. Searching Usage Across the Entire Trust Boundary

Check gateways, API services, authorization servers, secret manager audits, CI/CD, workloads, job schedulers, mobile/backend clients, and integration logs. A credential may be used over a private endpoint not captured on public dashboards.

## 5. Revoking an API Key

API keys are often used for machine-to-machine integrations, partner APIs, or service clients. Because keys can be long-lived and stored across many consumers, revocation must be designed in from the start.

### 5.1. Key Record Design

An illustrative record:

```json
{
  "keyId": "key_7f31",
  "ownerClientId": "billing-worker",
  "tenantId": "tenant-a",
  "environment": "production",
  "secretHash": "one-way-verifier",
  "scopes": ["invoice.read"],
  "createdAt": "2026-10-01T00:00:00Z",
  "expiresAt": "2027-01-01T00:00:00Z",
  "status": "ACTIVE",
  "lastUsedAt": "2026-11-18T10:00:00Z"
}
```

This schema is illustrative; the secret hash/verifier must be generated and stored using a design appropriate for the key's entropy. API keys should have high entropy, show the secret only once upon issuance, and never store the raw secret for retrieval.

### 5.2. Revoking a Specific Key

When revoking:

1. Verify the key ID and owner.
2. Record the incident/change reference and operator.
3. Transition the key status to revoked in the central management source.
4. Emit invalidation events to gateway/service caches if present.
5. Ensure every node rejects that key.
6. Issue a new key via the secret manager for legitimate consumers.
7. Verify consumers have switched to the new key.
8. Monitor any attempts to use the old key.

Do not simply delete the record from the database if caches or replicas can still validate the key.

### 5.3. Revoke vs. Delete

Retain a tombstone/revocation record long enough for all verifiers to know the key was revoked. Deleting the record immediately can cause stale caches or replicas to fail to distinguish a nonexistent key from unsynchronized data.

Tombstone retention should follow the threat model, audit policy, and cache lifecycle. Do not store secrets in tombstones.

### 5.4. Key Rotation with Overlap

During routine rotation:

- Create a new key with a new key ID.
- Deliver the new secret to consumers over a protected channel.
- Allow both keys to operate during a defined overlap window.
- Monitor usage of both the new and old keys.
- Confirm all legitimate consumers have migrated.
- Revoke the old key.
- Remove the old secret from distribution locations per lifecycle.
- Store audit evidence.

Overlap must have a deadline and an owner. Never leave two keys active indefinitely.

### 5.5. Emergency Revoke

If the old key is exposed:

- Mark it revoked immediately.
- Invalidate caches and check all regions.
- Do not maintain overlap just to avoid updating consumers.
- Issue a new key to verified consumers.
- Restrict scope/quota during recovery if appropriate.
- Monitor rejected requests using the old key.
- Inspect successful requests prior to revocation to assess data exposure.

## 6. OAuth Access Tokens and Refresh Tokens

OAuth has multiple token types with different lifetimes and semantics.

### 6.1. Access Token

Access tokens grant resource access within specified scopes, audiences, and lifetimes. Tokens can be opaque reference tokens or self-contained JWTs.

- Opaque tokens are typically checked by resource servers via introspection or an equivalent lookup mechanism.
- JWTs can be verified offline via signatures and claims without necessarily calling the authorization server on every request.

This difference directly affects revocation speed and reliability.

### 6.2. Refresh Token

Refresh tokens are used to issue new access tokens. If a refresh token is stolen, an attacker can maintain access after the current access token expires.

Use refresh-token rotation if the authorization server supports it: on each successful refresh, the old token is invalidated and a new token is issued. Detecting reuse of an old token can signal token theft; revoke the related token family/session per policy.

### 6.3. Standard Token Revocation

OAuth Token Revocation (RFC 7009) defines an endpoint for clients to request token revocation. The authorization server must identify the token type and related scope, such as an access token or refresh token. Endpoint responses typically do not disclose whether a token existed to avoid an oracle.

Some authorization servers automatically invalidate related access tokens when a refresh token is revoked; exact behavior depends on implementation and token model. Read the provider contract and test in practice—never assume all token families are automatically revoked.

### 6.4. Revoking a Refresh Token Family

When a refresh token is compromised or reuse detection triggers:

- Revoke the suspected token.
- Revoke the related token family/session if semantics allow.
- Require re-authentication.
- Check access tokens issued from that family.
- Notify clients/devices via the appropriate flow.
- Investigate IPs/devices/sessions and API operations performed.

Do not revoke all sessions for a user if only one device is compromised, unless evidence or policy requires it.

## 7. Revocation Limitations of Self-Contained JWTs

Self-contained JWTs contain claims and a signature. Resource servers can verify tokens without querying the authorization server. This reduces latency and increases independence, but creates a trade-off: an issued JWT typically remains valid until `exp` as long as its signature and claims remain valid.

### 7.1. Changing Keys Does Not Always Properly Revoke Tokens

If an issuer has multiple signing keys and verifiers still trust the old public key, tokens signed with the old key remain accepted. Having the issuer stop signing with the old key does not automatically invalidate already-issued tokens.

If the old key is compromised, an attacker can mint new JWTs with valid signatures using the exposed private key. Waiting for token expiry is insufficient if the attacker can mint tokens with a future `exp` within validator limits.

### 7.2. JWT Revocation Strategies

| Strategy | How It Works | Trade-off |
|---|---|---|
| Short access token TTL | Tokens expire quickly | Shrinks risk window but increases refresh traffic |
| Introspection | Resource server queries token status | Faster revocation, depends on authorization server availability/cache |
| Denylist by `jti` | Reject specific token IDs before expiry | Requires state and lookup; denylist must be protected/replicated |
| User/session version | Compare version claim against server-side state | Revokes by user/session, adds lookup or cache |
| Signing-key removal | Verifiers stop trusting old key ID | Can affect all valid tokens signed with that key |
| Token exchange / sender-constrained token | Limits replay or token swapping | Adds protocol and client complexity |

Choose a strategy based on risk level, latency budget, and revocation SLA requirements.

### 7.3. Denylists Must Resist Replay and Race Conditions

If using a denylist by `jti`:

- Keys must be uniquely scoped by issuer and token ID.
- Denylist TTL must last at least until token expiration plus necessary clock skew.
- Revocation writes must have appropriate consistency.
- Resource servers must fail closed or have an explicit policy when the denylist is unreachable.
- Do not let callers supply colliding `jti` values that affect other tokens.
- Protect endpoints that write/delete denylist entries.

Never use raw JWTs as keys or log entries.

### 7.4. Sender-Constrained Tokens

DPoP or mTLS-bound access tokens bind a token to a client key, reducing the usability of stolen tokens on other devices. They do not eliminate the need for revocation when the private key or client device is compromised.

## 8. Revoking Sessions and Service Accounts

### 8.1. Session Cookies

Deleting a cookie in the browser only removes the client-side copy. If an attacker already copied the session ID, the session may remain valid on the server.

Revocation requires:

- Invalidating the session in the session store.
- Deleting or rotating the session ID.
- Revoking remember-me tokens if present.
- Revoking session families/devices per policy.
- Updating caches or distributed session replicas.
- Clearing cookies with the exact Domain, Path, Secure, and SameSite attributes while the client is connected.
- Testing that the old session is rejected across all nodes.

If sessions are stored in Redis or a database, invalidation operations require proper consistency and TTLs.

### 8.2. Service Account / Workload Identity

When a workload is compromised or loses its owner:

1. Disable the identity or client registration.
2. Revoke related client secrets, API keys, and certificates.
3. Revoke token families and sessions.
4. Remove IAM/cloud roles and access to secret managers.
5. Inspect workload replicas, jobs, sidecars, and autoscaling instances.
6. Issue a new identity for the rebuilt/restored workload.
7. Monitor whether the old credential continues to be used.

Rotating only a secret while leaving the service account overly privileged still leaves a large blast radius.

### 8.3. Offboarding and Vendor Termination

Offboarding needs a checklist by identity and integration, not merely disabling a login account. Locate API keys, refresh tokens, client secrets, personal access tokens, certificates, webhook secrets, and job credentials managed by the person or vendor.

Maintain audit records of owners, revocation times, migrated consumers, and remaining exceptions.

## 9. Revoking mTLS Certificates

mTLS authenticates clients/workloads using certificates during the TLS handshake. Certificate revocation requires coordinating PKI, TLS termination points, and application identity mappings.

### 9.1. Certificate Revocation

Common mechanisms:

- Certificate Revocation List (CRL).
- Online Certificate Status Protocol (OCSP).
- Updated trust stores/allowlists.
- Denylist by serial number or fingerprint.
- Short-lived certificates with automatic re-issuance.

Not all TLS stacks or proxies check CRL/OCSP in the same way. Verify the actual behavior of load balancers, ingress controllers, service meshes, and applications.

### 9.2. Established Connections

Certificates are usually checked during the TLS handshake. An established keep-alive or HTTP/2 connection may persist after a certificate is revoked, depending on the TLS layer and implementation.

In emergency response, consider draining/closing connections, restarting/rolling out proxies, or forcing re-handshakes as infrastructure allows. Updating a CRL alone without checking existing connections may not cut off access immediately.

### 9.3. Identity Mapping

Do not trust only the Common Name. Map identities using SAN, issuer, serial/fingerprint, and an appropriate trust policy. A certificate valid under PKI still requires authorization by workload, service, tenant, and operation.

## 10. Signing-Key Lifecycle

Signing keys can sign JWTs, webhook messages, request assertions, or artifacts. Key lifecycles must be managed separately from consumer credentials.

A typical lifecycle includes:

1. Generate the key inside a KMS/HSM or controlled environment.
2. Assign a unique key ID.
3. Publish the public key or configure verifiers.
4. Activate the key for signing.
5. Monitor usage and access audits.
6. Rotate on schedule or upon trigger.
7. Revoke/disable the old key.
8. Retain public verification material or necessary metadata per policy.
9. Destroy private material when retention expires and it is no longer needed.

### 10.1. Protecting Private Signing Keys

- Store private keys in a KMS/HSM or secret manager with strong access controls.
- Never commit them into source, images, config maps, or logs.
- Separate signing permissions from secret-reading and key-administration permissions if the platform supports it.
- Use short-lived workload identities to call KMS.
- Audit all sign, export, rotate, disable, and delete operations.
- Restrict algorithms and key sizes per cryptographic policy.
- Do not let every microservice hold a copy of the private key if only the issuer needs to sign.

### 10.2. Asymmetric vs. Symmetric Signing

With asymmetric signing, the issuer holds the private key while resource servers only need the public key to verify. This limits how many systems can mint tokens.

With symmetric signing, every verifier holding the shared secret can also create valid signatures. If many resource servers share an HS key, compromising one verifier can compromise the issuer. Consider asymmetric signing when there are many resource servers or separate trust boundaries.

### 10.3. Do Not Trust Token-Chosen Algorithms

Verifiers must configure an algorithm allowlist. Do not freely use `alg` from the JWT header to make verification decisions, and never accept `none` or out-of-policy algorithms. `kid` must only select a key from a trusted key set; never use it as an arbitrary path, URL, or query.

## 11. Scheduled JWT Signing-Key Rotation

Routine rotation must avoid issuing tokens signed with the new key before verifiers know the corresponding public key.

### 11.1. Safe Overlap Process

1. Generate a new key pair in KMS/HSM.
2. Assign a new `kid`; never reuse an old key's ID.
3. Publish the new public key to JWKS or trust configuration.
4. Wait for verifiers to refresh JWKS/caches or verify all regions have received the key.
5. Switch the issuer to sign new tokens with the new private key.
6. Continue accepting the old public key for the duration needed by still-valid old tokens.
7. Monitor tokens/usage by `kid`.
8. Once all valid tokens signed by the old key have expired (plus clock skew/cache allowance), remove the old public key from the trust set.
9. Disable/destroy the old private key per retention and audit policy.

### 11.2. Determining the Overlap Window

The overlap must cover:

- Maximum access token lifetime.
- Acceptable clock skew.
- JWKS refresh interval and cache TTL.
- Verifier rollout time across all regions.
- Queues/jobs that may hold tokens longer than normal requests.
- Tokens issued right before the issuer switches.

Do not pick an arbitrary overlap. If tokens have a 30-minute lifetime but a verifier caches JWKS for 24 hours, factor in cache behavior and adjust if necessary prior to rotation.

### 11.3. Do Not Keep Old Keys Forever

After the overlap ends, the old public key should be removed from the trust set per policy. The old private key must be disabled or destroyed when no longer needed for signing or verification. Keeping many unused old keys increases misconfiguration surface and compromise risk.

## 12. Emergency Signing-Key Rotation When the Private Key Is Exposed

When a private signing key is compromised, an attacker can forge tokens with valid signatures. This is a critical incident because verifiers will trust those tokens as long as the key ID remains accepted.

The emergency process differs from routine rotation:

1. Trigger an incident and identify the issuer, `kid`, algorithm, and suspected compromise time.
2. Stop all signing operations using the affected private key.
3. Generate a new key pair in a clean KMS/HSM.
4. Publish the new public key and force refresh JWKS/trust caches across verifiers.
5. Switch the issuer to the new key after confirming verifiers have received the new public key.
6. Remove the compromised `kid` from the trust set or apply an emergency deny policy.
7. Invalidate/revoke related access tokens, refresh tokens, and sessions per token model.
8. Inspect for forged tokens or requests signed by the exposed key.
9. Verify every resource server, gateway, region, offline verifier, and consumer has stopped trusting the old key.
10. Save evidence, audit logs, and timelines; assess data access and side effects.

### 12.1. Why Not Keep Overlap When a Key Is Compromised?

In routine rotation, overlap allows valid old tokens to keep working. When the old private key is exposed, the attacker can also mint new tokens with that same key. Keeping the old public key in the trust set allows verifiers to continue accepting attacker-forged signatures.

If certain consumers must remain operational, issue new tokens signed by the new key or use a separate verified issuer/key. Never keep trusting a compromised key just because valid tokens still exist.

### 12.2. Impact of Key Removal

Removing the old public key may cause all JWTs signed with that key to be rejected, including valid unexpired tokens. This can be a major disruption, but it is necessary when the key is compromised.

Assess issuer/audience scope and dependent services for communication, recovery, and verification. Do not relax trust again until the root cause of the key exposure is addressed.

### 12.3. If All Verifiers Cannot Be Updated Immediately

- Use a control plane/denylist that can quickly distribute denials by `kid`.
- Force cache refresh or purge caches at gateways/service meshes.
- Inspect every instance/region.
- Temporarily disable endpoints or issuer paths if needed.
- Restrict network paths to un-updated verifiers.
- Assign high incident severity to nodes still accepting the old key.
- Do not declare containment complete until evidence is gathered from every enforcement point.

## 13. JWKS, `kid`, and Cache Behavior

JWKS (JSON Web Key Set) supplies public keys so verifiers can validate tokens. Managing JWKS is part of trust distribution.

### 13.1. `kid` Must Be Stable and Unique

- Each key version has its own `kid`.
- Never reuse a `kid` for different key material.
- Verifiers only select keys from the configured JWKS/trust source.
- Unknown `kid` values must fail safely.
- Never fall back to an arbitrary key when `kid` is not found.
- Never access URLs or file paths taken from a token header.

### 13.2. JWKS Cache

Verifiers commonly cache JWKS to reduce latency and network dependency. Caching introduces trade-offs:

- Long TTLs reduce requests to the issuer but delay receiving new keys or revoking old keys.
- Short TTLs increase freshness but increase dependency traffic and risk of issuer outages.
- An unknown `kid` can trigger a refresh; protect against refresh storms.
- Negative caching needs an appropriate TTL so newly published keys are not inadvertently blocked.
- Caches must support refresh triggers during rotation or emergencies.

### 13.3. Cache Invalidation During Incidents

During key compromise:

- Purge/refresh caches via the control plane.
- Check all instances and regions.
- Check sidecars, gateways, and offline verifiers.
- Verify cache update timestamps.
- Track unsynchronized nodes.
- Test that old tokens are rejected after refresh.

An updated JWKS endpoint does not prove every verifier has downloaded the new content.

### 13.4. JWKS Endpoints and Public Material

Public JWKS must contain only the public key material needed for verification. Never publish private parameters (`d`, `p`, `q`, or symmetric secrets) in public JWKS. The endpoint must be served over a trusted channel with appropriate cache headers.

Never let token headers dictate the JWKS URI. Verifiers must obtain issuer/JWKS URIs from trusted configuration or verified metadata.

## 14. Consumer Coordination Process for Routine Rotation

Rotation can cause outages if consumers are not notified or cannot fetch new credentials.

A rollout should include:

- Owners for the issuer and each consumer.
- Deadlines and overlap windows.
- New secret/key versions.
- Secure distribution channels.
- Health checks or canary requests.
- Metrics distinguishing old vs. new key usage.
- State-transition criteria.
- Revocation deadline and rollback/contingency plans.

### 14.1. Canary Before Full Cutover

Move one consumer or a small percentage of traffic to the new key. Verify authentication, authorization, latency, error rates, and audit events. Then expand gradually.

Do not let the canary use broader permissions or a different environment than real consumers; otherwise, results will not be representative.

### 14.2. Consumers Failing to Migrate on Time

If consumers still use the old key:

1. Identify the owner and last-used evidence.
2. Separate production workloads from stale/test traffic.
3. Contact the owner through approved incident/change channels.
4. Grant a final migration grace period if risk allows.
5. Revoke on the deadline.
6. Monitor errors and handle unsupported consumers.

In an emergency compromise, do not extend deadlines simply because an owner could not be reached; use containment and business continuity plans.

### 14.3. Rollback Does Not Mean Restoring an Exposed Key

If the new key causes failures, application rollback can use a third key or another verified key version. Never re-enable a compromised private key or revoked secret to bring the system back online.

## 15. Incident Runbook: Exposed Credential

A practical runbook should include the following steps.

### 15.1. Detect and Declare

- Confirm credential type and detection source.
- Record detection timestamp and suspected exposure timestamp.
- Create an incident ID.
- Assign incident commander, identity/key owner, and service owner.
- Preserve evidence per policy.
- Assess sensitivity, scope, and expiry.

### 15.2. Contain

- Disable/revoke the affected credential.
- Revoke related refresh tokens/session families if applicable.
- Block the compromised `kid` if a signing key is exposed.
- Invalidate caches and replicas.
- Temporarily restrict routes, scopes, or clients as needed.
- Ensure legitimate consumers stop using the revoked credential.

### 15.3. Eradicate and Recover

- Locate where the secret was exposed and eliminate the leak source.
- Rotate credentials/keys in a clean KMS/secret manager.
- Rebuild workloads if hosts/containers may be compromised.
- Re-issue least-privilege permissions.
- Switch consumers and verify canary traffic.
- Restore traffic incrementally.

### 15.4. Validate

- Send requests with the old credential: must be rejected.
- Send requests with the new credential: allowed only within granted scopes.
- Check every region, node, and gateway.
- Check tokens/sessions issued before the incident.
- Check refresh/reuse behavior.
- Check audit events and alerts.
- Verify no stale cache or fallback path accepts the old credential.

### 15.5. Close and Learn

- Determine root cause and impact scope.
- Assess data/objects/API operations that may have been accessed.
- Review notification obligations per policy and regulations.
- Record timelines, decisions, and evidence.
- Update rotation automation, secret scanning, and monitoring.
- Assign remediation owners/deadlines and track to completion.

## 16. API Responses and Client Behavior After Revocation

When a credential is no longer valid, the API must return consistent responses.

| Situation | Typical Status | Notes |
|---|---|---|
| Invalid or revoked access token/API key | `401 Unauthorized` | May include appropriate `WWW-Authenticate` |
| Valid credential but insufficient permissions | `403 Forbidden` | Do not disclose internal resources/roles |
| Rate limited while client retries | `429 Too Many Requests` | May return `Retry-After` |
| Service temporarily unavailable due to incident containment | `503 Service Unavailable` | Use only when semantics fit and retries are safe |

Clients must handle 401 with an appropriate refresh/re-auth flow rather than retrying the same credential infinitely. For 403, clients should not repeatedly refresh tokens if the failure is missing permission. For 429, honor `Retry-After` and apply backoff with jitter.

Do not return details such as "key ID exists but is revoked" to public callers if that creates a credential enumeration oracle.

## 17. Auditing, Logging, and Monitoring

Revocation/rotation must have evidence of who performed what, when, and with what outcome.

### 17.1. Audit Events

An event may include:

```json
{
  "event": "CREDENTIAL_REVOKED",
  "timestamp": "2026-11-18T13:20:00Z",
  "incidentId": "INC-2026-1042",
  "credentialType": "API_KEY",
  "credentialRef": "key_7f31",
  "ownerClient": "billing-worker",
  "environment": "production",
  "reason": "SUSPECTED_EXPOSURE",
  "actor": "security-operator",
  "result": "SUCCESS",
  "propagationStatus": "VERIFIED_ALL_REGIONS"
}
```

Never log raw credentials, private keys, bearer tokens, or secret manager values. Audit logs require integrity protection, access control, retention, and correlation with change/incident records.

### 17.2. Useful Metrics

- Credential revocation requests and success/failure counts.
- Time from revocation to enforcement across all nodes.
- Requests rejected due to revoked keys, tokens, or `kid`s.
- Unknown `kid` errors and JWKS refresh failures.
- JWKS cache age and refresh latency.
- Token refresh failures and reuse detections.
- API key usage by key reference.
- Certificate validation/revocation failures.
- Consumers still using old credentials past deadlines.
- Rotation completion by issuer, region, and consumer.

### 17.3. Avoid Alert Storms

A credential compromise can produce thousands of rejected requests. Group by incident, credential reference, issuer, and client; retain counts and sample evidence. Alerts indicating an old credential is still accepted carry higher severity than alerts showing an old credential is rejected as expected.

## 18. Testing Revocation and Signing-Key Rotation

Tests must verify behavior across all verifiers, not merely check that a database record changed status.

### 18.1. API Keys

- Active keys are accepted within proper scopes.
- Revoked keys are rejected.
- Expired keys are rejected.
- Keys belonging to other tenants/clients cannot access resources.
- Stale caches do not continue accepting revoked keys.
- Rotation overlap works properly and honors deadlines.
- Old keys are rejected after deadlines.
- Unknown keys do not reveal record existence.

### 18.2. OAuth Tokens

- Opaque tokens are rejected after introspection/revocation.
- Unexpired JWTs are handled according to the chosen revocation policy.
- Revoked refresh tokens cannot issue new access tokens.
- Reuse of old refresh tokens triggers detection/family revocation per policy.
- Tokens with wrong issuer, audience, or expiry are rejected.
- Denylist lookup failures follow defined fail-safe behavior.
- Re-authentication issues new tokens with correct scopes.

### 18.3. Signing Keys and JWKS

- Tokens signed with a new key are accepted once its public key is published.
- Tokens signed with an old key are accepted during routine overlap.
- Tokens signed with an old key are rejected once overlap ends.
- Unknown `kid`s are rejected.
- No fallback to arbitrary keys occurs.
- JWKS cache refreshes retrieve new keys.
- Emergency removal of a compromised `kid` propagates to all verifiers.
- Verifiers reject algorithms outside the allowlist.
- Public JWKS contains no private key material.

### 18.4. Sessions and mTLS

- Old session IDs are rejected across all nodes after invalidation.
- Remember-me/session families are revoked per policy.
- Expired or revoked certificates are rejected at TLS termination points.
- Old connections are drained/closed per emergency policy.
- New certificates map to the right principal and scope.
- Workloads cannot use disabled identities.

### 18.5. Testing Propagation and Failure Modes

- One region loses connectivity to the control plane.
- Cache fails to refresh.
- JWKS endpoint is temporarily unavailable.
- An instance holds old configuration.
- Consumers retry with the old credential.
- Revocation events are duplicated or arrive out of order.
- Key rotation is underway while pods restart or scale.
- Audit sink is temporarily unavailable.
- Application rollback occurs after the old key was revoked.

Every test must validate security decisions, responses, audit events, cleanup, and propagation times.

## 19. Spring Security JWT Resource Server Configuration Example

Spring Security Resource Server can use an issuer URI to configure a decoder and fetch metadata/JWKS from a trusted configuration. Example application configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test/issuer
```

When specific audiences are required, add a validator rather than trusting only signatures and issuers:

```java
@Bean
JwtDecoder jwtDecoder() {
    NimbusJwtDecoder decoder = JwtDecoders.fromIssuerLocation(
        "https://id.example.test/issuer"
    );

    OAuth2TokenValidator<Jwt> issuerValidator =
        JwtValidators.createDefaultWithIssuer(
            "https://id.example.test/issuer"
        );

    OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Invalid audience", null)
            );

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerValidator,
            audienceValidator
        )
    );

    return decoder;
}
```

This example illustrates an issuer/audience validator. Production configurations also require an algorithm allowlist, clock skew handling, trusted key sources, token profiles, and proper error handling. Emergency signing-key revocation requires a mechanism to distribute `kid` denials or update trust sets across all decoders; changing the issuer URI or stopping signing with the old key does not automatically invalidate already-issued tokens.

## 20. Common Design Mistakes

1. **Deleting the secret only where it was found.** Other consumers may still use the credential.
2. **Rotating an API key without revoking the old key.** Both continue working indefinitely.
3. **Keeping overlap after a key is compromised.** Attackers can continue using the old credential.
4. **Assuming JWTs self-revoke upon logout.** Self-contained tokens can remain valid until expiry.
5. **Stopping signing with an old key while verifiers still trust the old public key.** Old tokens remain accepted.
6. **Removing a key from one JWKS server without purging caches.** Some nodes still trust the compromised key.
7. **Reusing `kid` values.** Caches and verifiers may map to the wrong key material.
8. **Fetching the JWKS URI from JWT headers.** Untrusted tokens can control key lookups.
9. **Allowing tokens to choose the algorithm.** Verifiers may accept out-of-policy algorithms.
10. **Revoking only the refresh token while ignoring issued access tokens.** Access tokens can still be used.
11. **Clearing browser session cookies while keeping server-side sessions.** Stolen session IDs remain valid.
12. **Revoking a certificate in the CA without checking TLS termination points.** Proxies may still trust it or keep old connections.
13. **Failing to inventory consumers and owners.** Old credentials are missed or outages have no owner.
14. **Not measuring revocation propagation.** It is unknown which nodes still accept the credential.
15. **Logging raw keys/tokens in audits.** The audit store becomes a credential leak source.
16. **Sharing the same signing key unnecessarily across all services.** One compromise affects the entire trust domain.
17. **Not checking token audience/scope.** Key rotation is correct, yet tokens still hold excessive privileges.
18. **Re-enabling a compromised key during rollback.** Restores availability by reopening the entry path.
19. **Not testing JWKS/control plane failure modes.** Verifiers may fail open or cause outages.
20. **Declaring an incident closed without checking every region/verifier.** Containment is unproven.

## 21. Revocation and Rotation Checklist

Before closing an incident or rotation, verify:

- [ ] Credential type, ID, owner, issuer, audience, and scope have been identified.
- [ ] Consumer, service, region, and cache scope has been inventoried.
- [ ] Incident severity, owner, approver, and timeline have been recorded.
- [ ] Exposed credential has been disabled/revoked at the central source.
- [ ] Revocation has propagated to gateways, services, replicas, and caches.
- [ ] New API keys are issued via the secret manager with minimal scope.
- [ ] Access tokens, refresh tokens, and session families are handled per token model.
- [ ] JWT revocation limitations have been assessed.
- [ ] New signing key was generated in KMS/HSM with a new `kid`.
- [ ] New public key was published before the issuer signed with the new key.
- [ ] Verifiers have refreshed JWKS/trust sets.
- [ ] Routine overlap has a deadline and keeps the old key only if uncompromised.
- [ ] Emergency compromise removed the old key from trust sets and invalidated caches.
- [ ] mTLS certificate revocation and existing connection behavior have been verified.
- [ ] Consumers have migrated and requests using old credentials are rejected.
- [ ] Tokens/sessions issued prior to the incident have been assessed.
- [ ] No old private keys/secrets remain in storage or deployments requiring removal.
- [ ] Audit logs contain no secrets and include incident/change references.
- [ ] Metrics/alerts monitor revocation propagation and stale credential usage.
- [ ] Tests across all regions, nodes, gateways, and offline verifiers pass.
- [ ] Evidence exists for containment, recovery, and owner sign-off.
- [ ] Root cause and remediations have owners and deadlines.

## 22. Conclusion

Revoking credentials and rotating signing keys are distinct actions that often must be coordinated during API incidents. Revocation blocks a specific credential or identity; rotation replaces credential/key material so the system continues operating under new trust. API keys, OAuth tokens, sessions, and mTLS certificates have distinct revocation semantics, while self-contained JWTs can remain valid until expiry unless verifiers maintain state or deny policies.

Routine signing-key rotation must publish the new public key before signing with the new private key, maintain sufficient overlap for old tokens, and remove the old key after the deadline. When a private signing key is compromised, do not keep overlap for that key: stop signing, publish a new key, remove the compromised `kid` from trust sets, purge caches, and verify every verifier stops accepting old tokens.

An incident is considered contained only when the old credential is rejected across all enforcement points, legitimate consumers have transitioned to the new credential, related tokens/sessions have been handled, and complete audit evidence exists. Clear inventories, ownership, propagation monitoring, automated tests, and runbooks minimize the time an attacker retains access while keeping impacts on legitimate users and services under control.
