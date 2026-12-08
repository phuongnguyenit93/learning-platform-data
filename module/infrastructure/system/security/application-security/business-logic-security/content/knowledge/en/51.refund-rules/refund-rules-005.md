# Refund idempotency — Safe refunds when requests are resent

A refund request may already have been executed by the provider while the response never reached the system. If the backend treats a timeout as a failure and creates a new refund, the customer could receive money twice. Similar situations occur when a user clicks again, support staff act simultaneously with an automated job, a worker reprocesses a message, or a webhook is redelivered.

In the **Refund Rules** chapter, refund idempotency is the ability to recognize the same refund intent and ensure repeated processing produces no additional financial effect. This is a business logic requirement, not merely adding a header to an HTTP request.

## 1. What does idempotency protect?

### 1.1. One intent, many deliveries

Suppose return case R is approved for a 300,000 VND refund. A caller resends the same request five times due to poor connectivity. The desired outcome is one 300,000 VND refund intent, not five refunds.

Distinguish:

- **API call**: a single request transmission, which may fail or lose its response.
- **Refund intent**: a decision to refund an amount based on a specific business basis.
- **Refund operation**: a financial operation executing all or part of an intent.
- **Delivery or event**: one transmission of information about an operation.
- **Financial record**: a refund actually confirmed and recorded.

One intent may require multiple operations, such as refunding to two original captures. Retries must resume the exact intent and remaining operations, never re-initializing everything.

### 1.2. Do not forbid all similar refunds

Two refunds of the same amount on one transaction are not necessarily duplicates. A customer might return two distinct items, each refunded 100,000 VND.

Therefore, the deduplication key should not be simply:

```text
captureId + amount
```

The business basis of each item must be identified. Conversely, changing the idempotency key must not turn an already-executed refund basis into a new right to receive money.

### 1.3. Scope of the examples

This lesson uses the model:

- Refunds go back to the original payment transaction per server-approved allocation.
- Amounts are stored in the smallest unit with a defined currency.
- Each approved refund right has a durable business identifier.
- Financial operations with unclear outcomes still hold the related budget.
- Local transactions do not directly encompass external providers.

Rules on disputes, refund windows, or switching to another method depend on business and integration requirements. They must be defined separately, never bypassed via retries.

## 2. A timeline that produces duplicate refunds

Suppose a customer paid 1,000,000 VND and was approved for a 300,000 VND refund:

```text
T1  Backend creates refund operation O1.
T2  Backend sends request to provider.
T3  Provider refunds 300,000 VND.
T4  Connection drops before backend receives response.
T5  Backend marks O1 failed and returns error.
T6  Client resends with a new request.
T7  Backend creates O2, refunds another 300,000 VND.
T8  Callback for O1 arrives; actual total refunded is 600,000 VND.
```

A check saying "total refunded in database has not exceeded limit" at T6 would still pass because O1 had not yet been recorded as succeeded. If O1's 300,000 VND is held as unknown-outcome budget, the system will not grant that right again to O2.

Two protections must work together:

1. Same intent maps to the already-existing object.
2. Unresolved budget is not treated as available.

Having only one of the two is still insufficient for all scenarios.

## 3. Identifiers that must be kept separate

| Identifier | Purpose | Example scope |
| --- | --- | --- |
| API idempotency key | Identify a caller resending the same meaningful request | Tenant, caller namespace, command type |
| Business refund key | Identify an approved refund right | Specific return case and refund right |
| Refund intent ID | Track a refund intent inside the application | Stable internal identifier |
| Refund operation ID | Identify one operation against one original funding source | One allocation of an intent |
| Provider idempotency key | Help the provider recognize retries of the same operation | Per provider's contract scope |
| Provider refund reference | Identify the external refund | Provider, account, environment |
| Event ID | Identify a received notification | Integration's event scope |
| Ledger/journal identity | Prevent recording one financial effect multiple times | Operation and entry kind |

Do not use event ID as the refund intent identifier: one operation may emit multiple events. Do not use a request's correlation ID as the provider key if the correlation ID changes on every send.

### 3.1. API keys do not replace business keys

A staff member and an automated job might use two different API keys while both processing return case R. If deduplication relies solely on the client-chosen key, both could still create refunds.

The business refund key must derive from the refund right approved by the system. For example, a return case might have separate refund rights per item group or batch. The identifier must be specific enough to allow distinct valid items while preventing re-execution of the same right.

Do not assume every approval revision change grants a new refund right. If editing a description on an old decision makes the system generate a new business key, the user could receive the same money again.

### 3.2. Provider keys bind to the operation, not the send attempt

When creating operation O1, the system selects an appropriate provider idempotency key and saves it immutably. Every resend of O1 uses the same key and the same meaningful content.

Do not generate a new UUID each time a worker makes a network call. Do not change keys after a timeout. Nor change the key-generation formula across deployments and apply the new formula to pending operations.

If an operation's content must change, go through a business workflow determining whether it is editing an unsent intent, safely cancelling, or creating a new operation. Do not modify the request under the same key and hope the provider picks right.

## 4. Authoritative sources and action permissions

An intent-creation request may need only:

```http
POST /refund-cases/case_701/refund-intents
Idempotency-Key: refund-request-81
Content-Type: application/json

{
  "expectedApprovalRevision": 4
}
```

The backend pulls amount, currency, original transaction, and allocation from the authoritative approval decision. If business rules allow an authorized actor to propose a partial refund, the proposed amount must still lie within the refund right and remaining budget.

| Data | Authoritative source |
| --- | --- |
| Actor and tenant | Verified authentication context |
| Refund right, limits, and basis | Business case and approval decision |
| Original capture and merchant account | Established internal payment link |
| Currency and per-allocation amounts | Server-side policy and allocation |
| Refund destination | Original transaction/method or permitted exception flow |
| Operation ID and provider key | Created and saved by backend before outbound calls |
| Refund outcome | Verified integration or reconciliation evidence |

An idempotency key is not an authentication token. Someone who knows the key must still have permission to view or act on the object.

When returning a stored result, the backend must check the caller's current permissions. Do not let a "fetch result by key" endpoint leak another person's financial data.

Do not accept a new recipient account from a retry request. Refunding to an arbitrary account is a major business and risk change; if permitted, it requires a separate workflow, never treated as the same old request.

## 5. Invariants on refund rights and budgets

### 5.1. One refund right creates only one corresponding intent

In this lesson's model:

```text
For each businessRefundKey:
  there is at most one authoritative RefundIntent executing that right
```

An intent may hold failure history and recovery steps. Do not delete a failed intent and create a new one just to avoid resolving an unknown-outcome operation.

If business rules allow multiple refund installments from one case, each installment needs its own right and identifier. Do not apply UNIQUE solely on returnCaseId if doing so blocks valid installments.

### 5.2. Budget on the original transaction

For a capture in the simple model:

```text
confirmedRefundedMinor >= 0
reservedRefundMinor >= 0

confirmedRefundedMinor + reservedRefundMinor
<= refundableLimitMinor
```

Where:

- `confirmedRefundedMinor`: confirmed refunded money.
- `reservedRefundMinor`: money held for unresolved operations.
- `refundableLimitMinor`: refundable cap per capture data and applicable policy.

Limits must be evaluated across all intents sharing a capture, not just one API endpoint. A manual refund and an automated refund still contend for the same budget.

Example:

```text
Refundable limit:                   1,000,000 VND
Confirmed refunded:                   200,000 VND
Reserved for unknown operation:       300,000 VND
Available for new operation:          500,000 VND
```

Do not add the 300,000 VND back to available funds merely because a worker's lease expired or the client received a timeout.

### 5.3. Business budget differs from transaction budget

A capture may still have 800,000 VND refundable, while the return case is approved for only 300,000 VND. The refund must satisfy both the business entitlement and the capture's refundable portion.

Protect both scopes when multiple concurrent requests contend for the same right or original transaction. Locking only the return case does not protect a capture shared with another case.

In systems with disputes or other financial adjustments, determining remaining refundable funds must factor in those effects without double-subtracting the same item. The simple formula here does not replace that model.

### 5.4. Transitioning budget exactly once

When an operation succeeds, the reserved portion moves to refunded within the same transaction:

```text
reservedRefundMinor -= operation.amountMinor
confirmedRefundedMinor += operation.amountMinor
```

The condition is that the outcome has been verified and matches the operation. Duplicate events must not run this transition again.

Release the reservation only when sufficiently conclusive evidence shows the operation ended without refunding. Do not release solely because retries were exhausted or no callback arrived.

## 6. Data model and constraints

A conceptual model:

```text
RefundEntitlement
  id, tenant_id, case_id, approved_revision
  approved_amount_minor, currency, business_refund_key

RefundIntent
  id, tenant_id, business_refund_key
  approved_revision, semantic_fingerprint, state, version

RefundOperation
  id, intent_id, original_capture_id
  provider, provider_account_id, environment
  amount_minor, currency, destination_policy
  provider_idempotency_key, provider_refund_reference
  state, reservation_state, version

CaptureRefundBalance
  capture_id, tenant_id, refundable_limit_minor
  confirmed_refunded_minor, reserved_refund_minor, version

IdempotencyResult
  tenant_id, caller_namespace, command_name, key
  request_fingerprint, response_status, response_body

RefundJournal
  operation_id, entry_kind, amount_minor, currency

Inbox / Outbox
  event identifiers, processing state, and delivery payload
```

Important constraints may include:

- Unique business refund key within tenant scope.
- Unique API key per caller namespace and command type.
- Unique provider refund reference within provider/account/environment scope.
- Unique refund-confirmation entry per operation in the journal model.
- Foreign keys protecting intent, operation, capture, and tenant relationships.

Index examples, assuming necessary tables and non-null columns are defined; the partial index below uses PostgreSQL syntax:

```sql
CREATE UNIQUE INDEX uq_refund_business_key
ON refund_intents (tenant_id, business_refund_key);

CREATE UNIQUE INDEX uq_refund_api_key
ON idempotency_results (
    tenant_id, caller_namespace, command_name, idempotency_key
);

CREATE UNIQUE INDEX uq_provider_refund_reference
ON refund_operations (
    provider, provider_account_id, environment, provider_refund_reference
)
WHERE provider_refund_reference IS NOT NULL;

CREATE UNIQUE INDEX uq_refund_journal_effect
ON refund_journal (operation_id, entry_kind);
```

The final journal constraint assumes an operation has only one entry per corresponding kind. If the model allows multiple independent confirmation parts within one operation, identify entries specifically enough; do not use this constraint to drop valid transactions.

Unique indexes are a concurrency protection layer, not a replacement for permission, fingerprint, and state checks.

## 7. Creating intents and reserving budget in a transaction

### 7.1. Conceptual processing order

An intent-creation flow may execute:

```text
1. Authenticate actor, tenant, and request format.
2. Normalize meaningful content to compute request fingerprint.
3. Begin transaction.
4. Claim API key via unique constraint.
   - Result exists with matching fingerprint: verify permission and return saved result.
   - Same key with different fingerprint: reject conflict.
5. Lock related refund right/case; verify action permissions.
6. Look up intent by business refund key.
   - Exists with same meaning: link current request to that intent.
   - Conflicting content: do not create another, return error or require reconciliation.
7. For a new intent: verify approval revision and eligible execution state.
8. Lock or conditionally update capture budgets in a stable order.
9. Create intent, operations, provider keys, and reservations.
10. Write outbox alongside API result.
11. Commit; return intent identifier.
```

Claiming the key is not a SELECT followed by assuming no other request exists. It must rely on a unique constraint and handle transactions concurrently holding the same key.

If object-level permissions cannot be verified, do not return information from the old result. Key lookup must never create a bypass around permission checks.

If the same key is used for a different case, the fingerprint must cover the object in the URL so the conflict is caught. Do not hash only an empty body and treat two commands on two different cases as identical.

### 7.2. Conditional budget reservation example

Assuming data has non-negativity, same-currency constraints, and parameters bounded to business domains:

```sql
UPDATE capture_refund_balances
SET reserved_refund_minor = reserved_refund_minor + :amount_minor,
    version = version + 1
WHERE capture_id = :capture_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND version = :expected_version
  AND :amount_minor > 0
  AND confirmed_refunded_minor <= refundable_limit_minor
  AND reserved_refund_minor
      <= refundable_limit_minor - confirmed_refunded_minor
  AND :amount_minor
      <= refundable_limit_minor
         - confirmed_refunded_minor
         - reserved_refund_minor;
```

Check that exactly one row is updated. Otherwise, re-read or return a conflict per contract; do not proceed to send commands to the provider.

Creating operations and reserving budget happen in the same local transaction. If creating operations or writing outbox fails, the reservation rolls back too. With multiple captures, ensure all allocations are handled consistently under the chosen model.

The business refund right must also be reserved or moved to in-progress within this transaction. Checking capture limits does not by itself stop two intents from consuming the same refund right.

### 7.3. Response contract for asynchronous operations

An easily explainable choice is for the creation command to return:

```http
HTTP/1.1 202 Accepted
Location: /refund-intents/refund_901
Content-Type: application/json

{
  "refundIntentId": "refund_901",
  "statusUrl": "/refund-intents/refund_901"
}
```

This response confirms the intent was durably accepted, not that money has reached the customer. Current status is read via the intent resource.

Under this contract, retrying with the same API key returns the saved creation response after permission checks. A command with a new key yet the same business key may return the existing intent resource per API contract. Do not create a new intent just so each key gets a different ID.

Clearly specify which responses are saved and which cases allow retries. Authentication errors or invalid requests are not automatically accepted refund intents.

## 8. Dispatching to providers and managing unclear outcomes

### 8.1. Persist first, dispatch later

Workers pick up committed operations and send them using the stored provider key:

```text
operation O1
  capture = C1
  amount = 300,000 VND
  providerKey = key selected when creating O1

Every delivery of O1:
  same account and environment
  same capture, amount, currency, destination policy
  same providerKey
```

Worker leases coordinate internal processing yet do not by themselves guarantee only one request reaches the provider. If a lease expires while the old worker is still running, a new worker could send concurrently. Work claiming, version control, and provider idempotency must work together; switching workers must not alter the operation.

Do not hold long database locks while waiting on the network. Save state and budget reservation first, call externally, then confirm in a separate transaction.

### 8.2. State machine for an operation

```mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> IN_FLIGHT: Worker sends stable operation
    IN_FLIGHT --> PENDING: Provider processing
    IN_FLIGHT --> UNKNOWN: Lost outcome or timeout
    IN_FLIGHT --> SUCCEEDED: Valid refund evidence
    IN_FLIGHT --> FAILED_NO_EFFECT: Confirmed definitely no refund
    PENDING --> SUCCEEDED: Refund confirmed
    PENDING --> FAILED_NO_EFFECT: Confirmed ended without refund
    PENDING --> UNKNOWN: Cannot determine status
    UNKNOWN --> SUCCEEDED: Valid query or callback
    UNKNOWN --> FAILED_NO_EFFECT: Sufficient evidence of no effect
```

PREPARED, IN_FLIGHT, PENDING, and UNKNOWN all keep the reservation in this lesson's model. SUCCEEDED moves the reservation to refunded. FAILED_NO_EFFECT releases only once no-effect conditions are truly confirmed.

Status names do not create certainty. If an integration can still complete after an external status named "failed," adapters must not arbitrarily map it to FAILED_NO_EFFECT.

### 8.3. Do not infer from timeouts

When the outcome is unknown, you can:

- Query the operation or refund reference per provider capabilities.
- Retry with the same content and key if the contract still provides appropriate guarantees.
- Wait for callbacks in the persisted state.
- Escalate to reconciliation when automated conclusion is impossible.

Do not dispatch a new operation merely to give the user a fast answer. Retry limits cap operational effort; they are not proof that funds were not refunded.

### 8.4. Provider keys may not live forever

Scope, retention period, and behavior on key reuse depend on the integration. After the protection window expires, resending the same key does not guarantee the provider recognizes the old operation.

Before continuing to resend a long-standing unknown-outcome operation, reconcile transactions, references, and history per provider capabilities. If safety cannot be proven, hold in reconciliation and require authorized handling rather than assuming no refund occurred.

If the provider lacks sufficiently strong idempotency or lookup identifiers, a local outbox alone cannot guarantee monetary effects occur once. Design automated retry caps and recovery workflows matched to real capabilities.

## 9. Applying outcomes and webhooks without repeating effects

### 9.1. Verifying outcomes against the exact operation

Whether an outcome comes from a response, webhook, or polling job, cross-check:

- Provider, account, and environment.
- Refund reference and link to the original capture.
- Internal operation or known stable reference.
- Amount, currency, and status semantics.
- Held budget data and already-applied history.

Do not treat `refundIntentId` in arbitrary metadata as sole proof. Reconciliation data must flow through backend-controlled links.

A validly signed callback with a different amount must not execute the operation's budget transition as if it matched. Record the evidence, establish the financial reality, and reconcile the discrepancy.

### 9.2. Transitioning to succeeded once

Conceptual flow:

```text
Begin transaction
  lock operation and capture budget under shared protocol
  if same effect already applied: return current result
  verify evidence and relationship to operation
  write journal with unique identifier
  convert reservation to confirmed refund
  mark operation SUCCEEDED
  recompute aggregate intent state
  mark event applied and write necessary outbox
Commit
```

The "if already succeeded, skip" check must sit under proper concurrency control. Two workers both reading not-yet-succeeded and both crediting money is still a bug without locks or final constraints.

Duplicate events must be caught at both the event level and the financial-refund level. Two different event IDs can both report one refund; deduplicating by event ID is insufficient.

### 9.3. Do not regress known financial outcomes

A PENDING event arriving after SUCCEEDED must not send the operation back to pending. A stale error notification must not release budget already moved to confirmed.

If a new event alters financial reality under the payment method's contract, model it as its own business operation, rather than erasing refund history by flipping a column back to "unrefunded."

### 9.4. Handling unexpected evidence

A refund may appear that was triggered on the provider dashboard unbeknownst to the application. The system must record and reconcile that reality, updating refund capacity under the appropriate model.

Do not ignore money that actually left just to keep internal totals "clean." Nor automatically attach it to an operation merely because the amount matches. Discrepancies must preserve provenance and be handled traceably.

## 10. Normalizing request meaning before deduplication

### 10.1. What must be covered

The command fingerprint should reflect facts that change meaning:

```text
command type and version
business object in the URL
business refund key or related refund right
approval revision to match
set of allocations and target captures
amount, currency, destination policy
options affecting the outcome
```

Do not use raw JSON strings as the sole definition of "same content." Field ordering and representation can differ while meaning is identical. Conversely, omitting a field affecting money destination from the fingerprint can make two distinct requests appear identical.

The server must canonicalize allocation lists by deterministic rules, check for duplicate lines, and build a stable representation. Do not let the client send its own fingerprint and use it in place of checks.

### 10.2. Java example of an allocation's meaning

The snippet below illustrates a domain value for comparing content, without implementing hashing, APIs, or transactions. Identifiers and policies must be validated by the backend before constructing the value.

```java
import java.util.Objects;
import java.util.UUID;

public final class RefundMeaningRules {
    public record RefundMeaning(
            UUID entitlementId,
            UUID originalCaptureId,
            long approvedRevision,
            long amountMinor,
            String currency,
            String destinationPolicy) {

        public RefundMeaning {
            Objects.requireNonNull(entitlementId);
            Objects.requireNonNull(originalCaptureId);
            Objects.requireNonNull(currency);
            Objects.requireNonNull(destinationPolicy);

            if (approvedRevision < 0 || amountMinor <= 0) {
                throw new IllegalArgumentException("Invalid refund meaning");
            }
            if (currency.isBlank() || destinationPolicy.isBlank()) {
                throw new IllegalArgumentException("Missing refund context");
            }
        }
    }

    public static void requireSameMeaning(
            RefundMeaning recorded,
            RefundMeaning retried) {

        Objects.requireNonNull(recorded);
        Objects.requireNonNull(retried);

        if (!recorded.equals(retried)) {
            throw new IllegalStateException("Idempotency key conflict");
        }
    }

    private RefundMeaningRules() {}
}
```

Record equality illustrates "same meaning" over normalized values. The code does not itself validate refund permissions, supported currencies, or valid destinations. Field names and constructors do not replace business policies.

If storing a digest, define a stable canonical representation and appropriate digest mechanism. Comparisons must also stay scoped to tenant and command; two equal values do not authorize reading someone else's result.

Do not include send timestamp, a new correlation ID, or a new API key in the business meaning, which would make every retry look different. Conversely, changing amount or allocations must be detected as a difference.

## 11. Failure points and how to recover

| Failure point | Possible state | Recovery preserving invariants |
| --- | --- | --- |
| Before intent-creation transaction | No execution right persisted yet | Retry can create or find intent by business key |
| After commit but before worker sends | Intent, operation, and reservation already exist | Worker processes that operation, does not create a new one |
| After sending but before knowing outcome | Provider may have refunded | Keep reservation, query or safely retry same operation |
| After success response but before local commit | External refunded, local unrecorded | Recover using same operation and evidence, write journal once |
| After local commit but before client response | Intent already exists or succeeded | API replay returns existing resource, does not refund more |
| After writing journal but transaction rolls back | Local writes in transaction have no effect | Retry transaction and reconcile external outcome, no double credit |
| After consumer handles but before acking message | Message may be redelivered | Consumer idempotent on operation and effect |
| After losing lease while old call still runs | Two workers might both send | Same key/content and work-claiming; no new financial right granted |

Local tables participating in a change must commit consistently. If the journal lives in another service, there is no single shared transaction: stable operation IDs, idempotent consumers, and states reflecting partial completion are needed.

A refund completed at the provider cannot be "rolled back" by rolling back a database. Any financial correction must be a separate authorized business operation.

## 12. Multi-part refunds, mixed funding sources, and batch operations

### 12.1. Do not re-run succeeded parts

An intent to refund 500,000 VND is allocated as:

```text
Operation O1: 300,000 VND to capture C1
Operation O2: 200,000 VND to capture C2
```

If O1 succeeds while O2's outcome is unclear, the intent must reflect partially refunded or reconciling status appropriately. Retries must not recreate O1, nor release O2's budget to try another equivalent operation.

The intent's overall state is derived from its operations and allocations, not from the last call's outcome. One failed operation does not make all preceding operations undone.

If an old operation is confirmed ended with no effect and policy permits trying another way, a successor operation may be created within the same intent. Record the replacement link, allocate budget properly, and prevent the old operation from being dispatched again. Do not recreate the entire refund right as a new case.

### 12.2. Wallets, gift cards, and external funds

When an order is paid with multiple sources, refund rules must specify how much returns to the wallet and how much to external transactions. Each allocation has a stable identifier and separate duplicate-prevention effect.

For example, a duplicate refund notification must not both credit the wallet balance again and send extra money to the card. If sources live across multiple services, track each part under the same intent and handle incomplete parts; no single local transaction spans everything.

"Offsetting" does not mean automatically clawing back money a customer already received from one source to fix an error on another. Subsequent financial actions must be permitted by policy.

### 12.3. Batch refunds

An API handling multiple cases must specify whether it is all-or-nothing atomic or yields per-item outcomes. In either approach, each refund right still needs a stable business key and operation.

Retrying a batch where some parts already succeeded must return or resume those parts per stored state, rather than creating new refunds for every line. A batch key does not replace individual effect identifiers.

If retrying a subset is allowed, per-part identifiers must be preserved. Do not reorder the list and treat it as a brand-new intent to bypass deduplication.

## 13. Key expiration, approval changes, and cancellations

### 13.1. Deduplication caches can expire; refund rights must not be forgotten

API results may have a finite retention policy. Once an old key leaves the cache, the business refund key, intent, operation, and financial history must still suffice to avoid re-granting the same refund right.

Do not use cache eviction as a way to "unlock retries for the customer." For UNKNOWN operations, clearing the cache also does not make those funds unsent.

During data migrations or new version rollouts, preserve business identifiers, chosen provider keys, and deduplication scopes. A migration that changes those identifiers can cause old requests to replay as new business operations.

### 13.2. Approval changes do not erase executed obligations

If 300,000 VND has already been refunded and the decision is revised upward to 400,000 VND, policy may allow refunding only an additional 100,000 VND. Do not re-grant the full 400,000 VND under the new revision while ignoring the 300,000 VND history.

If revising a decision from 300,000 down to 200,000 VND while the operation is unknown, you cannot assume 300,000 VND has not left. Reconcile and run discrepancy handling rather than editing the in-flight operation directly.

Additional refund rights must reflect only the newly approved delta, linked to history. A revision is merely a change-control mechanism; it does not by itself prove eligibility for extra payout.

### 13.3. Cancellations must coordinate with the dispatch path

A PREPARED operation can be cancelled safely if the system guarantees it has not been sent and no worker can still send it. Coordinate state, version, work-claiming, and outbox; do not merely delete a message from a queue.

For IN_FLIGHT, PENDING, or UNKNOWN operations, a local cancel command may not stop external effects. Do not release budget without sufficiently conclusive evidence.

If a refund arrives late after cancellation, still record the financial reality and handle per policy. Do not ignore the callback just because the screen displays "cancelled."

## 14. Testing logic attack scenarios

The objective is to inspect committed data, budget amounts, operation counts, and financial effects; not merely check whether two HTTP responses look identical.

| Scenario | Outcomes and invariants to observe |
| --- | --- |
| Resend same key and content after lost response | Returns old intent, creates no new reservation or operation |
| Two requests with same key arrive concurrently | One authoritative result, not executed twice |
| Same key but changed amount, capture, or destination | Conflict detected, new content not dispatched |
| Same key and body but changed case in URL | Target object included in fingerprint, wrong result not returned |
| Two different keys executing the same refund right | Same business key resolves to existing intent |
| Staff and automated job both refund one case | Different actor scopes do not create two payout rights |
| Two distinct valid cases with same amount on one capture | Not wrongly merged; both still obey shared budget |
| Two requests competing for capture's last remaining budget | Does not grant past permitted limit |
| Resend after operation timeout | Keeps same operation/key and retains unknown budget |
| Worker loses lease while old call still runs | New worker does not create another operation or key |
| Provider succeeds yet local commit fails | Recovers recording once, does not refund again |
| Webhook and response both confirm | Moves reservation to confirmed exactly once |
| Two event IDs reference one refund | Does not add refunded money twice |
| Stale PENDING webhook arrives after SUCCEEDED | Does not regress state or re-allocate reservation |
| Authentic webhook with mismatched amount/currency/account | Not applied blindly; discrepancy routed to reconciliation |
| O1 succeeds, O2 unknown in multi-part intent | Retry does not re-run O1 or clone O2 |
| API key retention expires then old request returns | Business key and history still prevent new refund right |
| Approval revision increased after partial refund | Only valid supplemental right is granted |
| Cancel racing with worker preparing to send | Either cancelled safely or kept in uncertain state; never wrongly released |
| Unauthorized user knows idempotency key | Cannot read result or execute refund |
| Change payout account in retry request | Does not alter destination under same intent |
| Admin job bypasses regular API | Still enforces refund right, budget, and deduplication history |

For meaningful concurrency tests, synchronize threads right at key claiming, refund-right claiming, or budget claiming. Do not merely fire two requests close together and hope they both pass the read step.

Invariants that can be verified after every command sequence:

```text
each businessRefundKey has at most one corresponding intent
each operation keeps identical content and provider key across sends
confirmedRefunded + reservedRefund <= refundableLimit
each confirmed effect is recorded once
UNKNOWN does not automatically release reservation
multi-part intents do not forget already-succeeded parts
```

A sequence to test:

```text
create intent
→ worker sends
→ timeout
→ client retries with same key
→ staff retries with different key
→ success callback
→ replayed callback
→ redelivered stale message
```

The expected result is that the exact same intent continues and is recorded, creating no additional refund rights.

Integration tests must verify how the provider handles retries and keys per contract. A mock that always returns success for every key may fail to expose bugs when deduplication expires or when the same key carries different content.

## 15. Observability and operational recovery

Useful monitoring data includes:

- Intent, entitlement, business key, and related operations.
- Tenant, original capture, provider account, and environment.
- Approved amount, currency, and allocations.
- Attempt count, send timestamps, provider reference, and current status.
- Which state transition held, settled, or released the reservation.
- Fingerprint comparison results and detected conflicts.
- Evidence used to conclude SUCCEEDED or FAILED_NO_EFFECT.

Do not log secrets or sensitive payment data. Logging "refund succeeded" must correspond to a verified result and committed transaction.

Alert when UNKNOWN operations persist too long, intents remain partially refunded, the same refund right is repeatedly requested with new keys, or reservation balances mismatch held operations.

If the provider returns two genuinely distinct refund references for the same operation, do not treat them as two duplicate events and ignore one. This is a financial discrepancy requiring separate recording and investigation. Journal constraints for expected effects must help surface anomalies, never drop real cash-flow evidence.

A recovery procedure should:

1. Identify the exact intent and operation, keeping existing identifiers unchanged.
2. Reconcile sent requests, account, reference, and outcomes at the provider.
3. Apply a conclusion only with sufficiently conclusive evidence.
4. Update budget, journal, and status under the defined transaction or cross-service protocol.
5. Record the operator and reason if a manual decision is needed.

Do not directly edit refunded amounts or delete operations just so queues re-run conveniently. That can turn an operational incident into a duplicate refund.

## 16. Design self-check

Before considering a refund flow idempotent, clearly answer:

1. How is a refund intent identified, beyond the client's optional key?
2. Can two actors or two different keys consume the same refund right?
3. When is the provider key chosen, and can it change on retry or new deployment?
4. Which budget prevents two operations sharing a capture from exceeding the limit?
5. On timeout, where are the unknown-outcome funds held?
6. What evidence permits releasing a reservation or creating a successor operation?
7. At which layers are event IDs and refund references deduplicated?
8. Does a multi-part intent resume only missing parts or re-run every part?
9. After cache expiration, does the system still know which rights were executed?
10. Do manual paths, batches, and background jobs enforce the same invariants?

Idempotent refunds require a chain of stable identifiers and timely budget-reservation decisions. When retries always return to the exact intent, unknown operations remain tracked, and outcomes apply once, network failures or request replays will not turn into unauthorized extra payouts.
