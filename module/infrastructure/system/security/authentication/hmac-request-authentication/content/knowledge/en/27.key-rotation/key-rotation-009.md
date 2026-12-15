# Emergency rotation in HMAC request authentication

## 1. What is emergency rotation and when is it needed?

In an **HTTP request authentication system using HMAC with a shared secret**, each client uses a credential consisting of a key identifier (key ID or `client ID + key version` pair) and a secret to generate a signature over a **canonical request**. The server looks up the exact secret, reconstructs the canonical request per the signing contract, and verifies the HMAC. When a secret is at risk of exposure, an attacker holding it can create **valid HMAC signatures for forged requests**. Timestamps and nonces prevent replay of old requests, but **cannot stop someone who already holds the secret from signing new requests with fresh timestamps and fresh nonces**.

**Emergency key rotation** is the process of replacing and invalidating one or more secret generations during incident response, aiming to minimize as quickly as possible the window during which an untrusted secret can still be used to authenticate. It differs from scheduled rotation by prioritizing **blocking the dangerous credential**, even if clients using that credential may experience service disruption.

Common triggers:

- A secret appears in logs, tickets, emails, configuration files, source code repositories, or public/out-of-bounds artifacts.
- A device, CI runner, server, configuration store, or secret manager with read access to the shared secret is compromised or suspected of compromise.
- Requests are observed signed with a valid credential that do not match known client activity; someone else is suspected of holding the secret.
- Personnel or an integration loses trust while still holding an issued secret; a partner reports credential loss.
- Operational policy requires an immediate key change following an incident or high-impact provisioning mistake.

**Distinguishing events from conclusions:** a spike in HMAC errors may be caused by canonicalization through a proxy/gateway, version misconfiguration, or clock skew; it does not by itself prove secret exposure. However, if the risk of unauthorized use is high enough, it is still valid to **temporarily suspend the key while investigating**. The decision must be recorded with its rationale and approver per the incident response process.

### Comparing scheduled rotation and emergency rotation

| Criterion | Scheduled rotation | Emergency rotation on suspected exposure |
| --- | --- | --- |
| Primary objective | Planned key change while preserving compatibility | Block use of an untrusted secret |
| Two keys simultaneously ACTIVE | Acceptable during a transition window | Do not keep a suspected exposed key just for transition |
| End time of old key | Per rollout schedule and completion criteria | As soon as possible after revocation decision, with enforcement |
| Issuing the new key | Can be prepared and tested in advance | Generated/provisioned via trusted channel under incident conditions |
| Client impact | Strive to avoid disruption | Disruption may be necessary to protect the system |
| Monitoring | Migration progress, error rates | Actual revocation speed, abuse, recovery, blast radius |
| Rollback | Can revert to old key while still trusted | Never reactivate a secret determined to be exposed |

In particular, **issuing a new secret does not mean rotation is complete**. If the old secret remains ACTIVE or a gateway still accepts it from cache, the risk of forgery persists.

## 2. Blast radius and emergency decisions

Before changing state, accurately identify *what lost trust*:

| Case | Minimum remediation scope |
| --- | --- |
| Only client A's secret, key version K7, is exposed | Revoke A's K7; evaluate other versions that may have been accessed |
| A file containing multiple client secrets is exposed | Revoke all credentials in the file or potentially exposed |
| A principal has multiple keys and all may have been read | Invalidate the principal's affected credentials before issuing new ones |
| Secret manager or provisioning pipeline is compromised | Investigate access scope; may require group revocation and isolating provisioning |
| Unsure which secret was exposed, but evidence of unauthorized access exists | Apply containment for the justified worst-case scope; narrow down after investigation |

A Key ID is a **lookup** identifier, not an independent trust boundary. A secret might be shared across multiple services due to legacy design, so identify all verifiers, gateways, regions, and environments (production, staging) that trust it. If the same secret was used across multiple environments, every place it is used must be handled according to the verified blast radius.

An emergency decision must answer four questions:

1. **Which keys must stop immediately?** Identify client/principal, key ID, key version, current state, environment, and discovery time.
2. **Must the entire client be blocked before issuing a new key?** When the exposed version cannot be isolated or the client's trustworthiness itself is compromised, temporarily suspend all credentials of that principal.
3. **How do we ensure every verifier blocks it?** Identify the authoritative state source and cache/invalidation mechanism; if freshness cannot be proven, fail closed for the affected scope.
4. **Is the new-key delivery path still trustworthy?** Never send the new secret over the compromised channel or rely solely on the exposed credential to verify the recipient.

When forced to choose between service disruption and continuing to accept a known exposed secret, do not silently extend the acceptance window. Any exception decision must be evaluated, recorded, and scope-limited by authorized personnel; system security policy should default to **never reusing a revoked key**.

## 3. Credential model and state during revocation

Example of a system using a `(client_id, key_version)` pair to select the exact secret:

| client_id | key_version | state | valid_from | expires_at | secret_ref |
| --- | --- | --- | --- | --- | --- |
| partner-a | 7 | REVOKED | 2026-10-01 | 2027-01-01 | vault/partner-a/k7 |
| partner-a | 8 | ACTIVE | 2026-11-28 | 2027-02-01 | vault/partner-a/k8 |

After the incident, every request declaring version 7 must be rejected **even if the K7 signature is mathematically valid and `expires_at` has not yet passed**. A version 8 request proceeds only if K8 was genuinely issued to a trusted client, is valid, has a correct signature, valid timestamp/nonce, and passes authorization.

An illustrative lifecycle model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Issue new version
    PENDING --> ACTIVE: Activate after checks
    ACTIVE --> SUSPENDED: Temporary isolation
    SUSPENDED --> ACTIVE: Lift suspension after investigation
    ACTIVE --> REVOKED: Emergency revocation
    SUSPENDED --> REVOKED: Exposure confirmed
    ACTIVE --> RETIRED: Planned retirement
    REVOKED --> [*]
    RETIRED --> [*]
~~~

Critical security invariants:

- **REVOKED** is a terminal state for a version deemed untrusted; never transition it back to ACTIVE. If service must be restored, create a new version with a new secret.
- The ACTIVE state alone is not enough for acceptance: the server must also check `valid_from <= server time < expires_at` and any revocation flags.
- Do not swap the secret under the same key ID/version. Each version identifies an immutable secret; prevent caches and audits from mixing key generations.
- A new key version must point to a secret generated independently using a cryptographic random source (CSPRNG); never copy or append suffixes to derive a new secret from an old one.
- Do not trust a `"latest"` header or automatically try older keys when the signature for the declared key fails.
- Credential revocation serves **authentication**. Permission to call an API is still decided by **authorization** policy after authentication.

Simply flipping an `is_current` field or setting K8 as “default” will not protect the system if K7 is still accepted during HMAC verification.

## 4. Incident response runbook: from detection to recovery

The following process assumes a centralized credential state registry or authoritative data source, a secret management system, gateway operations, and a client owner. Role names may vary by organization, but decision and verification responsibilities must be clear.

### Step 1 — Intake alert and preserve evidence

Record discovery time (UTC), reporter, environment, client/principal, key ID or version, suspected exposure location, and suspicious requests with correlation IDs. If the exposure source is a log or repository, restrict access immediately and preserve evidence per incident procedures. **Never copy secret values into tickets, reports, chats, test logs, or shell commands**.

Separate three timestamps: time of *possible exposure*, time of *detection*, and time when *verifiers actually stopped accepting it*. The intervals between these timestamps are critical for investigating requests accepted during the exposure window.

### Step 2 — Block use of the old credential

Set K7's state to SUSPENDED if immediate isolation is needed during investigation, or REVOKED once replacement is confirmed. The decision must pass through an authenticated and separately authorized administrative channel, with the change audited.

If the exact version cannot be looked up/revoked because the admin system is impaired, use an **emergency block mechanism at the verifier or gateway layer** by principal/key ID to block at the authentication point, paired with subsequent source-state reconciliation. This mechanism must have restricted access and fail closed when key safety cannot be proven.

**Do not wait for K8 to be issued successfully before starting to block an exposed K7.** Delaying revocation to avoid downtime extends the forgery window.

### Step 3 — Issue a new version and secret

Create a new K8 with a **never-before-used** key ID/version, an independent random secret, and a ref to storage protected by vault/KMS or an appropriate secret management service. Allocate transactionally so two concurrent tasks cannot pick the same version. Keep K8 in PENDING while verifying metadata and delivery channels.

Never reuse the old secret, store the plaintext secret in the registry, emit it to logs/metrics, or copy it into uncontrolled support tools. If the old provisioning path was compromised, establish a trusted provisioning path before creating the new key; otherwise, K8 may be exposed immediately after issuance.

### Step 4 — Deliver via secure channel and activate

Verify the person/application receiving the new secret using a trusted method **independent of the suspected exposed credential**; for example, via an admin channel with MFA and appropriate authorization, workload identity, or a protected provisioning workflow. Never put the new secret in plaintext in emails or tickets.

Test the client signing requests with K8 under the supported canonical request contract; only after verifiers can look up K8 and data has synced, transition K8 to ACTIVE. The client must update both the **secret and key ID/version**, avoiding a misconfiguration of version 8 still signed with K7.

### Step 5 — Confirm all verification points block K7

Reading REVOKED from the source registry is only part of the work. K7 must be tested across every relevant instance group, gateway, region, and cache layer. Send environment-appropriate test probes, including valid HMAC requests **generated with controlled test keys** in a test workflow, to measure whether any node still accepts revoked keys.

Do not expose the suspected compromised production secret in probing tools or logs. When active probing with an exposed production key is not possible, rely on freshness/ack telemetry from verification points and equivalent tests in controlled environments, while enforcing blocking policies at the verifier.

### Step 6 — Monitor recovery and investigate post-revocation

Monitor requests using the old version after revocation, spikes in HMAC errors, unknown key ID errors, replay failures, and the percentage of clients switched to K8. Remaining K7 requests may indicate un-updated clients, stale background tasks, or continued attacker attempts.

After service recovers, review requests accepted during the suspected exposure window, investigate business impact, and remediate the exposure source. If the attacker might still have access to the client environment or provisioning channel, changing the secret alone is not enough; close the entry point before declaring the incident over.

### Overall flow

~~~mermaid
flowchart TD
    A["Suspected shared secret exposure detected"] --> B["Identify client, version, scope, and leak source"]
    B --> C["Lock/REVOKE affected credential"]
    C --> D["Sync block to gateways, verifiers, and caches"]
    C --> E["Create new K via trusted provisioning"]
    E --> F["Verify recipient, distribute, and test signing"]
    F --> G["Activate new K and switch client"]
    D --> H["Measure and confirm old K rejected across nodes"]
    G --> I["Monitor client and recovery"]
    H --> J["Investigate impact and close incident"]
    I --> J
~~~

The “block old key” and “issue new key” branches can run in parallel under incident commander coordination, but **security must not depend on the client having finished migrating**.

## 5. Ensuring revocation takes effect in multi-instance systems

A dangerous failure mode in emergency rotation is the database recording REVOKED while an authentication server still uses a cache containing ACTIVE.

Suppose:

- 10:00:00: Gateway B caches K7=ACTIVE with a 60-second TTL.
- 10:00:10: Admin commits K7=REVOKED in the registry.
- 10:00:20: A request signed with K7 passes through B.

If B only reads from cache until 10:01:00, it **may still accept** the request at 10:00:20. Thus “instant revocation” cannot be claimed merely from updating a database or emitting an asynchronous notification.

Ways to reduce lag and increase certainty:

| Mechanism | Benefit | Limitations to understand |
| --- | --- | --- |
| Short cache TTL | Bounds data staleness under normal conditions | Still has a stale window; TTL does not guarantee immediacy |
| Push invalidation to all gateways | Reduces latency when nodes receive the message | Disconnected or restarting nodes may miss messages |
| Outbox + revisioned events | Supports event replay, prevents old state overwriting new | Still requires lag monitoring and consumer ack tracking |
| Frequently updated revocation denylist | Quickly blocks a specific key ID/version | Denylist also has freshness and availability to manage |
| Read authoritative state before accepting | Increases certainty at the decision point | Depends on read latency, availability, and consistency |
| Emergency block at gateway/verifier | Rapid isolation by principal or key | Must sync to all entry points without missing alternate paths |

**Safety decision point:** if the system requires that *no request starting after the revocation commit may be accepted*, then each verifier must have a mechanism proving the state it uses **is no older than that commit**, or reject when unable to prove it. Simply pushing async events and setting a TTL will not satisfy such a strong guarantee. This requirement must also define when a request “starts”, how to handle requests already past checks before commit, and entry paths bypassing the standard gateway.

A **per-credential or per-principal epoch/revision** can prevent stale state regression: caches update only if the new revision exceeds the cached revision. A late event with a lower revision must be ignored. However, preventing revision rollback **does not by itself prove the cache is up to date** if a node never received the latest event.

When the registry, vault, or revocation state store is unavailable, never treat inability to read state as ACTIVE. Authentication should **fail closed** for the protected scope, emit metrics/alerts, and route the incident to responders.

## 6. Atomic, audited state update pattern

The PostgreSQL example below illustrates revoking an ACTIVE or SUSPENDED key version with a revision check to prevent concurrent overwrites. Assume `hmac_credentials` and `security_outbox` tables exist per project design.

~~~sql
BEGIN;

UPDATE hmac_credentials
SET lifecycle_state = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    state_changed_at = CURRENT_TIMESTAMP,
    row_version = row_version + 1
WHERE client_id = :client_id
  AND key_version = :compromised_version
  AND lifecycle_state IN ('ACTIVE', 'SUSPENDED')
  AND row_version = :expected_row_version
RETURNING client_id, key_version, lifecycle_state, row_version;

-- The application must verify UPDATE returned exactly 1 row.
-- If 0 rows returned: ROLLBACK, re-read state, and handle conflict/idempotency.
-- Only when UPDATE succeeds: write outbox in the SAME transaction.
INSERT INTO security_outbox (
    event_id,
    event_type,
    aggregate_key,
    event_payload,
    created_at
) VALUES (
    :event_id,
    'HMAC_KEY_REVOKED',
    :aggregate_key,
    :event_payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

This is a **conceptual pattern**, not a standalone runnable script: named parameters, the outbox table, and updated-row checks must be implemented by the application layer. `event_payload` should contain only client/key version, new state, revision, timestamp, correlation ID, and reason; **never secrets or HMAC signatures**. If UPDATE affects 0 rows because the key is already REVOKED, inspect the current state and record an appropriate idempotent outcome without reverting the key to ACTIVE.

If multiple versions of the same principal need bulk revocation, identify the target set and update inside a transaction with concurrency control. If the entire principal must be disabled immediately, a principal-level lock flag enforced by all verifiers at the authentication point can be used. Issuing K8 is a separate process and must never silently erase K7's REVOKED state.

**Minimum audit record:** requesting user/process, reason and incident ID, environment, key ID/version, before/after state, revision, commit timestamp, verifier event arrival timestamp, and who verified blocking. Audit read/storage permissions must be controlled to avoid accidentally recording sensitive data.

## 7. Request verification after emergency rotation

For example, client `partner-a` has K7 revoked and new K8 ACTIVE. The server receives:

~~~http
POST /v1/payments?mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Version: 7
X-Timestamp: 2026-11-28T03:10:00Z
X-Nonce: bcf0e0b7-4b4e-49a5-9ed9-aa75a4667e90
X-Signature: <illustrative-signature>

{"amount":100000}
~~~

Even if this is a valid signature under secret K7, the server must reject it because K7=REVOKED. HMAC does not imply perpetual permission to use; credential state is checked independently of signature computation.

An illustrative decision flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Verifier
    participant R as Credential registry
    participant N as Nonce store
    C->>G: Request + clientId + keyVersion + signature
    G->>R: Look up exact keyId/version and current state
    R-->>G: K7=REVOKED or K8=ACTIVE
    alt Key REVOKED or state unprovable
        G-->>C: Authentication failed
    else Key ACTIVE and valid
        G->>G: Build canonical request, verify HMAC with exact key
        G->>G: Check timestamp
        G->>N: Atomically register nonce if unused
        N-->>G: Fresh or duplicate
        G->>G: Establish principal and check authorization
        G-->>C: Request result
    end
~~~

Key points:

- **No fallback:** a request declaring K7 must never be retried against K8 if it fails; a request declaring K8 must never try secret K7.
- **Bind key identity in the signing contract:** key ID/version, client ID, timestamp, nonce, and canonical request components must be defined precisely and signed identically on both sides. Reject multiple ambiguous header values.
- **Timestamp/nonce do not replace rotation:** an attacker holding K7 can generate fresh signatures and nonces, so only real revocation stops them. Nonces must still be recorded atomically in a shared store across instances after signature verification; TTL must cover the timestamp acceptance window.
- **Do not use client timestamp to evaluate `expires_at`:** use server time for credential validity, and use the request timestamp for replay evaluation.
- **Distinguish 401/403:** authentication failure due to a revoked key typically returns 401 per the API contract; 403 is for an authenticated principal denied authorization. Do not reveal “key exists but is revoked” to untrusted callers.
- **Gateway/proxy:** ensure both sides sign and verify the exact same method, URI, query, headers, and body/digest per the contract; proxy rewrites cause `SIGNATURE_MISMATCH` but are not direct proof of secret compromise.

### Java example: availability decision for a key version

This Java 17 snippet evaluates **only** state and validity window, without computing a signature. It shows why “matching version” must be separated from “permitted version”.

~~~java
import java.time.Instant;

public final class EmergencyCredentialPolicy {
    enum State { PENDING, ACTIVE, SUSPENDED, REVOKED, RETIRED }
    enum Decision {
        ACCEPT_FOR_HMAC_CHECK,
        UNKNOWN_KEY,
        NOT_ACTIVE,
        REVOKED,
        NOT_YET_VALID,
        EXPIRED
    }

    record Credential(
        String clientId,
        int keyVersion,
        State state,
        Instant validFrom,
        Instant expiresAt,
        Instant revokedAt,
        long rowVersion
    ) {}

    static Decision evaluate(
        Credential credential,
        String requestedClient,
        int requestedVersion,
        Instant serverNow
    ) {
        if (credential == null
                || !credential.clientId().equals(requestedClient)
                || credential.keyVersion() != requestedVersion) {
            return Decision.UNKNOWN_KEY;
        }
        if (credential.state() == State.REVOKED
                || credential.revokedAt() != null) {
            return Decision.REVOKED;
        }
        if (credential.state() != State.ACTIVE) {
            return Decision.NOT_ACTIVE;
        }
        if (serverNow.isBefore(credential.validFrom())) {
            return Decision.NOT_YET_VALID;
        }
        if (!serverNow.isBefore(credential.expiresAt())) {
            return Decision.EXPIRED;
        }
        return Decision.ACCEPT_FOR_HMAC_CHECK;
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T03:12:00Z");
        Credential oldKey = new Credential(
            "partner-a", 7, State.REVOKED,
            Instant.parse("2026-10-01T00:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z"),
            Instant.parse("2026-11-28T03:11:00Z"),
            5
        );

        System.out.println(evaluate(oldKey, "partner-a", 7, now));
        // REVOKED, even though not expired and secret could compute valid HMAC.
    }
}
~~~

A real application must look up the exact credential, check freshness/cache, retrieve the secret from a protected store, compute and compare the HMAC in a timing-safe manner, check timestamp/nonce, and then enforce authorization. `evaluate` does not prove a request is safe if the credential snapshot is stale or remaining verification steps are omitted. Inject a `Clock` for deterministic boundary testing.

## 8. Distributing the new key and recovering clients during an incident

In normal operations, the client team can roll out K8 on schedule. In an emergency, we must also handle the risk that the secret distribution system or client environment was accessed unauthorizedly.

**Provisioning K8 safely:**

1. Identify where the secret is generated and which accounts have read permissions; verify that source is outside the suspected compromise scope. If not, isolate and replace the provisioning mechanism first.
2. Generate the secret with a CSPRNG of length/entropy satisfying cryptographic policy; store it in a secret manager, restricting read permissions by workload and environment.
3. Bind K8 to a new version/key ID, the right principal, and the approved canonical request contract/algorithm. Never let the client arbitrarily specify a weaker algorithm.
4. Authenticate the partner receiving the secret over a protected channel and independent verification process; never accept the exposed K7 credential as sole proof to receive K8.
5. Test signing a probe request with K8 and the exact canonical request through the real proxy/gateway. Enable production traffic only once verifiers can look up K8.
6. Confirm post-cutover: K8 succeeds, K7 continues to be rejected, and no exposed version remains in runtime configurations.

**Clients that have not migrated yet:** return consistent authentication errors, provide a dedicated recovery channel, and track expected completion times. Never re-enable K7 “to keep the client running temporarily”. If business continuity requires maintaining critical services, consider pre-designed fallback options (such as an unaffected independent credential or an approved alternate authentication channel) rather than reusing an untrusted secret.

**Offline or infrequently running batch clients:** do not infer “all clients have recovered” simply from the absence of K7 requests. Reconcile against client run schedules or an owner confirmation list; the old key must remain blocked regardless of whether the client has updated.

## 9. Testing tricky edge cases specifically

### 9.1. Requests in flight at revocation time

Suppose a K7 request passes HMAC/nonce checks at 10:00:09; K7 is REVOKED at 10:00:10; business logic writes data at 10:00:11. If policy checks only at authentication time, a request already past checks before commit may finish. If revocation must also abort in-flight operations, add a **state recheck before sensitive actions** or an appropriate cancellation mechanism. Operational documentation must define the effective revocation commitment boundary rather than assuming all running requests stop automatically.

### 9.2. Registry/vault disconnection

If a region loses connectivity to the state source, it might still hold K7=ACTIVE in cache. Do not continue accepting indefinitely from stale cache. Design a TTL/freshness policy or online confirmation point for sensitive states; when current state cannot be proven, reject and alert. Recovery timelines for supporting systems and traffic-shedding policies must be ready in the runbook.

### 9.3. Out-of-order revocation events

The key registry emits event revision 6 (REVOKED), and a consumer later receives delayed event revision 5 (ACTIVE). The consumer must not apply revision 5 over revision 6. However, monotonic revisions solve **state regression**; you still need detection for nodes that never received revision 6 at all.

### 9.4. Multiple clients or environments sharing a secret

If by poor design the same secret was used by A and B, revoking only A's K7 is insufficient: B still ACTIVE could accept that secret. Prioritize auditing the `secret_ref` map and access permissions to remediate all usages, then separate secrets per principal/environment. Never allow a key ID of client A to be mistakenly looked up under principal B.

### 9.5. Replay store failure during rotation

Once K8 is ACTIVE, attackers can still attempt to replay captured valid requests if timestamp/nonce checks are skipped. The replay store requires atomic operations and an appropriate identifier scope (e.g., client ID + key version + nonce), shared across verifiers. If the replay store is unavailable, never bypass checks just to “keep service up” unless a pre-evaluated, approved fallback design exists.

### 9.6. Canonical request mismatch through proxy

K8 is provisioned properly, but the client signs the pre-rewrite URI while the verifier reads the post-rewrite URI; the signature mismatches. Investigate using non-sensitive fields like signing contract version, route ID, payload length, test digests in controlled environments, and correlation IDs. Never print secrets, canonical requests containing sensitive data, full bodies, or signature headers into debug logs. A canonicalization issue is not a reason to reopen a REVOKED K7.

## 10. Monitoring and incident closure criteria

Because emergency rotation demands speed and verifiability, dashboards should distinguish registry state, verifier enforcement state, and client progress.

| Signal | Meaning | Action on anomaly |
| --- | --- | --- |
| Time from detection to REVOKED commit | Speed of initial response | Review authorization procedures and admin tooling |
| Time from commit until each verifier blocks K7 | Actual revocation propagation effectiveness | Investigate stale nodes/regions, isolate or fail closed |
| Requests using REVOKED key post-commit | Un-updated clients or suspicious activity | Group by source, investigate, and assist migration |
| Valid requests signed with K8 | Recovery progress per client | Check clients with no recent requests |
| `SIGNATURE_MISMATCH` error rate by version | Key/version misconfiguration or canonical request error | Inspect signing contract and proxy rewrites |
| Registry/secret manager/replay store errors | Risk of being unable to verify safely | Trigger alerts, fail closed, restore dependencies |
| Un-acked invalidation events / consumer lag | Stale cache risk | Block entry paths lacking sufficient freshness if needed |

Aggregate metrics should use bounded-cardinality labels: environment, region, service, reason code. Client ID/key version may have high cardinality and sensitivity: use access-controlled security logs for detailed investigations. Audit REVOKED events, K8 ACTIVE transitions, processed events, node check results, and incident IDs; **never log secrets, signatures, or sensitive bodies**.

Do not mark an incident “closed” merely when K8 is ACTIVE. A sound set of closure criteria:

- The affected credential is REVOKED or effectively blocked at **every relevant verification path**, with evidence of data freshness.
- No silent fallback path remains accepting the old secret; cache/registry states are consistent per system commitments.
- Legitimate clients have been re-provisioned securely with clear plans for offline/batch clients; recovery is verified via K8-signed requests.
- Unauthorized usage during the exposure window has been investigated, business impact addressed, and audit records stored.
- The root cause of secret exposure or weak provisioning has been fixed so the new secret does not inherit the old risk.

## 11. Test matrix for emergency rotation

| Scenario | Mandatory outcome |
| --- | --- |
| K7 just REVOKED, request has valid K7 HMAC | Reject authentication immediately at verifiers that received the new state |
| K7 not yet past `expires_at` but already REVOKED | Reject due to state, not expiration |
| K8 PENDING, client signs validly with K8 | Reject until activated |
| K8 ACTIVE, valid key ID/version, valid HMAC, fresh timestamp/nonce | Passes authentication; still requires authorization check |
| Client declares K8 but signs with K7 | Reject; do not try other versions |
| Client declares K7 but signs with K8 | Reject; do not auto-switch to K8 |
| K8 valid HMAC but nonce already used | Reject replay across all gateways |
| Duplicate or ambiguous key version header | Reject; do not guess version |
| Proxy alters URI/header/body relative to signing contract | Detect HMAC mismatch; do not accept silent canonicalization |
| Two concurrent revocation operations | Only one updates by revision; the other handles conflict/idempotency |
| Low-revision ACTIVE event arrives after REVOKED | Do not allow cache to reinstate K7 |
| A region misses the revocation event | Region must not continue accepting K7 when unable to prove freshness |
| Registry or vault disconnected | Fail closed per security policy and alert |
| K8 recipient authenticates solely with exposed K7 credential | Insufficient basis to issue secret; use independent trusted channel |
| Request authenticated before revocation commit | Outcome follows defined in-flight policy; recheck before sensitive actions if required |
| K7 REVOKED but operator requests rollback | Never reactivate K7; issue K9 if K8 has issues and no other trusted key exists |

### Cross-region test scenario

A system has three gateways A, B, and C in three regions caching key state for 60 seconds. At 10:05:00, possible K7 exposure is detected. At 10:05:15, the registry commits REVOKED. At 10:05:20, gateway B loses connection to the event bus and retains snapshot K7=ACTIVE.

Answer for yourself:

1. If gateway B relies solely on cache TTL, could a K7-signed request at 10:05:30 be accepted? Why?
2. To guarantee new requests after commit are rejected, what additional checks or disconnect policy does B need?
3. If K8 is already ACTIVE but a partner cannot update yet, is keeping K7 temporarily ACTIVE allowed?
4. What minimum operational records must be saved to prove revocation took effect at A, B, and C?
5. Is a valid HMAC with K8 sufficient to call a sensitive API?

**Guided answers:** (1) It could be accepted if B trusts the stale cache. (2) B must verify freshness against an authoritative source/revocation checkpoint or fail closed when unable to prove it. (3) Never keep an exposed K7 active for compatibility; use an independent recovery channel and accept controlled disruption. (4) Record commit time, revision, verifier events/acks, per-region check results, correlation IDs, and any remaining K7 requests. (5) Not sufficient: timestamp/nonce, credential state, and business authorization decisions are still required.

Emergency rotation is truly complete only when **the untrusted secret is no longer accepted by any verification point per the system's security commitments**, the new secret has been issued over a trusted channel, legitimate clients have a recovery path, and all revocation decisions are verified with operational data. Changing a key ID or updating client configuration is only one part of that process.
