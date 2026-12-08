# Payment confirmation trust

A browser page displaying "payment succeeded" is not proof that an order has been paid. Even a webhook with a valid signature is not enough to conclude payment: the transaction could belong to a different receiving account, a test environment, an old revision, or merely an authorization.

In the **Payment Rules** chapter, payment confirmation trust is the process of turning an external notification into a well-founded business decision. The backend must verify the origin, interpret state semantics accurately, bind evidence to internal objects, and update data according to invariants. If one link is skipped, an attacker can unlock fulfillment using a confirmation that does not prove the corresponding payment obligation.

## 1. Objectives and scope

After this lesson, you should be able to:

- Distinguish client claims, provider notifications, and evidence sufficient to recognize payment.
- Identify the attributes that must match between external evidence and an internal payment attempt.
- Design webhooks, server-to-server lookups, and reconciliation to uphold the same confirmation policy.
- Prevent replays, duplicate processing, out-of-order events, and applying old outcomes to new orders.
- Test ways trust in callbacks can be abused rather than checking only whether signatures pass or fail.

The primary example uses a prepaid order in a production environment with one payable snapshot and one payment attempt paying the entire snapshot. "Paid" in the example requires capture evidence conforming to the integration contract; authorization or completing customer authentication alone is not enough.

If a system allows shipping after authorization, cash on delivery, deposits, or multiple payments, separate states and conditions must be defined. Never use one generic "success" state to stand in for every model.

## 2. From claim to evidence and decision

### 2.1. Three layers to keep distinct

1. **Claim**: a party says the transaction succeeded.
2. **Accepted evidence**: the system verifies the origin, target object, and meaning of the information per the integration mechanism.
3. **Business decision**: the evidence meets the conditions to update the right obligation, right revision, and trigger downstream actions.

A browser callback can be a useful claim for user experience. A verified webhook can be valuable evidence. Marking an order paid still requires a business decision based on internal contents and state.

Never turn a request-supplied `verified = true` flag into the evidence layer.

### 2.2. Example of an exploitable endpoint

```http
POST /orders/ord_701/payment-confirmation
Content-Type: application/json

{
  "paymentId": "pay_any",
  "status": "SUCCESS",
  "amountMinor": 1200000,
  "currency": "VND"
}
```

If the backend checks that the user owns the order and saves `paid = true`, the buyer themselves can confirm a transaction that never occurred. Permission to act on an order does not include permission to fabricate facts about collected funds.

A client-called endpoint may ask the backend to **re-check** an already known attempt. It must not let the client dictate the outcome:

```http
POST /orders/ord_701/payment-attempts/attempt_29/refresh
Content-Type: application/json

{}
```

The backend checks permissions on the order and attempt, then uses stored details to query over a server-to-server channel. Never take an arbitrary payment ID from the client and assign its outcome to an open order.

## 3. Evaluating confirmation sources

| Source | What can it indicate? | Conditions and limitations |
| --- | --- | --- |
| Query string on return URL | Browser was redirected back with some parameters | Users can open the URL directly; never use directly to recognize paid |
| JavaScript or mobile SDK callback | Outcome observed by client-side app | Requires backend verification per contract; callbacks do not grant ledger-update authority |
| Verified webhook | Provider emitted a specific event | Must check account, environment, target object, state semantics, and deduplication |
| Server-to-server API lookup | State of the object at the provider | Uses endpoints, credentials, and payment references controlled by the system |
| Reconciliation file or record | Financial data from an imported source | Requires source verification and per-transaction mapping; never infer from end-of-day totals alone |
| Transfer screenshot or customer-uploaded notice | Customer provides a document requesting inspection | Not authoritative confirmation that the merchant account received the right funds |

TLS on a webhook endpoint protects the connection as configured, but a public HTTPS endpoint does not prove the caller is the provider. IP allowlists can be an additional layer per integration; they do not replace proper origin verification mechanisms.

A signed payment link or QR code can prove the payment instruction was issued by the system. It does not prove the buyer executed that instruction.

## 4. Invariants that must hold before recognition

### 4.1. Evidence belongs to the exact expected transaction

Evidence used for confirmation must bind to at least the following dimensions, per the integration model:

```text
provider
providerAccount or merchantAccount
environment
providerPaymentReference
internal paymentAttempt
associated order and payment snapshot/revision
confirmed amount, currency, and operation type
```

Tenant and revision may not appear in provider data. In that case, they are resolved from the server-created internal link between the attempt and the external payment object.

Do not assume metadata containing `tenantId` or `orderId` is independent evidence. A provider can sign an event containing metadata that the application previously allowed a client to input. A signature proves the message came from the provider under the integration mechanism, not that every underlying datum is business-valid.

### 4.2. Evidence has the exact required meaning

In the prepaid example:

```text
capture is confirmed
AND captured amount satisfies snapshot
AND currency matches
AND receiving account and environment match
AND payment reference belongs to the expected attempt
```

An "authentication completed," "checkout completed," "request accepted," or "authorized" event is not automatically equivalent to capture. The adapter must interpret state names and structures per the concrete contract rather than scanning for the string "success."

Capture also does not mean the funds can never face refunds or disputes later. "Paid" is a semantic state in the business lifecycle, not a guarantee that all financial risk has ended.

### 4.3. Decisions apply only to the appropriate scope

- Evidence for attempt A does not pay for attempt B merely because the buyer is the same.
- Outcomes for snapshot revision 8 do not automatically pay for revision 9.
- Test evidence must never update production orders.
- Outcomes under merchant account A must not be used for obligations requiring funds to go to account B.
- One financial transaction must not be recognized multiple times because multiple notifications arrived.

If funds are found to have been collected but cannot be matched cleanly to a current obligation, preserve the evidence and route it to reconciliation. Never auto-assign to a "similar-looking" order by email or amount.

## 5. Build the chain of trust from initiation

A solid confirmation flow begins before the webhook:

1. Backend determines order, snapshot, and payment permissions.
2. Backend creates the attempt along with a stable operation identifier.
3. Outgoing provider requests use account and environment from controlled configuration.
4. System persists the link to the external object within the provider/account/environment scope.
5. All subsequent webhooks or lookups traverse this link.
6. Recognition decisions bind back to the original snapshot.

Conceptual data model:

```text
PaymentAttempt
  id, tenant_id, order_id, snapshot_id, order_revision
  provider, provider_account_id, environment
  provider_payment_reference, merchant_reference
  expected_amount_minor, currency
  state, version

PaymentEvidence
  id, source_type, source_reference
  provider, provider_account_id, environment
  provider_payment_reference, financial_operation_reference
  normalized_state, amount_minor, currency
  observed_at, provider_event_time
  verification_context

WebhookInbox
  provider, provider_account_id, environment, event_id
  payload_reference_or_digest, processing_state, received_at

OutboxEvent
  event_id, aggregate_id, aggregate_version, event_type, payload
```

Evidence and history records explain why a state was recognized, rather than having only a boolean column of unknown origin.

If creating the provider object times out, the object may have been created. Query or retry using the stable identifier per the integration contract, then complete the link. Never take a client-declared payment ID as a shortcut to "fix" an attempt with an unknown outcome.

The provider payment reference link must not be arbitrarily replaced via a normal update request. If remediation is needed, use an authorized workflow with an audit trail.

## 6. Verify webhooks without creating bypasses

### 6.1. Preserve the exact data required by the verification mechanism

If the signature scheme signs the raw body, verify against the exact byte sequence per contract. Parsing and re-serializing JSON can alter whitespace, field ordering, or representations and break signature matching.

Decisions regarding encoding, headers, algorithms, timestamps, and keys belong in the integration's adapter. Do not invent a single generic verification algorithm applied across all providers.

Conceptual flow:

```text
raw body + headers + configured endpoint context
    → adapter verifies origin and content
    → event parsed per supported schema
    → durable inbox
    → match attempt and obligation
    → business decision
```

Unverified payloads must never alter payment state. Never add a branch saying "if signature fails, trust status anyway to avoid losing orders."

### 6.2. Verification configuration is also a trust boundary

Secrets or keys used for verification must come from authorized configuration. If a notification includes a key ID, use it only to select from the appropriate trusted key set; never fetch keys dynamically from an arbitrary URL inside the payload.

Separate accounts, endpoints, and environments per the integration model. Verifying with a sandbox secret is insufficient for production. During key rotation, the acceptance window for old keys and key-selection rules must be explicit; never disable checks as a default transition step.

Never trust `X-Signature-Verified: true` headers from the Internet. If an internal gateway verifies on behalf of the application, protect the internal channel, strip forged external headers, and block traffic bypassing the gateway.

### 6.3. Timestamps and replay protection

Distinguish:

- When the business event occurred.
- When the provider created the event.
- When a specific delivery was signed or sent.
- When the backend received the request.

A validly redelivered old transaction does not necessarily carry a recent transaction timestamp. Conversely, a signature still within the acceptance window does not mean the event has not already been processed.

Timestamp checks must follow the provider's mechanism; do not impose an arbitrary short window on `created_at` that drops delayed webhooks. Replays still must be blocked using event and business-transaction identifiers.

If a delivery no longer meets verification conditions, do not use it for direct updates. Independently querying a known attempt can serve as a recovery path per policy, with its own verified source and outcome.

### 6.4. Record events for processing only after verification

If an event ID is inserted into the deduplication store before verification, an attacker can send a forged ID to make the real event get treated as already processed. Unverified receipts may be logged separately, but must not occupy successful identifiers in the business pipeline.

Payloads must have size limits and consistent parsing. Never allow the verifier to interpret one value while the business processor interprets another due to ambiguous structure or inconsistent duplicate-field handling.

## 7. When is a server-to-server lookup needed?

A rich, verified webhook can serve as evidence under a provider's contract. Not every integration must make an extra API call for every event.

Lookups are helpful when an event only signals a change, lacks required amounts or states, needs to distinguish cumulative from incremental data, or exposes conflicts.

Lookup requests must use:

- Base URL and endpoint from trusted configuration.
- Credentials for the exact provider account.
- Reference already linked to the internal attempt.
- Environment matching the obligation being processed.

Never call an arbitrary `verificationUrl` sent by a client or payload. That both corrupts the confirmation source and turns the backend into a tool calling out-of-scope resources.

Lookup results may not immediately reflect the latest state depending on the integration. When a webhook and a query conflict, apply a policy based on each source's semantics and authority level; never pick whichever source says "success" first to wave it through.

If evidence remains insufficient, keep a pending or reconciliation state. Temporary gateway unavailability is never a reason to mark an order paid.

## 8. Inbox, transactions, and webhook acknowledgment

### 8.1. "Received" differs from "applied"

Providers may redeliver events when no appropriate response is received. Backends follow two common patterns:

- Complete the necessary transaction before acknowledging receipt.
- Save the verified event to a durable inbox, acknowledge receipt, and process asynchronously.

With the second approach, returning success only means the system accepted responsibility for processing. The inbox needs retries, processing states, and stuck-event detection. Never return success while holding the event only in volatile memory where a crash loses it.

Inbox states might be:

```text
RECEIVED
PROCESSING
APPLIED
IGNORED_DUPLICATE
QUARANTINED
FAILED_RETRYABLE
```

Specific names depend on design. What is essential is that "event ID received" never equates to "obligation successfully updated."

### 8.2. Deduplication scope

The inbox key can include:

```text
(provider, provider_account_id, environment, event_id)
```

This is delivery/event-level deduplication. Because one capture can appear across multiple distinct event IDs, deduplication at the financial-business level is also required:

```text
(provider, provider_account_id, environment,
 financial_operation_reference, operation_kind)
```

Actual identifier scopes must match the provider. Never treat an ID as globally unique if the contract guarantees uniqueness only within an account.

An event returning cumulative capture totals must not be booked as a new capture. Adapters and storage models must distinguish snapshot updates from incremental postings.

### 8.3. Update within the same transaction

An inbox worker flow might:

```text
1. Claim event processing rights under the inbox's contention mechanism.
2. Resolve the attempt from internal links.
3. Fetch supplementary evidence if needed, outside long locking transactions.
4. Begin transaction.
5. Lock the attempt and related obligation in a consistent order.
6. Re-read state and verify evidence against the snapshot.
7. Record the not-yet-applied financial operation.
8. Update the obligation and revision state per policy.
9. Write outbox entries for downstream business events.
10. Mark inbox applied or record the corresponding processing outcome.
11. Commit.
```

If the worker crashes before commit, retries must be able to rerun without creating duplicate effects. Never mark `APPLIED` first and update the order in a separate transaction.

If a valid notification arrives for which no attempt can be found yet, route it to a holding queue or controlled reconciliation. Never pick an arbitrary order with a matching amount and attach the transaction just to clear a backlog.

### 8.4. Concurrent callbacks still require concurrency control

A webhook and a reconciliation job can confirm the same transaction simultaneously. An ordinary `SELECT` checking "not yet recorded" is not enough; two transactions can both see nothing yet.

Unique constraints for applied business operations, locking or version control, and transactions for related updates are required. A transaction that loses contention must read the existing result or roll back cleanly rather than continuing to emit side effects.

If the user edits or cancels the order at the same time, confirmation must re-evaluate revision and state under shared protection. Never decide based on a read taken before a network lookup and then write unconditionally afterward.

## 9. State machine for evidence and orders

States of payment attempts, financial evidence, and orders are related, not a single shared column.

Example:

| Observed event or outcome | Appropriate decision in prepaid model |
| --- | --- |
| Client returns to return URL with "success" | Show checking status; read state from backend |
| Provider accepts processing request | Attempt pending; do not recognize funds collected yet |
| Customer authentication completed | Record authentication step per integration; do not treat as capture |
| Authorization confirmed | Record collection authority; does not yet meet example's capture condition |
| Capture matches attempt, account, currency, and amount | May recognize corresponding obligation after checks and transaction |
| Capture for old revision arrives after order changed | Record funds against original object; handle discrepancy per workflow |
| Refund or dispute | Open corresponding workflow; preserve capture history |
| Insufficient or conflicting outcome | Wait for verification or reconcile; never unlock shipping solely on timeout |

An overall flow diagram:

```mermaid
sequenceDiagram
    participant C as Browser
    participant A as Backend
    participant D as Database
    participant P as Provider
    participant W as Confirmation Worker
    C->>A: Create payment for known revision
    A->>D: Save snapshot and attempt
    A->>P: Create payment with server context
    P-->>C: Complete or redirect
    C->>A: Read order status
    P->>A: Send webhook
    A->>A: Verify origin and parse event
    A->>D: Persist to durable inbox
    A-->>P: Acknowledge receipt
    W->>D: Read inbox and attempt link
    opt Supplementary evidence needed
        W->>P: Query known object
        P-->>W: Status per account and environment
    end
    W->>D: Reconcile, apply, and write outbox transaction
    C->>A: Read recognized status
    A-->>C: Outcome for corresponding revision
```

The diagram is simplified; external object creation still needs timeout handling and link completion as discussed. The browser may receive a result earlier or later than the webhook. Neither order may alter the level of evidence required.

### 9.1. Do not lose history by regressing states

An old "processing" event arriving after capture must not turn data into "unpaid." Conversely, a new refund must not be ignored just because the system considers success to be the terminal state for everything.

Distinguish attempt progress from post-payment operations. A capture that occurred remains in history even when funds are refunded.

### 9.2. Late confirmation after cancellation

If an order was canceled while the payment attempt still had an unknown outcome, funds may still be collected afterward. Do not discard the evidence just because the order state is `CANCELLED`. Nor automatically reopen fulfillment just to make state match the collection.

Record the capture against the original attempt, keep the order per policy, and open a reconciliation or refund workflow if needed. Local cancellation does not guarantee the provider terminated all collection paths.

## 10. Java example: checking evidence before deciding "paid"

The example below illustrates conditions for recognizing a payment attempt collecting the entire snapshot. It does not perform signature verification or API calls. `ProviderSnapshot` must be constructed by a server-side adapter from verified data; it must never be used as a DTO receiving client JSON directly.

```java
import java.util.Objects;

public final class ConfirmationRules {
    public enum Environment {
        TEST, LIVE
    }

    public enum NormalizedState {
        PENDING, AUTHORIZED, CAPTURED, FAILED
    }

    public record ExpectedPayment(
            String provider,
            String providerAccountId,
            Environment environment,
            String providerPaymentReference,
            String currency,
            long requiredMinor) {}

    public record ProviderSnapshot(
            String provider,
            String providerAccountId,
            Environment environment,
            String providerPaymentReference,
            String currency,
            long capturedMinor,
            NormalizedState state) {}

    public static void requireCaptureEvidence(
            ExpectedPayment expected,
            ProviderSnapshot observed) {

        Objects.requireNonNull(expected);
        Objects.requireNonNull(observed);

        requireSame(expected.provider(), observed.provider(), "provider");
        requireSame(
                expected.providerAccountId(),
                observed.providerAccountId(),
                "account");
        requireSame(
                expected.providerPaymentReference(),
                observed.providerPaymentReference(),
                "payment reference");
        requireSame(expected.currency(), observed.currency(), "currency");

        if (expected.environment() == null
                || expected.environment() != observed.environment()) {
            throw new IllegalStateException("Environment mismatch");
        }
        if (expected.requiredMinor() <= 0) {
            throw new IllegalStateException("Not an external charge");
        }
        if (observed.state() != NormalizedState.CAPTURED) {
            throw new IllegalStateException("Capture not confirmed");
        }
        if (observed.capturedMinor() != expected.requiredMinor()) {
            throw new IllegalStateException("Captured amount mismatch");
        }
    }

    private static void requireSame(
            String expected, String actual, String field) {
        if (expected == null || !expected.equals(actual)) {
            throw new IllegalStateException("Unexpected " + field);
        }
    }

    private ConfirmationRules() {}
}
```

Key points to understand accurately:

- Record or class names do not create trust. Adapter boundaries, call paths, and construction rights determine whether data is verified.
- `expected` must come from the linked internal attempt/snapshot, never from the client body.
- A production order's environment must be pinned to LIVE during creation and configuration. The code only compares two values; if both were mistakenly set to TEST from the start, that must be blocked at configuration and data boundaries.
- `capturedMinor` must have clear semantics: valid capture total for the attempt in the example, not authorization or payout amount.
- Revision does not appear in the evidence because it is determined from the attempt's internal link; the service must resolve the obligation and handle that revision's state properly.
- Systems allowing multiple attempts or funding sources need shared obligation aggregation with deduplication, rather than requiring every single attempt to equal the full order value.

Returning normally does not mean calling `order.setPaid(true)` in an arbitrary transaction. Applying the decision requires re-checking state, concurrency protection, and recording evidence alongside related updates.

## 11. Browser returns, mobile callbacks, and pending-confirmation UX

The return URL should bring the user back to the app and show that status is being checked. It must not be a public endpoint accepting `status=paid` and updating data.

A UI flow might:

1. Receive an SDK callback or return from the payment page.
2. Send a refresh request for an attempt the user is authorized to access, if needed.
3. Read the status recognized by the backend.
4. Display "confirming" while evidence is insufficient.
5. Transition to the final outcome once the backend has committed its decision.

If the backend provides polling or status push channels, every request must still enforce object-level permissions. Knowing an attempt ID is not enough to read someone else's payment details.

Never embed webhook verification secrets or provider API keys in the frontend to "confirm faster." If a protocol has a client-side signing step, use only the data types and keys designed for clients; it never replaces backend decisions.

A URL carrying a correlation token or nonce can protect navigation context. That token does not prove funds were collected. Keep context-anti-forgery purposes separate from financial-confirmation purposes.

## 12. Alternative confirmation paths must uphold the same policy

### 12.1. Reconciliation jobs must not be more lenient than webhooks

A job polling pending statuses can rescue lost webhooks. However, the job must check the same account, environment, reference, state, currency, amount, and revision links.

There is no branch saying "elapsed too long, so assume paid." Timeout is operational information, not financial evidence.

Webhooks and reconciliation jobs can run concurrently. Both must pass through idempotent application mechanisms so ledger entries or events are not recorded twice.

### 12.2. Manual confirmation is a different evidence source

For bank transfers or exception situations, a system may have a manual confirmation workflow. The actor must hold dedicated permission, rely on appropriate reconciliation sources, and save the reason and evidence.

Never let staff simply upload a customer-submitted image and label it "provider verified." Manual evidence and integration evidence must be distinguished so trust levels remain auditable.

If business policy requires separation between checker and approver, enforce that workflow through permissions and state machines, not merely UI guidelines.

### 12.3. Do not use admin privileges to bypass all constraints

Admin dashboards, operational scripts, and customer support APIs can all introduce vulnerabilities if they allow toggling `paid` without corresponding obligations and evidence.

Exceptions need dedicated business commands, permission scopes, reasons, and audit trails. When adjusting operational status without recognizing collected funds, name it distinctly so fulfillment rights are not mistakenly opened.

## 13. Testing business logic attack scenarios

Confirmation tests must inspect committed data, evidence records, inbox, financial entries, and final side effects.

| Scenario | Invariant to verify |
| --- | --- |
| Opening return URL directly with `status=success` | Order is not automatically recognized as paid |
| Client calls refresh endpoint with someone else's attempt | Object-level authorization is enforced |
| Injecting `verified=true`, `paid=true`, or forged verification header | Data does not become authoritative evidence |
| Webhook missing or failing verification evidence | Does not update obligation; does not occupy "processed" state for real event |
| Payload modified after signing | Verification fails per contract; no business effect |
| Valid sandbox signature sent into production flow | Does not pay a LIVE order |
| Transaction with right amount but wrong merchant account | Not assigned to obligation requiring another account |
| Succeeded transaction from another order of the same customer | Cannot be used to pay the current order |
| Signed metadata containing a client-tampered order ID | Mapping still follows authoritative server-side link |
| Event confirming authorization or customer authentication only | Does not unlock states requiring capture |
| Capture from right source but wrong currency or amount | Discrepancy recorded; obligation not recognized as satisfied |
| Same event replayed multiple times | No duplicate application or new side effects |
| Multiple event IDs describing one capture | Financial transaction recognized only once |
| Cumulative event appearing multiple times | Snapshot totals not summed as incremental funds |
| Webhook and reconciliation job applying simultaneously | Only one business outcome takes effect |
| Worker crashes after inbox receipt but before commit | Event can retry; not lost or falsely marked applied |
| Old event arrives after newer state | Does not regress state or erase history |
| Capture arrives after order is canceled | Funds recorded and handled per workflow; does not auto-ship |
| Callback for old revision arrives after order changed | New revision not recognized using old evidence |
| Payload suggests an arbitrary lookup URL | Backend does not use unconfigured URL as confirmation source |
| Connection lost while querying provider | Keeps uncertain state; never auto-transitions to paid |
| Delayed delivery valid under integration contract | Processed or recovered controllably; not dropped merely due to old business timestamp |

For concurrency testing, use synchronization points so two threads prepare to apply evidence together. Afterward, inspect unique business record count, version, obligation state, and emitted side-effect intent count.

A useful test sequence:

```text
create attempt
→ client sends fake success
→ valid authorization webhook
→ backend still awaits capture
→ valid capture webhook
→ reconciliation job observes same capture
→ capture event replayed
→ old processing event arrives late
```

The outcome must have exactly one capture recognition for the obligation, no paid decision from the client callback, and no state regression from the old event.

Tests must also cover admin pages, background jobs, and exception flows. One secure webhook endpoint is not enough if another endpoint accepts the same payload and updates directly.

## 14. Auditing and handling conflicting evidence

Audit trails should answer:

- Which source did the evidence come from, and under which account and environment context was it verified?
- Which attempt, snapshot, revision, and financial operation are involved?
- How were state, amount, and currency interpreted?
- Which rules allowed or blocked recognition?
- Was the event duplicated, quarantined, pending, or applied?
- Who performed manual confirmation or remediation, and based on which documents?

Never log secrets, access tokens, or sensitive payment data. If payloads must be kept for investigation, enforce access policies, protections, and defined retention limits; do not assume all webhook contents are safe to log verbatim.

Alerts can fire when verified events have no matching attempt, accounts/environments mismatch, the same reference binds to multiple objects, or events stay stuck unapplied. A high rate of client callbacks reporting success when the backend sees no evidence can also indicate integration bugs or abuse.

When evidence conflicts, preserve the history and source of each observation. Never overwrite with the last received state at the cost of losing explainability. Remediation must distinguish "financial reality that occurred" from "business entitlements permitted to open."

## 15. Design self-check

Before allowing payment confirmation to unlock fulfillment or service access, ensure you can answer:

1. Which sources only make claims, and which can supply accepted evidence?
2. What stops a client from directly calling an endpoint to mark an order paid?
3. What does the signature or authentication channel prove, and what does it not yet prove?
4. When is the payment reference linked to the attempt, account, environment, and revision?
5. Is the confirmed state customer authentication, authorization, capture, or another operation?
6. What mechanism distinguishes repeated events, duplicate transactions, and cumulative snapshots?
7. If webhooks are lost, delayed, or conflict with query results, how does recovery preserve evidence standards?
8. When an order is modified or canceled, where does late-arriving evidence attach?
9. Do background jobs and manual confirmations maintain the exact same trust boundary as the primary flow?

Trustworthy confirmation must prove the exact financial event for the exact obligation. Protecting origins, object links, state semantics, and transactional application prevents the system from turning a success claim into an unpaid business entitlement.
