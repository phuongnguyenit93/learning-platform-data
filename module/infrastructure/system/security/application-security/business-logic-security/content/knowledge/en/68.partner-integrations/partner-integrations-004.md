# Partner request validation — Validating requests from partners

## 1. Objectives and scope

In the **Partner Integrations** chapter, partner request validation is the process of deciding whether a request from a partner system is permitted to produce a business state change. This lesson falls under business logic security: preventing partners from operating on the wrong objects, altering amounts, bypassing approvals, or causing multiple effects through individual requests that each appear valid.

After this lesson, you will be able to:

- Distinguish well-formed data, authenticated identity, and permitted actions.
- Design request contracts with trusted data sources for every field.
- Bind partner, tenant, object, amount, and approval evidence into one cohesive operation.
- Place state, limit, and deduplication checks where atomicity can be guaranteed.
- Design test cases proving invariants hold when requests are tampered with, replayed, or run concurrently.

**Principle:** an authenticated partner remains an untrusted input source requiring control. Integration keys can leak; partner software can have bugs; operators may intentionally abuse granted privileges.

## 2. Technically valid requests can still be invalid in business logic

Suppose the platform provides a refund API for seller partners. The following request may be valid JSON, carry a valid token, and specify a positive amount:

```json
{
  "paymentId": "pay_B_019",
  "amountMinor": 300000,
  "currency": "VND",
  "approvalId": "apr_A_007"
}
```

However, the request must be rejected if any of the following occur:

- Partner A is using a `paymentId` belonging to Partner B.
- The payment has only 100,000 VND left refundable.
- The approval was issued for a different payment or a different amount.
- The approval was already consumed by a prior refund request.
- The payment is in a state that forbids refunds.
- A concurrent request just reserved the remaining amount.

OWASP distinguishes syntactic validation from semantic validation; a well-formed identifier does not prove the caller has permissions over that object. This underpins separating validation from authorization in API design. [OWASP Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

In this example, the acceptance condition can be expressed as:

```text
accept(request) =
    authenticated_partner
    AND valid_contract
    AND allowed_operation
    AND owned_payment
    AND matching_approval
    AND allowed_state_transition
    AND sufficient_refundable_amount
    AND safe_duplicate_handling
```

These conditions apply simultaneously. No single check can replace all the others.

## 3. Identify the source of truth before writing validators

Before adding annotations or JSON Schemas, answer: **who has authority to decide this value?**

| Data | Authoritative source in example | How to handle partner input |
| --- | --- | --- |
| Calling partner | Verified credential and internal registry | Do not take identity from `partnerId` in body |
| Permitted target tenant | Authorization relationship in system | If a tenant selector exists, verify it falls within granted scope |
| Permission to request refund | Current scopes and policy | Do not trust `role` or `permissions` sent by request |
| Payment owner | Internal payment data | Look up scoped by partner/tenant |
| Captured, refunded, reserved amounts | Internal ledger and state | Never accept `remainingAmount` as authoritative |
| Requested refund amount | Partner proposal | Validate range, currency, approval, and remaining balance |
| Approval decision | Internal approval record or verified evidence | Never accept `approved: true` |
| New state | Platform state machine | Partner sends intent; server decides state transition |
| Refund reference | Partner-proposed, system-enforced uniqueness | Restrict format and scope by partner |

For example, `amountMinor` is a proposed value acceptable after validation. Conversely, `refundableAmount` is derived from internal data. Letting both enter the same entity and persist directly blurs this boundary.

If an API genuinely permits an aggregator to act on behalf of multiple merchants, explicitly model both principals: the calling partner and the represented merchant. Delegation between them must be verified per operation; never infer authorization merely because a merchant ID appears in a signed request.

## 4. Write business invariants in verifiable form

The running example uses a payment and a refund approval workflow. The rules below are an **illustrative design**, not universal limits for every system.

| Code | Invariant | Primary enforcement point |
| --- | --- | --- |
| INV-01 | Requests affect only payments within granted partner/tenant scope | Scoped query and business policy |
| INV-02 | Refund amount must be positive and match payment currency | DTO and domain service |
| INV-03 | Total refunded plus reserved does not exceed captured amount | Transaction, locks or conditional update, constraints |
| INV-04 | Refund requires approval matching partner, payment, amount, and operation | Approval record and domain service |
| INV-05 | One approval authorizes at most one refund operation | Lock approval, atomic state transition |
| INV-06 | One refund intent does not create two refunds on retry | Idempotency and unique business reference |
| INV-07 | Partners cannot set `SUCCEEDED` state directly | Dedicated command and state machine |
| INV-08 | Suspended partners cannot initiate new operations | Current policy at execution-acceptance point |

Good invariants translate directly into end-state checks. For instance, INV-03 is not merely "the second API call returns an error," but:

```text
refundedMinor >= 0
reservedRefundMinor >= 0
refundedMinor + reservedRefundMinor <= capturedMinor
```

These variables share the same currency and unit. In concurrency tests, re-read committed data to verify invariants rather than merely counting HTTP status codes.

## 5. Design request contracts around business intent

### 5.1. A narrow command instead of arbitrary entity updates

Example API to create an approved refund request:

```http
POST /partner/v1/refunds
Authorization: Bearer <partner-access-token>
Content-Type: application/json
Idempotency-Key: rf-attempt-0042

{
  "partnerRefundRef": "refund-order-784-attempt-1",
  "paymentId": "pay_784",
  "approvalId": "apr_908",
  "amountMinor": 300000,
  "currency": "VND"
}
```

The request expresses the intent "request a refund of this amount on this payment using this approval." It omits fields such as `status`, `approved`, `refundedMinor`, `partnerRole`, or `skipReview`.

An endpoint like `PATCH /payments/{id}` accepting the full payment entity invites bypasses: callers might modify status directly without passing through refund commands. Inspect other entry points—admin APIs, batch imports, and webhooks—to ensure they all uphold the same invariants.

### 5.2. Structural and representation rules

For this illustrative contract:

- Accept only published media types and versions.
- Limit body size, JSON depth, string length, and array element counts.
- Reject out-of-contract fields; if extensibility is needed, isolate an explicit `metadata` area excluded from authorization or monetary decisions.
- Reject duplicate JSON keys, such as two `amountMinor` fields; avoid letting a gateway read the first while the application reads the last.
- Do not coerce strings `"300000"`, floats `300000.5`, or booleans into integers.
- Specify distinctions between missing fields, `null`, and empty strings. In this command, all five body fields are required.
- Restrict reference codes to an agreed character set. Do not silently lowercase or trim if doing so merges two distinct codes into one.
- If a value appears in both path and body, the contract must designate a single source or require exact equality.

Parser rules must be configured and tested separately. DTO annotations alone do not guarantee rejection of duplicate JSON keys or unintended type coercion.

### 5.3. Currency and amounts

The example uses `amountMinor` as an integer in the currency's specified smallest unit. For VND, `300000` represents 300,000 VND. Never assume every currency has two decimal places.

Block negative values, zero, data-type overflows, and contract ceilings before using values in calculations. If using `BigDecimal`, specify scale and rejection/rounding rules; avoid silently rounding amounts beyond what the approval authorized. Never use `double` for exact monetary comparisons.

Global DTO ceilings are merely technical guardrails. Per-partner, per-payment, and daily cumulative limits must still be checked against current business state.

## 6. Authentication, integrity, and request freshness

### 6.1. Build PartnerContext from verified credentials

The authentication layer constructs a structured internal context, for example:

```java
record PartnerContext(
    String partnerId,
    String tenantId,
    String credentialId,
    Set<String> scopes
) {}
```

This context is built after verifying the chosen integration mechanism, such as tokens or mTLS. For tokens, validate signature, expiration, issuer, audience, and deployment profile conditions. For client certificates, map the verified certificate to a registered partner.

Before accepting operations, match the credential against partner, sandbox/production environment, and granted permissions. An API key in the body or caller-supplied `X-Partner-Id` cannot establish a trusted context.

If a gateway forwards identity via internal headers, it must strip forged client headers; the backend must authenticate the gateway and block direct paths bypassing it. When multiple identity evidences exist, specify how they combine and reject contradictions.

### 6.2. Signatures must cover the right data

When a contract uses HTTP Message Signatures, both sides must agree on covered components, content validation, and time limits. `created`, `expires`, and `nonce` support freshness/anti-replay policies; the receiver must still enforce those policies. [RFC 9421, Sections 3.2.1 and 7](https://www.rfc-editor.org/rfc/rfc9421.html#section-3.2.1).

For the illustrative endpoint, the integration profile must cover target URI, method, content digest, and critical fields like idempotency keys; verify the digest against received bytes. Altering the path or amount must cause verification to fail. Do not parse and re-serialize JSON before verifying if the contract signs raw bytes. Do not invent ad-hoc string concatenation rules between parties.

A valid signature proves integrity of the protected components within the chosen mechanism's scope. It does not prove the payment belongs to the partner or that the approval remains usable.

### 6.3. Nonces and idempotency keys solve different problems

| Mechanism | Question to answer | Illustrative scope |
| --- | --- | --- |
| Timestamp/expiry | Is the request within the allowed time window? | Server time, defined clock skew |
| Nonce | Has this request envelope been used before? | Partner and nonce, atomic recording |
| Idempotency key | Is this retry the same accepted operation? | Partner, operation type, key |
| Business reference | Is the same intent being recreated under a different key? | Partner and `partnerRefundRef` |

In the illustrative profile, each HTTP transmission uses a new nonce and signature, whereas retries of the same intent reuse the idempotency key and command data. Resending an identical old envelope is blocked by the replay layer before reaching idempotency.

Checking timestamps alone does not block replays within the valid window. Nonce recording must be atomic using a shared store when multiple instances run. Retention must cover the duration a request could still be accepted, including allowed clock skew.

## 7. Object-level checks and cross-field relationships

Never look up a payment by ID alone and assume the controller validated enough. Repositories must support scoped queries, for example:

```sql
SELECT id, partner_id, tenant_id, currency, status,
       captured_minor, refunded_minor, reserved_refund_minor
FROM payment
WHERE id = :payment_id
  AND partner_id = :authenticated_partner_id
  AND tenant_id = :authorized_tenant_id
FOR UPDATE;
```

Identity parameters come from trusted context. If the system supports delegation, replace the condition with verified delegation relationships rather than a body-declared tenant ID.

Approvals must be matched against the entire command:

```text
approval.partnerId        == context.partnerId
approval.tenantId         == context.tenantId
approval.paymentId        == request.paymentId
approval.operation        == CREATE_REFUND
approval.partnerRefundRef == request.partnerRefundRef
approval.amountMinor      == request.amountMinor
approval.currency         == request.currency
payment.currency          == request.currency
```

An "existing" approval not bound to all these fields could be diverted to another payment or used to refund a larger amount. Checking fields in isolation misses mixing valid fields from separate transactions.

In this example, an approval authorizes **one exact amount**, not "any smaller amount." If business rules allow partial consumption of an approval limit, model approved-consumed and reserved amounts as bounded resources and enforce them atomically.

If separation of duties forbids self-approval, creator and approver identities must come from authenticated action records. Never rely on two partner-supplied strings `createdBy` and `approvedBy` to prove separation of duties.

## 8. Binding approvals to state machines

Logging in successfully is not transaction authorization. When a business operation requires approval, the server must verify state transitions and approval evidence prior to execution. [OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Example separating the approval lifecycle from the refund lifecycle:

```mermaid
stateDiagram-v2
    state "Approval" as Approval {
        [*] --> REQUESTED
        REQUESTED --> APPROVED: Authorized approver
        REQUESTED --> REJECTED
        APPROVED --> CONSUMED: Matching refund command received
        APPROVED --> EXPIRED: Expired before use
    }
    state "Refund" as Refund {
        [*] --> RESERVED: Create refund and reserve funds
        RESERVED --> PROCESSING: Worker picks up task
        PROCESSING --> SUCCEEDED: Completion confirmed
        PROCESSING --> FAILED_FINAL: Confirmed no refund created
    }
```

Transitioning the approval to `CONSUMED` and creating a `RESERVED` refund must reside in the same transaction. Leave no gap where "approval was consumed without creating a refund" or "refund was created while approval remains reusable."

When a refund succeeds, convert reserved funds into refunded funds within a transaction. Release reservations only upon definitive failure confirmation per processing contract. Provider timeouts do not prove funds were not refunded; use an undetermined state and reconciliation workflow.

`approve`, `consume approval`, and `mark succeeded` have different permitted actors. A partner calling the refund creation API does not automatically hold rights to invoke the remaining transitions.

## 9. Transactions protect the window between check and update

Suppose a payment has:

```text
capturedMinor       = 1.000.000
refundedMinor       =   200.000
reservedRefundMinor =   100.000
availableMinor      =   700.000
```

Two distinct requests each try to refund 500,000 VND, each carrying a valid approval. If both read `availableMinor = 700.000` before writing, both can be accepted and total refunds exceed captured funds.

`@Transactional` alone does not prove this race is prevented. Choose suitable synchronization: locking rows used for budget calculation, conditional updates, or isolation paired with conflict handling. OWASP also emphasizes placing resource checks and mutations inside proper atomic mechanisms. [OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

One approach uses conditional updates, illustrated in PostgreSQL:

```sql
UPDATE payment
SET reserved_refund_minor = reserved_refund_minor + :amount_minor
WHERE id = :payment_id
  AND partner_id = :partner_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND status IN ('CAPTURED', 'PARTIALLY_REFUNDED')
  AND :amount_minor > 0
  AND captured_minor - refunded_minor - reserved_refund_minor
      >= :amount_minor;
```

Check the updated row count. A count of `0` must not proceed as success. Reserving funds, consuming the approval, inserting the refund, and storing idempotency results still must coordinate within the same transaction; the SQL above protects only the payment budget.

Another approach locks the payment with `SELECT ... FOR UPDATE`, computes remaining capacity, and updates within the same transaction. Every write path modifying related balances must follow the same strategy. If daily aggregate limits exist, locking one payment is insufficient: atomic enforcement on the aggregate limit counter is also required.

The constraints below are supplementary defense-in-depth on existing tables; they are not a complete migration:

```sql
ALTER TABLE payment
ADD CONSTRAINT ck_payment_refund_budget CHECK (
    captured_minor >= 0
    AND refunded_minor >= 0
    AND reserved_refund_minor >= 0
    AND refunded_minor + reserved_refund_minor <= captured_minor
);

ALTER TABLE partner_refund
ADD CONSTRAINT uq_partner_refund_reference
UNIQUE (partner_id, partner_refund_ref);

ALTER TABLE partner_idempotency
ADD CONSTRAINT uq_partner_operation_key
UNIQUE (partner_id, operation, idempotency_key);
```

Columns participating in invariants must be `NOT NULL` with sufficiently sized numeric types. Define reference scopes explicitly: this example enforces uniqueness per partner; if the contract guarantees uniqueness only per tenant, include tenant in the key. Never silently change scope between API versions.

## 10. Idempotency must bind to content and current permissions

In the illustrative design, the lookup key is:

```text
(partnerId, CREATE_REFUND_V1, idempotencyKey)
```

Records store the command fingerprint, processing state, and response data needed to reply. Fingerprints are computed from a deterministic representation of validated business fields: tenant, payment, approval, amount, currency, and business reference. Do not concatenate strings with ambiguous delimiters. Exclude nonces or signing timestamps from fingerprints, as they change across retries.

If the server computes fingerprints from raw body bytes instead of command semantics, document that whitespace or field-order changes constitute distinct requests. Do not silently mix both policies.

| Scenario | Handling in illustrative contract |
| --- | --- |
| New key, valid command | Create one refund and store acceptance result |
| Same key, same fingerprint, result ready | Return same refund ID after checking result read permissions |
| Same key, different fingerprint | Reject with conflict; leave accepted request untouched |
| Two concurrent requests, same key | One atomically claims execution; the other waits or receives in-progress response |
| Different key, same `partnerRefundRef` | Do not create second refund; enforce business-intent uniqueness |
| Identical key, different partner | Share neither data nor results |
| Partner suspended | Enforce current policy; never use cache to bypass permissions |

Authorization must execute before returning stored results. Knowing an idempotency key does not grant permission to read someone else's refund. Conversely, for an allowed retry, do not check "approval still unused" and reject immediately: the approval may have been consumed by the very first attempt. Detect prior results before applying preconditions meant only for new operations.

Record retention must match retry and reconciliation windows. When records expire, never assume old operations did not occur. Durable business references and refund history prevent recreating old intents under new keys.

## 11. Java example: separating contract checks and business checks

### 11.1. Explicitly write-scoped DTO

The example uses a Java record and Jakarta Bean Validation; the parser must be separately configured per Section 5:

```java
import jakarta.validation.constraints.*;

public record CreateRefundRequest(
    @NotBlank
    @Size(max = 80)
    @Pattern(regexp = "[A-Za-z0-9_-]+")
    String partnerRefundRef,

    @NotBlank
    @Size(max = 80)
    @Pattern(regexp = "[A-Za-z0-9_-]+")
    String paymentId,

    @NotBlank
    @Size(max = 80)
    @Pattern(regexp = "[A-Za-z0-9_-]+")
    String approvalId,

    @NotNull
    @Positive
    @Max(1_000_000_000L)
    Long amountMinor,

    @NotNull
    @Pattern(regexp = "[A-Z]{3}")
    String currency
) {}
```

The one-billion minor-unit cap is illustrative only. The currency regex checks only three-letter shape; the service must still verify currency support and payment match. Controllers must trigger validation via framework mechanisms; declaring annotations without executing them has no effect.

Never bind this DTO directly into a payment entity. The service explicitly selects allowed fields, while state, owner, and remaining balance are read from internal data.

### 11.2. Service flow in Java pseudocode

The snippet below illustrates ordering and transaction boundaries, not a standalone compilable program. `PartnerContext`, `Envelope`, and command have passed authentication, parser limits, and structural checks; `Envelope` holds an idempotency key validated for length and format.

```java
@Transactional
public RefundAccepted createRefund(
        PartnerContext ctx,
        Envelope envelope,
        CreateRefundRequest req) {

    // Read current policy; coordinate with partner suspension flows.
    policies.requireActiveAndAllowedForExecution(ctx, "refund:create");

    // Scope by context; lock funds and approval within transaction.
    Payment payment = payments.lockOwned(
        ctx.partnerId(), ctx.tenantId(), req.paymentId());
    Approval approval = approvals.lockOwned(
        ctx.partnerId(), ctx.tenantId(), req.approvalId());

    // Match invariant bindings only; do not require unused approval yet.
    approval.requireBinding(ctx, payment, req);
    payment.requireCurrency(req.currency());

    String fingerprint = fingerprints.ofRefundCommand(ctx, req);
    IdempotencyAttempt attempt = idempotency.claimOrLoad(
        ctx.partnerId(), "CREATE_REFUND_V1",
        envelope.idempotencyKey(), fingerprint);

    attempt.requireSameFingerprint(fingerprint);
    if (attempt.hasAcceptedResult()) {
        return attempt.acceptedResult();
    }

    // Only the claim owner runs side-effect creation.
    attempt.requireExecutionOwnership();
    Instant now = clock.instant();
    approval.requireApprovedAndUnusedAt(now);
    payment.requireRefundableState();
    partnerLimits.reserveIfAllowed(ctx, req.amountMinor());

    long available = payment.capturedMinor()
        - payment.refundedMinor()
        - payment.reservedRefundMinor();
    if (req.amountMinor() > available) {
        throw new BusinessConflict("REFUND_BUDGET_EXCEEDED");
    }

    // UNIQUE(partner_id, partner_refund_ref) blocks different keys with same intent.
    Refund refund = refunds.insertReserved(ctx, req);
    payment.reserveRefund(req.amountMinor());
    approval.consumeFor(refund.id(), now);

    // Same database/transaction as refund; do not call provider here.
    outbox.appendRefundRequested(refund.id());
    RefundAccepted response = RefundAccepted.of(refund.id(), "RESERVED");
    attempt.saveAcceptedResult(response);
    return response;
}
```

The abstractions in this example must satisfy the following contracts:

- `lockOwned` never returns out-of-scope objects and holds locks until transaction end.
- `claimOrLoad` relies on durable uniqueness, never an unsynchronized "check-nonexistent-then-insert" sequence. Losing requests must not assume execution ownership.
- `requireActiveAndAllowedForExecution` checks both credential permissions and current policy. If suspension must apply strictly to in-flight requests, suspension and intake flows must share locks or version checks at the acceptance point.
- `partnerLimits.reserveIfAllowed` updates shared limits atomically within the same transaction. If no such limits exist, omit this abstraction.
- `requireBinding` does not confuse binding checks with validity/unused checks, enabling retries of already accepted operations to work.
- Business or uniqueness errors must roll back related changes. In frameworks using exceptions to control rollback, configure exception types properly; never swallow errors and commit the remainder.
- Lock ordering is consistent across flows. Deadlocks or serialization failures roll back completely and retry within bounds using the same intent.
- Success responses are sent only after transaction commit succeeds. Never return `202` if the commit failed.

If permission to read results differs from permission to create new operations, enforce the read policy before returning stored results. The example applies a strict policy: a partner no longer allowed to execute cannot retrieve responses from the creation endpoint; a status endpoint may have its own policy.

## 12. Do not let external side effects break validation

A database transaction does not automatically wrap HTTP calls to payment providers. The pattern "call provider, then save refund and idempotency" can succeed externally yet lose the local record if the process crashes.

In the example, the transaction only records the refund, reserves funds, consumes the approval, and writes an outbox event. Workers read the outbox to call the provider. Because outboxes can redeliver, workers must handle duplicates; use the stable internal refund ID as the task identifier and leverage provider idempotency mechanisms where available.

```text
Valid request
  -> Acceptance transaction
       -> refund RESERVED
       -> reserve funds
       -> approval CONSUMED
       -> outbox + idempotency result
  -> Commit
  -> Return 202 with refundId
  -> Worker calls provider
  -> Confirm outcome or reconcile if undetermined
```

If a provider lacks strong deduplication, inbound API idempotency alone cannot guarantee external refunds happen exactly once. Reference contracts, status queries, reconciliation, and undetermined-result workflows are required.

Refund status webhooks are also partner inputs. They must be authenticated and bound to provider, environment, transaction, currency, amount, and state transitions. A validly signed webhook referencing a different transaction must not mark this refund succeeded.

## 13. Designing errors so partners retry properly

The codes below are choices for the illustrative contract, not a mandatory mapping for every API:

| HTTP | Illustrative application code | Meaning and handling |
| --- | --- | --- |
| 400 | `INVALID_REQUEST_CONTRACT` | Bad schema, unknown field, or ambiguous representation; fix request |
| 401 | `INVALID_CREDENTIAL` | Missing or invalid credential |
| 403 | `PARTNER_OPERATION_FORBIDDEN` | Partner not permitted to perform operation |
| 404 | `PAYMENT_NOT_ACCESSIBLE` | Does not exist or not visible; avoid disclosing owner |
| 409 | `IDEMPOTENCY_PAYLOAD_MISMATCH` | Same key but different command; do not rotate keys to force processing |
| 409 | `REFUND_STATE_CONFLICT` | State, approval, or budget disallows operation |
| 422 | `UNSUPPORTED_CURRENCY` | Valid syntax but unsupported currency |
| 429 | `PARTNER_RATE_LIMITED` | Rate limit exceeded; back off per contract guidance |
| 503 | `VALIDATION_DEPENDENCY_UNAVAILABLE` | Cannot verify mandatory condition; retry per policy |

For timeouts or `5xx`, partners keep the same business reference and idempotency key, optionally generating a new signed envelope per profile. Status endpoints allow querying outcomes before deciding whether to resend. Lookups by partner reference must still scope by the authenticated partner.

Never turn policy-service failures into default refund allowances. Explicitly designed policy caches with bounded lifetimes and revocation mechanisms may be used; when insufficient evidence exists to allow, fail temporarily rather than guessing.

Public error responses must not include secrets, raw tokens, signatures, sensitive payloads, or other partners' account details. Use correlation IDs to trace detailed causes internally.

## 14. Observability and business-level abuse defense

IP-based rate limiting is insufficient for server-to-server integrations: multiple partners may share NAT, while one partner may use many addresses. Consider dimensions like partner, credential, tenant, payment, and operation type.

Separate traffic limits from value limits. Ten requests per minute can still exceed total daily allowed refunds. Value quotas must be reserved atomically like a business resource.

Audit records should capture:

- Partner/tenant, credential ID, operation, and correlation ID.
- Payment/refund/approval IDs within data-retention policies.
- Allow or deny rule, before and after states, and policy version if present.
- Idempotency outcome: new, replayed, in progress, or payload mismatch.
- Amount and currency where data-protection policy permits.

Logging full request bodies is unnecessary to explain every decision. For sensitive data or lookup keys, consider masking or appropriate hashes in logs.

Signals worth investigating include repeated probes of out-of-scope payments, multiple distinct keys for the same reference, frequent approval conflicts, and unusual spikes in requested totals. Elevated validation errors may also stem from a partner deploying the wrong version; use context to distinguish integration bugs from abuse.

## 15. Logic-attack testing matrix

The scenarios below are a proposed test specification for the illustrative API, not a claim that an implementation has already run and passed them.

| Scenario | Request variant or condition | Result to prove |
| --- | --- | --- |
| Body impersonation | Token A, add B's `partnerId` | Field rejected, context identity unchanged |
| Cross-partner access | A submits B's payment | Payment undisclosed, data unchanged |
| Cross-transaction mixup | Valid payment, approval from another transaction | Rejected before creating refund |
| Alter approved amount | Approval 300,000, request 500,000 | Rejected even with sufficient payment budget |
| Swap currency | VND payment, USD request | Rejected, no silent conversion |
| Mass assignment | Add `status: SUCCEEDED` or `skipReview: true` | No state update path bypassing policy |
| Parser differential | Duplicate `amountMinor`, oversized integer, or string number | Rejected per contract on all entry paths |
| Bypass approval | Unapproved, expired, or consumed approval | No new operation accepted |
| Retry after lost response | First request committed, client resends same command/key | Same refund ID, no second reservation |
| Same key, altered body | Same key, changed payment or amount | Conflict, prior record untouched |
| Rotate key to duplicate | Same partner reference, new key | No second refund appears |
| Replay signed envelope | Resend stale nonce or expired timestamp | Blocked per profile, no side effect |
| Underspecified signature | Alter path, body, or key after signing | Verification fails per published profile |
| Two refunds race budget | 700,000 left, two requests for 500,000 | At most one reserves successfully |
| Two requests race approval | Same approval with two keys | Approval binds to at most one refund |
| Permission revocation | Suspend partner before acceptance point | No refund created per defined policy |
| Unauthorized cache read | Unauthorized credential uses known key | No out-of-scope result returned |
| Failure mid-write | Error after reservation, before outbox/idempotency | Full transaction rollback |
| Duplicate worker or webhook | Same task or outcome delivered repeatedly | No double refund, no double-counting refunded total |

For concurrency tests, use two independent transactions/connections and synchronize submission timing rather than calling the service sequentially. Verify committed refund counts, total reserved, approval state, idempotency records, and outbox. For mid-flight errors, verify no half-finished state persists.

A core test scenario written at intent level:

```text
Given a payment with 700,000 VND still refundable
And two independent approvals, each permitting 500,000 VND
When two valid requests are processed concurrently
Then only one refund is accepted
And total reserved increases by exactly 500,000 VND
And the rejected request's approval remains unconsumed
And no outbox event exists for the uncreated refund
```

This is a far more meaningful invariant test than merely asserting that a service called a validation method.

## 16. Designs that easily introduce vulnerabilities

| Design | Why it is insufficient | Fix within lesson scope |
| --- | --- | --- |
| Checking only API key and JSON Schema | Does not prove payment ownership or approval binding | Object-level policy and cross-field validation |
| Trusting partner due to signed contract | Does not guard against software bugs or leaked credentials | Enforce server-side invariants on all requests |
| Returning idempotency cache before authorization | Keys can become an unauthorized data-read vector | Check principal and result-read permissions before returning |
| Accepting `approved` or `status` from body | Allows workflow bypass | Narrow commands and internal state machine |
| Checking balance before transaction | Data can change before write | Atomic reservation and supplementary constraints |
| Switching to a new key upon timeout | Can create a second operation | Keep key/reference, query status, and reconcile |
| Treating expired idempotency TTL as unprocessed | Prior business records may still exist | Durable business references and operation history |
| Releasing funds immediately on provider timeout | Can re-allocate budget for already refunded money | Retain undetermined state and reconcile outcome |
| Internalizing all signed webhook fields | Signatures do not prove linkage to internal refund | Match transaction and validate state transition before writing |

## 17. Design exercise

For the refund API in this lesson, draft a decision table covering partner, payment, approval, amount, state, and expected outcome. Start with three cases:

1. Valid partner, payment, and approval, retried after commit: return the prior refund.
2. Valid partner and payment, approval from another payment: reject without reserving funds.
3. Two requests each valid prior to execution whose sum exceeds budget: accept only what upholds invariants at write time.

Next, add a batch import channel. Specify exactly where batch processing reuses policy, approval checks, reservations, and idempotency so it does not become a bypass around the protected API.

When reviewing your design, point to concrete enforcement evidence for each invariant: query predicates, domain methods, locks/constraints, or retry handling steps. If a rule lives only in partner documentation without server-side enforcement, it is not protected.
