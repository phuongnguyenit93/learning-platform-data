# Channel exhaustion abuse

## 1. When recovery becomes a tool to exhaust communication channels

**Channel exhaustion abuse** is exploiting the account recovery flow to deplete sending capacity, budget, or recipient attention. Attackers do not necessarily need to guess a password or capture an OTP. Simply forcing the system to send excessive emails, SMS messages, push notifications, or voice calls can cause damage.

In account recovery, a single public request often triggers work far more expensive than the cost of sending the request: looking up accounts, generating tokens, writing data, calling providers, retrying on failure, and falling back across channels on delivery failure. This asymmetry creates amplification potential.

For example: a user is flooded with password-reset emails. That person struggles to find the legitimate message, while the service's queues and sending quotas are consumed. If the system falls back to voice calls whenever SMS fails, the incident can spill over into backup channels as well.

OWASP warns that automated forgot-password requests can flood an account's inbox or SMS and suggests controls such as per-account limits or CAPTCHA. See [OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

The defensive goal has three simultaneous parts:

- Protect users from harassment and manipulation.
- Preserve sufficient recovery capacity for legitimate requests.
- Limit costs and impact on delivery infrastructure.

Reducing send volume by locking every targeted account may protect the bill, but it helps attackers cause denial of service. Message creation authority must therefore be controlled rather than penalizing the recipient by default.

## 2. Distinguish the forms of exhaustion

| Form of abuse | Resource depleted | Consequence in recovery |
| --- | --- | --- |
| Flooding a single recipient | Inbox, phone, attention | User misses real messages or loses ability to use the channel |
| Sending to many recipients | Provider quota, budget, workers | Legitimate requests are delayed or fail to send |
| Approval push bombing | Attention and decision-making capacity | User may tap approve just to stop the annoyance |
| Paid SMS/voice abuse | Budget and delivery routes | Costs rise with no corresponding legitimate recovery |
| Repeated resends and fallbacks | Dispatches per transaction | A single initial request generates many sends |
| Filling support queues | Staff time and pending cases | Cases genuinely needing verification are delayed |

Two distribution patterns need to be recognized separately:

**Concentrated:** multiple sources target a single account or destination address. IP-based limits struggle to protect the victim in this case.

**Distributed:** each account or phone number receives few requests, but the total number of targets is huge. Per-account limits may fail to protect the service-wide budget.

A real-world system can face both simultaneously. No single rate-limit key solves the entire problem.

For out-of-band push, NIST recommends reasonable limits on the rate or total number of notifications sent to a device. The specification also states that generating a new authentication secret must not reset the failed authentication attempt counter. These are two separate budgets: number of sends and number of evidence guesses. See [NIST — Out-of-Band Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#oobver).

## 3. Examine the entire path from request to dispatch

Do not count only API requests. Visibility is needed everywhere a message can be generated.

~~~mermaid
flowchart TD
    A[Public recovery request] --> B[Admission control]
    B --> C[Look up account and registered channels]
    C --> D[Coalesce equivalent requests]
    D --> E[Check and reserve dispatch budget]
    E --> F[Bounded queue]
    F --> G[Worker re-verifies dispatch authority]
    G --> H[Email SMS push voice providers]
    H --> I[Delivery status]
    I --> J{Allowed to resend?}
    J -->|Budget available and valid| F
    J -->|No| K[Stop or follow defined workflow]
~~~

A simple amplification model:

~~~text
delivery attempts
    = incoming requests
      × triggered channels
      × maximum attempts per channel
~~~

Illustrative example: 120 requests, each sent across two channels with up to three attempts per channel, can produce up to 720 delivery attempts. This is a modeled attempt count, not an assertion that all of them are billed by the provider.

Frequently overlooked paths:

- The "resend code" button uses a different endpoint from recovery initiation.
- Workers retry independently even though the API layer enforces limits.
- Failure webhooks trigger creation of a new message.
- Failed SMS triggers a voice call, then an email.
- Support staff click send from an internal tool.
- Changing language or message template produces a different deduplication key.
- Multiple deployment regions each independently allow a full quota.

Every sending path must sit under a shared policy. Limiting one endpoint is insufficient if other paths continue sending without a budget.

## 4. Budget across multiple dimensions

An illustrative design can use the following dimensions:

| Budget dimension | Role | Considerations |
| --- | --- | --- |
| Request source | Limit automation from one source | NAT, proxies, and mobile networks can put many users behind one source |
| Account | Protect an account owner from concentrated targeting | Exhausting send quota must not turn into a login lockout |
| Destination address or number | Protect a channel even if multiple accounts use it | Do not assume one phone number belongs to only one account |
| Recovery transaction | Limit total resends, retries, and fallbacks | Switching channels must not create unlimited new budget |
| Tenant or customer group | Share resources fairly | Prevent one tenant from exhausting shared capacity |
| Channel and delivery route | Limit load and cost | SMS, voice, and email have different consumption rates |
| Service-wide | Block large-scale incidents | Needs mechanisms to preserve capacity for critical work |

Short windows to block bursts can be combined with longer windows to control total send volume. A short cooldown does not replace hourly or daily budgets if costs continue to accumulate.

If using weighted budgets:

~~~text
budget consumed
    = sum of weights of reserved or executed deliveries
~~~

Weights should reflect the system's operational goals. Not every send across every channel necessarily costs the same. When evaluating cost, pending work likely to incur charges must be counted, not just what has already appeared on an invoice.

Thresholds must be chosen from legitimate traffic, delivery capacity, risk, and service budget. No single number fits every account recovery system.

### Define stable key identifiers

Phone numbers should be normalized per application rules before being used as keys. For email, do not strip dots or everything after a plus sign under assumptions applied to every provider; genuinely distinct addresses could be merged by mistake.

An HMAC with a server-managed key can derive recipient identifiers for anti-abuse stores rather than storing plaintext addresses in every counter. This identifier can still link activity for the same recipient, so appropriate access permissions and retention windows are needed.

Do not trust client-populated IP headers. Systems must determine source from the configured trusted proxy chain.

An example at the provider layer is Twilio Verify Service Rate Limits, which lets applications supply attributes used as rate-limit keys. Provider controls can supplement defenses, but applications must still cover their own endpoints, queues, and channels. See [Twilio — Service Rate Limits](https://www.twilio.com/docs/verify/api/service-rate-limits).

## 5. Exhausting send budget does not mean losing recovery rights

This is the hardest part of recipient-based defense: outsiders can deliberately exhaust a victim's quota before the victim actually needs recovery.

Decisions must be separated:

- Should additional resource-intensive work be admitted?
- Should another message be sent?
- Should an already-issued piece of evidence be accepted for verification?
- Should an already-verified transaction proceed?
- Should account access permissions change?

An account experiencing spam may temporarily stop receiving new SMS messages, yet a valid separately stored recovery code or a backup authenticator still needs to be processed under the appropriate policy. Do not use notification-quota exhaustion as a reason to automatically reject all valid evidence.

If the user already holds a valid link, do not automatically invalidate it just because an outsider clicked resend. If every "forgot password" click cancels prior grants, an attacker can continuously push the account owner out of the recovery flow.

Dedicated capacity can be reserved for contexts with stronger evidence, but classification must be decided by the backend. A `trusted=true` flag in the request, a new cookie, or a caller-chosen idempotency key does not make a request trusted.

Even authenticated requests need limits. A compromised session must not become an unlimited message-sending tool.

## 6. Coalesce requests and design bounded resends

Coalescing equivalent requests reduces sends without introducing extra challenges for users in every case.

An illustrative coalescing key:

~~~text
accountId / purpose / channel / destinationVersion / activeRecoveryWindow
~~~

The key must be built server-side from canonical information. If the key contains a fresh client-generated `requestId`, each new request still bypasses coalescing. Conversely, an overly broad key can mistakenly collapse distinct transactions or operations.

Useful rules:

1. A pending transaction has an explicit maximum number of sends.
2. Resends obey cooldowns and long-term budgets.
3. Retries of the same dispatch have a stable identifier.
4. Resending does not automatically extend token lifetime indefinitely.
5. Coalescing does not allow callers to change the destination address or pending change set.
6. Resending a code does not reset the code-guessing budget.
7. Switching channels still consumes budget from the original transaction.

Coalescing dispatches does not mean the secret lifecycle can be ignored. If the system stores only a token digest, the raw token cannot be retrieved from the digest to resend. Designs must explicitly decide how distributable secrets are created or retained, their lifetimes, data protection, and how new grants relate to old ones.

Do not write passwords, OTPs, or recovery tokens into logs to facilitate resends. Storing job state and storing secrets are two separate responsibilities that must be designed separately.

## 7. Reserve budget before enqueuing work

Checking budgets only after calling the provider is too late. If thousands of queued jobs all saw remaining budget before execution, they can all incur costs simultaneously when workers run.

Distinguish:

- **Admission:** should the request enter the next processing path?
- **Reservation:** what budget share is held for pending work?
- **Dispatch:** has an external send actually been attempted?
- **Settlement:** how much did the final outcome consume per trusted data?

Budget checking and reservation must withstand concurrent execution across multiple instances. A non-atomic "read counter, see remaining, then increment" pattern can allow too many requests through together.

A reservation should bind to a dispatch identifier and have a clear lifecycle:

~~~text
RESERVED -> DISPATCHING -> ACCOUNTED
    |
    -> RELEASED if definitely no send attempt occurred
~~~

`DISPATCHING` can include cases where it is unknown whether the provider received the request. Do not automatically refund budget in that case solely because of an HTTP timeout.

### Illustrative Java service responsibilities

The components below are hypothetical to express the design, not existing library APIs:

~~~java
PlanResult planRecoveryMessage(
    ResolvedRecoveryTarget target,
    RecoveryFlowRef flowRef,
    Channel channel
) {
    return transactions.required(() -> {
        RecoveryFlow flow = flows.lockCurrent(flowRef.id());

        policy.requireChannelAllowed(flow, target, channel);
        destinations.requireCurrentRegisteredVersion(target);

        DeliveryKey key = deliveryKeys.fromServerState(
            flow, target, channel
        );

        if (deliveries.hasEquivalentPendingDelivery(key)) {
            return PlanResult.COALESCED;
        }

        Instant deadline = policy.deliveryDeadline(flow);
        DeliveryCost cost = costs.estimate(channel, target);

        // Atomically check and reserve all required budgets.
        Reservation reservation = budgets.tryReserveAll(
            budgetKeys.forDelivery(flow, target, channel),
            cost,
            deadline
        );

        if (reservation == null) {
            return PlanResult.SUPPRESSED;
        }

        deliveryOutbox.enqueueOnce(
            key, flow.id(), target.reference(),
            target.version(), reservation.id(), deadline
        );

        return PlanResult.SCHEDULED;
    });
}
~~~

In this model, updating reservations, checking duplicates, and writing the outbox must share the same atomicity guarantee, such as the same transactional data store. Simply placing a remote cache call inside a transaction callback does not create a joint transaction across two systems.

If multiple data stores are used, separate reservation and reconciliation protocols are needed. When a reservation's validity is uncertain, workers must not send merely to avoid making the user wait.

`PlanResult` is an internal outcome. Public endpoints should not necessarily return `COALESCED` or `SUPPRESSED`, as those values can disclose account and recipient state.

Each counter type carries a different meaning. Delivery budget can be released when it is certain no send occurred; ingress anti-abuse budgets may still count blocked requests. Do not refund all counters simply because no message ended up being sent.

## 8. Queues must have bounds and deadlines

Queues do not make work disappear; they only defer cost into the future. An unbounded queue can cause memory exhaustion, rising wait times, and a burst of sends once the system recovers.

Under a simple load model:

~~~text
if incoming work rate consistently exceeds processing rate,
pending work will continue to grow
~~~

Therefore, both admitted work and pending depth must be bounded. When thresholds are exceeded, new dispatch jobs can be coalesced or dropped per policy rather than held indefinitely.

Workers must re-check before dispatching:

- Is the recovery transaction still active?
- Are the recipient and channel version still accurate?
- Does the message or token still have sufficient useful lifetime remaining to send?
- Is the reservation still valid and owned by this worker/operation?
- Is the channel or delivery route under a protective pause?
- Has this dispatch already been processed?

If a token has expired, sending an email containing that token does not help the user recover the account. Nor should tokens be silently extended merely because the message sat in a queue for a long time.

Work groups can be separated by tenant, channel, and trust level for fair scheduling. One tenant under attack should not monopolize all workers serving other tenants.

Notifications about committed security changes must be distinguished from public recovery-initiation emails. Dedicated capacity can be reserved for this critical notification group, but clients must not be allowed to self-assign an "urgent" label to enter the priority lane.

If dedicated capacity is also impacted, alerts and defined operational playbooks are required. Do not claim that dedicating a separate queue guarantees delivery across every provider outage.

## 9. Retries and fallbacks can amplify an incident

### Retries must have their own budget or count against the reservation

A timeout can mean two things:

- The provider never received the job.
- The provider received it, but the response did not reach the application.

Retrying immediately can produce duplicate messages. If the provider supports appropriate idempotency, use a stable identifier per their contract. If not, the system must manage the unknown state and weigh duplicate-send risk; do not assume every retry is free and safe.

Retries need a maximum attempt count, a hard cutoff deadline, and randomized backoff to avoid multiple workers calling back simultaneously. These attempts must still obey channel and transaction budgets.

Delivery callbacks must be authenticated per the provider's mechanism and handled idempotently on duplicates. A spoofed failure callback must not trigger an infinite resend or fallback chain.

### Fallback is not an escape hatch from limits

The following flow is dangerous if each step has an unlinked separate budget:

~~~text
SMS blocked -> place voice call
Voice call failed -> send email
Email unconfirmed -> trigger new push
Push unresponsive -> call again
~~~

Channel switching must be a policy decision: registered channels, required evidence, remaining attempts, and total transaction cost.

A delivery failure does not prove the requester's identity. Do not switch to a weaker method simply because a stronger channel ran out of quota or the caller says they did not receive the message.

Provider protections also have scope limits. For instance, Twilio Verify Fraud Guard documentation describes protection for SMS and notes that voice is not supported by that mechanism. This illustrates why you should not assume SMS protection automatically covers fallback voice calls. See [Twilio — Verify Fraud Guard](https://www.twilio.com/docs/verify/preventing-toll-fraud/sms-fraud-guard).

When reopening a previously paused route, ramp traffic in a controlled manner and discard expired work. Flushing the entire backlog immediately can trigger a fresh quota exhaustion wave.

## 10. Design responses that do not leak channel status

On a public recovery endpoint, a response can say:

> If the request is valid and a registered channel is available, instructions will be processed. You may use another previously configured recovery method.

This message does not assert for certain that an email or SMS was sent. It fits non-existing requests, coalesced requests, and policy-suppressed requests alike.

Do not return details such as:

- This account has used up its SMS quota.
- This email has three pending requests.
- The phone number ending in specific digits is blocked by the carrier.
- Try again in the exact number of seconds left on the recipient's quota.

Such details can become tools to enumerate accounts or monitor a victim's recovery usage. Authenticated contexts may receive more specific guidance if appropriately authorized.

If ingress is throttled by caller source, the system can return a too-many-requests response independent of whether an account exists. External rules must align with the anti-enumeration model; do not use identical wording while varying status codes, payload lengths, or processing times by account.

Asynchronous processing decouples public responses from delivery outcomes, but does not by itself eliminate all leakage channels. The admission layer still has to cap lookup work and prevent unlimited fake identifiers from filling queues.

### CAPTCHA is only a cost-raising layer

CAPTCHA can reduce some forms of automation before dispatch work is generated. It does not prove the solver is the account owner, does not replace recipient budgets, and does not block all distributed sources.

User accessibility must be considered. When someone cannot complete a CAPTCHA, the fallback path must be a policy-governed recovery procedure, not a button that bypasses all controls.

## 11. Protect channels without weakening identity verification

When channels are overloaded, support pressure typically rises: users do not receive codes, staff want to send manually, and teams want to skip a step to raise completion rates.

This is when boundaries must hold:

- Do not accept a wrong OTP because the user tried many times.
- Do not skip MFA confirmation because push is throttled.
- Do not accept a new phone number as a trusted channel directly inside an unverified request.
- Do not allow support tools unlimited sending.
- Do not exempt an address from global controls merely because it was allowlisted.
- Do not treat "delivered successfully" as "account owner verified."

A valid exception may have bounded scope and duration, approved by someone with authority and logged. Exceptions must preserve required system cost and capacity limits; they must not become a flag bypassing every protection layer.

If all trusted channels are unavailable, users may have to wait or move to an alternative verification process. Immediate self-service cannot be guaranteed merely by lowering verification standards. Designs should prepare backup methods in advance, such as recovery codes or secondary authenticators, rather than inventing shortcuts during an incident.

## 12. Observe the right resources and outcomes

A dashboard showing only API request counts misses most downstream costs. Steps must be tracked separately:

| Metric group | What to understand |
| --- | --- |
| Incoming requests | Sources, rates, targeted identifiers |
| Internal decisions | Coalesced, delayed, blocked under which budget |
| Dispatch jobs | Reserved, pending, dispatched, unknown outcome |
| Delivery | Provider accepted, delivery callbacks, errors by channel |
| Cost | Reserved estimates, confirmed usage, variance needing reconciliation |
| Recovery effectiveness | Unique completed transactions, completion time, drop-offs |
| User impact | Spam complaints, support tickets, legitimate delays |
| Infrastructure | Oldest job age, backlog, retry and fallback rates |

Signals worth watching:

- Total sends surge while unique completed recovery transactions do not rise correspondingly.
- One recipient is targeted by many unrelated sources.
- Many new recipients appear on a delivery route with few subsequent verification steps.
- Retry or fallback rates climb faster than baseline traffic changes.
- Quotas near exhaustion even though the application returns success for many requests.

Do not conclude fraud solely from low completion rates. Carrier outages, delayed email, or application bugs can produce similar signals. Delivery telemetry and service health must be cross-checked.

Do not put phone numbers, emails, or tokens directly into unbounded-cardinality metric labels. Aside from data leakage, this can exhaust observability system resources. Use aggregated metrics and access-controlled logs to investigate specific cases.

Limit the volume of anti-abuse events logged as well. A blocked request should not trigger a flood of alert emails, support tickets, and heavy logs, because the defense itself could become a new amplifier.

## 13. Three applied scenarios

**A user is flooded with recovery emails:** coalesce equivalent requests, cap sends per account and recipient, and keep valid already-issued grants active per policy. The user can still proceed with valid evidence; do not lock the account solely because outsiders generate many requests.

**Distributed SMS traffic drives up costs:** service-wide, per-tenant, and per-route budgets supplement per-account limits. Send only to authorized channels; resends, retries, and internal tools all pass through the same mandatory controls.

**Provider slows down then recovers:** do not retry everything at once or switch everything to voice. Track unknown state, hold corresponding budgets, drop expired jobs, and ramp traffic back up in a controlled manner.

The design principle is: **every recovery message must have a valid reason, a recipient resolved from a trusted source, a controlled budget, and a clear expiration**. Protecting communication channels must go hand in hand with preserving safe verification continuation for the account owner.
