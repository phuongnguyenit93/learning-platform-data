# Account recovery email delivery timing

## 1. What is recovery email delivery timing?

In the **Email Delivery** chapter, the timing of sending a recovery email is not just when the application calls a send function. An email can wait in an internal queue, be accepted by a provider, be further delayed at the destination mail system, and only then appear to the user.

**Recovery email delivery timing** is the design and control of these time intervals so that emails remain useful when they arrive, without extending recovery privileges or creating additional opportunities for account takeover.

This lesson focuses on three relationships:

- Email delivery latency and fixed token expiration.
- Technical retries versus user-initiated resend requests.
- Email delivery state versus security state of the recovery transaction.

A quickly sent email does not prove the recipient owns the account. A delayed email is also no reason to bypass MFA, switch the channel to an unverified address, or automatically extend a token.

After this lesson, learners should be able to build bounded sending and retry schedules, handle late-arriving emails, design appropriate notifications, and measure the delay stages the system actually observes.

## 2. Milestones that must be distinguished

An illustrative flow has the following milestones:

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant A as Recovery Service
    participant Q as Queue and Dispatcher
    participant P as Email Provider
    participant M as Destination Mail System
    U->>A: Initiate recovery
    A->>A: Persist transaction and send job
    A-->>U: Generic acknowledgment response
    A->>Q: Job ready for processing
    Q->>P: Submit still-eligible message
    P-->>Q: Accept message
    P->>M: Transfer email
    Note over M,U: May still have delays, filtering, or mailbox sync
    U->>A: Perform recovery step with token
    A->>A: Check expiration and consume appropriate privilege
~~~

The names below are illustrative conventions for design discussion, not a standard event schema across all providers.

| Milestone | Meaning | Limitations of the information |
|---|---|---|
| requested_at | System receives initiation request | Does not prove the request is eligible |
| committed_at | Transaction and send intent are durably saved | Does not prove the email has been sent |
| token_issued_at | Token is issued with a specific expiration | May occur before or during the first send preparation |
| dispatch_started_at | Dispatcher begins a call to the provider | The call may time out or fail |
| provider_accepted_at | Provider confirms message acceptance | Does not guarantee the message is in the inbox |
| delivery_reported_at | System receives delivery report per provider semantics | May only reflect acceptance by destination mail server; does not prove the user saw it |
| redeemed_at | Server accepts proof usage for the transaction | A security event, distinct from opening an email or preview click |

Do not assume a successful send API call means "the user received the email". Likewise, do not treat the absence of a delivery webhook as definitive proof that the message has not arrived.

Milestones such as opened_at are generally not reliable enough for security control: privacy protection features, scanners, and previewers can fetch resources without an actual user reading action.

## 3. Why is slow email a security issue?

### 3.1. Email arrives after the token has expired

Huong requests a password reset at 09:00. The system issues a token immediately, but the queue is backlogged. The email arrives late, leaving the user with only a few dozen seconds to act.

The user may request a resend multiple times. If every attempt creates a new token or invalidates the previous email without a clear policy, the mailbox fills with indistinguishable links. Poor delay handling can turn into spam or cause denial of service for someone trying to recover their account.

### 3.2. Emails continue sending after account state changes

A pending job may no longer be appropriate if:

- The transaction has already completed or been canceled.
- The token has been revoked.
- The recovery email channel has changed or lost validity.
- A new security restriction has been applied to the account.
- The policy version or verification requirements have changed.

You cannot check conditions only when receiving the request and then allow all queued jobs to send later.

### 3.3. Retries accidentally extend recovery privileges

If every send attempt resets expiration to "15 minutes from now", an email outage can keep a token alive far longer than intended. Anyone holding a copy of the token gains a longer attack window.

**A retry is an attempt to deliver the same valid message again, not authority to auto-extend or issue new proof.**

## 4. Expiration design: do not let mail delivery dictate token validity

### 4.1. Fix the expiration timestamp at issuance

A simple policy is:

~~~text
expires_at = token_issued_at + token_ttl
~~~

The expiration timestamp is stored by the server or bound to the proof by design. When validating a token, use trusted system time and transaction state.

Do not recalculate expiration from:

- When the user opens the email.
- When a click or image-load event occurs.
- The sent date displayed in the email.
- A timestamp submitted by a browser.
- The most recent retry time.
- A late-arriving delivery webhook.

The 15-minute expiration in this lesson's examples is an illustrative value only. Systems must choose expiration based on risk level, actual latency, required actions, and related protections.

### 4.2. Time remaining for the user

Notation:

- I: time the token is issued.
- E: time the token expires.
- R: time the user can actually begin using the link.

Remaining useful time is described by:

~~~text
U = max(0, E - R)
~~~

Applications usually do not know R precisely. Delivery or open events only provide signals, not a certain measurement of when the user is ready.

For example, the following milestones are shown in the same time zone:

| Event | Time |
|---|---|
| Request received | 09:00:00 |
| Token issued | 09:00:01 |
| Token expires after 15 minutes | 09:15:01 |
| Dispatcher processes job | 09:04:00 |
| Provider accepts | 09:04:03 |
| Delivery report received | 09:07:00 |
| User starts using link | 09:14:00 |

In this example, the user only has **1 minute 1 second** left. Provider acceptance at 09:04:03 does not allow the system to change expiration to 09:19:03.

### 4.3. Two options for issuance timing

| Option | Pros | What needs control |
|---|---|---|
| Issue at the same time as saving the recovery transaction | Expiration bound early to the request; simple data relationship | Queue wait time consumes useful lifetime |
| Issue on the first permitted send preparation | Avoids burning the full TTL while the job is still waiting | Must have a maximum request deadline; never let an old request issue new tokens indefinitely |

With the second option, you can enforce:

~~~text
request_deadline = requested_at + max_request_age

token_expires_at = min(
    first_token_issued_at + token_ttl,
    request_deadline
)
~~~

The token is issued only once for the corresponding job per policy. Retries do not change first_token_issued_at.

If the request is too old or has insufficient remaining time per policy, stop the job. Do not issue a new token just to hide slow system processing.

### 4.4. Minimum remaining time threshold before sending

You can set a minimum threshold to decide whether to initiate a send:

~~~text
eligible_to_submit =
    transaction is still eligible
    AND token is unexpired and unrevoked
    AND expires_at - now >= min_remaining_to_submit
~~~

For example, a system chooses a 3-minute threshold for a specific flow. A job with only 20 seconds remaining should not be sent as if the user still had enough time.

This threshold does not guarantee the email will arrive within 3 minutes. It only stops the system from actively initiating a send when remaining time is already known to be too short. Latency after provider acceptance remains outside the application's full control.

## 5. Durable job persistence and pre-send checks

### 5.1. Decouple API response from email delivery

The initiation endpoint should not wait for the entire email delivery process to respond. A common design uses a database transaction with a transactional outbox or equivalent mechanism to persist the send intent.

The public response can be a generic message stating that instructions will be sent if the request is eligible. Do not return "email has arrived" merely because a job was created.

Asynchronous processing also reduces how much response time depends on whether an account exists. However, observable differences via status codes, content, headers, and timing distributions must still be checked; simply adding a queue does not automatically eliminate all account enumeration channels.

### 5.2. Bind the job to the right transaction

A job can reference the following fields:

~~~text
delivery_id
recovery_request_id
tenant_id
channel_reference
channel_version
created_at
next_attempt_at
attempt_count
request_deadline
token_expires_at
delivery_state
~~~

Recipient data and links must be resolved from the transaction and server profile. Do not re-read an arbitrary address from the initial payload to decide where to send.

If the job only stores a channel reference, check the channel version before using it. Automatically fetching "current email" and redirecting an old token to a newly changed address can break the relationship originally evaluated.

### 5.3. Secrets in jobs have their own lifetime

If the service stores tokens as one-way verifiers, the dispatcher cannot recover the raw token from the verifier to resend. You must clearly solve how the message is constructed initially and on retries, such as keeping encrypted secret content in an outbox with restricted access.

Do not store raw tokens in logs or a widely readable queue just for retry convenience. Limit retention time for sensitive payloads; clean up based on send outcome, expiration, and retention policy.

Once the message has been accepted and no longer needs application-layer retries, do not keep secret copies indefinitely just for operational convenience. Metadata needed for investigation can have a separate retention policy from token-bearing payloads.

### 5.4. Re-check close to side-effect execution

Before calling the provider, re-check expiration, transaction state, recipient channel, and relevant security restrictions.

A regular database transaction cannot atomically span both your server and an external email provider. A change could occur right after the final check, or the email may have been accepted earlier.

Therefore, pre-send checks are a risk-reduction layer. The token redemption point must still validate current validity and reject tokens that are expired, revoked, or no longer eligible, even if the email just arrived.

## 6. Budgeted and deadline-bound retries

### 6.1. Classify outcomes by whether acceptance occurred

| Situation | Application-layer handling |
|---|---|
| Provider confirms acceptance | Record ACCEPTED; do not resend merely because a delivery report has not arrived |
| Temporary rejection before acceptance, retryable per contract | Schedule retry if budget and time remain |
| Permanent failure defined per contract | Stop automatic retries for that job |
| Timeout or connection drop, acceptance unknown | Record unknown state; reconcile or use idempotency if supported |
| Provider accepted but reports delivery deferral | Monitor provider progress; do not submit a new message by default |

Response codes and error types must be interpreted per the provider's protocol and contract. Do not lump all errors into "not sent, retry immediately".

A permanent email delivery error does not permit automatically switching to a new unverified email. Nor is it an instruction to delete the account or skip authentication.

### 6.2. Backoff, jitter, and attempt limits

Immediate retries across multiple workers can create a wave of callbacks when a provider is already overloaded. Use backoff with jitter and limit either attempt count or total time budget.

An illustrative formula:

~~~text
base_delay = min(delay_cap, base * 2^retry_index)

candidate_delay = base_delay + random_jitter

next_attempt_at = now + max(
    candidate_delay,
    provider_requested_wait
)
~~~

retry_index starts at 0 for the first retry. provider_requested_wait is the authoritative wait period parsed from the provider response if present. Do not intentionally shorten the requested wait.

After computing the schedule:

~~~text
if next_attempt_at + min_remaining_to_submit > expires_at:
    do not schedule that retry
~~~

Also check request_deadline and the attempt count budget. All values such as base, delay_cap, attempt limits, and remaining thresholds are policy decisions; no single set of numbers fits every product.

### 6.3. Timeout does not mean no email was sent

Suppose the dispatcher calls the provider, the provider accepts, but the response is lost. If the application creates a new token and sends again immediately, the user may receive two different emails even though they only requested once.

A stable delivery_id can serve as an idempotency key when the provider supports it within the needed scope. Every retry of the same logical send uses the same bound data, without changing the token or recipient to reuse the key.

If the provider lacks deduplication or matching reconciliation, do not claim an "exactly-once delivery" guarantee. The design must accept the possibility of duplicate messages during certain failures and ensure duplicates do not grant additional independent recovery privileges.

### 6.4. Dead-letter queues are not archives for replaying old secrets

A job entering a dead-letter queue needs an expiration and clear handling procedures. Recovering a service after several hours does not mean replaying all old recovery emails.

Before any replay, re-check the transaction, expiration, account state, and channel. Expired payloads must be purged or handled per data-protection policy; do not re-issue TTLs through operational actions.

## 7. Delivery scheduling pseudocode

The following pseudocode uses a policy of issuing the token once on the first valid send preparation. The functions represent design responsibilities, not complete implementation code.

~~~text
processDelivery(deliveryId):
    job = claimWithLease(deliveryId)

    if job is absent:
        return

    now = trustedClock.now()

    if now >= job.requestDeadline:
        stopDelivery(job, "REQUEST_TOO_OLD")
        return

    transaction:
        request = loadCurrentRecoveryRequest(job.requestId)
        channel = loadBoundChannel(job.channelReference)

        requireCurrentEligibility(request, channel, job.channelVersion)

        tokenEnvelope = issueOnceOrLoadExistingEnvelope(
            request,
            expiresAtUpperBound = job.requestDeadline
        )

        requireEnoughTimeBeforeSubmission(tokenEnvelope.expiresAt, now)
        reserveAttemptWithinBudgets(job)

    recheckBeforeProviderCall(job, tokenEnvelope)

    result = provider.submit(
        message = decryptForSendingOnly(tokenEnvelope),
        idempotencyKey = job.deliveryId
    )

    if result is confirmedAccepted:
        recordProviderAcceptance(job, result)
        return

    if result is uncertain:
        recordUnknownSubmission(job)
        reconcileWithoutIssuingNewToken(job)
        return

    if result is permanentFailure:
        stopDelivery(job, "PERMANENT_FAILURE")
        return

    retryAt = calculateBackoffAndProviderWait(job, result)

    if retryBudgetAllows(job)
       AND retryAt < job.requestDeadline
       AND retryAt + minimumRemaining <= tokenEnvelope.expiresAt:
        scheduleSameLogicalDelivery(job, retryAt)
    else:
        stopDelivery(job, "RETRY_WINDOW_CLOSED")
~~~

The pre-call check must fetch current time rather than reusing a stale now value after a long transaction. Leases help coordinate workers, but do not by themselves guarantee exactly-once sending if a worker crashes after the provider has accepted.

A new send preparation must also not bypass the minimum remaining time relative to request_deadline. If conditions fail, stop rather than issuing a token with near-zero lifetime.

## 8. User-initiated resend differs from technical retry

**Technical retry** handles failures of a single logical send. **Resend** is a new request from a user wanting fresh instructions or to receive instructions again. Both behaviors need separate policies.

| Attribute | Technical retry | User-requested resend |
|---|---|---|
| Trigger source | Dispatcher or reconciliation mechanism | Recovery endpoint and UI |
| Logical send ID | Keeps the send's delivery_id | May have a new logical send per policy |
| Token | Does not auto-generate new one | Issued or reused only per designed policy |
| Expiration | Does not extend | Does not silently alter old token expiration |
| Abuse control | Retry budget and provider load | Cooldown, source, destination, and account rate limits |
| Public response | Not necessarily any direct response | Does not disclose account existence or sensitive internal state |

### 8.1. Cooldowns to curb email flooding

A resend wait time, such as 60 seconds in an illustrative design, can be displayed. The server must enforce the limit; merely disabling a button in the browser does not stop direct API calls.

If the UI has not verified the requester, cooldown information should not inadvertently reveal how many emails a real account has received. Public responses and display rules must be designed consistently, while internal per-account limits can remain hidden.

Also apply limits by source, receiving channel, tenant, and system-wide. Do not let repeated resends consume all queue capacity.

### 8.2. Do not let resends become a way to lock out victims

If any anonymous request invalidates all pending links, an attacker can repeatedly send requests to render a legitimate user's emails unusable.

Policy can cap concurrent pending transactions, apply cooldowns, or only supersede transactions when specific conditions are met. Balance the ability to revoke tokens against avoiding giving unverified callers a disruption tool.

Do not automatically lock sign-in, revoke all sessions, or remove MFA just because there are many email requests. Those security changes must be tied to appropriate events and authorizations.

### 8.3. Out-of-order emails

The second email may arrive before the first. If policy supersedes tokens, the old email should lead to instructions for starting over or continuing safely; do not automatically restore its validity just because the user clicked it.

Email copy should communicate request time or expiration in a way users understand, avoiding promises like "the link is valid for 15 minutes from when you read this email". Read time cannot be used as a trusted anchor.

## 9. Clocks, late events, and two types of state

### 9.1. Use controlled server time

Store security timestamps in a uniform time representation, typically UTC. Synchronize clocks across components and monitor skew.

Measuring processing durations within a single process can use an appropriate monotonic clock. Expirations need to be comparable across machines, so time rules must be consistent.

If policy defines a token as invalid when now >= expires_at, apply that same boundary at both send time and redemption time according to each step's role. Do not use the display time zone shown in the email for security comparisons.

### 9.2. Delivery events do not alter recovery privileges

Keep delivery state and token state separate:

~~~text
Delivery:
    PENDING, SENDING, SUBMISSION_UNKNOWN, ACCEPTED,
    RETRY_SCHEDULED, STOPPED

Token:
    NOT_ISSUED, ISSUED, USED, REVOKED, EXPIRED
~~~

These are illustrative state sets. A system may store separate delivery events like delivered, deferred, or bounced depending on provider contracts.

The core principle is that an ACCEPTED email does not make a token USED; a delivered event does not turn an expired token back to ISSUED; a bounce does not prove the account owner abandoned the request.

### 9.3. Webhooks can arrive duplicated and out of order

Authenticate webhook sources per the provider's mechanism, deduplicate by event identifier, and record both receipt time and reported event time.

Do not blindly apply a "later-arriving webhook is always the latest state" rule. Arrival order is not necessarily occurrence order, and some events reflect different stages or scopes.

Webhooks support observability and delivery orchestration per policy. They must not extend tokens, change target accounts, or restore revoked privileges.

## 10. Observing latency and controlling backlogs

A useful metric set needs to separate what the system measures directly from what is only externally reported.

| Metric | Interpretation |
|---|---|
| Age of oldest eligible pending job | Detect backlogs that could render messages useless |
| Time from committed_at to first send attempt | Measure queue and internal scheduling delay |
| Time to provider_accepted_at | Measure ability to successfully submit messages to provider |
| SUBMISSION_UNKNOWN rate | Detect connection errors and reconciliation needs |
| Rate of stops due to expiration or insufficient time | Measure impact of latency on usability |
| Distribution of delivery reports | Signal on the stage after provider acceptance |
| Remaining time when token is redeemed | Observe how much time users actually had on valid redemptions |
| Number of resends per observable flow | Detect slow experience or abuse |

Tracking p50, p95, and p99 helps show the tail of the distribution. Measure end-to-end latency separately; adding up per-stage p95s does not automatically produce an accurate overall p95.

An illustrative operational objective might be "99% of eligible persisted jobs are accepted by the provider within 30 seconds". This is a submission objective, not a promise that users see the email within 30 seconds.

The denominator and start time must be defined up front. Do not exclude unreconciled timeouts or send errors from statistics just to make rates look better.

When the queue grows:

- Rate-limit initiation and resend traffic before the system overloads.
- Partition resources so one tenant or sending source cannot starve all workers.
- Only process jobs that still hold value; do not prioritize sending expired secrets.
- Pace throughput to provider capacity, even when adding workers.
- Investigate causes of delay rather than automatically increasing TTL for all tokens.

Do not put email addresses, tokens, full recovery URLs, or accountIds into metric labels. Use internal correlation IDs with appropriate access controls and retention for investigation.

## 11. Experience when mail is delayed or missing

The UI can inform the user:

> If the request is eligible, instructions will be sent via your registered method. Emails may be delayed. You can check your spam folder and request a resend after the displayed wait time.

Do not claim the email has arrived in the mailbox when the system has only written to the outbox. Do not display bounce details or account state to someone not authorized to know them.

Emails should express expiration clearly, optionally including the expiration timestamp and display time zone. If a link is already expired when the user opens it, the landing page offers a path to start a new request while still enforcing anti-abuse limits.

If email cannot be used because the user lost access to their mailbox, they need a pre-designed alternative recovery method. Latency does not permit support staff to skip verification steps, send tokens to an arbitrary address, or ask users to forward secrets through support channels.

Email scanners may open links before the user does. The landing page must not consume tokens or complete actions via GET alone; nor should that open event be used to conclude the user received the email on time.

## 12. Scenarios to verify during implementation

| Scenario | Expected outcome |
|---|---|
| Queue wait exceeds token TTL | Do not send expired job and do not auto-extend |
| Choosing first-send issuance when request is already too old | Stop per request_deadline |
| Token has less than pre-send threshold remaining | Do not start that send attempt |
| Provider accepted but response timed out | Reconcile or use idempotency; do not auto-create new token |
| Provider accepted but no delivered webhook yet | Do not automatically resubmit merely due to missing webhook |
| Two workers pick up the same job | Proper coordination and deduplication; do not promise exactly-once via lease alone |
| Next retry exceeds time window | Stop rather than scheduling uselessly |
| Email changes while job is waiting | Do not silently divert old token to the new address |
| Transaction completes before worker sends | Stop unsent job; already-used token is still rejected if old mail arrives |
| Email accepted by provider then token is revoked | Do not rely on recalling email; redemption endpoint rejects token |
| User clicks resend repeatedly | Server-side rate limiting, no mail flooding or victim login lockout |
| Old email arrives after new email | Handle per validity policy, not by email arrival order |
| Webhooks arrive duplicated or out of order | Do not misupdate privileges or extend token |
| Scanner fetches email and opens URL | Do not treat as trusted read behavior, do not consume token via GET |
| Service recovers after prolonged outage | Do not replay all expired recovery payloads |

## 13. Applying to Huong's case

For Huong's request, the system durably persists the transaction alongside the send job and returns a generic response. Issuance timing and expiration are determined by a clear policy with a hard request cap.

Before each submission, the dispatcher checks current eligibility and remaining time. Temporary errors lead only to budgeted retries for the same logical send. Timeouts are treated as unknown state, while accepted messages are not automatically resubmitted simply because a delivery report has not arrived.

If the email arrives too late, the landing page rejects the expired token and supports starting over safely. The workflow preserves all proof requirements, purpose bindings, and session controls of recovery operations; delivery latency never creates authority to bypass those checks.