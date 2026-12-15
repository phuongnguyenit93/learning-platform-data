# API key lifecycle

## 1. An API key lifecycle is a security contract

A leaked API key can still be used after a developer changes an environment variable if the gateway still accepts the old key. Conversely, deleting the old key before all processes switch to the new key can take down a customer-facing integration. Therefore, the requirement "the system supports API keys" does not sufficiently describe the required security behavior.

**API key lifecycle** is the set of rules governing an API key from issuance request, generation, and delivery, through active usage, monitoring, and rotation, to expiration, suspension, revocation, and handling remaining data. Every step must specify the acting principal, state transition conditions, validity window, and verifiable evidence.

In security requirements design, the goal of this lifecycle is to turn risks such as credential theft, lingering privileges, and integration outages into explicit conditions:

- A key is issued for the exact machine identity, environment, and permission set.
- The consumer receives the secret over a controlled channel.
- Every request is evaluated against the key's current state and permissions.
- Keys can be rotated with a bounded transition window.
- Usage rights can be terminated within a committed deadline.
- Sufficient audit trails exist for investigation without leaking additional credentials.

OWASP describes creation, rotation, revocation, and expiration phases in the secret lifecycle. This provides a foundation for asking design questions; the detailed states and thresholds below are an illustrative model, not mandatory deadlines set by OWASP. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#27-secret-lifecycle)

## 2. Identify who an API key represents

In this lesson, an API key is an opaque secret credential issued by the server to an application or service account. The client attaches the credential to requests; the server looks up metadata to decide acceptance.

Three components must be distinguished:

| Component | Role | May it be used as a secret? |
|---|---|---|
| `key_id` | Credential record identifier used for lookup, management, and audits | No; knowing the ID must not suffice for access |
| Random secret | Proves the client holds the credential | Yes; anyone obtaining the secret can impersonate the client under a bearer model |
| Principal | Application/service account identity the key belongs to | The entity granted permissions, not the key string |

An API key does not inherently identify the end user behind a request. If a partner application calls the API on behalf of multiple users, the system needs separate user identification and authorization mechanisms when business logic requires it. Never infer "application key authenticated" means "allowed to operate on all users' data."

An API key is also not a public key in asymmetric cryptography. The word "key" does not say whether the credential is public. Some providers offer keys meant for public applications with separate restrictions; assumptions for those keys must not be applied to a secret used for backend access.

OWASP notes not relying solely on API keys to protect sensitive or high-value resources. For operations like payment approval, designs may need stronger workload identities, mTLS, short-lived tokens, or appropriate additional authentication/approval steps. [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#api-keys)

## 3. Running scenario: invoice-reading integration

Suppose a platform provides an invoice API for customers' ERP systems. The ERP application only needs to read invoices of its registered tenant; it must not modify invoices, view other tenants, or manage credentials.

Roles are separated as follows:

- **Integration owner:** holds business responsibility, operational contact, and decides whether the integration remains needed.
- **Credential administrator:** issues, constrains permissions, and revokes keys within authorized tenants.
- **ERP runtime:** uses the key to call APIs, with no authority to self-expand scopes or issue management keys.
- **Security operator:** handles incidents under controlled response privileges.
- **Gateway and resource service:** enforces authentication, access limits, and resource-level permission checks.

Principal `erp-invoice-reader` belongs to tenant `tenant-a`, environment `production`, with scope `invoice:read`. That is the scope to protect, not a client-asserted string for the server to trust.

The following values are chosen specifically for this example to make requirements measurable:

| Parameter | Illustrative value | Meaning to align on |
|---|---|---|
| Maximum lifetime | 90 days | Issuance time sets `expires_at`; rotating issues a new credential |
| Renewal reminder | 7 days prior to expiry | Sent to registered owner and operational channels |
| Transition window during routine rotation | At most 15 minutes | Both versions may be concurrently valid during this window |
| Revocation enforcement | Within 15 seconds after revocation commit | Applies to new authentication decisions across all gateways serving the API |
| Cache acceptance lease limit | At most 10 seconds | Part of the revocation budget, not the sole mechanism |
| Max concurrent keys per integration | At most 2 | Permits transition while preventing uncontrolled key accumulation |

These numbers must be adjusted based on business impact, distributed architecture, and operational capacity. Picking "90 days" without an owner, new-key deployment mechanism, or expiry alerts often merely turns security risk into availability outage risk.

## 4. From threats to requirements

Before choosing a library or gateway, document what can go wrong and how the system must prevent or detect it.

| Threat | Consequence in the ERP scenario | Required control |
|---|---|---|
| Key committed to repository | Outsiders read invoices | Secrets stay out of source code; leak detection and revocation workflow exist |
| One shared key across all customers | One incident impacts multiple tenants | Keys bind to one specific tenant and one specific principal |
| Integration stopped yet key stays live | Lingering access privileges | Closing an integration triggers revocation of all related keys |
| Rotation grants extra permissions | Client reads data beyond original purpose | New key's permissions never exceed old key and principal's current rights |
| Gateway holds stale cache | Revoked keys continue being accepted | Staleness limits and revocation enforcement deadlines across all checkpoints |
| Logs record full credentials | Observability systems become secret-distribution channels | Redact credentials in apps, proxies, traces, and support tools |
| Restoring an old snapshot | Previously revoked keys come back to life | Reconcile newer revocation state before reopening traffic |
| Concurrent rotation from two processes | Exceeds key count limit or loses successor info | Concurrency versioning and transactions on the same integration |

A sound requirement does not stop at "supports revocation." It must state who may revoke, the measurement start milestone, which enforcement points are in scope, and what evidence proves the outcome.

## 5. Credential state model

Not every product needs the exact same state machine. However, the meaning of each state must be agreed upon before writing code or acceptance scenarios.

Illustrative model:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issued successfully
    ACTIVE --> DRAINING: Successor key exists, transition started
    ACTIVE --> SUSPENDED: Suspended for investigation
    SUSPENDED --> ACTIVE: Approved restoration, unexpired
    ACTIVE --> REVOKED: Revoked
    DRAINING --> REVOKED: Transition ended or emergency revocation
    SUSPENDED --> REVOKED: Confirmed credential termination needed
    ACTIVE --> EXPIRED: Reached expires_at
    DRAINING --> EXPIRED: Reached expires_at
    SUSPENDED --> EXPIRED: Reached expires_at
~~~

| State | Are requests accepted? | Key rule |
|---|---|---|
| `ACTIVE` | Yes, if all other auth/authz conditions pass | Not synonymous with unrestricted privilege |
| `DRAINING` | Yes, before both `retire_at` and `expires_at` | Used only during bounded transitions |
| `SUSPENDED` | No | Recoverable via workflow if not yet revoked/expired |
| `REVOKED` | No | Terminal state; never re-enable the same credential |
| `EXPIRED` | No | Issue a new key rather than silently extending the old key |

Issuance requests and approvals can live in a separate issuance-request object. There is no need to create an active credential before those steps finish.

A key suspected of compromise must not be placed into a "temporarily suspend then auto-reenable once alerts disappear" branch. The system must define suspicion-level handling policies; if revocation is decided, the old credential ends permanently. Restoring the integration uses a new credential.

Purging metadata after retention periods is a data-management step, not a state allowing the key to be accepted again.

## 6. Minimal metadata for lifecycle management

A table with only `api_key` and `enabled` is usually insufficient to manage permissions, rotate keys, and investigate incidents. Metadata should answer: who owns the key, what it was issued for, when it is valid, who changed state, and which version is latest.

Example issuer-side record, containing no original secret:

~~~yaml
key_id: key_7f0a
principal_id: erp-invoice-reader
tenant_id: tenant-a
environment: production
display_name: ERP invoice reader
scope:
  - invoice:read
status: ACTIVE
created_at: "2027-01-10T08:00:00Z"
not_before: "2027-01-10T08:00:00Z"
expires_at: "2027-04-10T08:00:00Z"
retire_at: null
created_by: admin-42
owner_contact_id: integration-owner-19
verifier_algorithm: SHA-256
verifier: "<binary digest in data store; not the secret>"
credential_version: 1
replaced_by_key_id: null
revoked_at: null
revoked_by: null
revocation_reason: null
~~~

Dates and IDs above are example data only.

`tenant_id` and `principal_id` must be established server-side from trusted administrative context. A request specifying `tenant_id=tenant-b` must never allow a tenant A admin to issue keys for tenant B.

`last_used_at` is useful for audits yet typically updated asynchronously. It is not absolute proof a key is no longer used. Avoid putting updates to this field on the mandatory critical path forcing every request to depend on a database write.

Every state, scope, or limit change must have a monotonically increasing version. Versions let consumers handle delayed or out-of-order events without reverting to older state.

## 7. Key generation and storing verification material

### 7.1. Manageable format

One possible format is:

~~~text
ak_live_<key-id>.<random-secret>
~~~

The prefix helps identify credential type and assists secret-detection tools. `key-id` enables record lookup without scanning the entire credential store. The secret portion must come from cryptographic randomness; prefixes and IDs must never count toward the secret's entropy.

In this illustrative design, the secret comprises 32 random bytes—256 bits of random input. Unpadded URL-safe Base64 of 32 bytes is 43 characters; encoding adds zero entropy.

Requirements must clearly specify:

- Keys must never derive from timestamps, emails, sequential IDs, or hashes of predictable data.
- Secrets are not user-chosen under ordinary password rules.
- IDs enforce uniqueness constraints; on collision, regenerate safely.
- Format and length limits apply before processing credentials from requests.
- Environment prefixes assist identification only; the server still checks environment binding in metadata.

### 7.2. Distinguish where secrets are verified versus used

The API issuer typically only needs to **verify** credentials. With sufficiently strong random secrets, a one-way verifier can be stored instead of a recoverable secret.

The ERP side needs to **use** the secret to send requests. It must store the credential in a secrets manager or protected store scoped to workload privileges. You cannot store only a hash and send the hash in place of the original credential unless the protocol is explicitly designed that way; doing so arbitrarily merely turns the hash into a new bearer secret.

If the system selects HMAC for verifiers, the HMAC key must be managed separately from verifier data and have a versioning plan. Rotating the HMAC key does not automatically equal rotating client API keys. Nor should you assume all old HMACs can be recomputed once original secrets are gone.

Do not mechanically apply slow password hashing to every API request. Human-chosen passwords and high-entropy random secrets have different guessing models. Verifier storage decisions still require evaluating real risk and data-store protection capabilities.

### 7.3. Java example for generation and matching

The code snippet below illustrates only random secret generation and SHA-256 verifier creation. Administration, transactions, state, and authorization are covered separately in this lesson; calling `matches` alone is insufficient to authorize a request.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public final class ApiKeyMaterial {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private ApiKeyMaterial() {
    }

    public static String generateRawKey() {
        byte[] idBytes = new byte[16];
        byte[] secretBytes = new byte[32];

        try {
            RANDOM.nextBytes(idBytes);
            RANDOM.nextBytes(secretBytes);

            String keyId = ENCODER.encodeToString(idBytes);
            String secret = ENCODER.encodeToString(secretBytes);
            return "ak_live_" + keyId + "." + secret;
        } finally {
            Arrays.fill(idBytes, (byte) 0);
            Arrays.fill(secretBytes, (byte) 0);
        }
    }

    public static byte[] verifier(String rawKey) {
        try {
            return MessageDigest.getInstance("SHA-256")
                    .digest(rawKey.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                    "Required digest unavailable", exception);
        }
    }

    public static boolean matches(String presentedKey, byte[] storedVerifier) {
        byte[] candidate = verifier(presentedKey);
        try {
            return MessageDigest.isEqual(storedVerifier, candidate);
        } finally {
            Arrays.fill(candidate, (byte) 0);
        }
    }
}
~~~

Callers persist only the verifier and metadata, then hand the raw key into a protected one-time delivery flow. Never add `System.out.println(rawKey)` for testing in live environments.

`SecureRandom` provides a cryptographically suitable random generator; never seed it manually with the current time. `MessageDigest` provides SHA-256 and digest comparison methods. [Java SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html), [Java MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)

Zeroing byte arrays in the example only reduces certain temporary copies. Java strings and library-created copies are not guaranteed wiped from memory immediately. Secret-protection requirements should not promise "complete memory erasure" based solely on `Arrays.fill`.

## 8. One-time key issuance and handover

A normal issuance flow may include these steps:

1. An administrator logs in via an appropriate admin mechanism and selects the target integration.
2. The server verifies issuance authority, tenant, environment, scope, and key-count limits.
3. The server generates the credential and persists the verifier and metadata within a transaction.
4. Once the transaction succeeds, the server returns the raw key once over TLS.
5. The client moves the raw key into the secrets store provisioned for the consuming workload.
6. Subsequent read calls return only IDs, status, scopes, and allowed management metadata.

Responses carrying raw keys need proper cache-prevention policies such as `Cache-Control: no-store`, alongside configuration preventing gateways, APMs, and response loggers from recording the payload. Never place secrets in emails, support tickets, shared screenshots, or CI output.

"Show once" must apply to management APIs as well, not just the UI. If the UI masks the key yet `GET /keys/{id}` still returns the full secret, the requirement fails.

### When the response is lost

There is an important failure gap: the server saved the key, yet the client never received the response. If the system stores only verifiers, the server cannot re-display the old raw key.

The contract must choose handling rules, for example:

- Retrying with the same idempotency key does not spawn unlimited extra credentials.
- The server reports the issuance action was recorded without returning the lost secret.
- An authorized actor revokes the unusable credential and issues a new credential.
- Re-issuance scenarios remain subject to key-count limits and audit logging.

If the product must replay the secret within a short window, design a separate encrypted payload store, access controls, TTL, and deletion mechanism. Never silently store raw keys in an ordinary table just to make retries easier.

Two concurrent issuance requests must enforce key limits within a transaction or equivalent mechanism. Checking "currently one key exists" in application code and then both inserting keys can violate a max-two-keys policy.

## 9. Authentication and authorization at usage time

A request may proceed only when all relevant conditions hold simultaneously:

~~~text
allow =
    credential_format_valid
    AND verifier_matches
    AND status_allows_use
    AND now >= not_before
    AND now < expires_at
    AND (retire_at is absent OR now < retire_at)
    AND principal_is_enabled
    AND tenant_binding_matches
    AND environment_binding_matches
    AND scope_allows_operation
    AND resource_belongs_to_authorized_tenant
    AND contextual_restrictions_pass
~~~

This is a logical model; not every check must run in the same process. Architecture must specify what the gateway verifies, what the resource service verifies, and how internal identity propagates so clients cannot spoof it.

Illustrative header usage example:

~~~http
GET /v1/invoices/invoice-172 HTTP/1.1
Host: api.example.invalid
X-API-Key: <credential retrieved from secret manager>
~~~

`X-API-Key` here is a header name defined by the example API. Do not assume every provider uses the same name or mechanism.

Never pass keys in URLs or query strings because URLs commonly traverse multiple logging layers. Google likewise advises against passing API keys via query parameters, separating keys per application, and deleting unneeded keys; these guidelines support designing credential transport and scope limits. [Google Cloud: Best practices for managing API keys](https://docs.cloud.google.com/docs/authentication/api-keys-best-practices)

Details easily overlooked:

- Define duplicate-header handling; never let proxies and backends pick two different values.
- Trust gateway-forwarded identity only when requests arrive over an authenticated internal channel and client-supplied headers are sanitized.
- Never allow tenant A's invoice-reading key to access tenant B's invoices simply because both share scope `invoice:read`.
- IP restrictions have value only when client IP is derived from a trusted proxy; never trust client-sent `X-Forwarded-For` directly.
- Modifying or locking a principal must affect associated keys within defined time bounds.
- Rate limits must bind to principal/tenant where needed; rotating to a new key must not bypass integration quotas.

A valid API key proves one condition of access. It does not replace per-resource permission checks.

## 10. Expiration must be enforced on the request path

A nightly job flipping expired statuses is useful for reporting, yet insufficient to enforce `expires_at`. If the job runs late, overdue credentials must still be rejected.

In this model:

- The validity interval has an open upper bound: when `now == expires_at`, the key is no longer valid.
- `DRAINING` also never extends past `expires_at`.
- `retire_at` can terminate validity earlier than expiration.
- Renewing an integration does not edit the current key's expiration; the normal flow issues a successor key.
- Systems synchronize clocks and budget clock skew into enforcement bounds.

If choosing to allow clock skew, explicitly state tolerances for `not_before` and `expires_at`. Adding a few minutes "to prevent clock errors" can extend exploitation windows outside the security contract.

Reaching expiration before the ERP deploys a new key is an operational incident requiring alerts and remediation. It should not be solved by silently re-enabling the expired key.

## 11. Routine rotation: replacing credentials while preserving exact permissions

Rotation issues a new credential and terminates the old credential via a defined workflow. Merely renaming a display label or updating the expiration date on the same secret fails the goal of replacing secret material.

Transition workflow for the ERP example:

1. Verify owner and current permissions of the integration.
2. Create key B with a new secret; scope never automatically exceeds key A.
3. Link A as replaced by B; mark A as `DRAINING` with a finite `retire_at`.
4. Deliver B over a protected channel and update the ERP.
5. Verify process groups are using B, including background workers, scheduled tasks, and low-traffic instances.
6. End acceptance of A no later than `retire_at` or `expires_at`, whichever comes first.
7. Record outcome and close the rotation task.

Timeline illustration:

~~~text
T0              T0 + 5 minutes                 T0 + 15 minutes
| Issue B       | ERP mostly switched          | A validity ends
| A: DRAINING   | Check straggler instances    | Only B accepted
| B: ACTIVE     | Do not auto-extend A         | A: REVOKED or EXPIRED
~~~

The critical control point is **when A stops working**, not merely when B is created. Never let A and B remain active indefinitely because "no errors appeared."

If A is due to expire in three minutes, the transition window does not turn into fifteen minutes past expiry. Deploy earlier or take a separate operational decision; never silently alter the meaning of `expires_at`.

### Rollback and concurrent rotation controls

Rolling back ERP config may reuse A only if A remains within its valid window and unrevoked. Once A is `REVOKED`, rollback must use an appropriate new credential; never restore the same old secret.

If two administrators concurrently request rotation, the server must coordinate via locks, version checks, or transactions with equivalent constraints. Only one valid transition plan applies to the current version. Idempotent retries must not spawn extra key pairs outside policy.

An older key created from an existing principal whose permissions were recently reduced must not let the new key retain the removed permissions. Permissions granted to the new key must fall within both the valid requested scope and the principal's active policy permissions.

## 12. Revocation: data commit time differs from access-blocking time

Revocation is the requirement to end credential usability early or terminate unneeded credentials. Common triggers include owner requests, closing integrations, policy violations, or incident response.

Distinguish:

- **Revocation commit milestone:** `REVOKED` state is durably persisted at the authoritative source.
- **Checkpoint effective milestone:** gateway/resource service decides to reject the key.
- **Revocation confirmation milestone:** the system has evidence serving points meet the commitment.

A success response from the admin API does not prove all caches have been invalidated.

### 12.1. Verifiable timing contract

Illustrative requirement:

> For a key K revoked and committed at time T, all new authentication decisions at gateways serving the API from T + 15 seconds onward must reject K, even if a cache-invalidation event is lost.

This criterion measures new authentication decisions. A request already authorized prior to that time may still be processing. Business logic needing to halt running tasks or prevent committing sensitive transactions post-revocation must add re-check requirements at corresponding business boundaries.

Never promise "immediate revocation" if the real system lets caches accept keys for another five minutes.

### 12.2. Design supporting the contract

An approach for the example:

- Credential state at the authoritative source is the deciding truth.
- State-change events are emitted durably, such as via a transactional outbox.
- Gateways invalidate caches by `key_id` and apply only newer versions.
- Cache entries permitting acceptance have a maximum 10-second lease.
- Lease renewal must rely on sufficiently fresh data from the authoritative source; never refresh TTL by re-reading an arbitrary stale snapshot.
- When freshness cannot be verified after the lease expires, gateways stop accepting keys from stale caches.

A 10-second lease is only part of the design. Replica lag, clock skew, processing time, and non-gateway validation points must still fit inside the chosen 15-second budget.

Having a TTL without bounding the freshness of cache-fill sources can still fail: the gateway's TTL expires, it reads an un-updated replica, and keeps accepting the key.

A denylist can serve as a supplemental component yet still requires freshness and availability controls. Naming a mechanism "denylist" does not eliminate the state-distribution problem.

### 12.3. Emergency revocation differs from routine rotation

Once key A is confirmed leaked, never default to giving A a 15-minute transition window. Incident workflows revoke A under emergency commitments, then restore the integration with a newly issued credential delivered over a still-trusted channel.

If the ERP's secrets manager was also compromised, dropping B into the same un-remediated vault can immediately leak B too. Procedures must re-establish trust boundaries before issuing replacement credentials.

## 13. Management APIs and audits

A management interface might offer the operations below. This is an illustrative contract, not mandatory route names.

| Operation | Behavior to specify |
|---|---|
| `POST /integrations/{id}/keys` | Check permissions, quotas, and scopes; return raw key only in successful issuance response |
| `GET /integrations/{id}/keys` | Return allowed metadata; never return secrets or verifiers |
| `POST /keys/{id}/rotate` | Create successor key under same limits; control retries and concurrency |
| `POST /keys/{id}/suspend` | Suspend per authority and reason; never auto-restore when an arbitrary timer expires |
| `POST /keys/{id}/revoke` | Revoke with audit; repeated calls neither re-enable the key nor mint new keys |

An admin of tenant A must never manage tenant B keys by swapping IDs in URLs. Align response policies to avoid disclosing information about another tenant's credentials.

An audit event might contain:

~~~json
{
  "event_type": "api_key.revoked",
  "key_id": "key_7f0a",
  "principal_id": "erp-invoice-reader",
  "tenant_id": "tenant-a",
  "actor_id": "security-operator-12",
  "reason_code": "CONFIRMED_EXPOSURE",
  "credential_version": 4,
  "occurred_at": "2027-02-02T09:10:00Z",
  "request_id": "req-9021",
  "outcome": "SUCCESS"
}
~~~

Never log raw keys, key-bearing headers, verifiers, or secret-issuance responses in events. Identifying credentials by controlled internal IDs suffices to correlate events without copying secrets into logging systems.

Audit requirements must cover creation, permission changes, rotation, suspension, authorized restoration, revocation, and denied management actions. Who may read audits and retention durations must also be specified.

Useful metrics include keys nearing expiration, ownerless keys, revocation propagation latency, call rate using expired keys, and share of traffic still using old keys during transitions. Avoid putting credentials or high-cardinality IDs into uncontrolled metric labels.

## 14. Backups, recovery, and retention end

Restoring a credential store from an old backup can restore the `ACTIVE` state of a previously revoked key. That is a security flaw even though the data-restore procedure ran cleanly.

Recovery requirements must state:

1. Backups containing verifiers and metadata receive commensurate protection.
2. Revocation records/lifecycle events are persisted durably using a mechanism meeting recovery objectives.
3. Before reopening APIs post-restore, the system reconciles changes newer than the snapshot, especially revoked credentials.
4. Stale caches are never treated as authoritative sources to reconstruct state.
5. If current state cannot be determined, keys are not automatically accepted.

If full revocation history cannot be recovered, an emergency control such as invalidating the entire affected key set and re-issuing may be needed. This decision belongs in the recovery plan alongside integration impact.

Regarding retention, the system may purge verifiers after credentials end and required windows elapse, while retaining minimal audits/tombstones per policy. Avoid reusing IDs so old credentials cannot be confused with new ones.

"Deleting a key" in a live system does not mean every backup copy vanishes instantly. Policy must state backup expiration cycles and access controls during remaining retention.

## 15. Sample requirement set ready for specifications

The requirements below fit the ERP scenario and chosen thresholds. They illustrate phrasing and must be revisited against real data classification and architecture.

| ID | Requirement | Expected acceptance evidence |
|---|---|---|
| AK-LC-01 | Each key binds to a server-established principal, tenant, and environment | Attempt issuance/calls with out-of-scope bindings and confirm rejection |
| AK-LC-02 | Secrets derive from 32 cryptographic random bytes; public IDs cannot substitute for secrets | Inspect generation mechanism and test sending only the ID |
| AK-LC-03 | Verification store holds no raw keys; metadata read APIs return no secrets or verifiers | Inspect stored data and management API responses |
| AK-LC-04 | Raw keys are delivered only in successful issuance responses over protected channels | Inspect responses, cache policies, and log/trace paths |
| AK-LC-05 | Every access decision checks state, lifetime, and resource permissions | Revoked, expired, wrong-scope, and wrong-tenant cases are all rejected |
| AK-LC-06 | Routine rotation bounds transitions to at most 15 minutes without exceeding old-key expiry | Call with both keys before/after time boundaries |
| AK-LC-07 | Revocation takes effect on new auth decisions within 15 seconds post-commit | Measure per gateway, including lost-event and stale-cache scenarios |
| AK-LC-08 | Keys are not accepted via cache without sufficiently fresh proof per lease | Disconnect state source and measure post-lease behavior |
| AK-LC-09 | At most two concurrent keys per integration, including under concurrent issuance/rotation | Send simultaneous requests and verify transaction outcomes |
| AK-LC-10 | New keys do not inherit permissions exceeding the principal's active policy | Reduce principal permissions then perform rotation |
| AK-LC-11 | Revocations and lifecycle changes emit audits containing no credentials | Inspect events for actor, key ID, version, and reason |
| AK-LC-12 | Restores never reactivate credentials revoked after the snapshot timestamp | Restore an old backup in a verification environment |

For timed requirements, specify clock sources and measurement methods. For instance, AK-LC-07 must not rely on unsynchronized client-submitted timestamps.

"Expected acceptance evidence" is part of requirement design. It does not constitute a system conclusion or imply the lesson's contents were tested against a live product.

## 16. Boundary scenarios to specify

### 16.1. Reaching exact expiration time

**Given:** key A still shows stored status `ACTIVE`, yet `expires_at` has arrived.

**When:** the gateway receives a request and makes an authentication decision at exact expiration time.

**Then:** key A is rejected, even though the background status-update job has not yet run.

This scenario separates effective validity time from administrative status labels.

### 16.2. Routine transition

**Given:** A is `DRAINING` and B is `ACTIVE`, both belonging to the same principal.

**When:** ERP deploys B, then a stale instance keeps sending A past `retire_at`.

**Then:** B continues working within permitted scope; A is rejected. The stale instance emits an operational signal for the owner to remediate rather than auto-extending A.

### 16.3. Lost revocation event

**Given:** gateway G caches A as valid and has not received the revocation event.

**When:** A is revoked at the authoritative source and G cannot refresh state.

**Then:** G accepts only within the remaining permitted lease; afterward it rejects because sufficient freshness cannot be proven. Decisions from T + 15 seconds must satisfy revocation requirements.

### 16.4. Principal permissions change

**Given:** key A previously held `invoice:read` and `invoice:export`, yet the principal lost export permission.

**When:** an admin requests rotating A.

**Then:** key B must not automatically inherit the removed export permission. Key A must also be subject to the permission reduction per the system's contract.

### 16.5. Successful issuance with lost response

**Given:** the server committed key B, and the client lost connectivity before receiving the secret.

**When:** the client retries the same issuance request.

**Then:** no extra keys are created out of policy and the secret is not re-displayed in violation of the one-time contract. Revoke/reissue flows execute via authorized actors.

### 16.6. Restoring a pre-incident backup

**Given:** a snapshot records A as `ACTIVE`; post-snapshot, A is revoked due to exposure.

**When:** the system restores from that snapshot.

**Then:** APIs do not reopen for A prior to reconciling newer state. A remains blocked post-restore.

### 16.7. Principal or tenant disabled

**Given:** the key holds the correct secret and is unexpired.

**When:** the associated principal or tenant is locked per policy.

**Then:** the key must not continue being accepted merely because the verifier still matches. Lock enforcement latency must be specified just like other permission changes.

## 17. Incident response example

A CI job accidentally places ERP's key A into an externally accessible artifact. Operations discovers it and must both contain damage and restore the integration.

Workflow by design:

1. Record credential ID and impact scope without copying raw keys into tickets.
2. Revoke A via an authenticated admin/emergency channel; record actor, reason, and commit timestamp.
3. Confirm authentication points meet revocation deadlines; monitor requests continuing to use A.
4. Secure or replace the secret-delivery path and the leaking CI configuration.
5. Issue B for the exact principal/tenant with current least privilege.
6. Deploy B to ERP's secrets store; check background processes and scheduled jobs.
7. Investigate activity using A during the exposure window, remediate data impacts, and notify per organizational procedure.
8. Close the incident once the old credential is blocked, the new credential runs stably, and the leak root cause is resolved.

Issuing B first while leaving A active out of fear of disruption is not revocation. Likewise, deleting an artifact or amending a commit does not prove A was never copied.

## 18. Misleading requirement phrasings

| Unclear phrasing | Problem | How to clarify |
|---|---|---|
| "API keys are stored securely" | Unclear who holds secrets and who needs only verifiers | Specify stored data, storage location, accessing principals, and delivery path |
| "There is a revoke button" | Omits enforcement latency at gateways | Define commit point, deadline, and scope of blocked decisions |
| "Keys rotate every 90 days" | No deployment window or old-key termination | Add owner, alerts, successor key, and `retire_at` |
| "Key belongs to current tenant" | Clients could self-assert tenants | Server establishes bindings and checks resource permissions |
| "Hashed so database needs no protection" | Verifiers, metadata, and write rights still carry security value | Protect data store and prevent unauthorized state/permission edits |
| "Safe once TTL expires" | Caches might reload from stale sources | Bound both lease duration and state-source freshness |
| "Key deleted from production" | Backups can resurrect the key | Add recovery requirements and retain revocation evidence |
| "Roll back to old key on error" | Might re-enable a revoked credential | Roll back only while old key remains valid; otherwise issue a new credential |

## 19. Applied exercise

Specify the key lifecycle for a partner service allowed only to create shipments, forbidden from canceling shipments, and forbidden from managing credentials.

The document must answer:

1. Which principal stands behind the key, which tenant owns it, and who is the owner?
2. How is the secret generated, delivered, and stored on each side?
3. Which states accept requests, and during which timeframes?
4. How do routine rotation and leak-driven revocation differ?
5. When the gateway loses connection to the state source, how does the system accept risk?
6. If restoring a snapshot prior to a revocation, what stops the old key from working again?
7. Which test cases and evidence will prove each requirement?

A complete specification enables API builders, operators, and acceptance testers to agree on when a credential is permitted and when it must be rejected. That is the core value of designing the API key lifecycle within security requirements.
