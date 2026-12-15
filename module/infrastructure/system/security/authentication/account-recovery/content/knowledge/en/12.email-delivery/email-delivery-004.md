# Recovery email retry policy

## 1. Retrying a recovery email is a security decision

Recovery emails may fail to send immediately due to dropped connections, provider overload, or temporary rate limiting. Retrying helps users continue recovery when they have lost a password, MFA, passkey, or authenticator device. However, uncontrolled retries can generate mail floods, deliver expired links, or expose secrets across multiple transmission paths.

**Recovery email retry policy** defines when the system may retry sending a recovery message, which message to reuse, how long to wait, how many attempts are allowed, and under what conditions to stop. The policy must protect both deliverability and the validity of the recovery transaction.

An email delivery failure does not lower identity verification requirements. The system must not automatically bypass MFA, accept a new recipient address, or issue a login session just because the user has not received an email. Successful email delivery is only a transport outcome; recovery privileges still require a valid token and the proof steps required by policy.

After this lesson, learners will be able to design bounded retries, handle unknown submission outcomes, coordinate queues with providers, and prevent retries from becoming a source of spam or indefinitely extended recovery privileges.

## 2. Distinguishing technical retry, resend, and issuing a new token

Three actions are often grouped under the label "resend", yet they carry different meanings:

| Action | Who triggers it? | Message and token | Policy to apply |
| --- | --- | --- | --- |
| Technical retry | Dispatcher after an eligible failure | Same delivery intent and same still-valid token | Backoff, attempt limit, deadline, and duplicate prevention |
| User-requested resend | User acting through the UI | May reuse a pending intent or create a new intent per design | Cooldown, transaction authorization, per-account and per-source rate limits |
| Issuing replacement token | Recovery service decides | New token with rules invalidating the old token | Issuance authorization, transaction lifecycle, and anti-abuse |

Technical retries must not automatically generate a new token on every email API call. Doing so turns a network glitch into multiple recovery privileges, differing expirations, and multiple emails arriving out of order. Tokens are issued by the recovery service; the dispatcher executes only the issued delivery intent.

A user clicking resend must also not reset the error counter to zero, extend the transaction indefinitely, or bypass consumed quotas. If an intent is already waiting for a valid retry, the system can coalesce requests instead of queuing dozens of identical jobs.

Two retry layers in transport must be separated:

- The application attempts to hand off the message to the provider or mail server.
- Once the provider has accepted the message, it continues attempting delivery to the destination server per its own policy.

Once the latter layer has taken responsibility for delivery, the application should not send a new copy just because a delivered event is missing. Two uncoordinated layers retrying independently will multiply traffic and duplicates.

## 3. Properly understanding the certainty level of delivery outcomes

A delivery cycle can reach different levels of observability:

```text
Delivery intent is recorded
    -> dispatcher begins calling provider
    -> provider confirms acceptance
    -> subsequent delivery or failure event occurs
    -> recipient may read the message
    -> user executes valid recovery proof
```

No step at the start of the chain proves the final step occurred. A delivered callback usually describes delivery per the provider's contract; it does not guarantee the message landed in the primary inbox, was read by the user, or that the legitimate account owner clicked the link. Email open or link click events can be triggered by scanners, so they must not be used as authentication proof.

An illustrative error classification table:

| Observed outcome | Meaning to verify | Handling approach |
| --- | --- | --- |
| Confirmed unaccepted due to temporary error | May retry the same message | Bounded retry with backoff and quotas |
| Timeout or connection loss after data may have been sent | Unknown whether the provider received it | Reconcile or call again using supported idempotency |
| Provider confirms acceptance | Responsibility handed off to the next transport layer | Do not automatically resend just because delivered is missing |
| Recipient or policy error classified as permanent | Retrying under the same conditions has no reasonable prospect | Stop automatic retries, apply suppression or appropriate operational handling |
| Invalid API credentials or sender configuration error | Integration problem | Halt send loop, alert, and fix configuration |
| Transaction canceled, completed, or token used | Message is no longer permitted to proceed | Do not retry, do not auto-issue replacement privileges |

Error code mapping must follow the sending channel's contract. An API's HTTP code, an SMTP reply code, and a bounce event are three distinct sources of information; do not lump everything into a rule like "retry everything except success". Even a temporary error does not mean retrying indefinitely.

A server error response or timeout can arrive after the remote system already accepted the message. The classifier needs to store an **unknown** outcome rather than forcing every case into sent or definitely not sent.

## 4. A stable delivery intent across multiple attempts

A data model might include:

```text
recoveryDelivery:
    deliveryId
    recoveryRequestId
    principalId
    recipientChannelId
    recipientBindingVersion
    tokenReference
    tokenGeneration
    templateVersion
    createdAt
    submissionDeadline
    state
    attemptCount
    nextAttemptAt
    providerName
    providerMessageId
    idempotencyKey
    leaseVersion
```

`deliveryId` represents a delivery intent, not a single network call. `attemptCount` counts started execution attempts according to clear rules, including attempts with an unknown outcome. Each attempt can be recorded in a child record with timestamp, error type, and correlation ID, without containing tokens or secret content.

The recipient must come from the eligible channel bound to the transaction. Retries must not silently re-query the current email and send the same token to a different address. If the channel binding changes or the channel is revoked, the dispatcher stops and lets the recovery service re-evaluate. A new address requires its own authorization workflow, and must not be accepted just because delivery to the old address failed.

The payload must remain stable across attempts of the same intent: recipient, purpose, link, template version, and idempotency key must follow the same contract. Changing content while reusing a key that the provider treats as the same request can cause errors or unexpected results.

### Storing tokens for sending vs. verifying are two different needs

If the verification service stores only a token hash, the dispatcher cannot reconstruct the raw token from that hash. You must design ahead how the same message is provided for retries, such as storing an encrypted payload in a short-lived store and granting decryption rights only to the required dispatcher.

Email bodies, outbox payloads, queues, error stores, and provider-side data may all contain bearer tokens. They require proper access controls, encryption, and purpose-scoped retention periods. Do not dump full payloads into logs for retry convenience, and do not auto-issue a new token whenever the old payload can no longer be accessed.

### Recording intent together with the business transaction

You can write the recovery request, token, and outbox record inside a single storage transaction before letting the dispatcher process it. This avoids issuing a token while completely losing the send job, or sending an email for an uncommitted request.

An outbox ensures durable job handoff; it does not guarantee an email is sent exactly once. If a process dies after the provider accepted but before recording the result, the job may still be picked up again. Idempotency and reconciliation mechanisms are needed at the system boundary, not merely a processed flag in the internal database.

## 5. Backoff, jitter, quotas, and deadlines

Retries need both an attempt-count limit and a time limit. An illustrative policy might use:

```text
maxAttempts = 4                 # including the first send attempt
baseDelay = 5 seconds
maxDelay = 60 seconds
minimumSpacing = 2 seconds
maxSubmissionAge = 2 minutes
minimumUsefulWindow = 2 minutes
```

These values are for explanation only, not mandatory standards for every product. Choose them based on token lifetime, channel latency, traffic volume, and acceptable risk.

After the n-th failure in a retry-eligible group:

```text
ceiling(n) = min(maxDelay, baseDelay * 2^(n - 1))
localDelay = max(minimumSpacing, random(0, ceiling(n)))

nextAttemptAt = max(
    now + localDelay,
    providerResumeAtIfSpecified,
    sharedRateLimitAvailableAt
)
```

Backoff increases wait times when errors persist. Jitter spreads attempts out so many jobs do not slam back in at once after an outage. Provider-requested wait times, when meaningful per contract, are constraints to respect; do not retry earlier just because local backoff is shorter.

Only evaluate the schedule above when the state still allows retries and attempt budgets remain. Calculations must cap exponents and validate configuration to avoid integer overflow or negative wait times.

An illustrative submission deadline:

```text
submissionDeadline = min(
    delivery.createdAt + maxSubmissionAge,
    token.expiresAt - minimumUsefulWindow,
    recoveryRequest.expiresAt
)
```

Do not schedule if the next attempt time plus the call timeout budget already exceeds the deadline. When the job actually runs, re-check time, request state, token, version, and budgets; the job may have sat in the queue longer than expected.

The buffer before token expiration only improves the odds the user has time to act; it does not guarantee external delivery latency. Providers may still deliver an email after expiration. The recovery endpoint must reject expired, used, or revoked tokens; retries must not extend token validity to make late emails usable.

## 6. Uncertain timeout outcomes and limits of idempotency

Suppose the application sends an email, the provider accepts it, but the response is lost. If the application treats the timeout as definitely unsent and creates a new message, the user may receive two emails. If the second attempt also issues a new token, they may receive two links with different lifetimes.

When a provider supports idempotency for send operations, use a stable key for the same delivery intent within the appropriate provider account scope. Retrying with the same payload and same key within the guaranteed window can help the provider recognize it as a duplicate request.

Clearly verify the conditions of this capability in your integration:

- Whether the key is supported for the exact send API being used.
- How long the provider remembers the key and the key's scope limits.
- How concurrent requests or identical keys with different payloads are handled.
- Whether results can be queried by key or message ID if available.
- Which library layers, proxies, or failover mechanisms could trigger extra calls.

An application-invented header does not create idempotency if the provider does not process it. Similarly, an email `Message-ID` can assist correlation, but is not a guarantee that the mail system will deduplicate copies.

Unknown states can be handled in an order suited to integration capabilities:

```text
UNKNOWN_ACCEPTANCE
    -> reconcile via correlation identifier, if a trusted mechanism exists
    -> or retry the same intent using guaranteed idempotency
    -> if still unknown: keep uncertain state and stop per budget
```

Do not change the key simply because a timeout occurred. Once the idempotency guarantee window ends, a new submission may become a duplicate; policy must explicitly decide whether to accept that risk or handle it operationally. Do not claim exactly-once email delivery in all cases when the provider boundary offers no corresponding guarantee.

Switching to a backup provider does not automatically resolve uncertain outcomes either. Two independent providers usually do not share deduplication stores; the same internal `deliveryId` does not tell one provider about a send at the other. Failover must distinguish cases that were definitely not accepted from cases that may have been accepted, while maintaining total budgets and controlling duplicate risk.

## 7. Queue workers and delivery states

Internal states can be categorized as follows:

| Illustrative state | Meaning |
| --- | --- |
| `PENDING` | Intent recorded, sending not started |
| `SENDING` | A worker is executing a call |
| `RETRY_WAIT` | Retry-eligible error occurred and next attempt is scheduled |
| `UNKNOWN_ACCEPTANCE` | Undetermined whether the provider accepted |
| `ACCEPTED` | Acceptance confirmed; track delivery outcomes with separate data |
| `STOPPED` | Stopped due to exhausted budget, deadline, revocation, or non-retryable error |

Post-acceptance delivery outcomes such as delivered, bounce, or complaint should have separate data tied to the corresponding message and event. Do not treat every arriving event as a simple monotonic state transition: a bounce can arrive after accepted, and a delayed accepted event must not overwrite a known delivery outcome.

Illustrative processing flow:

```text
processDelivery(deliveryId):
    atomically claim a due delivery and reserve one attempt
    if claim failed:
        return

    load current recovery request, token and channel binding
    if no longer eligible or deadline cannot be met:
        record stop reason under current claim
        return

    submit the stable payload with bounded network timeout
    record the observed result for this attempt

    if acceptance is confirmed:
        mark accepted; do not schedule another application send
    else if acceptance is unknown:
        schedule bounded reconciliation or supported idempotent retry
    else if failure is retryable and budgets still permit:
        persist nextAttemptAt and RETRY_WAIT
    else:
        persist STOPPED with an internal reason
```

Claiming a job and reserving an attempt must be atomic so two workers cannot both exceed limits. Ownership or lease versions must be checked when writing results so a stale worker cannot overwrite newer state. Never hold a database transaction open across a long network call just to wait on email.

A lease can expire while an external call is still running. Lease versions protect internal writes, but do not stop an old worker from continuing its call to the provider. Therefore, idempotency at the send boundary or an appropriate duplicate-handling policy is still needed; do not view queue locks as an absolute guarantee on delivered message count.

Specify which layer owns retries. If the HTTP library retries three times on its own, the queue worker retries four times, and a proxy also retries, actual traffic can far exceed visible counters. Disable unnecessary retries or integrate them into a single budget, timeout, and correlation ID. Re-receiving the same job must not initialize a brand-new budget.

Once accepted is recorded, queue redelivery of the job must become a no-op that creates no additional sends. Once stopped because a token is no longer valid, old jobs must not resurrect the message just because an operator restarts a worker.

### Security changes while calling the provider

A request may be canceled or a token redeemed right after the dispatcher's last check. No pre-send check can recall an email that has already left the system. Stop jobs you still control while ensuring the recovery endpoint validates server-side validity at the time the token is redeemed.

A sent email that no longer grants privileges is an outcome the UI must handle clearly. Never extend tokens or mint new privileges just to make every sent email usable.

## 8. Callbacks, suppression, and dead-letter queues

Provider events must be authenticated per the integration's mechanism and matched to the exact sending account, message, and internal recipient. Prevent duplicate processing with proper event identifiers and handle out-of-order arrivals. Never trust a `delivered = true` field sent by an arbitrary source to a public endpoint.

Callbacks must not automatically mark a recovery transaction as verified, change passwords, disable MFA, or revoke sessions. They supply operational delivery data; proof of token redemption is a separate flow.

For bounces or complaints, the system needs to classify them per the sending channel contract and suppression policy. If an address is blocked for a valid reason, retrying continuously or switching providers to evade suppression will worsen the problem. Do not automatically delete an email from an account or alter the destination based solely on an unverified callback.

Configuration or sender identity errors should be treated as integration incidents. Pausing sends, fixing configuration, and re-evaluating still-eligible intents is better than letting individual accounts retry endlessly. After fixing, only jobs still matching state, time, and budget constraints are reconsidered.

Dead-letter queues help investigate stopped jobs. They are not storage for keeping active tokens indefinitely or a place to replay all emails with one button. When reprocessing:

1. Identify the cause and results of prior attempts, especially cases where acceptance was unknown.
2. Re-check transaction, token, channel, deadline, suppression, and quotas.
3. Distinguish continuing the same still-valid intent from needing a new recovery request with separate authorization.
4. Log operational history; never reset counters or extend tokens just to make a job succeed.

Secret payloads in dead-letter queues need retention limits and protections matching the main queue. Once no longer needed for sending, remove secrets per retention policy while keeping minimal operational data for reconciliation.

## 9. Anti-spam, anti-enumeration, and user responses

Retries of an individual job must still fit within global quotas. Coordinate across appropriate dimensions such as transaction, resolved account, recipient channel, access source, tenant, and provider account. An account with multiple aliases must not automatically get multiple send budgets just because inputs vary.

Internal rate limits help group attempts under the same subject. Public responses should not leak whether an email exists, is suppressed, just recovered successfully, or has a specific MFA type. You can give a conditional response: "If the information matches an eligible account, instructions will be sent via the registered channel." Message copy, status codes, and response timing should be reviewed together.

In contexts where a user is already authorized to manage the right transaction, the UI can show progress and a reasonable wait time before requesting a resend. The resend button must not spawn multiple jobs when users click rapidly, reload the page, or retry after network loss. The server must enforce cooldowns and request coalescing, not just disable the button with JavaScript.

Do not promise the email has been delivered when only outbox or accepted is recorded. Nor treat missing delivered events as a reason to keep resending automatically. Guidance should help users wait an appropriate period, check mailboxes, and use support flows or other registered methods if policy allows.

Never suggest forwarding tokens to a new email just because mail has not arrived. Changing a recovery channel requires separate proof and authorization; retries must not become a backdoor for changing account email addresses.

## 10. Example: provider accepted but response was lost

Lan creates request `r-724` at 09:00. The token expires at 09:10. Delivery intent `d-902` has a maximum of four calls, a maximum submission age of two minutes, and a two-minute usage buffer under the illustrative configuration above. The submission deadline is calculated as 09:02, because the submission age limit is earlier than the other milestones.

1. The dispatcher reserves an attempt for `d-902`, retrieves the stable payload, and calls the provider with idempotency key `k-902`.
2. The provider accepts the email, but the connection drops before the application receives the response. The system records an unknown outcome, issues no other token, and does not assume it was definitely unsent.
3. The integration supports calling again with the same key within the guaranteed window. After an appropriate wait, the dispatcher reuses the same payload and `k-902`, within the defined budget.
4. The provider returns the result for the same message `m-381`. The application records accepted and stops application-layer sends for this intent.
5. A later delivered callback is authenticated and matched to `m-381`. It updates transport data without verifying Lan's account.
6. Lan uses the link. The server verifies the token is unexpired, unused, matches the transaction, and satisfies policy before granting permitted recovery privileges.

If instead the system still had no acceptance confirmation and only restored connectivity at 09:03, the intent would have passed the submission deadline. The dispatcher stops rather than sending an old message by extending the token. If Lan needs a new request, a controlled initiation or resend flow decides that.

If the provider had accepted earlier but delivered the email after 09:10, the token in the message is still expired. No retry policy absolutely guarantees delivery arrival time; validity verification at the recovery endpoint is the final line of defense.

## 11. Operational observability and scenarios to verify

Useful metrics include delivery intent count, attempts per intent, temporary error rate, unknown outcome rate, queue wait time, accepted confirmations, delivery error events, and jobs stopped by reason. Distinguish application send calls from messages accepted by the provider; those two numbers are not always equal.

Logs should include transaction ID, delivery, attempt, provider, correlation ID, and sanitized error type. Do not log token-bearing URLs, full email bodies, or sensitive verification info. Alerts should prioritize meaningful issues such as rising unknown timeouts, backlogs exceeding deadlines, provider authentication failures, or rising suppressions, rather than alerting on every individual email.

| Scenario to verify | Expected behavior |
| --- | --- |
| Temporary error confirmed unaccepted | Same intent is retried with backoff, jitter, and active budget |
| Timeout after provider may have accepted | Keep unknown state; reconcile or use guaranteed idempotency |
| Already accepted but no delivered event yet | Do not auto-create extra application sends just for missing callback |
| Two workers pick up the same job | Atomic attempt reservation; no budget overrun from duplicate processing |
| Worker dies or lease expires after send call | Outcome is reconciled; do not assume unsent |
| Hidden retries in libraries and queues | Actual call counts are accounted for in total policy |
| Job runs past deadline or token expired | Stop; do not extend token or auto-issue replacement token |
| Request canceled, completed, or channel changed | Do not continue sending old privilege to new state or address |
| Config error or active suppression | Stop for the right reason; do not switch providers just to evade controls |
| User clicks resend repeatedly | Cooldowns, coalescing, and quotas enforced server-side |
| Spoofed, duplicate, or out-of-order callbacks | Do not corrupt state or grant recovery privileges |
| Reprocessing jobs from dead-letter queue | Re-check permissions, expiration, and prior send outcomes; do not reset budgets arbitrarily |
| Email arrives after token expired or used | Recovery endpoint rejects token per current state |
| Lack of cross-provider idempotency | Do not claim exactly-once delivery; failover obeys duplicate risk policy |

A safe retry policy helps still-valid messages be retried within controlled bounds. It preserves account, channel, token, and budget constraints while honestly reflecting uncertain outcomes at external systems.