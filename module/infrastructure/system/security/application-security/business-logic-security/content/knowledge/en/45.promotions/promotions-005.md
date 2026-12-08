# Promotion schedule: protecting promotion schedules with time rules

## Objectives and scope

A promotion schedule is the set of rules defining when a promotional campaign can be used. This schedule may be a continuous interval, multiple daily time windows, recurring days, or a series of flash-sale drops.

In business logic security, a promotion schedule is a condition for granting benefits. Flawed schedule checks can allow purchasing before launch, using discounted prices after end time, extending held slots, or using an unapproved schedule. This risk persists even when every request is authenticated and free of malicious code.

A secure schedule must coordinate with campaign state, object-level authorization, policy versions, transactions, idempotency, and asynchronous processing. Countdown timers or cron jobs toggling a campaign only support UX and operations; they do not replace business checks at the point where benefit entitlement is recorded.

After this lesson, you will be able to:

- Represent effective windows with clear boundaries that leave no gaps between drops.
- Choose an authoritative time source and evaluation point in the ordering flow.
- Distinguish eligibility time from hold deadlines and payment deadlines.
- Handle timezones, recurring schedules, stale caches, and late-running jobs.
- Prevent unauthorized schedule edits, request replays, and race conditions near end times.
- Design logic-attack test scenarios based on temporal invariants.

## 1. Why is a promotion schedule a security boundary?

Suppose a 20% discount campaign only accepts entries from 10:00 until before 11:00 in the published timezone. An abuser might try to:

1. Change the device clock or a timestamp field in the request to pretend to be inside the window.
2. Hold a quote before 11:00 and then pay many hours later.
3. Enqueue a request before 11:00 so a worker creates the entitlement after the end time.
4. Replay a request carrying an old timestamp with a new idempotency key.
5. Call the checkout endpoint directly even though the offer button is hidden.
6. Edit the start time, timezone, or hold duration via an admin API lacking authorization checks.
7. Exploit a cache still reporting the campaign active after the schedule was shortened or paused.

The common thread is attempting to make the system recognize a benefit entitlement outside permitted conditions. Defense must reside in the business acceptance operation, not just where banners are rendered.

### 1.1. Distinguishing deadline types

| Deadline | Question to answer |
| --- | --- |
| Campaign window | During what interval may the system accept new benefit entries? |
| Quote expiry | Until when is a quote valid for reference or guaranteed? |
| Reservation expiry | Until when may an already-held entitlement be used? |
| Payment deadline | What conditions must a payment transaction meet and by when? |
| Fulfillment window | When are goods or services delivered/fulfilled? |

These deadlines may relate to one another but are not automatically identical. A campaign ending at 11:00 might allow a validly held entitlement to pay until 11:05. Another campaign may force completion before 11:00. Both can be valid policies if consistently defined and enforced.

## 2. Invariants and the time-interval model

### 2.1. Choosing a half-open interval

A composable representation is:

~~~text
[S, E)

S: start time, included in the interval
E: end time, excluded from the interval

eligible(t) = (S <= t) AND (t < E)
~~~

This yields clear behavior at the boundaries:

| Evaluation time | Schedule result |
| --- | --- |
| Before S | Not yet eligible |
| Exactly S | Eligible for consideration |
| Between S and E | Eligible for consideration |
| Exactly E | New-entry window has ended |
| After E | New-entry window has ended |

“Eligible for consideration” does not guarantee a discount. Subject, product, budget, usage limits, administrative state, and other conditions must still be checked.

Two adjacent drops `[10:00, 11:00)` and `[11:00, 12:00)` do not both include 11:00. There is no need to invent a tiny gap to avoid overlap.

### 2.2. Do not represent end times as “23:59:59.999”

If a campaign is effective through the end of a local calendar day, represent the end point as the start of the following day in that timezone.

~~~text
Start: 00:00 on day D
Exclusive end: 00:00 on day D + 1
~~~

A timestamp like 23:59:59.999 depends on API, runtime, and database precision. If another system keeps higher precision, the remaining fraction after that mark can be handled inconsistently.

Specify storage and comparison precision explicitly. Never round evaluation timestamps down to minutes or seconds just so late requests look valid.

### 2.3. Minimum invariants

For each schedule version:

~~~text
S < E
Every accepted new benefit entry has accepted_at in [S, E)
Every accepted entry binds to the exact schedule and policy version
No new entries are accepted when the campaign is blocked by administrative policy
Never extend a held entitlement merely because a request was retried
~~~

If multiple windows must not overlap, enforce that across the campaign's defined scope. If overlap is allowed, define explicit selection or stacking rules; never let record scan order decide how much discount a customer receives.

For campaigns with no end date, model that explicitly as an allowed policy mode. Never implicitly treat a missing end field in a malformed payload as “runs forever.”

## 3. Time sources and the business acceptance point

### 3.1. Client-provided time is non-authoritative data

Never use the following sources to decide whether a customer is inside the window:

- Device clocks, browser JavaScript, or mobile app time.
- Client-sent fields like `requestedAt`, `checkoutStartedAt`, or `clientTimezone`.
- The `Date` header or similar headers callers can set freely.
- Timestamps embedded in URLs, local storage, or unverified quotes.

Clients may send timestamps for diagnostics or display. Entitlement decisions must rely on the system time source designated as authoritative.

A signed quote token that prevents tampering can still be expired. A signature proves content integrity, not that the content is still permitted to be used.

### 3.2. Choosing the evaluation point by business meaning

A request may pass through several timestamps:

~~~text
T1: customer clicks buy
T2: gateway receives request
T3: request enters queue
T4: service acquires locks and evaluates conditions
T5: transaction recording entitlement commits
T6: payment produces a result
~~~

Do not automatically take T1, T2, or T3 as the benefit-qualifying time. If policy picks T4, a request arriving at the gateway before end time that waits on locks past end time must be rejected from receiving a new slot.

Conversely, if the business chooses “validly received at the gateway before deadline,” it needs a durable authenticated intake record, replay protection, traffic shaping, and queue-processing rules. A timestamp in a payload is insufficient to enforce that policy.

In this lesson, examples select **the moment the server checks and holds entitlement inside the transaction** as `accepted_at`. Time is read after acquiring needed locks. If the transaction rolls back, no entry was accepted.

A transaction may commit slightly after the end boundary while its acceptance timestamp fell before the boundary. That is a consequence of choosing the decision point and must be agreed with business requirements. If the requirement is to commit before the deadline, design a dedicated mechanism to enforce it; a single clock read cannot prove future commit time.

### 3.3. Taking a single consistent timestamp per decision

Within a single evaluation:

~~~text
t = authoritativeNow()

check schedule using t
compute hold deadline from t
record accepted_at = t
record reason and evaluated version
~~~

Do not call `now()` separately for each check and then write a different timestamp. Right at the boundary, doing so can produce a record showing an entry accepted after end time even though the earlier check just passed.

When using database time, understand whether the function returns transaction start time, statement start time, or actual invocation wall-clock time. Never assume every expression named “current time” has identical semantics.

A transaction opened long ago and waiting on locks can carry a stale time if using a source frozen at transaction start. Pick a source matching the defined acceptance point and avoid long-running transactions.

### 3.4. Multiple services and clock skew

If quoting, checkout, and payment services each evaluate against their own clocks, the same request can be allowed in one place and rejected in another.

Designate where new-entry acceptance is decided, persist the outcome durably, and let downstream services check the issued entitlement and its deadline. Clocks must still be synchronized and monitored for skew, yet never rely on “clocks are probably close enough” in place of an entitlement model.

Monotonic clocks are useful for measuring elapsed duration within one process. They are not shared calendar timestamps across servers or restarts.

If the time source loses sufficient reliability for boundary checks, define a clear policy: pause new entries, switch to an approved fallback source, or handle via operations. Never silently add a few extra minutes for all callers without bounds, as that alters promotional terms.

## 4. Timezones, local dates, and recurring schedules

### 4.1. Separating display time from absolute instants

A local wall-clock time without a timezone does not identify an absolute instant. Meanwhile, a numeric offset like `+07:00` fixes the offset at a specific instant but cannot fully describe recurring rules for a region.

Illustrative example of a fixed wave:

~~~text
Display start: 2026-12-01 10:00, offset +07:00
Display end:   2026-12-01 11:00, offset +07:00

Absolute start: 2026-12-01T03:00:00Z
Absolute end:   2026-12-01T04:00:00Z
~~~

The server compares absolute instants. The UI may reformat them in the published timezone or viewer's timezone, yet never let a customer's display preference alter the benefit window.

On admin APIs, either accept timestamps with explicit offsets or accept local date-time alongside a timezone identifier. The contract must define interpretation and conflict handling; never guess the timezone from the host machine's default configuration.

### 4.2. Daily schedules are not always adding fixed seconds

If the requirement is “all of day D in timezone Z,” take the start of day D and the start of the next day under Z's rules and convert them to absolute instants. Never assume every local day is exactly 86,400 seconds long.

For recurring schedules, distinguish:

| Business requirement | Modeling approach |
| --- | --- |
| Offer lasts exactly two elapsed hours | Absolute duration of two hours |
| Daily from 09:00 to 10:00 in zone Z | Rule using local time and timezone Z |
| Runs on designated holidays | Calendar date set and defined calendar source |
| Opens three fixed drops | Three intervals with distinct identifiers and versions |

“Same local time every day” and “every 24 hours” produce different results where UTC offsets change.

### 4.3. Non-existent or ambiguous local times

When a region transitions daylight saving time, a local time may:

- Map to no instant because the clock skips forward over that interval.
- Map to a single instant.
- Map to two instants because the clock falls back.

Define explicitly whether to skip non-existent occurrences, shift to the next valid time, reject the configuration, or require the admin to choose. For repeated hours, decide whether to pick the first, the second, or open two separate occurrences.

Never let a library pick an arbitrary default while campaign copy promises different behavior. If opening two occurrences, give each a unique identifier; a local-time string alone is no longer a unique key.

Timezone rules themselves can be updated. For future occurrences, track which rule version is active and whether schedules regenerate. Occurrences that already produced benefit entitlements must keep their recorded absolute instants for traceability; never rewrite history under new rules.

## 5. Separating administrative state from clock-derived state

### 5.1. A single ACTIVE flag does not describe enough conditions

Administrative states can be modeled as:

~~~text
DRAFT → APPROVED → PUBLISHED
PUBLISHED → PAUSED → PUBLISHED
PUBLISHED/PAUSED → CANCELLED
~~~

This is only an example model. Approval flows may be simpler or stricter depending on system authority requirements.

Temporal state is derived separately from the schedule:

~~~text
t < S       : UPCOMING
S <= t < E  : IN_WINDOW
t >= E      : ENDED
~~~

A campaign accepts new entries only when all conditions hold simultaneously:

~~~text
correct tenant and applicable scope
AND eligible version is PUBLISHED
AND not blocked by an effective administrative decision
AND t falls within at least one valid window
AND satisfies audience, item, budget, and usage rules
~~~

A campaign may still carry administrative state `PUBLISHED` after end time; schedule checks reject new entries. Thus, a delayed cron job updating an “ended” label never creates extra entitlements.

Similarly, an early-running “start drop” job must not open sales before S. Jobs merely trigger operational tasks; temporal conditions must still be evaluated.

### 5.2. Resume does not mean still effective

If a paused campaign is resumed after E, the resume action must not revive the old window. Check the schedule or create a new schedule version under authorized permissions.

If the business requires a closed drop never to reopen automatically if a system clock skews backward, add a final closed marker on the version or occurrence. Once closed by a trusted mechanism, new-entry permission must not return merely because one host reports an earlier time. Clock faults require dedicated handling, not automatic extensions.

### 5.3. Approvals must bind to the exact configuration

An approval should bind to the version or fingerprint of business-significant configuration, including:

- Start time, end time, and timezone.
- Recurrence rules, exceptions, and ambiguous-time handling.
- Audience, products, budget, and stacking rules.
- Hold duration, grace payment window, and rules for held entitlements.

If an admin shifts the end time after approval, do not keep using the old approval as though content did not change.

APIs must enforce authorization on the exact campaign and tenant. Permission to view schedules does not grant permission to extend a campaign; permission to edit drafts does not grant permission to publish or bypass approval.

## 6. Quotes, holds, and payment windows

### 6.1. Choosing an explicit policy for held entitlements

Two common policies:

| Policy | New entries | Held entitlements |
| --- | --- | --- |
| Hard cutoff | Accepted only in [S, E) | Must also complete the defined step before E |
| Allow completing held slots | Accepted only in [S, E) | May complete up to hold deadline D per published terms |

Never accidentally turn the first policy into the second simply because quotes or tokens have a TTL extending past E.

Under the policy allowing held slots to complete, let:

~~~text
t: valid entry acceptance time
H: maximum hold duration
G: extra completion grace after E, if allowed
P: order payment deadline, if any

D = min(t + H, E + G, P)
~~~

If completion after E is disallowed, set `G = 0`. Create an entitlement only when `D > t`. Calculations need explicit units and bounds to prevent confusing seconds with milliseconds or integer overflow on oversized inputs.

Example:

~~~text
E = 11:00:00
t = 10:59:50
H = 5 minutes
G = 2 minutes
P = 11:10:00

D = min(11:04:50, 11:02:00, 11:10:00)
  = 11:02:00
~~~

A retry at 11:01 must not take a new timestamp to recalculate D. The existing hold retains deadline 11:02. If the hold expires, creating a replacement hold is a new decision that must check the new-entry window.

### 6.2. Server-side contents of a hold

~~~text
reservation_id
tenant_id
promotion_id
schedule_revision
occurrence_id, if recurring schedule
owner_id or authorized session identifier
order_id and order content version
accepted_at
expires_at
pricing_snapshot
reserved_budget / reserved_usage
status
~~~

The hold must bind to the exact subject and content. Never allow changing items, quantities, or target order and continuing to use the old hold's discount.

A signed token can carry identifiers and verification data, yet still requires checking expiration, subject, purpose, and consumption status. Signatures do not prevent using the same token twice without proper deduplication.

### 6.3. Hold expiration does not automatically make refunding budget safe

When no payment command has been sent, the system may expire the hold per policy and release held budget via an atomic state transition.

When a payment request is in flight or its outcome is unknown, do not release the hold merely because the clock passed D and let someone else spend the remaining budget. The old payment might succeed late, pushing total benefits over the limit.

Distinguish states such as `HELD`, `PAYMENT_PENDING`, `REDEEMED`, `EXPIRED`, and a reconciliation-pending state if needed. Late-success rules must specify which timestamp is recognized: initiation time, verified execution time, or system finalization time.

Never trust timestamps in unverified callbacks. If policy rejects a payment that actually collected funds, provide a proper compensation or resolution workflow; never simply drop the event and act as if money was never taken.

### 6.4. A quote is not automatically a hold

A discounted price can be shown at 10:30 without reserving budget or usage. If the customer checks out at 11:05, that quote does not prove they were granted entitlement before 11:00.

APIs should clarify whether a quote is informational only or backed by a reservation. When a quote expires, the server recalculates and asks for confirmation of changes per product UX, instead of silently trusting client-sent amounts.

## 7. Accepting an offer in an atomic operation

### 7.1. Reservation creation flow

The following pseudocode illustrates the policy of accepting entries at check time inside a transaction. Functions represent responsibilities to implement, not a framework API.

~~~text
reservePromotion(actor, orderId, promotionId, command, idempotencyKey):
    validateRequestShape(command)
    fingerprint = canonicalFingerprint(orderId, promotionId, command)

    begin transaction
        order = lockOrder(orderId)
        authorizeOrderAccess(actor, order)

        previous = findIdempotency(
            tenant = order.tenantId,
            actor = actor.id,
            action = "RESERVE_PROMOTION",
            key = idempotencyKey
        )

        if previous exists:
            requireSameFingerprint(previous, fingerprint)
            requireActorCanReadResult(actor, previous)
            commit
            return currentResult(previous)

        promotion = lockPromotionAndUsageResources(promotionId, actor)
        requireSameTenantAndAllowedScope(order, promotion)

        existing = findGrantForSameBusinessIntent(order, promotion)
        if existing exists:
            saveIdempotencyMapping(idempotencyKey, fingerprint, existing)
            commit
            return currentResult(existing)

        revision = loadCurrentApprovedPublishedRevision(promotion)
        requireNotBlockedForNewGrants(promotion)

        t = authoritativeDecisionTime()
        occurrence = selectAllowedOccurrence(revision, t)
        require(occurrence.startsAt <= t AND t < occurrence.endsAt)

        requireAudienceAndProductsEligible(actor, order, revision)
        price = calculateOnServer(order, revision)
        requireBudgetAndUsageAvailable(price, promotion, actor)

        deadline = calculateReservationDeadline(t, occurrence, revision, order)
        require(t < deadline)

        reservation = insertReservation(
            owner = actor,
            orderVersion = order.version,
            promotion = promotion.id,
            revision = revision.id,
            occurrence = occurrence.id,
            acceptedAt = t,
            expiresAt = deadline,
            pricingSnapshot = price,
            status = HELD
        )

        reserveBudgetAndUsage(reservation)
        saveIdempotencyMapping(idempotencyKey, fingerprint, reservation)
        appendAudit("PROMOTION_RESERVED", reservation)
        insertOutbox("RESERVATION_CREATED", reservation.id)

    commit

    return reservation
~~~

Key protections:

- All write paths follow the same principles, including admin tools and automated jobs.
- Schedule checking, version selection, budget reservation, and reservation creation sit in the same consistency boundary.
- Schedule modifications coordinate with reservation creation via locks or atomic version checks, avoiding reading an old schedule and writing under a new one.
- Concurrency limits must count both held and consumed portions.
- Business locks or data constraints prevent granting two entitlements for the same order intent just by swapping idempotency keys.
- If a transaction conflicts and must retry before persisting a reservation, the retry takes a fresh decision timestamp. Never reuse the old timestamp to slip past end time.

Pseudocode uses locks to make boundaries explicit. Optimistic locking or conditional updates may be used if they preserve the same invariants. Checking before the transaction and writing afterward is insufficient.

### 7.2. Preventing time-of-check to time-of-use bugs

A vulnerable flow:

~~~text
10:59:58  Check in cache: campaign is active
10:59:59  Wait for budget lock
11:00:02  Acquire lock and create reservation
~~~

Under the lesson's policy, acceptance time at the hold step is 11:00:02 and must be rejected. The cache result at 10:59:58 was only an initial hint.

Another bug pattern:

~~~text
Read revision 7, sees end time 12:00
Admin publishes revision 8, moving end time to 11:00
Old request creates reservation at 11:30 under revision 7
~~~

If revision 8 is designated effective for new entries, a write based on revision 7 must fail. Check the current version inside the transaction or use update conditions ensuring the version has not changed.

This differs from reservations validly accepted before the change: existing entitlements may be honored per published policy, as covered in version management below.

### 7.3. Redeeming a held entitlement

When checkout redeems a reservation, the server must verify:

~~~text
exact subject, tenant, order, and content version
AND state allows redemption
AND not already redeemed by another operation
AND satisfies deadline and defined payment milestone
AND not covered by an effective entitlement revocation
~~~

Do not blindly re-check the new-entry window and reject every reservation after E. If policy allows completion until D, existing entitlements are evaluated against D and its conditions. Conversely, never treat every reservation as exempt from campaign bounds when policy specifies a hard cutoff.

Contention between redemption and expiration must be arbitrated atomically. Two workers must not simultaneously move one entitlement from HELD to REDEEMED and EXPIRED, causing budget to be both consumed and refunded.

## 8. Schedulers, queues, and caches

### 8.1. Schedulers do not grant entitlement in place of the rule engine

Scheduled jobs can:

- Prepare display content and warm caches.
- Send notifications or emit start/end events.
- Clean up holds genuinely eligible for expiration.
- Update statuses for reporting.

Even if a start job has not run yet, valid requests must still be evaluated against authoritative data. Even if an end job runs late, out-of-window requests must still be rejected.

Never design all benefit eligibility around whether cron flipped `active = true`. Background job status can lag, duplicate, or pause; schedule conditions must hold independently.

### 8.2. Stale jobs after schedule edits

A job should carry sufficiently explicit identity:

~~~text
promotion_id
schedule_revision
occurrence_id
action
scheduled_for
job_key
~~~

Before applying effects, the worker checks version and state. If a revision 7 job asks to open a campaign while revision 8 cancelled that drop, the old job must skip or record no longer applicable.

Job deduplication keys can use `(promotion_id, revision, occurrence_id, action)`. A retry must not send notifications repeatedly or extend reservations. External side effects additionally require deduplication compatible with the receiver.

For recurring schedules, each occurrence should have a stable identifier. Never use only the worker's actual run time as the key, since a retry a minute later looks like a different occurrence.

### 8.3. Queues do not preserve ungranted entitlements

A message saying “customer clicked buy at 10:59” does not equal a reservation. If the worker only evaluates at 11:01, it must apply the defined acceptance point.

If guaranteeing entitlement at intake time is desired, the intake layer must actually create a durable acceptance record, check quotas, and hold resources. Dropping a message into a queue without holding anything merely shifts the race elsewhere.

### 8.4. Caches for reads vs. write decisions

Listings, descriptions, and estimated prices can be cached. For benefit-granting operations, decision data must remain valid per consistency policy.

Applicable options:

- Read authoritative version and state inside the entitlement-creation transaction.
- Use cached data as calculation inputs, but verify current revision or epoch upon write.
- Design an issued entitlement with an explicit deadline and scope, then validate that entitlement at the next step.

Short TTLs do not guarantee “pause takes effect immediately.” If the system promises immediate blocking of new entries, write paths must check a sufficiently strong block signal; never continue trusting a positive cache entry solely because its TTL has not expired.

## 9. Schedule changes and effective scope

### 9.1. Version history instead of overwriting history

Every change should log who acted, reason, before/after configuration, relevant approval, and effective time. Existing reservations continue referencing the version active when they were accepted.

Distinguish:

| Change type | Handling to specify |
| --- | --- |
| Extending window for new entries | Publish new version; do not auto-extend all old reservations |
| Shortening window | Block new entries per effective time; decide separately for held entitlements |
| Editing unpublished draft | Must not alter the serving version |
| Pausing | Define impact on new entries and existing entitlements |
| Emergency cancellation | Define revocation rules, in-flight payments, and compensation handling |
| Changing timezone or recurrence | Recompute future occurrences per policy; preserve accepted occurrence history |

If policy honors issued entitlements, do not treat a changed current revision as automatically invalidating all old reservations. If emergency revocation exists, model that condition explicitly and enforce it at the redemption step.

### 9.2. Authorization and approval for edits

The server must reject paths such as:

- Tenant A staff editing tenant B's schedule by swapping IDs.
- Someone authorized only to edit marketing copy changing the end time or extra payment grace window.
- Someone authorized to edit drafts directly publishing an unapproved version.
- An old request overwriting a newer edit using a stale revision.
- An old automated job reopening a cancelled campaign.

`expected_revision` can detect overwrites. Matching revisions do not replace authorization and approval checks; they only verify the writer is not acting on stale state.

### 9.3. Overlapping windows

If multiple drops or campaigns can apply concurrently, define:

~~~text
Pick the best offer?
Pick by priority?
Only one offer within an exclusion group?
Allow stacking in a defined order?
Count usage limits per occurrence or across the campaign?
~~~

Boundary timestamps must not allow one order to receive the same benefit twice merely because two workers picked two different occurrences. Business locks must reflect the limit's scope, such as per order and benefit group, rather than deduplicating only within each occurrence.

For non-overlapping schedules, conflict checks and publishing must also be protected against two concurrent admin requests. Two transactions both reading “no conflicting schedule” and both inserting a schedule is another instance of the same logic flaw.

## 10. Testing logic attack scenarios

### 10.1. Controlling time in tests

Isolate the time source as an injectable component in tests. Test suites can set time before, at, and after each boundary without waiting for real wall-clock time.

Test time controls must never become a production option allowing clients to set evaluation time. It is a capability controlled by the test environment, not a public header to bypass schedules.

In the table below, millisecond precision is assumed. Real systems must test at the exact precision they store and compare.

### 10.2. Test matrix

| Scenario | Expected observation |
| --- | --- |
| Evaluate at S minus 1 ms | No reservation created or budget held |
| Evaluate at exact S | May receive entry if other conditions hold |
| Evaluate at E minus 1 ms | May receive entry; records exact accepted_at and hold deadline |
| Evaluate at exact E or after E | No new entitlement created |
| Client alters clock, timezone, or requestedAt | Decision unaffected by spoofed data |
| Admin payload has S equal to or after E | Configuration rejected |
| Missing timezone for local time when contract requires it | Does not guess and publish |
| Confused seconds vs. milliseconds, oversized duration | Validated and rejected; no absurd deadline created |
| Host machine's default timezone changes | Fixed drop stored as absolute instants stays unchanged |
| Local day has an offset transition | Day boundaries computed per timezone, not hardcoded +86,400 seconds |
| Non-existent or repeated recurring hour | Behavior matches stored policy; occurrences have distinct IDs |
| Request waits on lock past E | Evaluates with post-lock timestamp; does not hold from pre-check |
| Request entered queue before E, worker runs after E | Does not enjoy old window without valid durable acceptance record |
| Transaction rolls back then retries after E | Does not reuse old timestamp to accept new entry |
| Resend same key after E | Returns old operation and current state; does not extend expires_at |
| Same key with altered order or payload | Conflict, does not transfer entitlement to new object |
| Swap keys to get extra entitlement for same intent | Business lock prevents duplicate grant |
| Expired entitlement resubmitted | Not revived; obtaining new entitlement follows current workflow and schedule |
| Two requests race for the last slot | Only valid slot count and budget are reserved |
| Redemption and expiration race simultaneously | One valid transition; never both redeemed and budget refunded |
| Payment outcome unclear past D | Does not auto-release hold that could still produce effects |
| End cron job runs late | Out-of-window requests still rejected |
| Old job runs after schedule cancelled or edited | Does not reopen campaign or apply stale revision effects |
| Cache still reports valid after effective pause | Write path still obeys authoritative block decision |
| Edit schedule after approval | Does not use old approval for changed content |
| Cross-tenant staff edits or publishes schedule | Rejected, no changes or jobs spawned |
| Two admins publish conflicting schedules | Cannot violate non-overlap rule or overwrite revision |
| Extend campaign after holds exist | Does not auto-extend old holds outside policy |
| Two overlapping occurrences apply same benefit | Exclusion or stacking rule enforced once within right scope |
| Clock skews backward after drop permanently closed | Does not reopen if policy specifies irreversible closure |

### 10.3. Verify side effects, not just HTTP status codes

After each scenario, verify:

~~~text
Was a reservation created?
Which window and revision does accepted_at belong to?
Was expires_at extended unintentionally?
Are held and consumed budgets accurate?
How many entitlements exist for the same business intent?
Did the outbox schedule unauthorized work?
Does the audit explain the decision?
~~~

A request returning an error whose prior transaction held budget is still a bug to catch. Conversely, returning HTTP success on a retry is valid if it reads an already-committed result without creating extra benefits.

For concurrency tests, align threads at the contention point instead of adding random sleeps. Verify afterward that limits, states, and entitlement links remain intact.

## 11. Example progression near end time

Chosen policy:

~~~text
New-entry window: [10:00:00, 11:00:00)
Maximum hold duration H: 5 minutes
Extra completion after E: up to 2 minutes
Other order payment deadline: no earlier than 11:02:00
Entry acceptance point: check and hold inside transaction
Entitlement completion point: valid redemption operation before expires_at
~~~

All times in the example belong to the published timezone and have been converted server-side to absolute instants.

| Time | Event | Decision |
| --- | --- | --- |
| 10:59:50 | A successfully holds entitlement | accepted_at = 10:59:50; expires_at = 11:02:00 |
| 10:59:59 | B sends request to queue, no reservation yet | No evidence B was accepted |
| 11:00:00 | C requests a new entitlement | Rejected at exact end boundary |
| 11:00:02 | Worker evaluates B for the first time | Rejected per chosen acceptance point |
| 11:00:30 | A retries hold request with same key | Returns A's existing entitlement, deadline remains 11:02:00 |
| 11:01:30 | A completes redemption for exact entitlement, order, and payment rules | Can succeed because still before hold deadline and allowed by policy |
| 11:02:10 | A's old request is replayed | Returns existing result, creates no additional entry |
| After 11:02 | Cleanup worker sees A already redeemed | Does not transition A to expired or refund budget |

If hard-cutoff policy were chosen instead, A's deadline would be at most 11:00:00 and completing at 11:01:30 would not be accepted automatically. Differences must originate from authoritative policy configuration, not which endpoint was called.

## 12. Operational data and traceability

Important acceptance or denial decisions should be traceable:

~~~text
promotion_id, revision, occurrence_id
tenant_id, subject, and business object
decision_time, time source used
starts_at, ends_at, expires_at if any
outcome and reason_code
reservation_id, idempotency mapping, correlation_id
~~~

Reason codes can include `NOT_STARTED`, `WINDOW_ENDED`, `PAUSED`, `REVISION_CHANGED`, `RESERVATION_EXPIRED`, or `ALREADY_REDEEMED`. They distinguish schedule rejections from budget exhaustion or audience mismatches.

Useful operational signals:

- Rejection counts near start or end boundaries.
- Scheduler lag and queue message age.
- Transaction retry rate due to revision changes or quota contention.
- Unresolved reservations past deadline, especially with unclear payment status.
- Divergence between displayed prices and checkout evaluation outcomes.
- Clock skew or changes to the authoritative time source.

Use these signals to detect and explain incidents. Never automatically open extra promo windows merely because rejection rates spike. If the business decides to extend, that is a schedule change with authorization, versioning, effective time, and audit.

## 13. Design self-review questions

1. Is a new entry considered accepted at the gateway, at hold time, or at another milestone?
2. Which source provides authoritative time, and can clients influence it?
3. What happens at exact S and E? Do all APIs share the same precision and boundary rules?
4. Do quotes, reservations, and payments have distinct, clearly documented deadlines?
5. Can retries or swapping idempotency keys extend deadlines or mint extra entitlements?
6. Are schedule edits protected from overwrites, privilege escalation, and reusing stale approvals?
7. Can requests waiting on locks or queued use a stale timestamp to cross boundaries?
8. If cron stops or caches are stale, do write paths still reject per schedule?
9. How are existing holds affected when schedules are shortened, paused, or cancelled?
10. Do late payment successes and expiration races have atomic rules, reconciliation, and compensation handling?
