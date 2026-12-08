# Payment retry velocity

## Lesson objective

In the **Rate Limit Abuse** chapter, payment retry velocity is the rate and concentration of payment retry attempts over time. This control protects payment flows against rapid-fire probing, payment-method enumeration, provider resource exhaustion, and duplicate charges caused by mishandled retries.

A payment request may be syntactically valid and authorized yet still not permitted to execute immediately: the order is already paid, an earlier attempt's outcome is unknown, the user has not completed additional authentication, or the retry rate exceeds policy. Therefore, rate limiting must work alongside business invariants, state machines, object-level authorization, transactions, and idempotency.

After this lesson, you will be able to:

- Distinguish request retries, provider retransmissions, and new payment attempts.
- Choose the right events, scopes, and timing for budget consumption.
- Prevent post-timeout retries from creating uncontrolled additional payment obligations.
- Design backoff, concurrency limits, and atomic admission points.
- Test duplicate requests, late webhooks, worker reruns, and limit bypass paths.

## 1. Why payments need a dedicated retry policy

A user clicking "Pay" repeatedly may be facing slow networks, an unresponsive UI, or incomplete step-up authentication. The same symptom can also come from an automated script testing a batch of payment instruments.

Systems cannot solve both merely by disabling the UI button. Different clients, multiple tabs, SDKs, proxies, and background jobs can all keep sending requests. On the other hand, rejecting all retries prevents legitimate users from recovering interrupted transactions.

Example of a critical bug:

```text
Backend sends payment request A.
Provider processes it, but the response is lost.
Backend treats timeout as failure and creates request B with a new key.
Both A and B execute a charge.
```

A limit of "at most 5 times per minute" still allows this bug to happen. Low velocity does not prove a new operation is safe. Before checking how many attempts remain, you must answer: **could the previous attempt still produce a side effect?**

## 2. Distinguishing processing units

| Concept | Meaning in this lesson | Example |
|---|---|---|
| Order | Business demand requiring payment | An order with server-determined total amount and currency. |
| Internal payment intent | Goal of collecting a specific amount for an order | Tracks payment state, independent of client request count. |
| Payment attempt | A new business try admitted by the system | Trying an allowed payment method after the prior try has a sufficiently clear outcome. |
| Provider operation | A concrete operation at the provider | Creating a payment, authenticating, or capturing per integration model. |
| Transport retry | Retransmitting the same provider operation | Reusing that operation's idempotency key if the provider contract permits. |
| Client retry | Client resends command after receiving no response | Backend returns the existing operation when key and payload match. |
| Status query or webhook | Confirming the outcome of an existing operation | Updates state; does not automatically create a new payment attempt. |

One payment attempt may trigger multiple transport deliveries of the same provider operation. Conversely, switching payment methods or changing business details may require a new attempt once state conditions are satisfied.

This lesson models an order paid once for a defined amount. Installments, split payments, and multi-instrument combinations require their own invariants. In flows separating authorization and capture, the two steps have distinct identifiers and states; obtaining authorization does not automatically mean funds capture is complete.

Do not reuse the same idempotency key across semantically different operations just because they belong to one order. A payment-creation key does not automatically substitute for a capture or refund key.

## 3. What to count so velocity is not misunderstood

### 3.1. At least three distinct counters

| Counter | When incremented | Purpose |
|---|---|---|
| Incoming requests | Every measured request, including client retries | Protect API resources and detect spam. |
| New business attempts | When a new attempt is durably admitted | Control the number of payment tries actually authorized. |
| Outbound provider calls | Every outbound call of the measured type | Protect integration quotas, costs, and availability. |

Resending the same client idempotency key may increment the request counter without incrementing the attempt counter. Retransmitting the same provider operation may not create a new charge, yet still consumes one outbound call.

Status queries also generate load on providers. Limiting only payment commands while allowing unlimited polling can still overload the system. Separate budgets for side-effect commands and state-recovery queries, while obeying overall integration caps.

### 3.2. Do not wait for success before counting

If counters only increment on successful payments, a script can generate unlimited declined tries without exhausting its limit. While all in-flight attempts remain uncounted, many concurrent requests can also slip past the gate together.

For admitted attempt limits, pending, in-flight, and unknown-outcome attempts must all be counted. If the design reserves a slot before creating an attempt, that reservation must be counted as well, without double-counting once converted to consumed.

Declines or timeouts do not automatically refund an attempt. If a counter measures admitted attempts, that try has been used. An exception refunding an attempt based on proof it could never be dispatched needs an explicit policy and idempotent refund operation; never treat every error as a counter reset.

## 4. Selecting scopes and thresholds

### 4.1. Scopes should reflect both identity and target

Layers typically needing coordination:

- **Order or payment intent:** prevents multiple unresolved attempts from targeting the same receivable.
- **Customer:** detects a single subject probing across multiple orders.
- **Payment instrument:** detects concentrated activity on one instrument across multiple accounts, when a reliable identifier exists within the integration scope.
- **Organization or merchant:** protects shared resources and integration limits.
- **IP or device:** supplementary signal, not sole identity.

The backend resolves the caller from authenticated context and enforces object-level authorization on the order. Client-supplied `customerId`, `tenantId`, amount, and currency must never become the source of truth.

If using provider tokens or fingerprints to link payment instruments, understand the stability scope of that identifier. Do not assume tokens from two different providers represent the same instrument. Never collect raw card numbers or sensitive authentication data solely to construct rate-limit keys.

Instrument identifiers can still be sensitive. Restrict access and avoid putting them into metric labels with unbounded cardinality.

### 4.2. Illustrative policy

The numbers below serve analysis and testing, not recommended configurations for every provider or product:

| Scope | Illustrative condition | Goal |
|---|---|---|
| One payment intent | Max 3 new attempts in sliding 10 minutes | Block excessive retries for the same receivable. |
| One customer | Max 6 new attempts in sliding 15 minutes | Limit spreading across multiple orders. |
| One trusted instrument ID | Max 4 new attempts in sliding 10 minutes | Limit concentration across multiple accounts. |
| One payment intent | Only one attempt capable of continuing side effects at a time | Protect state; not merely a rate limit. |
| After a retry-eligible outcome | Do not admit new attempt before `nextAllowedAt` | Prevent rapid pounding and enforce cooldown. |
| One merchant or integration | Outbound budget tuned to contract and real capacity | Protect provider and shared resources. |

All conditions must hold simultaneously. Remaining customer budget does not allow opening a new attempt while a previous attempt is `UNKNOWN`. Passing additional verification also does not waive budget or object-level permission rules.

### 4.3. Expressing conditions over time

For a window of length `W`, we can define:

```text
U(s, t, W) = admitted attempts in (t - W, t]
             + related reservations not yet converted into attempts

A new attempt is admitted if:
  for all s: U(s, t, W) + 1 <= limit(s, W)
  and t >= nextAllowedAt
  and no unresolved attempt forbids a new try
  and permissions, order state, amount, and invariants are all valid
```

Attempts and unconverted reservations must be disjoint. Evaluation timestamps must be determined consistently by the server, never taken from browser clocks or countdowns.

Fixed windows can allow bursts right around reset ticks. If side effects cannot tolerate that burst, use sliding windows or appropriate coordination. Token buckets are useful for traffic shaping, but do not automatically guarantee "no more than N attempts in any window W."

## 5. State machine determining retry eligibility

A simplified attempt model might include:

```text
READY -> IN_FLIGHT -> SUCCEEDED
                  -> DECLINED_RETRYABLE
                  -> DECLINED_FINAL_FOR_ATTEMPT
                  -> REQUIRES_ACTION
                  -> UNKNOWN

UNKNOWN -> reconciliation -> confirmed outcome
REQUIRES_ACTION -> resume same flow -> outcome or UNKNOWN
```

State names are an illustrative internal model. Mapping specific statuses or error codes must follow the integrated provider's contract rather than seemingly equivalent names.

| Current outcome | Handling |
|---|---|
| `SUCCEEDED` | Return existing outcome; never create a new attempt for an already-paid receivable. |
| `IN_FLIGHT` or awaiting result | Return current status; never create a competing attempt. |
| `UNKNOWN` | Query, await notification, or reconcile the same operation; insufficient basis to try anew. |
| `REQUIRES_ACTION` | Continue required verification or interaction of the current flow; do not count reopening the auth page as a new attempt. |
| Confirmed `DECLINED_RETRYABLE` | May consider retry per provider policy, permissions, cooldown, and thresholds. |
| `DECLINED_FINAL_FOR_ATTEMPT` | Do not mechanically resend the same request; may need a different instrument, user action, or policy review. |

"Final for attempt" does not necessarily mean the order can never be paid. Conversely, "retryable" does not mean retry immediately, infinitely, or regardless of payment instrument conditions.

HTTP timeouts or server errors do not prove the request went unprocessed. Dropping a connection after sending can still leave a successful side effect at the provider. A "not found" query result must also be interpreted against the provider's consistency guarantees and visibility delay; never treat every miss as proof no effect ever occurred.

A user clicking cancel in the UI also does not prove the provider canceled the operation. Canceled status must be confirmed according to actual processing semantics.

## 6. Idempotency across two boundaries

### 6.1. From client to backend

An internal idempotency key must be bound to the proper scope, such as tenant, subject, and command type. The server stores a normalized business payload fingerprint to distinguish retries from modified requests.

- Same key, same payload: return existing operation or status after verifying current view permissions.
- Same key, different order, instrument, or payment-affecting fields: reject with conflict.
- New key: grants no automatic authorization; still passes through state machine and all limits.

Idempotency does not prevent abusing bulk creation of new commands. Conversely, velocity limits do not replace idempotency for a duplicated command.

For requests rejected prior to admission, the API contract must state whether rejections are saved under the key. If saved, clients must know how to initiate the next permitted try; if not persisted long-term, the backend must still arbitrate concurrent requests before creating an attempt.

### 6.2. From backend to provider

Each provider operation needs a stable internal identifier and a provider-side key per integration contract. When retransmitting an eligible operation, reuse that key and keep relevant parameters unchanged. Never mint a new key merely because a worker reran or an HTTP call timed out.

The provider key should be generated and persisted before any dispatch becomes possible, so another worker can recover the exact operation. Never rely on transient in-memory variables or a user keeping a browser tab open.

When business rules legitimately allow a new attempt, it receives a distinct identifier and clear linkage to the prior attempt; new provider operations get their own keys. This happens only when state permits, not as a way to bypass unknown outcomes.

Understand the provider's idempotency retention period and scope. An internal record still existing does not mean the provider still remembers the key. When an external key may have expired while the prior outcome remains unknown, never blindly resend as if still protected; use an appropriate reconciliation process.

Failing over to another provider does not preserve deduplication guarantees from the first provider. Failing over while an old operation's result is unknown can produce two independent charges, even if each provider handles its own idempotency keys properly.

## 7. Single retry orchestrator

Retrying across multiple layers amplifies traffic. Suppose browser, backend, and integration library each retry up to 3 times, and each upper retry triggers a full set of lower retries. One action can cause 3 × 3 × 3 = 27 executions at the lowest layer.

Specify clearly:

- Which layer owns the decision to create a new attempt.
- Which layer only retransmits the same provider operation.
- Which error types qualify for retry and which identifiers must stay unchanged.
- Total transmission count, deadlines, and outbound budgets.
- How clients poll status instead of generating extra work.

A controllable design keeps durable retry state in the backend. The frontend sends a command with an idempotency key, receives an operation ID, and tracks results. Background tasks reuse the operation ID, provider key, and persisted schedule; worker restarts do not reset counters to zero.

Ingress limits belong before appropriately expensive work, yet the backend must still identify retries of the same operation before consuming additional attempt quota. These two layers protect different resource types.

## 8. Backoff, cooldown, and deadlines

Backoff spaces out successive tries; cooldown sets the earliest permitted timestamp; velocity caps volume in an interval; concurrency limits stop multiple unresolved operations at once. No single mechanism completely replaces the others.

A retransmission schedule for the same operation can use a conceptual formula:

```text
delay(k) = min(cap, base × 2^k)

scheduledAt = max(
    now + delay(k),
    providerNotBefore,
    localCooldownUntil
) + nonNegativeJitter
```

`k` is the retry index under a defined convention. Parameters must suit the provider and business impact. Implementations must guard against integer overflow, cap retry counts, and use bounded jitter so multiple workers do not wake at the exact same instant.

If a not-before timestamp arrives from the provider, jitter must never schedule execution earlier than that mark. Retries must still re-verify eligibility at execution time; a precomputed schedule grants no authority to exceed quotas or proceed once the order is paid.

Interactive flow deadlines are not proof that payment failed. When a deadline passes, automatic new attempts can stop and transition to a reconciling notice. Never reset the intent and start over just because the user waited too long.

State-recovery queries also require their own backoff and budgets. Switching from payment retries to polling every few milliseconds does not solve the load problem.

## 9. Admitting new attempts via consistent transactions

### 9.1. Reference flow

The pseudocode below outlines a design where payment state and admission quotas share the same transaction boundary:

```text
Receive command and apply basic request controls.
Authenticate caller.

BEGIN TRANSACTION
  Lock stable payment aggregate for the order.
  Verify tenant, object-level authorization, and normalized payload.

  Arbitrate client idempotency key.
  If operation with same payload exists: return viewable status.
  If same key with different payload: reject with conflict.

  Read amount, currency, and state from trusted data.
  If already paid: return existing outcome, create no attempt.
  If an unresolved attempt exists or auth continuation is needed:
    return that flow's status/instructions, create no new attempt.

  Verify prior outcome permits a new attempt.
  Check cooldown, expiration, and relevant policies.
  Lock quota scopes in consistent order.
  Check and consume admission quota across all scopes.

  Create attempt and provider operation with stable IDs.
  Save snapshot of amount, currency, and provider key.
  Record nextAllowedAt per policy.
  Save operation result and outbox for dispatch.
COMMIT
```

If any threshold fails, no attempt quota may remain consumed on other scopes. Request or rejected-attempt counters may still increment under separate policies, but must never be confused with admitted attempts.

The lock target must cover the stable receivable. If each request can create a fresh intent for the same order and lock only that intent, separate intents can still both be paid. Arbitrate and constrain at the order or corresponding payment-target level.

Inserting missing idempotency or bucket rows must also be concurrency-safe. A read finding no row does not prevent another transaction from inserting one simultaneously. Unique constraints, proper locking, and conflict handling or transaction retries are required.

### 9.2. Service-layer Java pseudocode

The snippet illustrates component responsibilities, not a standalone runnable program:

```java
RetryResult requestPaymentRetry(Actor actor, RetryCommand command) {
    return transaction.required(() -> {
        Payment payment = payments.lockForOrder(command.orderId());
        authorization.requireCanPay(actor, payment);

        ExistingCommand existing = commands.findMatching(command);
        if (existing != null) {
            return existing.visibleResultFor(actor);
        }

        payment.requireNewAttemptAllowed();
        retryPolicy.requireEligible(payment, clock.now());

        // All scopes pass together or no attempt quota is consumed.
        velocity.consumeAtomically(payment, actor);

        // Values come from payment, never trusting client totalAmount.
        Attempt attempt = attempts.createWithStableProviderKey(payment);
        commands.bind(command, attempt);
        outbox.enqueueDispatch(attempt.id());
        return RetryResult.accepted(attempt.id());
    });
}
```

In this model, `commands.findMatching` must be properly scoped and verify the payload fingerprint; it must never look up an arbitrary global key and return another user's data. Deduplication must be backed by storage constraints, not only `if` statements.

`velocity.consumeAtomically` is a contract requiring real implementation. An atomic operation on a remote counter does not automatically join a transaction with payment tables. If two systems are separate, intentional reservation, recovery, and bounded-overshoot designs are needed; never assume independent commands are globally atomic.

### 9.3. Do not hold transactions open across network calls

Dispatch workers pick up tasks, conditionally transition state, and call providers outside short database transactions. All transmissions of the same provider operation reuse the same key per contract. Outcomes are persisted via valid state transitions and deduplication.

If a worker crashes after sending but before saving the outcome, a replacement worker cannot know the request did not execute. It must recover the same operation via idempotency or reconciliation without minting a new attempt and key.

Worker leases or locks prevent concurrent internal processing, yet cannot recall an outbound request already dispatched. A stale worker continuing after losing its lease can still cause effects unless guarded at execution boundaries. Never treat lease expiration as safe proof to pay again.

## 10. Webhooks, status queries, and preventing duplicate charges

Webhooks must be verified per provider mechanism and mapped to the exact merchant, provider operation, and payment. Verify amount, currency, and order binding before marking payment complete. A client returning to a success page is not a reliable sole source of confirmation.

Webhook processing also needs idempotency and transactions:

1. Identify the event and prevent duplicate side effects.
2. Lock relevant payment state.
3. Verify relationship, values, and valid state transition.
4. Update attempt and payment outcome per model.
5. Durably and idempotently enqueue post-payment work.

Never apply statuses purely in webhook arrival order. A stale "processing" notice must never overwrite an already succeeded status. When conflicting outcomes arrive or a change violates current assumptions, reconcile against the integration's authoritative source instead of arbitrarily ignoring it or opening a new attempt.

If two provider operations are discovered to have both captured funds for an obligation meant to be paid once, a database "one paid record" constraint only catches internal conflicts. It does not make the second charge vanish. Log an incident, reconcile, and execute authorized business compensation workflows.

The vital prevention is never opening competing attempts while a prior operation can still take effect. Velocity limits abuse exposure; they are not proof against double-charging.

## 11. Timeline example

Suppose an order is paid once, cooldown is configured, and new attempts are permitted only after a sufficiently clear outcome:

| Time | Event | Correct decision |
|---|---|---|
| 09:00:00 | Attempt A admitted | Consume 1 attempt unit, persist provider key, write dispatch task. |
| 09:00:03 | Call times out after sending | A transitions to unknown outcome; do not refund attempt and do not create B. |
| 09:00:04 | Client retries same key | Return operation A and current status; consume no extra attempt unit. |
| 09:00:35 | Client uses new key while A is still unknown | Create no new attempt, even if time cooldown may have elapsed. |
| 09:00:40 | Reconciliation confirms A declined and retry-eligible | Update state; continue enforcing cooldown and thresholds. |
| 09:01:00 | All conditions for a new try are met | Admit B with new ID, consume 2nd attempt unit. |
| 09:01:02 | B confirmed succeeded | Mark payment complete and trigger deduplicated post-processing. |
| 09:01:03 | Stale notification says A was once processing | Never revert the order back to unpaid. |

If at 09:00:40 the outcome showed A succeeded, the flow must conclude with A and never admit B. If the outcome remains unclear, keep reconciling; never treat long waiting as permission to automatically grant a new charge attempt.

## 12. Choosing responses and incident handling

### 12.1. Responses must reflect the real cause

| Cause | Required response content |
|---|---|
| Exceeded frequency or volume limit over time | Temporary restriction notice and appropriate retry guidance; HTTP 429 may apply per API contract. |
| Attempt in progress or outcome unknown | Operation ID and status for tracking; do not instruct client to generate a new key to bypass. |
| Additional authentication needed | Instructions to resume current flow and relevant expiration. |
| Already paid | Existing outcome; do not create another side effect. |
| Payload differs from previous idempotency key | Clear conflict error; do not reuse old command for different charge. |
| Missing authorization on order | Deny per authorization contract; never leak another subject's payment data. |

If `Retry-After` is supplied, it is not a promise that a new attempt will be admitted at that instant: prior state, other quotas, or provider rules may still forbid retrying. Do not return 429 for every reconciling case, as that misleads clients into thinking they just need to wait and create another payment.

### 12.2. When providers or rate-limit services fail

A slow provider can trigger a wave of legitimate retries. The system should space schedules, bound outbound calls, and surface helpful status rather than amplifying concurrent retries. Never automatically classify every customer retrying faster as an attacker.

Failure to read a counter does not mean usage is zero. For operations capable of creating charges, policy may pause new admissions or switch to queuing. Recovery flows for existing outcomes need protected budgets so new attempts do not starve them.

Local per-machine limits do not equal system-wide limits. If each machine allows N calls and many machines dispatch concurrently, totals can exceed expectations. Outbound budget designs must account for real shared scope and fallback behavior when synchronization fails.

## 13. Abuse patterns and design flaws to control

| Scenario | Why naive mechanisms fail | Relevant controls |
|---|---|---|
| Continuously rotating idempotency keys | Each request is treated as a new operation | State machine and thresholds by order, customer, instrument. |
| Creating many intents for one order | Each intent has its own key so they do not conflict | Arbitrate on stable payment target and order-level invariants. |
| Spreading activity across multiple accounts | Per-account counters alone fall short | Instrument, merchant scopes, and appropriate risk signals. |
| Changing IP or using shared networks | IP does not reliably identify one subject | Use business identity; avoid false blocks solely from shared networks. |
| Sending concurrent requests | All read remaining budget before updating | Atomic check and consumption; max one unresolved attempt. |
| Probing instruments via declined attempts | Only counting successful payments | Count admitted attempts and outbound calls; monitor failures. |
| Deliberately triggering errors to reclaim attempts | Every timeout refunds budget | Refund only with proof per counter definition; retain unknown states. |
| Calling alternate endpoints, SDKs, or background tasks | Rate limit placed only on one controller | Shared admission point inside business service. |
| Retrying across multiple layers | Total calls multiply | Single orchestrator, overall cap, and stable identifiers. |
| Switching providers on timeout | Two providers do not share idempotency | Reconcile prior operation before opening another collection path. |
| Polling too fast awaiting results | Queries omitted from integration load budgets | Backoff and dedicated state-recovery budgets. |

Thresholds must be tuned from legitimate usage data, tolerable impact, and integration constraints. Never apply one static number across every product and automatically lock accounts on breach.

## 14. Observability and effectiveness evaluation

An investigative audit trail should link request, command, payment, attempt, provider operation, and state events. Record policy version, reason codes, evaluation time, limit scopes, and retry schedule, without logging secrets or sensitive payment data.

Never write full card numbers, sensitive authentication data, integration secrets, or spendable payment tokens to logs. For necessary references, restrict access and use appropriate internal identifiers. Hashing a value does not automatically make it non-sensitive.

Useful metrics include:

- Requests, new attempts, and provider calls, distinctly separated.
- Same-operation retries and new attempts per payment target.
- Throttled rates by scope, policy version, and legitimate user cohorts.
- Count of payments in `UNKNOWN`, their age, and reconciliation duration.
- Success rate after eligible retries and confirmed duplicate-charge incidents.
- Discrepancy between outbox tasks and recorded business effects.
- Consumption of state-query budget relative to side-effect commands.

Ratios require clear denominators and windows. Dividing attempts in one hour by successful payments in that same hour can skew if the two groups belong to different order lifecycles. Use cohort analysis when evaluating retry effectiveness.

Rising block rates can stem from attacks, provider outages, or overly tight policies. Correlate reconciliation outcomes, support tickets, and legitimate behavior before concluding. You cannot infer all bypassed abuse solely from blocked-traffic data.

## 15. Testing critical invariants

### 15.1. Boundaries, timing, and state

| Scenario | Outcome to verify |
|---|---|
| 2/3 attempts used, state eligible, and cooldown elapsed | New attempt admitted; usage becomes 3. |
| 3/3 attempts used | No 4th attempt and no new provider operation. |
| Budget remaining, yet before `nextAllowedAt` | Not admitted early; client clock cannot alter decision. |
| Exactly at allowed timestamp | Applies exact boundary convention once other conditions pass. |
| Cooldown elapsed while prior attempt still `UNKNOWN` | No new attempt created. |
| Currently `REQUIRES_ACTION` | Resumes current flow per contract; reopening auth is not counted as new attempt. |
| Order already paid | Returns existing result; creates no extra charge. |
| Tampered amount or currency from client | Does not alter trusted payment snapshot against rules. |
| Attempt declined or timed out | Does not automatically refund consumed attempt budget. |

### 15.2. Concurrency and multiple scopes

Test against the real storage mechanism being protected, not just mocked counters:

1. Twenty requests with same key and payload: one internal operation, one attempt, and one business budget deduction. Without errors or retransmissions, only one dispatch; when eligible retransmission occurs, all calls keep the same ID and produce no extra effect.
2. Twenty distinct keys for the same order while the first attempt remains unresolved: no competing attempts opened even if time-window budget remains.
3. Multiple distinct orders of the same customer contending for a limit of 3: assuming all other checks pass without error, only 3 attempts are admitted.
4. Customer scope has budget left while instrument scope is full: denied, leaving no units consumed on other business scopes.
5. Multiple workers across multiple machines contending for outbound budget: aggregate obeys designed scope, not merely per-machine limits.

Use synchronization barriers so requests genuinely contend at read and update points. Verify attempts, operations, usage counts, outbox rows, and simulated provider side effects; HTTP status codes alone do not prove correctness.

### 15.3. Recovery, webhooks, and idempotency

- Lost backend response after commit then retry: returns prior operation, consumes no extra attempt.
- Same key but changed order or instrument: conflict, creates no different operation under old key.
- Worker crashes after provider processes: recovers via same operation or reconciliation without minting a new charge key.
- Duplicate webhook delivery: never records payment or runs post-processing twice.
- Out-of-order webhook delivery: never reverts succeeded status back to processing.
- Webhook with wrong merchant, amount, or currency: never marks order paid; routes to appropriate investigation.
- Provider key may have expired while outcome stays unknown: never blindly retransmits as a newly protected operation.
- Worker restart: never resets retry count, deadline, or previously scheduled timing.
- Jitter and backoff: never executes earlier than provider timestamp or cooldown; never exceeds defined call caps.
- Provider switch during unknown state: blocked or routed through defined controlled workflow, never arbitrary failover.
- Rate-limit service failure: fallback obeys policy and preserves payment invariants.

## 16. Design exercise

An order has attempt A already admitted. The provider may have processed A, yet the backend is timing out. The user opens another tab, switches payment methods, and sends a new command with a different idempotency key. Meanwhile, an old worker picks up the job again due to duplicate queue delivery.

Design the handling and answer:

1. Which state stops creating a new attempt even when velocity thresholds still have budget left?
2. Which counters increment when the client retries, the worker retransmits, or the system queries status?
3. Which identifiers and keys must stay unchanged to recover A?
4. Which conditions are sufficient to allow a genuinely new attempt B?
5. If A is confirmed succeeded after the UI reported pending, how does the backend update and notify?
6. If the state store or rate limiter is down, what behavior preserves invariants while still allowing recovery of old outcomes?
7. What durable evidence proves no two capture effects occurred for the same payment target?
