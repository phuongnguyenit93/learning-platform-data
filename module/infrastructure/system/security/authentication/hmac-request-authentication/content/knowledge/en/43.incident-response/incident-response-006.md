# Rotate all secrets: responding to a system-wide HMAC key compromise incident

## 1. Lesson objectives

**Rotate all secrets** is an incident response scenario in the **Incident response** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. This module focuses on authenticating HTTP requests using **HMAC with shared secrets**, where signatures are computed over a **canonical request** including HTTP method, URI, headers, and/or body per signing contract. Additional requirements include timestamp/nonce checks against replay, key lifecycle and rotation management, verifying proxy/gateway behavior, and separating **authentication** from **authorization**.

During an incident, operations may discover HMAC secrets exposed in logs, CI artifacts, repositories, developer machines, uncontrolled backups, or an unauthorizedly accessed secret manager. If the exact subset of leaked keys cannot be bounded, the appropriate measure may be **rotating all credentials within the affected trust boundary**, rather than rotating just one client's key and declaring the incident over.

This is not "changing one environment variable": each client, gateway, and backend may hold distinct secrets; old credentials can still linger in caches, background jobs, standby region configs, retry queues, and partner SDKs. Simply generating new keys without **revoking usage rights of old keys at every verifier** leaves an attacker with an exposed secret able to craft valid HMAC requests.

**Learning objectives:**

1. Distinguish **scheduled rotation**, **emergency rotation due to suspected leak**, **revocation**, **re-issuance**, and **recovery**.
2. Inventory and scope every HMAC secret by client, tenant, environment, gateway/backend, key ID, and distribution location.
3. Decide when to **revoke immediately** instead of keeping an old/new overlap window for compatibility.
4. Design a runbook to safely generate new secrets, distribute via authenticated channels, update signers, enforce verifier states, and verify all regions.
5. Maintain accurate canonical requests, timestamp/nonce, anti-replay, key rotation, and authorization throughout key replacement.
6. Apply auditing, outbox, policy revisions, and freshness checks to obtain **proof the old key is genuinely no longer accepted**.
7. Write Java/Spring tests, gateway/backend HMAC tests, practice failure injection, and conduct post-incident reviews.

## 2. "All secrets" must have a defined scope

Before pressing "rotate all", answer **what does "all" mean?**. It could mean all keys in a suspected compromised vault, all keys of one tenant, all HMAC clients on one API, all gateway→backend credentials, or all secrets under a suspected compromised key-encryption key. Those scopes carry different blast radii.

| Secret/credential type | Where used | Who must update? | If missed |
|---|---|---|---|
| **Client→gateway HMAC secret** | Client signs HTTP request, gateway verifies | Integration/SDK owner, credential registry, ingress gateways | Client keeps using old key or attacker keeps signing ingress requests |
| **Client→backend direct HMAC secret** | Client calls backend bypassing gateway | Direct client, backend verifier | Bypasses revoked gateway path |
| **Gateway→backend re-sign key** | Gateway re-signs request post-rewrite, backend verifies | Gateway signer, backend verifier, DR region | Internal traffic continues using suspected key |
| **Service-to-service HMAC key** | Microservices sign internal requests | All signing/verifying services | Attacker can impersonate internal services |
| **Multi-tenant shared secret** | Legacy non-isolated key architecture | All involved tenants | One leaked key affects more clients than expected |
| **Root key/derivation seed** (if any) | Derives multiple HMAC secrets | KMS/vault owner and all derived-key holders | Rotating derived keys alone is insufficient if root remains exposed |
| **CI/test/staging keys** | Tests, sandboxes, automation | Pipelines, runners, test clients | If reused in production, becomes an attack path |
| **Backup/standby configurations** | Booting after restore/failover | DR/SRE teams | Restoring old snapshots may reactivate revoked keys |

**"All" does not mean generating one single secret and sending it to every client.** When multiple clients share one secret, attribution breaks and single-client revocation is impossible. Safer practice is **an independent secret per credential**, issued by owner, audience, and permission scope; gateway/backend secrets remain **separate** from client secrets.

### 2.1. Determining the blast radius

An investigation must trace:

- Which secret/credential IDs may have been read or exfiltrated from a secure environment?
- Which clients, tenants, endpoints, hops, regions, and environments are affected?
- Did the secret appear in code, logs, traces, crash dumps, tickets, support chats, backups, CI artifacts, or terminal history?
- Does any system retain old keys in memory/cache after registry updates?
- Are there valid HMAC requests inconsistent with normal client behavior?
- Which keys share the same root secret, provisioning mechanism, or similar permission flaws?
- Do any credentials carry **admin**, payment, settlement, or privilege-modification rights needing urgent containment?

Never conclude a key is "definitely unexposed" solely because no suspicious requests were seen: observing no usage differs from proving non-exfiltration. Record all assumptions, evidence sources, and confidence levels in the incident log.

## 3. Planned rotation vs. emergency rotation

**Planned rotation** typically allows old and new keys to coexist briefly for zero-downtime client migration. **Emergency rotation** when secret compromise is suspected should not apply default grace periods: continuing to accept an old secret leaves a credential an attacker can use.

| Criterion | Scheduled rotation | Suspected secret exposure | Confirmed exposure / active abuse |
|---|---|---|---|
| Primary goal | Limit credential lifetime | Bound risk under uncertainty | Prevent further use of compromised credential |
| Old/new overlap | Allowed per policy | Only under controlled risk assessment | **No overlap** for compromised keys |
| Priority | Compatibility and SLO | Containment by blast radius | Immediate revoke/deny, accepting controlled disruption |
| New secret delivery | On partner schedule | Trusted channel, expedited | Re-establish trust before re-issuing |
| Completion proof | Traffic shifted to new | Old no longer accepted + scope verified | Old denied at all verifiers, no ongoing misuse |
| Rollback to old secret | Possible if old still safe and approved | Highly restricted | **Never restore compromised secrets** |

Sometimes immediate containment requires **pausing an entire API, client, or credential group** to protect data before new keys are distributed. That is an availability/security trade-off decided by incident severity, not a flaw to hide by quietly failing open.

### 3.1. When must all secrets be rotated?

Typical triggers:

1. A vault or account with read access to **all** HMAC secrets is compromised.
2. A root derivation key/seed or backup containing bulk secrets is exposed.
3. A repository/CI artifact/log publicly exposed many production secrets and copying extent cannot be bounded.
4. A secret store provider incident forces credential regeneration per approved response plan.
5. Discovery that provisioning generated duplicate keys across clients or low-entropy key material.
6. Evidence attackers are using keys across multiple clients, showing the incident exceeds a single credential.

If only one genuinely isolated credential leaked, **revoke and reissue that credential** rather than rotating tens of thousands of clients. However, prove isolation with credible evidence; never pick a narrow scope merely because it causes less disruption.

## 4. Roles and decision authorities to define in advance

System-wide secret rotation requires coordination—one person cannot run a script and hope caches sync themselves.

| Role | Responsibility |
|---|---|
| Incident commander (IC) | Declares severity/scope, coordinates containment decisions and phase transitions |
| Security lead | Evaluates compromise, evidence, key state, revoke/rotate policy, and rollback risk |
| Identity/credential owner | Inventories registry, creates new credentials, manages lifecycle, audits, and issuance rights |
| SRE/platform | Gateway/backend availability, multi-region rollout, cache invalidation, telemetry, and DR |
| Client integration owner | Distributes credentials securely, supports SDKs/signers, and confirms cutover |
| API/business owner | Prioritizes sensitive routes, business idempotency, disruption bounds, and communications |
| Incident scribe | Records timeline, decisions, approved changes, and non-secret evidence |
| Compliance/legal/privacy (as needed) | Evaluates notification obligations, retention, and evidence preservation |

Mass revocation operations require **least privilege**, strong operator authentication, impact-appropriate approvals, and audit trails. For immediate action during emergencies, use pre-defined **break-glass** roles with narrow/short-lived privileges, logging, and mandatory post-incident audit.

**Never paste new secrets into group chat, tickets, plain email, or dashboards** just to move faster. These places often have wide readership, long retention, search indexes, and hard-to-purge backups.

## 5. Overall runbook: Detect → Contain → Recover → Verify → Close

```mermaid
flowchart TD
    A["Suspected HMAC secret exposure detected"] --> B["Declare incident, IC, log timeline"]
    B --> C["Scope credentials + identify trust boundaries"]
    C --> D{"Could old secret be compromised?"}
    D -- "Yes or cannot rule out" --> E["Contain: pause/deny/revoke affected keys"]
    D -- "No, planned rotation" --> F["Staged overlap allowed per policy"]
    E --> G["Remediate leak source / regain control plane"]
    F --> G
    G --> H["Generate independent new credentials and deliver securely"]
    H --> I["Activate, switch signers, verify ingress and internal hops"]
    I --> J["Evidence: all-region new passes, old denied"]
    J --> K{"Stale verifiers or legacy signers left?"}
    K -- "Yes" --> L["Fix rollout/cache/owner; keep compromised old denied"]
    L --> J
    K -- "No" --> M["Close incident, audit, postmortem"]
```

This is a **logical** sequence; containment does not wait for a complete inventory during active exploitation. In practice, immediately lock a credential group and refine scope as investigation proceeds. Incident state should capture enough context so subsequent responders understand why a key is `REVOKED` rather than `ACTIVE`.

### 5.1. Safety stop gates

Do not advance to the next phase if:

- Trustworthiness of credential management authorities remains unknown.
- New secrets would still be distributed over suspected compromised accounts/channels.
- Any verifier could still accept the old compromised key past the committed revocation time.
- Nonce store operation is unverified or **fail-open** paths exist on Redis/registry failure.
- No positive control exists using the new key across a critical hop.
- DR/backup nodes could boot with stale caches/policies without rechecking authoritative state.
- Gateway→backend keys are not separated from client keys or which backends accept them is unknown.

At high severity, these stop gates may require sustaining request denials for a period. Never "make systems green" by accepting suspected compromised old keys.

## 6. Phase 0 — Preserve evidence without preserving old secret privileges

Preserve **evidence of events**, not continued acceptance of exposed secrets.

Useful evidence:

- Time ranges of access logs/vault audit logs, operator actions, CI artifact publications.
- Credential/key IDs, owner/tenant/audience, state transitions, policy revisions, and UTC timestamps.
- Request IDs/tracing IDs, route templates, hops, decision reasons, and controlled authentication logs.
- IAM principals authorized to read secrets, when permissions were granted and used.
- Counts of anomalous successes, nonce replays, timestamp skew, proxy rewrites, and old-key traffic.
- Inventory of systems/components/regions that received the new revocation revision.

Do not collect or publish additional raw shared secrets, full signatures, expected HMACs, sensitive raw bodies, or canonical requests containing personal data merely for postmortems. If a record containing a secret is mandatory forensic evidence, **isolate it with least privilege, encryption, access auditing, and lawful retention**, rather than copying the secret into every incident ticket.

### 6.1. Distinguishing attributable events from self-declared key IDs

Before MAC validation passes, `X-Key-Id` is merely a **claimed key ID**. Attackers can send floods of invalid-MAC requests bearing a partner's key ID, skewing per-client dashboards.

- `UNATTRIBUTED`: insufficient proof to assign to a client; used in security triage.
- `MAC_VERIFIED_CREDENTIAL`: MAC matched a credential, though the request may fail replay/timestamp checks, so it does not prove the actor is the legitimate client owner.
- `AUTHENTICATED_CLIENT`: credential active, MAC valid, freshness passed, and principal built from registry.

For a newly revoked key, if the verifier no longer retrieves the secret to verify, requests bearing the old key ID **cannot** be labeled "client reused revoked key"; they are merely **attempts claiming a revoked key ID**, appropriate for internal security telemetry without letting attackers pollute client error metrics.

## 7. Phase 1 — Scope and block old key usage

Containment options depend on infrastructure:

1. Transition affected credentials to `SUSPENDED` or `REVOKED` in the authoritative registry.
2. Enforce deny policies by key ID/credential ID or policy epoch before computing MAC if registry is trusted; all rejected requests yield no principal.
3. Temporarily lock sensitive clients/APIs or restrict routes/permissions while replacement secrets are issued.
4. Invalidate derived tokens/credentials dependent on the exposed secret if used in other protocols.
5. Disable direct backend access paths bypassing the gateway if those backends still accept old keys.
6. Reduce replay/exploit potential via rate limiting and network containment; these are **supplemental measures**, not replacements for revocation.

**A revoked key must be rejected even when the HMAC signature computed with the old secret is completely valid.** MAC correctness and credential authorization-to-authenticate are two separate conditions.

### 7.1. Do not rely on "deploy finished" as proof of revocation

Across multiple gateway/backend instances, updating a DB and publishing an event does not guarantee every node received the new policy. One node caching `ACTIVE` can still accept old requests. Guarantees must be explicitly defined:

| Mechanism | What it achieves | Risk |
|---|---|---|
| TTL credential cache | Reduces registry load | Revoked keys can be accepted during TTL |
| Pub/sub invalidation | Fast refresh on events | Dropped events, offline consumers, or DR missed |
| Policy revision/epoch | Compares cached state against required version | Needs trusted version source and fail-closed logic |
| Authoritative check on auth | Verifies current state at verify step | Latency overhead/availability dependency |
| Revision cache + bounded freshness | Balances latency and policy | Cannot claim "instant revoke" if staleness window exists |

If the requirement is **immediate revocation across all verifiers**, the consistency/freshness design must meet it; never set TTL=5 minutes and declare instant revocation. During emergencies, force verifiers to check the authoritative policy epoch and **fail closed** if updated versions cannot be retrieved.

### 7.2. Key rotation differs from TCP/TLS session invalidation

HTTP/1.1 keep-alive and HTTP/2 multiplexing can reuse a single connection across multiple requests. An old request authenticated before revocation does not authorize subsequent requests.

```text
Connection C1:
  10:00:00  Request R1 signed key-old, then ACTIVE → auth passes
  10:00:05  Incident revokes key-old, policyRevision=105
  10:00:08  Request R2 signed key-old on C1 → must be denied
  10:00:09  Request R3 signed key-new on C1 → passes only if new key active,
             MAC/canonical/timestamp/nonce all valid
```

Never cache `authenticationSucceeded=true` per channel/connection. On HTTP/2, different streams may belong to different clients; principals must bind strictly to **request/reactive context**. Whether revoking a key must cancel **previously authenticated business operations** is a separate incident/business policy decision requiring review of critical actions and commit timing.

## 8. Phase 2 — Remediate leak source and re-establish root of trust

If operator accounts or the secret manager remain under attacker control, **creating new keys inside the compromised system solves nothing**: the attacker can read the new keys immediately.

Tasks to complete or run in parallel:

- Revoke sessions/tokens of suspected compromised principals, rotate vault access credentials, and tighten IAM policies.
- Fix secret leakage in applications/logging/CI runners; disable sensitive debug dumps and remove unnecessary artifact read permissions.
- Separate production/staging; ensure HMAC secrets are never shared across environments.
- Confirm key-generation sources (CSPRNG or KMS/vault) and issuance channels remain trustworthy.
- Verify backups/restores cannot reintroduce old secrets; enforce deny/revocation policies in a control plane independent of backup data.
- Check whether client SDKs hard-code secrets, store them unencrypted on disk, send them in support chats, or copy them across tenants.
- If root/derivation keys are suspected exposed, establish a **new secure root/key hierarchy** before re-issuing derived credentials.

Do not purge all traces before the incident team gathers necessary evidence. **Removing secret usability** and **reducing exposure points** can proceed while preserving legally required forensic artifacts under strict access controls.

## 9. Phase 3 — Generating new secrets properly

HMAC uses a **symmetric key**: signer and verifier must share the secret for that credential. Every new key must have sufficient entropy, generated by a trusted CSPRNG/KMS source—never derived from timestamps, emails, user IDs, or predictable UUIDs treated as secrets.

Principles:

- Generate at least **256 bits of entropy** for a new HMAC-SHA256 credential; exact policies depend on organizational standards and algorithms.
- Issue **an independent secret** per client/credential; gateway/backend keys and different tenants' keys must never be shared.
- Bind the secret to a **new key ID**, owner, tenant, audience, algorithm, canonical version, and least-privilege permissions.
- New secrets need `notBefore` and explicit lifecycle state; never mint principals before control plane/owner verification.
- Store secrets in a vault/KMS/secret store with access control, encryption, auditing, and retention; never write plaintext into database logs/traces.
- Never return secrets in API error responses; never embed them in URLs, query parameters, dashboards, or build artifacts.

### 9.1. Credential ID and key ID are not secrets

A metadata record:

```json
{
  "credentialId": "cred-a-2026-11-recovery",
  "keyId": "partner-a-2026-reissue",
  "ownerClientId": "partner-a",
  "tenantId": "tenant-a",
  "algorithm": "HMAC-SHA256",
  "canonicalVersion": "HMAC-REQ-2",
  "audience": "partner-payments",
  "state": "PENDING",
  "notBefore": "2026-11-28T05:00:00Z",
  "expiresAt": "2027-02-28T05:00:00Z",
  "policyRevision": 105,
  "secretRef": "vault://partner-a/recovery/cred-a-2026-11-recovery"
}
```

These are **illustrative values**, not usable production credentials. `secretRef` is an internal locator whose read access must be restricted and typically never exposed to clients. Never put `secret` bytes, expected HMACs, or sensitive fields into shared metadata events.

### 9.2. Java 17: generating random key material when authorized

In applications with KMS/vault, the **provisioning service** should usually generate and store secrets. The small Java example below only illustrates the "independent and unpredictable" property of HMAC keys, not a production deployment runbook:

```java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

final class TestOnlyHmacKeyGeneration {
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] generateHmacSha256Key() {
        byte[] material = new byte[32]; // 256 bits
        RNG.nextBytes(material);
        return material;
    }

    static void demonstration() {
        byte[] material = generateHmacSha256Key();
        try {
            // Do not print, log, commit, or paste into tickets.
            // Production: pass key through controlled provisioning flow
            // and secret manager; do not retain variable longer than needed.
            assert material.length == 32;
        } finally {
            Arrays.fill(material, (byte) 0);
            // Wiping byte[] is best-effort only: JVM may hold other copies.
        }
    }
}
```

Never use `new Random()`, timestamps, or `UUID.randomUUID().toString()` directly as key material without an approved entropy and encoding design. `SecureRandom` generates HMAC keys; **key ID** is a separate identifier that need not be secret, yet must be sufficiently unique and map accurately to its owner.

### 9.3. New keys must not be "broadcast to all"

When thousands of clients are affected, build a batched provisioning workflow where:

- Client/tenant owners authenticate on a **separate control plane** (MFA/SSO or appropriate assurance).
- Each client receives its own key ID, secret, and signing metadata; authorization prevents client A from fetching B's secret.
- Secret delivery channels feature encryption, authentication, expiry, and auditing; prefer one-time retrieval or short-lived secret manager read grants.
- Recipient verification confirms the party receiving the secret was not substituted by the attacker during the incident.
- Client states `PENDING_DELIVERY`, `DELIVERED`, `ACKED`, and `VERIFIED_NEW` track progress; never equate "email sent" with "deployed".
- Revoke plaintext viewing permissions after provisioning; never retain secrets in UI/browser caches longer than necessary.
- Support staff see only credential ID, state, request ID, and test outcomes—never plaintext secrets.

If compromise involved a partner admin's identity, **re-verify contact channels and key-receipt authorization**. Sending a new secret to the same hijacked account can prolong the incident.

## 10. Phase 4 — Rollout ordering and downtime control

Once the compromised secret is blocked, deploying new keys should separate **server readiness**, **client cutover**, and **policy enforcement**:

```text
[Server]
  Provision NEW credential (PENDING)
  → configure verifiers to recognize new keyId/version/algorithm
  → ACTIVE at notBefore per approved policy and permissions

[Client]
  Retrieve credential via trusted provisioning
  → update signer secret/keyId and canonical contract
  → send test request with fresh timestamp/nonce
  → verify response + correlation ID

[Control plane]
  Confirm verified new traffic
  → ensure compromised old remains REVOKED
  → monitor canaries, regions, and DR
  → close batch/owner when evidenced
```

In **routine rotation**, the new key can be activated while the old remains active until deadline. In **compromise incidents**, the old key is already marked REVOKED and must not auto-revert if a canary for the new key fails. The system must accept downtime for some clients or use Security-approved recovery paths **without** reusing exposed secrets.

### 10.1. Two connection legs when the gateway re-signs

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Backend
    participant R as Registry / replay store
    C->>G: HMAC client-key-new on ingress request
    G->>R: Lookup active credential + policy revision
    R-->>G: new ACTIVE; old REVOKED
    G->>G: Verify MAC, timestamp, atomic nonce
    G->>G: Rewrite per policy, sign outbound with gateway-key-new
    G->>B: Request + HMAC gateway-key-new
    B->>B: Verify gateway key/audience/nonce
    B->>B: Authorization for verified client/tenant/resource
    B-->>G: HTTP response
    G-->>C: HTTP response
```

There are **two separate key lifecycles**:

1. `client→gateway`: client owns the secret and signs canonical ingress. Gateway authenticates client before creating principal.
2. `gateway→backend`: gateway signs canonical outbound using an internal service secret, and backend verifies the gateway. Never use client secrets to re-sign, and never assume clients possess gateway secrets.

If the gateway rewrites method, raw URI, or body after verification, outbound HMAC must be computed **after all final transformations**. Canary tests must cover proxy percent-encoding, query order, body hash, `Content-Encoding`, and signed headers. Never forward `X-Verified-Client-Id` from the Internet unless generated and protected by the gateway under the internal contract.

### 10.2. Why 2xx alone does not mean "recovered"

A small `GET` request might pass HMAC while a `POST` with a body fails canonicalization after a proxy rewrite. A primary region gateway might have the new key while a DR gateway retains a stale cache. A backend might verify the new gateway key yet deny due to wrong audience/scope.

Canaries should cover:

- Both **bodyless requests** and signed-body requests.
- Method/URI/query/headers per contract, especially path encoding and query order.
- Verified MACs on both gateway ingress and backend outbound hops.
- Valid timestamps, fresh nonces, anti-replay active across multiple instances.
- Authorization matching tenant/scope/resource without privilege escalation from the new credential.
- Retries/idempotency for order/payment-creating POSTs.
- All regions, failovers, standbys, and legitimate API routes/bypasses.
- Negative tests: old keys and revoked gateway keys are **no longer** accepted.

## 11. Replay protection when multiple keys are active or rotating

An HMAC signature is bound to timestamp and nonce. Key rotation **does not replace** anti-replay. During system-wide secret replacement, two scenarios matter.

**Scenario A — Replay with old key:** if the compromised old key was properly revoked, old requests—even with fresh timestamps and fresh nonces—must be rejected by credential policy. Never wait for timestamps to expire naturally to defend against a key leak.

**Scenario B — Retry with new key:** if a client sent a request the backend processed yet lost the response, the client can generate a fresh timestamp/nonce and re-sign with the new key. The HMAC/replay guard will pass it as a fresh authentication attempt. Preventing **business duplication** requires an idempotency key per business contract, especially for payments/orders.

### 11.1. Nonce namespacing

A nonce store often keys by:

```text
nonce:<credentialId>:<nonce>
```

This prevents replay within one credential, though if a client has multiple active credentials during routine overlap, the same nonce could be accepted twice across two keys. If the contract requires nonce uniqueness **per client/audience across keys**, an option is:

```text
nonce:<verifiedCredentialOwnerId>:<audience>:<nonce>
```

Here owner ID comes from the **trusted credential registry after MAC verification**, never from self-declared headers. Regardless of namespace, claims must be **atomic**, TTLs must cover the timestamp/skew window, and storage must suit multi-instance setups.

**Design note:** cross-key namespaces must be communicated to clients/SDKs upfront so they generate nonces in the right scope. They do not stop two requests with different nonces from triggering two business operations; business idempotency remains separate.

### 11.2. Do not "flush" the nonce store just because keys rotated

Resetting the Redis nonce store to "clear errors after rotation" can reopen acceptance of earlier signed requests **if verifiers still accept the relevant keys**. For revoked keys, MACs will be blocked by credential policy, yet other keys may still be affected.

During an incident:

- Do not bulk-delete nonce state.
- Do not claim nonces for requests with invalid MACs.
- Do not treat Redis unavailability as "nonce unused".
- Do not put raw nonces into metric labels or public logs.
- Explicitly define validation order for MAC, timestamp, and nonce per DoS/timing policy.
- Test repeating requests against gateways A and B, confirming at most one atomic claim succeeds in the defined namespace.

## 12. Revocation workflow with atomic auditing and outbox

Changing `state=REVOKED` in the DB is insufficient if caches/verifiers do not update. A common pattern updates **state + audit event + outbox** within one DB transaction. A consumer then delivers notifications and tracks delivery/acks. This prevents DB commits from losing events; it **does not** make every node enforce immediately.

### 12.1. Recommended audit fields

| Field | Meaning |
|---|---|
| `incidentId` | Links every action to the incident |
| `operationId`/`idempotencyKey` | Identifies retries, prevents duplicate revocations/issuances |
| `actorId`/`approvalRef` | Approver/executor, break-glass reference if any |
| `credentialId`/`keyId` | Credential identifier, never the secret |
| `ownerClientId`/`tenantId`/`audience` | Affected scope from registry |
| `priorState`/`newState` | Evidence of state transition |
| `policyRevision` | Versions policy for verifiers |
| `committedAt` | Authoritative commit time |
| `nodeAckedAt` / `observedAt` | When node received new version, distinct from commit |
| `reasonCode` | `SECRET_EXPOSURE`, `ROOT_COMPROMISE`, or controlled enum |
| `outboxEventId` | Tracks delivery, dedup |
| `evidenceRefs` | References to access-protected evidence |

Never store secrets, plaintext key bytes, raw signatures, expected MACs, or full canonical requests in audit events. Credential IDs can still be sensitive, so enforce least-privilege access on logs/events.

### 12.2. SQL illustrating the transactional boundary

Hypothetical PostgreSQL example with tables `hmac_credential`, `security_audit_event`, and `outbox_event`. Exact schemas depend on your system; the SQL below illustrates transaction principles only and **is not a production-ready script**.

```sql
BEGIN;

-- Must use scope approved by IC/Security from authoritative registry.
-- :credential_id parameter comes from verified scope list, not free input.
UPDATE hmac_credential
SET state = 'REVOKED',
    policy_revision = policy_revision + 1,
    revoked_at = CURRENT_TIMESTAMP
WHERE credential_id = :credential_id
  AND state <> 'REVOKED';

-- Service must check actual row count and policy_revision;
-- if zero rows, perform idempotent resolution or raise error.

INSERT INTO security_audit_event (
    event_id, incident_id, operation_id, credential_id,
    actor_id, action, reason_code, occurred_at
)
VALUES (
    :audit_event_id, :incident_id, :operation_id, :credential_id,
    :actor_id, 'CREDENTIAL_REVOKED', 'SECRET_EXPOSURE',
    CURRENT_TIMESTAMP
);

INSERT INTO outbox_event (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :outbox_event_id, :credential_id, 'HMAC_CREDENTIAL_REVOKED',
    :redacted_event_json, CURRENT_TIMESTAMP
);

COMMIT;
```

**Points to implement correctly in real systems:**

1. Use a **transaction** encompassing update, audit, and outbox; never record "REVOKED" audits before state commit succeeds.
2. Guarantee **idempotent `operationId`** via unique constraints or transaction guards; retries must not create conflicting events.
3. Handle optimistic locking/version conflicts: never write a false `REVOKED` audit if the update touched no rows.
4. `payload` contains only controlled identifiers/versions/metadata, never secrets or raw requests.
5. Outbox consumers may deliver events **at-least-once**, so verifiers/cache consumers must deduplicate and apply revisions **monotonically**.
6. If the DB is unavailable, do not declare revocation complete; apply approved edge/deny-policy containment and explicitly report uncertainty.
7. For mass revocation, batch updates with checkpoints, bounded transaction sizes, and **zero security gaps** for pending credentials. Consider setting a **global incident policy epoch/deny marker** to immediately block the affected scope before iterating row by row.

### 12.3. Events are signals, not proof of enforcement

```mermaid
sequenceDiagram
    participant IC as Incident control plane
    participant DB as Authoritative registry
    participant OB as Outbox/event bus
    participant GW as Gateway A/B/DR
    IC->>DB: Revoke credential + increase revision
    DB-->>IC: Committed revision 105
    DB->>OB: Publish revoked event revision 105
    OB-->>GW: Deliver invalidation event
    GW->>GW: Refresh/check revision; apply deny
    GW-->>IC: Report applied revision 105
    Note over IC,GW: Must track un-acked nodes and fail-closed if freshness unmet
```

A consumer ACK must not merely mean "message received": define **the node has applied the policy on the verifier path**. For offline nodes, ensure restarts load the latest version before accepting traffic rather than booting with a stale `ACTIVE` snapshot and syncing later.

## 13. Java: modeling state transitions during incidents

The following Java example illustrates a **policy-level guard**, not a full rotation system. It avoids assigning principals solely from `X-Key-Id`, separates revoked credentials from dependency outages, and keeps policy effective times server-side.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

enum CredentialState {
    PENDING, ACTIVE, SUSPENDED, REVOKED
}

record CredentialPolicy(
        String credentialId,
        String ownerClientId,
        String audience,
        CredentialState state,
        Instant notBefore,
        Instant expiresAt,
        long policyRevision) {
}

enum CredentialPolicyDecision {
    ALLOW_VERIFY,
    REJECT,
    UNAVAILABLE
}

interface TrustedCredentialRegistry {
    // Returns state + revision snapshot from trusted source.
    // Throws when state cannot be determined; DO NOT return null as unknown.
    CredentialPolicy findByKeyId(String keyId)
            throws RegistryUnavailableException;

    // Production must enforce explicit revision/freshness contract.
    boolean revisionIsFresh(long revision)
            throws RegistryUnavailableException;
}

final class RegistryUnavailableException extends Exception {
    RegistryUnavailableException(String message) {
        super(message);
    }
}

final class IncidentCredentialGate {
    private final TrustedCredentialRegistry registry;
    private final Clock clock;

    IncidentCredentialGate(TrustedCredentialRegistry registry, Clock clock) {
        this.registry = Objects.requireNonNull(registry);
        this.clock = Objects.requireNonNull(clock);
    }

    CredentialPolicyDecision evaluate(String untrustedKeyId) {
        try {
            // Null = unknown key per registry contract.
            CredentialPolicy policy = registry.findByKeyId(untrustedKeyId);
            if (policy == null) {
                return CredentialPolicyDecision.REJECT;
            }
            if (!registry.revisionIsFresh(policy.policyRevision())) {
                return CredentialPolicyDecision.UNAVAILABLE;
            }
            Instant now = clock.instant();
            if (policy.state() != CredentialState.ACTIVE
                    || now.isBefore(policy.notBefore())
                    || !now.isBefore(policy.expiresAt())) {
                return CredentialPolicyDecision.REJECT;
            }
            return CredentialPolicyDecision.ALLOW_VERIFY;
        } catch (RegistryUnavailableException failure) {
            // Cannot determine if policy is fresh -> fail-closed.
            return CredentialPolicyDecision.UNAVAILABLE;
        }
    }
}
```

**Limitations explained:**

- `ALLOW_VERIFY` permits only **starting HMAC verification**, **not creating a principal**. You still must fetch the credential's secret, check actual method/raw URI/body, compute MAC, compare safely, check timestamp, nonce, and finally authorization.
- `UNAVAILABLE` differs from `REJECT` in HTTP semantics: unknown registry/freshness errors should **fail-closed 503/5xx**, whereas bad MAC/revoked/unknown key returns public 401 per contract.
- `revisionIsFresh` is a **contract implemented by the engineering team**, potentially requiring authoritative epochs/minimum revisions; a dummy boolean returning true provides zero revocation safety.
- Never print raw `untrustedKeyId` into public logs; a request-claimed key ID is not a verified identity.
- Races remain between policy read and action execution: define linearization points and consistency guarantees. If revocation must stop even in-flight transactions, add rechecks at sensitive business commit points per policy.

### 13.1. Mass-rotate administrative API pseudocode

An administrative workflow must be a **checkpointed state machine**, not a best-effort secret update loop:

```text
requestRotation(incidentId, approvedScope, approvedBy, operationId):
  assert authenticatedOperatorAndApproval()
  assert controlPlaneTrustRestoredOrContained()
  assert scopeIsBoundedAndAudited()

  ensureIncidentContainmentPolicy(approvedScope)  // deny compromised keys
  for credential in authoritativeScopeSnapshot(approvedScope):
      if old credential not revoked:
          revokeAtomicallyWithAuditAndOutbox(credential, operationId)
      newCredential = ensureNewIndependentCredential(
          owner=credential.owner,
          tenant=credential.tenant,
          audience=credential.audience,
          algorithm=approvedAlgorithm,
          operationId=stableDerivedOperationId)
      enqueueSecureDelivery(newCredential.owner, newCredential.id)

  waitForEnforcementEvidenceAcrossAllRequiredVerifiers()
  trackClientSignerCutoverAndNegativeOldKeyTests()
  closeOnlyAfterApprovalsAndAcceptanceCriteria()
```

Never implement `waitForEnforcementEvidence...` with an infinite sleep; it is a verification step with timeouts, alerts, escalation, and manual approvals. If the workflow fails midway, `operationId`/checkpoints enable resuming **without generating uncontrolled extra secrets or re-enabling old credentials**.

## 14. Client communication when rotating all secrets

Partners need to know **they must replace key ID/secret, update signers, and test**, without receiving internal details or secrets over broadcast channels.

A sound incident notice may include:

- Affected services/APIs and time-bounded disruption impact.
- The partner's own credential/key IDs needing replacement, via an authenticated portal.
- When old keys **stop being accepted**; if compromised, state clearly there is no grace period.
- How to retrieve the new secret securely, update SDKs, and re-sign requests.
- Canonical fields unchanged or version-changed: method, raw URI/query, body digest, timestamp/nonce, algorithm, signature encoding.
- How to test requests, interpret HTTP 401/403/503, and supply request IDs for support.
- Retry/idempotency rules for side-effect APIs.
- Identity-verified support channels and procedures if a client cannot access the provisioning portal.

Never attach new secrets to notices, and never ask partners to paste secrets or raw HMAC signatures into tickets "for debugging". Provide **test-only** vectors and secret-free canonical validators instead.

### 14.1. SDKs must treat 401 differently from 503

| Response | Interpretation | What client should do |
|---|---|---|
| `401 Unauthorized` with HMAC challenge | No valid authentication proof; key may be revoked | Check provisioning, key ID/algorithm, canonicalization, clock; **do not** retry indefinitely with old key |
| `403 Forbidden` | Authentication succeeded but lacking permission | Check scope/tenant/resource; do not rotate secret to fix 403 |
| `429 Too Many Requests` | Quota/throttling | Back off per policy/`Retry-After` if present |
| `503 Service Unavailable` | Registry/nonce store may be unverifiable | Bounded retries as appropriate; do not assume secret is wrong |
| `502/504` from gateway | Upstream error/timeout; operation may have executed | Check idempotency/status query before initiating new operations |

If a client gets 401 after the old key was revoked, that may be **correct containment behavior**. Never silence alerts by re-accepting old credentials.

## 15. Tracking rotation progress and catching gaps

An incident dashboard needs both **control-plane state** and **verified data-plane behavior**. Counting generated keys alone does not prove the system is safe.

| Metric/event | Trusted source | Decision supported |
|---|---|---|
| Total inventoried affected credentials | Authoritative registry + incident scope | Any missing owner/region/hop? |
| Old credentials in `REVOKED` | Registry transactions/audits | Has containment state committed? |
| Verifier nodes enforcing ≥ required policy revision | Gateway/backend health/acks + freshness checks | Any stale node still accepting old keys? |
| Positive canaries using new keys | Verified authentication events | Are clients/gateways/backends actually using new keys? |
| Last verified old usage | Auth events with valid MAC/principal proof | Spot pre-revocation transition lag; must be zero successes post-revocation |
| Attempts claiming old revoked keys | Restricted security logs | Abuse/legacy client symptoms; **do not auto-attribute actor** |
| Auth failures `invalid_mac`/`timestamp_window`/`nonce_replay` | Finite verifier reasons | Signer config, clock, or replay bugs |
| `registry_unavailable`/`nonce_store_unavailable` errors | Dependency metrics | Fail-closed availability incidents |
| Clients at `ACKED/VERIFIED_NEW` | Provisioning + verified traffic | Coordinate support; do not assume every cron job migrated |
| Cache/event propagation lag | Outbox + consumer applied revision | Evaluate revocation SLO |
| Unauthorized admin/secret read attempts | Vault/portal audits | Detect ongoing compromise |
| Business 2xx/4xx/5xx and idempotency outcomes | API/business telemetry | Customer impact during recovery |

For Prometheus/Micrometer, use **low-cardinality labels** such as `hop`, `region`, `outcome`, `reason`, and `credentialState`. **Never** use `nonce`, raw path/query, raw signature, secret, request ID, or arbitrary key ID as time-series labels. Per-client analytics require an RBAC-protected event store/aggregator; identity is established solely from verified credentials.

### 15.1. "Rotation complete" criteria

Not merely:

```text
new keys generated == affected keys
```

A stronger criterion:

```text
COMPLETE when:
  authoritative affected-scope snapshot is reconciled;
  every compromised old credential is REVOKED or otherwise denied;
  all required verifier nodes/regions/DR enforce required revision;
  negative tests with old valid MAC fail on every required path;
  positive tests with new MAC, fresh timestamp/nonce pass where authorized;
  gateway->backend credentials and bypass paths are covered;
  no fail-open path on registry/nonce-store outage;
  client provisioning and business recovery meet approved target;
  privileged audits and incident approval are recorded.
```

For clients unable to deploy new keys yet, maintain **unavailable for that client** while continuing incident management; never falsify completion by re-enabling compromised keys. Clearly report unrecovered affected owners and IC-set target dates rather than masking as "100% rotated".

## 16. Security and contract testing after mass rotation

Every batch/cutover needs **positive tests** and **negative tests**, never stopping after one successful request with a new key.

| Test ID | Scenario | Expected outcome |
|---|---|---|
| R01 | Suspected compromised old key, state REVOKED, MAC still valid | 401, no principal/side effect |
| R02 | Unknown Key ID | Generic public 401, no key-existence leak |
| R03 | New key ACTIVE, valid algorithm/canonical | Authentication passes if freshness valid |
| R04 | New key PENDING or before notBefore | 401, does not pass early |
| R05 | Old/new key ID same owner, different secret | Old signature fails against new credential |
| R06 | Client attempts old key after incident cutover | 401 at ingress, backend receives no request |
| R07 | Gateway re-signs with old revoked gateway key | Backend rejects; appropriate 5xx public mapping, no internal realm leak |
| R08 | Gateway re-signs with new key, valid method/raw URI/body | Backend verifies pass, authorization proceeds |
| R09 | Proxy rewrites raw URI or body after signing | MAC fails, no handler, hop-accurate reason |
| R10 | Old/far-future timestamp | 401, does not wrongly claim nonce |
| R11 | Nonce replay across two gateway nodes | At most one valid atomic claim in namespace |
| R12 | Nonce store timeout after MAC passes | 503/5xx, fail-closed |
| R13 | Credential store/epoch unavailable | 503/5xx, does not accept stale cache |
| R14 | Gateway caches stale ACTIVE after DB revocation | Does not pass old key per freshness contract |
| R15 | Standby/DR boots from backup containing old key | Loads new deny revision before serving |
| R16 | Same HTTP/2 connection: R1 old before revoke, R2 old after revoke | R2 rejected, no auth reuse |
| R17 | Valid HMAC request lacking tenant/resource permission | 403/404 per policy, not confused with credential error |
| R18 | Unauthorized client accesses portal for another tenant's secret | 403/404, no secret/metadata leak |
| R19 | Admin action missing approval or replayed operationId | Rejected or idempotent, proper audit |
| R20 | Redis/DB outbox consumer delivers event twice | Revocation applied idempotently, revision never regresses |
| R21 | Client POST retry with new key and new nonce | Business idempotency prevents duplicate if API requires |
| R22 | Client missing or invalid signature | Consistent public 401, nonce not burned |
| R23 | Spoofed `X-Key-Id` header before MAC validation | Assigns no client/tenant identity |
| R24 | New secret present in logs/traces/artifacts | Security test FAILS |
| R25 | Direct backend route bypassing gateway still accepts old | Test FAILS, containment scope must expand |
| R26 | Rollback script tries to reactivate compromised credential | Blocked by policy guard and audited |
| R27 | Staging key reissue matches production secret | Test/config FAILS |
| R28 | CORS `OPTIONS` and health routes | Separate policy; never accidentally bypass auth for business requests |
| R29 | ACTIVE credential with algorithm/canonical version mismatch | 401, no fallback to another secret |
| R30 | Rate limiting when attack traffic uses arbitrary key IDs | Do not treat claimed key ID as verified principal |

### 16.1. Avoiding false positives in negative tests

An old request receiving 401 **does not prove revocation succeeded** if:

- Timestamp expired.
- Nonce was already claimed earlier.
- Body/URI/method was altered after signing.
- Test key wasn't in the registry to begin with.
- Route returned 405 before the HMAC verifier ran.
- Gateway returned 401 while a direct backend path still accepts the old secret.

Therefore, revocation tests must:

1. Use an old test credential **that was active** and passed positive control pre-incident.
2. Compute a **valid** HMAC signature over actual bytes with a fresh timestamp and unused nonce.
3. Transition old credential to REVOKED and confirm revision applied.
4. Send a **freshly signed valid request** using the old secret (do not reuse old signature/nonce).
5. Assert internal decision `credential_revoked`/`revocation_policy_denied` via test channel, public 401, and handler not invoked.
6. Repeat across every protected gateway/backend/direct path/DR, not just one canary node.

New tests must build principals accurately from registry credential owners. Clients with valid MACs lacking permissions must still get 403; **never** use a dummy 2xx route to skip authorization.

## 17. Testing transaction/audit/outbox for mass revocation

A control-plane integration test should inject these faults:

- Credential update succeeds but audit insert fails → whole transaction rolls back, never reports revoked.
- Outbox insert fails → DB transaction rolls back state/audit.
- Worker retries same `operationId` → generates no extra credentials or backwards events; idempotent outcome.
- Two operators concurrently rotate same credential → only one valid state transition, monotonic revision, clear audit.
- Outbox consumer receives duplicate events or out-of-order revisions → cache never regresses from revision 105 to 104.
- Gateway loses event bus connection → must enforce freshness/authoritative checks or fail closed.
- DR node offline longer than TTL returns → must not serve auth from stale snapshot.
- Registry query times out after policy commits → never infer key stays active.
- Batch fails midway through 10,000 credentials → checkpoint shows which keys are revoked vs. pending; broad containment scope protects the remainder.
- Operator loses break-glass permission mid-job → process does not silently extend privileges; requires approved lease/authorization policy.

For **mass rotation**, unit tests mocking an in-memory map are insufficient. Real DB transaction/outbox tests (or semantically equivalent tests), multi-instance Redis/cache tests, and HTTP canaries through gateways are mandatory.

## 18. Chaos drill and tabletop scenario

Suppose an organization discovers a public CI artifact containing HMAC secrets for 200 clients plus the internal gateway secret. Unknown who downloaded the artifact before removal. There are 6 ingress gateway instances, 3 backend clusters, 2 regions, and a DR environment running only on failover. Some clients run cron jobs every 6 hours; the API handles payments and orders.

### 18.1. Hypothetical progression

| Relative milestone | Event | Observation/decision needed |
|---|---|---|
| T0 | Security finds artifact containing secrets | Open incident, lock artifact/permissions, check exposure duration |
| T0+ | Blast radius includes client and gateway keys | List owners, audiences, regions/DR; classify compromise level |
| Containment | Revoke/deny old keys, possibly pause payment endpoint | Prove no old valid MAC passes |
| Recovery | Generate 200 new client credentials and new gateway key | Deliver securely, never share secrets |
| Canary | 10 clients and gateway→backend path use new keys | Positive requests pass and negative old keys blocked |
| Expansion | Batch-distribute/activate new keys | Track owner ACKs, verified new traffic, support |
| DR exercise | Boot DR from old snapshot | Verifier enforces new revision before serving |
| Close | Security confirms all old denied, data-plane tests, audits | Incident closure and postmortem |

These milestones are a **logical order**, not an SLA or guaranteed minute count. During active exploitation, blocking old keys may have to happen before all data gathering completes.

### 18.2. Mandatory fault-injection scenarios

1. **Registry/DB loses connectivity** during revocation worker run. Verify affected scope remains containment-denied and job reports uncertainty rather than claiming completion.
2. **Event bus delayed 10 minutes**. Gateway must not accept revoked keys beyond published freshness guarantees; if forced fail-closed, status must reflect outage 503/5xx.
3. **Region B gateway holds stale ACTIVE cache**. Send old HMAC with fresh timestamp/nonce to region B; must be blocked or test FAILS.
4. **Client cannot fetch new secret** because provisioning portal is locked. Never re-send old secret; trigger secure identity-verified support escalation.
5. **Gateway signer still uses old gateway key** despite client new passing ingress. Backend must reject internal MAC, fire alerts, and map public 5xx properly.
6. **Client retries payment POST after timeout** using new key. Verify via idempotency key that no duplicate payment is created.
7. **DR restores with old keys**. On node startup, require loading deny epoch/revocation state before taking traffic.
8. **Operator selects wrong tenant** in mass revoke. Workflow must block invalid scope or require appropriate approval, logging `operationId` and scope source.
9. **New secret leaks in CI output**. Halt distribution, treat as new compromise cycle; do not declare recovery complete.
10. **Old key used on direct backend bypass route**. Test detects it and adds containment at the proper boundary.

### 18.3. Drill completion evidence

An acceptable report includes:

```text
Incident ID: INC-HMAC-EXERCISE-01 (test only)
Scope: ingress client keys, gateway re-sign keys, direct backend keys
Affected credentials: authoritative inventory snapshot, redacted IDs
Containment: policy revision >= required epoch, fail-closed verified
Reissue: new independent credentials in trusted vault
Provisioning: authenticated owner ACK + verified signed canary
Old-key negative tests: PASS on all expected nodes/routes/DR
New-key positive tests: PASS with method/URI/body/nonce contract
Replay/authorization: PASS
Secret leakage sentinel scan: PASS
Audit/outbox: transaction + dedup + applied revision evidence PASS
Outstanding clients/outages: enumerated with owner and mitigation
Final approval: IC + Security + service owners
```

The report contains **no** plaintext secrets, raw MACs, raw nonces, full bodies, or live credentials. Tests must use test keys, isolated data and configs, and never run destructive drills in production without dedicated approval.

## 19. Critical mistakes when rotating all secrets

| Mistake | Why dangerous | Remedy |
|---|---|---|
| Changing secret only in gateway ENV | Backends/direct paths/caches still accept old | Per-hop inventory, all-region testing |
| Issuing one shared new secret to all clients | One client leak exposes all | Independent keys per owner/credential |
| Keeping compromised old key in grace period | Attacker still signs valid requests | Immediate revoke or risk-assessed containment |
| Sending new secret via unauthenticated email/chat | New secret leaked again | Authenticated portal/secret delivery, audited |
| Creating new keys while vault admin remains compromised | Attacker steals new keys immediately | Restore control-plane trust first |
| Printing secrets in logs to debug | Creates second leak | Redaction + fixture/sentinel tests |
| Treating high 401s as a bug needing old key re-enabled | Nullifies containment | Distinguish auth failures from availability |
| Testing only new key, skipping old-key negatives | Stale nodes can still accept old | All-node negative checks |
| Dropping Redis nonce store to stop timeouts | Replay protection fails open | Fail-closed 503 and fix dependency |
| Forgetting gateway/backend or DR keys | Internal attack path left open | Scope inventory and per-hop cutover |
| Counting issued keys as deployed keys | Clients/jobs still sign with old | Verified request events + owner ACK |
| Auto-falling back to old algorithm on 401 | Downgrades and prolongs compromise | Policy pinning, ban fallbacks |
| Backup restore reviving old keys | Rolls back security state | Independent revocation epoch, startup freshness |
| Retrying POST with new key without idempotency | Duplicate payments/orders | Business idempotency keys |
| Revoking in DB and trusting sent events | Stale node caches still pass | Applied-revision evidence and fail-closed |
| Keeping secrets "for auditing" in event tables | Expands blast radius if logs leak | Audit identifiers/versions, never secrets |

## 20. Pre-incident readiness checklist

A well-prepared organization dramatically reduces containment time and avoids dangerous decisions under stress.

**Inventory and architecture:**

- Catalog of credentials, owners, tenants, audiences, algorithms, canonical versions, hops, regions/DR, and `secretRef`.
- Data-flow graph of client→gateway→backend and direct/bypass routes.
- No single secret shared across unrelated tenants, or active plan to eliminate such legacy secrets.
- Secret store enforces separated read/rotate/revoke permissions, MFA/break-glass, and auditing.

**Protocol/security:**

- Key IDs and algorithms bound to credential registry and canonical contracts; zero fallback attempts.
- Constant-time MAC comparison, bounded input parsers; body hashes over actual bytes.
- Timestamp + atomic nonce claims, proper namespaces, fail-closed on store errors.
- Successful HMAC authentication never bypasses authorization.
- Auth decisions never reused across TCP/TLS/HTTP2 connections.
- Public error contracts distinguish 401/403/429/503/502/504 at proper boundaries.

**Operations:**

- Mass revoke API/workflow with approved scope, idempotency, transactional audit/outbox, and checkpoints.
- Policy revision/epoch mechanism with measurable applied state per verifier.
- Secret-free runbooks for secure provisioning and client notifications.
- Positive/new and negative/old canary templates covering multiple HTTP methods, bodies, and hops.
- Rollback policy that **never revives compromised credentials**.
- Regular drills covering registry outages, event lag, DR restores, gateway key rotation, and double-submit business operations.

## 21. Practice exercise

A Spring Security system uses HMAC-SHA256 over a canonical string containing `method`, `rawPath`, `rawQuery`, `timestamp`, `nonce`, and `SHA256(body bytes)`. The gateway verifies client secrets, checks nonces via Redis, rewrites requests per policy, and re-signs with a gateway secret for the backend. Three clients—`partner-a`, `partner-b`, `partner-c`—each have one active credential; the gateway uses a separate internal credential. Security finds all three client secrets and the gateway secret exposed inside a publicly accessed CI artifact.

**Tasks:**

1. **Draw trust boundaries and inventory**: list all four affected credential types, owners, regions, key IDs, and usage sites. Include DR/direct access, not just the three clients.
2. **Write incident severity/scope**: state knowns/unknowns, evidence refs, and decision to pause endpoints vs. revoke immediately. Explain why old keys cannot stay active as in routine rotation.
3. **Design registry state machine**: `ACTIVE → REVOKED` for old keys, `PENDING → ACTIVE` for new keys; forbid `REVOKED → ACTIVE` transitions during incidents without a new credential issuance workflow.
4. **Design idempotent operations**: implement state/audit/outbox transactions, policy revisions, and checkpoints. Describe behavior when a DB step rolls back or an outbox consumer replays events.
5. **Generate new test keys**: use CSPRNG, distinct key IDs, independent secrets; design secure delivery to the right clients and gateway operators.
6. **Implement verification contract**: sign new requests with exact method/raw URI/body, timestamp/nonce. New client passes; revoked old client fails even with valid MAC and fresh nonce.
7. **Test multi-hop**: gateway re-signs with new gateway key; backend verifies outbound; test a proxy rewriting raw URI post-signing and verify rejection.
8. **Test fail-closed**: Redis nonce store timeout or registry/cache epoch unavailable → 503/5xx, no principal created, handler not invoked.
9. **Test replay/idempotency**: send same nonce through two gateway nodes, only one claim succeeds; retry payment with fresh nonce and idempotency key, only one business operation commits.
10. **Test cluster-wide cutover**: simulate region B/DR holding stale credential state; prove freshness guards/deny policies block old-key requests.
11. **Test portal authorization**: client A cannot view B's new secret; zero secrets appear in audits, logs, or test reports.
12. **Write closure report**: state total affected/revoked/reissued/verified credentials, applied policy revision per node, negative/positive test evidence, outstanding clients, and approvals.

### Self-assessment questions

1. How does "rotate all secrets" differ from "rotating one client's secret" in scope and completion evidence?
2. When secrets are suspected exposed, why can't an old grace period be kept just to avoid downtime?
3. Why can issuing new keys through a compromised provisioning account prolong an incident?
4. Why shouldn't one new shared secret be generated across multiple tenants?
5. How must a request with a REVOKED key yet cryptographically valid MAC be handled?
6. Why does "outbox event published" not prove all gateways/backends enforced revocation?
7. What must happen when Redis times out during a nonce claim with an uncertain outcome?
8. Why do HTTP keep-alive or HTTP/2 forbid reusing authenticated principals for subsequent requests?
9. How do internal gateway keys differ from client keys, and why must both be inventoried?
10. Why does seeing HTTP 401 after cutover not by itself prove the old key was revoked?
11. When retrying a POST with a new key, why is a business idempotency key still needed?
12. Why must a request claiming a partner's key ID never be attributed to that partner before MAC verification?
13. How do you ensure a DR restore never resurrects old keys?
14. Why do DB + outbox transactions require idempotency and verifier applied revisions?
15. When can an incident be declared contained, and when can a client be declared recovered?
16. If rolling back a new SDK fails to work, why must the exposed old secret never be reactivated?

**Target outcome:** learners can coordinate and verify a **full HMAC secret rotation** at incident-response grade: scoping blast radius, blocking compromised keys, issuing and delivering independent new secrets, governing gateways/backends/DR via policy revisions and audits, preserving request-level HMAC/freshness/replay/authorization, distinguishing 401/403/503 errors, running canary + negative tests, and closing incidents based on proof **old keys are no longer accepted** rather than merely counting generated secrets.
