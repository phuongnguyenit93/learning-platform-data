# Key revocation — Revoking API keys safely

## 1. What is key revocation?

**Key revocation** is the action of making an API key or key-like credential **no longer accepted for authentication or API calls**. When a key is leaked, no longer needed, belongs to a decommissioned user/service, or violates policy, the system must have a way to invalidate the key and prevent new requests from using it.

Example: a team discovers a reporting service's API key in a public repository. Administrators need to identify the exposed key, revoke that exact key, audit requests that used it, issue a replacement credential for legitimate workloads, and verify the old key is rejected across all API gateways.

Within the **API key** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this topic connects to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. An API key is a form of bearer credential: anyone holding the key value can use it within the granted permission scope unless the system adds binding mechanisms. Therefore, revocation must be designed into the credential lifecycle from the start, helping reduce the window during which an attacker can use a leaked key.

**Revocation differs from deleting a string on the client side.** If the server still accepts the key in its database or cache, an attacker's copy of the key still works. The revocation decision must be enforced on the verification side, take effect under an explicit rule, and be verifiable.

### Concepts to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Revoke** | Invalidate an issued credential. | Mark API key `key_123` as revoked. |
| **Rotate** | Replace an old key with a new key via a transition process. | Issue a new key, update workloads, then revoke the old key. |
| **Expire** | Key automatically ceases to be valid per a set lifetime. | Key usable only until a project's end date. |
| **Delete** | Remove key records or data per retention policy. | Delete metadata after the audit/retention period. |
| **Disable/suspend** | Temporarily pause a key, potentially allowing re-enablement per policy. | Temporarily lock a key while anomalous activity is under investigation. |

In practice, revocation may be irreversible. If temporary pausing for investigation is needed, the state model should distinguish `suspended` from `revoked`. **Never reactivate a leaked secret** merely because anomalous activity temporarily stops.

## 2. What does an API key represent?

An API key is usually a secret string sent by a client in a header or designated authentication mechanism. The server looks up the key, verifies it is still active, and then determines principal, scope, and usage limits.

A simple model:

~~~text
API key credential
       |
       v
API gateway / authentication middleware
       |
       v
Lookup key record + verify secret
       |
       v
Check status, expiry, scope, quota, owner
       |
       v
Authorize request for resource/action
~~~

An API key **authenticates an application, workload, or key-issued principal** as designed by the system. It does not prove who the human operating the application is, nor does it automatically grant administrative rights. A key may be bound to:

- A user account or organization.
- A service account/workload.
- An integrated application or partner.
- An environment such as development, staging, or production.
- A specific set of scopes and resources.

If multiple applications share one key, revocation or investigation becomes hard to scope. Issue separate keys per principal, environment, and purpose, with least-privilege permissions.

## 3. Data model and trust boundaries

The server needs to store metadata to identify and manage keys while protecting secrets. Conceptual record:

~~~text
ApiKeyRecord
  key_id:          key_7F2A
  secret_verifier: <hash/HMAC verifier>
  owner_id:        service-reporting
  tenant_id:       org-27
  environment:     production
  scopes:          [reports:read]
  status:          active | suspended | revoked | expired
  created_at:      <timestamp>
  expires_at:      <timestamp>
  revoked_at:      <timestamp or null>
  revoked_by:      <principal or system>
  revoke_reason:   <controlled reason code>
~~~

The raw secret value should only be displayed upon key creation by design; the system typically stores a **verifier** so it can check the key without keeping plaintext. Some architectures use an appropriate hash/KDF, or HMAC with a pepper/secret managed outside the database. The choice depends on key entropy and format. If the key is randomly generated with high entropy, hashing may fit; if there is risk of short/weak keys, stronger guessing resistance is needed and custom cryptographic algorithms must never be invented.

Separate the **public key ID/prefix** from the secret:

~~~text
key_live_7F2A_<random-secret>
^^^^^^^^^^^^^^
prefix / key identifier
               ^^^^^^^^^^^^^^
               random secret
~~~

The prefix helps select the right record and route lookups; it is not proof of authentication. Never use the key ID in place of the secret. Never place raw secrets in logs, traces, exceptions, URLs, source code, issues, or telemetry.

### Trust boundaries

~~~mermaid
flowchart LR
    C["Client / workload<br/>holds API key"]
    G["Gateway / API server<br/>receives request"]
    V["Key verifier<br/>verifies secret"]
    D[("Key registry<br/>status, owner, scopes")]
    R["Authorization<br/>resource + action"]
    A["API resource"]
    O["Admin / owner<br/>manages key"]
    C -->|"API key over TLS"| G
    G --> V
    V <--> D
    V -->|"Verified principal"| R
    R -->|"Allowed"| A
    O -->|"Revoke / rotate request"| D
~~~

Clients must never send `status=active`, `ownerId`, or `scopes` to dictate privileges. The server retrieves these values from a protected registry. Revocation actions also require authentication and authorization: only a principal/administrator permitted to manage keys within that scope can revoke them.

## 4. API key lifecycle and revocation states

An API key has a clear lifecycle:

1. **Create:** generate random secret, key ID, owner, scope, expiration, and metadata.
2. **Deliver:** display/supply the secret securely to the right principal.
3. **Active:** verify the key on every request per policy.
4. **Rotate:** issue a new key and transition workloads as planned.
5. **Suspend/revoke/expire:** stop accepting the key for a specific reason and timestamp.
6. **Retain/delete metadata:** keep audit records or delete per retention policy; plaintext secrets do not need to be retained for revocation.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Secret issued securely
    Created --> Expired: Setup deadline passed
    Active --> Suspended: Paused for investigation
    Suspended --> Active: Permitted restore per policy
    Active --> Rotated: Replaced by new key
    Active --> Revoked: Revoked
    Suspended --> Revoked: Incident confirmed
    Active --> Expired: Reached expiration
    Rotated --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

This diagram is a reference model. A system may disallow transitions from `revoked` back to `active`; if a new key is needed, create a **new credential with a new ID and secret**. Never reuse the same secret under a new record.

### Status must be checked on the server

| Status | Are new requests accepted? | Behavior |
| --- | --- | --- |
| `created/pending` | No. | Issuance or confirmation incomplete. |
| `active` | Possibly, if secret, expiration, scope, and policies are valid. | Proceed with authentication and authorization. |
| `suspended` | No. | Temporarily reject; may await investigation or approval. |
| `revoked` | No. | Permanently reject that key. |
| `expired` | No. | Require a new key issuance process. |
| `rotated` | Not for the old key after cutover. | Use the new key under its separate record. |

**Revocation is a decision about credential validity**, not merely a UI status. API gateways, workers, batch jobs, and internal services must all obey the same verification policy.

## 5. API key revocation workflow

A normal revocation operation:

1. The owner or administrator opens the credential management page and re-authenticates if the action is sensitive.
2. Selects the key by ID/label/owner/environment; the server verifies the requester is authorized to manage that key.
3. The server records the revocation command with a controlled reason code and timestamp.
4. The key status transitions to `revoked` via an atomic operation; verifiers/gateways are notified or fetch the new status.
5. All new requests using that key are rejected after the defined effective time.
6. The system logs an audit event, notifies the owner, and displays the revoked status.

~~~mermaid
sequenceDiagram
    participant O as Owner / admin
    participant M as Key management API
    participant D as Key registry
    participant E as Event / cache invalidation
    participant G as API gateway
    O->>M: Revoke key_id + reason
    M->>M: Authenticate + authorize owner
    M->>D: Atomic status=revoked, timestamp, actor
    D-->>M: Commit success
    M->>E: Publish key-revoked event
    E-->>G: Invalidate cached key status
    G->>D: Refresh status if needed
    M-->>O: Revocation result
    Note over G: New requests with revoked key are rejected
~~~

The server should return “revoked” only after the status has committed at the authoritative data source. If the commit succeeds but the invalidation event is delayed, the system needs retry/repair mechanisms and a defined maximum validity window. Do not claim instant revocation if gateway caches can still accept the key for an uncontrolled duration.

## 6. Near-instant revocation in distributed systems

This is the hardest part of key revocation. An API key may be checked across multiple API gateways, regions, microservices, or workers. If each location caches `active` status, updating the registry does not automatically inform every cache that the key was revoked.

### Common models

| Model | How It Works | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Online lookup per request** | Verifier queries registry or central auth service on every request. | New status can take effect quickly. | Increases latency/load; depends on registry availability. |
| **Short-TTL cache** | Gateway caches verification results for a bounded period. | Reduces load and latency. | Revoked key may remain accepted until cache expires or is invalidated. |
| **Push invalidation/event** | Registry emits revocation events to verifiers/gateways. | Can reduce propagation delay. | Events can be delayed/lost; requires retries, event replay, and periodic checks. |
| **Revocation list/version** | Verifier checks key status or version against a list/epoch. | Can fit large key counts with group-level control. | Sync management, list size, and latency. |
| **Introspection service** | API asks central service whether the key is still active. | Single centralized decision source. | Must protect, scale, and handle introspection unavailability. |

No distributed system should claim “instant revocation” if uninvalidated caches exist without bounded TTLs. Set a **revocation propagation objective**: for example, after registry commit, every verifier must reject the key within a defined and testable maximum window. Specific numbers depend on risk level and architecture.

### Secure cache design

- Cache by key ID, not by raw secret.
- Cache both active results and revoked statuses, setting TTLs matching sensitivity.
- Revocation events must invalidate by key ID and be safely replayable.
- If a verifier misses an event, periodic refresh/TTL must still cap how long stale state is accepted.
- Track latency from commit time until each verifier enforces it.
- When the registry is unavailable, fail-open/fail-closed behavior must be defined by risk; never silently accept unverified keys where high assurance is required.

### Consistency and race conditions

Suppose a key-verifying request starts right as an administrator revokes the key. The system must define a **linearization point** or decision boundary:

- A request already verified before the revocation commit may be in flight; revocation does not necessarily retroactively undo a completed business transaction.
- A request starting after the revocation commit must be rejected per the chosen consistency policy.
- If a request is verified at a gateway using a stale cache after the revocation commit, that is propagation delay that must be bounded, measured, and minimized.
- For highly sensitive operations, online status checks at the execution point or re-checks before business commit may be required.

Credential revocation does not automatically roll back executed transactions. If a key was abused to create transactions, a separate fraud/incident remediation process is needed.

## 7. Key revocation and key rotation

**Rotation** replaces a key; **revocation** invalidates an old key. Rotation can conclude by revoking the old key, though both actions do not necessarily happen simultaneously.

A controlled rotation workflow:

1. Create a new key with a new secret, owner, and equal or narrower scopes.
2. Store the new secret in the workload's secret manager/vault.
3. Update the application, deploy, and verify requests using the new key succeed.
4. Monitor where the old key is still used; identify unmigrated clients.
5. Revoke the old key at the announced cutover time.
6. Confirm all verifiers reject the old key; delete the old secret from storage per procedure.

~~~mermaid
flowchart LR
    A["Old key active"] --> B["Create new key"]
    B --> C["Update workload / secret store"]
    C --> D["Verify requests with new key"]
    D --> E{"All clients migrated?"}
    E -->|"No"| F["Investigate clients still using old key<br/>before deadline"]
    F --> D
    E -->|"Yes"| G["Revoke old key"]
    G --> H["Test old key is rejected"]
    H --> I["Complete rotation"]
~~~

If the old key is leaked, **do not keep a long overlap period just for migration convenience**. Prioritize immediate revocation per incident policy, issue a new key securely, and update workloads. If immediate safe switching is impossible, consider blocking endpoints or pausing affected workloads instead of continuing to accept a known leaked secret.

## 8. Scoped revocation and least privilege

Not every incident requires revoking every API key in the organization. Determine the scope:

| Scope | When Appropriate | Impact |
| --- | --- | --- |
| **Single key** | Only one secret is leaked or no longer needed. | Least disruption; other keys continue working. |
| **Single owner/service account** | Identity or workload owner is compromised. | Revoke all keys belonging to that principal. |
| **Single tenant/project** | Incident affects one organization or project. | Revoke credentials within that tenant/project scope. |
| **Single environment** | Staging/dev key leaked or environment policy changed. | Prevent that environment's credentials from accessing corresponding systems. |
| **All keys by group/issuer** | CA, issuing system, or secret manager broadly compromised. | High impact; requires coordinated incident response and recovery plan. |

Keys should have least-privilege scopes, such as `reports:read` instead of `admin:*`. When a key is leaked, narrow scopes limit damage and allow targeted revocation. Never share a single production key across multiple workloads when separate ones can be issued.

### Revocation does not replace authorization

An active key must still be constrained by scope, quota, owner, tenant, and resource. Conversely, a revoked key must be rejected **before** evaluating permissions. Never let a stale authorization cache allow requests to succeed after the credential was revoked.

## 9. Revoking API keys during an incident

When a key is discovered in a repository, log, ticket, or compromised device:

1. **Confirm key ID and owner:** use the prefix/ID or secret-masked trace; never copy the raw key into tickets/chat.
2. **Assess scope:** what scopes the key holds, in which environment, who has access, where recent requests originated, and whether unauthorized use is evident.
3. **Revoke the key:** update the registry and emit invalidation events; for high-risk keys, prioritize rapid revocation.
4. **Issue replacement credential:** generate a new secret through a secure process, narrow scopes, and store in a secret manager.
5. **Update workloads:** deploy the new configuration and verify legitimate requests work with the new key.
6. **Verify verifiers:** confirm gateways/regions/services reject the old key within the propagation objective.
7. **Review past activity:** requests, accessed data, configuration changes, newly created resources, other API keys, or related sessions.
8. **Notify and audit:** notify the owner and log timestamp/actor/reason/outcome without storing the raw secret.

If the key had broad permissions or was used to modify accounts, also inspect new credential creations, MFA changes, refresh tokens, sessions, and identity links. Revoking an API key does not automatically revoke other tokens/sessions an attacker created using the key's privileges, unless the system maintains explicit relationships and revocation policies.

## 10. API key rotation and revocation in CI/CD

CI/CD pipelines often need API keys to publish artifacts, call cloud APIs, or deploy services. This is a risk surface because build logs, artifacts, variables, and runner configs can expose secrets.

Measures:

- Use a secret manager or the CI platform's secret store; restrict which jobs/runners can read keys.
- Separate keys by project, environment, and task; never use personal keys for long-lived automation.
- Prefer workload identity or short-lived credentials when the platform supports them, rather than long-lived static secrets.
- Never echo secrets, enable appropriate masking, and control logs/artifacts/caches.
- When a runner is compromised, revoke keys for the affected runner/project and review other readable keys.
- Rotate on schedule and on events; verify deployments succeed before revoking old keys in routine workflows.
- When a leak is detected, do not wait for the next scheduled rotation.

A pipeline should not store production keys in committed configuration files. If configuration is needed, store only the **secret reference name** and fetch the value from a controlled store at runtime.

## 11. Pseudocode: verifying API keys and enforcing revocation state

The pseudocode below describes server logic. It is not production code and does not replace secret-management/cryptographic libraries:

~~~text
authenticateApiKey(request):
    presented = extractApiKeyFromApprovedHeader(request)
    if presented is missing:
        return unauthorized()

    keyId, secret = parseKeyIdAndSecret(presented)
    if keyId is invalid:
        return unauthorized()

    record = keyRegistry.lookup(keyId)
    if record is missing:
        performComparableVerificationWork()
        return unauthorized()

    if record.status != "active":
        return unauthorized()
    if record.expiresAt <= trustedClock.now():
        return unauthorized()
    if not verifySecretWithApprovedScheme(secret, record.verifier):
        recordAbuseSignal(keyId, safeRequestMetadata)
        return unauthorized()

    principal = resolveOwnerAndScopes(record)
    if not principal.active:
        return unauthorized()

    return authenticatedPrincipal(principal)

revokeApiKey(actor, keyId, reason):
    require actorMayManageKey(actor, keyId)
    atomically:
        record = lockKeyRecord(keyId)
        if record.status == "revoked":
            return alreadyRevoked()
        setStatus(record, "revoked")
        setRevokedAt(record, trustedClock.now())
        setRevokedBy(record, actor.id)
        setRevokeReason(record, allowedReasonCode(reason))
        commit()

    publishRevocationEvent(keyId)
    auditWithoutSecret("api_key_revoked", actor.id, keyId)
    return revokeAccepted()
~~~

In real implementations, ensure:

- Key secrets are compared using safe library mechanisms; never log or display secrets.
- Revocation status and audit fields are committed atomically.
- Events carry an ID/sequence so consumers process idempotently; lost or delayed events have retry and reconciliation mechanisms.
- Gateways do not cache active status longer than allowed; if near-instant effectiveness is required, check online or use reliable invalidation.
- `alreadyRevoked` does not resurrect the key; revocation APIs can be idempotent.
- Revocation permissions are checked against owner/tenant and actor; every management request is audited.

## 12. Designing the revocation management API

A key management API can provide these operations:

| Operation | Conceptual Endpoint Example | Requirements |
| --- | --- | --- |
| List key metadata | `GET /api-keys` | Return only ID, label, owner, scope, status, expiration; never return secrets. |
| Create key | `POST /api-keys` | Strong auth, permission check, generate secret once, and display securely. |
| Revoke key | `POST /api-keys/{id}/revoke` | Check owner/admin, CSRF if cookie-based, reason code, audit. |
| View status | `GET /api-keys/{id}` | Authorize by tenant/owner; never leak secret/verifier. |
| Rotate | `POST /api-keys/{id}/rotate` | Create new key, manage cutover, and revoke old key per policy. |

Key management endpoints are high-privilege surfaces. Protect against IDOR, CSRF, replay of management operations, and API abuse. If a revoke request is retried due to a timeout, the outcome should be idempotent: the key remains revoked, without creating new secrets or restoring status.

Do not place secrets in paths/query strings because URLs can appear in access logs, browser history, proxies, or `Referer` headers. Secrets should be transmitted only over TLS in protocol-appropriate headers/bodies and never logged.

## 13. Observability, auditing, and measuring revocation effectiveness

Key management events should record:

- Key ID, owner, tenant, and environment.
- Actor requesting revocation and the actor's authentication/authorization source.
- Request timestamp, commit timestamp, revocation reason, and result.
- Number of verifiers/gateways receiving invalidation, propagation latency, and consumer errors.
- Requests rejected due to revoked/expired/suspended keys; store only minimal metadata.

**Never log raw API key secrets, sensitive hashes/verifiers, access tokens, or session cookies.** Logs need restricted access, retention, and tamper-detection capabilities. When correlating events, use key IDs or non-authenticating reference IDs.

Useful metrics:

| Metric | Question |
| --- | --- |
| **Revocation propagation latency** | How long from commit until the last verifier rejects the key? |
| **Revocation coverage** | How many gateways/regions/services applied the event? |
| **Old-key request count** | After revocation, where and how often is the old key still tried? |
| **Rotation completion** | How many workloads switched to the new key before the deadline? |
| **False revocation / service impact** | Were any valid keys mistakenly revoked or workloads disrupted? |
| **Unmanaged key inventory** | Are there keys missing clear owner, scope, or expiration? |

A system might report “revoke API succeeded,” yet if one region still accepts the old key, the incident is not fully contained. Track **actual enforcement at the verification point**, not only status in the management console.

## 14. Real-world scenario: API key leaked in a repository

A development team accidentally commits a production API key with scope `reports:read` to a public repository. The key is used by three workers running across two regions. The API gateway caches valid key results for 10 minutes.

### Analysis

| Issue | Risk | Action |
| --- | --- | --- |
| Secret exposed publicly | Anyone may have copied the key. | Treat the key as leaked; do not wait to prove who used it. |
| Three workers sharing one key | Hard to determine which workload made requests. | Issue separate keys per worker/service after the incident. |
| 10-minute gateway cache | Old key may still be accepted after registry revocation. | Invalidate caches, lower TTL / use online lookup per risk policy, check both regions. |
| Secret still in Git history | Deleting the latest commit does not remove history/fork copies. | Revoke the key; clean up repository and run secret scanning per procedure. |
| Read-only reports scope | Blast radius is bounded, yet data remains sensitive. | Audit data accesses, exports, and anomalous requests. |

### Response sequence

1. Identify the key ID from secret-masked metadata/logs.
2. Revoke the old key in the registry and emit events to gateways.
3. Verify both regions reject the old key; do not check only the dashboard.
4. Create separate new keys for each worker with narrow scopes and appropriate lifetimes.
5. Place the new keys into the secret manager/CI secret store, deploy, and test.
6. Audit requests during the window the key may have been exposed.
7. Remove the secret from current source and address repository history per policy; remember removing from Git does not replace revocation.
8. Enable secret scanning and check other credentials that may have been committed together.

**Question:** If the key line is removed from the latest commit, is revocation still necessary? **Yes.** Old copies may still exist in Git history, forks, caches, or others' clones. Only revoking at the verifier stops the key from being accepted.

## 15. Key revocation design checklist

- [ ] Every API key has a distinct ID, owner, tenant, environment, scope, and explicit expiration.
- [ ] Secrets are randomly generated with sufficient strength, displayed/distributed securely, and not stored in plaintext unless necessary.
- [ ] Server checks status, expiry, secret verifier, owner, and scope before letting requests proceed.
- [ ] Can revoke a single specific key, all keys of an owner, or a tenant scope per policy.
- [ ] Revoke operations are authorized, re-authenticated when needed, protected against CSRF/IDOR, and audited.
- [ ] Revoked status is committed atomically and cannot be re-enabled outside approved workflows.
- [ ] Caches/gateways/regions have invalidation, TTLs, and reconciliation; propagation objectives are measured.
- [ ] Behavior when registry/event services are unavailable is defined according to risk.
- [ ] Rotation includes creating a new key, updating workloads, verifying, and revoking the old key.
- [ ] Leaked keys are revoked immediately per incident policy; removing from repositories does not replace revocation.
- [ ] Other refresh tokens/sessions/API credentials are reviewed if the key could have been used to create them.
- [ ] Logs contain no secrets; dashboards track propagation latency and requests using old keys.
- [ ] Post-revocation request tests exist across all regions/gateways alongside race/retry tests.

## 16. Self-check questions

**Q1.** Why does deleting an API key from a configuration file or repository not equal revocation?

**Hint:** The server may still accept the old secret; copies may also remain in Git history, forks, logs, or clones.

**Q2.** An API key is marked revoked in the database, but the gateway caches active status for 10 more minutes. Can the key be declared instantly disabled?

**Hint:** No. Invalidation or TTL bounds are needed, along with measuring latency and defining maximum effective time.

**Q3.** Why are rotate and revoke two distinct actions?

**Hint:** Rotate replaces a key via a transition process; revoke invalidates a specific key. Normal rotation can include a transition window, while leaked keys require rapid revocation.

**Q4.** When one key is leaked, must all API keys of the organization always be revoked?

**Hint:** Not necessarily. Determine the scope of owner, tenant, environment, issuer, and privileges; expand revocation if the issuing system or root principal was compromised.

**Q5.** Why does an active API key still need scope and authorization checks?

**Hint:** Authentication identifies the principal; authorization decides which resources/actions the principal can access. Active does not mean unlimited rights.

**Q6.** If a revoke request is resent due to a timeout, what should happen?

**Hint:** The operation should be idempotent; the key stays in revoked status, without restoring access or unintentionally generating extra secrets.

## 17. Takeaways

**Key revocation is the mechanism that stops an API key from being accepted on the verification side.** Deleting a secret from a client or repository is insufficient; the server must update state, propagate the decision to every verifier, and bound cache latency. A sound design gives keys distinct IDs, manages owner/scope/expiry, authorizes revoke operations, supports rotation, handles incidents, and audits without exposing secrets. When a key is leaked, revoking the old credential, issuing a least-privilege new key, and verifying all gateways reject the old key are essential steps to close the risk.
