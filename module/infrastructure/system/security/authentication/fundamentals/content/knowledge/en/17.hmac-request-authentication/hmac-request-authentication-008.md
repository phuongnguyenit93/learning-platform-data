# Secret rotation — Rotating secrets in HMAC request authentication

## 1. What is secret rotation?

**Secret rotation** is the process of replacing an actively used secret key with a new key using a planned transition so participating parties can continue authenticating valid requests. In **HMAC request authentication**, the client and server share a secret to generate and verify signatures on each request. When an old secret needs replacement, both sides must migrate to the new secret through a controlled workflow.

For example, a partner service calls a payment API using HMAC-SHA-256. Each request carries a key ID, timestamp, and HMAC signature generated from method, path, body digest, and specified headers. The partner's secret is rotated periodically or upon suspected exposure. The server must identify the right secret version, verify the signature, prevent replay, and reject the old secret once the transition deadline passes.

Within the **HMAC request authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, secret rotation connects directly to credential management, tokens, sessions, trust boundaries, and incident response. Learners need to know how to design rotation workflows so new keys are securely distributed, client and server transition smoothly, requests are verified against the exact version, and exposed secrets can be revoked rapidly.

**Rotation is more than generating a new secret string.** It is a state transition of trust across clients, servers, secret vaults, gateways, caches, and deployment environments. An unsynchronized workflow can cause service outages; a workflow that leaves old secrets valid indefinitely defeats the purpose of rotation.

## 2. How does HMAC request authentication work?

HMAC (*Keyed-Hash Message Authentication Code*) is a mechanism for creating a message authentication code based on a cryptographic hash function and a shared secret key. With HMAC-SHA-256, client and server use the same secret to compute/verify the MAC.

A conceptual request:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.org
X-Key-Id: partner-42-k3
X-Request-Timestamp: 2026-11-22T10:15:30Z
X-Request-Nonce: 8c2e...random...
X-Content-SHA256: <body-digest>
Authorization: HMAC-SHA256 <signature>
Content-Type: application/json

{"amount":125000,"currency":"VND"}
~~~

The client builds a canonical string per an agreed specification and computes HMAC:

~~~text
canonicalRequest =
    HTTP_METHOD + "\n" +
    CANONICAL_PATH_AND_QUERY + "\n" +
    CANONICAL_HEADERS + "\n" +
    BODY_DIGEST + "\n" +
    TIMESTAMP + "\n" +
    NONCE

signature = HMAC_SHA256(secret, canonicalRequest)
~~~

The server looks up the secret matching the key ID, reconstructs the canonical request from received data, and compares signatures using a safe comparison. Header names, ordering, URL normalization, encoding, line endings, query string rules, and body digests must be explicitly defined; neither side may interpret them differently.

### What does HMAC protect?

- **Integrity:** detects tampering with request content after signing, provided all components needing protection reside in the canonical request.
- **Message authentication:** proves the request was created by a party knowing the secret, within the trust scope of that secret.
- **No confidentiality:** HMAC does not encrypt bodies or headers. HTTPS/TLS is still required to protect data in transit.
- **No automatic replay protection:** a valid signature can be resent unless the server enforces timestamps, nonces, or anti-replay controls.
- **No non-repudiation:** both client and server know the secret, so both can produce valid HMACs. If signatures requiring one-way attribution are needed, an asymmetric key model and appropriate processes are required.

**HMAC is a symmetric-key mechanism.** The server needs the secret or access to the secret to verify. Therefore, anyone permitted to read the server-side secret can also forge requests on that client's behalf. Secrets must be managed like API-accessing credentials.

## 3. Why rotate secrets?

Secrets must not live indefinitely. Rotation limits how long a key remains in service and provides opportunities to replace keys before a severe incident occurs.

Common reasons:

1. **Scheduled rotation:** organizational policy requires replacing secrets on a fixed cadence.
2. **Suspected exposure:** a secret appears in a repository, log, ticket, config file, or compromised host.
3. **Personnel/partner changes:** people or systems with secret access are no longer authorized.
4. **Scope changes:** splitting one shared secret into distinct secrets per service, tenant, or environment.
5. **Algorithm/policy updates:** migrating to new key lengths, algorithms, or header formats along a compatible path.
6. **Incident remediation:** replacing keys after detecting anomalous requests, secret leaks, or vault compromises.

### Scheduled vs. emergency rotation

| Type | Goal | Transition approach |
| --- | --- | --- |
| **Scheduled** | Reduce secret lifetime and maintain operational discipline. | Planned; prepare new key, brief overlap window, verify client migration, then revoke old key. |
| **Emergency** | Block exposed or potentially abused secrets. | Rapid revocation, throttle or pause affected clients, provision new secret via trusted channel, and verify propagation. |

Never apply the same overlap window to both situations. Scheduled rotation may need a transition period long enough to deploy multiple clients; when a secret is compromised, continuing to accept the old key preserves attacker access. Containment and revocation take priority.

## 4. Data model: key ID and secret versions

Each secret should have a public **key ID** so the server identifies which record to verify against. Key IDs are not secrets and must never substitute for HMAC secrets.

~~~text
HmacCredential
  credential_id:  partner-42
  owner_id:       partner-42-service
  tenant_id:      org-27
  environment:    production
  key_versions:
    - key_id:     partner-42-k2
      secret_ref: vault://hmac/partner-42/k2
      status:     retiring
      not_after:  <cutover deadline>
    - key_id:     partner-42-k3
      secret_ref: vault://hmac/partner-42/k3
      status:     active
      not_before: <activation time>
  allowed_algorithm: HMAC-SHA-256
  scopes:         [payments:create]
~~~

This is a conceptual structure; secrets should live in a secret manager/KMS or protected vault rather than plaintext inside registry metadata. Management records should capture:

- **Key ID:** version identifier, unique within the appropriate client/tenant scope.
- **Secret reference:** location or handle to access the protected secret.
- **Status:** pending, active, retiring, revoked, or expired per model.
- **Validity window:** acceptance start and end timestamps if applicable.
- **Owner/tenant/environment:** authorized subject, organization, and environment.
- **Algorithm/policy:** server-configured algorithm, key length, and canonical request format.
- **Audit metadata:** creation, activation, and revocation timestamps, actor, and reason.

HMAC secrets should be generated randomly via CSPRNG at a length appropriate to the algorithm (e.g., 256-bit random keys for HMAC-SHA-256 in many designs). Never use human passwords as HMAC keys, never derive secrets from timestamps or service names, and never reuse one secret between staging/production or across multiple partners.

## 5. Standard rotation workflow with bounded overlap

Scheduled rotation typically needs a transition period so clients update without dropping requests. A safe sequence:

1. **Create new secret:** the server or provisioning pipeline generates a fresh random secret and new key ID.
2. **Distribute securely:** deliver the new secret to the right owner/client through a secret manager, authenticated bootstrap channel, or protected secret exchange workflow.
3. **Register server-side:** the verifier saves the new secret in pending/active status per activation schedule without revoking the old secret yet.
4. **Switch client:** the client receives the new secret and begins signing requests with the new key ID. Each request uses only one key ID/signature per protocol.
5. **Monitor:** the server tracks requests using the new key, signature failures, clients still using the old key, and rollout lag.
6. **End overlap:** past the deadline, the server rejects the old key ID and marks it revoked/expired.
7. **Verify:** confirm requests with the new key succeed and the old key is rejected across every verifier/gateway/region.
8. **Clean up:** delete or disable old secret references per retention policy while preserving necessary audit metadata.

~~~mermaid
flowchart TD
    A["Key k2 is active"] --> B["Generate key k3 + new key ID"]
    B --> C["Store k3 secret safely<br/>register server-side"]
    C --> D["Distribute k3 to client"]
    D --> E["Client switches to signing with k3"]
    E --> F["Monitor k3 requests and clients still on k2"]
    F --> G{"Past deadline<br/>and clients migrated?"}
    G -->|"No"| F
    G -->|"Yes"| H["Reject k2 / revoke"]
    H --> I["Test across all verifiers"]
    I --> J["Rotation complete"]
~~~

Overlap is **the period during which the server temporarily accepts both old and new keys**, not a window where clients send two signatures for the server to pick from. Each request must specify an explicit key ID and the server verifies solely against that key ID's secret. Never loop through all secrets until a signature matches: that increases cost, blurs identity attribution, and widens the attack surface.

### Conditions for safe overlap

- Start/end times are explicitly documented with a deadline and accountable owner.
- Only key IDs registered to the matching client/tenant/environment are accepted.
- Old keys are never extended indefinitely just because traffic still arrives on them.
- The server tracks usage per key ID to spot clients that have not migrated.
- Once overlap ends, verifiers reject the old key immediately under a consistent policy.
- If the old key is suspected exposed, bypass normal overlap and run the emergency procedure.

## 6. Distributing new secrets without exposing them

A new secret is a credential capable of producing valid requests. Distributing it is just as critical as generating it.

Suitable methods depend on architecture:

- **Secret manager/vault:** client workloads receive permission to read only the exact secret reference via workload identity or scoped access.
- **Authenticated exchange channel:** use a protected channel with mutual identity verification and restricted recipients.
- **Short-lived bootstrap credential:** use an initial provisioning mechanism for the client to fetch the new secret, after which the bootstrap credential expires.
- **Controlled partner workflow:** verify contact/owner identity, deliver the secret via an approved method, and require receipt confirmation.

Never transmit HMAC secrets in URLs, query strings, support tickets, unencrypted group emails, public chats, or repository commits. Do not display old secrets for users to "copy again"; typically display new secrets only once at creation or deliver via vault.

### Access control for secrets

- Each workload reads only its own secret.
- Operators should not view plaintext secrets when rotation can execute via automated workflows.
- Read, create, activate, and revoke permissions should be separated by role when risk warrants.
- Secret managers must audit access and detect anomalous reads.
- CI/CD pipelines must never print secrets to consoles, artifacts, or error-dumped environment variables.

**Never write secrets to logs to debug HMAC errors.** When verification fails, log sanitized key ID, client ID, error code, and request ID; never log secrets, full signatures if unnecessary, or canonical requests holding sensitive data.

## 7. Verifying requests during rotation

The server receives the key ID and locates the matching secret version. Verification must validate both key state and request validity:

1. Read the key ID from the defined header; reject if missing or malformed.
2. Look up the credential within the proper tenant/client scope.
3. Check key status, not-before, expiry, and revocation timestamp.
4. Enforce algorithm per server config; never let clients choose weak algorithms.
5. Check timestamp inside allowed window and verify nonce is unused.
6. Construct the canonical request from the actual request, including method, path/query, required headers, and body digest.
7. Compute HMAC using the secret for that key ID; compare with a library constant-time function.
8. After authentication, check scopes, quotas, ownership, and resource permissions.

~~~text
verifySignedRequest(request):
    keyId = readRequiredKeyId(request)
    record = lookupKeyForClientAndTenant(keyId, request.clientContext)
    if record is missing:
        return unauthorized()

    require record.status is acceptedForCurrentTime()
    require record.algorithm == serverConfiguredAlgorithm
    require timestampWithinAllowedWindow(request.timestamp)
    require nonceNotPreviouslyUsed(request.clientId, request.nonce)

    canonical = buildCanonicalRequestFromReceivedRequest(request)
    expected = HMAC(record.secret, canonical)
    if not constantTimeEqual(expected, request.signature):
        recordFailureWithoutSecret(keyId, request.id)
        return unauthorized()

    if not atomicallyConsumeNonce(request.clientId, request.nonce):
        return replayRejected()
    require authorizationAllows(record.owner, record.scopes, request.resource)
    return authenticatedPrincipal(record.owner)
~~~

This is illustrative pseudocode. Real implementations must handle race conditions when two requests use the same nonce: checking and recording the nonce must be atomic. If you read first and write later in two non-atomic steps, two parallel requests can both slip through. Timestamps and nonces are the request anti-replay layer; **secret rotation does not replace them**.

## 8. Preventing replay during secret transitions

A valid HMAC request can be captured and replayed. When old and new secrets are simultaneously accepted during overlap, replay protection becomes even more critical.

Requests should sign at least the relevant components:

- HTTP method.
- Canonicalized path and query.
- Body digest or body content per consistent rules.
- Timestamp with a tight acceptance window.
- Random nonce unique within client scope.
- Sensitive headers influencing request handling.

The server must:

- Reject timestamps too stale or too far in the future per clock-skew policy.
- Retain used nonces for at least the replay acceptance window.
- Bind nonces to client/key ID or appropriate transaction scope.
- Use business-layer idempotency keys for retryable operations such as payment creation.
- Reject the same signature on another endpoint when method/path/body are covered in the canonical request.

**Rotation does not stop replay by itself:** if an old signature remains inside the timestamp window and its nonce has not been marked used, the server can accept it even after the client switched to a new key. Therefore, replay protection and key versioning must operate independently and both be enforced.

## 9. Rotation in multi-client and multi-region systems

A secret may be used by multiple instances of a workload or multiple independent clients. Rotation must explicitly define scope:

| Scope | Organization approach |
| --- | --- |
| Single client/partner | Each partner has its own key ID and secret; rotation does not affect other partners. |
| Multi-instance workload | All instances fetch new secrets from the same secret reference; roll out controlled deployments and track active versions. |
| Multiple environments | Dev/staging/production use separate secrets; never share key IDs or secrets. |
| Multiple regions/gateways | Registry or event propagation pushes key version states to all verifiers; monitor propagation latency. |
| Multiple application versions | Provision new key ID configuration before clients emit requests with it; do not require millisecond-simultaneous swaps across instances. |

### Atomic configuration updates

Clients may read secrets from config files or secret managers. Never update two separate variables in a way that lets a request grab the new key ID paired with the old secret. Manage `key_id + secret_ref` pairs as an **atomic versioned configuration**:

~~~text
HmacSigningConfig v12:
  key_id: partner-42-k2
  secret_ref: vault://partner-42/k2

HmacSigningConfig v13:
  key_id: partner-42-k3
  secret_ref: vault://partner-42/k3
~~~

An instance switches from v12 to v13 only after successfully loading and verifying the new secret. Each request should capture a configuration snapshot so key ID and secret always belong to the same version. Avoid reading key ID and secret at two separate moments during rotation.

### Monitoring propagation

The server can track:

- Creation and activation timestamps of the new key.
- Request counts per key ID across clients, regions, and gateways.
- Which instances are still sending the old key.
- Timestamp when the last verifier receives the new state.
- Sudden spikes in signature errors after cutover.

Do not rely solely on one aggregated dashboard if it obscures individual gateways/regions. Test directly at each verification point or ensure telemetry guarantees full coverage.

## 10. Emergency rotation upon secret exposure

When a secret may have leaked, the top priority is **blocking unauthorized usage as fast as possible**. Procedure:

1. Identify key ID, owner, tenant, environment, scope, and all verifiers accepting the key.
2. Assess where the secret could have been copied: repositories, logs, pipelines, client hosts, backups, tickets, or secret managers.
3. Revoke or immediately disable the old key per incident policy; do not hold a long overlap waiting for all clients to update.
4. Provision a new secret over a trusted channel, pausing clients or endpoints if safe updates cannot proceed immediately.
5. Update clients and verify signatures with the new key.
6. Verify every gateway/region rejects the old key; measure propagation latency.
7. Audit requests that used the exposed key, accessed data, and executed actions.
8. Check other credentials or tokens that could have been minted using the key's permissions.
9. Purge the secret from current storage, remediate repositories/logs/backups per policy, and strengthen secret scanning.

Once a secret is exposed, **never assume it is safe merely because no suspicious requests have appeared yet**. Attackers may retain a copy and wait for an opportune moment. Scrubbing a secret from Git history or logs does not revoke copies already downloaded.

### Revocation and impact on in-flight requests

Revoking a key blocks new requests once verifiers apply the new state. It does not automatically roll back previously executed transactions. If a request authenticated prior to revocation and is currently running, the system must define the business commit boundary and maintain separate fraud/investigation procedures.

For ultra-sensitive APIs, online key status checks can run right at execution time or re-check before committing the operation. The tradeoff is latency and registry dependency; the choice must align with the threat model.

## 11. Rollback and handling rotation failures

Rotation can fail due to secret manager unavailability, unupdated clients, canonicalization bugs, clock drift, or gateways missing the new key.

| Failure | Safe behavior | Remediation |
| --- | --- | --- |
| Client lacks new secret | Continue using old key only within defined overlap (scheduled rotation). | Check vault access and deploy client; never extend indefinitely. |
| Client pairs new key ID with old secret | HMAC mismatch. | Update config pair atomically; never silently try other secrets. |
| Server lacks new secret | Reject new key ID. | Distribute registry/secrets before client cutover. |
| Unupdated regional cache | May reject new key or accept old key too long. | Invalidate/reconcile, verify every region and propagation SLA. |
| Canonical request differs | Signatures fail despite matching secrets. | Align contract, test shared vectors, never relax signature checks. |
| Clock skew | Requests rejected by timestamp. | Sync clocks; skew window must remain bounded. |
| Old secret exposed during overlap | Attacker can still sign requests with old key. | Stop overlap, revoke urgently, and investigate. |
| Application deployment rollback | Older build may know only old key ID. | Never restore revoked secrets; deploy a build compatible with new key or pause client. |

**Rolling back software never means rolling back trust state.** If an old key was revoked due to compromise, never reinstate it just to run an older application release. Fix/deploy a client compatible with the new key, or mint another fresh key via secure provisioning.

## 12. Canonicalization and protocol changes during rotation

Rotation is sometimes bundled with algorithm, header, or canonicalization updates. Combining multiple changes into one migration complicates debugging. If protocol changes are necessary, use explicit versioning:

~~~text
X-Signature-Version: 1
X-Key-Id: partner-42-k3
X-Request-Timestamp: ...
X-Request-Nonce: ...
Authorization: HMAC-SHA256 ...
~~~

The server must pre-configure allowed versions and bind each key to its registered algorithm/version. Never let requests declare `algorithm=none` or ask the server to try multiple algorithms until one signature matches.

Canonicalization must explicitly define:

- Whether method is uppercased or preserved; rules for percent-decoding/encoding paths.
- Whether query parameters are sorted or preserve order; how duplicate parameters are handled.
- Which headers are signed; how whitespace, casing, and duplicate headers are handled.
- Which bytes body digest hashes; where encoding and content transformations occur.
- How timestamps/nonces are formatted and normalized.
- How protocol version and algorithm are bound into the signed data.

Never alter normalization silently during rotation. Client and server need identical test vectors before cutover; signatures must fail to match whenever any signed field is altered.

## 13. Pseudocode: rotation with an overlap window

The pseudocode below illustrates secret version management; this is not production code:

~~~text
prepareRotation(clientId):
    require rotationPolicy.allows(clientId)
    newKeyId = allocateUniqueKeyId(clientId)
    newSecret = secureRandomBytes(requiredKeyLength)

    storeSecretInVault(newKeyId, newSecret)
    createKeyRecordAtomically(
        clientId = clientId,
        keyId = newKeyId,
        secretRef = vaultReference(newKeyId),
        status = "pending",
        algorithm = configuredHmacAlgorithm
    )
    deliverSecretThroughApprovedChannel(clientId, newKeyId)
    return newKeyId

activateNewKey(clientId, newKeyId, activationTime):
    require ownerConfirmedReceipt(clientId, newKeyId)
    require serverCanLoadAndVerifySecret(newKeyId)
    atomically:
        markKeyActive(newKeyId, activationTime)
        markOldKeyRetiring(clientId, boundedOverlapDeadline)
    publishKeyRegistryChange(clientId)

retireOldKey(clientId, oldKeyId):
    require overlapDeadlinePassed(oldKeyId)
    atomically:
        markKeyRevoked(oldKeyId)
        setRevocationTimestamp(oldKeyId, trustedClock.now())
    publishRevocationEvent(oldKeyId)
    verifyEveryVerifierRejects(oldKeyId)
~~~

In real implementations, never return secrets from admin functions or log them. `deliverSecretThroughApprovedChannel` must authenticate the recipient and avoid writing secrets into audits. Active/retiring transitions require transactions and concurrency handling; events may retry, so consumers must be idempotent. For exposed keys, invoke emergency revocation instead of waiting for the overlap deadline.

## 14. Testing rotation and HMAC verifiers

A test suite should include:

| Scenario | Expected outcome |
| --- | --- |
| Request signed with new key after activation | Verified if canonical request and policy pass. |
| Request signed with old key during overlap | Accepted only within defined window and policy. |
| Request signed with old key after revocation/deadline | Rejected across all verifiers. |
| Nonexistent key ID or belonging to another client | Rejected; never try another client's secret. |
| New key ID paired with mismatched secret | Rejected; never silently fall back to old key. |
| Timestamp too stale/too far in future | Rejected per clock-skew policy. |
| Nonce already used | Rejected; handled atomically under concurrent requests. |
| Method/path/query/body altered after signing | HMAC mismatch. |
| Disallowed algorithm | Rejected; no downgrade. |
| Gateway misses invalidation event | TTL/reconciliation bounds stale-state acceptance time. |
| Secret manager temporarily unavailable | Never auto-accept unverified keys; fail per policy. |
| Client rolls back to build knowing only revoked old key | Request rejected; must deploy new-key-compatible client. |
| Secret appears in logs/traces | Tests detect and pipeline blocks exposure. |
| Two concurrent requests using same nonce | At most one request consumes the nonce. |

### Test vectors and compatibility testing

Client and server should share test vectors containing:

- Simulated test key/secret used solely in tests.
- Method, path, query, headers, and body bytes.
- Expected canonical request.
- Expected HMAC signature.
- Single-byte/single-field mutation cases confirming signatures no longer match.

Never put production secrets into test vectors, documentation, CI logs, or staging environments. Test vectors must verify exact byte encoding, line endings, percent-encoding, and body digests; more HMAC failures stem from inconsistent canonicalization than from the HMAC algorithm itself.

## 15. Auditing and operational metrics

Rotation events should record:

- Client/owner, tenant, environment, and key ID.
- Actor or service identity creating, activating, or revoking the key.
- Creation time, overlap start, deadline, and revocation commit time.
- Secret distribution result (status only, never the secret).
- Request volume by key ID, client/instance/region, and signature failure rate.
- Latency from commit until the final verifier enforces the new state.
- Requests using old keys past the deadline and cache/event propagation errors.

Never log secrets, HMAC keys, full credential headers, or sensitive payloads. When investigating a specific request, use request ID, key ID, and minimized metadata.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| **Rotation completion rate** | Proportion of clients migrated to the new key ID before deadline. |
| **Old-key usage** | Volume of requests still using old keys during overlap and after deadline. |
| **Revocation propagation latency** | Duration from revocation commit until every verifier rejects the old key. |
| **Signature failure rate** | Surfaces canonicalization bugs, misconfigurations, or forged requests. |
| **Unknown key ID rate** | Surfaces misconfigured clients or key ID enumeration attempts. |
| **Secret access anomaly** | Surfaces unusual secret reads from vault/KMS. |

Never declare rotation complete simply because the primary client switched keys. Verify every instance, gateway, region, and batch worker capable of signing or verifying requests.

## 16. Real-world scenario: partner integrating HMAC across multiple regions

A partner calls an orders API using HMAC-SHA-256. The partner's client runs across two deployment regions; the provider's API runs gateways across three regions. Secret `k8` is active and scheduled to rotate to `k9`.

### Transition plan

1. Create `keyId=k9` and a new secret in the vault; grant read access solely to the partner's workload.
2. Register `k9` across all three regions in pending/active status on the same schedule.
3. Verify gateways can retrieve the new secret and enforce the same canonicalization/version policy.
4. Partner deploys the new `keyId + secretRef` configuration as an atomic snapshot in both regions.
5. Monitor `k9` requests, verify valid signatures, and spot any instances still using `k8`.
6. Once overlap ends, revoke `k8`, emit invalidation events, and verify all three regions reject requests signed with `k8`.
7. Review old requests and clean up secret references once retention finishes.

### If one region misses the revocation event

You cannot declare the old key globally revoked. You must:

- Inspect consumer/event lag and cache state in that region.
- Proactively reconcile the registry or invalidate the cache via administrative channels.
- Until state is assured, temporarily throttle/restrict affected traffic/endpoints per incident policy.
- Measure when the region starts rejecting the old key and record propagation latency.
- Investigate why the event was missed and add tests for similar failures.

### If the old secret is discovered in logs prior to rotation date

This is no longer a scheduled rotation. Treat the secret as compromised, revoke under the emergency procedure, issue a new key, and audit requests within the potential exploitation window. Never wait out the overlap simply because a rotation schedule was already approved.

## 17. Secret rotation design checklist

- [ ] Each client/tenant/environment has a dedicated, random, sufficiently strong HMAC secret.
- [ ] Key ID is non-secret, unique within scope, and bound to owner/tenant.
- [ ] Secrets reside in a vault/KMS or protected store; never committed or logged.
- [ ] HMAC algorithm, key length, and canonical request version are configured server-side.
- [ ] Timestamps, nonces, and replay protection are enforced independently of rotation.
- [ ] Rotation tracks pending/active/retiring/revoked states with explicit deadlines.
- [ ] New secrets are distributed over authenticated channels restricted to the right client/workload.
- [ ] Clients switch key ID and secret reference atomically.
- [ ] Overlap has a hard deadline, accepts only registered key IDs, and never extends indefinitely.
- [ ] Emergency rotation skips normal overlap when secrets face exposure risk.
- [ ] All gateways/regions/caches receive new state; propagation latency is measured.
- [ ] Software rollbacks never resurrect revoked secrets.
- [ ] Shared test vectors and tests cover canonicalization, signatures, nonces, and timestamps.
- [ ] Audits capture actor/time/reason/key ID without secrets.
- [ ] Post-rotation, requests using the old key are rejected across every verifier.

## 18. Self-check questions

**Question 1.** Why does a new HMAC secret need a new key ID instead of overwriting the old secret under the same identifier?

**Hint:** Key ID lets the server select the exact version, monitor overlap, identify which key requests are using, and revoke individual versions selectively.

**Question 2.** Why can the server temporarily accept old and new keys during scheduled rotation, yet should not do so when the old key is exposed?

**Hint:** Overlap enables zero-downtime client migration; when a key leaks, attackers can still mint valid signatures during overlap, requiring rapid revocation.

**Question 3.** Does secret rotation automatically prevent replay of a signed HMAC request?

**Hint:** No. Timestamps, nonces, anti-replay state storage, and business-layer idempotency are still needed.

**Question 4.** Why must clients update key ID and secret as an atomic configuration?

**Hint:** If a request pairs a new key ID with an old secret (or vice versa), signatures fail; atomic snapshots prevent mixed configs during deploys.

**Question 5.** If the database marks an old key revoked while one gateway still caches it as active, is the key completely disabled?

**Hint:** Not yet. You must verify all verifiers apply the state or enforce cache TTLs/invalidations bounding stale acceptance.

**Question 6.** Why must application rollbacks never restore a revoked secret?

**Hint:** Revoked secrets may be compromised; reactivating them reopens access to attackers. Update software to be compatible with the new secret instead.

## 19. Takeaway

**Secret rotation in HMAC request authentication means replacing a symmetric-key credential with a new version, synchronizing across clients and all verifiers, and disabling the old version on a controlled schedule.** A secure process requires dedicated key IDs, protected random secrets, authenticated distribution, bounded overlap for scheduled rotations, emergency revocation upon compromise, propagation to all gateways/regions, and verification that old keys are rejected. HMAC still requires TLS, timestamps/nonces against replay, consistent canonicalization, and scoped authorization. Rotation is complete only when every verification point enforces the new key and no longer accepts the old secret.
