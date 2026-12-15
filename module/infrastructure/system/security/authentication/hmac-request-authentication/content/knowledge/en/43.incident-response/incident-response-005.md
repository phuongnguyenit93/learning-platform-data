# Emergency key revocation in HMAC HTTP request authentication systems

## 1. Context: why is an emergency revocation procedure needed?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server use a **shared secret** to compute and verify HMAC signatures over a **canonical request** comprising HTTP method, URI, headers, and/or body per contract. Components like `X-Timestamp` and `X-Nonce` limit replay, while key rotation replaces secrets over their lifecycle. When a shared secret is exposed, whoever holds it can **forge valid signatures for new requests** within that credential's scope. The system cannot use the HMAC result to distinguish requests sent by the legitimate client from those crafted by someone who obtained the same secret.

**Emergency key revocation** is terminating the authentication capability of a credential or **a specific key version** immediately upon signs of compromise, abuse, or loss of trust. The incident response goal is to **block accepting new requests with the affected key**, scope the impact of already-accepted requests, deploy replacement credentials, and safely restore service.

Common scenarios:

- Shared secret accidentally appears in logs, dumps, repositories, tickets, or CI artifacts.
- A client/partner machine is compromised; the attacker can read the secret from configuration or memory.
- Secret sent to the wrong recipient, or a former employee/integration still retains a copy after losing access.
- System detects requests with **valid HMACs** that are anomalous in origin location, timing, method, URI, or frequency; key compromise must be investigated.
- A KMS/secrets manager provider, gateway, or intermediary service reports an incident potentially affecting credentials.

**Core point:** revoking a key does not automatically reverse executed transactions, erase old access trails, or solve a hijacked client machine. Nor does it replace **authorization**: requests with valid HMAC must still pass tenant, scope, role, and resource policies; conversely, a revoked key must never reach business execution even if the client previously held permissions.

After this lesson, learners will be able to design a scoped HMAC key revocation runbook, invalidate and propagate state to all verifiers, handle key rotation during incidents, verify enforcement at both gateways/proxies and Java/Spring applications, and record evidence for investigation and postmortem.

## 2. Distinguishing emergency revocation from routine key rotation

A system may support multiple key versions for the same client to rotate keys without downtime. In planned rotation, the old version may be accepted **during a policy-allowed transition window**. For a key confirmed or suspected compromised, continuing to accept the old version in that window means **leaving an entry point open to whoever holds the secret**.

| Attribute | Planned rotation | Emergency revocation |
|---|---|---|
| Trigger | End of cycle, algorithm/policy change, or infra migration. | Suspected secret leak, loss of trust, signs of abuse, containment demand. |
| Old key | May remain in `GRACE` state for a defined period. | Transitions to `REVOKED`/`DISABLED`; **must not authenticate further**. |
| New key | Can be pre-issued and phased in gradually. | Issued via secure channel after containing leak path and verifying client. |
| Priority | Service continuity and compatibility. | Damage limitation, blocking unauthorized use, preserving evidence. |
| Rollback | Can revert to old version if still trusted and policy-compliant. | **Never re-enable a compromised key** to fix config bugs. |
| Verification | Old/new work concurrently within time limit. | All nodes must reject old key despite valid signature and timestamp/nonce. |

Not every mass authentication failure is key exposure; canonicalization bugs, clock skew, or unsynchronized key rotation can also cause `401`s. However, when sufficient signs demand isolation, **do not wait to uncover every root cause before locking down the exploit path**. Incident severity thresholds, authority to act, and disruption tolerances must be defined in the organization's operational runbook.

## 3. Identifiers and state model for precise revocation

Do not store a single `enabled` boolean tied solely to a "client" if the client has multiple key versions. Define the exact **revocable unit**: one key version, all credentials of a client, a tenant, or an entire key-issuance system. In practice, maintain stable `(clientId, keyId)` identifiers and state paired with update timestamp or revision.

| State | Allowed to verify new requests? | Notes |
|---|---|---|
| `ACTIVE` | Yes, if remaining checks pass. | Key currently permitted for use. |
| `GRACE` | Only if routine rotation policy permits and unexpired. | Never applies to a key suspected compromised. |
| `SUSPENDED` | No. | Temporary isolation during investigation; may require controlled review to reopen. |
| `REVOKED` | **No, unconditionally.** | Terminal state for compromised key versions. |
| `EXPIRED` | No. | Scheduled expiration, distinct from compromise incidents. |

Example credential metadata **containing no raw secret**:

```json
{
  "clientId": "partner-payments-a",
  "keyId": "hmac-key-2026-11-a",
  "algorithm": "HmacSHA256",
  "secretRef": "secrets-manager://example/credentials/key-version",
  "state": "REVOKED",
  "revision": 18,
  "revokedAt": "2026-11-28T04:10:00Z",
  "reasonCode": "SUSPECTED_COMPROMISE",
  "incidentId": "INC-HMAC-2026-042"
}
```

These values are illustrative only. Never treat `keyId` as a secret; it is a lookup identifier observable in requests and logs. When looking up from `X-Key-Id` or `X-Client-Id`, scope lookups by tenant/client, enforce identifier bindings in the canonical request, and **never brute-force try every stored secret to find a matching signature**. If multiple partners **share the exact same secret**, someone holding the secret can impersonate any party within the shared scope: revocation scope must cover **every client/key reference using that secret**, not just one `keyId` label.

A key in `REVOKED` state must never transition back to `GRACE` due to a late-running automated rotation job. State transitions must be monotonic, idempotent, and guarded by conditional updates/revisions to avoid races with key issuance and activation jobs.

## 4. Response runbook: from detection to containment

### 4.1. Incident activation and scoping

Upon receiving a credible signal, the on-call responder records an **incident ID**, detection time, signal source, severity, and responsible owner. Confirm at minimum:

1. **Which credential?** Identify `clientId`, `keyId`/version, environment, scope policy, issuance time, and last-used time; use only **references/fingerprints**—never paste secrets into tickets or chat.
2. **Where was the leak?** e.g., CI artifact, host, container, secret store, or partner machine. Preserve access trails for forensics; avoid deleting or altering evidence before an appropriate protected copy is captured.
3. **Who could be affected?** List all services, SDKs, clients, tenants, gateways, environments, and regions using the same secret or copies of it.
4. **Is exploitation occurring?** Correlate audit metadata with sensitive endpoints, timestamps, request IDs, source IPs/devices, and anomalous frequency; never conclude solely from IP or from a valid signature.
5. **Where to isolate?** If the key belongs to a single client, prioritize blocking that exact client/key version. If secrets are shared, uncertainty is high, or the revocation store is untrusted, consider temporarily blocking the entire integration group/endpoint at ingress under incident command authority.

Impact assessment runs **in parallel** with containment. Never use "still analyzing logs" as a reason to delay locking a confirmed exposed credential.

### 4.2. Invalidating the key at the authoritative source

An authorized operator transitions key state in the **authoritative data source** (credential registry or secrets management control plane) via an atomic, audited operation:

```text
revoke(clientId = partner-payments-a,
       keyId = hmac-key-2026-11-a,
       reason = SUSPECTED_COMPROMISE,
       incidentId = INC-HMAC-2026-042)

expected: credential state = REVOKED
          revision advanced
          no grace-period override
          audit event committed
```

Do not treat **deleting a secret on one node** as revocation: other verifiers may still cache the secret; a service may re-fetch it from backup or read replicas; a gateway may verify upfront. Conversely, editing secrets manager alone **without changing authentication state** also fails to block the key if apps cache the old copy.

For transactional registries, state transition can be illustrated in hypothetical SQL:

```sql
-- Illustrative pattern; adapt to actual schema and transaction semantics.
UPDATE hmac_key_versions
   SET state = 'REVOKED',
       revoked_at = CURRENT_TIMESTAMP,
       state_revision = state_revision + 1
 WHERE client_id = :client_id
   AND key_id = :key_id
   AND state <> 'REVOKED';
```

In the same workflow, record an audit for the revocation request, actor, reason code, and new revision. Repeated invocations must preserve `REVOKED` (idempotent), never flipping back to `ACTIVE`. If revoking an *entire* client, mark all verifiable versions and disable self-service key issuance for the suspected compromised client, per incident policy and scope.

### 4.3. Propagating the block to all verification points

An HMAC system may verify at edge gateways, Spring Security `OncePerRequestFilter`, WebFlux `WebFilter`, or internal services. Identify **every point capable of passing requests through authentication**. After registry updates:

- Send invalidation events keyed by `clientId/keyId/revision` to verifiers, gateways, and distributed caches; monitor retries, dead-letters, and disconnected consumers.
- Ensure verifiers apply the higher revision; caches must never let a stale `ACTIVE` record **overwrite** a newer `REVOKED` state.
- For near-instant revocation requirements, use appropriately consistent online state checks on the request path or a **revocation gate** verifiers must consult. Cache TTLs only bound staleness latency—**they do not guarantee instant cutoffs**.
- When the state store or invalidation channel loses connectivity, explicitly enforce **fail closed** on high-risk endpoints/credentials, or block at the gateway until synchronization is verified. Falling back to stale caches indefinitely defeats emergency revocation.
- Check every region, replica, pod/service version, API gateway, retry queue, and long-lived connection capable of key-based authentication.

Illustrative diagram:

```mermaid
flowchart LR
    I[Incident commander] --> R[Credential registry: REVOKED]
    R --> E[Revocation event + revision]
    E --> G[API gateway]
    E --> S[Spring / WebFlux verifier]
    E --> X[Other services / regions]
    G --> D[Deny old key]
    S --> D
    X --> D
    R --> V[Authoritative revocation gate]
    V --> G
    V --> S
```

Only report "cluster-wide revocation effective" once **evidence exists from every authentication path**. If any point remains unverified, record it as residual risk and apply additional isolation measures.

### 4.4. Handling in-flight requests and side actions

Distinguish three timeframes:

| Request | Scope of revocation impact |
|---|---|
| Arrives **after** revocation policy takes effect at verification point | Must be rejected even if HMAC is valid, timestamp is fresh, and nonce is unused. |
| Read `ACTIVE` state but **authentication not yet finished** | Subject to races; require revocation gate/revision recheck at decision point or ingress blocking. |
| Already authenticated, authorized, and **executed business logic** before revocation | Revocation cannot automatically undo; review transactions, minted tokens/sessions, and apply suitable compensation. |

Under concurrency, reading `ACTIVE` from cache and verifying HMAC prior to the revocation command **does not prove** subsequent execution remains safe. For sensitive actions, consider rechecking revision right before committing business side effects, combining revocation barriers/ingress gates, and defining the acceptance linearization point. Even with double checks, race windows remain unless request acceptance and revocation commands are properly synchronized.

If HMAC authentication minted downstream tokens, sessions, or derived credentials, **revoke/restrict those artifacts as well** per incident scope. If requests already enqueued asynchronous messages, review and isolate suspicious tasks before they mutate state; use audits, idempotency keys, and authorized business reversal/compensation workflows.

## 5. Safe issuance of new keys and service recovery

Once the old key is blocked, issue a new key only when authorized recipients are verified and secret distribution channels are secure. If deployment pipelines or client machines remain compromised, issuing a new key immediately can expose the new key as well.

Procedure should include:

1. **Contain the leak source:** remove secrets from public places, remediate compromised accounts/tokens/permissions, preserve evidence before cleanup. Removing a secret from one file or new commit **does not** erase copies in history, caches, or artifacts.
2. **Generate a new secret** using a CSPRNG with policy-compliant length/algorithm; assign a new `keyId`, new secret store/KMS reference, and least-privilege permissions. Never reuse the old secret or predictable variants of it.
3. **Verify the recipient:** confirm partner/client identity via pre-agreed out-of-band channels if needed; transfer secrets via an access-controlled, audited credential delivery channel. Never send raw keys over tickets, chat, plain email, or logs.
4. **Activate the new key version** in the registry and client config while keeping the compromised version `REVOKED` with **no grace period**. In multi-client systems, restrict the new key strictly to the rightful client/tenant and scope.
5. **Test end-to-end:** requests signed with the new key must pass authentication when method/URI/headers/body, timestamp, and nonce match contract; requests with the old key must fail everywhere.
6. **Monitor and stabilize:** watch `401/403` rates by error category, verification latency, retry counts, gateway/nonce store health, and partner impact. Reopen blocked traffic in controlled stages with full evidence.

When issuing the new key, the client must select `X-Key-Id`/version and sign accurately under the same canonical request contract. If the key identifier sits in signed headers, it must be signed; if used to look up secrets before signature verification, still scope lookups to client/tenant, validate format/uniqueness, and enforce proper identity bindings in signed data. Never add a branch that says "if signature fails with new key, retry with revoked old key".

## 6. Designing Java/Spring verifiers to reject revoked keys

### 6.1. Order of checks

An illustrative request contract uses `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. `clientId/keyId` are bound to the canonical request; the key store uses these identifiers to fetch the right secret. Recommended sequence:

1. Parse request and reject missing, duplicate, or malformed required headers; enforce size, URI/header/body bounds per contract to prevent DoS.
2. Look up credential by `clientId` and `keyId`; if absent or in `REVOKED`/`SUSPENDED`/`EXPIRED` state, **reject before using the secret**.
3. Verify contract version, canonical method, raw URI, signed headers, and body bytes; compute HMAC from allowed secret, compare signatures in constant-ish time after checking length/encoding.
4. Check timestamp freshness and nonce uniqueness within appropriate scope (client/key version) using an **atomic** nonce reservation with suitable TTL. Step order may vary by anti-replay/DoS design, but never record a valid nonce from a request with an invalid signature.
5. Recheck state/revision via a **revocation gate** before publishing authentication success; for instant-block requirements and sensitive actions, design barriers with clear decision points.
6. Only then construct principal/authorities and pass to authorization and controllers.

Illustrative Java pseudocode (interfaces, types, and policies are application-defined, not built-in Spring Security APIs):

```java
AuthenticationResult authenticate(HttpRequest request) {
    ParsedHmacHeaders headers = parseStrictly(request);
    // Scope lookup by client; client-supplied keyId is not an authority.
    KeyVersion key = keyRegistry.find(
        headers.clientId(), headers.keyId(), ReadMode.STRONG);

    if (key == null || !key.canVerifyNow()) {
        throw invalidCredential(); // Uniform external response.
    }

    byte[] canonical = canonicalizer.build(request, headers);
    byte[] suppliedMac = signatureCodec.parseAndValidate(headers.signature());
    byte[] expectedMac = hmacSha256(key.secretBytes(), canonical);
    if (!MessageDigest.isEqual(expectedMac, suppliedMac)) {
        throw invalidSignature();
    }

    clockSkewPolicy.requireFresh(headers.timestamp());
    // Use atomic insert-if-absent only; TTL per replay policy.
    nonceStore.requireUnusedAndMark(
        key.clientId(), key.keyId(), headers.nonce(), headers.timestamp());

    // Do not rely on state cached at the start of the request.
    if (!revocationGate.mayAuthenticate(
            key.clientId(), key.keyId(), key.revision())) {
        throw invalidCredential();
    }
    return authenticatedPrincipal(key.clientId());
}
```

This snippet explains the **control concept**; in particular, `mayAuthenticate` must match the system's concurrency and consistency model. An independent read at the end does not guarantee stopping a request that passed that point right as revocation committed. Design barriers or ingress gates with explicit contracts for in-flight requests. In real systems, never keep `byte[] secret` in logs/exceptions, control lifetime/copies, and use proper key management.

Internal errors such as `KEY_REVOKED`, `INVALID_SIGNATURE`, `REPLAY_DETECTED`, and `CLOCK_SKEW` should have separate metrics/audits. External client responses may collapse into a generic authentication error (e.g., `401` per API contract) to avoid leaking credential existence. When HMAC succeeds yet permissions lack, authorization may return `403`; **do not misclassify authorization errors as key compromise**.

### 6.2. Caching, races, and fail-closed behavior

Writing `state=REVOKED` to a database alone is insufficient when nodes cache `ACTIVE` for minutes. Define and measure the **revocation effectiveness window**: from revocation commit until the last verification point stops accepting the key. Under strict security requirements, target enforcement at a strongly consistent control gate; where lag is tolerated, state explicit bounds and mitigations.

One design uses **monotonically increasing revisions**. When a cache receives `REVOKED, revision=18`, an older event carrying `ACTIVE, revision=17` must be ignored. A verifier on revision 17 must be blocked at the gate when authoritative revision is 18. Also test out-of-order events, duplicate messages, node restarts, and lagging read replicas.

For critical mutating endpoints, temporary gateway/ingress isolation narrows race windows. Never fall back to "if key registry errors, accept stale cache" when revocation status is uncertain.

## 7. Mandatory test suite for emergency revocation

The following cases should use **test secrets and fake clocks/nonce stores**, simulating multiple verifiers/gateways. Never test emergency workflows by deliberately putting production secrets into logs or public environments.

| Test case | Setup | What must be observed |
|---|---|---|
| Baseline | Key A `ACTIVE`, valid HMAC, fresh timestamp, unused nonce, authorized principal | Authentication passes, endpoint executes per policy. |
| Revoke A | Set key A to `REVOKED`, send new request signed **validly with secret A** | Rejected despite valid signature and fresh nonce; controller does not run. |
| Other key of same client | Key B of same client remains `ACTIVE`, unaffected | Key B keeps working if policy revokes only A. |
| Entire client | Revoke all versions or disable client | A, B, and all related keys rejected; no fallback paths. |
| Compromised rotation GRACE | Key A in `GRACE`, then revoked | A stops working immediately without waiting for `graceUntil`. |
| Out-of-order events | Receive `REVOKED rev18` then `ACTIVE rev17` | Cache retains `REVOKED rev18`. |
| Stale cache | Node missed invalidation, still caches A `ACTIVE` | Revocation gate or ingress block rejects A; otherwise SLA gap exposed. |
| New node / restart | New node boots post-revocation | Does not load stale active record from snapshots/backups. |
| Store outage | Lose registry connectivity while A suspected compromised | Fail-closed endpoints reject; do not accept expired key caches. |
| Concurrency | Revoke A while many requests using A arrive | Measure in-flight request scope; post-effective point, no new requests accepted. |
| Wrong signature | Key `ACTIVE` but wrong HMAC | Rejected for signature; nonce not claimed as valid request. |
| Replay/freshness | Valid HMAC for A but duplicate nonce or stale timestamp | Blocked by replay/freshness independently of key status. |
| Authorization | Key B `ACTIVE`, valid HMAC, principal lacks permission | Authentication passes, authorization denies. |
| Multi-region / gateway | Send to every ingress, node, deployment region | No path accepts key A. |
| New key | Issue new key C for right client/secret, fresh nonce | Request signed with C succeeds, request signed with A stays blocked. |

**Testing "revoke A" is especially critical:** if tests only send an already-invalid old signature, the server will return `401` even if revocation is completely broken. You must prove a request with **valid HMAC using secret A is rejected specifically because A's status is revoked**. Across multiple requests, use distinct nonces or reset test stores to avoid confusion with replay. If statuses/clocks are mocked, ensure mocks reflect the order and timing of the real pipeline.

Example behavioral test specification:

```text
GIVEN client=partner-a, key=A, state=ACTIVE, timestamp fresh
  AND correctly signed request with nonce=N1
WHEN verify()
THEN authentication succeeds

GIVEN key=A has been marked REVOKED and propagated to all verifiers
  AND correctly signed request using secret A with nonce=N2
WHEN verify()
THEN authentication fails with internal reason KEY_REVOKED
  AND no payment/order/resource mutation occurs

GIVEN key=C is newly issued for the same client and state=ACTIVE
  AND correctly signed request using secret C with nonce=N3
WHEN verify()
THEN authentication succeeds (subject to separate authorization)
```

## 8. Observability, investigation, and incident communication

A successful revoke command in the control plane is not proof all data is protected. Record:

| Evidence | Purpose |
|---|---|
| Incident ID, approver/operator, decision and commit timestamps | Trace actions and operational accountability. |
| `clientId`, `keyId`, key revision, before/after states, credential scope | Know exact impact scope; store no raw secrets. |
| List of verifiers/gateways/regions and revision received by each | Prove propagation and spot un-updated nodes. |
| Probe results with valid HMAC using old key from each point | Confirm key is truly no longer accepted. |
| Request IDs, endpoints, times, error types, and business audits in suspected window | Identify suspicious actions needing review and remediation. |
| New key issuance/distribution results and live client checks | Confirm recovery without recreating leak paths. |

Metrics should distinguish `revocation_propagation_lag`, unacknowledged verifier count, `key_revoked_rejection_count`, `signature_mismatch_count`, `replay_rejection_count`, and new-key auth success rate. Investigative log sets must be protected under retention and access policies. Never log shared secrets, full signatures, sensitive canonical strings, or request bodies; even with fake test data, keep test environments cleanly separated from production.

In notifications to clients/partners, provide only necessary details: which credential was disabled by **key identifier**, affected service scope, how to securely obtain the new key, required client actions, and support contacts. Never send a secret copy over a channel suspected compromised. If data or transactions may be affected, coordinate with security, legal, and stakeholders per applicable notification obligations.

## 9. Incident closure criteria and post-incident lessons

Remediation is complete only when evidence supports:

1. Compromised key/version is `REVOKED` in the authoritative data source; rotation jobs and fallbacks cannot re-enable it.
2. All relevant gateways/verifiers/regions reject **requests with valid HMAC under the old secret**; any unverified point is isolated.
3. In-flight requests, derived sessions/tokens, queues, transactions, and affected resources are assessed; remediation or plans exist for side effects needing correction.
4. Initial leak path is fixed or sufficiently mitigated to issue a new secret; the new key is distributed only to authenticated identities with auditing.
5. Client using new key is tested end-to-end; `401` errors from old keys and `403` errors from missing permissions are distinguished.
6. Incident timeline, revocation effectiveness metrics, test evidence, blast radius, and operational decisions are archived for postmortem.

In the postmortem, determine how the secret leaked, why detection was fast or slow, where state was cached too long, whether any requests were accepted post-revocation, whether key lifecycle allowed multi-client sharing, and which blast-radius controls (per-client unique secrets, least-privilege scopes, key versioning, secret masking, secret scanning, rotation and audit workflows) need improvement.

### Practice exercise

Simulate a system with one API gateway and two Spring services performing HMAC authentication for `partner-a`. The client has two versions: A in `GRACE` and B `ACTIVE`. An operator discovers secret A in a CI artifact. Write an operational runbook to **revoke only A**, simulate one service missing invalidation, and verify requests **validly signed with A** are still rejected. Then test the scenario where B uses the **same physical secret** as A: explain why revocation scope must expand.

Continue by simulating issuing C with a new secret, verifying requests signed with C authenticate and receive proper scoped authorization, while A is never accepted again. Record a timetable from detection until each verifier confirms the revision, listing in-flight requests and business side effects to check. The exercise passes when learners demonstrate **old-key blocking**, **new-key recovery**, and **visibility into residual risk** without exposing secrets.
