# Rotation with Overlap and Migration

An API key is a bearer credential: any party possessing a valid key can send requests within the scope of permissions granted to that key. Therefore, a key needs a clear lifecycle, restricted permissions, and the ability to be replaced when due, when ownership changes, or when exposure is suspected. Replacing keys all at once without a transition plan can disrupt running clients. Keeping old keys indefinitely to avoid disruption leaves the risk of old credentials open indefinitely as well.

The **rotation with overlap** strategy solves the transition problem by allowing both the old key and the new key to remain valid during a controlled time window. Clients gradually migrate to the new key; the system observes usage of each key; after confirming migration is complete, the old key is revoked. Overlap must have a specific expiration and completion criteria. When a key is compromised, perform an emergency revocation rather than maintaining overlap to wait for clients to switch.

## 1. API keys and why rotation is necessary

An API key typically identifies an application, integration, or workload calling an API. It can represent a technical client or a service account, but it should not be assumed to prove the identity of a specific human user.

A good API key has these characteristics:

- Generated using a Cryptographically Secure Pseudorandom Number Generator (CSPRNG), with sufficiently large entropy.
- Bound to an integration/service account and a specific set of permissions.
- Has status, creation time, expiration, last-used timestamp, and owner information.
- Can be revoked independently without replacing every other credential of the integration.
- Only displays the full secret upon creation; afterward the system cannot read the original secret back.
- Transmitted over TLS and placed in headers, not in URLs or logs.

Rotation reduces the time window during which a secret can be abused if it was copied, misstored, or exposed. It also supports operations staff changes, environment migrations, provider changes, cryptographic policy changes, or compliance requirements on credential age.

Rotation does not replace other controls. A newly issued key with system-wide admin privileges is still dangerous. Each key needs scope, tenant, quota, resource limits, and data permissions appropriate to the workload using it.

## 2. Distinguishing scheduled rotation, migration, and emergency revocation

These three activities have different goals and handling procedures:

| Activity | Goal | How the old key is handled |
|---|---|---|
| Scheduled rotation | Replace credentials on a schedule or key-age policy | Provide a short overlap with an end deadline and track migration |
| Migration | Move clients to a new mechanism/key or new API version | Old key may be maintained during an approved transition window |
| Emergency revocation | Block a leaked, stolen, or abused credential | Revoke immediately; do not wait for overlap if continuing to accept the key creates risk |

Do not use a scheduled rotation process to handle a compromised-key incident. Overlap in that situation means continuing to accept a credential that an attacker may already possess.

## 3. Data model and state of an API key

Do not overwrite the old secret in the same record and lose the ability to determine which key a client is using. Each new key issuance should create an independent credential record linked to the same integration or service account.

A key record can store the following metadata:

| Field | Purpose |
|---|---|
| `key_id` | Public identifier for looking up the key; not a secret |
| `integration_id` | Technical owner of the key |
| `secret_verifier` | One-way verification value; never store the original secret |
| `status` | Status such as `PENDING`, `ACTIVE`, `RETIRING`, `REVOKED`, `EXPIRED` |
| `scopes` | Functional permissions of the key |
| `created_at` | Issuance timestamp |
| `not_before` | Timestamp when validity starts if scheduled for activation |
| `expires_at` | Maximum expiration timestamp |
| `retire_at` | Overlap deadline for the old key |
| `last_used_at` | Most recent observed usage |
| `revoked_at` | Revocation timestamp |
| `created_by` | Actor who requested key issuance |

States should have clear transition rules:

```mermaid
stateDiagram-v2
    [*] --> PENDING: create
    PENDING --> ACTIVE: activate
    PENDING --> REVOKED: cancel
    ACTIVE --> RETIRING: start rotation
    ACTIVE --> REVOKED: revoke
    ACTIVE --> EXPIRED: expiry reached
    RETIRING --> REVOKED: overlap ended
    RETIRING --> EXPIRED: expiry reached
    RETIRING --> ACTIVE: cancel planned rotation
    REVOKED --> [*]
    EXPIRED --> [*]
```

This is a reference model. If a key is revoked due to an incident, never allow transitioning backward from `REVOKED` to `ACTIVE`. When another credential is needed, create a new key. The `RETIRING` state means the key is still accepted within a defined ending window; it does not mean the key stays active indefinitely.

### 3.1. Key format and secret storage

A format that helps identify the environment and look up the record can be used:

```text
ak_live_kid_7Qp...secret-random...
```

Where:

- `ak_live` is a prefix indicating key type or environment.
- `kid_7Qp...` is the lookup key ID/prefix, not the secret part.
- The secret part is generated randomly with high entropy.

Actual formats must avoid exposing sensitive information in prefixes. Prefixes help detect keys in logs or code repositories without printing the full secret, though logs still must be controlled.

Because API keys are randomly generated with high entropy, the system can store the verifier using HMAC-SHA-256 with a pepper located outside the database, such as in a KMS or secret manager. When verifying, look up by `key_id`, compute HMAC over the submitted secret, and compare verifiers using constant-time comparison. Never store the original secret, never return the secret via list/detail APIs, and never write it to logs.

Illustrative example:

```java
byte[] createVerifier(String secret, SecretKey pepper) {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(pepper);
    return mac.doFinal(secret.getBytes(StandardCharsets.UTF_8));
}

boolean matches(byte[] expected, byte[] supplied) {
    return MessageDigest.isEqual(expected, supplied);
}
```

This snippet only illustrates verifier creation and comparison; actual implementations must manage peppers, encoding, cryptographic errors, verifier versions, and pepper rotation. Never hard-code a secret in source code. If the pepper is changed, there must be a plan to migrate verifiers or reissue keys because the system cannot recover original secrets from verifiers.

### 3.2. Display the secret once

When creating a new key, the admin API can return the full secret exactly once. The administrator must transfer it into a secret manager or secure workload configuration. Subsequent metadata reads return only `key_id`, status, scopes, expiration, and usage timestamps; never return the secret.

If a client loses the secret before installation, create a new key and revoke the unused key. There is no "view key again" feature from database verifiers. This mechanism reduces the impact if the metadata database is accessed without authorization.

## 4. What is overlap and why must it be bounded?

Overlap is the period during which both the old key and the new key are accepted by the API. During this time, workloads have enough time to update configuration, deploy new versions, and confirm requests have switched to the new key.

Example timeline:

```mermaid
gantt
    title API Key Rotation with Overlap
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Server
    Issue new key and accept both       :a1, 2026-11-18, 3d
    Monitor old key during overlap      :a2, after a1, 7d
    Revoke old key                      :milestone, a3, after a2, 0d
    section Client
    Install new key in secret manager   :b1, 2026-11-18, 2d
    Deploy and verify                   :b2, after b1, 4d
```

Dates in the diagram are only examples. The overlap window must be based on actual deployment times, number of clients, rollback capability, and key sensitivity. The longer the window, the longer the old key can continue to be used; too short a window can disrupt clients that have not yet updated.

Principles:

- Set a specific `retire_at` for the old key as soon as rotation begins.
- Both the old key and new key must still obey their respective scopes, quotas, tenants, and expiries.
- Only the new key is distributed to new workloads after migration starts.
- Clients switch to the new key and do not send both keys simultaneously in the same request.
- Observe usage by key ID to see which clients are still using the old key.
- When overlap ends, the server revokes the old key automatically or through a defined confirmation step.
- If the old key shows signs of exposure, revoke it immediately and handle unmigrated clients using the incident procedure.

## 5. Zero-downtime scheduled rotation procedure

### Step 1: Inventory clients and blast radius

Before issuing a new key, identify:

- The integration/service account using the old key.
- Workloads, environments, and application versions consuming the key.
- Technical owners and contact channels for each client.
- Current scopes, tenants, IP/network restrictions, and quotas.
- API call frequency, deployment windows, and ability to update config without restarting.
- Maximum allowed overlap duration and how offline clients are handled.

If one key is shared across multiple unrelated applications, treat that as a design flaw to fix. Each workload should have its own credential so it can be migrated, permission-scoped, and revoked independently.

### Step 2: Create the new key

Generate a new secret with a CSPRNG, attach it to the same integration, and grant only the needed scopes. The new key should have its own `key_id`, creation time, expiry, and initial status per workflow. Record who created it and the reason for rotation.

Do not reuse the old secret, and do not generate keys from timestamps, application names, predictable UUIDs, or derivable data. If the old key had overly broad permissions, this is the time to narrow scopes with a clear migration plan. However, do not silently alter permissions of running clients if that could break business contracts; evaluate and notify in advance.

### Step 3: Enable overlap on the server side

Store the new key as an independent credential. Transition the old key to `RETIRING` with `retire_at`, while still allowing authentication until the deadline. The server must verify each key against that key's own status and expiration.

Example state during the overlap window:

| Key | Status | `retire_at` | Accepted? |
|---|---|---|---|
| Old key | `RETIRING` | 2026-11-28T00:00Z | Yes, until the deadline if not yet revoked |
| New key | `ACTIVE` | Not applicable | Yes, until `expires_at` |

Do not store a single `current_api_key` value on the integration if that design forces the new key to overwrite the old key. An integration can have multiple valid keys for a period, though the count must be capped and every key managed separately.

### Step 4: Distribute the new key securely

Deliver the secret to the right person or workload via a secret manager, secure distribution channel, or approved provisioning mechanism. Avoid sending via regular chat, public tickets, unencrypted email, query strings, or CI/CD logs.

Clients should store keys in a secret manager or the platform's secret config management system. Do not commit secrets to Git, Docker images, sample config files, frontend bundles, or environment variables printed to logs. Secret read permissions must be restricted to the workloads that need them.

### Step 5: Switch clients to the new key

Clients update their secrets according to their deployment procedures. During overlap, the server accepts both keys, but each request sends only one credential. This allows accurate tracking of which key is used and avoids ambiguous behavior when both appear together.

Example header:

```http
GET /api/v1/orders
X-API-Key: ak_live_kid_new_...secret...
```

Header names are examples per the API contract. A custom scheme in `Authorization` can be used, but it must be consistent. Do not place API keys in URL queries or paths because URLs often appear in access logs, browser history, proxy logs, analytics, and observability systems.

If a client supports updating secrets without restarting, still ensure changes are applied atomically: new requests use the new key, and in-flight requests can complete within timeout limits. If a restart or rolling deploy is required, roll out instance by instance to prevent all workloads from stopping simultaneously.

### Step 6: Track migration by key ID

On every successful authentication, the system should record `key_id`, integration, endpoint/action, and timestamp at the necessary level. Never log the secret. From this data, operations teams know which clients have switched to the new key and where the old key is still used.

Things to track:

- Successful requests by key ID and by client.
- `last_used_at` of each key.
- Ratio of requests from the new key versus the old key.
- Endpoints or workloads still using the old key.
- Authentication errors after the client reported completing the switchover.
- Abnormal traffic from the old key during overlap.

Avoid writing to the database on every single request just to update `last_used_at` under heavy traffic. Updates can be batched by time window, sampled, or sent via a separate metrics pipeline, while retaining sufficient accuracy to decide when to revoke the old key.

A key without a recent `last_used_at` is not necessarily safe to revoke immediately. The client could be a monthly job, a standby system, or an event-triggered workload. Reconcile with operating schedules and owners before ending overlap.

### Step 7: Confirm and revoke the old key

Before the deadline, summarize usage by key ID, confirm with owners of remaining active workloads, and announce the revocation milestone. If clients are no longer using the old key and the new key is verified stable, revocation can happen earlier.

When the deadline arrives:

1. Transition the old key to `REVOKED` or an equivalent terminal status.
2. Invalidate the key across all nodes/gateways and purge authentication caches per the revocation SLA.
3. Verify requests using the old key are rejected.
4. Monitor client errors and confirm no legitimate workloads remain impacted.
5. Retain metadata for auditing per retention policy, while deleting verifiers once operational/legal needs expire.

Revoking the old key is a security change that must be verified with real requests, not merely assumed complete after updating status in the database.

## 6. Example state progression during migration

Suppose integration `warehouse-sync` is using key `key-2026-01`. The system issues `key-2026-02` and allows a 10-day overlap.

| Time | Old key | New key | Action |
|---|---|---|---|
| Day 0 | `ACTIVE` | None yet | Initial state |
| Day 1 | `RETIRING` | `ACTIVE` | Issue and distribute new key; set retire deadline Day 11 |
| Days 2–5 | `RETIRING` | `ACTIVE` | Client rolling-deploys new key; monitor usage |
| Days 6–10 | `RETIRING` | `ACTIVE` | Verify only standby workloads remain on old key; remind of deadline |
| Day 11 | `REVOKED` | `ACTIVE` | Revoke old key and verify rejection |

Throughout the process, two keys belonging to the same integration can share identical scopes. If the new key needs different scopes, treat that as a separate permission change and test before migration. Never use rotation to accidentally expand permissions.

## 7. Handling rollback when migration fails

Rollback needs to be designed before starting. If the new client cannot connect due to misconfiguration, certificates, network issues, or deployment errors, falling back to the old config during the overlap window may be necessary.

A controlled rollback procedure:

1. Halt the new client rollout and determine the root cause.
2. Verify the old key is still within its validity window, unrevoked, and shows no signs of compromise.
3. If safe, revert affected workloads to the old key within the overlap window.
4. Keep the new key in `ACTIVE` or `PENDING` depending on design; do not reissue the old secret.
5. Fix the issue, redeploy the new key, and resume migration.
6. Update the overlap end date per approval; never extend automatically forever.

If the old key was already revoked due to exposure, never reactivate that key for rollback. Issue another new key and handle clients under the incident procedure. If the new key is exposed during migration, revoke the new key, create another key, and assess whether the old key remains safe enough to continue temporarily.

## 8. Emergency rotation when a key is leaked

When key exposure is suspected, prioritize blocking further use. Do not maintain overlap just to allow migration time if an attacker could be using the old key.

An incident handling procedure can include:

1. Identify `key_id`, integration, scopes, and resources the key can access.
2. Revoke the key immediately at the authentication source and gateways; invalidate caches per the emergency SLA.
3. Issue a new key over a secure channel for legitimate workloads.
4. Narrow scopes, quotas, network restrictions, or object permissions if needed.
5. Inspect usage logs before and after the suspected leak time; look for abnormal access, exports, or modifications.
6. Rotate other secrets if there is evidence they were also exposed in the same environment.
7. Notify owners, preserve evidence, and complete the incident report per procedure.

If an API key is shared by multiple workloads, revocation can have wide impact. This is why every workload should have its own key and complete owner metadata. You cannot know which client is affected if everyone shares one secret.

## 9. APIs and operational mechanisms supporting rotation

A key management API should provide clear operations protected by dedicated administrative identities and audit trails. Illustrative design:

| Illustrative endpoint | Purpose | Controls |
|---|---|---|
| `POST /admin/integrations/{id}/keys` | Create new key | Admin authorized to manage the integration; extra verification for sensitive actions |
| `GET /admin/integrations/{id}/keys` | List key metadata | Never return secrets or verifiers |
| `POST /admin/integrations/{id}/keys/{keyId}/retire` | Set end deadline for old key | Require `retire_at`, audit actor and reason |
| `POST /admin/integrations/{id}/keys/{keyId}/revoke` | Revoke key | Permission check, audit, and cache invalidation |
| `GET /admin/integrations/{id}/key-usage` | View usage by key ID | Restrict data by tenant and role |

These endpoints are contract examples; names and methods must match the actual API. Do not let an API key being rotated issue new keys for itself or revoke other keys if doing so creates an uncontrolled trust loop. Credential management should use an administrative channel with strong authentication, narrow permissions, and optionally MFA/step-up authentication.

### 9.1. Concurrency handling and idempotency

Two administrators might click rotate at the same time, or a key-creation request might time out after the server already created the key. The management API needs to handle these cases:

- Use an idempotency key or operation ID for rotation creation requests so retries do not unintentionally issue multiple keys.
- Enforce a maximum cap on `ACTIVE`/`RETIRING` keys per integration.
- Use transactions or optimistic locking so two processes cannot schedule conflicting retirement deadlines.
- Store audit events for create, activate, retire, revoke, and overlap deadline changes.
- Return operation status so admin clients know how far rotation has progressed.

If the secret is displayed only once, a retry after the first response is lost must not expose the secret again. The API can return the created status and require issuing a new key if the secret was not safely saved on the client.

### 9.2. Caching and revocation propagation time

API gateways or services may cache verification results to reduce database queries. However, caching delays revocation effectiveness. Define a clear SLA—for example, a revoked key must be rejected within a maximum timeframe—then configure TTLs, cache invalidation, or push events accordingly.

Do not just update the database and assume every node knows the key is revoked. In multi-region systems, check replication lag, gateway caches, sidecars, and services. During an incident, a denylist/kill-switch mechanism distributed faster than regular caches may be needed.

If the authentication datastore is unavailable, do not accept a key that has never been verified. Policies for using cached verifiers must have clear time bounds, scope, and risk assessment. Never turn a dependency failure into a default-allow for all requests.

## 10. Testing rotation and migration

Testing needs to verify both service continuity and that the old key is genuinely eliminated on schedule.

| Scenario | Expected result |
|---|---|
| New key created | Secret displayed only once; metadata stored properly |
| New key not yet activated | Rejected if status is `PENDING` |
| Old key during overlap | Continues working within `retire_at` and before expiry |
| New key during overlap | Works with new scopes and expiry |
| Old key past `retire_at` | Rejected even if cache status has not refreshed on its normal schedule; mechanism must enforce the deadline |
| Old key `REVOKED` | Rejected at all nodes after revocation SLA |
| Expired key | Rejected |
| Wrong secret with valid key ID | Rejected; response does not distinguish verifier details |
| Nonexistent key ID | Rejected with generic authentication error |
| Client sends two keys simultaneously | Request rejected or handled per clear contract; never picked randomly |
| Two admins rotate concurrently | Does not create overlapping states exceeding limits |
| Retry key-creation request | Idempotency avoids creating duplicate keys unintentionally |
| Client rolls back during overlap | Old key works only if still valid and uncompromised |
| Old key emergency-revoked | Cannot be reactivated via normal rollback flow |
| Multi-node caches/gateways | All nodes apply state within the defined SLA |
| Logs and metrics | Contain key ID and authentication result, never original secrets |

### 10.1. Testing zero-downtime migration

Simulate at least one client with multiple instances:

1. Instance A still uses the old key.
2. Instance B is deployed with the new key configuration.
3. Both continue calling the API during overlap without generating unexpected authentication errors.
4. Observe metrics confirming requests from B use the new key while A still uses the old key.
5. Deploy the new key to A.
6. After no requests from the old key appear over a sufficiently long observation window, revoke the old key.
7. Send test requests with the old key to confirm rejection and with the new key to confirm continued operation.

Also test intermittent jobs, scheduled workloads, asynchronous workers, and disaster recovery environments. A client sending no requests for a few days does not mean it has migrated successfully.

## 11. Monitoring and operational metrics

Rotation requires sufficient observability data to know how migration is progressing. A dashboard or report can show:

- Total integrations currently holding `ACTIVE` or `RETIRING` keys.
- Count of keys nearing expiration or past `retire_at` but not yet revoked.
- Successful requests by `key_id`, integration, and endpoint.
- Last-used timestamp of the old key.
- Percentage of requests using the new key versus total integration requests.
- Count of authentication failures due to expired key, revoked key, wrong secret, or nonexistent key ID.
- Time elapsed from issuing the new key until clients fully switch over.
- Number of rotations rolled back or requiring overlap extensions.

Set alerts for keys nearing expiration, overlaps nearing completion with traffic still on the old key, old keys still used after clients report migration, or a key appearing from multiple unusual sources. Metrics should not contain secrets; use access-controlled `key_id` and integration ID.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Overwriting old key with new key in a single field | Unupdated clients suffer downtime | Store multiple separate credentials by key ID |
| Allowing overlap with no deadline | Old key remains abusable | Enforce `retire_at` and alerts |
| Revoking old key before clients update | Downtime | Have a migration plan, monitor, and confirm before revoking |
| Keeping compromised key to wait for clients | Attacker retains access | Emergency revoke, issue new key via secure channel |
| Sharing one key across multiple workloads | Cannot migrate/revoke independently | Separate keys by workload and owner |
| Returning secrets in list APIs or logs | Database/log leaks expose credentials | Display only once; store verifiers |
| Not tracking key ID | Do not know which clients still use old keys | Metrics and auditing by key ID |
| Cache not invalidated on revocation | Old key remains active on some nodes | Revocation SLA, TTL, and multi-node testing |
| Rolling back by reactivating a leaked key | Reopens attack vector | Never restore compromised keys; issue new keys |
| Granting broader scopes during rotation | Migration increases privileges | Maintain or narrow scopes per approved change |

## 13. Rotation process review checklist

- [ ] Each workload has its own API key and a responsible owner.
- [ ] Keys are generated with a CSPRNG, high entropy, and independent key IDs.
- [ ] Database stores only verifiers; secrets are displayed once and never appear in logs/URLs.
- [ ] Keys have clear scopes, tenants, expiry, quotas, and statuses.
- [ ] Rotation creates an independent new key without overwriting the old secret.
- [ ] Old key enters `RETIRING` status with a concrete `retire_at` during overlap.
- [ ] Clients receive the new key via a protected secret distribution channel.
- [ ] Clients send only one key per request and support rolling deployment.
- [ ] Metrics by key ID prove clients have switched to the new key.
- [ ] Scheduled workloads and disaster recovery are accounted for before ending overlap.
- [ ] Old key is revoked and caches/gateways/nodes enforce revocation within SLA.
- [ ] Rollback uses the old key only when it remains safe and unrevoked.
- [ ] Compromised keys are revoked immediately; never extend overlap.
- [ ] Key management API has strong authorization, idempotency, and audit trails.
- [ ] Tests exist for overlap, expiry, revocation, caching, multi-node, rollback, and request retries.
- [ ] Alerts exist for keys nearing expiration, overlaps nearing completion, and old keys still carrying traffic.

Safe rotation is an observable and verifiable process: issue a new key, allow two keys to operate concurrently for a bounded window, migrate each workload, confirm no remaining usage of the old key, and then revoke it. When each workload has its own credential, permissions are restricted, secrets cannot be read back, and revocation state propagates consistently, the system can replace keys without trading off service continuity for security control.
