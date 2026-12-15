# HMAC Runbook — Operating HTTP Request Authentication with HMAC

## 1. Purpose and Scope

The **HMAC runbook** belongs to the **Operations** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. This document is intended for API operators, client system owners, and security teams when onboarding, deploying, monitoring, rotating keys, troubleshooting errors, or responding to incidents for the **HMAC request authentication** mechanism.

The client generates a signature using a shared secret over a **canonical request** according to the agreed contract: HTTP method, URI/path/query, selected headers, timestamp, nonce, and body digest. The server uses `keyId` to look up the credential, recompute the HMAC, and compare the signature. Successful authentication only proves that the request was signed by a party able to use the corresponding secret and that the signed data has not been altered.

A request should only proceed to business processing if all required layers pass:

1. The HTTP request is parsed unambiguously, and canonicalization matches the protocol version.
2. The credential is active, the algorithm is in the allowlist, and it matches the key metadata.
3. The timestamp is valid, the HMAC signature is valid, and the nonce is registered once.
4. The authenticated principal is **authorized** for the resource and tenant.
5. Business rules, idempotency, rate limits, and transaction controls remain in effect.

**Do not treat HMAC as an authorization mechanism; do not treat timestamp/nonce as protection for a compromised secret.** If an attacker compromises the client, signer, or shared secret, they can craft new requests with a fresh timestamp, fresh nonce, and a completely valid signature. Therefore, the runbook must cover key lifecycle monitoring and credential revocation.

> **Illustrative scope:** The headers, configurations, thresholds, and test vectors below belong to a hypothetical `hmac-v1` contract. In actual deployments, use the approved contract. Operations involving keys and permissions must not be executed based solely on sample commands.

### 1.1. Roles

| Role | Responsibility |
|---|---|
| On-call/SRE | Receive alerts, triage errors, verify rollouts, monitor dependencies, and restore service |
| API security/platform | Manage the verifier, canonicalization, algorithm allowlist, credential store, and nonce store |
| Client/partner | Protect secrets, synchronize clocks, implement the signer, and participate in key rotation |
| Incident response | Contain, isolate keys/clients, preserve evidence, and coordinate post-incident reviews |
| Business owner | Determine API permissions, scopes, quotas, and reconcile side effects |

Any policy or key change requires a **change/incident ID**, owner, UTC timestamp, test evidence, and a rollback plan. Do not paste shared secrets, full HMAC signatures, or sensitive bodies into logs, chat, tickets, or screenshots.

## 2. Authentication Flow to Understand

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier
    participant K as Credential store
    participant N as Shared nonce store
    participant A as Authorization
    participant B as Business API

    C->>C: Canonical request + HMAC
    C->>G: HTTP request
    G->>V: Forward per contract
    V->>K: Lookup keyId, client, status, algorithm
    K-->>V: Credential policy
    V->>V: Timestamp + MAC check
    V->>N: Atomic nonce claim with TTL
    N-->>V: New or replay
    alt Authentication fail
        V-->>C: Reject
    else Authentication pass
        V->>A: Authenticated principal
        A->>B: Only if authorized
        B-->>C: Business result
    end
~~~

**Sensitive point:** Gateways, HTTP adapters, and controllers must not interpret the URI/query/header/body differently from the signed data. If the gateway performs rewrites, the contract must specify where verification occurs and how canonicalization works. Run smoke tests through the actual route, not just by calling the verifier directly.

### 2.1. Sample `hmac-v1` Contract

| Component | Illustrative Rule |
|---|---|
| Version | `hmac-v1`, and must be included in the signed string |
| Algorithm | `HMAC-SHA256`, full 32-byte tag, represented as 64 lowercase hex characters |
| Secret | At least 32 random bytes from a CSPRNG or managed signer |
| Key identifier | `X-HMAC-Key-Id`; looks up server-managed credential |
| Timestamp | `X-HMAC-Timestamp`; Unix epoch in **UTC seconds** |
| Freshness | `now - 300 s <= ts <= now + 60 s`, inclusive of both boundaries |
| Nonce | `X-HMAC-Nonce`; sufficiently random and unique within the credential scope |
| Replay store | Atomic claim, shared across all instances, example TTL 600 seconds |
| URI | Uppercase method, path/query per canonical contract version |
| Body | SHA-256 of the **exact signed body bytes** |
| Signature | `X-HMAC-Signature` is the output, not included in the signing input |

Example request:

~~~http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Version: hmac-v1
X-HMAC-Key-Id: client-a-k2
X-HMAC-Algorithm: HMAC-SHA256
X-HMAC-Timestamp: <epoch-seconds-utc>
X-HMAC-Nonce: <unique-random-nonce>
X-HMAC-Signature: <64-lowercase-hex-characters>

{"orderId":"o-123","amount":150000}
~~~

Example UTF-8 canonical request, lines joined by LF bytes, with no trailing newline:

~~~text
REQUEST-HMAC
hmac-v1
HMAC-SHA256
client-a-k2
POST
/v1/orders?currency=VND
<epoch-seconds-utc>
<unique-random-nonce>
<lowercase-hex-sha256-of-exact-body-bytes>
~~~

The version, algorithm, and keyId must be bound to the signature or an equivalent authentication mechanism. **Do not arbitrarily change the order of signed fields** during an upgrade. If headers such as `Content-Type` affect semantics and need protection, the protocol must add them to the signed headers list according to defined normalization rules. The sample above focuses on core fields and does not mean all headers are protected by default.

### 2.2. Algorithm Allowlist and Credential Policy

The algorithm ID from the header is untrusted input. The verifier maps the algorithm from a **server-side allowlist** and checks that it matches the credential policy looked up by keyId; do not invoke the crypto provider directly with the algorithm name sent by the client. During migration, each keyId has an explicitly provisioned secret and algorithm. Do not try every key or algorithm until a tag matches.

## 3. Preflight Before Onboarding or Rollout

| Item | Pass Condition | On Failure |
|---|---|---|
| Canonical contract | Golden test vectors between client and verifier match | Halt rollout, identify byte-level discrepancy |
| Credential | Active key, correct principal/tenant/scope | Do not open traffic |
| Algorithm | Valid allowlist, no silent fallback | Fix policy/signer |
| Clock | UTC/NTP synchronized, same epoch seconds unit | Fix clock, do not arbitrarily widen window |
| Nonce | Shared store, atomic claim, appropriate TTL | Do not allow sensitive endpoints to proceed |
| Gateway | Path, query, signed headers, and body preserved/normalized per contract | Run differential tests through proxy |
| Dependencies | Secret lookup/nonce store timeouts handled fail-closed | Restore dependency |
| Metrics/audit | Auth result, internal reason, request ID, policy version present | Add observability before canary |
| Authorization | Principal and resource permissions checked separately | Do not treat HMAC pass as permission grant |

### 3.1. Calculating Nonce TTL

With `maxAge=300s` and `futureSkew=60s`, a timestamp can fall within an acceptance window spanning 360 seconds. The TTL must be large enough so that no request reusing a nonce is accepted while the timestamp is still valid, accounting for clock skew and distributed safety margins. **A 600-second TTL from claim time** is an illustrative configuration that must be validated for the actual system.

Semantics of an atomic Redis operation:

~~~text
SET hmac:nonce:<scoped-client-or-key-id>:<nonce-digest> 1 NX EX 600
~~~

If creation succeeds, the nonce has not been claimed within the retained scope. If the key already exists, reject as replay. If the store times out or the outcome is indeterminate, **fail closed**; do not fall back to a per-pod local in-memory cache. Do not use two operations (`GET` then `SET`), as they introduce a race condition between verifiers.

The nonce store only holds anti-replay state temporarily; it should not be used as a long-term audit system. Avoid using raw nonces containing uncontrolled data in key names; scope must be consistent across verifiers.

### 3.2. Distributed Checks

Verify that every gateway/instance uses the right protocol version, credential policy, and the same nonce uniqueness domain. Check clocks across regions, secret manager and nonce store latency, and error handling when dependencies disconnect. **Updating key status in the control plane does not mean all data planes have observed the change.**


## 4. New Client Onboarding Runbook

**Entry criteria:** the client has a verified identity, and an approved owner and scope/tenant. Do not create keys for clients without a clear owner or share secrets between production and test.

| Step | Action | Completion Criteria |
|---|---|---|
| 1 | Define clientId, principal, tenant, route, scope, and quota per least privilege | Clear approval and owner |
| 2 | Generate a new shared secret via CSPRNG/managed signer, issue unique keyId | Credential `PROVISIONED`, audit event recorded |
| 3 | Store secret in secret manager, attach algorithm and status policy | Restricted ACLs, no secret logging |
| 4 | Deliver secret to client over an approved secure channel | Client confirms secure receipt of key |
| 5 | Run golden vectors from independent signer and verifier | Canonical bytes and HMAC match |
| 6 | Run staging tests through gateway for timestamp, nonce, and key policy | Positive and negative cases pass |
| 7 | Set credential `ACTIVE`, canary small traffic | Latency and reject rate stable |
| 8 | Test authorization with valid resource and cross-tenant access | No privilege escalation possible |
| 9 | Record owner, incident contact channel, and rotation schedule | Handover complete |

KeyId is a credential lookup identifier, **not proof of identity**. The principal for authorization must come from the verified credential; do not trust self-asserted `clientId` or roles in request headers.

### 4.1. What Should a Canary Include?

Use fresh requests, fresh timestamps and nonces, a valid HMAC fixture, and controlled negative requests isolating each failure reason. A request whose timestamp is modified after signing does not verify freshness because the signature will fail; a request with a revoked key and an invalid signature likewise does not prove revocation is enforced.

For routes that produce side effects, use a probe endpoint or an authorized business fixture. In staging, use `Clock.fixed(...)` or a controllable test clock to test boundaries instead of relying on `sleep`.

## 5. Verifier, Protocol, and Gateway Change Runbook

Classify changes to anticipate risk:

- **Policy:** algorithm allowlist, credential status, client permissions, maxAge/futureSkew, and nonce TTL.
- **Protocol:** field ordering, signed headers, canonical URI/query, body digest, encoding, and version.
- **Infrastructure:** gateway, reverse proxy, HTTP server, secret manager, nonce store, Redis failover.

If changing the protocol, create a distinct version (e.g., `hmac-v2`). Deploy a verifier that understands the new version before requiring clients to switch signers, while restricting allowed versions **per key/client policy**. Do not sequentially try multiple canonicalization formats or secrets until a signature matches.

### 5.1. Rollout Sequence

1. Record change ID, objective, impacted customers, before/after config, owner, risks, and rollback criteria.
2. Update independent golden vectors, including URI/query/header/body elements prone to transformation.
3. Run the smoke suite in staging directly against the verifier and through the staging gateway.
4. Deploy canary to a subset of instances, monitoring reject rate by reason, latency, nonce store, and authorization.
5. Run negative tests for algorithm/key mismatch, expired timestamp, replay, invalid signature, and unauthorized resource.
6. Gradually expand traffic once criteria are met; record actual versions across gateways/verifiers/credential caches.
7. Halt rollout if signature errors spike, nonces lose atomicity, or handlers interpret queries differently from the verifier.
8. After deployment, store probe evidence and continue heightened monitoring.

**Security-bounded rollback:** You may roll back to a previous gateway build only if that build still complies with the current contract and policy. Do not automatically re-enable `REVOKED` keys, disallowed algorithms, or disable nonces to reduce 401 errors.

### 5.2. Proxy/Gateway Testing

| Input or Operation | Risk | Test |
|---|---|---|
| `a=1&b=2` vs `b=2&a=1` | Different query sorting | Compare canonical bytes per contract |
| `%2F` vs `/` or `%252F` | Single/double decoding | Test path/query encoding |
| `q=a+b` vs `q=a%20b` | `+` converted to space | Test raw query and handler binding |
| Duplicate or folded headers | Verifier picks different value than handler | Reject ambiguous input |
| `Host`, forwarded path, scheme rewrite | Signed fields change | Pin signing input at trust boundary |
| Re-serialized JSON body | Body bytes digest differs | Hash exact signed bytes |
| Content compression/encoding | Layers hash different bytes | Specify signing/verification layer |

Diagnose using request IDs and non-sensitive test data; do not log production bodies or shared secrets just to compare canonical strings.


## 6. Monitoring and Alerting

Monitor by route, environment, region, and deployment version. Specific thresholds should be derived from baselines and endpoint sensitivity rather than applying one uniform error rate across all APIs.

| Metric / Event | Purpose |
|---|---|
| `hmac_auth_requests_total{result,reason}` | Pass/reject rate, internal failure breakdown |
| `hmac_signature_invalid_total` | Canonical mismatch, wrong secret, tampered request |
| `hmac_timestamp_rejected_total{kind}` | Expired/future timestamp, clock drift |
| `hmac_nonce_replay_total` | Replay, broken retry, duplicate delivery |
| `hmac_nonce_store_errors_total` | Dependency failure breaking anti-replay |
| `hmac_nonce_store_duration_seconds` | p95/p99 latency, timeouts |
| `hmac_inactive_credential_attempts_total` | Traffic still using suspended/revoked keys |
| `hmac_credential_policy_version` | Detect fleet running stale policy |
| `hmac_verify_duration_seconds` | HMAC compute and credential lookup cost |
| `hmac_requests_by_key_generation` | Rotation progress |
| `authz_denied_total{route,reason}` | Distinguish authN pass from missing permissions |
| Audit request ID → transaction ID | Reconcile side effects during incidents |

**High priority:** nonce store unavailable on sensitive transaction routes; revoked key still accepted; evidence of shared secret exposure; authorization bypass. **Medium priority:** signature error spike after deploy, sustained clock drift, client missing scheduled key rotation.

Do not put raw `keyId`, nonce, signature, secret, or high-cardinality values into metric labels. When tracing a specific client is needed, use access-controlled audit logs with appropriate retention, keyed by request ID/UTC.

### 6.1. Internal Health Record Example

~~~json
{
  "service": "hmac-verifier",
  "protocol_version": "hmac-v1",
  "algorithm_policy_version": "policy-24",
  "credential_snapshot_version": "rev-118",
  "nonce_store": "reachable",
  "clock_skew_health": "within_policy",
  "gateway_contract": "edge-9",
  "ready_for_sensitive_routes": true
}
~~~

`ready_for_sensitive_routes` must reflect the true status of dependencies and policy. A successful Redis ping **does not prove** atomic nonce claim works; a single node having a new snapshot **does not prove** the entire fleet has enforced revocation.

## 7. Triage When Authentication Errors Spike

Start with **scope**: one client or all clients, one route or multiple routes, one region or multiple regions, and after which deploy or key rotation? Use request ID, UTC timestamp, and internal reason codes; a standalone HTTP 401 is insufficient for diagnosis.

| Internal Reason | Likelihood | How to Check | Remediation |
|---|---|---|---|
| `header_invalid` | Missing, duplicate, or proxy-folded header | Raw headers at edge/adapter | Reject ambiguity, fix client/proxy |
| `version_unsupported` | Client has not migrated | Credential policy and signer version | Versioned migration, no fallback |
| `algorithm_disallowed` | Unknown algorithm or per-key mismatch | Allowlist + keyId metadata | Fix signer/policy legitimately |
| `credential_inactive` | Invalid keyId, revoked, or blocked client | Store, per-verifier policy | Do not re-enable key during incident |
| `timestamp_expired` | Slow clock, delayed retry | Server now, epoch seconds, and NTP | Fix clock/units |
| `timestamp_future` | Fast clock, client using millis | ts-now, parser, and NTP | Fix timestamp |
| `signature_invalid` | Canonical mismatch, wrong secret, altered body | Golden vector and gateway diff | Fix contract/signer/proxy |
| `nonce_replay` | Duplicate retry or replay | Scope, TTL, atomic semantics | Diagnose retry/attack |
| `nonce_store_unavailable` | Store or network timeout | Latency/errors and failover | Fail closed, restore dependency |
| `authorization_denied` | Principal lacks permission | Tenant, scope, resource owner | Fix in authZ, do not alter HMAC |

### 7.1. Diagnosing Signature Mismatch Through a Proxy

1. Select a sample request with a test payload, recording request IDs at the client, gateway, and verifier.
2. Compare method, **raw path/query**, percent-encoding, plus signs, signed headers, and body bytes.
3. Send the exact same fixture directly to the staging verifier and through the staging gateway.
4. Compare digests of canonical bytes and individual fields using **non-sensitive data**.
5. Fix the contract or gateway configuration properly, then retest HMAC positive/negative cases and authorization.
6. Do not fix mismatches by trying multiple canonical forms until a tag matches.

Common pitfalls: `%2F` decoded to `/`, `+` turned into space, reordered query parameters, duplicate parameters resolved by first/last, `Host` rewrite, JSON reserialization, or body compression. Ensure the verifier and business handler **do not interpret the same request as two different business payloads**.

### 7.2. Testing Timestamps and Replay

Under the example window `now - 300s <= ts <= now + 60s`:

| Test Timestamp | Expected Freshness |
|---|---|
| `now - 301s` | Reject expired |
| `now - 300s` | Accept at lower bound |
| `now` | Accept |
| `now + 60s` | Accept at upper bound |
| `now + 61s` | Reject future |

To test freshness, you must generate a **valid HMAC for the tested timestamp**. If you modify the timestamp header on an already-signed request while keeping the old signature, the test only proves signature mismatch.

To verify distributed anti-replay, send two valid HMAC requests with the same `keyId+nonce` to two verifiers **concurrently**. Expect at most one request to be accepted. If business retries must avoid duplicate transactions, use a separate idempotency mechanism; do not remove nonce protection so old requests can be reused.

### 7.3. Nonce Store Outage

- Check DNS, network, ACLs, connection pools, capacity, replication/failover, timeouts, and error rates by region.
- Maintain **fail closed** on sensitive endpoints; do not use per-pod local caches or skip nonce claiming.
- Fail over to a standby cluster only if all verifiers share **a single uniqueness domain**; two independent clusters are not equivalent.
- After recovery, run concurrent probes with the same nonce; confirm only one request proceeds.
- Reconcile accepted requests and dependency logs during the outage window, preserving evidence for investigation.


## 8. Planned Key Rotation

Planned rotation replaces secrets while allowing clients to migrate in a controlled manner. When there is **no suspected compromise**, the system may allow both the old and new keys to remain active during a short, time-bounded, approved overlap window.

~~~mermaid
flowchart LR
    A["Old key ACTIVE"] --> B["Issue new keyId and secret"]
    B --> C["Client deploys new signer"]
    C --> D["Canary + check metrics"]
    D --> E["Shift all traffic"]
    E --> F["Revoke old key"]
    F --> G["Probe old key rejected"]
~~~

### 8.1. Steps

1. Identify owner, client, route, signer instances, algorithm, protocol version, and traffic using the old key.
2. Generate a **distinct secret** via CSPRNG or managed signer, issue a new `keyId`, and bind principal/scope/algorithm explicitly.
3. Distribute through an approved secret manager channel; never place secrets in logs, terminal history, CI artifacts, or tickets.
4. Open a **time-bounded** overlap once approved. Each keyId maps only to its metadata-defined credential/secret/algorithm; do not fall back to another key if HMAC fails.
5. Client runs canary with the new key through the gateway; verify HMAC, timestamp, nonce, authorization, and idempotency.
6. Shift traffic by client group, monitoring `hmac_requests_by_key_generation` per region/instance.
7. Revoke the old key, invalidate credential caches, and probe using a **valid HMAC generated with the old key, current timestamp, and fresh nonce**.
8. Record UTC timestamp, policy version, verification across all data planes, owner, and old secret cleanup tasks.

| Smoke Case | Expected Result |
|---|---|
| New key + valid signature + fresh timestamp/nonce | Pass authN, proceed to authZ |
| Old key within approved overlap | Pass per time-bounded policy |
| New key + signature created with old secret | Reject signature |
| New key + algorithm outside credential policy | Reject policy |
| Old key after revocation + valid signature | Reject credential |
| New key + already-used nonce | Reject replay |
| Valid HMAC but principal lacks permission | Reject authorization |

### 8.2. Rotation Rollback

If the old key is **still legitimately active** within the planned overlap, traffic shifting may be paused and the signer reverted under an approved process. If the old key is already `REVOKED` or secret exposure is evidenced, **do not re-enable the old key** to resolve integration errors; restore the client and issue another key.

## 9. Emergency Runbook: Compromised Client or Shared Secret

**Triggers:** secret appears in source control/artifacts/logs, client host compromised, unauthorized signer usage, or anomalous behavior from valid HMAC requests.

HMAC cannot distinguish the legitimate client from an attacker when both can sign with the same secret. Timestamps/nonces still prevent replaying old requests, but do not stop an attacker from forging **new** requests with the stolen secret.

### 9.1. Containment

1. Open an incident; identify `clientId`, `keyId`, tenant, owner, route, UTC timestamp, and confidence level of the evidence.
2. Block the entire client/principal when multiple credentials in the same environment could be impacted; suspend/revoke suspect keys.
3. Propagate updates to all verifiers, gateways, regions, and caches; apply **fail closed** if any path cannot verify the new policy.
4. Revoke signer/secret manager/IAM permissions and credential-delivery channels within the compromise scope.
5. Control queues, retries, long-running jobs, and requests that passed authentication before commit. For high-risk actions, enforce an incident hold/permission check at the **commit point** if supported by design.
6. Run probes across all paths: old key, **valid signature**, fresh timestamp, fresh nonce. If a probe is rejected only for invalid signature or expired timestamp, **revocation is not yet proven**.

### 9.2. Evidence Preservation and Impact Investigation

| Data Group | Used to Verify |
|---|---|
| Credential audit | KeyId, status, issuance/suspend/revoke timestamps, operator |
| Gateway/API logs | Request ID, route, UTC, auth result/reason |
| Secret access | IAM, KMS/signer invocations, potential leak source |
| Transaction ledger | Committed, pending, rolled-back transactions, resource/tenant |
| Async queue | Queued jobs/retries that already passed auth |
| Deployment/host evidence | Images, processes, permissions, and anomalous activity |
| Propagation audit | Timestamp each gateway/instance applied the new policy |

Do not store raw secrets, full signatures, or sensitive bodies in the incident record. A TTL-based nonce store is typically **insufficient** to reconstruct history; trace via request ID and transaction/ledger ID.

Distinguish between an **authenticated request** and a **committed business action**. A valid HMAC request does not guarantee the transaction succeeded; conversely, a request authenticated before revocation may still commit if an operation gate is missing.

### 9.3. Recovery

1. Fix the root cause, rebuild the client from a trusted environment, and revoke old privileges. Do not issue a new secret to a host that may still be controlled by an attacker.
2. Generate a new secret, new keyId, and least-privilege policy; deliver via a secure channel after confirming the client is clean.
3. Test positive/negative HMAC, timestamp, nonce, gateway, algorithm, and authorization.
4. Re-open traffic via canary with heightened monitoring, and audit transactions during the potential compromise window.
5. Conduct a post-incident review with assigned owners and deadlines for preventive actions.

For confirmed compromises, **do not apply a normal planned-rotation overlap** for the exposed key: every minute the old key remains active is time the attacker can generate valid signatures.

### 9.4. Containment Exit Criteria

- Every gateway/verifier/region actively rejects the revoked key/client; propagation metrics confirm enforcement.
- Validly signed requests using the old key with fresh timestamps/nonces are blocked by policy.
- Sensitive side effects, queues/retries, and in-flight requests are under control.
- The list of transactions requiring reconciliation is compiled, and evidence is securely preserved.
- The client environment is restored; the new key and authorization are verified.
- Owners, UTC timeline, and post-incident action items are assigned.

**Completing containment does not mean impact investigation is over.** Complete financial/business reconciliation and other operational obligations per organizational procedures.


## 10. On-Call Smoke Suite

After onboarding, verifier deployment, gateway deployment, nonce store failover, rotation, or recovery, a reproducible test suite is required. Use staging or probe endpoints that trigger no real side effects; a real money-transfer request is not appropriate as a health check.

| ID | Test Input | Expected Result |
|---|---|---|
| SM-01 | Active key, valid HMAC, fresh timestamp/nonce | Pass authentication |
| SM-02 | Modify body after signing, keep signature | Reject signature |
| SM-03 | Modify signed method/path/query | Reject signature |
| SM-04 | Timestamp `now - 301s`, **re-signed validly** | Reject expired |
| SM-05 | Timestamp `now - 300s`, re-signed validly | Pass at lower bound |
| SM-06 | Timestamp `now + 61s`, re-signed validly | Reject future |
| SM-07 | Two concurrent requests, same keyId+nonce, two pods | At most one request passes |
| SM-08 | Missing/duplicate HMAC header, non-allowlisted algorithm | Reject |
| SM-09 | Revoked key + valid signature + fresh timestamp/nonce | Reject credential |
| SM-10 | Valid signature but missing resource permission | Deny authorization |
| SM-11 | Same request via gateway and direct staging verifier | Identical semantics per contract |
| SM-12 | Nonce store timeout | Fail closed, no side effects |
| SM-13 | Planned overlap, switch to new key, revoke old key | Key lifecycle policy enforced |
| SM-14 | Gateway rewrites signed query or header | Reject if canonical bytes change |

### 10.1. Java 17: Test Oracle for Timestamp

The Java snippet below illustrates time-window validation and **does not perform HMAC**. In end-to-end smoke tests, a test signer must generate valid signatures for each timestamp and request.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class HmacFreshnessProbe {
    private static final long MAX_AGE_SECONDS = 300;
    private static final long FUTURE_SKEW_SECONDS = 60;

    public static boolean allowed(Clock clock, Instant timestamp) {
        Instant now = clock.instant(); // Read now once.
        return !timestamp.isBefore(now.minusSeconds(MAX_AGE_SECONDS))
                && !timestamp.isAfter(now.plusSeconds(FUTURE_SKEW_SECONDS));
    }

    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T03:00:00Z"),
                ZoneOffset.UTC);
        Instant now = fixed.instant();

        assert !allowed(fixed, now.minusSeconds(301));
        assert allowed(fixed, now.minusSeconds(300));
        assert allowed(fixed, now);
        assert allowed(fixed, now.plusSeconds(60));
        assert !allowed(fixed, now.plusSeconds(61));
    }
}
~~~

Java `assert` only executes when assertions are enabled (`-ea`). Real projects should use JUnit 5 `assertTrue/assertFalse` and inject `Clock` into the verifier. Avoid using `sleep` in boundary tests because CI timing makes results flaky.

### 10.2. Recording Evidence After Smoke Tests

Example of a **secret-free** record:

~~~text
Change/incident: CHG-HMAC-2026-014
Environment: staging
Contract: hmac-v1 / HMAC-SHA256
Client fixture: sandbox-client
Verifier build: <build-id>
Gateway build: <build-id>
Credential policy version: <version-id>
Nonce store: <safe-cluster-alias>
Clock basis: 2026-11-28T03:00:00Z (fixed test clock)
Tests: SM-01..SM-14 with pass/fail and request IDs
Test owner: <approved-operator>
Evidence: <restricted-audit-reference>
~~~

Conclude a rollout passes only when positive/negative paths, nonces, and credential policy work across all data planes, authorization remains enforced, and dashboards/alerts function. If any case fails, record the cause, hold/rollback decision, and approver per procedure.

## 11. Quick Fixes to Avoid

| Workaround | Risk | Do Instead |
|---|---|---|
| Disable HMAC to reduce 401 errors | Allows forged requests | Isolate signer/gateway bug |
| Skip nonce when Redis fails | Opens replay path | Fail closed, restore shared store |
| Widen timestamp window indefinitely | Extends replay window | Fix clock/NTP and client retries |
| Accept any algorithm from header | Downgrade/algorithm confusion | Server allowlist + per-key binding |
| Try multiple keys until HMAC matches | Bypasses policy and masks errors | Look up exact credential by keyId |
| Re-enable exposed key after incident | Attacker keeps signing validly | Issue new key to clean client |
| Log full canonical request | Leaks body/PII and sensitive data | Request ID, internal reason, safe digest |
| Test only direct verifier | Misses gateway rewrite bugs | End-to-end testing |
| Let pre-auth requests commit after revoke | Fails to block in-flight side effects | Incident hold/commit gate on sensitive routes |
| Treat HMAC pass as authorized | Risks cross-tenant data leak | Enforce separate authorization check |

## 12. On-Call Shift Handover Checklist

- [ ] Understand contract version, algorithm allowlist, signed fields, and canonicalization rules.
- [ ] Have dashboards/baselines for HMAC rejects, timestamp skew, nonce replays, dependency failures, and latency.
- [ ] Know how to resolve keyId → client/principal/status with proper permissions without exposing shared secrets.
- [ ] Know how to suspend/revoke and verify propagation across all gateways/regions.
- [ ] Nonce store has atomic claim, sufficient TTL, fail-closed behavior, and a single uniqueness domain.
- [ ] Smoke suite covers valid HMAC, invalid signature, timestamp boundaries, replay, revoked key, and authorization.
- [ ] Gateway, adapters, and handlers share consistent path/query/header/body semantics.
- [ ] Planned key rotation and emergency compromise procedures are documented with owners and change/incident IDs.
- [ ] Controls exist for queues, retries/idempotency, and in-flight side effects upon revocation.
- [ ] Audit records include UTC timeline, request ID, transaction ID, and contain no secrets or full signatures.

**Final exercise:** In staging, simulate three incidents: (1) the gateway alters query encoding, causing a spike in `signature_invalid`; (2) the nonce store times out while two verifiers receive requests with the same nonce; (3) a client's shared secret appears in a test artifact. For each incident, build a detection → containment → verification → recovery → post-incident timeline, specifying the metrics and evidence used. Finally, prove that a revoked credential **is no longer accepted even with a valid HMAC signature, fresh timestamp, and fresh nonce**, while an authenticated request lacking permission for another tenant is still denied by authorization.
