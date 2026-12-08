# Webhook replay scenario and business logic protection

## 1. Scenario: a valid webhook credits a wallet multiple times

A system allows customers to top up 500,000 VND into a wallet through a payment provider. The backend creates top-up request `tu_42`, stores the allowed amount and currency, and links that request to external payment ID `ptx_42`.

After successfully collecting payment, the provider sends a `payment.succeeded` event. The backend verifies the webhook, updates the top-up status, and credits 500,000 VND to the wallet.

Risk arises if the same message is sent again:

1. The provider does not receive an acknowledgment response and retries.
2. The queue system redelivers the job after a worker stops.
3. An operator resends an event to recover from an incident.
4. An attacker obtains a valid request and replays that request.

If the handler credits money whenever it sees `payment.succeeded`, a single real collection can lead to multiple wallet credits. This is a business logic security flaw: the message may be completely valid in signature, yet repeated application violates the product's rules.

**The goal of replay protection is to ensure old messages cannot create additional unauthorized effects, while still allowing valid retries that help the system recover.** In the Business Logic Security module, this requires combining business invariants, state machines, transactions, object-level authorization, and idempotent processing.

## 2. Illustrative webhook and trust boundaries

The following example is a hypothetical webhook contract for learning design, not the format of a specific provider:

```http
POST /integrations/payments/webhooks
Content-Type: application/json
X-Webhook-Signed-At: <unix-seconds>
X-Webhook-Signature: v1=<signature>

{
  "id": "evt_901",
  "type": "payment.succeeded",
  "merchantAccountId": "ma_A",
  "environment": "LIVE",
  "paymentId": "ptx_42",
  "amountMinor": 500000,
  "currency": "VND",
  "occurredAt": "2026-11-22T02:00:00Z"
}
```

`occurredAt` is the business occurrence time according to the event content. `X-Webhook-Signed-At` is the signing timestamp of the delivery, if the provider contract supports it. These two timestamps can differ significantly when there are retries or queued delays.

The backend must determine the integration configuration and permitted account scope from a trusted context. A valid signature does not mean every `merchantAccountId`, environment, or object in the body automatically belongs to the current tenant.

In the example, the backend only accepts events for account `ma_A` and environment `LIVE` per managed configuration. Then the backend looks up `ptx_42` in the server-created payment linkage to find `tu_42` and the beneficiary wallet. Do not take an arbitrary `walletId` from webhook metadata and credit money directly into that wallet.

A provider may sign data originally entered by the customer, such as order metadata. The signature proves the sender signed the data; it does not prove every value inside metadata is a trustworthy backend business decision.

## 3. Step-by-step analysis of a replay

### 3.1. First delivery commits but response is lost

```mermaid
sequenceDiagram
    participant P as Payment provider
    participant W as Webhook endpoint
    participant D as Database
    P->>W: evt_901, valid signature
    W->>W: Check signature and freshness
    W->>D: Transaction: claim event + credit wallet + record ledger
    D-->>W: Commit succeeded
    W--xP: Confirmation response lost
    P->>W: Resend evt_901
    W->>W: Authenticate current delivery
    W->>D: Detect event already processed
    D-->>W: Existing outcome
    W-->>P: Acknowledge, do not credit wallet again
```

Provider retries in this case are normal. The system must accept repeated requests safely, rather than treating every duplicate as malicious and disabling recovery mechanisms.

### 3.2. Attacker resends a captured request

Suppose an attacker obtains a copy of the request through leaked logs or a compromised integration component. If they resend the exact body and signature within the accepted time window, signature verification can still succeed.

An attacker can also send multiple copies concurrently to different instances. An in-memory `seenEvents` variable on a single instance or a non-atomic "event ID not yet seen" check will not provide sufficient protection.

You do not need to prove who sent the duplicate to protect the balance. The handler must preserve invariants whether the duplicate comes from a valid retry, an operational action, or an attacker.

### 3.3. Stale requests and stale events are not the same case

- Old request keeping the old signature with old signing timestamp: may be rejected when exceeding the freshness window.
- Old event redelivered by the provider with a new signature and new signing timestamp: can legitimately pass freshness checks.
- Two different event IDs describing the same payment: can pass event-ID deduplication yet still must not credit twice for the same effect.

These three cases require different layers of protection.

## 4. A valid signature does not prove a message has not been used

Signature verification answers the question: does the data match the signature of a trusted source? It does not answer: has this message already caused an effect?

In an illustrative HMAC design, the contract might define the signed data as:

```text
signed_message = ASCII("v1\n")
                 || ASCII(signed_at_as_transmitted)
                 || ASCII("\n")
                 || raw_body_bytes

signature = HMAC(configured_secret, signed_message)
```

This is only an example of binding version, signing time, and body. In real integrations, use the exact algorithm, encoding, and format specified by the provider; do not apply an illustrative formula to a different protocol.

Key requirements:

1. Keep the body in the exact byte sequence required by the contract to verify before business parsing. Do not parse JSON and re-serialize it to check the signature of the original body.
2. The timestamp used for freshness checks must be inside the signed data. An unsigned time header can be altered during replay.
3. Verify the exact integration configuration, account, and environment. Do not use a single shared default key and ignore allowed scope.
4. Use appropriate verification libraries, including constant-time signature comparison; do not invent arbitrary cryptographic code.
5. If there is a key ID, treat it only as a lookup hint within the managed key set. Do not fetch keys from an arbitrary URL in the request.

Request size limits and header format checks must occur early enough to prevent resource abuse. However, do not write an unverified event ID into the authoritative deduplication store: an attacker could pre-claim the ID of a real event.

HTTPS, network source restrictions, and secret management remain important. They help protect the channel and sender, but do not replace business-layer deduplication of effects.

## 5. Delivery freshness and event age

If the provider includes a signature-protected signing time, the endpoint can check an acceptance window:

```text
server_now - allowed_past_window <= signed_at
signed_at <= server_now + allowed_future_skew
```

`allowed_past_window` bounds delivery age. `allowed_future_skew` bounds clock skew into the future. Values must derive from the delivery contract and operational characteristics; there is no single right number for every system.

A learning example might use a past window of a few minutes and a smaller future skew, but do not copy those values if the provider signs once and redelivers the same signature for hours. You must understand whether they sign per delivery or per event, and whether the signature can change on retry.

Do not use the client clock or an unprotected `Date` header to decide freshness. Server clocks must be synchronized and monitored for skew; misconfiguration can reject batches of valid webhooks or widen the replay window.

Do not reject all events with an old `occurredAt` by default. A transaction from long ago may be legitimately redelivered to recover missing data. Delivery freshness and business event recency must be evaluated separately.

If the protocol lacks an authenticated delivery time, you cannot manufacture that guarantee by trusting an unsigned timestamp. In that case, rely on mechanisms the protocol actually provides, durable deduplication, business constraints, and reconciliation. A timestamp also does not replace the deduplication store, because duplicates can still arrive within the valid window.

## 6. Choosing the right identifiers for deduplication

### 6.1. Event ID and delivery ID serve different purposes

| Identifier | Common meaning | Usage |
|---|---|---|
| Event ID | A logical event issued by the provider | Candidate for deduplication if stable across deliveries per contract |
| Delivery ID | A single delivery or send attempt | Used for tracing; can change across retries so usually insufficient for business deduplication |
| Provider payment ID | An external payment or payment object | Linked to internal object to protect related effects |
| Internal top-up ID | Top-up intent created by the backend | Identifies business rules and state to protect |

Verify the meaning of each ID in the integration contract. A field named `id` does not by itself tell you whether it is an event ID or a delivery ID.

### 6.2. Scope of the event acceptance record

An illustrative deduplication key:

```text
event_identity = (
    provider,
    authenticated_merchant_account,
    verified_environment,
    event_id
)
```

Account and environment must match the verified integration configuration. Having a signed body is a necessary condition, yet the backend must also verify that the account in the body belongs to the configured set for that endpoint or key.

Scoping prevents the same string `evt_901` across two providers, two accounts, or test and live environments from being mistaken for the same event. Sandbox data must never trigger crediting real money.

### 6.3. Same event ID but different content

The event store should keep a fingerprint of business-meaningful fields, such as event type, payment ID, account, environment, amount, and currency.

If the same identifier arrives with different meaningful immutable fields, do not overwrite the old event or execute the new content. Record the conflict and route it to an appropriate investigation or reconciliation workflow.

You can also store a hash of the raw body for integrity checking and auditing. However, do not assume every byte-level difference is a business conflict: a provider may re-serialize JSON or change delivery metadata while keeping the same event. Comparing raw body versus canonicalized fingerprint must follow the protocol's exact immutability commitments.

## 7. Two uniqueness layers: accepting events and creating effects

Event-ID deduplication is not enough. For example, a provider emits `evt_901` and `evt_902` both reporting that `ptx_42` succeeded. The two inbox records are distinct, yet crediting the money for the same top-up may still happen only once.

In the example where each top-up request has one allowed funding credit, two illustrative constraints are:

```sql
-- A logical event can be registered only once in the exact scope.
UNIQUE (provider, merchant_account, environment, event_id)

-- A top-up request can have only one valid funding credit entry.
UNIQUE (topup_id, ledger_effect_type)
```

Identifier columns need appropriate non-null rules. `ledger_effect_type` here is an effect type such as `FUNDING_CREDIT`, not an arbitrary string chosen by the webhook.

Beyond this constraint, the linkage between provider payment ID and top-up request must be controlled so the same collection cannot be reassigned to another request. If the product allows multiple installments or partial payments, invariants must be designed around that exact effect unit rather than mechanically applying "one ledger entry per object".

If there is evidence of two genuinely distinct collections for an intent that allows only one, do not mask the excess collection by treating everything as a normal duplicate. Record the discrepancy and reconcile or refund per procedure. Deduplication must not hide real financial obligations.

## 8. Synchronous processing with inbox and transaction

An inbox is durable storage recording received events along with processing status. When effects reside in the same database, inbox, ledger, balance, top-up state, and outbox can be written in a single transaction.

### 8.1. Illustrative processing flow

The following is pseudocode showing the sequence, not directly runnable Java or SQL:

```text
config = resolveTrustedIntegrationConfiguration(request)
rawBody = readBodyWithSizeLimit(request)
verified = verifySignatureUsingProviderContract(config, request.headers, rawBody)
requireVerifiedDeliveryFreshnessWhenSupported(verified, serverClock)

event = parseAndValidateSupportedSchema(rawBody)
scope = requireAccountAndEnvironmentAllowed(config, event)
identity = eventIdentity(scope, event.id)
digest = businessFingerprint(event)

outcome = inDatabaseTransaction:
    inbox = reserveOrFindEventAtomically(identity, digest)

    if inbox refers to an existing committed record:
        requireSameBusinessFingerprint(inbox, digest)
        return ALREADY_RECORDED

    topup = loadTopupByTrustedProviderMappingForUpdate(scope, event.paymentId)
    requireEventBelongsToTopup(event, topup)
    requireExpectedAmountAndCurrency(event, topup)
    requireEventTypeAndTransitionAllowed(event, topup)

    if matchingFundingEffectAlreadyExists(topup, event):
        markInboxProcessedWithoutNewEffect(inbox, topup)
        return BUSINESS_EFFECT_ALREADY_EXISTS

    requireTopupEligibleForFunding(topup)
    ledger = insertFundingCreditWithBusinessUniqueness(topup, event)
    updateWalletBalanceAtomically(topup.walletId, ledger)
    transitionTopupToFunded(topup)
    writeOutboxEventWithStableIdentity(ledger)
    markInboxProcessed(inbox, ledger.id)
    return APPLIED

# Acknowledge only after the transaction has committed successfully.
return acknowledgementAccordingToProviderContract(outcome)
```

`requireEventTypeAndTransitionAllowed` must distinguish an equivalent repeated success event from a new state transition. It must not exclude the branch that recognizes an already-existing effect solely because the current status is already `FUNDED`.

`reserveOrFindEventAtomically` must rely on a unique constraint or equivalent atomic mechanism in a shared data store. When requests with the same ID contend, one request may have to wait for the other transaction to finish or retry the read step within limits. Do not use an in-memory lock on a single instance as a substitute.

### 8.2. Changes that must commit together

If crediting the wallet succeeds without recording the inbox and the process stops, redelivery can credit again. If the inbox is marked processed before crediting the wallet, a failure can leave the money uncredited while all retries are skipped.

The transaction must ensure either all related effects are recorded, or all uncommitted changes roll back. Ledger write errors, unique constraint errors, or balance update failures must not be swallowed while continuing to commit a success status.

If the connection drops while confirming commit, the application may not know whether the transaction succeeded. Keeping the event and effect identifiers unchanged on retry allows resolving the outcome. A connection exception is not guaranteed proof that a rollback occurred.

### 8.3. ACK must not arrive before durable data

In the illustrative contract, the endpoint returns a success response such as `204 No Content` after commit for an applied event or a recorded valid duplicate. Follow the actual ACK and retry rules of the real provider.

If success is returned before durable persistence, the process can crash and the event is lost because the provider considers delivery complete. If the database is unavailable, do not fall back to crediting the wallet while skipping the deduplication store.

An event with an invalid signature or outside the integration scope must not be treated as a valid duplicate. An event with a valid signature but mismatched amount or unmapped object must be handled under an explicit error and reconciliation policy—not by crediting first and checking later.

## 9. Asynchronous processing and worker recovery

The endpoint does not have to complete business processing during the HTTP request. Another model is:

1. Verify the request and integration scope.
2. In a transaction, save the inbox in state `RECEIVED` and the required job or outbox data.
3. Commit and then ACK per contract: the system has durably accepted it, not necessarily credited the wallet yet.
4. A worker reads the inbox and processes the business effect in a separate transaction.
5. In the processing transaction, write ledger, balance, status, outbox, and inbox `PROCESSED` status together.

When receiving the same event again in state `RECEIVED`, the endpoint does not need to create a new logical job. However, the system must have a mechanism ensuring that accepted work is actually run or recovered; ACKing is only safe when durable acceptance has a continuation path.

If the worker stops after commit but before acknowledging the job to the queue, redelivery must see the effect already exists and finish without a new effect. If the worker stops before commit, uncommitted changes must roll back.

An expired lease does not prove the old worker stopped. Both the new worker and old worker can exist simultaneously. Locks, conditional updates, ownership tokens, or fencing appropriate to the design are needed alongside business unique constraints. Do not rely solely on a `PROCESSING` flag in a cache.

If the worker calls an external service, the internal transaction does not cover that call. Every external effect needs a stable operation ID, receiver-side idempotency if supported, and lookup or reconciliation when the outcome is unknown. An outbox can be resent; never claim "exactly once" for the entire flow just because an inbox and outbox exist.

## 10. Replaying old events must not regress the state machine

Event-ID deduplication only blocks the same event. It does not handle all different events or all delivery orders.

Suppose the system recorded the funding and then processed a reversal event. Afterward, an old success event reappears with a new delivery signature. The handler must not grant funding again or revert the state from `REVERSED` back to `FUNDED` just because the event type is `payment.succeeded`.

| Internal state and incoming event | Required handling |
|---|---|
| Not funded, valid success for the right payment | Check conditions and create funding effect once |
| Funded, same success event | Event duplicate, create no new effect |
| Funded, different event ID for the same successful payment | Recognize existing effect, do not credit again |
| Reversed, old success event | Do not re-grant funding; preserve history and reconcile if conflicting |
| Funded, old failure event | Do not arbitrarily regress confirmed state |
| Valid refund or chargeback received | Handle as a separate effect type with its own conditions and identity |
| Event lacks sufficient info or conflicts with state | Query trusted source or route to reconciliation workflow |

Do not assume arrival order is business order. Nor is `occurredAt` automatically a reliable global sequence number for all state transitions. If the provider supplies a revision or sequence with specific guarantees, use it per that contract; otherwise, design appropriate state transitions and reconciliation.

When querying the provider is necessary, use configured endpoints and account credentials along with verified identifiers. Do not fetch an arbitrary URL from a webhook to "verify" an event, as doing so can open additional avenues for system abuse.

## 11. Distinguishing retries, duplicates, and security anomalies

| Observation | Interpretation | Protective action |
|---|---|---|
| Same event ID, same business content, valid current signature | Could be a normal retry or intentional replay | Create no new effect; ACK according to durable acceptance state |
| Intact request with overly old signing timestamp | Delivery no longer satisfies freshness if protocol has this guarantee | Reject per contract; do not update business state |
| Valid new signature for an already-processed event | Provider may be redelivering an old event | Deduplication must still block repeated effects |
| Same ID but different amount or immutable target | Content anomaly or contract misunderstanding | Do not overwrite; record conflict and investigate |
| Different event IDs for the same funding effect | Event deduplication is insufficient | Use invariants and business unique constraints |
| Valid signature but belonging to another account or environment | Wrong integration scope | Do not affect current tenant or balance |
| Many new keys or IDs from invalid requests | Could be resource abuse | Limit input size and rate; do not let them fill the deduplication store |

For authenticated conflicts, only ACK if the system has durably saved quarantine status along with an appropriate follow-up workflow. Do not return success and silently drop important events. Conversely, continuous retries will not cure a data conflict; operations and reconciliation are required.

The goal is not to guess intent from each request, but to preserve exact effects and leave sufficient evidence when anomalies occur.

## 12. Retention periods, caches, and very late replayed events

Timestamps and deduplication stores have different lifecycles. An old request can pass the signing window, yet the provider can re-sign the same event days later. Therefore, inbox retention cannot simply match a few minutes of the freshness window.

Retention policy must consider provider retry durations, queued jobs, manual resends, incident recovery, and reconciliation needs. There is no single TTL right for every event type.

**Pruning the inbox does not erase the funding recorded in the ledger.** When an old event ID is no longer in the inbox, retained business constraints and linkage data must continue to prevent re-crediting the same money. Markers or compact references can be kept longer than full payloads.

Caches can reduce lookup load, but a lost, evicted, or unsynchronized cache across instances must not remove the last line of protection for balances. Using a cache as the sole proof that an event "has never been processed" is risky.

Backups and restores must also maintain consistency across inbox, ledger, balance, and business state. If the inbox is restored to an earlier point than financial data, already-processed events can look new. Durable invariants and reconciliation must resolve this, rather than bulk-replaying everything simply because event IDs are missing.

## 13. Testing logic attack scenarios

Tests should send requests across multiple instances or workers where the environment allows, while observing ledger entry counts, balance changes, and final state. Checking only `2xx` or `4xx` responses is insufficient.

| Test scenario | Assertion required |
|---|---|
| First valid webhook delivery | Creates exact one funding credit, adds exact 500,000 VND |
| Sequential resend of same event | No new ledger entry or wallet credit effect |
| Concurrent copies sent to multiple instances | Only one transaction commits the funding effect |
| Drop ACK after commit then let provider retry | No lost result and no extra money credited |
| Crash process before commit | No partial balance update from rolled-back transaction |
| Crash worker after commit, before queue ACK | Redelivery of job creates no new effect |
| Replay intact request after freshness window | Rejected if protocol has authenticated delivery timestamp |
| Modify timestamp to make old request look fresh | Signature verification fails when timestamp is part of signed data |
| Provider re-signs already-processed event ID | Freshness may pass, yet no new funding occurs |
| Change delivery ID while keeping event ID | Still recognized as the same logical event |
| Different event ID for same funding | Business constraint blocks second effect |
| Same event ID but different amount with valid signature in test env | Does not overwrite old content; records conflict |
| Change JSON whitespace without re-signing raw body | Verification fails if contract signs raw body |
| Deliver same event re-signed with different serialization allowed by contract | Does not report conflict solely due to byte differences when immutable meaning is unchanged |
| Sandbox or other account signature | Does not credit real balance of current tenant |
| Metadata contains someone else's wallet ID | Does not bypass server-side linkage and object-level authorization |
| Amount, currency, or payment ID mismatches top-up request | Creates no funding; clear discrepancy handling path |
| Old success event arrives after reversal | Does not restore funding or illegally regress state machine |
| Wipe deduplication cache and resend | Durable protection layer keeps balance accurate |
| Inbox expires then provider redelivers event | Does not re-credit effect already in ledger |
| Data store unavailable | Does not ACK as processed without durable acceptance; does not bypass deduplication |

Core assertions for the example: total funding for `tu_42` is exactly 500,000 VND; linkage with `ptx_42` is not reassigned to another wallet; there is only one valid funding ledger entry; and an old event does not invalidate a properly processed reversal transition.

## 14. Operations and threat model boundaries

Logs should correlate events, integration accounts, business objects, and ledger entries, while avoiding logging secrets or sensitive payment data. Useful metrics include duplicate rates, invalid signatures, out-of-window timestamps, content conflicts, unmapped events, and inbox job backlogs.

Do not use high-cardinality event IDs as metric labels. Limit body size, pending jobs, and request rate so the webhook path does not become a resource-exhaustion vector. Monitoring integration keys, server clocks, and reconciliation jobs helps detect discrepancies before impact spreads.

During key rotation, the accepted key set must align with the exact configuration and protocol time policy. Do not keep old keys indefinitely just to let all old requests remain valid. Already-processed events must still be deduplicated even if signed by another still-accepted key.

The replay model assumes an attacker possesses a copy of a message, not the ability to sign arbitrary content themselves. If the signing secret is compromised, an attacker can forge new event IDs and timestamps; replay protection will not automatically detect all such forged events. In that case, key incident response, source data verification, and reconciliation are needed alongside the invariants already protecting effects.

## 15. Self-check questions

1. Why can a webhook with a valid signature still be a dangerous replay?
2. In what responsibilities do Event ID, delivery ID, and provider payment ID differ?
3. Why does an authenticated signing timestamp not replace event deduplication?
4. If the ACK is lost after commit, what must redelivery do?
5. Why can event-ID-only deduplication still credit money twice?
6. What prevents an old success event from re-granting funding after a reversal?
7. When the inbox expires or the cache loses data, which protection layer continues to keep the balance accurate?

A secure webhook handler must properly authenticate the message and scope, recognize repeated deliveries, protect effects with transactions and invariants, and then ACK based on durably persisted data. Those layers allow the system to recover from valid retries without turning an old message into a new authorization grant or money credit.
