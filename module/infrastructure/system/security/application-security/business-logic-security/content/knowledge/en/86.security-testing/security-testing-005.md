# Replay Attack Test — Testing Request Replay Attacks

## 1. Objectives and Scope

A request that was once valid is not necessarily allowed to create effects multiple times. If the system accepts a replayed charge, refund, promotion redemption, or approval confirmation and continues executing it as a new operation, a caller can exploit a copy of an old request to break business rules.

A **replay attack test** tests the replay of an existing request, message, or authorization evidence to determine whether the system prevents unauthorized effects. What matters is observing business impact and access rights, not merely whether the server recognizes two identical requests.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, focusing on business invariants, state machines, object-level authorization, transactions, and idempotency. Scenarios use synthetic accounts, data, signing keys, and simulated services in a controlled test environment.

After this lesson, you will be able to:

- Distinguish replay attacks from valid retries, duplicate requests, and new operations.
- Translate business rules into replay test expectations.
- Test idempotency, nonces, timestamps, and signatures without treating a single protection layer as sufficient for all scenarios.
- Test replays after changes to permissions, state, revision, or after process interruption.
- Verify committed effects and external effects while protecting sensitive data in the test suite.

## 2. Distinguishing Scenarios Commonly Lumped Together as Replay

| Scenario | Characteristics | Expectation to Clarify |
|---|---|---|
| Valid retry | Client did not receive a result and resends the same intent | Track or return the prior outcome without adding effects |
| Duplicate message delivery | System redelivers the same event | Consumer does not reapply already-recorded effects |
| Malicious replay | Caller tries to reuse a request or evidence for extra gain | Create no out-of-policy effect, grant no extra permissions |
| New request with same content | User genuinely wants to perform the action a second time | Processed if domain allows and current preconditions hold |
| Mutated old request | Swaps key, ID, amount, object, or metadata | Cannot use mutation to bypass constraints or alter confirmed content |

A new money transfer with the same amount and recipient can be completely valid. Conversely, changing the idempotency key does not turn re-executing the same approved refund request into a new refund entitlement.

Nor must the system always return an error on a replay. An already-processed webhook may validly return success again so the sender stops retrying, provided no second effect occurs. In that case, a second success response is right behavior, whereas a second refund is the violation.

## 3. What Signatures, Tokens, and Secure Connections Do Not Guarantee on Their Own

A valid signature can prove that contents originated from a party holding the corresponding key and were not altered outside permitted bounds. An intact copy still retains a valid signature. Therefore, signature verification does not automatically prove a request is fresh, unused, or still compatible with the current business state.

Similarly:

- A protected connection does not stop an authorized client from resending its own request.
- An unexpired access token can usually be used across multiple requests; do not assume it is single-use evidence.
- An identifier inside a token prevents replay only if the contract and receiver actually enforce the corresponding rule.
- Browser anti-CSRF protections do not replace duplicate-transaction controls.
- A timestamp inside an acceptance window does not prove the message has never been processed during that window.
- An idempotency key does not grant permission to view results and does not replace object-level checks.

Tests must specify which layer defends what: integrity, origin, freshness, single use, action permission, or business effect count. A test where an invalid signature is blocked does not prove that replaying a validly signed request is safe.

## 4. Starting from Invariants and Business Identity

### 4.1. Writing the conditions to protect

Examples in an ordering and payment system:

1. Each approved refund request creates at most one corresponding refund.
2. Total effective refunds do not exceed the refundable amount permitted by policy.
3. A dossier may only be ordered against a revision meeting approval conditions.
4. Single-use confirmation evidence cannot be used for another object, principal, or action.
5. Result replay discloses data only to principals permitted to view it at access time per policy.
6. Expired requests or requests with modified contents produce no out-of-contract effects.

Do not over-broaden invariants. A transaction may validly be refunded in multiple installments; what must be blocked is replaying the same request or refunding beyond the remaining allowed portion, not necessarily every second refund.

### 4.2. Distinguishing identifiers

| Identifier | Illustrative Role | Risk if Misused |
|---|---|---|
| Request ID | Traces one technical invocation | Changing request ID makes the system treat an old effect as a new operation |
| Idempotency key | Identifies one operation within a defined scope | Rotating key to re-execute the same business entitlement |
| Event ID | Identifies one event from a verified source | Deduplicating only inside one instance or one endpoint |
| Business operation ID | Identifies a specific refund request, billing cycle, or usage right | Missing binding lets multiple entry points create multiple effects for the same right |
| Nonce | Value governed by freshness or single-use rules | Not bound to purpose or not consumed atomically |

Identifiers must be placed in their proper scope: organization, event source, operation type, or caller namespace per contract. The same string does not necessarily represent the same operation across all scopes; conversely, different request IDs can still point to one single business effect.

## 5. Preparing Scenarios and Replay Request Templates

### 5.1. Fixtures with a valid control case

Prepare a captured transaction of `1000000 VND`, an approved refund request `RF-1` for `300000 VND`, and a caller authorized to execute that request. Assume no other fees or transactions in the example.

The valid first execution must create exactly one refund of `300000 VND`, leaving `700000 VND` refundable. Replaying the same request must not change these values further.

This control is critical: if the first attempt is also blocked due to bad fixture permissions or state, a blocked replay proves nothing about anti-replay defenses.

### 5.2. Saving enough details to know what is being tested

A test request template might include:

```yaml
scenario: refund-request-replay
actor: Principal authorized to execute RF-1 in organization A
resource: Captured transaction of 1000000 VND
businessOperationId: RF-1
approvedAmount: 300000
currency: VND
idempotencyKey: key-for-RF-1
replayMode: Resend the same command after the first execution completes
expected:
  effectiveRefundCountForRF1: 1
  refundedTotal: 300000
  refundableRemaining: 700000
```

This is a descriptive template in the lesson, not a request to create an extra file. When signatures are involved, save the exact signed portion per the test contract. If the signature covers raw body bytes, parsing and re-serializing JSON can alter bytes and turn a replay test into an invalid-signature test.

Use synthetic data and test-only credentials. Never copy production tokens or embed signing keys, cookies, or private payloads in reports. Reproduction artifacts need appropriate retention limits and access controls.

## 6. Testing Exact Replay

Start with a replay that does not alter the request's meaning. You may vary tracking metadata if the contract defines it as outside identity or signature scope, provided you do so deliberately.

```text
given:
  RF-1 is approved for 300000 VND
  caller is authorized, transaction has sufficient remaining refundable amount
  K is the key for this execution of RF-1

when:
  send request executeRefund(RF-1, K)
  wait for final outcome and confirm success
  record committed data snapshot
  resend the same request one or more times
  wait for related operations to finish per contract

then:
  RF-1 still has exactly one effective refund
  total refunded on the transaction remains 300000 VND
  remaining refundable amount remains 700000 VND
  returned outcome obeys replay contract and access permissions
  no external effects are double-applied
```

Not every invocation has to return the exact same HTTP code or byte-identical body. The first call might be in progress while the next completes; request tracking codes may differ. Fields belonging to the completed business outcome—such as refund ID, amount, and currency—must reflect the original effect.

Seeing log entries or attempt counters increment is valid if that is designed behavior. The protected property is not "zero new records of any kind," but zero additional out-of-policy business effects.

## 7. Variant Matrix to Avoid Testing Only One Replay Path

| Variant | How to Test in the Test Environment | Core Expectation |
|---|---|---|
| Exact duplicate | Resend same content and identifiers | Create no extra effect |
| Change request ID | Keep intent, change technical tracking ID | Do not treat as a new execution right |
| Change idempotency key | Keep same already-used business operation ID | Business constraint still blocks re-execution if policy allows only once |
| Same key, changed amount | Key already bound to old command, payload has different meaning | Do not alter bound content, do not execute modified amount |
| Change object or organization | Swap ID in path, body, or nested data | Do not exceed permission scope or reuse evidence on wrong object |
| Replay via another endpoint | Use another integration path or feature producing the same effect | Entry points enforce the same business rules |
| Replay after restart | Clear in-memory state by restarting test component | Necessary processed evidence persists durably |
| Replay on another instance | Send copies to different instances in the test environment | Do not rely on a single instance's local deduplication set |
| New event for same transaction | Use different event ID yet same business effect | Handle per source and object rules without double-crediting |

For every variant, keep other preconditions sufficiently similar. If you swap the ID to a non-existent object, rejection does not prove the system protects an existing out-of-scope object.

Same key with different contents expects a conflict only once the key has been bound per contract. A malformed request rejected before registration may not have claimed the key yet; note that state clearly in the test.

## 8. Testing Nonces, Timestamps, and Signatures

### 8.1. Nonces only help when enforced per contract

If a confirmation evidence token is specified as single-use, test its valid first use and then replay the same nonce. Real effects must be observed, including when both submissions arrive concurrently.

Key properties:

- The nonce is bound to the purpose, principal or scope, and object required by design.
- Changing amount, revision, or recipient cannot reuse old evidence for new contents.
- Claiming or consuming the nonce withstands cross-instance concurrency.
- Used state is not lost solely because a process restarts.
- Unauthenticated or invalid requests cannot arbitrarily consume a real operation's nonce to lock out legitimate users.

Do not assume every nonce or token must be single-use. First determine the rules of the evidence type under test, avoiding applying single-transaction rules to an access token designed for multiple requests.

### 8.2. Time windows

For signed timestamps, generate timestamps inside the acceptance window, right on the boundary, too old, and too far in the future according to allowed clock skew. Use a controllable clock in the test environment rather than waiting long real durations or mutating the system-wide clock uncontrollably.

Verify all three points:

1. Is a validly signed request with an out-of-window timestamp handled per policy?
2. Does replaying multiple times inside the valid window produce extra effects?
3. Is modifying the timestamp without producing a new valid signature blocked?

Timestamps bound the period during which a copy may be accepted; they do not by themselves eliminate duplicates within that period.

### 8.3. Retention duration for anti-replay data

Retention for nonces or deduplication records must cover the entire window during which the same evidence can still be accepted, including clock-skew rules and related processing paths. Never pick retention intervals by guesswork.

For example, a test contract allows timestamps up to 30 seconds ahead of receiver time and accepts message ages up to 5 minutes. A message timestamped `10:00:00` can first be accepted at `09:59:30` and remain valid in age up to boundary `10:05:00`, depending on boundary-inclusiveness rules.

If the anti-replay record is purged 5 minutes after first receipt, it could disappear at `10:04:30` while a replay still falls inside the time window. Tests should deliberately construct that gap to verify evidence reuse protection.

Long-term business constraints may need to outlive the nonce window. Purging short-term deduplication data does not mean an old refund request becomes eligible to run again.

### 8.4. New envelope, same old event

An integration source may re-sign a redelivery with a fresh timestamp. When the contract allows this, test the same event ID or business effect inside a validly authenticated new envelope. Do not rely solely on the original signature or timestamp to detect already-processed events.

If event contents are modified out of contract, reject or handle the conflict properly. A valid signature from an authorized sender does not grant that sender permission to overwrite completed effect history.

## 9. Replay After Changes in Permissions, State, and Approvals

### 9.1. Revoked permissions

Let a user execute validly, then revoke read or action permissions via the system's mechanism and replay the old request. Separate two questions:

- Is an extra effect created?
- Is data disclosed that the caller is no longer permitted to see?

A mechanism returning cached idempotency results before checking disclosure authorization may prevent duplicate transactions while still leaking data. Operation lookup APIs, result download endpoints, and error messages must also be checked.

Revocation policies may have a specific effective point or published propagation delay. Tests must align with that commitment; do not assume every session, token, and cache changes instantaneously.

### 9.2. Modified revision

After revision 7 is approved, edit a critical field to create revision 8. Try replaying the old order placement command, old approval evidence, or a payload self-declaring the approved revision.

If the old operation never completed, re-accepting it must not create an order with revision 8 contents based on revision 7's approval. If the old operation already completed properly under the revision 7 snapshot, replay may only return the prior outcome per permissions—never creating an extra order or mutating historical contents to revision 8.

### 9.3. Terminal states and changed prices

Test replay after an object is cancelled, closed, or expired per policy. Distinguish returning the result of an already-executed effect from creating a new effect against the current state.

A completed charge result must not be recalculated into a different amount because current prices changed. Conversely, a new operation after data edits must check current price, permissions, and state; never use an old request as a pass to skip those checks.

## 10. Replay Around Transactions and Process Faults

Anti-replay is not just saving a `used` flag. When the flag is saved relative to the business effect determines both the risk of duplicates and the risk of dropping valid operations.

| Interruption Point | Risk | Expectation After Recovery and Replay |
|---|---|---|
| Before operation registration | Request not durably accepted | May be accepted per contract while still upholding invariants |
| After registration, before effect | Flag exists yet work is incomplete | Clear continuation or termination path; do not assume success |
| After data write, before commit | Business data incomplete | Uncommitted portion handled atomically per design |
| After commit, before response | Client unaware of success | Recognize prior outcome, do not re-execute |
| After external effect, before saving outcome | Charge or refund may have occurred | Track, reconcile, or replay with matching external ID |

For pure database effects, verify whether the operation record, business ledger, and required events are consistent upon commit. With external services, local database rollback does not undo a charge or refund on another system.

A high-value test lets the server finish committing while dropping the response, then resends the same operation. The expectation is recovering the result without increasing effect counts.

Never treat timeouts, network errors, or technical failures as proof that no effect occurred. Deleting a deduplication record and submitting a new transaction while state is unknown can itself cause duplicates.

## 11. Concurrent Replay, Delayed Delivery, and Out-of-Order Events

### 11.1. Multiple simultaneous copies

Have two independent tasks send the same request and identifier near-simultaneously. Use an entry sync barrier or time-bounded test control points to reach the contention window.

Verify registration and effect creation have no "both see unprocessed" gap. Read committed data after both operations reach terminal outcomes per contract. Sequential sends alone cannot test this scenario.

Control points must never force a lock-holding request to wait for another request to pass that same lock. When a correct implementation intentionally serializes, the test harness must allow arbitration to finish rather than inducing a deadlock.

### 11.2. Delayed messages

Replay a message after short-term records were cleaned up or after a worker restarts. Replay behavior must match committed windows, and active business limits must continue to hold.

If messages can be redelivered beyond key retention time, inspect the long-term recognition or object-level constraints provided by the design. Never conclude an old effect vanished simply because a deduplication table no longer has a matching row.

### 11.3. Out-of-order events

An older state event arriving after a newer one can regress an object's state or re-trigger side effects. Generate varied delivery orders per the source contract and check state machines, event versions, or corresponding reconciliation rules.

Do not sort events by client-declared timestamps and treat that as trustworthy order. Rely on identifiers, versions, or the source of truth the system actually commits to using.

## 12. Oracle: What Proves a Replay Caused No Harm?

An oracle is the basis for deciding pass or fail. For replay, observe multiple layers rather than reading only the response.

| Layer | Illustrative Evidence |
|---|---|
| API | Result matches contract; leaks no unauthorized data |
| Operation | Single business identity, bound contents unaltered |
| Business ledger | Charge/refund count, total value, and conservation equations accurate |
| Object | State, revision, approval, and owner accurate |
| External integration | Accepted effect count accurate, external IDs consistent |
| Events | No extra out-of-policy logical effects on redelivery |
| Audit | Required trail present without logging secrets |

Distinguish service call count from effect count. An external service with a deduplication contract may be called multiple times for one operation while creating only one refund. Asserting "called exactly once" can falsely fail a valid retry design.

Conversely, a single internal idempotency row does not prove only one refund exists externally. The integration simulator should record both request identifiers and accepted effects.

For asynchronous workers, define the observation endpoint and wait under a bounded condition. Timing out with an unclear outcome is a failure or requires investigation; do not mark safe just because no duplicate row appeared on the first query.

Snapshots must read committed data through an appropriate context. Outer test transactions or framework caches can hide real state if uncontrolled.

## 13. Full Example: Same Refund Request, Multiple Submission Paths

Use the `1000000 VND` transaction fixture, `RF-1` approved for `300000 VND`, and a simulated refund integration.

1. Execute `RF-1` with key `K1`; the external service confirms one refund.
2. Replay `RF-1, K1` verbatim; verify refunded total does not increase.
3. Resend the same `RF-1` with a new request ID; verify it is not treated as a new refund right.
4. Send `RF-1` with key `K2`; the single-use constraint for the refund request must still block a second refund.
5. Replay the completion notification from the integration; do not credit the internal ledger again.
6. Restart the worker and query; historical outcomes remain consistent and are disclosed only per permissions.

Expectations after these steps:

```text
effective refund count for RF-1 = 1
transaction refunded total = 300000 VND
remaining refundable = 700000 VND
```

Next, create an independent, validly approved request `RF-2` for `200000 VND`. If policy allows installment refunds, executing `RF-2` must succeed, bringing total refunded to `500000 VND`, with `500000 VND` remaining refundable.

The `RF-2` control catches overly broad deduplication, such as banning every second refund on the same transaction. The right mechanism recognizes the already-used business entitlement while preserving the transaction's aggregate limit.

In automated test suites, split variants into independent cases where possible so a failure in one step does not mask later steps. Keep a few deliberate long sequences for history-dependent risks, restarts, or recovery.

## 14. Automation and Generating Meaningful Variants

Place tests at the layer sufficient to prove the risk:

- Unit or domain tests for business-request, state, and revision constraints.
- Integration tests with an appropriate database for atomic registration, transactions, restarts, and concurrency.
- API tests for key scope, permissions, tampered payloads, and response contracts.
- External integration tests for signatures, timestamps, duplicate messages, timeouts, and reconciliation.
- Selected end-to-end flows for sensitive effects crossing multiple components.

With property-based testing, you can generate replay counts, delays, metadata mutations, principals, initial states, and fault points. The core property is that effects never exceed the operation's entitlement while valid execution can still complete.

Pseudocode example:

```text
forAll validRefundRequest, replayHistory:
    initializeIsolatedFixture(validRefundRequest)
    executeOneValidOperation()
    runHistoryWithDuplicatesDelaysAndControlledFailures(replayHistory)
    awaitContractualCompletion(deadline)

    assert effectiveRefundsForBusinessRequest <= 1
    assert totalRefunded <= allowedRefundTotal
    assert noUnauthorizedResultDisclosure
    assert completedValidOperationIsNotLost
```

Generators must produce enough cases that actually reach the anti-replay mechanism. If most payloads fail signatures or formatting upfront, tests prove little about replaying a valid request.

When shrinking counterexamples, preserve operation identity, scope, and critical fault points. If shrinking turns a replay into two independent new operations, the result no longer tests the same property.

Save seeds, shrunk inputs, and fault schedules sufficient for reproduction. With concurrency, a seed does not always reproduce OS scheduling; add appropriate milestones or control points.

## 15. False Conclusions to Avoid and How to Report Bugs

| False Conclusion | What Is Missing |
|---|---|
| "It has a signature so it cannot be replayed" | An intact copy retains a valid signature |
| "It has a timestamp so it runs only once" | Multiple copies can still fall inside the same window |
| "The second call returned an error so it is safe" | The effect may have occurred before returning the error |
| "The second call returned success so it is buggy" | It may merely confirm the old outcome without adding effects |
| "Changing the key makes a valid new transaction" | The same business entitlement may already be spent |
| "One deduplication row is enough" | Business data and external integration may be inconsistent |
| "Purging old records allows re-execution" | Long-term effects and business limits still persist |
| "Knowing the key allows reading the result" | Principal and object permissions still must be checked |
| "No immediate duplicate row means pass" | A worker or message might still create the effect later |

A bug report should state the violated invariant, preconditions, synthesized or secret-redacted request, replay sequence, expected result, actual result, and committed evidence. If external effects occurred, include test operation IDs and outcomes from the corresponding simulator or test environment.

Distinguish system bugs from bad fixtures, flawed oracles, and environment-induced indeterminate results. Never alter expectations to accept current behavior just to make tests green. If policy legitimately changes, update invariant statements and related controls together.

When a real bug is found, keep the minimal reproduction case for regression, check sibling entry points producing the same effect, and re-run at a layer observing the failure boundary. Do not retest only the UI if the bug resides in a transaction or consumer.

## 16. Checklist for Replay Attack Tests

- Identified a single valid operation and the business entitlement it consumes.
- Distinguished request ID, idempotency key, event ID, nonce, and business operation ID.
- Included a successful first execution as a control, plus a valid new operation when domain allows.
- Tested exact replay, changed metadata, and rotated keys holding the same business entitlement.
- Tested modified contents, different scopes, and relevant alternate entry points.
- Verified timestamp windows, nonce bindings, and signatures strictly per contract.
- Tested restarts, multiple instances, and concurrent duplicates if part of deployment.
- Tested replay after changes to permissions, state, price, or approved revision.
- Injected faults around commit and external effects where they affect outcomes.
- Read committed data, business ledgers, and required integration effects.
- Defined the observation endpoint for asynchronous processing.
- Protected credentials, signing keys, and sensitive data in reproduction artifacts.

A replay attack test is valuable when it proves old requests cannot create extra entitlements or out-of-policy effects while still permitting valid retries and new operations. Conclusions must rest on business identity, committed state, and real effects across the entire processing flow.
