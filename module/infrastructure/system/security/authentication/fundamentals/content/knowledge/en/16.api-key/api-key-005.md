# Key rotation — Rotating API keys safely

**Key rotation** is the process of replacing an active API key with a new key, updating dependent components, and revoking the old key in a controlled sequence. The goal is to limit the duration and blast radius if a secret is leaked, respond to personnel/system changes, reduce risks from long-lived keys, and maintain uninterrupted service for legitimate clients.

An API key is typically a bearer credential: any party holding the key and accepted by an endpoint can send requests under the identity/permissions bound to that key. Therefore, rotation is part of the **credential lifecycle** in authentication. It must be tied to owner, purpose, permissions, expiration, secret storage location, distribution method, usage monitoring, and revocation workflow. Rotating a key without updating clients, or leaving the old key active indefinitely, does not resolve the risk.

## 1. Learning objectives

After this lesson, learners can:

1. Explain why API keys need rotation and distinguish rotation, renewal, replacement, and revocation.
2. Design a key format containing a key identifier and a high-entropy random secret.
3. Build a key inventory by owner, service, environment, scope, status, and usage timestamps.
4. Build a rotation workflow with creation, distribution, cutover, observation, and revocation phases.
5. Maintain availability when multiple instances, workers, and clients switch to the new key at different times.
6. Handle scheduled rotation, rotation due to suspected key compromise, and loss of secret access.
7. Protect keys in secret managers, CI/CD, logs, backups, and runtime configurations.
8. Write tests proving the new key works, the old key is revoked on time, and replayed/stolen keys are handled per policy.

## 2. What kind of credential is an API key?

An API key is a value issued by a system to a client or workload to identify and/or authenticate requests. It is usually an unpredictable string sent in a header, for example:

~~~http
GET /v1/reports HTTP/1.1
Host: api.studyhub.example
Authorization: Bearer sk_live_<secret>
~~~

This is an illustrative format only. API keys can be transmitted in a dedicated header such as `X-API-Key`, but secrets should not be placed in URL query strings because URLs commonly appear in access logs, browser history, proxy logs, analytics, and referrers.

**An API key is not automatically a user identity.** In many systems, it authenticates an integration, application, or workload. Nor does an API key fully describe access permissions on its own: the server must map the key to an owner, client identity, scope, tenant, environment, and policy. If a key has broad permissions, leaking it can lead to wide access even though requests still arrive over HTTPS.

### 2.1. Distinguishing secret API keys and public API keys

| Type | Purpose | Must it be kept secret? | Protection Method |
| --- | --- | --- | --- |
| **Secret API key** | Authenticates server-side integrations or workloads | Yes; whoever holds the key can exercise the permissions bound to it | Secret manager, scope restrictions, rotation, auditing, and revocation. |
| **Public/client API key** | Identifies a project/app or enforces rate limits on public clients | Cannot be treated as secret when embedded in browsers/mobile apps | Domain/app restrictions, quotas, abuse detection; never grant sensitive permissions based solely on this key. |

Do not embed secret API keys in frontend JavaScript, decompilable mobile apps, repositories, or publicly released config files. If an SDK asks for a public API key, verify whether the provider defines that key as a public identifier or a bearer credential with real access privileges.

### 2.2. API keys and other credentials

| Credential | Typically Identified Principal | Characteristics |
| --- | --- | --- |
| API key | Integration/client/workload | Usually a bearer secret; simple, requires scope control and rotation. |
| User password | User | Knowledge factor; requires password KDF and is vulnerable to phishing. |
| Passkey/WebAuthn | User + authenticator bound to RP | Public-key signature bound to origin/RP ID; suitable for phishing-resistant user login. |
| Client certificate/mTLS | Workload/client possessing private key | Authenticates by proof of key possession; has its own certificate lifecycle and rotation. |
| OAuth access token | Client granted access to a resource | Has audience, scope, expiration, and dedicated issuance/revocation mechanisms. |

Do not use a static, broadly privileged, non-expiring API key to replace an entire workload identity or OAuth system when requirements call for delegation, user-level scopes, audiences, or short-lived tokens.

## 3. Why is rotation needed?

An API key can persist for a long time across many systems: source code, environment variables, pipelines, secret managers, containers, background jobs, backups, and logs. The more copies exist, the harder it is to know everywhere the key has appeared. Rotation replaces old credentials with new ones and limits the exposure window of potentially at-risk keys.

| Reason | Risk | Action |
| --- | --- | --- |
| Scheduled/policy rotation | Key lives too long, making leaks hard to detect | Replace key on a cadence based on risk and operational capability. |
| Staff/vendor offboarding | Former parties may still know the secret | Rotate or revoke keys within their access scope; review related permissions. |
| Key found in repo/logs/tickets | Secret may have been copied | Treat as compromised, emergency revoke/rotate, and investigate leak scope. |
| Architecture or environment change | Old key may still hold excess permissions | Create a new key with updated scope/owner/environment, then revoke the old key. |
| Suspected anomalous access | Unclear whether an attacker still holds the key | Revoke immediately when risk requires, issue a new key securely, and investigate. |
| Audit/compliance requirements | Need to prove lifecycle and accountability | Store metadata, approvals, rotation events, and revocation evidence. |

Scheduled rotation does not replace incident response. If a key is already leaked, waiting for the next scheduled rotation extends the time an attacker can access the system. Conversely, rotating too frequently without an inventory and automation can increase operational errors, pushing teams to store keys in insecure places.

## 4. Inventory: knowing which keys exist and who is accountable

Controlled rotation is impossible without knowing where a key is used. Every key should have management metadata, free of plaintext secrets:

| Metadata Field | Meaning |
| --- | --- |
| `key_id` / prefix | Non-secret identifier to look up the key; never use as authentication proof. |
| Owner/team | Team accountable for the application or integration. |
| Client/workload | Component actually using the key. |
| Environment | Development, staging, production, or corresponding tenant. |
| Scope/permissions | Set of allowed APIs/actions; following least privilege. |
| Created/activated/expires/revoked at | Lifecycle timestamps. |
| Last used at | Usage signal; stored per policy and telemetry accuracy. |
| Status | Pending, active, retiring, revoked, or expired. |
| Rotation generation | Version/generation to distinguish old and new keys. |
| Distribution reference | Secret manager path/reference or distribution mechanism, not the secret itself. |

Every key needs a **specific owner**. Keys with no owner, no last-used evidence, or shared ambiguously across multiple systems are signs requiring review. Do not delete a key simply because no traffic appears over a short period if the workload runs monthly/quarterly; check run schedules and the owner before revoking.

### 4.1. Each integration should have its own key

Avoid sharing a single key across multiple applications, teams, or environments. If one client is compromised, separate keys allow revoking the exact integration and limiting blast radius. Separate dev/staging/production; never use production secrets on personal developer machines or in test fixtures.

If multiple workloads need to call an API, consider workload identity, mTLS, or OAuth client credentials instead of a shared key. If API keys are still used, issue separate keys per workload with least-privilege scopes.

## 5. Key format design and verifier storage

A useful format separates **key identifier** and **secret**:

~~~text
sk_live_<key_id>.<random_secret>
~~~

- A prefix such as `sk_live_` indicates type/environment at the display level; never use the prefix as a substitute for server-side checks.
- `key_id` is a random or unpredictable identifier used for record lookup. It is not a secret.
- `random_secret` is generated with a CSPRNG at sufficient entropy, never an incrementing string, timestamp, weak UUID, or client info.

The server looks up the record by `key_id`, then verifies the secret appropriately. Because API key secrets should have high entropy and be server-generated, a common choice is storing an **HMAC/hash verifier** rather than the plaintext secret, with the pepper/HMAC key managed separately in a KMS/HSM or secret manager. During verification, the server computes the verifier from the received secret and compares safely. If keys are user-chosen or low-entropy, consider a password KDF; do not mechanically apply a fast hash to weak secrets.

Conceptual record example:

~~~text
ApiKeyRecord:
  key_id
  secret_verifier
  verifier_version
  owner_id
  client_id
  environment
  scopes
  status
  created_at
  activated_at
  expires_at
  last_used_at
  revoked_at
  rotation_generation
~~~

Do not store plaintext secrets just to redisplay them later. When creating a key, show the secret once and require the client to store it in a secret manager. If a user loses the secret, issue a new key and revoke the old one per policy instead of providing the old secret again.

### 5.1. Safe secret comparison

- Use standard cryptographic libraries and compare verifiers with a constant-time function where appropriate.
- Never write secrets or sensitive verifiers into logs, traces, exceptions, metric labels, or audit events.
- Bound header/request length before computing verifiers to avoid unbounded resource consumption.
- Separate metadata read permissions from secret management permissions; operators do not need to view plaintext secrets.
- Protect HMAC/pepper keys with KMS/HSM and maintain a separate rotation process; do not place the pepper next to the verifier database.

### 5.2. Do not confuse key ID with permissions

`key_id` only helps locate the record. The server must retrieve status, owner, scope, tenant, and environment from trusted data. Never let clients send `role=admin`, `scope=*`, or `tenant_id` and trust them directly. All authorization decisions must be made server-side per policy.

## 6. Safe, low-downtime rotation workflow

A non-emergency rotation should typically include a **bounded overlap period**: the new key is created and distributed first; clients switch to the new key; the server observes traffic; then the old key is revoked. Overlap must not be extended indefinitely and must not be applied when the old key has suffered a severe compromise.

~~~mermaid
flowchart TD
    A["Inventory and identify owner/clients"] --> B["Create new key, pending status"]
    B --> C["Distribute secret via secret manager"]
    C --> D["Update client and deploy"]
    D --> E["Verify requests with new key"]
    E --> F["Observe old and new key traffic"]
    F --> G{"All valid clients migrated?"}
    G -->|No| H["Locate clients still using old key, assist migration"]
    H --> F
    G -->|Yes| I["Revoke old key"]
    I --> J["Verify old key is rejected"]
    J --> K["Close rotation, audit, and update inventory"]
~~~

### 6.1. Step 1 — Planning

Identify:
- Which key will be rotated and why (scheduled, owner change, scope update, or incident).
- Owner, every client/worker using the key, and secret storage locations.
- Affected endpoints, scopes, tenants, and environments.
- Maximum overlap duration, cutover timestamp, and accountable person.
- Success criteria, traffic observation method, and rollback handling.

If a key is suspected of leaking, treat it as an incident: do not prioritize a long overlap just for convenience. Immediate revocation may be required, accepting controlled disruption and issuing a new key after verifying the owner.

### 6.2. Step 2 — Creating the new key

The server creates a new key with:
- A new `key_id` and an independent random secret.
- Verified owner, client, environment, and scopes.
- Pending/active status per deployment workflow.
- Creation timestamp, expiration, and new generation.
- Audit event recording who requested, who approved, and why.

Never reuse the old secret or merely change the prefix. A new key must have a new secret with independent entropy.

### 6.3. Step 3 — Distributing the secret

Distribute the secret via a secret manager or controlled secure channel. Update CI/CD and runtime configuration so clients can fetch the new key without printing the secret to output.

Avoid:
- Sending keys in unprotected email/chat/tickets.
- Placing secrets on command lines, in URLs, source code, or public build artifacts.
- Printing environment variables in logs while debugging.
- Baking keys into images/container layers or uncontrolled long-lived caches.
- Storing keys in configuration files committed to repositories.

Use workload-identity access controls, audit secret reads, and configuration rollback mechanisms. When deploying, use secret references rather than passing secrets directly in manifests.

### 6.4. Step 4 — Migrating clients

Update clients to use the new key. For multi-instance systems, roll out in batches/canary:
1. Update one instance or a small group.
2. Verify requests succeed with the right scopes.
3. Monitor 401/403 errors, latency, and business metrics.
4. Expand to remaining instances.
5. Check scheduled workers/jobs and infrequently active clients.

Do not send both old and new keys in the same request as a “backup”; the server must identify which credential was presented and audit accurately. If a client supports active/next key config, define clear precedence and avoid accidentally sending both.

### 6.5. Step 5 — Bounded overlap and observation

During transition, the server can accept both old and new keys for a defined window. Each request must be authenticated by **one specific key**, after which the server applies the corresponding scopes. Record the key ID used, client, and outcome; never record the secret.

Monitor:
- Ratio of requests using the new key versus the old key.
- Owners/clients still sending with the old key.
- Failed requests after cutover.
- Unusual sources continuing to use the old key.
- Infrequently running batches/jobs not yet updated.
- Any unplanned scope/permission changes.

Set deadlines and assign owners for each remaining client. Do not extend overlap merely because you do not know where the old key is still used; trace owners and dependencies.

### 6.6. Step 6 — Revocation and verification

Once cutover conditions are met, transition the old key to revoked status. The server must reject requests using that key even if the secret remains in a client. Directly test the old key and observe traffic after revocation.

If a legitimate client is still using the old key, decide rollback/migration based on risk:
- For routine rotation with no compromise, the old key may be temporarily restored for a very short, approved window with a hard deadline.
- If the old key was leaked, do not restore it to reduce errors; fix the client or issue another new key.
- Afterward, delete the old secret from the secret manager per retention policy, while keeping metadata/audits needed for investigation.

## 7. Key states and state transitions

A state machine prevents keys from staying active indefinitely or being revoked prematurely:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create new key
    Pending --> Active: Approved/activated
    Pending --> Revoked: Canceled before use
    Active --> Retiring: Start rotation
    Retiring --> Revoked: Overlap ended and cutover
    Active --> Revoked: Compromise or emergency revoke
    Active --> Expired: Expired per policy
    Retiring --> Revoked: Compromise detected
    Revoked --> [*]
    Expired --> [*]
~~~

| State | Does the server accept it? | Meaning |
| --- | --- | --- |
| Pending | No, unless designed with explicit verification | Key created but not yet permitted for use. |
| Active | Yes | Current operational credential. |
| Retiring | Yes, within the approved overlap period | Transitioning; requires monitoring and a deadline. |
| Revoked | No | Revoked; cannot be reactivated unless explicitly permitted by policy. |
| Expired | No | Expired. |

Do not use a vague `active` boolean to represent all states. Store transition timestamps, actor, reason, and generation. A revoked key should be treated as terminal; if usage must resume, create a new key.

## 8. Rotation in distributed systems

Rotation is often hard because clients and servers do not update simultaneously. Components may span many pods, VMs, workers, queue consumers, cron jobs, serverless functions, and external partners.

### 8.1. Update server before client or client before server?

With controlled overlap, the server must recognize the new key before clients switch to it. A common sequence:
1. Server adds the new key record in an allowed status.
2. New secret is distributed.
3. Clients gradually transition to the new key.
4. Server observes and confirms the old key has no legitimate traffic left.
5. Server revokes the old key.

If the old key is compromised, the order changes: revoke immediately, then recover clients with a new key. Never keep an exposed key active just to wait for every client to update.

### 8.2. Caches and replicas

If key status is cached across multiple API instances, revocation may not take effect instantly. Define:
- Maximum cache TTL.
- Invalidation/event-publishing mechanism upon revocation.
- Behavior when the cache or database is unavailable.
- State propagation time across all regions.
- How concurrent requests at revocation time are handled.

For high-privilege keys, centralized status checks or short caches may be needed. If using caches, quantify the window during which a revoked key could still be accepted and accept that risk explicitly in policy.

### 8.3. Timing synchronization and run schedules

Infrequently running jobs can miss the overlap window. Inventory weekly/monthly scheduled batches, data-recovery jobs, and seasonal integrations. Expiration/overlap windows must reflect actual usage cycles, not only continuous traffic.

## 9. Emergency rotation when a key is leaked

When a secret appears in a public repository, log, ticket, lost personal device, or untrusted source, assume the key is compromised until proven otherwise.

Response procedure:
1. **Classify and isolate:** identify key ID, owner, scope, environment, tenant, and affected systems.
2. **Fast revocation:** revoke the key on the server or narrow scopes immediately if needed; do not wait for scheduled rotation.
3. **Issue new credential:** create a new key with least-privilege scope and distribute via a controlled secret manager.
4. **Recover clients:** update integrations and verify new requests; if an attacker still has access to the environment, remediate the intrusion source before reissuing.
5. **Hunt for abuse:** query audit logs by key ID, IP/source, endpoint, time, and action; assess accessed data.
6. **Rotate related secrets:** check other keys sharing secrets, service accounts, tokens, database credentials, or pipeline secrets that could have been exposed together.
7. **Notify and preserve evidence:** follow incident policy, preserve needed audits, and omit secrets from reports.
8. **Postmortem:** identify root cause, fix storage/distribution, add guardrails, and update inventory.

Do not assume deleting a key from a repository eliminates the danger. Git history, forks, caches, build logs, and clones may still hold the value. **Revoke/rotate is the primary action; deleting copies is the follow-up exposure-reduction step.**

## 10. Protecting API keys in use

Rotation does not replace per-request controls. Systems should:
- Use HTTPS/TLS and authenticate requests server-side.
- Pass keys in headers, avoiding query strings.
- Restrict scope, tenant, endpoint, method, and quota.
- Rate limit by key ID, owner, client, and source signals.
- Bind keys to clients/workloads rather than a single shared string.
- Support expiration and revocation.
- Never write secrets to logs; mask `Authorization` headers at proxies/APM.
- Alert when keys are used from unexpected environments/sources.
- Use mTLS, OAuth, or workload identity when stronger binding than a bearer key is needed.

API keys are usually bearer credentials: if an attacker obtains a key, they can use it from another client until the key is restricted or revoked. IP allowlists can serve as an extra layer but should not replace key authentication, scope, and monitoring; IPs can also change or be shared.

## 11. Authentication and rotation pseudocode

Example request verification logic:

~~~text
authenticateApiRequest(request):
    keyId, presentedSecret = parseAuthorizationHeader(request)
    record = keyStore.lookup(keyId)

    if record is missing:
        rejectUnauthorized()

    if record.status not in allowedStatuses:
        rejectUnauthorized()

    if record.expiresAt <= now:
        rejectUnauthorized()

    candidateVerifier = verifierFor(presentedSecret, record.verifierVersion)
    if not constantTimeEqual(candidateVerifier, record.secretVerifier):
        recordFailedAttempt(keyId, request.source)
        rejectUnauthorized()

    enforceRateLimit(record.keyId, record.ownerId, request.source)
    enforceScopeAndTenant(record, request.method, request.path)
    auditUse(keyId, request.endpoint, request.result)
    allowRequest()
~~~

This example omits details of parsing, caching, database transactions, error handling, and key management. Do not return differing errors that help attackers probe whether a key ID exists. Apply rate limits before and after appropriate steps, and avoid logging `presentedSecret` or including it in exceptions.

Logical rotation flow:

~~~text
rotateKey(oldKeyId, owner, client, reason):
    authorizeRotationRequest(owner, oldKeyId)
    verifyApprovalsIfRequired(reason, oldKeyId)

    newSecret = secureRandomSecret()
    newKeyId = createUniqueKeyId()
    newRecord = createPendingRecord(
        newKeyId, verifier(newSecret), owner, client,
        leastPrivilegeScopes(oldKeyId), nextGeneration(oldKeyId)
    )
    storeSecretOnceInSecretManager(newKeyId, newSecret)
    activateAccordingToPolicy(newRecord)

    notifyOwnerAndClient(newKeyId)
    observeNewKeyTraffic()
    waitUntilCutoverCriteriaOrDeadline()

    if oldKeyCompromised:
        revoke(oldKeyId)
    else if allExpectedClientsMigrated:
        revoke(oldKeyId)
    else:
        escalateMigrationBlocker()

    verifyOldKeyRejected(oldKeyId)
    auditRotation(oldKeyId, newKeyId, reason)
~~~

In real implementations, do not keep secrets in variables/traces longer than necessary; ensure record creation, verifier storage, secret distribution, and activation maintain consistent state. If storing the secret in the secret manager fails, the key must not be activated or reported as successfully distributed.

## 12. Testing and acceptance criteria

| Test Case | Expected Result |
| --- | --- |
| New key created with new key ID and secret | New key authenticates once active; secret shown only once. |
| Wrong new secret or nonexistent key ID | Request rejected; does not reveal valid key IDs. |
| Old key in retiring status within overlap | Accepted per policy, recording the key ID used. |
| Old key after revocation | Rejected across all instances/regions within revocation SLA. |
| New key has narrower scope | Can only call permitted endpoints/actions; inherits no excess permissions from old key. |
| Client fails to migrate before deadline | Generates alerts and handles per policy; overlap is not extended indefinitely. |
| Rotation occurs while worker/cron job is inactive | Job is identified in inventory and updated before running or safely blocked. |
| Two concurrent rotation requests for the same key | Concurrency/idempotency controls prevent unexpected extra generations. |
| Secret enters logs/traces | Tests detect/redact; no secret values stored. |
| Key leaked requiring emergency revoke | Revocation ignores overlap window; new requests with old key are rejected. |
| Cache has not received revoke event yet | Stale acceptance window stays within policy bounds; invalidation tested. |
| Secret manager unavailable during key creation | Key is not marked active/distributed; transaction handled safely. |
| API key in query string | Rejected or unsupported; logs/proxies contain no secrets. |
| Public API key copied from browser | Cannot be used alone to access sensitive endpoints. |
| Expired key | Server rejects and returns a standardized response. |
| Owner's privileges revoked | Related keys reviewed/revoked per policy and audited. |

## 13. Lab exercise: rotation for StudyHub

**Context:** StudyHub has an API for partners to sync class rosters. The `campus-sync-prod` integration uses a secret API key in production. There are three workers running across two regions, one weekly cron job, and one external partner. The current key has read/write access to all class data, has no clear owner, and has no expiration date.

### 13.1. Tasks

1. **Inventory:** identify owner, clients, regions, cron job, partner, scope, and current key storage locations.
2. **Reduce privileges:** create a new key with only the scope needed for sync operations; separate read/write if business rules permit.
3. **Plan rotation:** define overlap, cron schedule, partner update window, cutover criteria, and accountable owner.
4. **Distribute:** use a secret manager, update workers via canary rollout, and verify each region.
5. **Observe:** track old/new key IDs, failed requests, scopes, and anomalous activity.
6. **Revoke:** revoke the old key, test rejection in both regions, and update inventory and audits.
7. **Handle compromise:** write a dedicated branch for the scenario where the current key appeared in a public repository; identify what must be revoked immediately.

### 13.2. Self-assessment questions

1. Why is an API key typically considered a bearer credential?
2. How do key ID and secret differ? Which component can appear in logs?
3. Why shouldn't one API key be shared across dev, staging, and production?
4. What is the benefit of overlap, and when should it not be used?
5. How do you know all clients have switched to the new key if a cron job runs weekly?
6. If the old key is leaked, why shouldn't you wait for overlap to finish?
7. How do caches and replicas affect revocation propagation time?
8. Why must rotation combine least privilege and owner inventory?
9. How does a public API key in a browser differ from a secret API key?
10. How do you prove the old key is no longer accepted after rotation?

**Completion criteria:** Learners can build an inventory, create an independent new key, migrate clients under control, prove the old key is rejected, handle compromise scenarios, and explain owner responsibilities at each stage. Rotation is considered complete only when **all dependencies have been handled, the old key is revoked, and results are audited**.

## 14. Operations and tracking metrics

Useful metrics:
- Count of active/retiring/pending/revoked keys by environment and owner.
- Count of keys without an owner, expiration, or last-used evidence.
- Key age and time from creation to rotation.
- Ratio of requests using the old key during overlap.
- Time from revoke request until all instances reject the key.
- Number of client errors after cutover and recovery time.
- Number of key leak incidents, leak sources, and containment time.
- Number of keys with broader scopes than needed or shared across multiple workloads.

Audit logs should record key ID, owner/client, timestamp, endpoint/action, outcome, and rotation/revocation reason. Do not record secrets, raw `Authorization` headers, or sensitive verifiers. Restrict audit access, apply appropriate retention, and synchronize clocks across services.

Set alerts for ownerless keys, overdue keys, retiring keys past deadline, old keys still used after cutover, and production keys called from unexpected sources. Operations must have clear ownership and playbooks for both scheduled and emergency rotation.

## 15. Further reading

- **OWASP Secrets Management Cheat Sheet**: storing, distributing, rotating, and revoking secrets.
- **OWASP REST Security Cheat Sheet**: credential transport, HTTPS, authentication, and API protection.
- **NIST SP 800-57**: principles of cryptographic key material lifecycle management; reference when managing cryptographic keys and related systems.
- **Cloud provider secret manager/KMS documentation**: IAM, versioning, rotation hooks, auditing, and caching.
- **OAuth 2.0 Security Best Current Practice**: when replacing static API keys with access tokens, client credentials, or sender-constrained mechanisms.
- **OWASP ASVS**: turning secret management and authentication requirements into verification criteria.

When applying to a real product, identify whether a key is a bearer secret or a public identifier, its owner and blast radius, configuration propagation time, how to revoke across all instances, and compliance requirements. **Safe rotation is not just generating a new string: it is migrating every dependency under control and proving the old credential is no longer valid.**
