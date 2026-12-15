# Client compromise — Responding to a compromised client in HMAC authentication

## 1. Context: why is client compromise a critical incident?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client uses a **shared secret** to generate an HMAC signature for an HTTP request. The server verifies the signature over the **canonical request** per the contract: HTTP method, URI/path/query, selected headers, timestamp, nonce, and/or body digest. When the signature is valid, the server knows the sender **has the ability to use the corresponding credential's secret** and that the signed components were not altered.

This guarantee has a crucial limitation: **HMAC does not prove that the client machine is still safe**. If an attacker controls the client machine, steals the shared secret, or hijacks the signing process, they can generate **new requests with valid signatures**. Timestamps and nonces can prevent replaying an old request verbatim, but they cannot prevent someone possessing the secret from creating a fresh timestamp, fresh nonce, and fresh HMAC.

For example: partner system `merchant-a` calls a transfer API. An attacker gains access to the merchant's container, reads the secret from environment variables, and sends:

~~~http
POST /v1/transfers HTTP/1.1
X-HMAC-Key-Id: merchant-a-k1
X-HMAC-Timestamp: 1795834800
X-HMAC-Nonce: 719d85c5-8b8f-42bc-b4e3-cc7f6ca87162
X-HMAC-Signature: <valid-HMAC-for-request>

{"toAccount":"attacker-account","amount":900000}
~~~

If the payload, timestamp, nonce, and canonical request all follow the signing contract, the HMAC signature can still be valid. **This is not a flaw in the HMAC algorithm; this is a compromise of credential trust and the client environment.**

**Client compromise** in the **Incident response** chapter is the process of detecting, containing impact, investigating, recovering, and preventing recurrence when there is basis to believe the client, runtime environment, secret key, or key-usage rights have been compromised.

After this lesson, learners will be able to:

- Distinguish **exposed secret**, **compromised host/client**, **replayed request**, and **canonicalization/proxy errors**.
- Scope blast radius by `clientId`, `keyId`, tenant, principal, API permissions, and time window.
- Execute **credential revocation/suspension**, block API calls across multiple instances, and verify enforcement.
- Build a safe **key rotation** plan, avoiding issuing a new secret into a client environment that is still controlled by an attacker.
- Preserve evidence, review accepted HMAC requests, and audit resulting business actions.
- Write fail-closed tests, test gateways, and verify the distinction between **authentication** and **authorization**.

> **Core principle:** When a secret or signing capability is compromised, no HMAC check can by itself distinguish a legitimate request sent by the owner from a request signed by an attacker using the same secret. Isolation/revocation decisions must be made based on **credential and client identity**, followed by investigating logs and business behavior.

## 2. Incident definition and impact scope

Not every "signature invalid" alert is evidence of client compromise. Initial classification helps pick proportional measures, but **do not wait for absolute proof before isolating when current risk is high**.

| Phenomenon | Related possibilities | What to verify |
|---|---|---|
| Many **valid** HMAC requests from unusual locations, sensitive endpoints | Secret leaked or client process controlled | `keyId`, client, timing, actions, and client machine evidence |
| Secret appears in repo, logs, CI artifacts, or third-party systems | Secret exposure | Who had access, whether secret is still active, exposure time |
| Client host/container compromised | Attacker may read secret **or use the signer** without knowing raw secret | Host permission scope, dwell time, credential sources |
| Valid request resent with **same nonce** | Replay/client retry bug | Nonce store, TTL, timestamp, idempotency policy |
| Signature errors spike after gateway deploy | Canonicalization changed | Signed method, path, query, headers/body before/after proxy |
| Many requests with overly old/future timestamps | Clock skew or replay attempt | NTP, server time, epoch parsing |
| One client accesses another tenant's resources despite valid HMAC | Authorization issue or credential misuse | Principal, resource permissions, action history |

### 2.1. Distinguishing loss-of-trust scenarios

1. **Secret exposure:** The secret string may have been copied, e.g., pushed to source control. You cannot prove "no one used it" simply by seeing no suspicious logs. Assume the secret **may be abused**, and decide revocation based on sensitivity.
2. **Client runtime compromise:** The machine/application may currently be under attacker control. Rotating the secret directly on that host may cause the new secret to be stolen as well. Restore a trusted environment before re-issuing credentials.
3. **Signer compromise:** An attacker can call the signing service, HSM/KMS operation, or sidecar signer. The secret may not have been exfiltrated, yet the attacker can still produce valid signatures. Revoke signer access and related credentials.
4. **Replay only:** The attacker only possesses an old signed request. Timestamps bound the window; atomically registered nonces can block reuse. If there is no evidence of secret exposure, handling scope may differ.
5. **Protocol mismatch:** Client, gateway, and server layers sign/canonicalize URI, query, headers, or body differently. Signature mismatch may be a compatibility bug and is insufficient to conclude compromise.

### 2.2. Questions that must be answered

- Who is the **principal** behind `keyId`? Is the secret shared across multiple clients, tenants, environments, or services?
- Which endpoints can the credential call? Does it have permissions to write, transfer funds, delete data, or mint secondary tokens?
- Is the credential active, mid-rotation, or revoked? Is an old key still within an overlap period?
- Through which channel was the secret issued and where is it stored? How does the server identify the client—via `keyId`, certificate, or metadata?
- Were any unusual requests **accepted**, and which business actions **executed successfully**? These two event sets differ: passing HMAC auth does not mean a transaction committed.
- How many gateways, deployment regions, cache replicas, and asynchronous processing queues must be updated during isolation?

## 3. Incident response action sequence: detect → contain → investigate → recover

The workflow can be operated using the following playbook. Timelines are **operational targets set by the organization**, not a universal SLA for all systems; for sensitive permissions, prioritize isolating as early as possible per incident on-call procedures.

~~~mermaid
flowchart TD
    A["Client compromise alert / report"] --> B["Confirm keyId, clientId, scope, severity"]
    B --> C["Containment: disable client / revoke credential"]
    C --> D["Verify block at all gateways and instances"]
    D --> E["Preserve evidence and query activity"]
    E --> F["Review transactions, permissions, and blast radius"]
    F --> G["Restore trusted client environment"]
    G --> H["Issue new credential via secure channel"]
    H --> I["Test HMAC, nonce, timestamp, authorization"]
    I --> J["Recover with close monitoring, postmortem, and improvements"]
~~~

### Phase A — detection and response activation

Signal sources may include partner reports, secret scanner alerts, suspicious logins to the secret store, unusual client egress, valid HMACs from unseen IP ranges, transaction spikes, or behavioral pattern shifts. Do not use IP alone to assert an attack: NAT, proxies, roaming, and cloud egress can produce false positives.

Upon intake, create an **incident ID**, record UTC detection time, on-call owner, initial confidence, suspected `clientId/keyId` values, API scope, and business risk level. Store only **secret references**, and never paste secret values into tickets, chat, or email.

### Phase B — immediately isolate suspected signing sources

Action order by risk:

1. **Block `clientId` or principal** on the API if multiple credentials of the same client may be affected. Blocking at the identity/auth policy layer covers both old and new active keys.
2. **Transition suspected credentials to `SUSPENDED` or `REVOKED`** in the authoritative store. `SUSPENDED` can temporarily pause per procedure; `REVOKED` is a revocation decision and cannot be automatically re-enabled.
3. **Propagate changes to all verifiers, gateways, regions/clusters, and caches**. If credential caches have TTLs, do not merely wait for TTL expiry; use push invalidation, versioning/fencing, or online status checks for critical endpoints. If fresh status cannot be verified, the response policy must **fail closed**.
4. **Block related signing channels**: signer invocation rights, client IAM tokens, secret manager access, and other API gateway credentials in the same environment if affected.
5. **Freeze or place into controlled review queues** high-risk operations still in flight. Check queues, retry schedulers, long-running jobs, and scheduled webhooks; revoking credentials alone may not stop commits for requests that already passed auth.
6. **Confirm isolation with negative probe requests** across every connection path, rather than relying solely on control-plane status displays.

If the client still has clean devices/instances with separate keys, independent credentials may remain active after **evaluating evidence**. Do not default to revoking an entire tenant if scope is proven narrow; however, when boundaries cannot be proven, isolate more broadly.

> **Beware of latency races:** The server may read credential state at the start of a request, then take several seconds to execute a transfer. If revocation occurs after the authentication step, the in-flight request may still commit. For critical operations, enforce permission/incident-hold rechecks at the **commit point** or use fencing/transaction gates; checking only at the auth filter does not guarantee stopping in-flight operations.

### Phase C — evidence preservation and damage assessment

Isolation and investigation must be coordinated so evidence is not destroyed. Record verifiable information:

| Evidence group | Examples | Notes |
|---|---|---|
| Credential management | `keyId`, clientId, algorithm, state, issuance/rotation/revocation times, operator | Do not export raw secrets |
| Gateway/API ingress | Request ID, timestamps, allowed network source, route, status, internal auth reason | Apply retention and access controls |
| HMAC verification | Signature/timestamp/nonce outcomes, policy version, keyId, canonicalization version | Do not log full signatures, bodies, or sensitive canonical bytes |
| Business actions | Transfer ID, order ID, principal, resource owner, commit result, idempotency key | Use transaction sources as proof of impact |
| Secret access | Secret issue/read audits, IAM roles, rotations, KMS/signer invocations | Protect access logs |
| Client runtime | Container image, deployment events, host audits, process metadata, outbound network | Collect via secure investigative channel |
| Queues/async | Message ID, retry count, enqueue/dequeue timestamps, worker identity | Assess operations that passed auth but executed later |
| Governance and remediation | Who disabled/revoked, when, propagation status, probe results | Keep changelog by incident ID |

**Note on nonces:** Nonce stores typically have TTLs just long enough to cover the replay window; they are not complete audit systems. A nonce no longer existing in Redis **does not prove a request was never received**. Use request logs, traces, and transaction ledgers with appropriate retention for historical investigation.

**Note on signatures:** A valid signature only confirms the signer knew the secret when creating the request. If the secret was copied, you cannot deduce the request was sent by the real client. Network addresses, user agents, and behavioral patterns are supporting signals, not replacements for proof of key possession.

### Phase D — root cause remediation

Common root causes:

- Secret stored in source control, build artifacts, logs, error reports, or overly permissive backups.
- Secret stored in plaintext on an insecure client environment; weak file permissions, compromised dependency, or compromised host.
- One secret shared across multiple services/environments, enlarging the blast radius.
- HMAC signer called from a process or IAM account with broader scope than needed.
- Keys rotated without revoking old credentials, or verifiers holding stale state caches.
- Valid signature check but broken **authorization**: principal allowed to access another tenant's resources.

Depending on the cause, remediation may include rebuilding the client from verified images/artifacts, patching vulnerabilities, removing unauthorized persistence, changing IAM and secret store policies, restricting egress, separating credentials per environment, auditing dependencies, enabling scanners, and scrubbing secret-containing log copies.

**Do not issue a new shared secret to a client machine that still shows signs of compromise.** If emergency issuance is necessary, use an isolated clean bootstrap environment, verified recipient identity, and controlled distribution channel; document residual risk and the exception approver.

### Phase E — recovery and heightened monitoring

Once the client environment is trustworthy again:

1. Generate a **new secret** using a CSPRNG or suitable key management system; use a **new `keyId`**. Do not just rename `keyId` and keep the old secret.
2. Attach clear policy to the credential: `clientId`, allowed HMAC algorithm, scope, status, issuance time, and retirement plan.
3. Distribute the secret over a secure channel to the verified client; never put secrets into tickets or logs.
4. Test HMAC requests with canonical method, URI, headers/body, timestamp, and nonce through the **real gateway**. Confirm valid requests succeed and requests signed with the old key are rejected.
5. Test an **expired timestamp** request, a **duplicate nonce** request, a **tampered body/query** request, and an **insufficient permission** request. Restoring credentials must not disable other controls.
6. Reopen required business flows incrementally and closely monitor request rates, sensitive behaviors, auth errors, and signs of abuse.

In a confirmed **secret exposure** incident, do not use an overlap window accepting both old and new keys as in normal rotation, unless under a risk-assessed, specifically controlled exception. Keeping the old key active during overlap allows an attacker to continue signing valid requests.

## 4. Designing credential lifecycle for incident response

A clear state diagram keeps implementation and operations consistent:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONED
    PROVISIONED --> ACTIVE: client onboard
    ACTIVE --> SUSPENDED: incident hold
    SUSPENDED --> ACTIVE: resume after verified false alarm
    ACTIVE --> REVOKED: confirmed compromise / retirement
    SUSPENDED --> REVOKED: confirmed compromise
    REVOKED --> [*]
~~~

In the **REVOKED** state, re-activating the same secret/keyId must not be permitted. After recovery, issue a new credential. The `SUSPENDED` state should be paired with a client-level block if which key was exposed has not yet been determined, since one client may have multiple active keys.

| Action | Meaning | What to verify |
|---|---|---|
| `suspendCredential(keyId)` | Temporarily pause authentication for one key | All verifiers reject this key |
| `blockClient(clientId)` | Block all credentials belonging to one client | Old/new keys and all algorithms are blocked |
| `revokeCredential(keyId)` | Irreversible revocation | Key is not accepted after propagation |
| `provisionNewCredential(clientId)` | Issue new secret for clean client | Secure delivery channel, least-privilege scope, algorithm policy |
| `unblockClient(clientId)` | Re-enable after verified recovery | Only new/permitted credentials operate |
| `invalidateAuthCache(version)` | Synchronize state across nodes | No node holds revoked credentials |
| `holdSensitiveOperations(clientId)` | Pause business side effects | No suspicious in-flight transactions remain processing |

**Danger at scale:** credential caches across multiple applications or regions may keep `ACTIVE` after the source record becomes `REVOKED`. For critical endpoints, solutions may use a distributed per-request denylist, acknowledged invalidation events, caches with verified policy versions, or a centralized authorization gate. Measure the **actual revocation latency** from the operational action until every data plane path rejects requests.

## 5. Java 17 pattern: blocking credentials before verification

The following snippet illustrates a *policy gate*, separate from HMAC computation. It shows how to check credential and client-wide status before the verifier runs. This is **not** a complete implementation of full HTTP HMAC authentication.

**`CredentialIncidentGate.java`**

~~~java
import java.util.Objects;
import java.util.Optional;

public final class CredentialIncidentGate {

    public enum CredentialStatus {
        ACTIVE, SUSPENDED, REVOKED
    }

    public record CredentialSnapshot(
            String keyId,
            String clientId,
            CredentialStatus status,
            long policyVersion) {

        public CredentialSnapshot {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(status);
        }
    }

    public interface PolicyStore {
        // Production implementation must provide reliable state
        // consistent with the system's propagation requirements.
        Optional<CredentialSnapshot> findByKeyId(String keyId);
        boolean isClientBlocked(String clientId);
    }

    public enum Decision {
        ALLOW_TO_VERIFY_HMAC,
        DENY_UNKNOWN_KEY,
        DENY_CREDENTIAL_INACTIVE,
        DENY_CLIENT_BLOCKED
    }

    private final PolicyStore policyStore;

    public CredentialIncidentGate(PolicyStore policyStore) {
        this.policyStore = Objects.requireNonNull(policyStore);
    }

    public Decision check(String keyId) {
        if (keyId == null || !keyId.matches("[A-Za-z0-9_-]{1,96}")) {
            return Decision.DENY_UNKNOWN_KEY;
        }

        Optional<CredentialSnapshot> snapshot =
                policyStore.findByKeyId(keyId);

        if (snapshot.isEmpty()) {
            return Decision.DENY_UNKNOWN_KEY;
        }

        CredentialSnapshot credential = snapshot.get();
        if (credential.status() != CredentialStatus.ACTIVE) {
            return Decision.DENY_CREDENTIAL_INACTIVE;
        }

        if (policyStore.isClientBlocked(credential.clientId())) {
            return Decision.DENY_CLIENT_BLOCKED;
        }

        return Decision.ALLOW_TO_VERIFY_HMAC;
    }
}
~~~

**How to integrate:** In the HTTP verifier, extract `keyId` from syntax/duplicate-validated headers; call `CredentialIncidentGate.check(keyId)`; only when the gate allows should you fetch the secret from the secret store and verify HMAC, timestamp, and nonce. After authentication, map the credential to a principal and proceed to authorization. If reading the policy store fails or times out, **deny/place on hold**—never default to treating the client as ACTIVE.

Note: the sample code does not throw an exception when `PolicyStore` fails. In a real application, the caller layer must map dependency failures to **fail closed**; do not turn errors into `ALLOW_TO_VERIFY_HMAC`. Do not expose whether a `keyId` exists publicly: `DENY_*` results are **internal** classifications, and API responses should follow a consistent error policy.

In distributed systems, the two calls `findByKeyId` and `isClientBlocked` may observe states at different versions. For high-risk permissions, use a consistent policy snapshot, epoch/version with recheck at commit time, or execute a single centralized gate query to reduce race conditions. The snippet above illustrates the **necessary enforcement gate**, not a complete solution to all race conditions.

### Testing the policy gate with JUnit 5

**`CredentialIncidentGateTest.java`**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.Test;

class CredentialIncidentGateTest {
    static class FakePolicyStore implements CredentialIncidentGate.PolicyStore {
        final Map<String, CredentialIncidentGate.CredentialSnapshot> keys =
                new HashMap<>();
        final Set<String> blockedClients = new HashSet<>();

        @Override
        public Optional<CredentialIncidentGate.CredentialSnapshot>
                findByKeyId(String keyId) {
            return Optional.ofNullable(keys.get(keyId));
        }

        @Override
        public boolean isClientBlocked(String clientId) {
            return blockedClients.contains(clientId);
        }

        void put(String keyId, String clientId,
                 CredentialIncidentGate.CredentialStatus status) {
            keys.put(keyId, new CredentialIncidentGate.CredentialSnapshot(
                    keyId, clientId, status, 1L));
        }
    }

    @Test
    void compromiseBlocksOnlyAffectedKeyWhenScopeIsNarrow() {
        FakePolicyStore store = new FakePolicyStore();
        store.put("clientA-old", "clientA",
                CredentialIncidentGate.CredentialStatus.REVOKED);
        store.put("clientA-new", "clientA",
                CredentialIncidentGate.CredentialStatus.ACTIVE);
        store.put("clientB-key", "clientB",
                CredentialIncidentGate.CredentialStatus.ACTIVE);

        var gate = new CredentialIncidentGate(store);

        assertEquals(
                CredentialIncidentGate.Decision.DENY_CREDENTIAL_INACTIVE,
                gate.check("clientA-old"));
        assertEquals(
                CredentialIncidentGate.Decision.ALLOW_TO_VERIFY_HMAC,
                gate.check("clientA-new"));
        assertEquals(
                CredentialIncidentGate.Decision.ALLOW_TO_VERIFY_HMAC,
                gate.check("clientB-key"));
    }

    @Test
    void blockingEntireClientStopsEveryCredentialImmediatelyInStore() {
        FakePolicyStore store = new FakePolicyStore();
        store.put("clientA-old", "clientA",
                CredentialIncidentGate.CredentialStatus.ACTIVE);
        store.put("clientA-new", "clientA",
                CredentialIncidentGate.CredentialStatus.ACTIVE);
        store.put("clientB-key", "clientB",
                CredentialIncidentGate.CredentialStatus.ACTIVE);

        var gate = new CredentialIncidentGate(store);
        store.blockedClients.add("clientA");

        assertEquals(CredentialIncidentGate.Decision.DENY_CLIENT_BLOCKED,
                gate.check("clientA-old"));
        assertEquals(CredentialIncidentGate.Decision.DENY_CLIENT_BLOCKED,
                gate.check("clientA-new"));
        assertEquals(CredentialIncidentGate.Decision.ALLOW_TO_VERIFY_HMAC,
                gate.check("clientB-key"));
    }

    @Test
    void unknownOrSuspendedCredentialsAreDenied() {
        FakePolicyStore store = new FakePolicyStore();
        store.put("clientA-key", "clientA",
                CredentialIncidentGate.CredentialStatus.SUSPENDED);

        var gate = new CredentialIncidentGate(store);

        assertEquals(CredentialIncidentGate.Decision.DENY_CREDENTIAL_INACTIVE,
                gate.check("clientA-key"));
        assertEquals(CredentialIncidentGate.Decision.DENY_UNKNOWN_KEY,
                gate.check("unknown"));
        assertEquals(CredentialIncidentGate.Decision.DENY_UNKNOWN_KEY,
                gate.check(null));
    }
}
~~~

These tests prove logic **against a local fake store**. They do **not** prove multi-region caches are invalidated or in-flight requests have stopped. Add integration tests verifying propagation, concurrency, and commit-point checks.

## 6. Verifying isolation effectiveness on the live API

During an incident, seeing `status = REVOKED` in the database is not enough. You must confirm both the **control plane** (policy update) and the **data plane** (every API path) agree.

| Test | How to construct request | Expected outcome |
|---|---|---|
| IR-01 | Request validly signed with revoked `keyId`, fresh timestamp, fresh nonce | Authentication rejected |
| IR-02 | Request validly signed with another key of the **same blocked client** | Authentication rejected |
| IR-03 | Valid request from an unaffected client | Operates per normal policy |
| IR-04 | Request verified HMAC right before revocation, about to execute side effect | Stopped at operation/commit gate if policy requires |
| IR-05 | Requests routed through different gateways/nodes/regions after revocation | All reject affected credentials |
| IR-06 | Old key in rotation overlap period, just revoked due to compromise | No longer accepted |
| IR-07 | New key on recovered client, valid timestamp/nonce | Authentication succeeds, followed by authorization check |
| IR-08 | New key with reused nonce or expired timestamp | Rejected due to replay/freshness |
| IR-09 | New key with method, URI/query, or body modified after signing | Rejected due to HMAC mismatch |
| IR-10 | New key valid HMAC but principal not allowed to access other tenant's resource | Rejected at authorization |

**Caution when testing in production:** use non-mutating check endpoints or authorized test fixtures to avoid creating real transactions. For IR-04, use a staging environment with barriers/fault injection to reproduce the race between revocation and commit. Record incident ID, request ID, and probe result without storing secrets or full signatures.

### 6.1. Interaction with timestamp, nonce, and canonicalization

The case "key revoked yet request still accepted" must be tested with a **validly signed request** on the old key with a fresh timestamp and nonce. If you simply replay an old request, the server might reject it for duplicate nonce or expired timestamp; that test **does not prove** key revocation took effect.

Similarly, if URL, headers, or body are altered after signing, an HMAC error can mask a revocation bug. Each test should isolate variables so you know whether rejection came from the **policy gate**, **signature**, **freshness**, or **authorization**.

When traversing a proxy, test the raw request-target, query/path normalization rules, and header casing. A gateway may rewrite URIs or reorder queries, causing signature failures unrelated to client compromise. Diagnose via internal reason codes; do not assume every `401` means "key revoked".

### 6.2. Interaction with key rotation

A customer may simultaneously have `key-old` and `key-new` under a rotation plan. When the old secret is suspected compromised:

- Revoke `key-old` and verify it is no longer accepted at any verifier.
- Assess the environment where the new key was provisioned: if the client runtime is still compromised, `key-new` may also be exposed.
- Do not automatically fall back to another key on signature mismatch. Each `keyId` must map to a server-managed credential/secret/algorithm.
- If changing the HMAC algorithm, policy allowlists and per-key algorithm bindings must be checked alongside revocation state.
- If multiple services share a secret, compile the dependency list and revoke/rotate at **every usage point**.

## 7. Designing monitoring and incident evaluation criteria

### 7.1. Useful metrics

| Metric or event | Meaning |
|---|---|
| `hmac_auth_attempts_total{result,reason}` | Pass/reject trends, internal failure breakdown |
| `hmac_revoked_key_attempts_total` | Whether requests using old credentials still arrive after revocation |
| `client_blocked_attempts_total` | Traffic paths continuing to use a blocked client |
| `credential_revocation_propagation_seconds` | Latency between revocation and enforcement across all data paths |
| `hmac_nonce_replay_total` | Duplicate-nonce requests, possibly replay or buggy retries |
| `hmac_timestamp_out_of_window_total` | Clock skew or replay attempts |
| `sensitive_actions_total{client,action,result}` | Critical business actions for review |
| `credential_secret_access_events` | Unusual secret access or administration activity |

**Do not put raw secrets, full signatures, nonces, or high-cardinality `keyId` values into metric labels.** Use bounded aggregate labels and place investigative details in an access-restricted security audit system. Sensitive transaction systems should ensure logs/audits have time synchronization and sufficient retention.

### 7.2. Signals of successful containment

An incident can be considered **contained at the authentication layer** when:

1. Every gateway/instance confirms it is running the new policy.
2. Probes using the revoked credential (valid signature, fresh timestamp/nonce) are all rejected.
3. No sensitive business flows continue committing under the blocked principal, per the system's consistency criteria.
4. Related jobs/queues/retries are under control.
5. Audit activity is sufficient to evaluate events before and after containment time.

This **does not mean** the incident is over. You still need to determine impact on data, transactions, partners, and root cause; and follow applicable legal/operational processes if notification is required.

### 7.3. Shift handoff example

Example non-secret incident summary:

~~~text
Incident: IR-HMAC-2026-017
Affected client: merchant-a
Affected credentials: merchant-a-k1 (REVOKED)
Client-level block: ENABLED
Detected at (UTC): 2026-11-28T03:00:00Z
Containment action (UTC): 2026-11-28T03:06:00Z
Propagation verified: 3 regions, 12 auth instances
Signed requests under review: 48 accepted requests in scoped interval
Business transactions under review: 5 completed, 2 pending review
Open items: client endpoint rebuild; ledger reconciliation; new key issuance
Evidence references: secure audit case IDs only
~~~

These figures are **purely illustrative**. In practice, pull figures from monitoring, audits, and transaction ledgers, record sources, and distinguish unverified assessments.

## 8. Practice exercise: client compromise drill

**Scenario:** An API uses HMAC-SHA256. `client-a` has keys `a-old` and `a-new` active during rotation; `client-b` uses `b-key`. An alert discovers `a-old`'s secret inside a public CI artifact. `client-a` has payment-creation permissions; `client-b` can only read orders.

### Task 1 — determine scope

Map `keyId` to `clientId`, principal, tenant, endpoints, algorithm, environment, and secret storage locations. Answer whether `a-new` is affected based on evidence of where it is stored/deployed rather than guessing.

### Task 2 — isolate

Block `client-a` if leak scope is not yet bounded, revoke `a-old`, and verify across gateways/services. Verify `client-b` can still send requests within its permissions. Do not issue another secret to `client-a`'s container before cleaning it.

### Task 3 — test with real HMAC

Write integration tests sending these requests:

1. `a-old` + valid HMAC + current timestamp + unique nonce → **401/deny authentication**.
2. `a-new` + valid HMAC while `client-a` is blocked → **deny authentication**.
3. `b-key` + valid HMAC + unique nonce + allowed read endpoint → **pass authentication; authorized action**.
4. `b-key` + valid HMAC calling unauthorized payment API → **pass authentication; deny authorization**.
5. `a-old` + old request/duplicate nonce → rejected, but **do not use this result** to prove revocation works.

After rebuilding the client, issue `a-recovered` via a secure channel, confirm the positive path for the new key and negative path for the old key. Measure propagation latency from revocation until all nodes reject.

### Task 4 — impact review

Build queries (against authorized audit sets) to retrieve requests authenticated under `a-old` from the **earliest possible exposure time** until containment succeeded. Join request IDs with transaction IDs and ledgers, classifying: rejected, accepted without commit, committed, pending, or needing further verification. Conclude impact only from reliable business data sources.

### Task 5 — postmortem

Document root cause, scope, detection/containment times, propagation latency, missing controls, plan to scrub secrets from CI artifacts, new rotation workflow, and owners for each action item. Repeat the drill with **signer hijacked without raw secret exfiltration** to ensure the playbook does not depend on "secret exposed" evidence.

## 9. Incident closure runbook checklist

- [ ] Incident ID, UTC timeline, owner, and evidence confidence description exist.
- [ ] Scope of `clientId`, `keyId`, tenant, API permissions, environment, and rotating keys is determined.
- [ ] Suspected credentials suspended/revoked; client-level block applied if needed.
- [ ] Verified that **every instance/gateway/region** rejects requests with valid HMAC but revoked key.
- [ ] In-flight transactions, async jobs, retries, and idempotency workflows are controlled.
- [ ] Necessary audit/log/transaction evidence preserved without copying raw secrets.
- [ ] Accepted requests, committed actions, and resource/tenant impact evaluated.
- [ ] Root cause remediated and trustworthy client environment restored.
- [ ] New key issued via secure channel with least-privilege scope; old key cannot be reactivated.
- [ ] Canonical request, signature, timestamp, nonce, key rotation, and gateway tested.
- [ ] Authorization tested independently after authentication.
- [ ] Post-recovery monitoring, postmortem, and action items with owners/deadlines in place.

**Remember:** In the HMAC model, the security of the **shared secret and the environment using it** is as critical as the signing algorithm. When a client is compromised, a valid signature is no longer enough to trust an action. Response capability is demonstrated through **effective revocation, full-path verification, real-impact investigation, and re-issuing credentials only to a recovered environment**.
