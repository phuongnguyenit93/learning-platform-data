# External verification source

## 1. Objectives and scope

In the **External Trust** chapter, an external verification source is a system outside the application's control boundary that provides information used to verify a business condition. Examples include a beneficiary account ownership verification source, a certificate validation authority, a transaction status provider, or a license-issuing body.

The application may rely on that information to decide whether to allow a sensitive operation. Therefore, failure does not lie solely in receiving a forged response. A genuine response with a valid signature that is meant for the wrong person, wrong account, wrong purpose, or is too stale can still cause the system to violate business rules.

This lesson focuses on:

- Determining which source has authority to prove what.
- Binding verification results to the exact target object and data version.
- Distinguishing source authentication, verification evidence, and business execution authorization.
- Maintaining safety when a source fails, returns an inconclusive result, changes state, or has trust revoked.
- Combining external evidence with state machines, transactions, idempotency, and logic abuse testing.

The providers, status codes, expiration windows, and rules in the examples below are illustrative designs. In real integrations, they must be replaced with the source's contract and the system's policies; do not treat an illustrative value as a legal requirement or industry standard.

## 2. Three trust questions to separate

A successfully connected source does not implicitly have authority to decide every state in the system.

| Question | Example evidence | What is not yet proven |
| --- | --- | --- |
| Is it the registered source? | Verified TLS connection, matching credential or signature | Whether the source has authority to verify this type of information |
| What did the source verify? | Result that account A belongs to subject B under contract scope | Whether the caller is allowed to transfer funds to A |
| May the system execute the operation? | Object-level permissions, internal approval, limits, and valid state | Cannot be inferred from an external verification result alone |

For example, an account verification service can prove a relationship between an account and a subject. That service does not automatically have authority to:

- Approve an enterprise payout order.
- Change the beneficiary on an already-approved payout order.
- Increase limits, bypass balance checks, or allow the creator to self-approve.
- Mark funds as successfully transferred.

Record the source's exact assertion type using a narrow business name, such as `BENEFICIARY_ACCOUNT_OWNERSHIP`. Generic fields like `verified = true` are easily reused for purposes the source never verified.

OWASP warns that applications often over-trust data from third-party APIs. Responses from integrated sources still require structural and usage validation; a secure connection does not replace those checks. [OWASP API10:2023 — Unsafe Consumption of APIs](https://api-security.owasp.org/editions/2023/en/0xaa-unsafe-consumption-of-apis/).

## 3. Running example: verifying the beneficiary before disbursing funds

Suppose the platform has payout order `payout_701`, owned by tenant `tenant_A`:

```text
Payout:                  payout_701
Business version:        12
Amount:                  2,000,000 VND
Beneficiary subject:     beneficiary_903, identity version 4
Beneficiary account:     account_42, version 3
Internal approval:       approval_188, bound to the exact content above
External condition:      the account belongs to the right beneficiary subject
```

A registered source named `ACCOUNT_CHECK_PRIMARY` can return a result on the relationship between the account and the subject. This source does not check the internal approval or the amount in the payout order. The platform itself must bind the verification result to the payout order snapshot before allowing execution.

Invariants to protect:

| Code | Invariant | Primary enforcement mechanism |
| --- | --- | --- |
| EXT-01 | Only a source configured for the check type, tenant, and environment is accepted | Trust registry and internal policy |
| EXT-02 | Evidence must refer to the exact subject and account in the current snapshot | Identifier mapping and version matching |
| EXT-03 | Evidence must still be sufficiently fresh at the defined decision point | Observation time, expiration, and data-age policy |
| EXT-04 | Insufficient evidence must not turn into payout authorization | Decision table and state machine |
| EXT-05 | External verification does not replace internal permissions, approval, and limits | Domain service at the execution acceptance point |
| EXT-06 | A payout order must not be executed multiple times due to duplicate callbacks or retries | Unique operation ID, transaction, and idempotency |
| EXT-07 | A revoked source or key must not continue granting authorization via stale cache | Trust epoch, active policy checks, and invalidation |

Typical abuse scenario: verify `account_42` successfully, then change the account on the payout order to `account_99` while keeping the `verified = true` flag. If the application does not bind the evidence to the account version, funds may be transferred to an unverified destination.

## 4. Build a trust registry instead of trusting source names in requests

A trust registry is an internal configuration describing accepted sources and their trust scope. It is not a list of URLs submitted by users.

| Attribute | Meaning |
| --- | --- |
| `sourceId` | Stable internal identifier of the source |
| `environment` | Sandbox or production; data must never be mixed |
| `allowedVerificationKinds` | Which types of events or attributes the source is allowed to prove |
| `tenantScope` | Tenants or integration groups allowed to use the source |
| `endpointProfile` | Target endpoint, connection authentication, redirect rules, and resource limits |
| `evidenceProfile` | Schema, token type if any, required fields, and signature verification method |
| `identifierMapping` | How internal subjects/accounts map to the source's identifiers |
| `freshnessPolicy` | Maximum data age, clock skew tolerance, and re-query requirements |
| `statusMapping` | Meaning of each source code in the internal model |
| `trustEpoch` | Trust version used to invalidate evidence upon significant changes |
| `enabled` | Whether it may be used to make new decisions |

The source is selected by server-side policy. If a request includes a `verificationSource` field, that field is only a hint and must belong to the allowed set; the caller must not select a weaker source to bypass conditions.

If a source cannot verify a particular account type or region, the result must express unsupported. Do not map "unsupported" to "no issues found."

Adding a source, expanding verification scope, or changing status mappings must be managed like security permission changes. Someone authorized to edit display settings should not implicitly have permission to change `UNKNOWN` into `MATCH`.

## 5. Evidence model: store meaning, provenance, and scope

### 5.1. Save a verification attempt before calling out

Before calling the source, the platform creates an attempt containing immutable context:

```text
attemptId
tenantId
payoutId
payoutBusinessVersion
beneficiaryIdentityVersion
beneficiaryAccountVersion
snapshotDigest
expectedSourceId
sourceEnvironment
verificationKind
expectedSubjectRef
expectedAccountRef
requestCorrelationId
challenge, if supported by contract
createdAt
```

The snapshot is built from internal data that has already passed permission checks. It includes decision-sensitive data such as beneficiary, account, amount, and currency. `snapshotDigest` must be based on a deterministic representation; avoid concatenating strings with ambiguous delimiters.

Here, `payoutBusinessVersion` increments when significant business content changes. It does not necessarily have to be the same version used for every technical update such as recording retry timestamps. It must be clearly defined both to block reuse of stale evidence and to avoid self-invalidating evidence through unrelated progress updates.

### 5.2. Example source response

Suppose the illustrative source contract specifies the following response:

```json
{
  "checkId": "external-check-882",
  "requestId": "verification-attempt-114",
  "verificationKind": "BENEFICIARY_ACCOUNT_OWNERSHIP",
  "subjectRef": "source-subject-903",
  "accountRef": "source-account-token-42",
  "processingStatus": "COMPLETED",
  "result": "MATCH",
  "observedAt": "2026-11-22T02:00:00Z",
  "expiresAt": "2026-11-22T02:10:00Z"
}
```

`subjectRef` and `accountRef` are identifiers within the namespace agreed upon with the source, not strings that can be compared arbitrarily across all providers. Account tokens help limit storing raw data but only work if both parties have a trustworthy contract mapping.

`processingStatus = COMPLETED` only proves the source finished processing the request. The business decision still depends on `result`. Do not treat HTTP `200`, `COMPLETED`, or the existence of `checkId` as a successful verification result.

### 5.3. Convert into verified internal evidence

After authenticating the response and matching it against the attempt, store a structured evidence record:

```text
evidenceId, attemptId
server-determined sourceId
sourceEnvironment, verificationKind
subjectRef, accountRef
normalizedResult
observedAt, receivedAt, effectiveValidUntil
sourceCheckId
sourceTrustEpoch
evidenceProfileVersion
responseDigest or protected reference to the original record
```

Do not take `sourceId` from the payload and use it as proof of the issuing source. Source identity must come from the configured integration client or cryptographic evidence verified against the trust registry.

Evidence records should be immutable. A new response creates a new record or an explicit result version, rather than overwriting history and losing why a payout order was once allowed.

## 6. Verify the source at the transport and message layers

### 6.1. Server-to-server channel with controlled destinations

The backend actively fetches results through a configured integration client or receives callbacks with an appropriate authentication mechanism. Do not accept `verified=true` from a browser, partner app, or screenshot as a condition for automatic disbursement.

When calling the source, use TLS with proper certificate verification, timeouts, and response size limits. Do not automatically follow redirects to unapproved destinations, especially when requests carry credentials or sensitive data. These are key controls when consuming external APIs. [OWASP API10:2023](https://api-security.owasp.org/editions/2023/en/0xaa-unsafe-consumption-of-apis/).

The source address must not be taken directly from a user-supplied `verificationUrl`. If there is a workflow to enter an endpoint for a new integration, that endpoint must go through registration and connection controls; it must not become an arbitrary URL-calling capability on the backend.

Responses must still be parsed with limits on size, element count, nesting depth, and required fields. Unknown decision-relevant fields, new status codes, or missing identifiers must result in unknown/invalid handling per contract, not default pass-through.

### 6.2. If evidence is a JWT or signed message

Not every source uses JWT. When a source uses JWT, the verification profile must specify allowed algorithms, which issuer owns the keys, audience, token type, expiration, and required claims. It must block using a token from another purpose as evidence for this operation. [RFC 8725, sections 3.8–3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.8).

For example, a login token from the same issuer must not be accepted as proof of account ownership. `kid`, `jku`, or a key URL in untrusted data must not dictate where keys are fetched. Keys are selected within the approved issuer scope and configuration.

For webhook signatures or other message formats, follow the source's profile strictly. The signature must cover the data on which the decision depends. Do not parse and re-serialize for verification if the contract signs the raw bytes.

Even when the signature is valid, evidence scope, timing, and relationship to the attempt must still be checked. A signature does not turn stale or wrong-account evidence into a valid condition.

## 7. Bind results to the exact subject, account, and purpose

A result is attached to an attempt only when all declared binding conditions hold. For the illustrative source:

```text
actualSourceId          == attempt.expectedSourceId
actualEnvironment       == attempt.sourceEnvironment
response.requestId      == attempt.requestCorrelationId
response.kind           == attempt.verificationKind
response.subjectRef     == attempt.expectedSubjectRef
response.accountRef     == attempt.expectedAccountRef
```

If a challenge is used, the response must also be bound to the server-generated and stored challenge. If the source does not support echoing a request ID or challenge, the adapter must use another sufficiently strong correlation mechanism in the contract, such as a `checkId` obtained from an authenticated check-creation response and then re-querying that exact check. Do not assume all sources have the same fields.

A subject identifier must be interpreted within the source's and tenant's namespace. `subjectRef = 903` at source A is not implicitly the same person as `subjectRef = 903` at source B. Likewise, do not match only the last four digits of an account or a display name in place of a stable identifier when the business requires exact verification.

Before deciding on the payout order, also verify:

```text
attempt.payoutId                 == currentPayout.id
attempt.payoutBusinessVersion    == currentPayout.businessVersion
attempt.beneficiaryIdentityVersion == currentBeneficiary.identityVersion
attempt.beneficiaryAccountVersion  == currentAccount.version
attempt.snapshotDigest           == digest(currentBusinessSnapshot)
```

Thus, changing the account, subject, amount, or currency can require creating a new attempt per policy. The external source only verifies the account/subject relationship; the internal snapshot ensures that evidence is not injected into a payout order whose content was altered after approval.

If account verification is to be reused across multiple payout orders, separate two layers: account evidence with a defined reuse scope, and a per-payout decision. Each decision must still check data versions, freshness, permissions, and approval for that payout order.

## 8. Freshness: time received is not time verified

A newly received response may contain information observed yesterday. Distinguish:

| Timestamp | Meaning |
| --- | --- |
| `observedAt` | When the source actually observed or verified the data |
| `issuedAt` | When the source issued the message, if present |
| `receivedAt` | When the system received the response |
| `expiresAt` | Validity deadline declared by the source per contract |
| `decisionAt` | When the platform uses the evidence to make a decision |

In the illustrative model:

```text
effectiveValidUntil = min(
    sourceExpiresAt,
    observedAt + policy.maxEvidenceAge
)

usableAtDecision =
    observedAt is not in the future beyond allowed skew
    AND decisionAt < effectiveValidUntil
    AND the source/evidence type has not been invalidated
```

If the source does not provide `expiresAt`, the policy can set a bound from `observedAt` when the contract guarantees the meaning of that timestamp. If the observation time of the data is unknown, do not automatically treat `receivedAt` as equivalent to grant permission for an operation requiring fresh data.

The allowed window must be chosen based on risk and data volatility. The ten-minute limit in the example response is not a default for every verification type.

Retries, cache reads, or redelivered webhooks must not extend the age of evidence. A copy received at 09:10 of data observed at 09:00 still has an observation time of 09:00.

An expiration time also does not mean the source guarantees the fact remains immutable until expiry. Understand whether the source supports revocation, change notifications, or fresh status queries. Policy must state clearly whether the system accepts evidence of finite age or requires a stronger guarantee.

## 9. Do not collapse technical errors and business outcomes into a boolean

For the verification type in the example, the internal model can use:

```java
enum VerificationOutcome {
    MATCH,
    NO_MATCH,
    PENDING,
    INCONCLUSIVE,
    SOURCE_UNAVAILABLE,
    INVALID_EVIDENCE,
    STALE
}
```

These values are not standard codes across all providers. The adapter is responsible for mapping from the specific contract; unknown codes must never enter the allow branch.

| State | Meaning | Impact on illustrative payout order |
| --- | --- | --- |
| Valid and fresh `MATCH` | The relationship to verify is confirmed by the source | May proceed to check internal conditions |
| `NO_MATCH` | Does not satisfy contract conditions | Block current payout order content; require business handling |
| `PENDING` | Source has not completed | Keep waiting; do not disburse funds |
| `INCONCLUSIVE` | Insufficient data to conclude | Wait for additional info or route to controlled review |
| `SOURCE_UNAVAILABLE` | Connection error, timeout, or source unavailable | Bounded retry; do not default to success |
| `INVALID_EVIDENCE` | Invalid signature, binding, schema, or evidence type | Do not use; record an appropriate event |
| `STALE` | Evidence is too old or has been invalidated | Re-verify before accepting for execution |

This closes the allow path when evidence is insufficient, while avoiding turning every timeout into a conclusion that the beneficiary is invalid. **Unknown** is different from **verified mismatch**.

Part of a payout order state machine may look like:

```mermaid
stateDiagram-v2
    APPROVED --> WAITING_EXTERNAL: Create attempt for approved snapshot
    WAITING_EXTERNAL --> READY_FOR_EXECUTION: Valid evidence and all internal conditions met
    WAITING_EXTERNAL --> WAITING_EXTERNAL: Pending or retryable error
    WAITING_EXTERNAL --> REVIEW_REQUIRED: Inconclusive or conflict
    WAITING_EXTERNAL --> BLOCKED: Mismatch result per policy
    READY_FOR_EXECUTION --> WAITING_EXTERNAL: Evidence expires before step requiring recheck
    READY_FOR_EXECUTION --> EXECUTING: Worker claims execution per policy
```

Do not design a `catch (Exception) { return true; }` branch, or interpret "no alert received" as "verified." A circuit breaker helps control load when a source fails; it is not permission to bypass business conditions.

## 10. Prevent TOCTOU with snapshots and rechecks at the decision point

TOCTOU occurs when a condition holds at check time but the data changes before execution. No deliberate attack is needed: a user editing the account while a verification request is pending is enough to create divergence.

The design flow should be split into short steps:

1. In an internal transaction, check permissions and state, and create an attempt bound to the approved snapshot.
2. Call the source outside any transaction holding long-lived business locks.
3. Authenticate the response, match it against the attempt, and store evidence with clear provenance.
4. In the execution-acceptance transaction, lock the required objects and recheck the current snapshot, source policy, approval, and limits.
5. Write the decision, operation ID, and outbox in the same transaction.

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as Application
    participant D as Database
    participant S as Verification Source
    U->>A: Request to proceed with payout
    A->>D: Save attempt and snapshot in short transaction
    A->>S: Check exact subject and account
    S-->>A: Result per contract
    A->>A: Validate source, schema, binding, timing
    A->>D: Save evidence
    A->>D: Lock and recheck current data
    alt Snapshot and policy still valid
        A->>D: Write decision, operation ID, and outbox
        A-->>U: Accepted for processing, return operation ID
    else Content changed or insufficient evidence
        A-->>U: Wait for re-verification or reject with reason
    end
```

Do not hold a row lock throughout the source call assuming everything is atomic. Doing so causes contention, prolongs transactions, and still cannot lock actual state at the external source.

Modifying critical snapshot fields after approval must invalidate the corresponding decision/approval or be forbidden by the state machine. Do not merely update the account on the payout while leaving evidence bound to the old version intact.

## 11. Java example: decision service accepts only verified evidence

### 11.1. Separate raw data from verified data types

Do not pass a JSON response directly into a domain service to call `response.isVerified()`. The source adapter should construct an internal type only after validating the full profile and binding:

```java
record ValidatedExternalEvidence(
    String evidenceId,
    String attemptId,
    String sourceId,
    String sourceEnvironment,
    String verificationKind,
    String subjectRef,
    String accountRef,
    VerificationOutcome outcome,
    Instant observedAt,
    Instant effectiveValidUntil,
    long sourceTrustEpoch
) {}
```

In a real implementation, restrict where this type can be constructed, such as via package boundaries or an adapter factory. A public record can still be instantiated with arbitrary data; the name `Validated` does not create a security guarantee on its own.

Stored evidence must link to the attempt and the verified original response. Write access to evidence must be restricted to the integration flow; users must not be able to register an evidence record themselves and pass its ID to the service.

### 11.2. Pseudocode at the execution acceptance point

The following is Java pseudocode describing component contracts, not a standalone compilable program. The source call has already completed beforehand; there are no network calls inside this transaction.

```java
@Transactional
public ReleaseAccepted authorizeRelease(
        ActorContext actor,
        String payoutId,
        String attemptId) {

    Payout payout = payouts.lockVisible(actor.tenantId(), payoutId);
    authorization.requireCanRelease(actor, payout);

    // Return already-accepted operation; create no new side effect on retry.
    if (payout.hasReleaseOperation()) {
        return ReleaseAccepted.of(payout.releaseOperationId());
    }

    payout.requireState("WAITING_EXTERNAL");
    VerificationAttempt attempt = attempts.loadOwned(
        actor.tenantId(), payout.id(), attemptId);

    attempt.requireCurrentBusinessSnapshot(payout);
    ValidatedExternalEvidence evidence = evidenceStore.loadFor(attempt);

    // Read active source policy; synchronize with source revocation operations.
    SourceTrust trust = sourceTrust.lockForDecision(attempt.expectedSourceId());
    trust.requireEnabledFor(
        actor.tenantId(), attempt.environment(), attempt.verificationKind());
    trust.requireAcceptableEvidence(evidence);
    evidenceBindings.requireExactMatch(attempt, evidence);

    // Read time after waiting for required locks.
    Instant decisionAt = clock.instant();
    evidencePolicy.requireFreshMatch(evidence, trust, decisionAt);

    approvals.requireValidForCurrentSnapshot(payout, actor, decisionAt);
    limits.reserveForRelease(payout);

    String operationId = operationIds.newId();
    decisions.insert(
        payout.id(), payout.businessVersion(), operationId,
        evidence.evidenceId(), trust.epoch(), decisionAt);
    payout.authorizeRelease(operationId, evidence.effectiveValidUntil());
    outbox.appendReleaseRequested(operationId, payout.immutableSnapshot());

    return ReleaseAccepted.of(operationId);
}
```

Key points to implement explicitly in the abstractions:

- `lockVisible` scopes by tenant and object policy; knowing a payout ID does not grant permission.
- `requireCurrentBusinessSnapshot` checks both versions and critical data relationships, not just a `verified` flag.
- `loadFor` returns only evidence bound to that exact attempt from a write-controlled internal store.
- `requireAcceptableEvidence` checks source ID, environment, evidence type, profile, and trust epoch against the active policy. Do not merely compare a long-cached `enabled` field.
- `requireFreshMatch` allows only a still-valid match result. Inconclusive results lead to a pending/reprocess response; no fund movement or new operation occurs.
- `limits.reserveForRelease`, the decision, payout state, and outbox must commit or roll back together.
- Appropriate uniqueness is required, such as one release operation for a payout allowed to disburse once. If the business allows multiple installments, the unique key must bind to the approved installment.
- The branch returning an existing operation must be authorized first and return only identity/status; it must not replay side effects. Lookup endpoints may have their own policies.
- The framework must roll back on business errors and required persistence errors. A failed commit must not return that processing was accepted.

If a callback or background worker calls the execution-acceptance step, it must have its own service identity and policy. Do not grant worker permissions to an external request just because the request knows an attempt ID. When the business requires the initiator's permissions to still be valid, recheck those permissions against the reliably stored identity.

## 12. Caching and replay protection must not broaden evidence scope

### 12.1. Cache strictly by verified content

A cache key with only `customerId` easily causes a result for an old account to apply to a new account. A cache key may need dimensions such as:

```text
sourceId + environment + tenantId + verificationKind
+ sourceSubjectRef + identityVersion
+ sourceAccountRef + accountVersion
+ evidenceProfileVersion + trustEpoch
```

The specific set of dimensions depends on the contract and reuse scope. Caching does not replace per-operation snapshot checks. If the account changes, old evidence must not be reused just because the customer ID stays the same.

Cache TTL must not exceed the acceptable validity window of the evidence. A cache hit still needs to check active policy and whether the source has been disabled. Adding a new TTL when re-writing cache must not extend `observedAt`.

Distinguish data cached for display from caches allowed to satisfy conditions for sensitive decisions. An old result may be displayed with a timestamp label while no longer qualifying for a new payout order.

### 12.2. Replay and duplicate handling

A callback with a valid signature may be delivered multiple times. Event IDs or check IDs must be stored scoped by source and environment; the same ID at a different source should not cause confusion.

Duplicate detection must be atomic, but "event received" does not mean "all updates completed." Use a durable inbox/processing record so recovery is possible if the process stops mid-flight.

Distinguish three scopes:

- Event delivery: a notification may arrive multiple times.
- Evidence: a result may be stored or referenced again per contract.
- Business operation: a payout order may create side effects only as many times as the business allows.

Blocking duplicate events does not by itself prevent creating two payout orders via two distinct requests. Conversely, the same account evidence may be validly used for multiple payout orders if policy allows; do not automatically treat every evidence reuse as unauthorized replay.

## 13. Multiple sources, conflicting results, and fallbacks

If sources A and B exist, define before operating:

- Do the two sources verify the same fact or different conditions?
- Which source has primary authority and which only provides supplemental info?
- Does source B have sufficient scope, freshness, and assurance to replace A?
- How should the system handle one source matching while another does not?
- Are the two sources independent, or do both pull data from the same upstream?

Illustrative policy examples:

| Situation | Decision |
| --- | --- |
| A is required, A has valid result | May proceed to evaluate internal conditions |
| A fails, B is not approved as replacement | Keep waiting; do not pick B just because B responds fast |
| A fails, B is approved as equivalent | Apply B's full profile and freshness rules |
| A does not match, B matches | Review under conflict rules; do not keep retrying until a favorable answer appears |
| A verifies account owner, B verifies a certificate | Do not substitute the two evidence types |

A "two out of three sources agree" rule is meaningful only when the business accepts it and has evaluated the independence, quality, and scope of each source. Response count alone does not create correctness.

Manual review is a controlled business decision: who may review, what data must be inspected, which cases can be overridden, and how many approvers are needed. Do not change `NO_MATCH` evidence to `MATCH` to hide an override. Store the review decision separately along with the reason, approver, and allowed operation scope.

## 14. Limits of atomicity with external truth

An internal transaction can guarantee that the snapshot, approval, limits, decision, and outbox remain mutually consistent. It cannot guarantee that state at an external source does not change right after the last check.

Therefore, define the **decision validity point**:

- Policy A: accept sufficiently fresh evidence at the time the payout-acceptance transaction commits.
- Policy B: require evidence to still be valid when the worker prepares to send the task to the provider.
- Policy C: require the source/provider to confirm the condition right at the moment the task is accepted for execution.

Under policy B, the operation must store the evidence and relevant expiration; the worker rechecks before sending if the queue was delayed. If the evidence has expired or the trust epoch changed, return the operation to an appropriate waiting state instead of executing with a stale snapshot. The state machine must define how limits are held or released in that situation.

Under policy C, merely querying and then calling another API still leaves a race window. Stronger guarantees require a contract supporting conditional checks at the execution source, appropriate reservations/permits, or a coordination protocol designed for that business flow. Do not claim TOCTOU is completely eliminated using only two consecutive HTTP requests.

Similarly, an outbox may be delivered multiple times. The worker needs a stable operation ID and the provider's idempotency mechanism if available. A timeout after sending does not prove the provider did not disburse funds; query/reconcile before creating a new task or releasing resources under an assumption of failure.

## 15. Operate sources as components whose trust can degrade

### 15.1. Observing decisions and source quality

Auditing should be sufficient to answer: **which evidence, from which source, under which policy authorized this operation?**

Useful fields include:

- Tenant, business object, business version, and operation ID.
- Attempt ID, evidence ID, source ID, environment, and source check ID.
- Verification kind, outcome, observation time, and decision time.
- Trust epoch, evidence profile version, and policy version.
- Rule that allowed, held, rejected, or routed to manual review.

Do not log raw tokens, credentials, full identity data, or account details in regular logs. If raw responses must be kept for investigation, use an encrypted store with access control and an appropriate retention policy. Digests help verify integrity but do not replace source authentication.

Monitor the `INCONCLUSIVE` rate, binding errors, unknown schemas, latency, data age, and unusual shifts in the `MATCH` rate. A source that suddenly returns matches for every request may have a mapping bug or incident; do not assess health solely via HTTP `200`.

### 15.2. Contract changes and key incidents

Contract changes can cause new statuses to be mapped incorrectly. Adapters should have controlled sample-data tests and reject/wait rules for unrecognized enums. Shadow/canary deployments for observation must not automatically grant authorization from an unapproved profile's results.

When a source or key shows signs of compromise:

1. Disable accepting new decisions for the affected scope.
2. Increment the trust epoch or apply the corresponding revocation policy.
3. Invalidate caches and unexecuted decisions according to incident policy.
4. Locate operations that relied on the source/key during the relevant window.
5. Re-verify, review, or reconcile based on the actual state of each operation.

An `enabled = false` table is insufficient if instances continue using stale configuration indefinitely. If strict ordering is required between disabling a source and accepting new decisions, the two paths must coordinate via locks/versions or appropriate fencing mechanisms. Also document clearly how tasks accepted before revocation are handled.

Planned key rotation differs from revocation due to suspected compromise. The overlap window accepting both old and new keys must be bounded in configuration; do not keep all historical keys trusted indefinitely.

## 16. Testing external verification abuse scenarios

The matrix below is a test specification for the illustrative design, not a claim that any system has run and passed these tests.

| Scenario | How to set up | Outcome to prove |
| --- | --- | --- |
| Client-forged evidence | Send `verified=true`, self-supplied URL, or crafted evidence ID | Execution condition is not granted |
| Source lacks authority | Certificate source returns `MATCH` for an account check | Wrong evidence type is rejected |
| Mixed environments | Use a sandbox check for a production payout | Rejected; no operation created |
| Wrong tenant/namespace | Use subject ref or evidence from another tenant | Not linked and no data leaked |
| Account changed after verification | Evidence for account version 3, payout uses version 4 | Requires re-verification or blocked per state machine |
| Content changed after approval | Increase amount or change beneficiary | Old approval/snapshot no longer grants authorization |
| HTTP success but different outcome | `200`, `COMPLETED`, `NO_MATCH` | Not treated as a verified match |
| New enum or schema | Missing `observedAt`, unknown result, or oversized response | Does not fall into a default allow branch |
| Wrong issuer/audience/token type | Valid JWT for another application or purpose | Evidence rejected |
| Key source substitution | Token points `jku` to caller-controlled location | Does not fetch or trust unconfigured keys |
| Invalid timestamps | Expired evidence or excessive future timestamp | Not usable at decision point |
| Masked data age | Received today but `observedAt` is too old | Age not extended from `receivedAt` |
| Source outage | Timeout, DNS failure, circuit breaker open | Hold/retryable error; does not auto-allow |
| Source conflict | A does not match, B matches | Apply conflict policy; do not arbitrarily pick favorable result |
| Wrong cache scope | Same person but changed account or check type | No cache hit granting improper authorization |
| Late old callback | Attempt version 12 returns after payout moves to version 13 | Store history if needed, but do not authorize new snapshot |
| Duplicate callbacks and requests | Send multiple notifications concurrently for one attempt | At most one business operation accepted |
| Source revocation | Increment trust epoch before decision acceptance | Old evidence does not pass active policy |
| Slow queue | Evidence expires before worker recheck step | Task not sent in violation of defined validity policy |
| Failure mid-writes | Stop after reserving limits but before outbox/decision | Roll back; no half-completed state remains |
| Provider timeout | Task may already have been executed | Do not create a new disbursement based solely on timeout |

TOCTOU tests require at least two independent threads/connections: one waiting on the source and one modifying the snapshot or revoking trust. Check committed state, operations, limits, and outbox; do not check HTTP status codes alone.

A core scenario:

```text
Given payout version 12 approved for account_42 version 3
And an attempt is waiting for verification of that exact snapshot
When the account is changed to account_99 and business version increments to 13
And the source returns MATCH for version 12's attempt
Then no release operation is created for version 13 from the old evidence
And no additional limits are reserved or disbursement tasks emitted
And the old evidence retains its provenance and history for investigation
```

Another scenario must distinguish source errors from negative results: a timeout must not create an operation, nor falsely store that the source concluded an account mismatch.

## 17. Design exercise and self-check questions

Choose an external verification source your application needs to integrate. Write a short specification containing:

1. The exact assertion the source is allowed to make and what it does not prove.
2. The identifier namespace, subject/object mapping, and how responses bind to requests.
3. The business snapshot, changes that invalidate evidence, and the effective decision point.
4. A decision table for match, mismatch, inconclusive, stale, and source unavailable.
5. Policies for caching, fallback sources, manual review, and trust revocation.
6. Transactions/constraints preventing duplicate operations and half-completed state.
7. Three test scenarios deliberately reusing valid evidence in the wrong context.

Then answer for yourself: if all `verified` flags in entities were removed, could the system still trace which evidence satisfied the condition for each operation? If not, clarify the evidence and decision model before expanding the integration.

A verification source should only provide conditions within its trusted scope. Final execution authorization must be derived from still-valid evidence together with internal invariants at the defined decision point.
