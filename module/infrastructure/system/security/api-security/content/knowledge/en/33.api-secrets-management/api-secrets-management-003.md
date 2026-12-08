# Rotation, Expiry, and Revocation

In the **API Secrets Management** chapter of the `SECURITY_API_SECURITY` module, secrets must have a managed lifecycle from creation, distribution, usage, and rotation through expiration or revocation. An API key or client secret should not exist indefinitely merely because an application is still running. If a credential is exposed, its permissions could allow calling APIs, reading data, signing webhooks, or impersonating services for a long time.

Three related but distinct operations exist:

- **Rotation** creates a new credential/key, transitions consumers to the new version, and then retires the old version.
- **Expiry** sets a time limit on how long a credential is allowed to be used. Once reached, the system rejects that credential per policy.
- **Revoke** actively invalidates a credential before or at a required moment, typically due to suspected exposure, personnel/service changes, obsolete permissions, or incident response.

Rotation is a planned maintenance activity; expiry is a lifecycle limit; revocation is an action to withdraw usage rights. A credential can be rotated before expiry, expire naturally without rotation, or be revoked urgently while still within its validity window.

## Why Do Secrets Need a Clear Lifecycle?

Secrets appear at many points in an API system:

- API keys used to identify clients or partner integrations.
- OAuth client secrets used to authenticate confidential clients.
- HMAC secrets used to sign/verify webhooks or internal requests.
- Private keys used to sign JWTs, requests, or certificates.
- Database passwords, broker credentials, and service-to-service credentials.
- Workload TLS client certificates and private keys.
- Refresh tokens or long-lived credentials used to issue new tokens.

Without credential lifecycle management, an old secret might retain access after an owner leaves a project, a vendor partnership ends, or the system switches authentication mechanisms. Sharing a single secret across multiple services also makes the blast radius of a leak difficult to determine.

Rotation and revocation reduce the window during which a credential can be abused. Expiry limits how long a forgotten or stolen credential remains usable. However, setting a short expiry without a reliable re-issuance process can cause outages; rotating automatically without verifying consumers have received the new key can break entire integrations.

## Distinguishing Rotation, Expiry, and Revocation

| Operation | When Used | Primary Behavior |
|---|---|---|
| Rotation | Scheduled, periodic changes, or after architectural changes | Create new version, transition consumers, verify, then disable old version |
| Expiry | Credential has a lifetime or policy requires age limits | Reject credential past `expiresAt`, unless an approved exception applies |
| Revoke | Secret exposed, owner no longer trusted, immediate cutoff needed | Mark invalidated and propagate state to all verification points |
| Disable/suspend | Temporarily pausing an integration or investigating | Temporarily block usage; can be restored after approval |
| Destroy | End of key material lifecycle | Destroy key per procedure; perform only when no dependencies remain or replacement is active |

Deleting a secret from a secret manager must not be treated as revoking the credential. Copies may still exist in caches, process memory, configuration files, old containers, backups, or at partners. Similarly, metadata expiration has no effect if verifiers do not check `expiresAt` or receive revocation status.

## Secret Inventory and Classification

You cannot rotate or revoke a secret without knowing where it is used. Maintain an inventory with owners and dependencies.

Each inventory entry should record:

- Secret ID or credential ID; never record the secret value.
- Credential type and associated algorithm/format.
- Service, environment, tenant, API, or partner using it.
- Technical owner and business owner.
- Storage location, issuer source, and workload identities allowed to read it.
- Current version, creation timestamp, `expiresAt`, and status.
- Consumers/verifiers needing updates during rotation.
- Revocation mechanism and expected propagation time.
- Last rotation date, last used timestamp, and any active exceptions.

Do not store secret values in inventories, tickets, spreadsheets, logs, or documentation. Use IDs/metadata to reference an access-controlled secret manager.

### Classification by Verification Method

| Secret/Key Type | Parties Needing Updates on Rotation | Key Considerations |
|---|---|---|
| API key | Client sending key and API gateway/backend verifying | Two keys may need to be valid simultaneously during the transition window |
| OAuth client secret | Confidential client and authorization server | Client may need to register the new secret; revoking the old secret does not necessarily revoke already-issued access tokens |
| HMAC webhook secret | Sending provider and verifying endpoint | Both sides must agree on key ID, cutover timing, and signing algorithm |
| JWT signing key | Issuer signs with private key; API verifies with public key | Publish the new public key before signing new tokens; verifiers may cache JWKS |
| mTLS certificate | Client/server and related trust stores | Rotate certificate, private key, chain, and trust anchors per plan |
| Database/broker credential | Connecting service and target system | Update connection pools, workers, and running instances; avoid leaving old processes using old credentials |
| Refresh token | Client and authorization server | Usually rotated on each use; reuse detection can signal token theft |

One generic process cannot replace the distinct semantics of each credential type. In particular, changing a JWT signing private key differs from changing a static API key: the public key must be distributed to verifiers before the issuer begins issuing new tokens.

## Credential Lifecycle and States

States should be managed explicitly rather than using only an `active` boolean field:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Staged: Store new version
    Staged --> Active: Distributed and verified
    Active --> Retiring: Start rotation
    Retiring --> Revoked: Overlap window ends
    Active --> Expired: Reaches expiry
    Staged --> Revoked: Misissued or no longer needed
    Active --> Revoked: Incident / suspected exposure
    Retiring --> Revoked: Cutover completed
    Expired --> Destroyed: Key material retention ends
    Revoked --> Destroyed: Incident handling completed
```

Suggested meanings:

- `CREATED`: version created but not yet issued to consumers.
- `STAGED`: secret stored and retrievable by authorized consumers, but not yet the primary credential.
- `ACTIVE`: permitted for use on new requests.
- `RETIRING`: accepted only within the defined overlap window; not newly issued to consumers.
- `EXPIRED`: past validity timestamp.
- `REVOKED`: actively invalidated.
- `DESTROYED`: key material destroyed per procedure; minimal audit metadata may still be retained.

States must be enforced by verifiers. Changing status in a dashboard without the gateway, API, or database receiving the update does not actually revoke access.

## Designing Safe Rotation

Rotation typically needs a transition period so clients and servers do not have to switch credentials at the exact same instant. A common pattern is creating a new key, having verifiers accept both versions for a limited window, transitioning producers to the new key, verifying no requests still use the old key, and then revoking the old key.

### 1. Step-by-Step Rotation Procedure

1. **Inventory:** identify secret ID, owner, consumers, verifiers, environment, permissions, and dependencies. Confirm all instances have a way to receive the new version.
2. **Prepare:** review policies, expiration, rollback mechanism, and cutover schedule. Notify partners/clients if they must take action.
3. **Generate new version:** generate the secret/key via an appropriate secret manager or KMS. Use proper entropy and algorithms for the credential type; never self-generate using plain UUIDs or guessable passwords.
4. **Controlled distribution:** grant read access to the new version for the exact workloads/consumers. Never send keys via chat, plain email, or tickets.
5. **Open overlap window:** verifiers accept both old and new keys by key ID/version; bound the duration and do not widen permissions.
6. **Switch producers/clients:** update clients, issuers, or workloads to sign/send with the new key. For external clients, provide clear instructions and deadlines.
7. **Verify:** monitor requests by key ID, check success rates, authentication errors, consumers still using the old key, and cache update latency.
8. **Retire old key:** transition to `RETIRING` then revoke once overlap end criteria are met. Do not leave two keys active indefinitely.
9. **Clean up:** revoke read access to the old version, delete unnecessary copies per policy, update the inventory, and retain audit metadata.

### 2. Overlap Windows Must Be Bounded

An overlap window is the period during which verifiers accept both old and new credentials. This window avoids requiring simultaneous rollouts, but it also extends how long an old key could be abused.

Set the duration based on:

- Deploy/restart time across all consumers.
- Cadence of infrequent batch jobs.
- Cache duration of configuration, JWKS, or credentials at clients.
- Secret distribution latency and ability to confirm each consumer.
- Partner cutover commitments.

Do not set an infinite overlap window merely because you do not know which clients still use the old key. Enforce deadlines, per-key-ID usage metrics, and an owner-backed exception process. If the old key is suspected of compromise, skip normal overlap and prioritize emergency revocation.

### 3. Switching by Key ID

Verifiers should know which key was used to create a signature. For example, headers can carry `kid` or a registered key ID; verifiers only look up keys in a trusted registry, never fetching keys from request-supplied URLs.

```http
X-Client-Key-Id: partner-2026-02
X-Webhook-Signature: v2=...
```

These are illustrative headers, not a universal standard. Never include secret values inside a key ID. A key ID is only a public identifier to select the right key version; signatures must still be verified using key material from a trusted source.

With HMAC, both sender and receiver must know the new shared secret during the transition window. With asymmetric signatures, the issuer can begin signing with the new private key after verifiers have received the new public key. Distribution differs, so do not apply one mechanical workflow blindly.

## Expiry and Lifetime Policies

Every credential should have `createdAt`, `notBefore` (if needed), `expiresAt`, status, and owner. Verifiers must check expiration against UTC clocks and handle bounded clock skew.

An expiry policy should define:

- Maximum credential age by type and sensitivity level.
- Whether renewal/rotation is automatic or requires human approval.
- Warning lead times before expiration.
- Expiration behavior: reject, require re-issuance, or transition to a designed degraded state.
- Handling credentials used by long-running batch/jobs.
- Time-bounded exceptions and accountable owners.

For example, alert schedules could be 30, 14, 7, and 1 day before `expiresAt`. These are only reference milestones; certificates or credentials with lengthy issuance workflows require earlier warnings. Alerts must reach an actionable owner, not just an unmonitored mailbox.

Do not use access token lifetimes as a substitute for client secret or signing key expiry. These are different credential layers. For instance, an access token may expire in minutes while an OAuth client secret remains valid for months; if the client secret leaks, an attacker can keep requesting new tokens until the secret is revoked.

### Handling Expired Credentials

When a verifier sees an expired credential, reject the request per the authentication contract and log an appropriate failure code. Do not automatically re-accept it just because a renewal dependency is failing. If high availability is needed, design renewal and cutover mechanisms ahead of expiry alongside an approved safe degraded mode.

For tokens:

- Short-lived access tokens are normally rejected after `exp`.
- Refresh tokens require expiry, rotation/reuse detection, and revocation capability at the authorization server.
- Already-issued JWTs may still be accepted until `exp` if APIs only verify signature and expiry; revoking a client secret does not automatically invalidate all previously issued JWTs.
- If early revocation is needed, consider introspection, `jti` denylists, token versioning, or short token lifetimes combined with refresh token controls. Each approach carries trade-offs in latency, caching, and availability.

## Revocation and Compromised Secret Response

Revocation is the operation of blocking further use of a credential. Revocation may be necessary when:

- A secret appears in Git, logs, images, tickets, or unauthorized systems.
- Abnormal requests or signs of credential usage from unexpected locations are detected.
- Personnel, vendors, workloads, or integrations lose access rights.
- A key reaches end of duty, a certificate is replaced, or client permissions are withdrawn.
- A vulnerability affects secret storage/distribution systems.

### 1. Emergency Revocation Procedure

1. Identify credential ID, key type, owner, permission scope, and dependent systems. Never put secret values in incident tickets.
2. Assess impact scope: which APIs/tenants/services could have been accessed, and what data could have been read or altered.
3. Invalidate the credential at the verification source or target system; do not only delete the secret entry in the secret manager.
4. Revoke the version at relevant gateways, APIs, identity providers, webhook verifiers, databases, or brokers.
5. Rotate to a new credential via trusted distribution channels if the service must remain operational.
6. Invalidate dependent caches, sessions, or tokens if required by the threat model; verify every replica/region received the revocation.
7. Monitor for continued requests using the old credential, client errors, and signs of abnormal access.
8. Record an audit event capturing actor, timestamp, credential ID, reason, scope, and outcome; never log the secret value.
9. Investigate where the secret leaked, eliminate copies, and remediate the root cause.

If active exploitation is likely, prioritize cutting off access and minimizing impact. Service disruption may occur; decisions should follow risk severity and incident runbooks. Never delay revocation just to preserve a normal overlap window.

### 2. Revocation Must Propagate to Verifiers

A credential can be cached in many places. Define the maximum acceptable time for revocation to take effect across:

- Gateways and individual API instances.
- Credential caches, JWKS caches, or introspection response caches.
- Long-running workers, batch jobs, and connection pools.
- Standby regions/clusters and disaster recovery environments.
- External partners if they hold a shared secret.

If verifiers only read credential status at startup, restarts or reloads may be necessary for revocation to take effect. It is better to design acknowledged cache update/invalidation mechanisms or cap cache TTLs to match target revocation times.

For API keys, verifiers can check active/revoked status in a store or short-lived cache. For JWTs, revoking a signing key has broad blast radius: every token signed by that key may be rejected, including valid unexpired tokens. Distinguish revoking a single client credential from revoking a signing key shared across many clients.

### 3. Revocation Is Not Erasing History

When a credential is revoked, keep minimal audit metadata to know which credential was revoked, when, by whom, and why. Wiping all traces destroys investigative capability. However, never retain revoked secret values in logs or tickets; key material is destroyed according to key management procedures and retention policies.

## Automating Rotation with Secret Managers and KMS

Automation reduces manual effort and limits how long secrets persist, but requires proper verification and rollback mechanisms.

### 1. Use Workload Identity Instead of Static Secrets When Possible

If the platform supports it, prefer workload identity, managed identity, or short-lived credentials so services obtain access without storing long-lived API keys in config files. Secret managers/KMS can issue or distribute keys per policies grounded in workload identity.

Services should only have read permissions for the exact secrets/versions they need. Avoid granting list/read access across the entire secret store to every service. Separate permissions for key creation, reading, rotation, revocation, and policy administration.

### 2. Automated Workflows Need Verification

A rotation job can:

1. Check owner, policy, and current status.
2. Generate a new version in KMS/secret manager.
3. Update verifiers to accept the new version.
4. Distribute the new version to producers/consumers via rollout.
5. Check health, usage, and authentication errors.
6. Transition the old version to retiring once criteria are met.
7. Revoke the old version and confirm no verifier still accepts it.
8. Update inventory, expiry, and audit records.

Do not let a rotation job automatically revoke the old key solely because a deployment reported success. Require evidence that consumers are actually using the new version and no valid traffic still uses the old key within the chosen observation window.

### 3. Avoid Storing Secrets Where Unnecessary

- Never commit secrets to Git, Docker images, source maps, build artifacts, or deployment scripts.
- Limit placing secrets in environment variables if the platform provides safer mount/fetch mechanisms; environment variables can appear in process inspections, dumps, or diagnostics.
- Never print secrets in pipeline output, shell traces, exceptions, debug logs, or command history.
- Never pass secrets via URL/query strings.
- Never write secrets to shared caches or unencrypted local disks.
- When applications hold secrets in memory, minimize copies, restrict dumps, and retain them only as long as needed.

Secret managers protect storage and distribution; they do not stop applications from logging secrets or accidentally serializing them into responses. You must inspect how applications actually use secrets.

## Example Metadata Configuration and Verifier

Example metadata containing no secret values:

```yaml
credential:
  id: partner-webhook-signing
  version: v2026-02
  type: hmac
  status: ACTIVE
  createdAt: "2026-11-01T00:00:00Z"
  expiresAt: "2027-02-01T00:00:00Z"
  owner: payments-platform
  consumers:
    - payment-webhook-sender
  verifiers:
    - payment-webhook-api
```

Dates and IDs are illustrative only. Real metadata must come from the credential management system, be checked in UTC, and stay synchronized with approved policies.

Verifiers should select keys by registered ID and current status:

```java
public record VerificationKey(
        String keyId,
        SecretKey secretKey,
        Instant notBefore,
        Instant expiresAt,
        Instant acceptUntil,
        CredentialStatus status
) {}

boolean isUsable(VerificationKey key, Instant now) {
    boolean withinValidity = !now.isBefore(key.notBefore())
        && now.isBefore(key.expiresAt());
    if (!withinValidity) {
        return false;
    }

    return switch (key.status()) {
        case ACTIVE -> true;
        case RETIRING -> key.acceptUntil() != null
            && now.isBefore(key.acceptUntil());
        case STAGED, EXPIRED, REVOKED, DESTROYED -> false;
    };
}
```

The code snippet illustrates usage conditions: every state must fall within `notBefore` to `expiresAt`; a `RETIRING` key is further bounded by `acceptUntil`, which marks the end of the overlap window. The `CredentialStatus` enum must be defined correspondingly in the application. Never load `SecretKey` from the request. Key material must be resolved from a secret manager/KMS using an authorized workload identity. Upon revocation, the status transitions to `REVOKED` and verifiers must receive the update; do not rely solely on expiry.

## Testing Rotation, Expiry, and Revocation

Testing should include multiple consumers, multiple replicas, caches, and failure scenarios mid-transition.

| Scenario | Expected Outcome |
|---|---|
| New secret created but not yet distributed | Old consumers continue operating per policy; new key is not used prematurely |
| Verifiers receive new key before producers | Both new and old keys accepted within bounded overlap window |
| Producers switch to new key | New requests verified; metrics show new key ID in use |
| Consumer still using old key past deadline | Alert owner; after revocation, requests with old key are rejected |
| Credential reaches `expiresAt` | Verifier rejects expired credential |
| Credential revoked between checks | Verifiers receive revocation within target time and reject subsequent requests |
| Secret manager temporarily unreachable | Application handles per defined cache/fail policy; never grants access using default secret |
| Rotation job fails mid-rollout | Can resume/retry idempotently; does not revoke old key before safe criteria |
| Secret compromised | Emergency revocation, rotation, and verification across all consumers/caches/regions |
| JWT signing key rotated | New public key published before issuing new tokens; verifiers refresh JWKS properly |
| JWT signing key revoked | Affected token scope identified; not confused with revoking a single client secret |
| OAuth client secret revoked | Client cannot request new tokens with that secret; existing access/refresh tokens handled per separate policy |
| Two key versions coexist | Only versions within overlap window accepted; no old key active indefinitely |
| Secret value appears in logs/traces | Redaction/tests catch it; no raw values in output |

Include integration tests with real verifiers or equivalent environments, checking cache invalidation and propagation across instances. Unit-testing a date comparison function is not enough to prove revocation takes effect system-wide.

## Monitoring and Auditing

Track these metrics:

- Credentials nearing expiration by owner, type, and environment.
- Number of expired secrets still referenced.
- Rotation successes/failures and completion time.
- Consumers still using old versions during overlap windows.
- Revocation propagation latency per gateway, service, region, and cache.
- Requests failing with `EXPIRED`, `REVOKED`, `UNKNOWN_KEY_ID`, or `INVALID_SIGNATURE`.
- Secret manager/KMS access denials, workload identity anomalies, and key export activity.
- Credentials without owners or unused for extended periods.

Audit events for rotation/revocation should include credential ID, version, action type, actor/workload, timestamp, reason, scope, and outcome. Never log secret values, private keys, tokens, or entire secret configurations. Access to view audit logs and access to read key material must be separated.

## Common Mistakes

- Creating a new secret while forgetting to update verifiers or some consumers.
- Revoking the old key as soon as deployment starts, before new clients are ready.
- Keeping two keys active indefinitely due to not measuring usage by key ID.
- Assuming deleting a secret from the secret manager revokes cached copies.
- Thinking revoking an OAuth client secret immediately invalidates all issued access tokens.
- Rotating a JWT signing key without publishing the new public key before signing new tokens.
- Sharing a single secret across multiple services, tenants, or environments.
- Setting an expiry that verifiers fail to enforce.
- Sending expiry alerts to an operations group with no specific owner.
- Using routine rotation for a compromised secret with a prolonged overlap window.
- Writing secrets into logs or pipeline output while debugging rotation.
- Failing to test caches, replicas, and regions, causing revocation to apply only to part of the system.

## Implementation Checklist

- [ ] A secret/credential inventory exists with ID, type, owner, consumers, verifiers, and `expiresAt`.
- [ ] Secret values never appear in inventories, source, images, logs, tickets, or pipeline output.
- [ ] Each credential type has rotation/expiry/revocation policies matching its semantics.
- [ ] Versions/key IDs distinguish credentials during transitions.
- [ ] Rotation uses staged rollouts, bounded overlap windows, and criteria to revoke old keys.
- [ ] Producers/consumers are verified using the new key before the old key is scheduled for revocation.
- [ ] Expiry is enforced by verifiers with sufficiently early alerts sent to owners.
- [ ] Revocation propagates to gateways, APIs, caches, workers, regions, and relevant partners.
- [ ] Emergency runbooks exist for exposed secrets, covering impact scope and post-revocation verification.
- [ ] JWT signing keys, OAuth client secrets, API keys, HMAC secrets, and certificates each have dedicated procedures.
- [ ] Secret managers/KMS use workload identity and least privilege; rotate/revoke permissions are controlled.
- [ ] Rotation jobs support idempotent retries, observability, and do not auto-revoke early before rollout criteria pass.
- [ ] Tests cover expiry, dual-key overlap, cache invalidation, revocation propagation, and secret redaction.
- [ ] Audits log credential lifecycle metadata without logging key material.

Rotation, expiry, and revocation must work together to bound the lifetime and usage scope of secrets. With complete inventories, managed versioning, bounded-overlap rollouts, verifiers enforcing expiry/revocation, and per-consumer monitoring, systems can safely replace credentials on schedule and respond rapidly when secrets are exposed.
