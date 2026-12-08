# Revoking Keys on Violation or Suspected Exposure

An API key is a credential representing an application, partner, or workload. When a key is leaked, shared against policy, used beyond its permissions, or no longer authorized, the system must be able to disable it quickly and consistently. If the key is only deleted from a config file or a new key is issued while the old key is still accepted on some nodes, the risk remains intact.

**Revocation** is the act of terminating usage rights for a specific key. **Rotation** is the process of replacing the current key with a new one. The two often go together, but serve different purposes: rotation can include a transition window to avoid disruption; when key compromise is suspected, prioritize containment and revoke the old key according to urgency rather than extending acceptance of an exposed secret.

In API security, the revocation process must tie into client identity, permission scopes, key status, authentication nodes, downstream tokens, forensic logs, and recovery procedures. The goal is to block abused credentials, limit impact on legitimate clients, and retain sufficient evidence to understand the root cause.

## 1. When must an API key be revoked?

You do not need conclusive proof that an attacker has already called the API. If there is a reasonable basis showing the secret ended up in an unauthorized place, treat the key as at risk of compromise and evaluate immediate revocation.

### 1.1. Key is leaked or at risk of being copied

Situations to treat as a credential incident:

- Key was committed to a public repository or mistakenly pushed to a repository or issue without access restrictions.
- Key appeared in logs, traces, URLs, screenshots, support tickets, group chats, or bug reports readable by unauthorized people.
- Key was bundled into frontend JavaScript, source maps, mobile apps, or widely distributed binaries.
- Build machine, server, cloud account, secret manager, or device storing the key was compromised.
- Partner reported the key was exposed, a device was lost, or control over the usage environment was lost.
- Key was shared with staff, contractors, or systems not on the authorized list.

Deleting the leaked content from its current location does not remove copies already downloaded, cloned, cached, backed up, or forwarded. Therefore, if a real key appeared in an untrusted location, handle the credential in the authentication system instead of merely cleaning up traces.

### 1.2. Signs of abnormal usage

A key may still sit inside its owner's secret manager yet already have been copied. The following signs should trigger investigation and may lead to revocation:

- Traffic spikes or far exceeds the client's normal usage baseline.
- Key calls endpoints, HTTP methods, or resource groups it has never used before.
- Requests originate from networks, ASNs, geographic regions, or times inconsistent with the integration profile.
- One key accesses multiple tenants/objects or probes sequential IDs.
- High volume of failed authentications, near-miss key attempts, or repeated calls to denied endpoints.
- Key is used simultaneously from multiple environments or unexplained sources.
- Signs of scraping, bulk data downloads, abnormal updates/deletes, or resource exhaustion.

Do not revoke based solely on one unfamiliar IP if the client regularly uses NAT, proxies, or dynamic cloud infrastructure. Combine multiple signals, data sensitivity, and explanations from the owner. For high-privilege keys or clear compromise indicators, containment may need to happen immediately while investigation continues.

### 1.3. Policy violations or key no longer valid

Operational reasons may also require revocation:

- Key expired or reached scheduled replacement per policy.
- Partner terminated contract, integration was decommissioned, or owner is no longer authorized.
- Key was used in the wrong environment, wrong tenant, wrong purpose, or beyond granted scopes.
- Client intentionally shared the key, resold access, or violated terms of service.
- Key was created mistakenly with overly broad permissions or bound to the wrong owner.
- An application/service was retired and has no reason to keep the credential.

In non-emergency cases, advance notice and a transition schedule can be arranged. If a violation poses a risk to data or systems, lock it immediately under the incident policy.

## 2. Distinguishing revoke, disable, expire, and rotate

States should be clearly defined in the key management system so operators understand which actions are reversible and which keys remain accepted.

| State/action | Meaning | Can authenticate new requests? |
|---|---|---|
| `ACTIVE` | Key is operational, unexpired, and compliant with policy | Yes, if other checks pass |
| `SUSPENDED` / `DISABLED` | Temporarily paused for investigation, violation, or operational request | No, while paused |
| `EXPIRED` | Past expiration timestamp | No |
| `REVOKED` | Usage rights permanently terminated | No; cannot reactivate the same key |

`DISABLED` can be used for a temporary lock that may be reopened after investigation. `REVOKED` should be a terminal state: if the client needs access again, issue a new key with a new identifier. `EXPIRED` reflects that the validity period ended, not necessarily a sign of compromise. Rotation is a transition process between an old key and a new key, not an authentication state of a single key; during transition, the old key remains accepted only if policy explicitly allows it.

**Revoke** blocks a specific credential. **Rotate** replaces an old credential with a new one and updates consumers. Periodic rotation can be done when no incident exists; when exposure is suspected, revoke the old key immediately—or after an ultra-short transition window only if an operational reason is evaluated and approved under organizational procedure.

## 3. State model and key lifecycle

A key should have its own management record rather than just being a string in configuration. At a minimum, include:

- `keyId` or non-secret prefix to look up the key.
- `clientId`, owner, partner, or workload bound to the key.
- Environment, purpose, scopes, tenant/resource group, and quotas.
- `createdAt`, `expiresAt`, `lastUsedAt`, `revokedAt`.
- Current state, disable/revoke reason, and the actor/system performing it.
- Reference to ticket/incident or approval decision, containing no raw secret.

Do not store raw API keys unless necessary. For high-entropy keys, store a hash or HMAC for verification along with a non-secret key ID/prefix for lookup. Secrets are displayed only once upon issuance and delivered to clients via secret management channels. Do not put keys into audit events or revocation reasons.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue new key
    ACTIVE --> SUSPENDED: Suspected abuse / violation
    SUSPENDED --> ACTIVE: Investigation confirms safe
    SUSPENDED --> REVOKED: Confirmed leak or termination decision
    ACTIVE --> EXPIRED: Expired
    ACTIVE --> REVOKED: Emergency revoke / termination
    EXPIRED --> [*]
    REVOKED --> [*]
```

The diagram only illustrates common states. In systems with strict requirements, separate `SUSPENDED` and `REVOKED` in data, admin APIs, and audit logs. Never transition a revoked key back to `ACTIVE`; issue a new key to maintain a clear lifecycle trail.

## 4. Revocation workflow when exposure is suspected

A practical procedure must both block usage and preserve investigative capability. Specific ordering may vary by system, but containment should not be delayed solely to finish writing a report.

### Step 1: Identify the key without exposing the secret further

Identify the key using `keyId`, prefix, client ID, environment, or owner. Do not ask reporters to paste the raw key into tickets, chats, or logs. If only the raw key is available, use a controlled internal process to identify the matching record and avoid printing the value to output.

Record:

- Time of discovery and estimated start time of the leak.
- Where the key appeared or what anomalous signal was observed.
- Client, environment, scopes, endpoints, and tenants the key can access.
- Who discovered it, the source of information, and the confidence level of the signal.

### Step 2: Assess severity and decide containment

Quickly evaluate permission scope and consequences if the key continues being used. A key that only reads public data can follow standard procedure; a key with access to personal data, transaction writes, admin operations, or multi-tenant access requires high priority.

If the key is definitely leaked, shows signs of abuse, or holds high-impact permissions, move to revoke/disable immediately. If signals are unclear and stopping the key would cause severe disruption, temporarily suspend during verification, narrow scopes, or tighten limits under the incident procedure. Never use waiting for verification as an excuse to continue accepting a publicly exposed key.

### Step 3: Block the key at the authentication source

Change the key status in the central management store to `REVOKED` or `SUSPENDED`. The authentication service must reject the key on all new requests. If the system has API gateways, service meshes, or multiple resource servers, revocation state must propagate to all authentication points.

Items to confirm:

- Key record status has changed and cannot be verified as an `ACTIVE` key.
- Gateways and all application instances have received the new state.
- Key/credential metadata caches have been invalidated or expired within the defined SLA.
- New requests using the old key receive a consistent rejection.
- If the key management system is unreachable, sensitive endpoints apply a fail-closed policy rather than treating unknown keys as valid.

### Step 4: Check downstream tokens or credentials

An API key can be used directly at an API, or used to authenticate with an authorization server to obtain access tokens. These two cases require different handling:

- **Key checked directly on each request:** revoking the key blocks new requests once state propagates to all nodes.
- **Key used to obtain access tokens:** revoking the key blocks obtaining new tokens, but already-issued access tokens may remain valid until `exp` or until token revocation is applied. Evaluate active tokens, refresh tokens, token families, and related sessions; revoke them if risk requires.
- **Key used to sign requests or tokens:** if a private signing key is leaked, switch to a new key, remove the old key from the trusted key set per procedure, evaluate signed requests/tokens, and check for possible forgery during the exposure window.

Do not assume revoking an API key automatically revokes every access token, refresh token, session, or downstream secret that the key helped obtain.

### Step 5: Investigate activity before and after revocation

Query audits/logs by key ID, client ID, request ID, and time range. Look for:

- Unusual IPs/ASNs, user agents, timestamps, and frequencies.
- Endpoints, HTTP methods, tenants, object IDs, and number of records accessed.
- Successful requests, rejected requests, authorization errors, and write/delete operations.
- Signs of bulk data downloads, transaction creation, config changes, or privilege escalation.
- Downstream services, databases, object storage, or webhooks accessed via the key.

Preserve evidence according to organizational policy. Do not delete logs or rewrite history before determining investigative needs. If logs contain raw keys, restrict log access, assess who viewed them, and treat those log copies as another exposure source.

### Step 6: Rotate related secrets and recover

If the client needs to continue operating, issue a new key with least-privilege scopes, appropriate expiration, and a verified owner. Deliver the secret via a secret manager or controlled channel. Verify the client is using the new key before closing the incident.

If the old key was exposed, never reopen that key for a "quick recovery." Issue a new key with a new ID. If downstream secrets could have been accessed or leaked simultaneously, rotate them according to impact. Finally, monitor attempts to use the old key, check alerts, and address the root cause.

## 5. Consistent revocation in distributed systems

A common failure is revoking the key record in the central database while some nodes keep accepting the key because their caches still hold `ACTIVE`. In systems with multiple gateways, regions, or services, revocation must be designed as a security state propagation pipeline.

### 5.1. Checking key status on every request

Simple flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Key/Auth Service
    participant R as Resource API
    participant D as Key Store
    C->>G: Request + API key
    G->>A: Verify keyId and secret
    A->>D: Read status, scopes, expiry
    D-->>A: ACTIVE / REVOKED / EXPIRED
    alt Key ACTIVE and valid
        A-->>G: Principal + policy
        G->>R: Authenticated request
        R-->>C: Response per authorization
    else Invalid key
        A-->>G: Authentication failed
        G-->>C: 401 Unauthorized
    end
```

Checking status directly on every request makes revocation take effect rapidly but places load on the key store/auth service. Short-lived caching can be used, provided maximum revocation latency is accepted and measured.

### 5.2. Caching and broadcasting revocation events

If caching key status, design for:

- TTL short enough to bound how long a revoked key remains accepted.
- Revoke/invalidate events broadcast to gateways and instances holding caches.
- Handling duplicate, out-of-order, or lost events; newly starting nodes must load the latest state.
- Tracking time from source revocation until all nodes reject the key.
- Periodic reconciliation of caches against the central data store.

Events can carry `keyId`, new status, record version, and change timestamp; never carry the raw key. Upon receiving an event, nodes evict stale caches and never overwrite newer state with an older event.

For sensitive resources, define a revocation SLA and a policy for when status cannot be verified. If the status source is unreachable or cache freshness is uncertain, fail closed for high-risk keys. For less sensitive public endpoints, a different availability trade-off can be chosen, with its acceptance limits explicitly documented.

### 5.3. In-flight requests and new requests

Revocation typically prevents new requests from authenticating once state takes effect. Requests that passed authentication before the revocation timestamp may still be running. For sensitive or long-running operations, consider rechecking status/authorization right before the commit point, or using transactions and policies to prevent operations from completing after permissions are revoked.

An executing request cannot always be canceled safely. Define commit boundaries, idempotency, and handling of asynchronous tasks. Jobs enqueued with an old credential should carry the verified principal/authorization context, have an expiration, and recheck permissions before executing significant effects.

## 6. Designing the revocation admin API

Revocation is a high-impact security operation, so admin endpoints themselves must be protected.

Example internal admin interface:

```http
POST /admin/api-keys/key_7f31/revoke HTTP/1.1
Authorization: Bearer <admin-access-token>
Content-Type: application/json
Idempotency-Key: 8d43a6d0-4d7c-4f1e-bfb0-4a1f9a9d7e02

{
  "reason": "suspected_compromise",
  "incidentId": "SEC-2026-1042"
}
```

Endpoint design must ensure:

- Only credential-management roles or permissions can revoke keys; check permissions against the managed client/tenant and scope.
- Require strong authentication or step-up for bulk revocation or high-privilege keys.
- Record actor, key ID, standardized reason, timestamp, incident ID, and outcome; never record the raw secret.
- Support idempotency: calling revoke multiple times for the same key does not create inconsistent state.
- Revoke a specific key; avoid endpoints accepting wildcards that could accidentally disable an entire client.
- If revocation fails partially across nodes, return clear operational status and keep retrying/invalidating; never report full success before committed consistency conditions are met.
- Protect audit logs from modification/deletion and alert on abnormal revocation operations.

Example response on successful revocation:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "keyId": "key_7f31",
  "status": "REVOKED",
  "revokedAt": "2026-11-18T10:15:00Z",
  "revocationRequestId": "rev_91a2"
}
```

Never return the key, secret hash, or internal details of the authentication system. If the key does not exist or the caller lacks permission, responses must avoid leaking sensitive information about another client's keys.

## 7. Handling authentication errors after revocation

When a client continues sending a revoked key, the API must reject the request. For custom API keys, a generic response can be used to avoid revealing whether the key is wrong, expired, or revoked:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-credential",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Credential is invalid or no longer active."
}
```

Distinguish the cases:

- `401 Unauthorized`: missing, wrong, expired, or revoked credential; request is unauthenticated.
- `403 Forbidden`: credential is valid and principal is authenticated, but lacks permission for the action/resource.
- `429 Too Many Requests`: client exceeded quota or rate limit per policy.
- `503 Service Unavailable`: credential verification system is unavailable and policy requires fail closed; never silently accept keys because status cannot be checked.

Do not use `403` for revoked keys just to distinguish states. Overly detailed messages can help attackers probe which keys exist or have been revoked. For legitimate clients, provide recovery instructions via authenticated admin channels without exposing internal state on every request.

## 8. Distinguishing emergency revocation from planned rotation

| Situation | Handling | Old key acceptance window |
|---|---|---|
| Scheduled rotation, no signs of leak | Issue new key, update consumer, monitor, then revoke old key | Can have a short, pre-bounded transition window |
| Key nearing expiration | Notify owner, issue new key, and switch on schedule | Only until expiration timestamp or announced deadline |
| Suspected public exposure | Assess permissions and impact; suspend/revoke fast, investigate in parallel | Do not extend if the key could be used without authorization |
| Confirmed key abuse | Revoke immediately, revoke related tokens, investigate, and rotate downstream | Zero overlap window for compromised keys |
| Intentional policy violation | Revoke per authorized decision, preserve audits and evidence | Per enforcement decision; never reopen the old key |

In normal rotation, two keys can temporarily be allowed to work while consumers switch over. In a key-leak incident, keeping the old key active gives attackers a window to retain access. If immediate revocation is impossible due to technical dependencies, compensating containment controls must be applied—such as blocking the client at the gateway, reducing scopes, restricting network/traffic, and setting a concrete remediation deadline—with remaining risks documented.

## 9. Testing the revocation process

Do not test only that the admin endpoint returns `200`. Prove that the old key is genuinely no longer accepted at any authentication point and that the system keeps operating safely.

| Test category | How to test | Expected result |
|---|---|---|
| Single revocation | Revoke an active key and call the API with that key | New requests are rejected |
| Isolation | Revoke key A and call with key B of the same client or tenant | Key B continues working if unrevoked |
| All nodes | Send requests with old key across all gateways/regions/instances after revocation | No node accepts it after the SLA |
| Cache invalidation | Revoke while nodes cache active status | Cache is evicted/updated; latency stays within bounds |
| Auth store disconnect | Make verification source unavailable | Sensitive endpoints fail closed per policy |
| Delayed/duplicate events | Replay revoke events or out-of-order old events | Final status is not rolled back to active |
| Downstream tokens | Use API key to get access token then revoke key | Issued tokens are handled per separate revocation/expiry policy |
| In-flight requests | Revoke while a sensitive operation is processing | Commit point checks permissions per design; no out-of-policy side effects |
| Idempotency | Call revoke multiple times for the same key | State remains stable, audit is traceable |
| Admin authorization | Regular user or out-of-scope admin calls revoke | Rejected; does not reveal other keys |
| Audit/logging | Inspect logs and events after revocation | Contains key ID, actor, reason, timestamp; no raw key |
| Rotation | Issue new key, switch consumer, revoke old key | Consumer works with new key; old key is rejected |

Also test multi-region setups, local caches, delayed event queues, and node restarts. If the revocation SLA is 30 seconds, measure actual elapsed time from writing central status until new requests are rejected at the slowest node.

## 10. Operations checklist

- [ ] Each key has a `keyId`, owner, client, environment, scopes, expiration, and status.
- [ ] A procedure exists to report leaked or violating keys without requiring raw keys in tickets/chats.
- [ ] Individual keys can be suspended/revoked without accidentally disabling other keys.
- [ ] Revocations propagate to gateways, regions, services, and caches within a defined SLA.
- [ ] Sensitive endpoints fail closed if key status cannot be verified.
- [ ] Revoked keys are distinguished from access/refresh tokens already issued from those keys.
- [ ] Procedures exist to issue new keys, migrate consumers, and revoke old keys.
- [ ] Revoked keys cannot be reactivated; a new key must be issued to restore access.
- [ ] Actor, reason, incident ID, timestamp, and outcome are audited without storing raw secrets.
- [ ] Requests before/after revocation are investigated and affected data/downstream systems assessed.
- [ ] Tests cover caches, event propagation, multi-node setups, auth store disconnects, and in-flight requests.
- [ ] Alerts trigger when keys are used after revocation or revoked credentials are attempted.

Revocation is meaningful only when every authentication point truly stops accepting the key and related downstream permissions are evaluated. A sound workflow identifies keys by ID, blocks usage rapidly, propagates state system-wide, investigates signs of abuse, issues new credentials safely, and verifies the old key is rejected. For keys suspected of exposure, prioritize minimizing the window during which someone else can still use that secret.
