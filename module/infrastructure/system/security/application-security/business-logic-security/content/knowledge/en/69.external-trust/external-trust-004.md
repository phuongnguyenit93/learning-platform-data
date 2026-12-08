# External response freshness

## 1. A response from the right source may still be unusable

A system often queries external services to determine pricing, limits, inventory, payment status, or transaction conditions. A response may be well-formed, come from the right partner, and carry a valid signature, yet describe a state that is no longer valid.

**External response freshness** is determining whether a response is still sufficiently recent, matches the right context, and remains valid at the moment the application uses it to make a decision. "Just received" does not mean "just observed." A newly arrived response may have been sitting in a cache, queue, or retry process beforehand.

In business logic security, an abuser might hold onto an old promotional price, reuse a check result from another order, delay an approval response, or let an old result overwrite a new rejection. Therefore, freshness must be tied to invariants, state machines, object-level permissions, transactions, and idempotency.

The goal of this lesson is to design response acceptance conditions, expiration and concurrency handling, and test abuse paths that cause an application to use old data to execute new actions.

### Running scenario

A commerce platform queries a risk-check service before allowing processing of order "order-81" belonging to tenant "t-acme". The result is meaningful only for:

~~~text
tenant = t-acme
order = order-81
order_revision = 12
amount_minor = 1250000
currency = VND
beneficiary = merchant-9
operation = AUTHORIZE_ORDER
~~~

Amounts use minor units per the currency contract; never interpret an integer without currency and unit rules.

The first check approves. Later the order changes recipient or amount, and the new check rejects. If the first response arrives late and transitions the order to APPROVED, the application has violated logic even though both responses were sent by the real partner.

The expirations, status names, and schemas below are illustrative designs, not universal parameters for all external services.

## 2. Separate four questions before trusting a response

| Question | What must be proven | Cannot be inferred from |
| --- | --- | --- |
| Right source and integrity? | Right endpoint/issuer, authentication mechanism, and protected content | HTTP 200 status or valid JSON |
| Right context? | Right tenant, object, operation, input, and check attempt | Just an arbitrary request ID |
| Still sufficiently fresh? | Data age and validity fit active policy | When the application just received the response |
| Still sufficient to execute the action? | State, permissions, and business commitments still allow transitioning | Valid signature or unexpired TTL |

A fresh response belonging to another tenant must be rejected. A response for the right order calculated on an old amount is also unusable. An unexpired response still does not restore transaction rights to a locked account.

Freshness is one condition within the overall decision:

~~~text
Response may be used to transition state
  = valid source/integrity
  AND valid context binding
  AND sufficiently fresh per policy
  AND matches active check attempt
  AND current state and permissions allow
  AND same business effect has not already been created
~~~

A signature does not guarantee the partner read the latest data. If the source misbehaves, is compromised, or merely re-signs cached data without declaring observation age, the application cannot manufacture missing freshness evidence on its own.

## 3. Understand timestamps accurately

| Timestamp | Meaning | Source |
| --- | --- | --- |
| requested_at | When the system sent the request | Application server |
| observed_at | When the business data was observed by the source | Partner with clear semantic contract |
| issued_at | When the response or decision was issued | Partner |
| signature_created_at | When the signature was created | Verified signature metadata |
| expires_at | Until when the source allows using the response | Partner |
| received_at | When the application received the response | Application server |
| decided_at | When the application evaluates conditions to decide | Server at decision point |
| business_valid_until | When a quote, reservation, or specific right expires | Authoritative source for that commitment |

These timestamps do not substitute for one another:

- A new issued_at can wrap an old observed_at.
- A new received_at does not reset data age.
- A new signature does not extend an expired quote.
- A far-future expires_at must not loosen the application's own max-age.
- requested_at proves when the query was asked, not that the source read state after that point.

If JWTs are used, RFC 7519 distinguishes exp, nbf, and iat; iat is when the token was issued. Token age does not automatically become the age of the business data the token describes. Integration profiles must specify required claims and verification rules. [RFC 7519, section 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

If a partner does not provide a trustworthy observed_at, clarify whether they guarantee "data read at request processing time," "data may lag by at most X," or only return a snapshot with no lag bound. Do not populate observed_at with received_at to make responses look fresher.

### Wall clocks and monotonic clocks

Use UTC time with agreed format, precision, and value bounds. Reject timestamps with wrong units, invalid format, missing timezone, or integer overflow.

Wall clocks are suitable for comparing against external timestamps and storing evidence. Monotonic clocks are suitable for measuring timeouts, processing durations, and remaining budgets within one process. Do not store System.nanoTime to compare across machines or use across restarts.

Clock skew must be monitored. When exceeding trust bounds, sensitive decisions should move to a waiting state or controlled exception flow. Do not increase clock-skew tolerance indefinitely just to make checks pass. A deadline stored as wall-clock time also needs a policy for backward clock steps; monotonic timers and monitored time sources help detect issues, not completely replace cross-machine time semantics.

## 4. Define the usage window via local policy

A freshness policy must specify:

| Attribute | Question to answer |
| --- | --- |
| Decision type | Used for display, approval, or executing which action? |
| Authority | Which source has authority to confirm this data? |
| max_data_age | How old is observed data allowed to be at most? |
| max_response_validity | What is the longest response validity the source may grant? |
| clock_uncertainty | What maximum clock skew is trusted? |
| request_deadline | When does the local check attempt time out? |
| Required binding | Must match tenant, object revision, amount, and which fields? |
| Reuse scope | Single command only or conditionally reusable? |
| Unknown behavior | On expiration, source loss, or clock error, which step follows? |

Values are chosen server-side based on risk and source contract, not taken from user requests. Policy for displaying reference prices may differ from policy for locking payment. Do not apply the same arbitrary TTL to every action.

### A conservative calculation

Assume source timestamps are authenticated and observed_at and issued_at use the same clock per contract; clock skew between source and application does not exceed delta. The illustrative design uses:

~~~text
data_deadline     = observed_at + max_data_age - delta
response_deadline = expires_at - delta
signature_deadline = signature_expires_at - delta   (if profile includes it)
business_deadline = business_valid_until - delta    (if present)
local_deadline   = request_deadline

effective_deadline = min(applicable deadlines)

Accept on timing only when:
  now < effective_deadline
~~~

Subtracting delta reflects a conservative policy: if the source clock runs fast, the response may actually expire earlier than the represented timestamp. This is a choice in this lesson for sensitive decisions, not a mandatory JWT or HTTP formula.

Timestamps too far in the future must be blocked separately. Do not subtract age into a negative number and conclude "not yet stale." Check chronological ordering, validity bounds, and profile-required timestamps.

An implementation that chooses to add tolerance to expiry must recognize it is accepting a window past the nominal deadline. Do not add grace periods in multiple places while claiming data is guaranteed not to be stale.

### Deadline calculation example

~~~text
observed_at        = 03:15:00.000Z
issued_at          = 03:15:00.200Z
expires_at         = 03:15:10.000Z
max_data_age       = 5 seconds
delta              = 0.200 seconds
request_deadline   = 03:15:06.000Z
No earlier additional deadlines.

data_deadline      = 03:15:04.800Z
response_deadline  = 03:15:09.800Z
effective_deadline = 03:15:04.800Z
~~~

A decision at 03:15:03.000Z can pass the timing condition. Exactly at 03:15:04.800Z it fails because the rule uses strict less-than. If the response sits in a queue until 03:15:05.000Z, it must not be used even though its expires_at runs until second 10.

Policy must state whether the check point is at receipt, at decision time, at source confirmation, or another point. Checking at receipt is insufficient for an action executed many seconds later.

## 5. Bind responses to the exact transaction

An illustrative envelope, after authentication and integrity protection:

~~~json
{
  "schema_version": 1,
  "issuer": "risk-provider-a",
  "audience": "order-service",
  "response_id": "rsp-551",
  "request_id": "risk-req-703",
  "nonce": "example-server-generated-random-value",
  "attempt_epoch": 3,
  "tenant_id": "t-acme",
  "subject_id": "order-81",
  "subject_revision": 12,
  "operation": "AUTHORIZE_ORDER",
  "input_digest": "sha256:example",
  "decision": "ALLOW",
  "source_version": 104,
  "observed_at": "2026-11-22T03:15:00.000Z",
  "issued_at": "2026-11-22T03:15:00.200Z",
  "expires_at": "2026-11-22T03:15:10.000Z",
  "policy_version": "risk-model-9"
}
~~~

This is not a complete JWT or signature header example. Fields carry trustworthy value only when the profile's authentication mechanism protects them alongside the decision result.

Application-created pending requests must store a random nonce, tenant, object, revision, operation type, input digest, attempt epoch, and deadline. When the response arrives, match it against that pending record; do not merely match two values both submitted by the client.

The input digest should cover all attributes affecting decision meaning: amount, currency, recipient, cart, promotional terms, or relevant permission scopes. Canonicalize data deterministically before hashing; do not use hashing as a substitute for permission checks or to hide guessable inputs.

Issuer and audience must be verified against trusted configuration. Do not take arbitrary URLs or verification keys from a response and make network calls following those instructions. Do not accept a valid signature from another partner simply because the same algorithm is used.

If using HTTP Message Signatures, the profile must require all necessary components to be signed and protect the body via an appropriate digest mechanism; signing only the timestamp does not protect the result in the body. RFC 9421 also describes nonces and replay risks: a valid signature can still be reused if binding is missing. [RFC 9421, section 7.2](https://www.rfc-editor.org/rfc/rfc9421.html#section-7.2).

Nonces link a single exchange, but do not force the partner to observe fresh data. The partner can still return old cached data inside a freshly signed envelope; an observed_at or source-lag contract is needed to evaluate that case.

## 6. Replay, retries, and out-of-order responses

Freshness, anti-replay, and idempotency solve different problems:

| Mechanism | Purpose | What it does not solve |
| --- | --- | --- |
| TTL/max-age | Bound data usage window | Reusing the same response multiple times within the window |
| Nonce/request binding | Tie response to a specific request | Duplicate side effects if two workers process concurrently |
| Idempotency | Create no extra effects for the same command | Stale response content or wrong object |
| Attempt epoch | Invalidate superseded check attempts | Latest state at the source if the source offers no guarantee |
| Source version | Detect regressions per source ordering | Absolute age and unknown source changes |

### A pending check completes only once

Do not mark a nonce used first and update the order in a separate transaction. If the latter fails, legitimate retries may be blocked while the order remains unprocessed.

Within the same local transaction, bind the response to the pending check, verify state, update the order, complete the pending check, and write audit/outbox records. Unique constraints or conditional updates ensure only one worker consumes the result.

The same response arriving again after commit can be identified as a duplicate and return the prior outcome; do not create another decision or side effect. If the same response_id arrives with a different payload, treat it as an inconsistency or integrity violation; do not overwrite the original.

### Old check attempts must not beat new ones

~~~text
A: attempt_epoch=2, input revision=12, response arrives late
B: attempt_epoch=3, input revision=13, response arrives first

B has started and is declared the active check attempt
=> A's response must not complete B or modify revision 13.
~~~

When starting a replacement check attempt, increment the epoch and persist state atomically. If only transport-retrying the exact same exchange, request/nonce may be kept per contract. If creating a new business observation, create a new attempt and explicitly invalidate the old attempt.

Source versions are compared only within the same ordering domain, such as same issuer, subject, and stream epoch defined by the source. Do not compare version numbers across two different providers or two different accounts. Issue timestamps do not replace sequence/version.

A version lower than the already-accepted watermark is a regression candidate; the same version with different content is an inconsistency. A higher version can still be stale or belong to wrong input. Do not assume local state knows the source's latest version merely because it knows a previously received version.

## 7. Apply responses through a state machine and transactions

An illustrative local state machine:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CHECK_PENDING: Lock input and create pending check
    CHECK_PENDING --> READY_FOR_CONFIRMATION: Valid ALLOW, still sufficiently fresh
    CHECK_PENDING --> REJECTED: Valid DENY
    CHECK_PENDING --> RECHECK_REQUIRED: Expired or input changed
    CHECK_PENDING --> CHECK_UNKNOWN: Timeout or missing evidence
    CHECK_UNKNOWN --> CHECK_PENDING: Controlled recheck
    RECHECK_REQUIRED --> CHECK_PENDING: Create new attempt
    READY_FOR_CONFIRMATION --> RECHECK_REQUIRED: Basis expired or input changed
    READY_FOR_CONFIRMATION --> CONFIRMING: Eligible to execute
    CONFIRMING --> COMPLETED: External result confirmed
    CONFIRMING --> RECONCILING: External result unknown
    RECONCILING --> COMPLETED: Reconciliation succeeded
    RECONCILING --> REJECTED: Confirmed impossible to execute
~~~

READY_FOR_CONFIRMATION is not an inventory or payment commitment. It only states the risk check qualified at the local decision point. At CONFIRMING, conditions that policy requires to remain valid must be re-evaluated.

When an order changes decision-affecting fields, increment revision and invalidate existing pending checks or bases in the same transaction. Do not check freshness only in the controller and let the service continue using an object that may have changed.

### Java pseudocode: accepting a check result

The snippet below illustrates processing boundaries, not a complete compilable program:

~~~java
ApplyResult acceptExternalResponse(byte[] raw) {
    // Size limits, strict parsing, schema and signature verification.
    VerifiedEnvelope response = verifier.verify(raw);

    return unitOfWork.inTransaction(() -> {
        PendingCheck check = checks.lockByTrustedRequestId(
            response.issuer(), response.requestId());

        Order order = orders.lockByTenantAndId(
            check.tenantId(), check.orderId());

        authorization.requireCurrentDecisionRights(check, order);
        response.requireBindingTo(check); // Nonce, tenant, input, operation...
        trustPolicy.requireIssuerStillAccepted(response);

        if (check.isCompleted()) {
            check.requireSameAcceptedResponse(
                response.responseId(), response.payloadDigest());
            return ApplyResult.alreadyApplied(check.savedResult());
        }

        check.requirePending();
        check.requireEpoch(order.activeCheckEpoch());
        order.requireRevision(check.orderRevision());
        order.requireState(CHECK_PENDING);

        FreshnessPolicy policy = policies.forDecision(
            check.operation(), order.riskClass());
        sourceVersions.lockAndRequireNotOlder(response);

        // Read time after waiting for relevant locks.
        Instant decisionTime = trustedClock.instant();
        FreshnessDecision freshness = freshnessValidator.requireUsable(
            response, check, policy, decisionTime);

        if (response.decision() == ALLOW) {
            order.markReadyForConfirmation(
                response.responseId(), freshness.effectiveDeadline());
        } else if (response.decision() == DENY) {
            order.rejectFromCurrentCheck(response.responseId());
        } else {
            throw new UnsupportedDecision();
        }

        checks.completeOnce(check, response, order.result());
        sourceVersions.recordAccepted(response);
        orders.save(order);

        AuditRecord record = audit.externalDecisionApplied(
            order, check, response, policy, freshness, decisionTime);
        auditRepository.insert(record);
        outboxRepository.insert(record);

        return ApplyResult.applied(order.result());
    });
}
~~~

VerifiedEnvelope is immutable authenticated data; it is not JSON self-labeled "verified" by a client. requireBindingTo checks the entire required context. Looking up the pending check by request ID only identifies the candidate; it does not replace signature, issuer, and binding verification.

freshnessValidator must check a healthy clock source, required timestamps, chronological ordering, future skew, max validity, and effective deadline per policy. sourceVersions is meaningful only if the partner provides a comparable version domain; do not synthesize ordering from a random ID.

Order-editing, epoch-changing, and response-applying paths must use consistent lock/version strategies. If relevant authorization resides in an external service, a dedicated versioning or revocation protocol is needed; remote checks do not automatically share a transaction with the local database.

### Check at the right point in time

A request may receive a response before the deadline yet wait on locks until after the deadline. Therefore, sample time right before the decision point, after steps that can wait long. For databases whose time functions remain fixed at transaction start, understand those semantics before using them for expiration checks.

Even checking inside a transaction does not guarantee the commit timestamp precedes the deadline: the process can pause after the check statement. Design must define the guarantee at the local decision point and bound processing duration; if the external source must confirm validity at execution time, use an authorization/confirmation protocol at the source.

An already-applied result delivered as a duplicate does not need to be treated as a new decision. "Already processed" may be returned even after the response deadline has passed, provided it only reads the prior result with current permissions and does not reactivate the order or emit additional side effects.

### Error paths must also have explicit states

An expired response must not default the order to ALLOW. It can record RECHECK_REQUIRED via a separate locked command, or schedule a quota-bounded recheck. A response with an invalid signature or binding must not mutate the order per the content it claims.

If mandatory audit/outbox records share the transaction, failures writing them roll back applying the decision. Rejection or rollback events need a separate security event channel, because audit rows inside a rolled-back transaction will not persist.

## 8. Caches must not turn old data into new data

HTTP caches and application caches address data reuse, not business policy decisions.

RFC 9111 defines HTTP freshness via response age and freshness lifetime. no-cache requires revalidation before reuse per its semantics; no-store forbids storing in cache. They are not the same directive. [RFC 9111, sections 4.2 and 5.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.2).

A fresh HTTP response does not prove the risk data inside is sufficiently recent for a transaction. Conversely, data retained for audit does not mean it may continue serving as a basis for decisions.

### Common caching mistakes

| Mistake | Why it is dangerous | How to design |
| --- | --- | --- |
| Resetting TTL on every read | Old responses live forever under traffic | Preserve the evidence's absolute deadline |
| Writing a new received_at on cache copy | Hides the age of source data | Preserve original observed_at, issued_at, and provenance |
| Using only customer ID as cache key | Mixes tenants or operations | Key includes all required context dimensions |
| Caching ALLOW for any amount | Small-input result used for large input | Bind input digest and decision policy |
| stale-while-revalidate for sensitive decisions | Allows operations on expired bases | Use stale only for policy-permitted purposes |
| Refresh fails yet sets new TTL | Turns source error into new validity window | Do not extend data without new evidence |
| 304 causes app to update observed_at | Representation validation is not necessarily a new business observation | Preserve semantics per source contract |

Do not cache verdicts as just a boolean and a local cache timestamp. Cache entries must retain issuer, subject/input binding, observation age, source expiry, policy version, and required provenance.

Cache keys must include tenant, subject, operation, input revision/digest, and appropriate permission or policy domain. Avoid putting raw secrets in keys. Check current permissions before use; a cache hit does not sustain revoked permissions.

Do not attempt to reuse a response carrying a single-use nonce from request A for request B by patching the request ID. If reusing a source result is permitted, the profile must define a reusable evidence form with its own scope, and the application enforces policy on each use.

### 304 responses and invalidation events

HTTP confirmation that a representation has not changed does not automatically mean the business check just re-ran on authoritative data. For instance, the source may revalidate the same old snapshot document. Update the observation timestamp only if the source contract provides corresponding evidence.

Invalidation notifications reduce latency, but can arrive late or be lost. Combine versions and deadlines; do not treat not having received an invalidation as proof permissions remain valid forever.

## 9. Fresh enough does not guarantee external state stays unchanged

Suppose a source reports one item left in stock at 10:00:00 with a two-second TTL. Two orders querying simultaneously can both see available stock and both commit within that window. Neither response is stale, yet the system can oversell inventory.

Similarly, a just-read available limit is not authority to debit; an observed payment status does not replace the required confirmation or reconciliation operation.

| Need | Mechanism required beyond freshness |
| --- | --- |
| Guarantee stock hold | Reservation with ID, quantity, owner, and hold expiry |
| Lock price for transaction | Quote bound to input, currency, expiration, and confirmation rules |
| Execute debit/transfer | Source-idempotent command checking state and limits |
| Apply against right source version | Compare-and-set or precondition enforced by source |
| Coordinate multiple systems completing | State machine, saga/compensation, and reconciliation |

Applications should distinguish three kinds of evidence:

- **Observation:** the source saw a state; that state may change immediately afterward.
- **Decision:** the source approved a request within a specific scope and window.
- **Commitment:** the source reserved resources or committed to accept an operation meeting defined conditions.

A risk decision is not implicitly an inventory commitment. Contracts must clarify which conditions are guaranteed until expiration and which are merely observations.

### Do not hold database transactions across network calls

Do not hold database locks while waiting on a partner assuming both systems commit atomically. A network call can time out even though the external operation succeeded; rolling back the local transaction does not undo the external system.

A typical flow:

1. Local transaction locks input, creates an operation ID, and transitions to CONFIRMING.
2. Worker executes the external command with a stable idempotency key.
3. Source verifies quote/reservation/precondition at execution time.
4. Local transaction records the confirmation result for the exact operation and state.
5. If the outcome is unknown, transition to RECONCILING and query/reconcile by operation ID.

Outboxes deliver commands durably, but jobs sitting long in an outbox can still miss deadlines. Workers must check conditions at processing time, not just at enqueue time.

Do not generate a new idempotency key to retry an operation that may already have succeeded. Preserve operation identity to determine the outcome; generating a new decision must be a controlled new business step.

## 10. On expiration, timeout, or source outage

Do not collapse all outcomes into true/false. Distinguish:

| Outcome | Meaning | Typical behavior |
| --- | --- | --- |
| ALLOW_FRESH | Basis valid at decision point | Advance step if other conditions also hold |
| DENY_FRESH | Source denied for current context | Reject or transition to specified workflow |
| STALE | Evidence exceeded application's allowed window | Recheck; do not use to grant new permission |
| CONTEXT_MISMATCH | Wrong tenant, input, operation, or epoch | Block; investigate if abuse indicators exist |
| UNVERIFIABLE | Cannot verify source/integrity/schema | Do not use as basis |
| UNKNOWN | Outcome unknown due to timeout/source loss | Hold in waiting state or reconcile |

The names above are an application model. Do not infer ALLOW solely from HTTP 200, and do not infer an external operation did not run solely from HTTP 500 or timeout.

"Fail closed" for sensitive steps means not performing an action when required basis is missing. It does not necessarily mean cancelling the order, permanently rejecting the customer, or returning a cryptic error. Waiting states, bounded retries, and manual review flows often preserve both safety and availability.

If operational exceptions exist, they need dedicated roles, reasons, scope, expiration, and appropriate approvals; an exception is a new audited decision, not editing an old timestamp to make a response pass.

DENY results also need freshness. An old denial should not lock new transactions indefinitely unless source policy specifies it as an active block with its own lifecycle.

Retries use backoff, jitter, attempt limits, and a business deadline. When insufficient remaining time exists for a useful attempt, transition to an appropriate state instead of extending request_deadline indefinitely. Prevent abuse with quotas per tenant, object, and operation; callers must not force infinite checks hunting for a favorable outcome.

## 11. Auditing and observing freshness

To investigate why the application accepted a response, retain the decision data and the policy actually applied.

| Group | Data to record |
| --- | --- |
| Object | Tenant, subject ID, local revision, operation ID |
| Check | Request ID, attempt epoch, response ID, issuer |
| Binding | Input digest, operation type, verified audience |
| Timing | Observed/issued/received/decided times, applicable deadlines |
| Policy | Policy ID/version, max age, clock uncertainty |
| Source version | Version and ordering domain, if present |
| Result | Accepted/duplicate/stale/mismatch/unknown and reason code |
| Links | Audit ID, trace ID, outbox ID, external operation |

Do not log tokens, keys, full personal profiles, or sensitive raw responses solely to prove freshness. Store minimal digests and metadata, plus separately protected evidence copies if investigative needs require them. Redaction configurations must cover error logs, retries, dead-letter queues, and exports.

Do not trust client-declared timestamps or actors. decided_at is recorded by the deciding server; observed_at is stored with its confirming source rather than presented as a fact directly observed by the application.

Monitor:

- Data age at decision time and latency from receipt to application.
- Expiration rate in queues or while waiting on locks.
- Stale responses arriving after newer attempts, duplicates, and context mismatches.
- Abnormal clock skew, future timestamps, and parse errors.
- Caches returning data no longer eligible for the decision type.
- Number of operations in CHECK_UNKNOWN or RECONCILING and how long they are stuck.

Metrics do not replace object-level audits. When policy changes, you need to know which policy a decision actually applied, rather than recomputing history with current config and claiming that is what the system did.

## 12. Testing logic attack scenarios

Do not use real wall time and long sleeps to test TTLs. Inject controllable clocks, fake providers, test queues, and barriers/latches for races. Each case must verify API response, order state, business effect count, and audit evidence.

| Scenario | How to test | Assertion needed |
| --- | --- | --- |
| Expired replay | Resend validly signed ALLOW after deadline | No new permission granted, reason STALE |
| In-window replay | Two workers apply same response concurrently | Single state transition, no duplicate outbox |
| Wrong tenant | Use valid response from tenant A for B | Cannot read/modify B's order via response content |
| Wrong amount/currency | Change input after sending check | Revision/digest mismatch; new check required |
| Wrong recipient | Keep amount but change beneficiary | Old decision invalidated |
| Out-of-order | Old attempt ALLOW arrives after new attempt DENY | Old ALLOW does not overwrite active result |
| Fresh signature, stale data | Fresh issued_at but observed_at past age limit | Signature age not used as data age |
| Future timestamp | observed_at or signature time exceeds bound | Negative age not treated as valid |
| Overly long source expiry | Far expires_at but short max_data_age | Local policy still enforces bound |
| Expiry boundary | Test right before, at, and after effective deadline | Behavior matches declared comparison operator |
| Lock wait | Received before deadline, held on lock past deadline | Rechecked after acquiring lock |
| Queue wait | Delay job/outbox item so it runs late | Decision not applied merely because it was fresh at enqueue |
| Sliding TTL cache | Read/copy repeatedly past original expiry | Age not extended by reads |
| Failed refresh | Source fails after entry expires | received_at/TTL not altered to grant permission |
| Cross-context cache | Same customer ID in two tenants or two inputs | Verdict not shared out of scope |
| Rollback on consumption | Inject error after consuming pending check | Order, consumption, audit/outbox all roll back |
| Inconsistent response ID | Same ID but different body | Blocked and inconsistency event recorded |
| Regressing source version | Send version lower than watermark in same domain | Not overwritten with older state |
| Clock stepped back | Move clock beyond trust threshold | Evidence usage window not silently extended |
| Unknown external commit | Source executes then drops response | RECONCILING, not retried with a new operation |
| Revoked permission | Lock account/grant while check is in flight | External ALLOW does not bypass current permission |
| Source lacks observed_at | Returns only result and HTTP Date | Unguaranteed data freshness not asserted |

For post-commit duplicate tests, intentionally drop the returned response and resend. The result must only read back the prior effect without extending deadlines for a new application.

For concurrency tests, verify consumption row counts, transition counts, and outbox event counts, not just HTTP status codes. For external operations, fake providers must simulate "executed but client timed out" to test idempotency and reconciliation.

## 13. Analyzing a hypothetical real-world bug

A development team stores risk check results like this:

~~~text
cache[customer_id] = {
    approved: true,
    checked_at: most recent cache read time
}
~~~

At checkout, they accept if checked_at is within five minutes of now. This code has three independent flaws:

1. checked_at updates on every read so an old result can live forever.
2. Cache key lacks tenant, amount, beneficiary, or input revision.
3. Boolean approved drops request/attempt identity, source, and timing basis.

Setting a shorter TTL does not fix the other two binding flaws. Adding a signature to the boolean also does not make it valid across every order.

A possible fix includes:

- Create a pending check bound to the exact input and epoch.
- Retain observed_at, source expiry, and verified metadata.
- Compute effective deadline per server policy.
- Verify binding, permissions, state, and freshness at the decision point.
- Apply the result once in a transaction with audit/outbox.
- Use confirmation/reservation protocols when execution requires source commitment.

If the partner does not provide evidence of data age, change the integration contract or choose a workflow relying only on guarantees they truly provide. Do not mask that gap with a local timestamp field.

## 14. Design completion criteria

- Each decision type has its own freshness policy, authoritative source, and unknown-outcome behavior.
- Observation, issuance, signing, receipt, and application timestamps are distinguished; age is never reset on cache reads or retries.
- Responses are bound to tenant, object, input, operation, and active attempt.
- Duplicate responses create no extra effects; old responses do not beat new attempts.
- Checks run after lock/queue waits and explicitly state where freshness guarantees apply.
- Revoking permissions or modifying input invalidates old bases per the state machine.
- TTLs are not used to replace source reservations, preconditions, or confirmations.
- External timeouts have idempotency and reconciliation paths.
- Audits are sufficient to reconstruct policy, deadlines, and decisions without leaking secrets.
- Tests cover replays, timing boundaries, wrong contexts, concurrency, caches, and rollbacks.
