# Credential Compromise

**Credential compromise** is a situation in which a credential or its secret material is exposed, stolen, used without authorization, or credibly suspected of giving **an unauthorized party the ability to use the credential**. In HMAC HTTP request authentication, the most severe incident is usually exposure of the **shared secret** used to compute the tag: anyone holding the secret can generate a valid HMAC tag for a brand-new canonical request without "breaking" the HMAC algorithm.

This lesson belongs to the **Credential lifecycle** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on designing HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, signed headers, and/or body per contract; practicing tag verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

> **Key message:** Once a shared secret is compromised, **a valid HMAC is no longer proof that the legitimate client sent the request**. An attacker can sign fresh requests with current timestamps and unused nonces; therefore, merely lengthening tags, rotating nonces, shortening replay TTLs, or using constant-time comparisons cannot fix it. You must **stop accepting the compromised credential**, issue a new credential over a secure channel, investigate actions already taken, and eliminate the root cause of the leak.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define credential compromise and distinguish **a known key ID**, **a leaked secret**, **a hijacked client**, **a replayed request**, and **a key registry incident**.
2. Explain accurately why HMACs still validate when an attacker possesses the shared secret.
3. Determine the *blast radius* across principal, tenant, audience, permissions, key sharing, and validity windows.
4. Recognize anomaly signals without mistaking HMAC for an intrusion detection mechanism.
5. Design a **detect → contain/revoke → issue replacement credential → verify → investigate → remediate** workflow.
6. Distinguish **routine rotation** from **emergency revocation** after secret leakage; understand why prolonged overlap is dangerous.
7. Test revocation across multiple verifier nodes, gateway caches, key registries, and dependency failures.
8. Write Java 17 code representing credential status, validity windows, key lookups, and rejection of revoked keys.
9. Design unit/integration/chaos tests for compromised keys, rollbacks/failovers, replay, and authorization.
10. Build runbooks, audit/observability telemetry, and secret-exposure minimization policies.

## 2. What Comprises a Credential in HMAC Authentication?

Example client request:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <full-hmac-sha256-tag>

{"paymentId":"P42","amount":125000}
~~~

A trusted registry may map:

~~~text
keyId:         partner-a-k3
principalId:   partner-a-service
tenantId:      tenant-A
audience:      payments-api
algorithm:     HmacSHA256
status:        ACTIVE
notBefore:     2026-01-01T00:00:00Z
notAfter:      2027-01-01T00:00:00Z
secretRef:     secrets/partner-a-k3
allowedScopes: payments:create, payments:read
~~~

This is **illustrative metadata**, not a live credential. Shared secrets must be kept in an appropriate secret store, never appearing in source code, logs, tickets, emails, screenshots, or training materials.

| Component | Is it a secret? | What does exposure or tampering mean? |
| --- | --- | --- |
| **Key ID** | Usually **no**; it is a selector | May expose metadata/partner info, yet insufficient to compute MACs |
| **HMAC shared secret** | **Yes** | Allows generating valid tags for brand-new signed requests |
| **HMAC tag** | Not the underlying secret | Can be used to replay **the exact same request** if conditions remain valid |
| **Signed timestamp** | No | Rejects stale requests per policy, does not stop an attacker holding the secret |
| **Signed nonce** | No | Detects reused nonces, does not stop an attacker generating fresh nonces |
| **Principal/tenant/scope** | Policy metadata | Bounds the credential's permissions and blast radius |
| **`SecretRef`** | Not equivalent to the secret | Can reveal internal paths; requires access control and redaction |
| **Other bearer sessions/tokens** | May be separate credentials | Must be assessed/revoked separately if leaked from the same source |

### 2.1. Knowing the Key ID Is Not Compromise of the HMAC Secret

An attacker knowing `partner-a-k3` **without** knowing secret `k3` cannot compute a MAC for a new canonical request under standard HMAC security assumptions. However, key ID enumeration can assist probing and strain the registry, so limit metadata disclosure and apply appropriate rate limiting.

Conversely, if the secret was copied from an environment variable, config file, CI log, developer laptop, or backup, **never assume the key is safe just because the key ID was kept quiet**.

### 2.2. Symmetric Key Nature and Attribution Limits

HMAC is a **symmetric MAC**: both client and server possess the ability to compute MACs using the shared secret. A tag proves that a party with access to the secret participated in creating it, **without cryptographically distinguishing the legitimate client, an attacker who stole the key, or the verifier itself if the verifier also holds the secret**.

If one secret is shared across multiple clients/instances/partners, attribution accuracy degrades even further. Designs should provision **one dedicated credential per client or trust boundary** to shrink blast radius and enable targeted revocation.

## 3. Threat Model: What Can an Attacker Do?

Assume an attacker obtained the **secret bytes of a credential still accepted by verifiers**, without necessarily controlling the server registry, database, or all network paths.

The attacker can:

- Choose any method/path/query/body permitted within the credential's scope.
- Set the timestamp close to current time.
- Generate fresh nonces.
- Construct a contract-compliant canonical request and compute the full HMAC.
- Send valid signed requests to any service matching the key's audience.
- Repeat business actions via multiple freshly signed requests if business idempotency is absent.
- Exploit **unsigned** headers/URIs/bodies if the verifier/handler consumes them unsafely.
- Keep operating until the key is revoked or policy/validity expires **across every verification path**.

The attacker does **not** automatically gain permissions on every resource: principal/tenant/action authorization must still be enforced. Nor does the attacker gain secrets of other credentials if keys and storage are properly isolated.

### 3.1. HMAC Compromise Does Not Mean the Algorithm Was Broken

There are two distinct scenarios:

1. **Cryptographic break:** an attacker forges a valid MAC without knowing the secret due to a weak primitive/protocol or implementation flaw.
2. **Credential compromise:** an attacker **learned or gained access to the secret**, computing MACs normally.

The second happens even with full 32-byte HMAC-SHA256 tags, flawless canonical requests, and proper constant-time comparisons. Switching SHA-256 to SHA-384 **does not** restore the security of an exposed secret.

### 3.2. Replaying an Old Request vs. Signing a New Request

~~~text
Replay:
  capture R(timestamp=T, nonce=N, tag=S)
  send exact R again
  -> timestamp + nonce store can reject

Compromised secret:
  choose R2(timestamp=T2, nonce=N2, newBody, tag=S2)
  S2 = HMAC(stolenSecret, canonical(R2))
  -> HMAC, freshness, and nonce uniqueness can all PASS
~~~

**This is a fundamental limitation of anti-replay.** Credential compromise cannot be fixed merely by tuning nonces or TTLs.

### 3.3. Consequences of Overly Broad Scope

| Compromised Credential Scope | Potential Impact |
| --- | --- |
| Key dedicated to one webhook consumer | Forged requests targeting that endpoint |
| Key restricted to `orders:read` | Reading data within granted scope if authorization permits |
| Key holding `payments:create` | Creating payments if authorization and business constraints permit |
| Single key shared across multiple services | Larger cross-service blast radius if audience policy/canonicalization is flawed |
| Single secret shared across multiple tenants | Weak tenant isolation, widespread exposure |
| Shared admin/infrastructure key | Impact across multiple systems and resources |
| Registry or secret manager compromised | Potentially compromises bulk keys and metadata; requires broader response |

**Least privilege, per-client keys, and signed audiences** contain the damage when an individual secret leaks.

## 4. Common Sources of Secret Exposure

Not every incident stems from HMAC math. Sources to guard:

1. **Source control:** hardcoded secrets in repositories, commit histories, or sample configs.
2. **CI/CD:** secrets printed in build logs, debug output, cache artifacts, or test reports.
3. **Application logs/traces:** raw `Authorization` headers, environment dumps, stack traces, or request diagnostics accidentally logging secrets.
4. **Runtime configuration:** environment variables, config files, container images, or Kubernetes Secrets/RBAC accessed without authorization.
5. **Developer/partner endpoints:** malware-infected laptops, plaintext credential files, or screenshots/tickets/emails shared out-of-band.
6. **Secret store permissions:** service tokens granted read access to more secrets than needed.
7. **Backups/exports:** backup snapshots, DB dumps, staging copies, or DR environments holding old secrets.
8. **Shared credential distribution:** multiple parties receiving the same secret over channels hard to revoke individually.
9. **Proxy/gateway misconfiguration:** forwarding sensitive details or dumping request headers.
10. **Server/secret manager compromise:** attacker reads secret bytes or gains unauthorized execution of cryptographic operations.
11. **Legacy key retention:** old secrets left verifiable in unbounded rotation overlap windows.
12. **Human operations:** copy-pasting credentials into chat, email, logs, or unauthorized support tools.

### 4.1. Never Use a Secret's Hash as Proof the Secret Is Safe

Storing a secret's hash/fingerprint helps verify two copies match **without printing the secret**, yet a hash does not prove an attacker never copied the secret. If unauthorized access to secret storage is suspected, **changing the secret's encoding (hex ↔ Base64) fixes nothing**.

### 4.2. Capability Modeling, Not Just Data Exfiltration

Sometimes an attacker **cannot read the raw bytes**, yet compromised a service permitted to invoke HSM/KMS HMAC signing. The attacker still holds **request-signing capability** within that credential's scope, which must be treated as a key-usage compromise. Moving a secret from a file into an HSM does not resolve an incident if the attacker can still call the signing API.

## 5. Detecting Compromise: Signals, Evidence, and Limits

An HMAC system has no mathematical test to inspect a tag and declare "forged by an attacker." Detection typically relies on **behavioral anomalies**, infrastructure telemetry, secret-store audits, and partner disclosures.

| Signal Source | Example | Limitation |
| --- | --- | --- |
| API access audit | Key ID appearing from unseen networks/ASNs or unusual endpoints | NAT/proxies/client migrations can be legitimate |
| Request patterns | Traffic spikes, unusual volume of fresh nonces, off-hours access | Legitimate batches/retries/spikes cause false positives |
| Authorization denials | Credential signing bursts of out-of-scope requests | Could be a client bug or probing |
| Secret manager audit | Service account reading unexpected secrets or off-schedule | Sees only logged reads |
| CI/repository scanners | Secret-shaped strings detected in artifacts | False positives and misses some leak channels |
| Endpoint/EDR alerts | Compromised partner/developer workstation | Does not itself prove a specific secret was read |
| External disclosure | Partner reports accidentally pasting credential into a ticket or losing a laptop | Must verify details and assess exposure |
| API business anomalies | New payments outside normal workflows | Could be misuse of valid or stolen credentials |
| Key cache/rotation logs | Old key continues appearing post-revocation | Could reflect cache propagation failure |

### 5.1. Signals Are Not Absolute Proof

An unfamiliar IP or current timestamp **does not confirm** secret theft; a request with a valid HMAC **does not disprove** compromise either. Incident triage must classify:

- **Confirmed:** evidence of secret exposure or unauthorized signing capability.
- **Suspected:** credible risk signals without conclusive proof yet.
- **False positive / benign change:** verified legitimate activity.

For credentials with sensitive scopes, **credible suspicion** may justify triggering emergency revocation per policy rather than waiting for absolute proof.

### 5.2. Key ID and Principal in Telemetry

Every admission decision should capture a correlation ID and record the verified key ID/principal/audience from the registry, without logging raw shared secrets. Investigative telemetry should include:

~~~text
eventTimeUtc
requestId/correlationId
keyId (masked/tokenized if required)
trustedPrincipalId
tenantId and audience
HMAC verification result
key policy status and version
nonce admission result
authorization decision
route/action
source network metadata from trusted edge
business operation ID
~~~

Retain logs under retention/privacy/security policies. Never dump full valid signed requests into logs merely to replay incidents; if forensic evidence is needed, protect it with strict access controls.

## 6. Response Priority: Block Acceptance of New Signatures

An incident runbook must separate **containment** from **service recovery**. While a leaked shared secret stays `ACTIVE`, an attacker can keep issuing fresh, nonce-unique signed requests. Therefore, the top priority is **stopping verifiers from accepting the old key according to incident urgency**.

### 6.1. High-Level Workflow

~~~mermaid
flowchart TD
    A[Detect or suspect compromise] --> B[Assess scope, severity, evidence]
    B --> C[Containment: revoke/disable affected key]
    C --> D[Propagate revocation to all verifiers/gateways]
    D --> E{Old key rejected on every verification path?}
    E -- Not yet --> F[Fail closed / block route / tighten controls]
    F --> D
    E -- Yes --> G[Issue new secret and key ID over trusted channel]
    G --> H[Validate new signed requests and least privilege]
    H --> I[Investigate unauthorized actions, remediate]
    I --> J[Close incident, rotate related keys as needed]
    J --> K[Post-incident review and prevention]
~~~

Generating a new key alone is not containment: **as long as the old key is still accepted**, the attacker can keep using it.

### 6.2. Immediate Questions to Answer

- Did the secret leak, or only the key ID?
- Does evidence show the attacker **read raw secret bytes** or gained access to invoke a signing service?
- Which services/audiences and scopes can the credential reach?
- Is the credential shared across multiple clients, tenants, gateways, or environments?
- Are the registry and secret manager still trustworthy, or were they breached too?
- Do verifiers maintain independent caches? What is the revocation propagation deadline?
- Are there backend routes bypassing the gateway?
- Must **sensitive actions be temporarily blocked** for the principal/resource while revocation completes?
- Are operation IDs/idempotency stores available to trace side effects?
- Which audit records/logs must be preserved and which notifications are required by policy?

### 6.3. Disable/Revoke May Outweigh Availability

Emergency revocation can temporarily break legitimate partner requests. That is an intentional trade-off when stopping an attacker holding the secret. **Keeping an exposed key `ACTIVE` so clients can migrate gracefully** widens the attack window; for high-risk incidents, skip routine rotation overlap.

## 7. Emergency Revocation Differs from Routine Rotation

**Routine key rotation** and **compromise response** share some mechanics yet differ in objective and urgency.

| Criterion | Planned Rotation | Emergency Revocation for Compromise |
| --- | --- | --- |
| Goal | Periodically swap secrets without downtime | Halt use of an exposed credential |
| Old key | May stay `RETIRING` during controlled overlap | Must become `REVOKED`/denied as fast as severity demands |
| Accepting old signed requests | Allowed during overlap | Disallowed under compromised key past effective revoke |
| Rollback | May revert to old key if still safe and allowed | **Never** restore an exposed secret just to fix availability |
| Client rollout | Scheduled via standard delivery channel | Urgent, authenticated channel, with partner verification |
| Monitoring | Migration rate to new key | Old-key attempts, cache lag, anomalous side effects |
| Audit | Rotation schedule and config changes | Incident timeline, evidence, impact, communications |

### 7.1. Credential State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONED
    PROVISIONED --> ACTIVE: activate
    ACTIVE --> RETIRING: planned rotation
    RETIRING --> REVOKED: overlap ends
    ACTIVE --> REVOKED: confirmed/suspected compromise
    RETIRING --> REVOKED: compromise discovered
    ACTIVE --> DISABLED: temporary administrative block
    DISABLED --> ACTIVE: only if secret remains trusted
    REVOKED --> [*]
~~~

This is an illustrative state machine. For a **compromised** key, `REVOKED` must normally be treated as **terminal for that identity**; never provide a UI rollback button flipping it back to `ACTIVE`.

To try a new secret post-incident, issue a **new key ID**. Reusing the old ID creates ambiguity across caches/registries/versions and corrupts forensic audits.

### 7.2. Never Use Signed Timestamps to "Resurrect" a Revoked Key

Dangerous bug:

~~~text
if signedTimestamp < revokedAt:
    accept key even though status == REVOKED
~~~

An attacker holding the secret can craft a brand-new request carrying a timestamp **earlier than `revokedAt`**; as long as it falls within the freshness window, the request bypasses the logic above.

**Recommended policy:** For compromised keys, the verifier checks the **current, server-authoritative revocation status** at admission time. `X-Timestamp` is caller-generated and integrity-protected only by the compromised secret; **it is not proof the request existed prior to revocation**.

If a system needs to honor pre-revocation signed jobs, that requires a separate protocol/forensic trust model (e.g., trusted server receipt timestamps or durable queue admission), never client-signed timestamps alone.

### 7.3. Old Keys Must Be Rejected Despite Valid HMAC Tags

~~~text
keyId=k3 -> registry status REVOKED
tag = HMAC(stolenSecretK3, canonicalRequest)
tag matches -> cryptography correct
authorization decision -> not reached
authentication decision -> reject due to key policy
~~~

Valid HMAC math does not restore usability to a revoked key. The pipeline may check status before computing the MAC to reject early, provided it does not leak key existence/status against policy.

## 8. Revocation Propagation Across Clusters and Gateways

A `REVOKED` row in the database **does not mean** every verifier already rejects that key. With caches and replicas:

~~~mermaid
flowchart LR
    IR[Security response] --> REG[Credential registry REVOKED]
    REG --> A[Verifier A cache]
    REG --> B[Verifier B cache]
    REG --> G[Gateway cache]
    A --> D[Reject k3]
    B --> E[May still accept stale k3]
    G --> F[Policy depends on cache freshness]
~~~

### 8.1. Stale `ACTIVE` Is a Security Bug Outside Policy

Timeline:

~~~text
T0  k3 ACTIVE, shared secret exposed
T1  registry changes k3 -> REVOKED
T2  node A cache refreshes -> REVOKED
T3  node B continues using cached ACTIVE record
T4  attacker signs a new request using stolen secret
T5  node B verifies HMAC -> PASS and admits request
~~~

**Root cause:** revocation was not enforced across all admission paths; the HMAC primitive itself worked as designed.

### 8.2. Mechanisms to Reduce Exposure

Depending on requirements, systems may combine:

- **Authoritative revocation checks** on sensitive requests or tight cache expirations.
- Push invalidation to gateways/backends, with version/revision guards against stale overwrites.
- Monotonic denylist/tombstone: a `REVOKED` ID can never be silently overwritten by an older cached state.
- Global/tenant/key-level **kill switch** enforced before business handlers.
- Cache TTLs and a **maximum revocation propagation SLA**, continuously measured and alerted.
- When status cannot be confirmed after an emergency revocation, **fail closed** on high-risk routes/credentials.
- Block direct backend access so gateway policies cannot be bypassed.
- Govern multi-version verifier rollouts: older code must never misinterpret `REVOKED` as an allowed state.

No asynchronous cache guarantees **instantaneous revocation across all regions** merely because a database write succeeded. Define explicit consistency guarantees and failover behavior.

### 8.3. Prevent Stale Refreshes from Overwriting Revocation

~~~text
T0 Thread A fetches stale ACTIVE record v9
T1 Registry marks REVOKED record v10
T2 Thread B caches REVOKED v10
T3 Thread A completes and overwrites cache with ACTIVE v9
~~~

Use monotonic version checks or fencing so `v9` never overwrites `v10`; a revocation tombstone must never be erased by an untrusted refresh. Tests should deterministically orchestrate this interleaving using barriers/latches.

### 8.4. Multi-Region and Partitions

If region A receives revocation while region B loses registry connectivity, region B should not continue admitting a compromised key from an unbounded `ACTIVE` cache if strict policy applies. Sacrificing availability in B until B reaches trustworthy authority may be necessary.

An atomic replay store in region B **does not solve** stale key status. The two protections are independent.

## 9. Issuing a Replacement Credential After an Incident

After containment, generate and deploy an **independent new secret**, taking care not to push it through the very leak vector that exposed the old one.

### 9.1. Recommended Recovery Steps

1. Pick a **new key ID**, such as `partner-a-k4`, never reusing compromised `k3`.
2. Generate a fresh secret using a **CSPRNG** with adequate entropy (e.g., 256 random bits for HMAC-SHA256); never use timestamps, predictable UUIDs, human passwords, or hashes of the old secret absent an audited KDF design.
3. Store in secret manager/KMS with least-privilege access controls and auditing.
4. Bind principal/tenant/audience/allowed algorithm/scopes and sensible validity, avoiding blindly copying overly broad permissions from the compromised credential.
5. Deliver the secret to the client over a properly designed **authenticated, protected channel**, never pasting into insecure logs/chat/email.
6. Instruct the client to rotate config and remove the old secret from runtimes, CI variables, and other stores; account for old secrets in backups.
7. Run a **low-impact signed test request** confirming `k4` works end-to-end across canonical contract, MAC, timestamp/nonce, gateway, and authorization.
8. Verify `k3` remains **`REVOKED` across all verifiers**, even after the client switched to `k4`.
9. Monitor `k3` attempts and `k4` traffic without logging raw secrets/tags.
10. Update inventory, incident timeline, ownership, and rotation schedule.

### 9.2. Do Not Consider Rotation Complete When the Client Claims It Switched

Client deployments may be updated while the server still holds the old key `ACTIVE`; or the server activated `k4` while a client backup/staging environment still uses `k3`. **Security completion** means `k3` is rejected across all admission paths under the revocation guarantee, not just that `k4` works.

### 9.3. Watch Out for Environments and Copies

If the same secret was shared across dev/staging/prod, assess **all environments**; better yet, never share secrets across environments. If the incident originated from CI, a laptop, or gateway logs, pushing a new secret through that same pipeline can compromise it immediately.

Fix the root cause before or alongside issuing the new key, tightening interim controls until the leak vector is verified closed.

### 9.4. "Rotating a Secret" Differs from "Re-Encoding the Same Secret"

~~~text
hex(secretBytes) -> base64(secretBytes)
encryptThenDecrypt(sameSecretBytes)
rename keyId without changing secretBytes
~~~

None of those produces an independent new key. An attacker still holds the old bytes and can keep computing HMACs if verifiers still accept them. Recovery requires a fresh random secret **and rejecting the old key**.

## 10. Blast Radius and Containment Boundaries

A credential inventory should answer:

~~~text
key ID
credential owner/client
environment
allowed audiences/services
allowed methods/routes/scopes
tenant/resource constraints
algorithm/version
secret storage and access principals
rotation/expiry/revocation owner
servers/gateways that accept this key
last accepted request and audit trail
~~~

### 10.1. Per-Client / Per-Audience Credentials

| Design | Outcome When One Secret Leaks |
| --- | --- |
| One secret shared across 100 partners | Must suspect many principals; hard to revoke just one partner |
| Separate secret per partner | Can isolate the exact affected partner |
| Same secret for orders and payments | Risk of lateral spread across services if policy/canonical audience breaks |
| Dedicated secret per audience | Limits cross-service scope |
| Secret with broad write scopes | Attacker can forge many sensitive actions |
| Least-privilege secret | Bounds actions an attacker can request |
| Missing unique business operation IDs | Hard to distinguish/recover duplicate effects |
| Durable idempotency + audit | Aids forensics and prevents duplicate effects, though does not stop newly signed requests |

### 10.2. Signed Audience and Authorization Limit Damage

A valid HMAC request signed with a stolen `orders-api` key must not be accepted by `payments-api` merely because both use the same algorithm. Bind audience/service inside the canonical request or equivalent key policy, alongside method/route/scope checks.

Even when an attacker holds a tenant A principal's secret, authorization must still deny actions targeting tenant B resources. **Never treat a valid MAC as permission to execute arbitrary requests.**

### 10.3. Rate Limiting, Risk Controls, and Business Constraints

During suspected compromise, you can apply:

- Rate limits keyed by trusted principal/key ID post-authentication (and trusted-edge-validated network metadata).
- Temporary freezes on high-risk actions or out-of-band approval for amounts/commands above thresholds.
- Transaction caps, account allowlists, and validations independent of HMAC.
- API operation status checks and business idempotency for safe retries.
- Circuit breakers / key-level denies for suspicious credentials.

These measures **reduce damage**, yet never substitute for emergency revocation once a shared secret is exposed.

## 11. Impact on Replay Protection and Idempotency

### 11.1. Attackers Can Generate Fresh Timestamps and Nonces

~~~text
CompromisedKey k3 secret leaked
R1 = sign(k3, timestamp=T1, nonce=N1, body=payment-1)
R2 = sign(k3, timestamp=T2, nonce=N2, body=payment-2)

HMAC(R1) -> valid
HMAC(R2) -> valid
timestamp fresh -> valid
nonce new -> valid
~~~

The replay gate only blocks **reusing an already-claimed nonce**, unaware that `N1`/`N2` came from an attacker. Therefore, never cite "low duplicate rate" in anti-replay metrics as proof a credential is uncompromised.

### 11.2. Never Wipe Nonce Entries to "Reset" a Key

When `k3` is revoked, keeping its nonces around as long as when `k3` was `ACTIVE` might seem unnecessary **if all verifiers definitely reject `k3`**; however, deleting them early while revocation is still propagating can reopen a replay window on stale nodes. The clean design is retaining nonces for their full issued TTL and letting key status reject independently.

### 11.3. Idempotency Prevents Duplicate Effects, Not New Attacker Requests

An attacker holding a stolen secret can submit two distinct requests with distinct operation IDs. Idempotency will not treat them as duplicates. The business layer still needs authorization, limits, fraud detection, and incident containment.

When a legitimate client retries the same payment operation using a fresh nonce, the idempotency store prevents double-charging. Hence nonces and idempotency have **two distinct retention periods** solving two distinct problems.

## 12. Auditing, Forensics, and Impact Remediation

After stopping an exposed key, investigation answers **what happened**, not merely "was the key replaced."

### 12.1. Reconstructing the Exposure Window

Key milestones:

~~~text
lastKnownSecureTime
firstPossibleExposureTime
firstSuspiciousUseTime
confirmedDetectionTime
revocationRequestedTime
effectiveRejectTimeAtAllVerifiers
newCredentialActivatedTime
rootCauseRemediatedTime
incidentClosedTime
~~~

If the exact time the secret was read is unknown, never assume all requests before the first visibly suspicious request were safe. Use log retention, secret store audits, deployment history, and endpoint evidence to bound the impact window; explicitly document uncertainty.

### 12.2. Identifying Unauthorized Operations

- List all requests bearing the compromised key ID inside the risk window.
- Join correlation ID, principal, route, resource, tenant, request verdict, and business operation ID.
- Reconcile against the legitimate partner/client if a trusted verification channel exists.
- Review operations impacting money, permissions, data, webhooks, and downstream events.
- Separate rejected, accepted, committed, retried, and ambiguous-timeout requests.
- Cross-check durable business records rather than relying solely on access logs.
- Plan refunds/rollbacks/notifications per policy and applicable obligations.

### 12.3. HMAC Cannot Attribute Who Signed a Request Post-Compromise

Once a shared secret leaks, a valid tag inside the exposure window **cannot cryptographically distinguish the legitimate client from the attacker**. Rely on network logs, user approvals, transaction records, issuer audits, immutable evidence, and independent signals.

If a secret was shared across multiple parties, attribution ambiguity is an **architectural property**, not something fixable retroactively.

### 12.4. Evidence Handling

Preserve logs and forensic evidence per incident procedures, restrict readership, and avoid moving raw credentials uncontrollably. To verify whether a secret appeared in an artifact, use secure scanning workflows rather than pasting the secret into chat or reports. Ensure config changes and rotations are audited with timestamps and actors.

## 13. Java 17: Credential Status and Policy Under Compromise

To write reproducible tests, separate **lifecycle policy** from HTTP parsing and crypto primitives. The example below uses Java 17 and dummy test secrets; production may separate registry metadata from KMS/HSM while preserving identical semantics.

### 13.1. Credential States

~~~java
public enum KeyStatus {
    PROVISIONED,
    ACTIVE,
    RETIRING,
    DISABLED,
    REVOKED
}
~~~

Lesson policy rules:

- `ACTIVE`: eligible to verify within validity window if audience and algorithm match.
- `RETIRING`: verifies only during overlap with explicit `verifyUntil`; strictly for rotation **with no signs of compromise**.
- `REVOKED`: **never verifies successfully**, even if signed timestamp precedes `revokedAt`.
- `DISABLED`: does not verify until trusted policy permits transition; never auto-re-enable an exposed credential.
- `PROVISIONED`: not yet active.
- Expired credentials remain rejected even if status says `ACTIVE`.

### 13.2. Illustrative Record with Defensive Copying

~~~java
import java.time.Instant;
import java.util.Objects;

public record CredentialRecord(
        String keyId,
        String principalId,
        String audience,
        KeyStatus status,
        Instant notBefore,
        Instant notAfter,
        Instant verifyUntil,
        Instant revokedAt,
        long revision,
        byte[] secretBytes) {

    public CredentialRecord {
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(principalId);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(status);
        Objects.requireNonNull(notBefore);
        Objects.requireNonNull(notAfter);
        Objects.requireNonNull(secretBytes);

        if (!notBefore.isBefore(notAfter)
                || revision < 0
                || secretBytes.length == 0) {
            throw new IllegalArgumentException("Invalid record");
        }
        secretBytes = secretBytes.clone();
    }

    @Override
    public byte[] secretBytes() {
        return secretBytes.clone();
    }
}
~~~

**Example limitations:** holding `byte[]` in a record suits tests/simple apps only; production should use secret managers and crypto services to minimize in-memory secret copies. Never log records via `toString()` or expose records in error responses. Defensive copying does not eliminate secrets residing in heap dumps.

### 13.3. Verification Policy Against Current Server Clock

~~~java
import java.time.Instant;

public final class CredentialPolicyV1 {
    private CredentialPolicyV1() {}

    public static boolean canVerifyAt(
            CredentialRecord credential,
            String expectedAudience,
            Instant serverNow) {

        if (credential == null || serverNow == null
                || !"payments-api".equals(expectedAudience)
                || !expectedAudience.equals(credential.audience())
                || serverNow.isBefore(credential.notBefore())
                || !serverNow.isBefore(credential.notAfter())) {
            return false;
        }

        return switch (credential.status()) {
            case ACTIVE -> true;
            case RETIRING -> credential.verifyUntil() != null
                    && serverNow.isBefore(credential.verifyUntil());
            case PROVISIONED, DISABLED, REVOKED -> false;
        };
    }
}
~~~

Crucial detail: `canVerifyAt` **does not accept `signedTimestamp` to decide status**. Because an attacker holding a compromised secret can forge a valid HMAC with any timestamp inside the freshness window, `signedTimestamp < revokedAt` is no proof the request predates the leak.

In production, `expectedAudience` comes from service route/registry configuration, never arbitrarily from clients. Algorithm policy must also come from the server-side key record/version; the verifier in the next section pins `HmacSHA256`.

### 13.4. Storing Trustworthy Revocation Information

A revocation event requires at minimum:

~~~text
credentialId
newStatus = REVOKED
revision = previousRevision + 1
effectiveAt = server-authoritative time
actor = incident response or authorized security service
reasonCode = COMPROMISED / SUSPECTED / POLICY
incidentId
changeAuditId
~~~

Do not include `revocationReason` in HMAC requests or public HTTP responses. Across replicated caches, `revision` prevents stale records from overwriting newer ones. However, revision **does not synchronize** network-partitioned nodes by itself; separate propagation guarantees and fail-closed handling are needed.

## 14. Java 17: Strict Key Lookup and HMAC Verifier

### 14.1. Key ID Format and Registry Contract

~~~java
import java.util.Optional;
import java.util.regex.Pattern;

public interface CredentialRegistry {
    /**
     * Exact lookup. Empty is returned ONLY when the trusted source confirms
     * no credential exists; outage/timeout must throw an exception.
     */
    Optional<CredentialRecord> findExact(String keyId)
            throws RegistryUnavailableException;
}
~~~

~~~java
public final class RegistryUnavailableException
        extends RuntimeException {
    public RegistryUnavailableException(String message) {
        super(message);
    }
}
~~~

~~~java
import java.util.regex.Pattern;

public final class KeyIdV1 {
    private static final Pattern VALID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private KeyIdV1() {}

    public static String requireValid(String keyId) {
        if (keyId == null || !VALID.matcher(keyId).matches()) {
            throw new IllegalArgumentException("Invalid key ID");
        }
        // Never trim, lowercase, percent-decode, or alias fallback.
        return keyId;
    }
}
~~~

Before invoking the registry, the HTTP edge must identify **exactly one key ID source** from the defined header/`Authorization` scheme, rejecting case-insensitive duplicate field names. If a gateway merges or drops duplicates, the backend cannot easily recover evidence; raw ingress tests are mandatory.

### 14.2. Internal Outcomes of the MAC Verifier

~~~java
public enum MacOutcome {
    INVALID_KEY_ID,
    UNKNOWN_KEY,
    KEY_NOT_ALLOWED,
    LOOKUP_UNAVAILABLE,
    INVALID_TAG,
    MAC_MISMATCH,
    MAC_VALID
}
~~~

These statuses are **internal outcomes** for tests/metrics. External APIs may map them to a generic authentication failure to prevent key enumeration; never expose key status, `secretRef`, or expected tags.

### 14.3. Java Verifier Checking Key Status Before HMAC

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CompromiseAwareMacVerifierV1 {
    private final CredentialRegistry registry;
    private final Clock clock;

    public CompromiseAwareMacVerifierV1(
            CredentialRegistry registry, Clock clock) {
        this.registry = registry;
        this.clock = clock;
    }

    /**
     * PRECONDITION:
     * - HTTP parser rejected duplicate/ambiguous signed headers.
     * - canonicalBytes were rebuilt by trusted verifier from HTTP request.
     * - keyId, timestamp, nonce, audience are all bound inside signed bytes.
     * - presentedTag is the strictly decoded full HMAC-SHA256 tag (32 bytes).
     *
     * This helper checks key policy + HMAC ONLY; it does not handle anti-replay,
     * create a principal, or authorize business actions.
     */
    public MacOutcome verify(
            String rawKeyId,
            byte[] canonicalBytes,
            byte[] presentedTag) {

        final String keyId;
        try {
            keyId = KeyIdV1.requireValid(rawKeyId);
        } catch (IllegalArgumentException invalid) {
            return MacOutcome.INVALID_KEY_ID;
        }

        if (canonicalBytes == null || presentedTag == null
                || presentedTag.length != 32) {
            return MacOutcome.INVALID_TAG;
        }

        final Optional<CredentialRecord> found;
        try {
            found = registry.findExact(keyId);
        } catch (RegistryUnavailableException unavailable) {
            return MacOutcome.LOOKUP_UNAVAILABLE;
        }

        if (found.isEmpty()) {
            return MacOutcome.UNKNOWN_KEY;
        }

        CredentialRecord record = found.get();
        if (!record.keyId().equals(keyId)
                || !CredentialPolicyV1.canVerifyAt(
                    record, "payments-api", clock.instant())) {
            return MacOutcome.KEY_NOT_ALLOWED;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                    record.secretBytes(), "HmacSHA256"));
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException cryptoError) {
            // Never accept requests when crypto backend/config fails.
            return MacOutcome.LOOKUP_UNAVAILABLE;
        }

        return MessageDigest.isEqual(expected, presentedTag)
                ? MacOutcome.MAC_VALID
                : MacOutcome.MAC_MISMATCH;
    }
}
~~~

**Keep the example's scope in mind:** `MAC_VALID` does not mean the request may proceed. Freshness, atomic nonce claiming, and authorization must follow. The method assumes `canonicalBytes` was constructed by a trusted canonicalizer binding the **exact key ID**. If callers send a raw canonical string for the server to verify verbatim, attackers control what is verified and break the signing boundary.

### 14.4. Revocation Must Defeat the MAC

Suppose an attacker holds `k3`'s test secret and generates a valid tag for a new request. If the registry returns `k3` with `status=REVOKED`, `verify` returns `KEY_NOT_ALLOWED` **without even evaluating the tag**. That is proper policy enforcement, not an HMAC false negative.

### 14.5. Important Limitation: Stale Registry State

The helper can only decide based on **the record returned by the registry adapter**. If the adapter returns a stale `ACTIVE` record after central revocation, the MAC check can still pass.

Production therefore requires authoritative revocation sources, cache invalidation/consistency policies, failure handling, and integration tests. Helper unit tests alone **do not** prove all nodes have observed revocation.

### 14.6. Fail Closed Without Hiding Outages

`LOOKUP_UNAVAILABLE` must never emit a principal or invoke business handlers. Production should further separate `CRYPTO_UNAVAILABLE`, `SECRET_UNAVAILABLE`, and `REVOCATION_STATE_UNCERTAIN` in internal telemetry; never use those states to accept requests.

## 15. Java 17: Generating a Replacement Secret After Compromise

A small helper to generate **new key material**, not a production distribution system:

~~~java
import java.security.SecureRandom;
import java.util.Arrays;

public final class NewHmacSecretGenerator {
    private static final int SECRET_BYTES = 32;
    private final SecureRandom random = new SecureRandom();

    public byte[] newSecret() {
        byte[] value = new byte[SECRET_BYTES];
        random.nextBytes(value);
        return value;
    }

    public static void clearTemporaryCopy(byte[] secret) {
        if (secret != null) {
            Arrays.fill(secret, (byte) 0);
        }
    }
}
~~~

32 CSPRNG bytes is **an illustrative choice** fitting HMAC-SHA256, not the sole permissible HMAC length. Never derive a new secret by incrementing a counter, concatenating the key ID, or hashing the stolen secret and assuming safety.

**Production warning:** Returning `byte[]` still places the secret in memory, whose lifetime the caller must manage. Zeroing an array does not guarantee every copy, garbage-collected object, or heap dump is wiped. Where HSM/KMS supports generating and using secrets inside an export-restricted boundary, consider that option. Never print secrets even in test output or incident reports.

### 15.1. Avoid "Rolling Back" to an Exposed Secret

If deploying `k4` hits a canonicalization bug, **never re-activate `REVOKED` `k3`**. Fix the contract, client rollout, or issue yet another fresh credential. Traffic rollback may fall back only to a credential **still assessed as safe** if pre-planned, never to a compromised secret.

## 16. Full Security Pipeline

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant E as Edge Gateway
    participant V as HMAC Verifier
    participant K as Key Registry
    participant N as Replay Store
    participant A as Application

    C->>E: Request with key ID, timestamp, nonce, tag
    E->>E: Strict HTTP parsing, duplicates and size limits
    E->>V: Signed HTTP semantics under contract
    V->>K: Exact key lookup, current status and audience
    K-->>V: Active policy record / revoked / unavailable
    V->>V: Rebuild canonical bytes and verify HMAC
    V->>V: Check signed timestamp freshness
    V->>N: Atomic nonce admission after valid MAC
    N-->>V: New / replay / unavailable
    V->>A: Trusted principal only when admitted
    A->>A: Authorize action/resource/tenant
    A->>A: Idempotency and transaction
~~~

### 16.1. Compromised Keys Must Be Blocked Before Business Logic

After emergency revocation, a request signed with `k3` must be rejected **regardless of whether**:

- `k3`'s secret computes a valid HMAC.
- The timestamp is new or older yet fresh.
- The nonce has never been seen.
- The client targets a different path.
- The gateway translates HTTP/2 → HTTP/1.1.
- The key ID sits in `Authorization` or a separate contract header.
- The client self-asserts a trusted principal.
- Another pod missed invalidation (that pod must honor propagation/fail-closed guarantees).

### 16.2. Separate Key Verification from Authorization

Even with a fresh key `k4` and valid MAC, if tenant A's principal calls an action on tenant B, authorization must deny. Conversely, business-policy privileges must never bypass key revocation: a compromised key must never be "allowed through because of an admin role."

### 16.3. Signed Timestamps Do Not Prove When a Request Was Created

Once a secret leaks, an attacker can sign any timestamp that passes freshness. Thus, checking whether a key is revoked must rely on **trusted server state at admission time**, not merely comparing `signedTimestamp` against `revokedAt`.

## 17. JUnit 5: Compromised Keys Must Reject Even with Valid Tags

The test suite below illustrates JUnit Jupiter tests for `CredentialPolicyV1` and `CompromiseAwareMacVerifierV1`. Each public Java class/enum/record should sit in its own matching Java file when run in a project. All secrets are **test fixtures**, never production secrets.

### 17.1. Fake Registry Strictly for Logic Testing

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeCredentialRegistry implements CredentialRegistry {
    private final Map<String, CredentialRecord> records =
            new ConcurrentHashMap<>();
    private volatile boolean unavailable;

    public void put(CredentialRecord record) {
        records.put(record.keyId(), record);
    }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    @Override
    public Optional<CredentialRecord> findExact(String keyId) {
        if (unavailable) {
            throw new RegistryUnavailableException(
                    "Test registry unavailable");
        }
        return Optional.ofNullable(records.get(keyId));
    }
}
~~~

The fake does not simulate cache invalidation, replication, credential revisions, or HSMs. It strictly supports testing policy/cryptographic logic within one process.

### 17.2. Unit Tests for Key State and Time Boundaries

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import org.junit.jupiter.api.Test;

public final class CredentialPolicyV1Test {
    private static final Instant START =
            Instant.parse("2026-06-01T00:00:00Z");
    private static final Instant END =
            Instant.parse("2026-07-01T00:00:00Z");

    private static CredentialRecord record(
            KeyStatus status, Instant verifyUntil) {

        return new CredentialRecord(
                "partner-a-k3",
                "partner-a-service",
                "payments-api",
                status,
                START,
                END,
                verifyUntil,
                START.plusSeconds(3600),
                5L,
                "test-secret-only".getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void revokedIsDeniedEvenWhenTimestampWouldBeFresh() {
        Instant serverNow = START.plusSeconds(3601);
        assertFalse(CredentialPolicyV1.canVerifyAt(
                record(KeyStatus.REVOKED, null),
                "payments-api", serverNow));
    }

    @Test
    void disabledAndProvisionedCannotVerify() {
        Instant serverNow = START.plusSeconds(30);
        assertFalse(CredentialPolicyV1.canVerifyAt(
                record(KeyStatus.DISABLED, null),
                "payments-api", serverNow));
        assertFalse(CredentialPolicyV1.canVerifyAt(
                record(KeyStatus.PROVISIONED, null),
                "payments-api", serverNow));
    }

    @Test
    void activeHasInclusiveStartExclusiveEnd() {
        CredentialRecord active = record(KeyStatus.ACTIVE, null);

        assertFalse(CredentialPolicyV1.canVerifyAt(
                active, "payments-api", START.minusNanos(1)));
        assertTrue(CredentialPolicyV1.canVerifyAt(
                active, "payments-api", START));
        assertTrue(CredentialPolicyV1.canVerifyAt(
                active, "payments-api", END.minusNanos(1)));
        assertFalse(CredentialPolicyV1.canVerifyAt(
                active, "payments-api", END));
    }

    @Test
    void retiringRequiresOverlapCutoff() {
        Instant cutoff = START.plusSeconds(120);
        CredentialRecord retiring =
                record(KeyStatus.RETIRING, cutoff);

        assertTrue(CredentialPolicyV1.canVerifyAt(
                retiring, "payments-api", cutoff.minusNanos(1)));
        assertFalse(CredentialPolicyV1.canVerifyAt(
                retiring, "payments-api", cutoff));
        assertFalse(CredentialPolicyV1.canVerifyAt(
                record(KeyStatus.RETIRING, null),
                "payments-api", START.plusSeconds(20)));
    }

    @Test
    void wrongAudienceFailsDespiteActiveKey() {
        assertFalse(CredentialPolicyV1.canVerifyAt(
                record(KeyStatus.ACTIVE, null),
                "orders-api", START.plusSeconds(20)));
    }
}
~~~

### 17.3. Realistic Test: Signed Timestamp Before Revocation, Valid MAC

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

public final class CompromiseAwareMacVerifierV1Test {
    private static final Instant NOW =
            Instant.parse("2026-06-15T12:00:00Z");

    private static final byte[] TEST_SECRET =
            "fixture-hmac-key-not-for-production"
                    .getBytes(StandardCharsets.US_ASCII);

    private static byte[] signedBytes(
            String keyId, Instant timestamp) {

        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                "POST",
                "/v1/payments",
                "",
                "audience:payments-api",
                "key-id:" + keyId,
                "timestamp:" + timestamp.getEpochSecond(),
                "nonce:6bfb21974a08417199273b09ca49a3ec",
                "body-sha256:3a6eb0790f39ac87c94f3856b2dd2c5d"
                    + "110e6811602261a9a923d3bb23adc8b7");

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(byte[] canonical)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_SECRET, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    private static CredentialRecord record(
            String keyId, KeyStatus status) {

        return new CredentialRecord(
                keyId,
                "partner-a-service",
                "payments-api",
                status,
                NOW.minusSeconds(86400),
                NOW.plusSeconds(86400),
                null,
                NOW.minusSeconds(10),
                10L,
                TEST_SECRET);
    }

    @Test
    void stolenKeyCannotBeReplayedByBackdatingTimestamp()
            throws Exception {

        Instant clientSignedTs = NOW.minusSeconds(20);
        // Client timestamp precedes revokedAt=NOW-10;
        // in practice an attacker holding the secret can pick it freely.
        byte[] canonical = signedBytes(
                "partner-a-k3", clientSignedTs);
        byte[] validMac = sign(canonical);

        FakeCredentialRegistry registry = new FakeCredentialRegistry();
        registry.put(record("partner-a-k3", KeyStatus.REVOKED));

        var verifier = new CompromiseAwareMacVerifierV1(
                registry, Clock.fixed(NOW, ZoneOffset.UTC));

        assertEquals(MacOutcome.KEY_NOT_ALLOWED,
                verifier.verify(
                    "partner-a-k3", canonical, validMac));
    }

    @Test
    void activeTestKeyCanPassMacButNeedsReplayAndAuthz()
            throws Exception {

        byte[] canonical = signedBytes(
                "partner-a-k4", NOW.minusSeconds(1));
        byte[] validMac = sign(canonical);

        FakeCredentialRegistry registry = new FakeCredentialRegistry();
        registry.put(record("partner-a-k4", KeyStatus.ACTIVE));

        var verifier = new CompromiseAwareMacVerifierV1(
                registry, Clock.fixed(NOW, ZoneOffset.UTC));

        assertEquals(MacOutcome.MAC_VALID,
                verifier.verify(
                    "partner-a-k4", canonical, validMac));
        // MAC_VALID is not yet an authenticated business request.
        // Middleware still needs timestamp, nonce store, and authz.
    }

    @Test
    void unknownKeyDoesNotFallBackToCompromisedSecret()
            throws Exception {

        byte[] canonical = signedBytes(
                "partner-a-k999", NOW);
        byte[] validForStolenSecret = sign(canonical);

        FakeCredentialRegistry registry = new FakeCredentialRegistry();
        registry.put(record("partner-a-k3", KeyStatus.ACTIVE));

        var verifier = new CompromiseAwareMacVerifierV1(
                registry, Clock.fixed(NOW, ZoneOffset.UTC));

        assertEquals(MacOutcome.UNKNOWN_KEY,
                verifier.verify(
                    "partner-a-k999",
                    canonical, validForStolenSecret));
    }

    @Test
    void registryOutageDoesNotAllowMac() throws Exception {
        byte[] canonical = signedBytes("partner-a-k4", NOW);
        byte[] validMac = sign(canonical);

        FakeCredentialRegistry registry = new FakeCredentialRegistry();
        registry.setUnavailable(true);

        var verifier = new CompromiseAwareMacVerifierV1(
                registry, Clock.fixed(NOW, ZoneOffset.UTC));

        assertEquals(MacOutcome.LOOKUP_UNAVAILABLE,
                verifier.verify("partner-a-k4", canonical, validMac));
    }

    @Test
    void changingKeyIdWithoutResigningFails()
            throws Exception {

        byte[] signedForK3 = signedBytes(
                "partner-a-k3", NOW);
        byte[] signedMac = sign(signedForK3);

        FakeCredentialRegistry registry = new FakeCredentialRegistry();
        registry.put(record("partner-a-k4", KeyStatus.ACTIVE));

        var verifier = new CompromiseAwareMacVerifierV1(
                registry, Clock.fixed(NOW, ZoneOffset.UTC));

        assertEquals(MacOutcome.MAC_MISMATCH,
                verifier.verify(
                    "partner-a-k4",
                    signedBytes("partner-a-k4", NOW),
                    signedMac));
    }
}
~~~

**Testing note:** `signedBytes` is a minimal fixture with a fixed digest; it **does not replace** a production canonicalizer and does not prove body digest correctness. RFC 4231 known-answer vectors can verify the HMAC primitive separately, while e2e tests must generate signatures from real raw HTTP requests/bodies.

### 17.4. Particularly Valuable Assertions

- `k3` is `REVOKED` + tag computed accurately with secret `k3` → **reject**.
- `k3` is `REVOKED` + client-signed timestamp prior to revocation → **reject**.
- Unknown ID `k999` with tag signed by an existing secret → **reject**, no fallback.
- New key `k4` `ACTIVE` yet tag computed with `k3` → **MAC mismatch**.
- Registry/KMS timeout → **fail closed**; emit no principal and claim no nonce.
- `RETIRING` permitted during overlap **only when the key shows no signs of compromise**.
- Newer key record with higher revision is never overwritten by a stale cache fetch.
- Key status is checked at **server admission time**; never use signed timestamps to restore old state.

## 18. Distributed System Testing After Emergency Revocation

A unit test on a single node does not prove **all nodes** stopped accepting the key.

### 18.1. Multi-Node Scenario

~~~text
Setup:
  k3 ACTIVE on registry
  gateway G, verifier nodes A/B/C all accept k3
  k4 new key pending

T0:
  generate valid signed request using test secret k3
  assert accepted before revocation in test environment

T1:
  mark k3 REVOKED, increment credential revision

T2:
  send fresh signed requests with new nonce under k3
  through G->A, G->B, G->C and allowed regions

Expected:
  all paths reject under declared revocation propagation guarantee

T3:
  activate k4, sign with independent new secret

Expected:
  k4 passes HMAC/policy and still enforces authorization and replay
  k3 remains REVOKED, even when k4 traffic has problems
~~~

**Never test using real secrets/payments** without explicit authorized testing scope; use fixtures and controlled test environments or synthetic traffic.

### 18.2. Race and Cache Versions

Test using barriers/latches:

~~~text
Worker A fetches credential k3 version 9 (ACTIVE), pauses
Security service revokes k3, stores version 10 (REVOKED)
Worker B refreshes cache with version 10
Worker A resumes with old version 9

Expected:
  stale version 9 must NOT overwrite version 10
~~~

If an implementation lacks version fencing and relies solely on TTL, document the maximum revocation lag and the window in which a node may still accept; never claim immediate revocation.

### 18.3. Registry Outage Right During Revocation

~~~text
Registry:
  k3 -> REVOKED

Verifier B:
  has stale ACTIVE in cache
  cannot reach registry due to partition

Required result for strict emergency policy:
  reject k3 or suspend admission until state trustworthy
~~~

An availability-first design might keep accepting from stale caches, yet **must treat that as a significant security limitation**, not an implementation of immediate revocation.

### 18.4. Gateway Bypass and Double Verification

If the gateway rejects `k3` yet a backend endpoint is directly reachable and still accepts `k3`, containment is incomplete. Test public ingress, internal routing, failover/secondary hostnames, and backend direct-access protections.

If the gateway already claimed the nonce and the backend re-claims the same namespace, legitimate `k4` requests will fail with false replay rejections. Assign a single owner for replay admission; this concern is orthogonal to emergency revocation.

### 18.5. Key Revocation Must Also Apply to Open Connections

HMAC normally authenticates per HTTP request; if a client keeps a keep-alive or HTTP/2 connection open past revocation, **every new request** must still undergo key status enforcement. Never skip credential checks on subsequent requests simply because the connection/TLS handshake succeeded earlier.

If the system previously issued bearer tokens/sessions from an HMAC-signed request, evaluate **revoking those derived credentials** as part of incident scope; revoking the HMAC key does not automatically purge already-issued sessions/tokens.

## 19. Credential Compromise Test Matrix

Tests must isolate **cryptographic correctness** from **credential policy**, **operational containment**, and **business impact**. A completely bug-free HMAC implementation still fails when the secret leaks.

### 19.1. Key Status and Secret Pairing

| Group | Scenario | Expected Outcome |
| --- | --- | --- |
| Happy path | `k4` `ACTIVE`, new secret, right audience | Passes MAC, proceeds to replay/authz |
| Compromise | `k3` `REVOKED`, tag validly computed under stolen secret `k3` | **Reject** |
| Compromise | `k3` `REVOKED`, signed timestamp prior to `revokedAt` | **Reject** |
| Compromise | `k3` `REVOKED`, brand-new unused nonce | **Reject** |
| Compromise | `k3` `REVOKED`, full 32-byte HMAC tag valid | **Reject** |
| Compromise | `k3` `REVOKED`, request routed through secondary gateway | **Reject** |
| Compromise | `k3` temporarily disabled under incident policy | **Reject** |
| Identity | `K4` key ID paired with signature computed using `k3` | MAC mismatch |
| Identity | Unknown ID `k999` with signature from `k3` | Reject, no fallback |
| Identity | Key ID altered in casing or containing invalid characters | Exact-match reject/invalid |
| Identity | Duplicate `X-Key-Id`/`Authorization` | Reject HTTP ambiguity |
| Lifecycle | `PROVISIONED` not yet activated | Reject |
| Lifecycle | `ACTIVE` before `notBefore` | Reject |
| Lifecycle | `ACTIVE` at `notAfter`, exclusive boundary | Reject |
| Lifecycle | `RETIRING` past `verifyUntil` | Reject |
| Lifecycle | `RETIRING` yet suspected compromised | Emergency revoke, reject |
| Lifecycle | Rollback tries to re-activate compromised `k3` | Denied by policy |
| Audience | `k4` orders key used to sign payments | Reject |
| Algorithm | Client declares downgraded algorithm | Does not override server policy |
| Scope | Least-privilege `k4` calls out-of-scope route | Authorization reject |

### 19.2. Timestamp, Nonce, and Request Signing

| Test | Scenario | Expected |
| --- | --- | --- |
| Replay | Same signed request `R` re-sent | Nonce store rejects if `k` unrevoked |
| Compromise | New signature, fresh timestamp, new nonce on revoked key | Reject by key status |
| Forged timestamp | Attacker sets `T` prior to `revokedAt` yet within freshness | Still reject |
| MAC tampering | Modify body/path/signed header while keeping tag | MAC mismatch |
| Nonce tampering | Modify nonce while keeping tag | MAC mismatch |
| Timestamp too old | Exceeds `maxPastAge` | Reject |
| Timestamp too future | Exceeds `futureSkew` | Reject |
| Nonce claim timing | Request has bad MAC / `REVOKED` key | Never record nonce for unauthenticated request |
| Replay store outage | Valid MAC yet claim uncertain | Fail closed on sensitive APIs |
| Nonce retention | TTL shorter than freshness acceptance window | Negative test catches replay gap |
| Business duplicate | Same `paymentId` across two valid fresh nonces | Idempotency prevents duplicate effect |

### 19.3. Registry, Caches, and Multi-Node

| Test | Failure Mode | Expected |
| --- | --- | --- |
| Registry unavailable | No authoritative status | Never fail open |
| Secret manager unavailable | Cannot fetch `k4` secret | Never fall back to `k3`/default |
| Stale `ACTIVE` cache | `k3` centrally `REVOKED` | Node must not accept beyond guarantee |
| Cache refresh race | `v9` `ACTIVE` arrives after `v10` `REVOKED` | `v9` never overwrites `v10` |
| Negative cache | Newly provisioned `k4` cached as missing | Meets SLA/invalidation |
| Multi-node | A/B/C hold differing cached statuses | Meets published revocation deadline |
| Multi-region | Region A revoked, B partitioned | Strict policy denies in B |
| Gateway bypass | Direct backend route | Must not accept compromised `k3` |
| HTTP/2 connection reuse | New request after revoke over same connection | Reject `k3` |
| Rolling verifier deploy | Older version unaware of `REVOKED` | Must not keep admitting |
| Failover/rollback | Promoted replica uses stale snapshot | Must not resurrect revoked key |
| CI secret leak | Issuing `k4` through unpatched leak channel | Test distribution controls |
| Production telemetry | Post-revocation `k3` attempts | Alerts and timestamped audits |

### 19.4. Investigation and Recovery

| Test / Tabletop | Question to Prove |
| --- | --- |
| Incident runbook | Are owners assigned for revocation decisions and evidence handling? |
| Key inventory | Can we find every service/audience/client using secret `k3`? |
| Containment | Is `effectiveReject` confirmed across all admission paths? |
| New secret | Generated independently via CSPRNG and delivered via authenticated channel? |
| Consumer rollout | Does `k4` work while `k3` stays rejected? |
| Authorization | Did stolen key stay bounded by principal/tenant scopes? |
| Business reconciliation | Can we trace side effects, idempotency records, and operation states? |
| Logging | Are shared secrets, signatures, and sensitive raw bodies absent from logs? |
| Notification | Are internal policies and applicable external notification processes covered? |
| Closure | Was the leak root cause fixed and copies/backups assessed? |

## 20. Practical Runbook: An Exposed HMAC Secret

This runbook is a **template for authorized environments**, not a replacement for your organization's formal incident response process.

### Phase 1 — Triage

1. Record notification time, reporter source, and credential ID.
2. Determine evidence type: raw secret bytes exposed, unauthorized signing API access, or key ID only.
3. Query the trusted credential registry and owner to identify principal, audience, tenant, scopes, and active services/environments.
4. Assess the sensitivity of actions signable with the key.
5. Classify confirmed/suspected and emergency containment severity.
6. Preserve necessary evidence without replicating secrets into insecure logs/chats.

### Phase 2 — Containment

1. Mark the compromised key ID `REVOKED` or apply an emergency deny via the approved control plane.
2. Ensure the deny defeats stale `ACTIVE` caches with zero fallback secrets.
3. If revocation hasn't propagated everywhere, temporarily restrict key-level routes/tenants or high-risk actions per risk policy.
4. Audit gateways, direct backend access, secondary ingresses, and all regions.
5. Monitor old-key requests and measure **effective reject time**.
6. Never re-enable the compromised key to ease client errors.

### Phase 3 — Recovery

1. Generate a new key ID and independent new secret with a CSPRNG.
2. Attach accurate principal/audience/algorithm and review least-privilege scopes.
3. Deliver the new key over an authenticated secret-delivery workflow.
4. Partner/client rotates the secret across all relevant runtimes and environments.
5. Run signed smoke tests: valid `k4` verifies, `k3` rejects.
6. Confirm timestamp/nonce, replay store, and authorization remain operational.
7. If any service still accepts `k3`, containment is not finished.

### Phase 4 — Investigation and Remediation

1. Build the timeline of exposure, suspicious usage, revocation request/effect, and `k4` activation.
2. Audit secret managers, repositories/CI, gateway logs, endpoint access, and backups.
3. Reconcile accepted requests against business commits, operation IDs, and audit trails.
4. Identify unauthorized side effects and execute reconciliation/compensation per policy.
5. Fix the root cause: permissions, logging, secret distribution, or overly broad key sharing.
6. Assess whether **other credentials** require rotation if the registry/KMS/CI breach spanned more than one key.
7. Prepare stakeholder notifications per applicable rules.

### Phase 5 — Closure

1. Finalize the incident report: evidence, actions, blast radius, uncertainty, and lessons learned.
2. Verify `k3` stays rejected across failovers/rollbacks.
3. Update runbooks, tests, monitoring, owners, and rotation schedules.
4. Conduct periodic tabletop drills using **test secrets** rather than real ones.
5. Explicitly document remaining limitations, e.g., revocation propagation delay cannot literally be zero.

## 21. Real-World Scenario: Payments API and Compromised Key

A partner calls `payments-api` with HMAC key `partner-a-k3`. The key was stored in their CI/CD and accidentally surfaced in a diagnostic artifact. Signals indicate an unauthorized party downloaded that artifact.

### 21.1. Illustrative Timeline

~~~text
T0  K3 ACTIVE, permission payments:create.
T1  CI artifact contains copied secret for k3.
T2  Unknown actor downloads artifact.
T3  Actor signs POST /v1/payments with timestamp NOW, nonce NEW.
T4  Gateway verifies HMAC successfully.
T5  Replay store sees nonce NEW and accepts.
T6  Payment handler checks tenant/account authorization.
T7  Incident response marks k3 REVOKED.
T8  Some backend nodes still cache k3 ACTIVE.
T9  Attacker sends another freshly signed request to stale node.
~~~

At `T3–T5`, HMAC and anti-replay behaved **as designed**. If authorization allows that principal to create payments in tenant A, forged requests can trigger side effects within that scope. Cryptographically, no tag can prove whether the legitimate client or the attacker signed it.

At `T8–T9`, the system suffers an additional **revocation propagation** failure. Marking `k3` `REVOKED` in the registry is insufficient if stale nodes keep accepting it.

### 21.2. Mitigation Layers

- Emergency revoke `k3` across every verification path.
- Temporarily tighten payment creation limits / risk checks while propagation completes.
- Issue fresh `k4` secret, coordinate client CI secret swap, fix artifact exposure.
- Use per-partner scoped keys with restricted audience and tenant bindings.
- Rely on authorization and transaction limits to cap blast radius.
- Use business idempotency to stop **duplicate effects**, never expecting it to stop distinct operations crafted by an attacker.
- Audit payment IDs and durable transaction records across the suspected exposure window.
- Confirm the old secret is absent from logs, copies, backups, and active production configs.

### 21.3. A Deceptively Harmless Yet Dangerous Bug

If a verifier checks:

~~~java
// WRONG for compromised keys:
if (signedTimestamp.isBefore(record.revokedAt())) {
    return acceptIfHmacMatches();
}
~~~

an attacker holding the secret can sign a timestamp **prior to `revokedAt`** that still passes freshness. That condition does not establish when the request was actually created. **Server-authoritative revocation** at admission must override client-signed timestamps.

## 22. Common Mistakes

### 22.1. "A Valid HMAC Proves the Legitimate Client Sent It"

No. Post-compromise, an attacker uses the real secret and produces tags indistinguishable from the client's.

### 22.2. "With Nonces and Timestamps, an Attacker Can Do Nothing"

False. An attacker holding the secret can generate fresh nonces and fresh timestamps.

### 22.3. "Switching from SHA-256 to HMAC-SHA384 Makes the Leaked Secret Safe Again"

No. Strengthening the hash primitive does not revoke a stolen secret.

### 22.4. "Just Changing the Key ID Counts as Rotation"

If the same secret bytes remain underneath, the attacker retains signing capability whenever the server accepts those bytes.

### 22.5. "We Provisioned a New Key So We Can Keep the Old Key `RETIRING` for a Month"

For **confirmed compromise**, overlap usually extends the abuse window. Emergency revocation must match severity rather than defaulting to routine rotation timelines.

### 22.6. "We Can Accept a Revoked Key If the Client Declares a Timestamp Before Revocation"

Untrustworthy, because an attacker with the stolen secret can sign any timestamp inside the freshness window.

### 22.7. "Changing Status in the DB Means Every Node Rejects It"

Stale caches, replica lag, and backend bypass routes may still accept the old key.

### 22.8. "Roll Back to the Old Secret If `k4` Deployment Breaks"

An exposed secret does not become safe again during a deployment outage.

### 22.9. "Just Rotate the Client Key and Ignore CI/Logs/Secret-Store Permissions"

Leaving the root cause open can expose `k4` immediately too.

### 22.10. "Idempotency Stops All Forged Requests"

It only stops duplicate business operations sharing the same operation ID; attackers can invent new IDs.

### 22.11. "Authorization Doesn't Matter Once HMAC Verifies"

Principal A with a stolen secret must still be constrained by tenant/resource/action rules.

### 22.12. "We Can Prove Which Requests Came from the Attacker from HMAC Alone"

No; once a shared secret leaks, MACs cannot distinguish parties holding the secret. Independent evidence is required.

### 22.13. "When Registry Status Is `UNKNOWN`, Use Cached `ACTIVE` Indefinitely"

That is fail-open on revocation uncertainty. Enforce consistency/TTLs/fail-closed rules per risk policy.

### 22.14. "Log the Secret to Make Incident Analysis Easier"

This widens exposure and ongoing risk. Redact logs and keep forensic evidence under strict access controls.

## 23. Practical Exercises

### Exercise 1 — Valid HMAC Yet Revoked Credential

Create a `CredentialRecord` for `k3` with a test secret and status `REVOKED`. Sign a canonical request with that exact secret. Use `CompromiseAwareMacVerifierV1` to prove the expected HMAC computes accurately yet policy still rejects `k3`. Explain why this is a security feature, not a crypto bug.

### Exercise 2 — Backdated Signed Timestamp

Set `serverNow=T`, `revokedAt=T-10s`, and `signedTimestamp=T-20s` (still inside a 300-second freshness window). Sign the request with the compromised secret. Write a test confirming the key is rejected **even though client timestamp precedes `revokedAt`**. Then test a fresh timestamp `T`, verifying it also rejects.

### Exercise 3 — Planned Rotation vs. Emergency Revocation

Describe two workflows:

- `k2` `RETIRING` during scheduled rotation with `verifyUntil` and an `ACTIVE` key `k3`.
- `k3` compromised, requiring immediate `REVOKED` transition per policy and issuing a new `k4`.

Write a table of expected outcomes for requests signed with `k2`/`k3`/`k4` before and after each event. Explain why **no overlap is given to `k3` after compromise**.

### Exercise 4 — Stale Cache Across a Cluster

Use two fake registries A/B to simulate node A receiving revocation while B holds a stale `ACTIVE` record. First show B returns `MAC_VALID` if reading only its cache; then design a consistency/invalidation/fail-closed mechanism and integration test ensuring `k3` is rejected within guarantees.

### Exercise 5 — Stale Refresh Race

Orchestrate thread A fetching `ACTIVE` revision 9 slowly; thread B writing `REVOKED` revision 10; then A completing. Implement a cache policy accepting only strictly monotonic newer/equal revisions safely, and test that revision 9 **cannot** overwrite revocation revision 10.

### Exercise 6 — New Secret and Scoped Privileges

Generate a new 32-byte test secret using `SecureRandom`, issuing a dedicated `k4` ID for `payments-api` with least privilege. Verify `k4` succeeds on valid audience requests and is rejected when used against `orders-api` or another tenant's resources.

### Exercise 7 — Incident Tabletop

Suppose a CI artifact containing `k3`'s secret was public for 30 minutes. Acting as Incident Commander, construct a timeline:

- When could exposure have started?
- Which registries and verifier nodes accepted `k3`?
- When was revocation requested and when did all nodes enforce rejection?
- Which business operations require reconciliation?
- How do you deliver `k4` without repeating the leak vector?
- Which evidence is preserved, and who can access it?

### Exercise 8 — Replay vs. Compromised Secret

Send the exact same signed request with nonce `N` twice and confirm the replay store rejects the second. Next, assume the attacker knows the secret and sends a fresh request with nonce `N2`. Explain why the replay gate is insufficient and which step blocks it post-emergency revocation.

### Exercise 9 — Gateway Bypass

The gateway blocks `k3`, yet the backend exposes an internal route reachable by clients. Write an e2e test sending a `k3`-signed request across all configured routes. Discuss network allowlists/mTLS/internal trusted context and never trusting client-supplied identity headers.

### Exercise 10 — Business Impact

A `payments:create` key was compromised. 100 validly signed requests occurred during the exposure window: 20 failed authorization, 60 committed, and 20 timed out ambiguously. Outline the steps to reconcile against durable payment records/idempotency stores, avoiding falsely concluding from access logs that all 80 remaining requests succeeded or were forged.

### Exercise 11 — Secret Manager Outage

Simulate the registry returning `k4` `ACTIVE` while KMS times out fetching the secret. The verifier must fail closed without falling back to `k3`. Write tests asserting no replay claim occurs, no principal is created, and no business handler runs.

### Exercise 12 — Metrics and Alerts

Design a compromise-response dashboard covering: active credential inventory, post-revocation old-key attempts, effective revocation propagation lag, stale-cache revision counts, registry/KMS errors, HMAC failures, replay denials, unauthorized actions, and business anomaly signals. Ensure the dashboard exposes no raw secrets or replayable signed requests.

## 24. Credential Compromise Defense and Response Checklist

### 24.1. Before an Incident Occurs

- [ ] Each client/trust boundary has its own credential where feasible; never share one secret across unrelated tenants.
- [ ] Secrets have adequate entropy, generated via CSPRNG or secret manager/HSM.
- [ ] Never hardcode secrets in source, images, logs, CI output, or sample docs.
- [ ] Configure secret manager RBAC/least privilege and access auditing.
- [ ] Maintain key inventory with owner, tenant, audience, scope, `secretRef`, status, expiry, and verifier consumers.
- [ ] Key ID acts as an exact-match selector, with no arbitrary secret/alias fallbacks.
- [ ] Canonical HMAC request signs method, URI, relevant headers/body, and credential metadata per contract.
- [ ] Algorithm is governed by server key policy; full-length tags compared with proper primitives.
- [ ] Timestamp/nonce are signed, and replay stores perform atomic claims with matching retention.
- [ ] Authorization checks principal/action/resource/tenant independently of HMAC.
- [ ] Business idempotency tracks operation IDs in durable storage for sensitive side effects.
- [ ] Document procedures for routine rotation, emergency revocation, secret delivery, and owner contacts.
- [ ] Define, test, and monitor revocation consistency/cache propagation guarantees.
- [ ] Prevent bypassing key verification across ingress/gateway/backend.
- [ ] Redact sensitive credentials in logs and tracing.
- [ ] Maintain secret scanning, developer training, and leak-reporting procedures.

### 24.2. Upon Detecting or Suspecting Compromise

- [ ] Determine whether the actual secret leaked or only the key ID, and assess signing abuse via compromised HSM/services.
- [ ] Classify confirmed vs. suspected and severity based on permission scope.
- [ ] Preserve evidence under incident response policy without spreading the secret further.
- [ ] Revoke/disable affected keys or apply emergency deny; never wait for `k4` rollout before blocking `k3` when risk is high.
- [ ] Never place a compromised key into a routine `RETIRING` overlap schedule.
- [ ] Never accept requests based on client-signed timestamps preceding `revokedAt`.
- [ ] Measure when every verifier/gateway/region actually begins rejecting the old key.
- [ ] Block stale caches/older revisions from overwriting revocation.
- [ ] When key registry/revocation authority is untrusted, fail closed per security requirements.
- [ ] Check direct backend paths, HTTP/2 connections, secondary ingresses, and failover routes.
- [ ] Increase monitoring for old-key signing attempts and business anomalies.
- [ ] Apply temporary business safeguards if warranted by the risk profile.

### 24.3. During Recovery

- [ ] Generate an independent new secret and key ID via approved procedures.
- [ ] Re-evaluate least-privilege scopes/audience rather than blindly copying old permissions.
- [ ] Transmit the secret over a secure, authenticated channel; never use unprotected logs/chat/email.
- [ ] Client replaces secrets across all relevant runtimes, checking backups/copies.
- [ ] Remediate the leak root cause so `k4` does not enter the same leak path.
- [ ] Test active `k4` end-to-end with exact signed requests, clock, nonce, and routing.
- [ ] Test `k3` stays `REVOKED` with fresh timestamps/nonces/valid tags across all verifiers.
- [ ] Never roll back to the compromised secret even if deployment errors occur.
- [ ] Reconcile business operations, idempotency states, and downstream side effects.
- [ ] Record audit timelines, notify per policy, and finalize the incident report.
- [ ] Add regression/failure tests covering the identified root cause.

## 25. Self-Check Questions

1. **What is credential compromise?** Secret/capability exposure, unauthorized use, or credible suspicion leading to loss of trust in the credential.
2. **Is knowing a Key ID equivalent to leaking the secret?** No; IDs are typically just selectors.
3. **Is HMAC-SHA256 broken when an attacker signs requests using a stolen secret?** No; the attacker is legitimately running the algorithm with an exposed key.
4. **Why don't signed timestamps and nonces stop an attacker holding the secret?** The attacker can generate fresh timestamps, fresh nonces, and fresh MACs.
5. **Does a post-compromise HMAC tag prove who sent the request?** No; any party holding the secret can produce it.
6. **How does routine rotation differ from emergency revocation?** Rotation may use overlap; compromised keys require urgent cutoff based on severity.
7. **Should a leaked key remain `RETIRING` for a month to avoid disruption?** Not by default; overlap widens the attack window.
8. **Does changing the key ID while keeping the old secret resolve compromise?** No.
9. **Why must a `REVOKED` key still be rejected when the MAC matches?** Key policy no longer permits using that secret.
10. **Why shouldn't client-signed timestamps prior to `revokedAt` be accepted?** An attacker with the stolen secret can backdate timestamps inside the freshness window.
11. **Why is flipping status in the DB insufficient?** Caches/replication/gateways/backends may still accept the old key.
12. **What should a node do when it cannot verify revocation state?** Fail closed or follow an approved guarantee; under strict policy, never trust stale `ACTIVE` indefinitely.
13. **Can a `REVOKED` key `k3` be re-enabled for rollback?** Never when the secret was compromised; issue a new ID/secret.
14. **What risk does sharing one key across 20 clients create?** Wide blast radius, poor isolation, and ambiguous attribution.
15. **Do KMS/HSMs completely eliminate compromise risk?** No; an attacker with signing permissions can still abuse the capability.
16. **Why inspect the secret distribution path?** If the old path still leaks, `k4` can be compromised immediately.
17. **Does business idempotency stop attackers from inventing new operation IDs?** No; it only prevents repeating effects for the same idempotency key per policy.
18. **Can a valid HMAC bypass authorization?** No; the principal remains bounded by action/resource/tenant rules.
19. **How do you verify which suspicious payments actually committed?** Check durable business records and transaction/operation statuses, not just HTTP logs.
20. **Can you pinpoint the exact exposure start date from the first suspicious request?** No; that is merely one evidence marker, not necessarily the earliest exposure.
21. **Why omit raw `Authorization`/secrets from incident reports?** It can leak credentials or replayable requests, worsening the incident.
22. **What proves technical containment succeeded?** The old credential is rejected across all admission paths within the published and verified consistency guarantee.
23. **Why test across multiple nodes and after failovers?** A stale node/old snapshot could keep admitting the `REVOKED` credential.
24. **Does a JUnit key-policy test replace e2e gateway testing?** No; gateways, caches, routing, and HTTP parsing are separate boundaries.

## 26. References and Further Reading

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Principles of symmetric MACs and shared secrets.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512.** Known-answer tests for the HMAC primitive.
- **RFC 9110 — HTTP Semantics.** Authentication headers, methods, and request semantics.
- **RFC 9112 / RFC 9113 — HTTP/1.1 / HTTP/2.** Header parsing, message framing, and gateway translations.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management.** Key lifecycle governance and compromise handling.
- **NIST SP 800-61 — Computer Security Incident Handling guidance.** Framework for detection, analysis, containment, eradication, and recovery; follow the version aligned with organizational policy.
- **OWASP Secrets Management Cheat Sheet.** Secret provisioning, storage, access control, rotation, and auditing.
- **OWASP API Security guidance.** Authentication, authorization, and API privilege scoping.
- **Java SE 17 API — `SecureRandom`, `Clock`, `Instant`, `javax.crypto.Mac`, `MessageDigest.isEqual`.** Primitives for key lifecycle and HMAC verification.
- **JUnit 5 User Guide.** Unit/boundary/integration testing patterns.

**Conclusion:** When an **HMAC shared secret is compromised**, completely valid signatures can be generated by attackers. Timestamps and nonces protect against replaying identical requests, **not against signing brand-new requests with the leaked key**. The right response is scoping impact, **revoking the old credential and enforcing rejection across every verifier**, issuing a new secret/key ID over a secure channel, closing the leak vector, investigating occurred effects, and keeping authorization/idempotency independent. Testing must prove a `REVOKED` key **is never accepted merely for having a valid MAC**, even when requests backdate timestamps before revocation or during scaling, failover, or cache unsynchronization.
