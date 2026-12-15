# Secret compromise — Responding to a shared secret exposure incident in HMAC request authentication

## 1. Scenario and objectives

In **HMAC request authentication**, the client and server use a **shared secret** to compute and verify a signature over a *canonical request*. The signing contract may include the HTTP method, URI, selected headers, timestamp, nonce, and body or body digest. The signature allows the server to verify that the request came from a party capable of using the secret and that the signed components were not modified in transit.

**Secret compromise** occurs when the shared secret may have been read, copied, or used by an unauthorized subject. For example: the secret is pushed to a public repository, appears in logs, or is read from CI/CD, backups, environment variables, configuration files, container images, or a partner's device. In some cases, the secret is actually used to forge requests; in other cases, there are only signs of unauthorized access and copying has not yet been confirmed.

Once the secret is known, an attacker **can compute valid HMAC signatures for new requests** within the scope that the credential is permitted to use. Timestamps and nonces only prevent **replaying an already signed request**; they do not stop someone who knows the secret from choosing a new timestamp and nonce and signing a different request. HTTPS, body signing, or the HMAC-SHA256/HMAC-SHA512 algorithms do not remediate a secret that has already been exposed.

Response objectives:

1. Block the ability to use the suspected compromised credential to authenticate new requests as soon as possible.
2. Limit the blast radius by client, tenant, key ID, algorithm version, endpoint, and the permissions of the corresponding principal.
3. Preserve sufficiently reliable evidence to investigate the time of exposure, suspicious requests, and business impact.
4. Issue and deploy a replacement secret over a secure channel, confirming that the old key is actually invalidated at **all** verification points.
5. Recover the service in a controlled manner, audit business changes that occurred, and address the root cause.
6. Turn investigation findings into verifiable tests, alerts, and operational improvements.

This lesson belongs to the **Incident response** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The focus is on procedures specific to HMAC request authentication, including interactions with key rotation, timestamp/nonce, proxy/gateway, and the boundary between authentication and authorization.

> **Core principle:** For a secret that has been exposed or where there is credible evidence of unauthorized access, merely changing the algorithm, changing the key ID, shortening the timestamp window, or flushing the replay store does **not** revoke the signing capability of whoever holds the old secret. You must make the old secret no longer accepted and verify policy enforcement across the entire system.

## 2. Detection and initial assessment

Detection sources may include secret scanning systems, client reports, vault/CI access alerts, proxy/gateway logs, anomalous credential usage events, or an incident reported by a third party. Do not assume every failed HMAC request indicates secret compromise: clock skew, canonicalization bugs, or deployment issues can also produce many `signature mismatch` errors.

### Signals of interest

| Signal | Possible meaning | Verification action |
| --- | --- | --- |
| Secret string appears in a commit, log, or artifact accessible to outsiders | Potential reading or copying of the secret | Identify which key the secret belongs to, access scope, and time of appearance |
| Unusual vault/secret store access | May have been read by an unauthorized account or workload | Check audit events, identity, time, and access result |
| Validly signed requests from a location or workload different from known behavior | Credential may be used outside the expected channel | Correlate principal, key ID, network policy, and business data |
| Spike in requests with valid signatures but unusual operations | Risk of abuse of a valid credential | Check endpoints, permissions, affected objects, and change history |
| Bulk key ID probing, signature mismatch, invalid timestamp | Possible scanning or client bug | Distinguish rejected requests from requests that actually authenticated |
| Many requests with the same nonce | Possible replay or retry bug | Check replay store, atomic reservation, and timestamps |

A valid HMAC only proves the request was computed using **a secret accepted by the server**, not which legitimate human or machine created it. Because the secret is shared, after an incident it is usually **not possible to use the signature alone to attribute** a request to the legitimate client or to an attacker.

### Four questions that must be answered early

- **Which secret?** Key ID, profile version, owning subject, whether the secret is active or only used for legacy verification; check aliases, copies, and old keys as well.
- **Who is affected?** A single client, multiple tenants, a gateway, a webhook consumer, or is the same secret reused across multiple services?
- **What can be done with this secret?** Which endpoints, methods, resources, and permissions the principal bound to the key is allowed to access; which parts of method/URI/headers/body are actually signed?
- **What is the urgency?** Is there evidence the secret was publicly exposed, unauthorizedly accessed, or have unexplained requests already appeared? Are there money transfers, data exports, permission changes, or hard-to-reverse consequences?

Do not wait until the investigation is complete to deploy containment when forgery risk is present. At the same time, record decisions, timestamps, and impact on legitimate clients.

## 3. Phased response workflow

```mermaid
flowchart TD
    A["Detection or report of suspected secret exposure"] --> B["Open incident, identify key and subject"]
    B --> C["Containment: block key/client at gateway and backend"]
    C --> D["Preserve traces, determine exposure window and blast radius"]
    D --> E["Issue new secret via secure channel"]
    E --> F["Deploy client and verifiers with new key"]
    F --> G["Verify old key is rejected at all nodes"]
    G --> H["Reconcile business impact, revoke improperly issued permissions"]
    H --> I["Eliminate exposure source, monitor, post-incident review"]
```

### Phase A — Incident activation and containment

Create an incident ID, recording the detection source, detection time, affected systems, and incident coordinator. Mark the credential as **`SUSPECTED_COMPROMISED`** or **`REVOKED`** per policy; what matters is that the state must result in **authentication rejection** at every verifier still serving requests.

Where safely executable, take measures proportional to impact:

1. **Invalidate the specific key ID/credential** in the server-side authorization registry or secret registry; ensure the revocation decision applies before creating an authenticated principal.
2. **Block at both gateway and backend** if both have independent verification paths. For high risk, use a dedicated denylist or kill switch for the affected principal/tenant to block even if the backend still has a stale cache.
3. If the shared secret is used across **multiple clients**, each client cannot be treated as isolated: consider disabling all principals sharing it and plan recovery per party.
4. For sensitive endpoints, consider temporarily freezing state-changing operations for the affected principal, in-flight queues, or anomalous commands. Do not only block new logins while ignoring already accepted, in-flight requests.
5. Ensure nodes, regions, workers, and standby environments do not continue using the old secret due to unsynchronized config or caches.

**Do not use "verify-only" to keep accepting signatures from a compromised secret.** During normal rotation, `VERIFY_ONLY` can be useful to accept in-flight requests from older clients. With a compromised secret, continuing to verify means **the attacker can continue signing new requests**. If business requirements force a brief exception, explicitly document the risk, limit the scope, and apply independent authentication/protective controls; do not call that a revoked secret.

### Phase B — Evidence preservation and scoping

While blocking the credential, capture metadata snapshots and relevant logs according to the organization's evidence-preservation procedure. Restrict who has access, record source and timestamps, and maintain integrity of investigative data. **Do not copy the exposed secret into tickets, chat, reports, or uncontrolled evidence stores**; reference it via key ID, an access-controlled vault path, or a non-secret identifier.

Common sources to correlate:

- Access audit logs for secret store, CI/CD, repositories, and deployments; who accessed them and when.
- Authentication logs from gateway/backend with timestamp, route, key ID, principal, profile, outcome, and rejection reason code.
- Key registry configuration change logs: key issuance, enable/disable, allowed profiles edits, revocation, and cache propagation.
- Security events and business systems: transaction creation, data updates, bulk reads, permission changes, message publishing.
- Replay store events: duplicate nonces, TTL, storage health, and cross-node races.
- Suspicious requests occurring during the window when the secret **may have been exposed**, not only after the system detected it.

The investigation window typically starts at the **earliest time the secret could have been unauthorizedly accessed**, and may need to be expanded if that time is unclear. Starting only from the first alert time will miss earlier impact.

### Phase C — Revocation, replacement secret generation, and recovery

Recovery procedures must distinguish **a new key has been issued** from **the old key has been blocked**. These two events are not equivalent.

1. Generate a new secret using a suitable cryptographic random source; use an access-controlled secret store. Avoid deriving secrets from timestamps, client IDs, ordinary UUIDs, or predictable passwords.
2. Register a **new key ID** bound to the right client/tenant and allowed signature profile. Do not treat changing the key ID string while keeping the same shared secret as rotation.
3. Deliver the new secret to the legitimate client over a secure credential management channel; do not send plaintext secrets in email, chat, or HTTP logs.
4. Ensure the client selects the new key ID and signs the canonical request properly; the server looks up the new key and verifies `HmacSHA256`/profile, body digest, and header contract.
5. If nodes verify directly at gateways, sidecars, or auxiliary services, update the revocation policy **synchronously**. Old key caches must be invalidated or hard-bounded; cache TTL must not become an unintended authentication window for a revoked credential.
6. Verify the positive path with the new key; verify the negative path with the old key on every actual serving route.
7. After verifying no legitimate consumer still needs the old secret and the revocation policy is in effect, delete or lock old secret copies per evidence-management/retention procedures; avoid deleting investigative traces before safely archiving them.

**Availability note:** Immediate revocation may temporarily prevent legitimate clients from sending requests. For incidents with evidence of compromise, downtime should normally be handled by re-issuing credentials and controlled retry/idempotency mechanisms, **not** by quietly re-enabling the old key.

### Phase D — Reconciliation and remediation of consequences

Do not evaluate only the count of rejected requests. Investigate requests **that were accepted** while the secret may have been compromised. Look for actions outside the subject's normal behavior: unusual transactions, data exports, webhook destination changes, added permissions, new key creation, config modifications, or background job creation.

Responses may include: locking secondary credentials spawned by suspicious requests, canceling unexecuted jobs, pausing processing of risky commands, reconciling databases/event ledgers, performing business reversals where still safe, and notifying responsible parties. **Do not delete records or reverse transactions unilaterally** if doing so could destroy audit trails or create data inconsistencies; recovery steps must have an owner and controlled workflow.

## 4. Why timestamp, nonce, and valid signature are not enough to prevent forgery?

An illustrative valid request looks like:

```http
POST /v1/payments HTTP/1.1
X-Key-Id: partner-42-key-7
X-Timestamp: 1795820000
X-Nonce: 03d18e9aa41146c1
X-Signature: <signature-for-canonical-request>
Content-Type: application/json

{"amount":100,"currency":"VND"}
```

Under a signing contract with `timestamp` and `nonce`, replay of the **same** request will be blocked if the nonce was successfully reserved. However, if the secret for `partner-42-key-7` is compromised, whoever holds the secret can construct a different request with a new amount, timestamp, and nonce, and compute a valid HMAC.

| Mechanism | What does it prevent? | What does it fail to solve when the secret is exposed? |
| --- | --- | --- |
| HMAC over method/URI/headers/body | Modifying signed content without the secret | Whoever holds the secret can sign a new message |
| Timestamp + nonce | Replaying an old request within the anti-replay scope/policy | Forging a new request with a fresh timestamp/nonce |
| TLS | Eavesdropping or modifying requests in transit if properly configured | Secret leaked from repo, logs, vault, or client endpoint |
| Key ID | Selecting and managing which secret to look up | Key ID itself is not a secret and does not prove who holds the key |
| Key rotation | Replacing issued secrets, reducing credential lifetime | Does not protect if verification with the compromised secret is still allowed |
| Authorization | Restricting actions of an authenticated principal | Cannot distinguish real client from attacker when both use the same secret |
| Idempotency key | Limiting business duplication with the same idempotency key | Attacker can choose a new idempotency key if authorized to submit commands |

Maintaining **least privilege** for principals remains important: an exposed secret should not automatically grant access to every tenant or every API. However, the scope of permissions granted to the principal must be treated as the **potential maximum blast radius** until concrete analysis proves it is narrower.

HMAC with a shared secret also does not provide **non-repudiation** between two parties that both know the key. After an incident, the signature is not enough to prove whether the client or server side generated a specific request.

## 5. Designing a key registry that supports emergency revocation

A service can verify signatures through a metadata-backed registry instead of a stateless `keyId -> secret` map.

```text
CredentialRecord
  tenantId / clientId
  keyId
  secretRef              # Vault/KMS reference, no secret in logs
  signatureProfile       # e.g. hmac-sha256-v1
  status                 # ACTIVE | SUSPENDED | REVOKED
  activatedAt
  expiresAt
  revokedAt
  revocationReasonCode
  policyRevision
```

Implementation rules:

- **Revocation authority lives server-side:** the `X-Key-Id` header sent by the client only helps locate the record; the client does not decide key status or allowed profiles.
- **Every credential has an explicit scope:** tenant, client, endpoint, or application permissions must be bound accurately. Do not look up `keyId` globally if key IDs can collide across tenants.
- **Block status is the source of truth:** `SUSPENDED`/`REVOKED` must not be able to authenticate new requests even when the signature is valid.
- **Observable policy revision:** track which node is using which configuration revision, avoiding a node still accepting a key due to stale cache.
- **No fallback to old keys:** if the signature does not match the new key, do not try old secrets for "compatibility" after an incident.
- **Bound in-flight requests:** a request that passed the filter before revocation may still be processing. For sensitive actions, consider adding a guard at business execution time or pausing queues within the affected scope.

### Java 17 example — Blocking a revoked secret before accepting HMAC

The following example is a **condensed verification core for unit tests**, not a complete HTTP filter. The `canonicalBytes` input must be constructed properly from method, URI, headers, timestamp, nonce, and body per the signing contract; that belongs to the application's canonicalizer. The secret in the example is not a production credential.

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Map;

public final class RevocationAwareHmacVerifier {
    private RevocationAwareHmacVerifier() {}

    public enum Status { ACTIVE, SUSPENDED, REVOKED }
    public enum Result {
        VERIFIED, UNKNOWN_KEY, KEY_NOT_ACTIVE, BAD_SIGNATURE
    }

    public record Credential(
            String tenantId, String keyId, byte[] secret, Status status) {}

    // Example supports only HMAC-SHA256 with unpadded Base64url signatures.
    public static byte[] computeHmac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    public static Result verify(
            String tenantId, String keyId,
            byte[] canonicalBytes, String signature,
            Map<String, Credential> registry)
            throws GeneralSecurityException {
        if (tenantId == null || keyId == null
                || canonicalBytes == null || signature == null
                || registry == null) {
            return Result.BAD_SIGNATURE;
        }

        // keyId is meaningful only within tenant scope.
        Credential record = registry.get(tenantId + ":" + keyId);
        if (record == null || !record.tenantId().equals(tenantId)
                || !record.keyId().equals(keyId)) {
            return Result.UNKNOWN_KEY;
        }
        // Revocation always takes effect before evaluating signature.
        if (record.status() != Status.ACTIVE) {
            return Result.KEY_NOT_ACTIVE;
        }

        // Decode strictly as unpadded base64url, exact 32-byte tag.
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return Result.BAD_SIGNATURE;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return Result.BAD_SIGNATURE;
        }

        byte[] expected = computeHmac(record.secret(), canonicalBytes);
        return MessageDigest.isEqual(expected, supplied)
                ? Result.VERIFIED : Result.BAD_SIGNATURE;
    }
}
```

In a real application, `registry` must be a service or policy snapshot updated safely with controlled cache invalidation; do not pass the secret map directly to the business layer. After `Result.VERIFIED`, the filter **must still** check timestamp freshness and atomically reserve the nonce before assigning a principal. Detailed reason codes should only be used in internal audit/telemetry; public responses do not need to reveal whether a key exists or was revoked.

### Most important unit test: the old secret must be rejected even when the signature is valid

```java
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SecretCompromiseTest {
    private static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static String sign(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
                RevocationAwareHmacVerifier.computeHmac(secret, canonical));
    }

    @Test
    void compromisedCredentialIsRejectedEvenWithCorrectHmac()
            throws GeneralSecurityException {
        byte[] oldSecret = bytes("test-only-old-secret-not-for-production");
        byte[] newSecret = bytes("test-only-new-secret-not-for-production");
        byte[] canonical = bytes(
                "HMAC-REQUEST\nPOST\n/v1/payments\nnonce-001\n<digest>");
        String oldSignature = sign(oldSecret, canonical);
        String newSignature = sign(newSecret, canonical);

        Map<String, RevocationAwareHmacVerifier.Credential> registry =
                Map.of(
                    "tenant-a:old-key",
                    new RevocationAwareHmacVerifier.Credential(
                        "tenant-a", "old-key", oldSecret,
                        RevocationAwareHmacVerifier.Status.REVOKED),
                    "tenant-a:new-key",
                    new RevocationAwareHmacVerifier.Credential(
                        "tenant-a", "new-key", newSecret,
                        RevocationAwareHmacVerifier.Status.ACTIVE)
                );

        assertEquals(
                RevocationAwareHmacVerifier.Result.KEY_NOT_ACTIVE,
                RevocationAwareHmacVerifier.verify(
                    "tenant-a", "old-key", canonical,
                    oldSignature, registry));

        assertEquals(
                RevocationAwareHmacVerifier.Result.VERIFIED,
                RevocationAwareHmacVerifier.verify(
                    "tenant-a", "new-key", canonical,
                    newSignature, registry));

        // Do not fall back to oldSecret when client declares new-key.
        assertEquals(
                RevocationAwareHmacVerifier.Result.BAD_SIGNATURE,
                RevocationAwareHmacVerifier.verify(
                    "tenant-a", "new-key", canonical,
                    oldSignature, registry));
    }
}
```

**Code scope:** `canonical` in the fixture merely represents bytes agreed upon by signer and verifier. The code does not prove correct HTTP canonicalization, does not handle timestamp/nonce, does not distinguish algorithm versions, and does not protect against unauthorized tampering with the key store. `Result.VERIFIED` is only the signature check step in the example. The remaining steps must be built and tested in the service's security filter/HTTP stack.

In production, avoid having multiple `Credential` objects with the same key ID and conflicting statuses across nodes simultaneously. With distributed caches, require a monotonic policy update protocol or revision-based locking so `ACTIVE` state is never accidentally resurrected after receiving `REVOKED`.

## 6. Response test matrix and acceptance criteria

The following test suite both protects authentication correctness and confirms containment actually works.

| Test | Input | Expected outcome |
| --- | --- | --- |
| Positive control | New key ACTIVE, valid signature, valid timestamp, fresh nonce | Authentication succeeds, followed by authorization check |
| Old key denial | Old key REVOKED, HMAC signature computed **correctly using old secret** | Rejected at key policy; no principal |
| Modified Key ID | Keep old signature, change `X-Key-Id` to new key | Signature mismatch; no fallback |
| Suspended credential | `SUSPENDED` key still exists in store | Rejected even with valid HMAC |
| Gateway stale cache | Gateway still caches `ACTIVE` while registry is `REVOKED` | No path allows request to authenticate; if any does, incident is not contained |
| Backend bypass | Send to backend bypassing gateway | Backend also rejects old key or disallows that path |
| Multi-region/rolling deploy | Send to different nodes/regions | Revoke policy consistent and propagation time measured |
| Malformed signature | Missing signature, bad encoding, oversized | Controlled rejection, no secret leak |
| Anti-replay | Validly signed with new key but used nonce | Replay blocked before business handler |
| Signed body tampering | Sign original body with new key, send altered body | HMAC mismatch per contract |
| Principal authorization | New key signs validly but calls out-of-scope endpoint | Authentication may pass, but authorization denies |
| In-flight request | Request signed with old key passed auth before revoke | Observe/limit side effects per incident policy |
| Cache rollback | Reapply old config / node restart | `REVOKED` key does not revert to `ACTIVE` |
| Secret leakage regression | Logs, exceptions, CI artifacts after fix | No raw secret appears |

**Do not only assert `401`.** A request can be rejected due to an expired timestamp or already-used nonce, causing the test to accidentally mask that the verifier still accepts the exposed secret. You must use a **current timestamp and fresh nonce** for the old-key negative test, verify internal reason codes or spy on key policy, and assert that business logic did not execute.

With `MockMvc`, `WebTestClient`, or an HTTP client going through the gateway, use separate fixtures: positive requests with the new key, and negative requests with the old key carrying an **actually valid** HMAC signature. Sending a random wrong signature with the old key does not prove revocation is in effect.

## 7. Coordination scenario: a partner leaks a key via CI logs

Suppose a partner `partner-a` uses HMAC to call `POST /v1/payments`. The secret for `key-17` is accidentally written to build logs viewable by users outside the operations group. The incident is detected at `T_detect`; the log existed since `T_exposure`, though it is unknown whether anyone actually downloaded it.

Illustrative workflow:

| Relative time | Decision / action | Completion evidence |
| --- | --- | --- |
| `T_detect` | Open incident, confirm log contains the **real secret** and map to `partner-a/key-17` | Incident ID, key ID, scope, non-secret identifier |
| Immediately after triage | Set `key-17` to `REVOKED`, block at gateway/backend | Policy revision audit, verify old key rejected on all routes |
| In parallel | Revoke log access, restrict still-public copies; retain controlled evidence copy | Log access audit, secure record retention |
| After containment | Generate `key-18` and deliver via secure credential channel | New key ID, recipient subject, activation time |
| When client is ready | Client signs requests with new key, server verifies under same canonical contract | Positive test for new key, no body/URI regression |
| Before declaring recovery | Send request **validly signed with key-17** and fresh nonce across all regions | Negative tests all rejected by policy |
| Post-recovery | Reconcile requests and impact since `T_exposure`, find leak source, verify recurrence prevention | Evidence trail, incident timeline, action owner |

This is an action sequence, not a universal minute-count recommendation for every system. Timelines must follow severity, operational commitments, and legal/contractual requirements applicable to the organization.

In this example, you cannot conclude "no forgery occurred" simply because no signature mismatches were found: requests crafted by an attacker using the exposed secret can still **verify successfully**. Correlate behavior, request origin, business audits, and secret access evidence, while accepting that in some cases definitive attribution is impossible.

## 8. Particularly dangerous mistakes

### 8.1. Rotating only while keeping the old secret in verify mode

This is useful for planned normal rotation, **not for resolving a compromise**. After a secret is exposed, every request signed with the old secret risks being forged. Prioritize revocation, recover legitimate clients with new credentials, and use controlled exceptions only if forced to reduce disruption.

### 8.2. Changing only `X-Key-Id` or changing algorithm version

`keyId` is not secret. Picking a different label while still using the same secret does not eliminate signing capability for someone who knows the secret. Adding `v2` with `HmacSHA512` while reusing the exposed secret likewise fails to exclude the key holder if the new version uses that secret. The change must include a **genuinely new secret** and a policy banning the compromised credential.

### 8.3. Deleting logs immediately upon finding the secret

Distribution of the secret across logs, artifacts, and unsafe places must be stopped, but deleting all records without control can destroy the trail showing who viewed the secret, when, and which requests were affected. Preserve **isolated evidence** per the incident procedure before deleting publicly exposed copies.

### 8.4. Fixing only the client side

The system issues a new secret to the partner, yet the verifier still accepts the old secret. An attacker can still sign new requests. Recovery criteria must be proven **on the verification side**, including gateways, services, regions, standby environments, and all direct call paths.

### 8.5. Relying solely on HMAC to investigate identity

HMAC is shared-secret authentication. If the secret is compromised, a valid signature cannot distinguish the legitimate client from an attacker. Investigation requires other telemetry: credential access audits, configuration changes, request metadata, and business history.

### 8.6. Blocking new requests while ignoring in-flight side effects

Changing key status does not automatically stop requests already accepted beforehand. There should be a procedure to identify in-flight commands, jobs, queues, and transactions; consider pausing/canceling per business requirements and preserve traces before intervening.

### 8.7. Revoking in one place and trusting caches will sync themselves

Gateways, sidecars, API servers, and background workers may cache secrets or key policies with different TTLs. One node retaining `ACTIVE` state can become an acceptance point for the exposed key. Check all routes and measure revocation propagation time; design an instant blocking mechanism for emergencies.

## 9. Collecting telemetry without leaking more secrets

During an incident, telemetry must aid reconciliation without spreading credentials. An illustrative internal record:

```json
{
  "event": "hmac_auth_rejected",
  "incidentId": "INC-EXAMPLE-001",
  "tenantId": "tenant-a",
  "clientId": "partner-a",
  "keyId": "key-17",
  "profile": "hmac-sha256-v1",
  "routeTemplate": "POST /v1/payments",
  "reasonCode": "CREDENTIAL_REVOKED",
  "policyRevision": 129,
  "gatewayRegion": "region-1",
  "correlationId": "req-example-001"
}
```

Do not log `sharedSecret`, raw `Authorization`/`X-Signature`, canonical requests containing sensitive data, bodies containing personal data, or full nonces unless strictly necessary. Key IDs, tenant IDs, and request metadata must also follow the organization's data protection policy. If request correlation is needed, use a correlation ID or a digest designed with guessing/linkage risks in mind; a digest is not automatically anonymous.

Metrics to track during and after containment:

- Accept/reject counts by key ID, credential status, route, and region.
- Rate of requests from a revoked key continuing to reach the HMAC verifier.
- Policy propagation latency from registry to each node and percentage of nodes on the new policy revision.
- Attempts using the old key after cutoff, clearly separating `REVOKED` from `SIGNATURE_MISMATCH`.
- Requests that passed authentication before cutoff but completed business processing after cutoff.
- Client recovery rate with the new key, plus clock skew, duplicate nonce, or canonical mismatch errors arising post-rotation.
- Business reconciliation results and list of events requiring further handling.

Detailed rejection reasons belong on internal channels. Public HTTP responses should follow a generic error contract to avoid leaking information about valid keys, revocation status, or policy configuration.

## 10. Post-incident improvements

After containment and recovery are verified, conduct a post-incident review focusing on how the secret could leak and why detection/blocking were not fast enough. Preventive measures typically include:

1. Issue **distinct secrets per client/tenant/purpose**, restrict permissions, and avoid reusing shared secrets across multiple applications. This reduces blast radius when one secret is exposed.
2. Store secrets in a **secret manager** with least-privilege access, auditing, and rotation support; avoid hard-coding, commits, container images, and unprotected config files.
3. Scan repositories/CI artifacts for secrets, limit log retention/access, and automatically redact sensitive values at log emission points.
4. Design the key registry for **fast revoke/suspend**, verify policy updates across gateways/backends/regions, and avoid falling back to old keys.
5. Maintain a clear secret re-issuance channel for clients, canonical request signing documentation, and usable test vectors for emergency rotation.
6. Add integration tests: old **validly signed** key is still rejected, new key succeeds, timestamp/nonce are handled consistently, and no side effects occur when auth fails.
7. Enforce least-privilege authorization, rate limiting, idempotency for state-changing operations, and anomaly monitoring **after HMAC verification succeeds**.
8. Run drills for both a single compromised key and a **system-wide shared key** compromise; test client communications, re-issuance capability, and system-wide blocking time.

### Incident closure criteria

An incident may be considered ready for closure when **there is evidence** for all of the following:

- The suspected compromised credential has been revoked/suspended per policy and no verifier still accepts it.
- Clients/tenants requiring recovery have new credentials and positive tests over real paths succeed.
- Negative tests using **valid signatures of the old secret** fail due to key policy with non-interfering timestamps/nonces.
- Accepted requests within the risk window have been reconciled, or remaining backlog has clear owners and deadlines.
- The exposure source has been eliminated or isolated, evidence is retained per procedure, and secret access permissions have been adjusted.
- Monitoring and regression tests detect accidental re-enabling of the old key.
- Unverifiable gaps, losses, or investigation limits are explicitly documented rather than replaced by claims of "no attack occurred".

## 11. Practice exercises

**Exercise A — Containment runbook.** A partner reports their active secret appeared in CI logs for 48 hours. Identify the key ID, tenant scope, allowed APIs, and verifier paths that must be blocked; design a new secret issuance process and an evidence table proving the old key is rejected at both gateway and backend.

**Exercise B — JUnit and HTTP integration tests.** Building on `SecretCompromiseTest` in section 5, add tests for `SUSPENDED`, `UNKNOWN_KEY`, valid HMAC with wrong tenant, and new key with wrong signature. Then build tests through a Spring MVC `OncePerRequestFilter` or Spring WebFlux `WebFilter` with a current timestamp and fresh nonce; ensure requests with a `REVOKED` key are rejected before any handler or message publisher executes.

**Exercise C — Forgery investigation.** Within a secret exposure window, the system detects requests with valid HMAC, valid timestamp/nonce, but transaction contents differing from normal behavior. Describe the evidence sources to correlate and explain why a valid signature does **not** confirm the request originated from the legitimate client when the shared secret is compromised.

**Self-check questions:** Why can a system that has already issued a new key still be uncontained? Why does replay protection fail to protect when an attacker knows the secret? Why is `VERIFY_ONLY` especially dangerous for a compromised secret? Should a validly signed request lacking permissions be handled at authentication or authorization?

**Key takeaway:** Responding to secret compromise in HMAC request authentication must begin with **revoking the authentication capability of the exposed secret**, followed by issuing a new secret, verifying across all verifiers, and investigating already-accepted requests. Timestamps/nonces, canonical requests, key rotation, proxies/gateways, and authorization are all vital layers, but none replaces invalidating a compromised credential.
