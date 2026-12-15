# API Keys for Integrations — Case Study on Designing Authentication Between Two Systems

## 1. Case Study Context

An order management SaaS platform needs to allow a customer's ERP system to submit new orders and query shipment status via a REST API. Neither system has an interactive human user on every request; the ERP needs a workload credential to authenticate to the SaaS API.

The development team initially planned to generate one static API key string per customer, store it in application configuration, and verify it by comparing against a database value. After several months, integrations grew, a single key was shared across multiple environments, gateway logs recorded authentication headers, and operations could not tell which key belonged to which workload. When a partner employee left the company, there was no way to revoke their access without disrupting remaining integrations.

This case study redesigns the API key mechanism following the principles of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module: understanding credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery; modeling trust boundaries; and preventing phishing, replay, and login abuse. The focus is workload-to-workload authentication using API keys, privilege restriction, lifecycle management, and incident response when a secret leaks.

## 2. Business Objectives and Requirements

The platform must let customers create integrations without relying on personal employee accounts or passwords. Every integration needs its own identity, clear permission scope, and independent revocation capability.

Requirements:

- Each API key belongs to one tenant, one integration, and one environment.
- A key holds only necessary permissions, e.g., creating orders and reading order status.
- The secret is displayed only once upon issuance; the server never stores plaintext secrets.
- Supports expiration dates, rotation, suspension, and revocation.
- Identifiable which key called the API, when, and with what outcome.
- A leaked key cannot be used to access another tenant.
- The system supports multiple concurrent keys during short rotation windows.
- Requests are protected by TLS and never leak secrets into URLs, logs, or telemetry.
- Rate limits, quotas, audit trails, and anomaly alerts are in place.
- Integration recovery process exists when a key expires, is revoked, or leaks.

Version one does not require per-request HMAC signing or mutual TLS. However, the design must note the limitations of bearer API keys and the upgrade path for high-risk integrations.

## 3. What Is an API Key and What Does It Prove?

An API key is a credential typically presented as a secret string sent by a client with requests so the server identifies and authenticates an integration or workload. In a bearer model, whoever possesses the secret can use it within the key's granted scope.

An API key helps the server answer:

- Which credential is being presented?
- Which tenant and integration does that credential belong to?
- Is the credential active, unexpired, and unrevoked?
- Which APIs/scopes is the credential allowed to call?
- Does the request exceed quotas or rate limits?

An API key by itself does not prove who the human operator is, which device is sending the request, or whether an end user authenticated with MFA. Nor does it bind requests to a specific host. If the secret is copied, an attacker can use it like a legitimate workload until detected and revoked.

Therefore, distinguish:

| Component | Role |
| --- | --- |
| API key | Credential authenticating an integration/workload. |
| Key ID/prefix | Aids record lookup and key management; not a secret. |
| Tenant/integration identity | The identity represented by the key. |
| Scope/permission | Actions the key is authorized to perform. |
| TLS | Protects the transport channel and authenticates the server endpoint. |
| Rate limit/quota | Bounds usage volume and abuse impact. |
| Audit trail | Records issuance, usage, rotation, and revocation of keys. |

Successful authentication does not mean the request is allowed to perform any action. After authenticating the key, the API must still check scope, tenant, resource ownership, and business state.

## 4. Distinguishing API Keys from Passwords, Access Tokens, and HMAC Signing

| Mechanism | Characteristics | When Appropriate |
| --- | --- | --- |
| Password | User-chosen secret, typically requiring slow password hashing and interactive login flows. | Human user authentication; never share as a secret across workloads. |
| API key | Random secret, typically representing an integration and sent on every request. | Simple server-to-server integrations with clear scopes and managed lifecycles. |
| OAuth access token | Token carrying issuer, audience, expiry, and scope; typically issued by an authorization server. | When delegation, consent, short-lived tokens, or multiple resource servers are needed. |
| HMAC request signing | Client signs requests with a shared secret; server verifies signature and signed request components. | When integrity, certain replay protections, and request-content binding are needed. |
| mTLS/client certificate | Client proves private key possession during the TLS handshake. | Workloads with PKI requiring machine identity and stronger channel protection. |

An API key may be exchanged for an access token, though the two concepts are distinct. If a long-lived API key is sent directly to every service, the blast radius upon leakage can exceed that of short-lived tokens.

HMAC signing is also not automatically safe unless client and server agree on canonicalization, timestamps, nonces, key rotation, and replay handling. mTLS likewise requires managing certificates/private keys, trust chains, and revocation.

## 5. Proposed Architecture

The design uses an API credential service as the authoritative source. The API gateway or resource API verifies keys via a credential verifier/cache, then enforces authorization by tenant and scope.

~~~mermaid
flowchart LR
    ERP["Customer ERP workload"]
    VAULT["Customer secret manager"]
    EDGE["TLS API gateway"]
    VER["API key verifier"]
    REG[("Credential registry")]
    CACHE[("Bounded verification cache")]
    AUTHZ["Tenant / scope authorization"]
    API["Order API"]
    AUDIT[("Audit and security events")]
    ERP -->|"Read secret"| VAULT
    ERP -->|"HTTPS + API key"| EDGE
    EDGE --> VER
    VER <--> CACHE
    VER --> REG
    VER --> AUTHZ
    AUTHZ --> API
    VER --> AUDIT
    AUTHZ --> AUDIT
~~~

Customer ERP stores the secret in the customer's secret manager. The API gateway receives requests over TLS, strips self-asserted client identity headers, and forwards credentials to the verifier. The verifier looks up the key record, checks status, and verifies the secret. The authorization layer enforces tenant, scope, and resource rules. The audit service receives normalized events.

The credential registry stores metadata and secret verifiers—never plaintext secrets. Caches use TTLs and invalidation to reduce load while bounding stale windows upon revocation. Resource APIs accept identity context only when verified by the gateway over a trusted internal channel.

## 6. Data Model and Key Identification

Each API key can be modeled in two parts:

- **Key ID:** public identifier or prefix for locating the record.
- **Secret:** high-entropy secret portion displayed only once.

Illustrative format:

~~~text
ak_live_7F3K9D2M.<random-secret>
~~~

The prefix can indicate key type or environment, but must never contain sensitive data. The Key ID enables fast lookup; the secret is the bearer credential that must be protected.

Metadata records may include:

| Field | Purpose |
| --- | --- |
| `key_id` | Unique, non-secret identifier. |
| `tenant_id` | Tenant owning the integration. |
| `integration_id` | Specific integrated system. |
| `environment` | Test, staging, or production. |
| `secret_verifier` | Protected verification value for the secret. |
| `scopes` | List of allowed permissions. |
| `status` | Pending, active, suspended, revoked, or expired. |
| `created_at` / `expires_at` | Key lifecycle timestamps. |
| `last_used_at` | Most recent usage timestamp if reliably updated. |
| `created_by` / `approved_by` | Actor and approver upon issuance. |
| `rotation_group` | Links old and new keys during a rotation. |
| `version` | Version for update control and cache invalidation. |

Never use employee emails or names as key IDs. Keys represent integrations; integration managers are ownership metadata that can change without changing workload identity.

## 7. Generating High-Entropy Secrets

Secrets must be generated using a cryptographically secure random number generator (CSPRNG)—not timestamps, counters, unsuitable UUIDs, or user-chosen strings.

A common choice is 32 random bytes, yielding 256 bits of entropy prior to encoding. Base64url or another safe encoding can be used. Length and format should be tested against header size limits, proxies, and client libraries.

Principles:

- Secrets are sufficiently long and random.
- Every key has an independent secret, never shared across tenants or environments.
- Never reuse secrets after revocation.
- Never emit secrets into logs during creation.
- Never use regular PRNGs or timestamp hashes to generate keys.
- Generate secrets server-side within a trusted component.

Key IDs may be independently random or use unpredictable identifiers. Still, security must never rely on hiding the Key ID; the server must always verify the secret.

## 8. Provisioning and One-Time Secret Display

Key creation flow:

1. An authenticated tenant administrator opens the integration management page.
2. System requires step-up if credential issuance is high risk.
3. User selects environment, scopes, expiry, and integration owner.
4. Policy checks key issuance permissions and key count limits.
5. Server generates the key ID and secret via CSPRNG.
6. Server stores metadata alongside the secret verifier.
7. Secret is returned exactly once over a TLS connection.
8. UI instructs the user to store it in a secret manager and confirm saved.
9. Audit trail logs actor, scopes, key reference, and outcome—never the secret.

There is no "show secret again" button after closing the page. If a user loses the secret, they must create a new key and revoke the old one after migrating consumers.

### Why Display Only Once?

If the server can redisplay the secret, it must retain a decryptable copy or plaintext copy. That amplifies the impact if databases, backups, or administrative privileges are compromised. For high-entropy random secrets, storing a proper verifier is generally superior to storing decryptable secrets.

## 9. Secure Verifier Storage

The server needs to verify the secret without ever needing to recover the plaintext secret after creation. A reference design:

1. Split key ID and secret from the presented credential.
2. Look up the record using key ID.
3. Compute the verifier from the secret using HMAC-SHA-256 with a dedicated KMS pepper/key, or another properly designed and reviewed keyed verifier mechanism.
4. Compare verifiers in constant time.
5. Never log inputs or verifiers.

Because secrets are randomly generated with high entropy, slow password hashing like Argon2id is typically not required for API keys for the same reasons as human passwords. However, HMAC-based verifiers require protecting the pepper/key in KMS/HSM and restricting usage permissions. If using unkeyed hashes, evaluate database-only compromise risk and actual entropy.

Never store plaintext secrets in databases, backups, analytics, support tickets, or application configs. Never use reversible encryption without a genuine business requirement and approved threat model.

## 10. Sending API Keys in Requests

Clients send keys over HTTPS in a dedicated header. Example:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer ak_live_7F3K9D2M.random-secret-value
Content-Type: application/json
Idempotency-Key: order-2026-000184

{
  "external_order_id": "ERP-000184",
  "items": [
    {"sku": "SKU-42", "quantity": 3}
  ]
}
~~~

This example illustrates format only. Real APIs must use official hostnames, valid TLS, and server-issued secrets.

Never place API keys in:

- Query strings or URL paths.
- HTML forms, browser local storage, or mobile app binaries.
- Git repositories, source code, or container images.
- Error messages, analytics events, or tracing baggage.
- Screenshots, emails, chats, or support documents.

Query strings frequently end up in access logs, browser histories, proxies, and referrers. Headers can also be logged if misconfigured; redact `Authorization` at gateways, APMs, and log collectors.

## 11. Request Authentication Flow

A valid request passes through these steps:

~~~mermaid
sequenceDiagram
    participant C as ERP client
    participant G as API gateway
    participant V as Key verifier
    participant R as Credential registry
    participant Z as Authorization
    participant A as Order API
    C->>G: HTTPS request + key ID/secret
    G->>V: Credential material over trusted channel
    V->>R: Lookup key ID
    R-->>V: Status, verifier, tenant, scopes
    V->>V: Verify secret and expiry
    V-->>G: Authenticated integration context
    G->>Z: Check tenant, scope, resource
    Z-->>G: Allow / deny
    G->>A: Forward verified context
    A-->>C: Response
~~~

Order matters:

1. Verify TLS and request size.
2. Parse credential according to supported format.
3. Look up key ID and verify record exists.
4. Verify secret using constant-time comparison.
5. Check active status, expiration, and environment.
6. Build authenticated integration context from the server-side record.
7. Check tenant, scope, resource ownership, and policy.
8. Record audit metadata and execute request.

Never trust tenant IDs, roles, or scopes sent by the client in body/headers. These values must come from the verified record and authoritative policy.

## 12. Authentication and Authorization Must Stay Separate

Once the key is verified, the server knows which integration the request represents. It must still verify:

- Does the key hold the right scope for the endpoint/action?
- Does the resource belong to the tenant the key represents?
- Is the integration permitted to access that data?
- Does the environment match?
- Is the account/tenant active?
- Are quotas, rate limits, and business constraints satisfied?

For instance, a key with `orders:write` may only create orders. It must not read payment info, change tenant owners, or issue new API keys.

Enforce deny-by-default: reject any scope not on the allowlist. Never treat a valid key as system-wide admin authority.

## 13. Scopes, Tenant Isolation, and Environment Separation

Scopes should express small, clear permissions:

| Example Scope | Permission |
| --- | --- |
| `orders:read` | Read order status. |
| `orders:write` | Create or update orders per policy. |
| `shipments:read` | Read shipment status. |
| `webhooks:manage` | Manage webhook endpoints if permitted. |

Avoid broad catch-all scopes like `admin` when an integration only needs specific operations. Separate keys by environment: test keys must not access production, and production keys must not be used in staging.

All data queries must bind the tenant from the authenticated context. Never take a tenant from the request body and trust it directly. When a request specifies a resource ID, the server must verify the resource belongs to the key's tenant to prevent IDOR/cross-tenant access.

## 14. Rate Limiting, Quotas, and Abuse Defense

A leaked API key can be exploited programmatically at high speed. Multiple limit layers are required:

- Per key ID.
- Per tenant/integration.
- Per endpoint and operation.
- Per IP/network signal where appropriate.
- System-wide to protect capacity.
- Per business quota such as order count or export count.

Return appropriate status codes and bounded retry hints; never disclose internal key record details. Rate limits must be distributed and sufficiently consistent, avoiding per-gateway-node independent counters that allow aggregate traffic to exceed intended limits.

Never rely solely on IP allowlists. Partners may use NAT, dynamic cloud egress, or multiple regions. IP restrictions can serve as an additional layer, never a replacement for secret protection, scoping, and rotation.

## 15. Replay Defense and Limitations of Bearer API Keys

TLS protects data in transit to a verified endpoint, but cannot stop an attacker from replaying a secret stolen from logs, endpoints, memory dumps, or compromised client hosts. With bearer keys, valid requests can be replayed if an attacker obtains the credential and request data.

Risk mitigations:

- Enforce HTTPS and HSTS on browser-facing endpoints where applicable.
- Never log `Authorization` headers.
- Use idempotency keys for retryable create/update operations.
- Limit key scopes and expirations.
- Rate limits, anomaly detection, and rapid revocation.
- For sensitive transactions, bind challenges or signatures to request content.

Idempotency keys prevent duplicate business side effects but do not authenticate clients. If the threat model requires stronger request integrity and replay resistance, consider HMAC signing with timestamps/nonces or mTLS.

## 16. Upgrade Path: HMAC Request Signing

In an HMAC model, client and server use a shared secret to compute a signature over a canonical request. The server recomputes and compares the signature, verifying that the request is bound to the signed components.

A canonical message might include:

~~~text
HTTP_METHOD
CANONICAL_PATH
CANONICAL_QUERY
CONTENT_HASH
TIMESTAMP
NONCE
KEY_ID
~~~

The client sends key ID, timestamp, nonce, and signature. The server checks:

- Key is active with the right scope.
- Timestamp falls within the allowed window.
- Nonce has never been used within the key/window scope.
- Canonicalization matches identically between client and server.
- Content hash and signature are valid.
- Request executes within the proper tenant/audience.

HMAC does not automatically stop all replay unless the server stores nonces or enforces timestamps. It also introduces shared secret management and stricter canonicalization complexity. Upgrade only when risk and integration requirements justify the operational cost.

## 17. Upgrade Path: Mutual TLS and Workload Identity

mTLS lets clients present certificates and prove private key possession during the TLS handshake. Servers verify certificate chains, identity mappings, expiration, and revocation per trust policy.

Advantages:

- Connections can be bound to workload certificates.
- Private keys can be protected in HSM/TPM or workload platforms.
- Eliminates sending a bearer secret in every HTTP request.
- Can combine with API keys or authorization layers to distinguish integrations/scopes.

In return, it requires managing CA issuance, renewal, trust bundles, certificate rotation, revocation, and private key lifecycles. Certificates alone do not decide API permissions; authorization still requires tenant/scope policies.

## 18. Zero-Downtime Rotation

Keys must rotate periodically per policy or immediately upon suspected exposure. A zero-downtime process:

1. Owner creates a new key with equivalent or narrower scope and expiry.
2. Server stores the new key as active or pending activation per design.
3. Secret is displayed once and saved into the client-side secret manager.
4. Consumers switch to the new key.
5. Monitoring confirms valid requests are using the new key.
6. Owner revokes the old key once confirmed no consumer still requires it.
7. Cache invalidation propagates and verifiers reject the old key.
8. Audit logs rotation linkage, actor, timestamp, and outcome.

Overlap should span only a short window with a deadline and monitoring. Never leave both keys active indefinitely, as that increases the number of secrets exposed to leakage.

If an old key is actively abused by an attacker, prioritize immediate revocation and accept controlled disruption rather than keeping an overlap for migration convenience.

## 19. Expiry, Suspension, and Revocation

Statuses should carry clear semantics:

| Status | Meaning | New Requests |
| --- | --- | --- |
| `pending` | Not yet activated or awaiting approval. | Rejected. |
| `active` | Permitted within scope and validity period. | Verify secret, then authorize. |
| `suspended` | Temporarily paused due to risk or administration. | Rejected. |
| `revoked` | Permanently revoked; cannot be reused. | Rejected. |
| `expired` | Past expiration time. | Rejected. |

Revocation must take effect across all verifiers within the propagation SLA. If verifiers cache active records, enforce TTLs, event invalidation, or revalidation. Never let stale caches resurrect a revoked key.

Suspension can be used during investigation with potential restoration; `revoked` is typically terminal. Never flip `revoked` back to `active` by manually editing status; issue a new key if the integration must continue.

## 20. Detecting Leaked or Abused Keys

Signals:

- Requests from unseen sources/regions or sudden origin shifts.
- Unusual spikes in volume, error rates, or invoked endpoints.
- Scopes exercised in patterns deviating from baseline.
- Key active off-hours or after integration owner reported decommissioning.
- Repeated authentication failures with the same key ID.
- Key discovered in repositories, logs, artifacts, or paste sites.
- Same key used concurrently from incompatible environments.

Never treat a new IP as standalone proof of compromise. Combine key usage, tenant, endpoint, volume, timing, and owner context.

Alerts should include key ID, integration, tenant reference, event time, signal, and remediation steps—never the secret. Dashboards should mask identifiers when viewers do not need full details.

## 21. Incident Response for a Leaked API Key

Response procedure:

1. Open an incident and identify key ID, owner, tenant, scopes, and environment.
2. Preserve metadata, audit events, and discovery source; never copy the secret into tickets.
3. Assess the key's privileges and check for evidence of unauthorized use.
4. If risk is high, suspend/revoke at the credential authority.
5. Verify propagation to gateways, caches, and downstream verifiers.
6. Investigate request history, read/modified data, and any derived tokens/grants.
7. Issue a new key after verifying the owner and update the secret manager.
8. Confirm legitimate consumers switched; revoke the old key if not already done.
9. Scan Git history, CI logs, artifacts, container images, APM, and backups.
10. Monitor attempts to use the old key and post-containment activity.

Removing a key from source code does not invalidate a leaked secret. It must be revoked/rotated, and servers must be verified to reject the old key.

## 22. Audit Trail and Traceability

Record these events:

- API key created, approved, activated.
- Secret displayed once (log only the event, never the secret).
- Key used: key ID, integration, tenant, endpoint class, outcome.
- Scope denied, rate limited, or quota exceeded.
- Key rotated, suspended, revoked, or expired.
- Owner/integration changed.
- Secret manager retrieval if integrated and permitted by policy.
- Admin access, exports, and policy changes.

Audit records need actor, subject, target reference, timestamp, outcome, reason code, and correlation ID. Never log raw `Authorization` headers, secret verifiers, sensitive request bodies, or derived tokens.

Logs require integrity protection, read access controls, retention, and export controls. If a key is suspected leaked, investigators must be able to link requests to subsequent sessions, grants, or credentials created afterward.

## 23. Operational Workflows for Integration Customers

The integration management UI should provide:

- Key listing by environment, status, and expiration date.
- Key ID/prefix without displaying previously generated secrets.
- Scopes, owner, creation date, and last-used metadata.
- New key creation with purpose and expiry confirmation.
- Instructions for storing in a secret manager.
- Rotation workflows and consumer migration status.
- Suspend/revoke actions with confirmation of consequences.
- Audit history and anomaly notifications.

Never display secrets in listing tables or emails. Never allow support agents to view secrets. When a customer loses a key, generate a new key rather than recovering the old one.

## 24. Pseudocode: Issuing and Verifying API Keys

The pseudocode below illustrates principles, not a complete production library:

~~~text
createApiKey(actor, tenant, integration, scopes, expiry):
    require actorCanManageIntegration(actor, integration)
    require scopesAreSubsetOfAllowedScopes(tenant, scopes)
    require expiryWithinPolicy(expiry)
    require stepUpIfRequired(actor, "create_api_key")

    keyId = generateUniqueKeyId()
    secret = CSPRNG(32 bytes)
    verifier = HMAC_SHA256(kmsPepperVersion, secret)

    atomically:
        saveKeyRecord(
            keyId = keyId,
            tenant = tenant.id,
            integration = integration.id,
            scopes = scopes,
            verifier = verifier,
            status = "active",
            expiresAt = expiry
        )
        appendAuditEvent("api_key.created", keyId, actor)

    return showSecretOnce(keyId, secret)

verifyApiKey(presentedCredential, request):
    keyId, secret = parseCredential(presentedCredential)
    record = lookupKeyRecord(keyId)
    require record exists
    require record.status == "active"
    require trustedServerTime() < record.expiresAt

    candidate = HMAC_SHA256(kmsPepperVersion(record), secret)
    require constantTimeEqual(candidate, record.verifier)

    context = authenticatedIntegrationContext(
        tenant = record.tenant,
        integration = record.integration,
        scopes = record.scopes,
        keyId = record.keyId
    )

    require authorize(context, request.action, request.resource)
    enforceRateLimit(context, request)
    appendAuditMetadata(context, request, "allowed")
    return context
~~~

In real implementations:

- Secrets must be generated by CSPRNG and never appear in logs.
- Verifiers/peppers need versioning and least-privilege KMS access.
- Secret comparison must be constant-time.
- Record lookup and authorization must prevent cross-tenant access.
- Caches need TTL/invalidation and tested revocation propagation.
- Key issuance, auditing, and record persistence require appropriate transaction/idempotency semantics.
- Error responses must not reveal whether a key ID exists in a way that aids enumeration.

## 25. Real-World Scenario: Key Leaked in CI Logs

A customer integrates their ERP with the orders API. A CI pipeline runs a test script and accidentally prints all environment variables when a step fails. The production API key appears in build logs. Logs are readable by many developers and contractors.

### Risk Analysis

- The secret escaped the secret manager and appeared in broadly readable logs.
- The key holds `orders:read` and `orders:write` scopes.
- Build logs may have been downloaded or stored under artifact retention.
- No evidence yet of attacker usage, but impossible to prove nobody copied it.

### Actions

1. Record build ID, log reference, timestamp, and key ID without copying the secret.
2. Owner identifies consumers and creates a new key with equivalent scopes.
3. Update the CI secret store and deploy consumers.
4. Verify production requests are using the new key.
5. Revoke the old key and confirm the gateway rejects it.
6. Review API audit logs from the earliest moment logs were readable.
7. Restrict build log access, handle exported copies, and adjust retention per policy.
8. Disable environment dump commands, add masking, and enable secret scanning.
9. Check related repositories, caches, artifacts, and backups.
10. Monitor for any requests using the old key post-revocation.

### Lesson Learned

A secret manager only protects secrets at rest. Pipelines, shell tracing, debug output, crash dumps, and logs are also trust boundaries. Control where secrets enter memory/processes and where they might inadvertently be emitted.

## 26. Testing and Acceptance Criteria

| Scenario | Expected Result |
| --- | --- |
| Valid key, matching scope | Request authenticates and authorizes for the exact tenant. |
| Wrong secret | Rejected with generic response; no record state leaked. |
| Non-existent key ID | Rejected identically to wrong secret; no enumeration. |
| Pending/suspended/revoked key | Rejected. |
| Expired key | Rejected per trusted server time. |
| Test key calling production | Rejected due to environment mismatch. |
| Tenant A key accessing tenant B resource | Rejected at authorization/resource ownership check. |
| Insufficient scope | Rejected even though authentication succeeded. |
| `Authorization` header logged | Test catches redaction failure; release fails gate. |
| Key placed in query string | Request rejected or alerted per policy; URL with secret not logged. |
| Rotation overlap | New key works; old key works only within defined window. |
| Revoked while cache active | Verifier rejects within propagation SLA. |
| Request burst | Rate limits/quotas enforced per key and tenant. |
| Replay with same idempotency key | No duplicate side effects beyond published semantics. |
| Concurrent create/rotate | No orphan records or unintended active keys. |
| KMS/pepper service outage | Verifier never skipped; error handled safely. |
| Secret in CI log | Scanner detects; key rotated and log access addressed. |
| Key used from unfamiliar source | Alert includes key reference without secret. |
| Owner leaves organization | Owner reassigned; credentials reviewed, rotated, or revoked per policy. |
| Backup restore | Revoked keys do not return to active from old snapshots. |

### Operational Testing

- Measure key verification latency at P50/P95/P99.
- Test verifier capacity, cache hit ratio, and KMS quotas.
- Drill rotation while consumers run older versions.
- Drill revocation and measure propagation across all regions.
- Verify secret redaction across gateway, APM, traces, CI, and SIEM.
- Verify audit trails for create/use/deny/rotate/revoke.
- Test metadata restores and verify tombstone/revocation state.

## 27. API Key Integration Design Checklist

- [ ] Each integration and environment has its own key.
- [ ] Key ID is separate from secret; secret has high entropy and is CSPRNG-generated.
- [ ] Secret is displayed once and stored in a client-side secret manager.
- [ ] Server stores only a protected verifier; never plaintext secrets.
- [ ] Keys are sent via HTTPS headers, never URLs or query strings.
- [ ] `Authorization` headers are redacted from logs, traces, APM, and error reports.
- [ ] Keys bind to tenant, integration, scopes, expiry, and owner.
- [ ] Authentication is separated from authorization; resource ownership and tenant boundaries are verified.
- [ ] Rate limits, quotas, anomaly detection, and audit trails exist.
- [ ] Rotation uses short overlap, deadlines, and consumer migration verification.
- [ ] Suspension/revocation have clear semantics and measured propagation.
- [ ] Caches cannot resurrect revoked keys.
- [ ] An incident playbook exists when secrets appear in Git, CI logs, or artifacts.
- [ ] Upgrade path to HMAC signing or mTLS exists if required by threat model.
- [ ] Tests cover replay, cross-tenant access, enumeration, concurrency, and restores.
- [ ] Owner, purpose, and owner-change workflows are managed.

## 28. Self-Check Questions

**Question 1.** Why should an API key never be treated as system-wide access permission?

**Hint:** A key only authenticates the integration. Authorization must still verify scope, tenant, resource, and action.

**Question 2.** Why should the server display the secret once and store a verifier?

**Hint:** Reduces the chance of plaintext secrets appearing in databases, backups, or admin UIs; lost secrets require issuing a new key.

**Question 3.** Does TLS stop an attacker from replaying a stolen API key?

**Hint:** No. TLS protects the transport channel; a copied bearer key can still be used. Revocation, scoping, rate limits, and potentially HMAC/mTLS are needed.

**Question 4.** Why must keys be separated by tenant and environment?

**Hint:** Reduces blast radius, prevents test credentials from hitting production, and enables independent revocation/rotation.

**Question 5.** During rotation, why should old and new keys not remain active indefinitely?

**Hint:** Every active key is a secret that could leak; long overlaps expand the attack surface and obscure which consumers have not migrated.

**Question 6.** Is revoking a key in the registry sufficient?

**Hint:** Not necessarily. Caches, gateways, and downstream verifiers must receive the updated state within the propagation SLA.

**Question 7.** When an API key appears in a CI log, is deleting the log enough?

**Hint:** No. The key may already have been copied; revoke/rotate it, investigate access history, and fix the pipeline/logging.

## 29. Key Takeaways

**An integration API key is a workload credential—typically bearer in nature—and therefore must be issued individually per tenant/integration/environment, strictly scoped, and managed as a lifecycle-controlled secret.** Secrets require high entropy, one-time display, protected verifier storage, and transmission only in HTTPS headers redacted from logs. Authentication must remain separate from authorization; every request is further checked against tenant, resource, scope, quota, and policy. Rotation, expiration, suspension, revocation, and cache invalidation must have clear semantics backed by enforcement evidence. When a key leaks, deleting it from source is insufficient: revoke/rotate it, investigate resulting sessions or grants, verify all verifiers reject the old key, and fix the leak source. For stronger replay protection or workload verification, consider HMAC signing or mTLS instead of widening permissions on a long-lived bearer key.
