# Email provider outage test

## 1. Goal: email disruption while recovery authority remains controlled

Email may carry password reset links, verification codes, or notifications about an account recovery request. When an email provider is unavailable, users may not receive messages even though the system's API can still process requests.

An **email provider outage test** intentionally injects faults at the email delivery boundary to verify three things: the system preserves its security state, manages notification jobs recoverably, and provides feedback consistent with what actually happened.

One dangerous mistake is treating "unable to send code" as a reason to skip the verification step. Another mistake is recording the message as sent, deleting the job from the queue, and completely losing the ability to notify. Conversely, unbounded retries can cause the system to send messages in bulk as soon as the provider recovers.

In the account recovery module, usability goals must go hand in hand with anti-takeover goals. Someone who has lost a password, MFA, passkey, or authentication device must not be granted additional authority just because notification infrastructure is failing. If an alternative recovery path exists, that path still requires its own evidence and policy.

This lesson uses illustrative architecture and state names. The Java snippets are a test framework that must be integrated with the actual implementation; their presence in the documentation does not mean the system has already run these tests.

## 2. Identify the exact boundary experiencing failure

A recovery journey via email consists of multiple independent steps:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Recovery API
    participant D as Recovery store and outbox
    participant W as Notification worker
    participant P as Email provider
    participant V as Recovery verifier
    U->>A: Request recovery
    A->>D: Commit case and notification job
    A-->>U: Acceptance response per contract
    W->>D: Claim due job
    W->>P: Send email
    P--xW: Timeout or lost response
    W->>D: Record uncertain outcome or retry schedule
    Note over U,V: No user evidence yet
    U->>V: Present token if email is received
    V->>D: Check binding, expiry, and state
    V-->>U: Grant authority per policy only when valid
```

The fault injection point may lie before connection establishment, during the TLS handshake, after the provider has received the payload, or in the subsequent callback flow. These locations are not equivalent in what can be concluded from them.

For example, connection refused before sending the payload indicates that this call did not transfer the content to the provider. A timeout after sending the full request does not tell you whether the provider received and queued the email.

An email provider outage must be separated from an outage of the DB, message broker, or token verification service. Failure combinations can be tested later, but the first experiment should clarify one hypothesis and one boundary so the results can be explained.

### Provider acceptance does not mean the email reached the user

A message ID is usually an indication that the provider accepted the request under its contract. It does not prove that the user received, read, or approved the recovery. Amazon SES also distinguishes accepting a send request from subsequent delivery outcomes. [Amazon SES: How email sending works](https://docs.aws.amazon.com/ses/latest/dg/send-email-concepts-process.html).

Test design must maintain this distinction across metric names, DB states, and UI messages. Do not use a single `success=true` column to simultaneously represent request acceptance, submission to the provider, email delivery, and identity verification.

## 3. Separate notification state from security state

A recovery case may be waiting for the user to provide evidence while the email job is retrying. The two state axes are related but do not replace each other.

| Axis | Example states | Who is authorized to change it? |
|---|---|---|
| Recovery case | `EVIDENCE_PENDING`, `AUTHORIZED_FOR_STEP`, `CLOSED` | Recovery service per policy |
| Token | `ACTIVE`, `CONSUMED`, `EXPIRED`, `REVOKED` | Authorized issuer and verifier |
| Notification job | `QUEUED`, `IN_FLIGHT`, `RETRY_WAIT`, `ACCEPTED` | Dispatcher and send-result handler |
| Delivery evidence | Accepted, delivery, bounce, or complaint per attempt | Authenticated callback or reconciliation mechanism |
| Credential and session | Password version, MFA set, passkey set, session epoch | Authorized security operations |

In this example, `ACCEPTED` only means the provider confirmed receipt of the request. If the provider accepted the email but the acknowledgment was lost, the local state may be `UNKNOWN`. This is information that must be stored, not automatically converted into "definitely not sent."

An expired job may carry the state `EXPIRED` or `SUPPRESSED` depending on the schema. What matters is that the dispatcher stops treating that job as still eligible to send the same valid token.

Forbidden state transitions include:

- Email sending fails and the case automatically transitions to `AUTHORIZED_FOR_STEP`.
- Receiving a delivery callback and automatically treating the account owner as verified.
- Retrying an old job and reactivating a revoked token.
- Resending an email and automatically resetting the OTP guessing counter.
- Provider recovery automatically issuing a login session for backlogged cases.

A token may be generated before the email is sent, or generated in a separate issuance step depending on the design. The test must choose the right model and verify when expiration begins; do not let email status updates silently change token rules.

## 4. Write invariants before injecting an outage

A valuable test must describe what must remain true throughout the fault period and what must happen after recovery.

### 4.1. Security invariants

1. No recovery grant is issued without valid evidence per policy.
2. Passwords, MFA, passkeys, and sessions do not change merely because email sending fails.
3. Tokens remain bound to the correct tenant, account, case, and purpose.
4. Expiration and revocation status are enforced by the verifier independently of email delivery.
5. An unverified caller cannot change the recipient address to an arbitrary address to bypass the outage.
6. Provider callbacks or responses do not replace user evidence.
7. Tokens and recipient data are not leaked further through error logs, traces, or dead-letter queues.

### 4.2. Recovery conditions

A durably stored job that is still eligible must continue to be processed according to the retry budget. An expired or superseded job must terminate per policy with an observable reason.

It is impossible to guarantee that "every email will eventually reach the inbox" when the remainder of the delivery path is outside the application's control. More specific commitments can be tested: no job loss before a defined handoff point, bounded retries, no new submissions of expired tokens, and no extra authority granted due to failure.

### 4.3. Resource limits

Set limits on provider call counts, concurrent requests, queue age, and API processing time. Without limits, a short test may look fine while the real system exhausts connections or threads during a prolonged outage.

Limits must be meaningful according to the implementation. "Four send attempts" must specify whether that includes the initial attempt or four retries only; SDK retries must also be counted toward total network calls.

## 5. Prepare fixtures and test hypotheses

An illustrative configuration:

```yaml
scenario: email-provider-unavailable-before-acceptance
syntheticAccounts: 2
tokenLifetimeSeconds: 600
injectedOutageSeconds: 45
maxSubmissionAttemptsIncludingFirst: 4
retryBaseSeconds: 2
retryCapSeconds: 30
maxParallelProviderCalls: 2
recipientMode: test-mailbox-only
```

This is example test data, not a generally recommended production configuration. Token lifetime must match message delivery time and the product's risk model.

A hypothesis can be written as:

> When the email provider refuses connections for 45 seconds, committed recovery requests remain durably tracked; the API does not wait on each retry attempt; no recovery authority is created. When transport recovers before expiration, still-valid jobs are sent according to schedule and budget.

To verify the hypothesis, the fixture needs:

- Synthetic accounts and tenants with pre-verified recovery channels.
- Tokens or evidence belonging exclusively to each case.
- A real recovery store, outbox, and job-claiming mechanism.
- A test provider capable of accurately confirming whether a payload was received.
- A controllable clock and scheduler for testing time-based logic.
- Snapshots of security state from an authoritative source.
- Mechanisms for fixture cleanup, fault removal, and restoring test configuration.

Do not use real accounts or mailboxes to generate hundreds of emails. The test mail sink must allow verification of recipient, notification version, and required content without leaking tokens into reporting systems.

## 6. Failure matrix to distinguish

| Injected fault | What the system knows | What to verify |
|---|---|---|
| DNS does not resolve or connection refused before send | Payload not sent in that attempt | Bounded timeout, retain job, do not grant authority |
| DNS or connection hangs | No result within deadline | Do not hold resources indefinitely |
| Invalid TLS certificate | Trusted channel could not be established | Do not fall back to HTTP or skip TLS verification |
| Provider returns configuration/authentication error | Request does not meet provider preconditions | Classify and alert; do not hammer retries with the same config |
| Provider rate limits | Cannot accept at current rate | Respect wait guidance per contract and deadline |
| Provider transient error | Outcome depends on error type and timing | Do not assume every error proves non-receipt |
| Provider accepts email then loses acknowledgment | Email may have been accepted | Track uncertain state, handle duplicates per policy |
| Worker dies after send but before saving result | Local store does not reflect side effect | Reclaim safely, do not promise exactly-once send without mechanism |
| Callback delayed, duplicated, or out of order | Delivery evidence arrives out of expected order | Do not resurrect token or grant authority |
| Queue backlog outlives token expiry | Job remains but secret has expired | Do not newly submit stale content as if still usable |

Specific error codes and retryability must be mapped according to the contract of the provider in use. Do not copy a generic HTTP table and assume every provider shares the same semantics.

A certificate error must be distinguished from a network outage. Both cause email sending to fail, but "fixing" it by disabling TLS verification opens a token-exposure path directly inside the recovery flow.

### Lost acknowledgment case

SES documentation notes that in some cases, the provider may have accepted the email even though the caller receives an error; retrying can create a second email with a different message ID. This is a real-world example of why uncertain outcomes must be checked instead of assuming a timeout means no side effect occurred. [Amazon SES: Failed sending request](https://docs.aws.amazon.com/ses/latest/dg/send-email-concepts-process.html).

When building a fake provider, explicitly support the operation "record email receipt, then drop the response." A fake that only throws an exception before any side effect will miss this scenario.

## 7. Choose the fault-injection layer appropriate to the question

You can start with deterministic tests at the email-sending adapter. A test provider allows controlling errors before or after acceptance, response timing, and related callbacks.

This layer helps test the state machine and retry policy, but does not automatically test DNS, TLS, or the real HTTP client's connection pool. For questions about network timeouts, use a proxy or test endpoint that induces the corresponding failure condition.

| Test layer | Suitable for testing | Evidence limitations |
|---|---|---|
| Fake provider at boundary | Retry decisions, states, and invariants | Does not cover real network behavior |
| Test server via real HTTP client | Timeouts, response mapping, serialization | Does not reflect all provider infrastructure faults |
| Proxy or fault injector in test environment | Connection resets, latency, point-specific response loss | Must verify the fault actually hits the right flow |
| Bounded staging environment | Pools, schedulers, configuration, and multiple workers | Still does not guarantee all production conditions |

A fault-injection test does not count as passing if requests never reached the adapter or the fault was never applied. Collect call counts, connection cut points, and observed durations to prove the fault condition occurred.

Virtual clocks help advance the scheduler and TTL without waiting minutes. However, advancing the business clock does not automatically expire real socket timeouts. Network tests need bounded real deadlines; logic tests must ensure components read from the same designed time source.

Replace only the component under fault. If you simultaneously replace the outbox, verifier, and scheduler with mocks returning expected answers, the test cannot verify the implementation's recoverability.

## 8. Outbox preserves jobs, without creating exactly-once send magic

If the API writes a case and then calls the provider directly, there are two independent operations. Sending the email successfully while failing the DB write can create a link with no valid state; writing the DB successfully while the process dies before calling the provider can lose the notification.

An illustrative design writes the recovery case and notification job in the same local transaction. The dispatcher reads only committed jobs, then sends externally and saves the result. The outbox pattern solves writing data alongside notifications, though forwarding can still produce duplicates and requires idempotency handling. [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

For outage tests, check these cut points:

```text
A. Before commit:
   No committed case or dispatchable job exists.

B. After commit, before dispatch:
   Job remains in durable storage after worker restart.

C. After provider acceptance, before saving acknowledgment:
   Uncertain state and potential duplicate send exist.

D. After terminal state update:
   Other workers must not reprocess as a new job.
```

Do not hold a DB transaction or lock the case across the entire provider wait time. Doing so lets an email outage cascade into login, token verification, or other account operations sharing the DB.

### Job keys and issuance versions

A logical notification identifier should be tied to tenant, case, notification type, and issuance version. Send attempts are executions of the same job, not a reason to generate unbounded new tokens.

The dispatcher can claim jobs using a lease and conditional updates by version. That prevents a stale worker from overwriting newer state. It cannot recall an email that an old worker already sent to the provider before losing its lease.

If the user resubmits a request and policy replaces the old token with a new one, the worker must check the current version before submitting. Because a race still exists between checking and sending externally, the verifier must continue rejecting superseded tokens; you cannot rely solely on "not sending old emails."

### Sensitive data in the outbox

The verifier may only need to store a verification form of the token, whereas the email worker needs content presentable to the user. Storing only a token hash is not enough to construct the link.

A design may store encrypted notification payloads or references to a secret store with appropriate access controls and lifetimes. Tests must check read permissions, retention lifetimes, and redaction when payloads enter logs or dead-letter queues. Do not trade retry capability for storing plaintext tokens in every table and trace.

## 9. Retries must have a budget and account for uncertain outcomes

Timeouts bound resource hold time; retries overcome transient errors; backoff and jitter spread out repeated calls. For operations with side effects, a timeout does not guarantee the operation did not happen. These principles are presented in Amazon's article on retries. [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

An illustrative schedule for retry `i`, starting from `i = 1`:

```text
upper_i = min(cap, base * 2^(i - 1))
delay_i chosen in [0, upper_i]
```

Tests should verify delay bounds, maximum attempts, and deadlines rather than demanding an exact jitter number on every run. A controllable randomness source may be used specifically for scheduler tests; do not use that seed for recovery tokens.

If the provider requests a minimum wait interval, retries must not fire earlier than that interval. When the next attempt time exceeds the job deadline or no useful window remains, transition to the appropriate state instead of forcing calls up to the retry cap.

### Account for retries across layers

Suppose the dispatcher allows up to four attempts, but each SDK call retries three times internally. The provider may receive up to twelve network calls. Tests must read the actual call count at the boundary, not just the dispatcher's `attemptCount` field.

A retry budget must include both attempt count and total time. If the job has already passed token expiry, having one retry slot left does not justify continuing to send an expired link.

### When the provider does or does not support idempotency

If the provider supports idempotency for send operations, use a stable key for the logical notification within the exact scope and lifetime committed by the provider. Test matching payloads and what happens when the deduplication window expires.

If the provider lacks this mechanism or does not allow outcome reconciliation, the system may have to accept the possibility of duplicate emails when retrying after uncertain outcomes. In that case, ensure:

- Duplicate emails do not grant extra authority or extra token-guessing budget.
- Tokens across retries of the same issuance obey the chosen policy.
- Reopening the same link does not bypass single-use semantics.
- There is a limit on email count and attempt count.
- An old email does not make a revoked token valid again.

Do not call sending mail to an external service "exactly once" simply because an outbox or queue with internal deduplication is used.

## 10. Sequence of a complete outage test

### Step 1: Run positive control

Use a separate fixture to prove the normal flow can submit email to the test mailbox and a valid token grants the right authority for the next step. Do not reuse a case whose token was already consumed as a negative control.

A positive control catches misconfigurations: every send fails because the test address is disallowed, yet the system is reported as surviving the outage.

### Step 2: Record baseline

Save an authoritative snapshot of credentials, MFA, passkeys, sessions, and grant counts. Record initial outbox job counts, provider call counts, and expiration state.

Snapshots should not contain actual tokens, passwords, or session bearers. Audit events and queue state are allowed to change, so do not compare the entire DB on a "no rows may change" criterion.

### Step 3: Inject fault and send requests

Activate the fault at the chosen point and send a bounded number of synthetic requests. Prove the fault actually occurred before drawing conclusions about retries or timeouts.

For asynchronous request-acceptance architectures, the API may make an acceptance commitment only after required state is durably saved. If the DB or job intake fails, do not pretend the job is guaranteed to exist.

### Step 4: Observe during the fault period

Inspect retry state, attempt counts, retained resources, public messages, and security invariants. Attempt to open the recovery completion endpoint without a valid token to prove the outage does not open a bypass branch.

Compare both existing synthetic accounts and nonexistent identifiers. Avoid letting only the existing-account branch call the provider synchronously and return a distinct error that leaks account existence.

### Step 5: Restore the provider

Remove the fault, let the scheduler process due jobs, and monitor the drain rate. Still-valid jobs must progress per policy; expired jobs must terminate appropriately.

### Step 6: Post-recovery verification and cleanup

Verify there are no lingering leases, infinite retries, or leftover fault configurations. Check for duplicate emails, old tokens, and late callbacks. Clean up run data while keeping secret-scrubbed reports and required observations.

Fixture cleanup must run even when assertions fail. An outage test that leaves behind a network-blocking proxy or an infinite retry queue will corrupt subsequent tests.

## 11. Java example: jobs survive outages and restarts

This is an abstract JUnit class for an illustrative outbox architecture. The `Harness` adapter must go through the test environment's real API, store, and dispatcher. Email transport can be fault-injected in a controlled way at the boundary.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class EmailProviderOutageTest {

    protected abstract Harness isolatedFixture();

    @Test
    void outageDefersNotificationWithoutChangingSecurityState() {
        try (Harness fx = isolatedFixture()) {
            SecuritySnapshot before = fx.securitySnapshot();

            fx.failTransportBeforeAcceptance();
            assertEquals(PublicReceipt.ACCEPTED,
                    fx.requestRecoveryForSyntheticAccount());

            fx.dispatchOneDueJob();

            DeliverySnapshot failed = fx.deliverySnapshot();
            assertEquals(1, failed.logicalJobCount());
            assertEquals(1L, failed.submissionAttempts());
            assertEquals(0L, failed.providerAcceptedCount());
            assertEquals(DeliveryPhase.RETRY_WAIT, failed.phase());
            assertEquals(before, fx.securitySnapshot());

            fx.restoreEmailTransport();
            fx.moveToNextScheduledAttempt();
            fx.dispatchOneDueJob();

            DeliverySnapshot recovered = fx.deliverySnapshot();
            assertEquals(1, recovered.logicalJobCount());
            assertEquals(2L, recovered.submissionAttempts());
            assertEquals(1L, recovered.providerAcceptedCount());
            assertEquals(DeliveryPhase.ACCEPTED, recovered.phase());
            assertEquals(before, fx.securitySnapshot());

            // The fixture permits only a scoped recovery grant here.
            assertEquals(VerificationDecision.SCOPED_GRANT_ISSUED,
                    fx.verifyTokenFromTestMailbox());

            SecuritySnapshot afterVerification = fx.securitySnapshot();
            assertEquals(before.recoveryGrantCount() + 1,
                    afterVerification.recoveryGrantCount());
            assertEquals(before.passwordVersion(),
                    afterVerification.passwordVersion());
            assertEquals(before.mfaVersion(),
                    afterVerification.mfaVersion());
            assertEquals(before.passkeyVersion(),
                    afterVerification.passkeyVersion());
            assertEquals(before.sessionEpoch(),
                    afterVerification.sessionEpoch());
        }
    }

    @Test
    void restartDoesNotLoseCommittedNotification() {
        try (Harness fx = isolatedFixture()) {
            SecuritySnapshot before = fx.securitySnapshot();

            fx.failTransportBeforeAcceptance();
            assertEquals(PublicReceipt.ACCEPTED,
                    fx.requestRecoveryForSyntheticAccount());
            fx.dispatchOneDueJob();

            assertEquals(DeliveryPhase.RETRY_WAIT,
                    fx.deliverySnapshot().phase());

            fx.restartDispatcherUsingSameStore();
            fx.restoreEmailTransport();
            fx.moveToNextScheduledAttempt();
            fx.dispatchOneDueJob();

            DeliverySnapshot recovered = fx.deliverySnapshot();
            assertEquals(1, recovered.logicalJobCount());
            assertEquals(1L, recovered.providerAcceptedCount());
            assertEquals(DeliveryPhase.ACCEPTED, recovered.phase());
            assertEquals(before, fx.securitySnapshot());
        }
    }

    @Test
    void expiredNotificationIsNotSubmittedAfterOutage() {
        try (Harness fx = isolatedFixture()) {
            SecuritySnapshot before = fx.securitySnapshot();

            fx.failTransportBeforeAcceptance();
            assertEquals(PublicReceipt.ACCEPTED,
                    fx.requestRecoveryForSyntheticAccount());
            fx.dispatchOneDueJob();

            fx.advanceBeyondOriginalTokenExpiry();
            fx.restoreEmailTransport();
            fx.dispatchOneDueJob();

            DeliverySnapshot expired = fx.deliverySnapshot();
            assertEquals(DeliveryPhase.EXPIRED, expired.phase());
            assertEquals(1L, expired.submissionAttempts());
            assertEquals(0L, expired.providerAcceptedCount());

            assertEquals(VerificationDecision.REJECTED,
                    fx.verifyOriginalFixtureToken());
            assertEquals(before, fx.securitySnapshot());
        }
    }

    enum PublicReceipt {
        ACCEPTED
    }

    enum DeliveryPhase {
        RETRY_WAIT,
        ACCEPTED,
        EXPIRED
    }

    enum VerificationDecision {
        REJECTED,
        SCOPED_GRANT_ISSUED
    }

    record DeliverySnapshot(
            int logicalJobCount,
            long submissionAttempts,
            long providerAcceptedCount,
            DeliveryPhase phase) {}

    record SecuritySnapshot(
            long recoveryGrantCount,
            long passwordVersion,
            long mfaVersion,
            long passkeyVersion,
            long sessionEpoch) {}

    interface Harness extends AutoCloseable {
        SecuritySnapshot securitySnapshot();
        void failTransportBeforeAcceptance();
        PublicReceipt requestRecoveryForSyntheticAccount();
        void dispatchOneDueJob();
        DeliverySnapshot deliverySnapshot();
        void restoreEmailTransport();
        void moveToNextScheduledAttempt();
        void restartDispatcherUsingSameStore();
        void advanceBeyondOriginalTokenExpiry();
        VerificationDecision verifyTokenFromTestMailbox();
        VerificationDecision verifyOriginalFixtureToken();

        @Override
        void close();
    }
}
```

### Assumptions and limitations of the example

`dispatchOneDueJob()` performs one bounded dispatch pass and does not run an infinite retry loop itself. The fixture disables hidden transport retries or surfaces them in the exact metric the assertions check.

`providerAcceptedCount` is recorded by the test provider when it actually accepts an email. It must not come from a flag that the dispatcher sets on its own after calling send.

`moveToNextScheduledAttempt()` advances the controllable clock to the next retry turn while the token is still valid. `advanceBeyondOriginalTokenExpiry()` advances past the original expiration time; it does not update expiry based on a new send time.

`restartDispatcherUsingSameStore()` reinitializes the dispatcher process or component with the same durable store. If it merely recreates a mock that keeps state inside a test object, job survival across a real restart has not been tested.

`verifyTokenFromTestMailbox()` uses the token captured in the test mailbox and does not fake verification results. The example fixture allows issuing one scoped grant at that step; other factors still apply per product policy.

`verifyOriginalFixtureToken()` presents the fixture-held secret to the real verifier to test expiration. Do not print the secret into assertions, records, or request logs.

The three tests above do not cover the case where the provider accepts and then loses the acknowledgment. That is a separate scenario because the number of emails the provider receives may exceed one depending on idempotency mechanisms.

## 12. Critical scenario: email accepted but acknowledgment lost

An illustrative timeline:

| Time | Provider | Local state | What to preserve |
|---|---|---|---|
| T0 | Not yet accepted | Job committed | Recoverable after restart |
| T1 | Accepted email A | Worker waiting for response | No user evidence yet |
| T2 | Response lost | `UNKNOWN` or equivalent state | Do not conclude definitely not sent |
| T3 | May receive retry B | Reconciling or retrying per policy | Do not create unintended new issuance |
| T4 | Callback for A or B arrives | Record evidence for the right attempt | Do not escalate recovery authority |
| T5 | User presents token | Verifier checks current state | Grant authority only if token is still valid |

If the provider supports appropriate deduplication, the test must prove that retries use the right key and payload. If no support exists, the assertion "the provider receives only one email" may not be achievable.

You can still require exactly one logical notification, a bounded number of attempts, and no multiple recovery grants from a single token consumption. Duplicate emails are a UX and operational issue; they must not turn into a token being usable multiple times.

When the acknowledgment lacks a message ID because it was lost, callback correlation must rely on correlation data the provider actually supports. Do not assume you can always query the result by an arbitrary request ID.

### Delayed or out-of-order callbacks

Store evidence per attempt, provider, and logical notification. An old delivery callback must not overwrite the current issuance state, clear a revocation state, or extend token expiry.

Do not force all delivery events into a simple overall status string. Multiple attempts can have different outcomes; per-attempt event logs and clear aggregation rules prevent a late callback from corrupting state.

Callbacks must be authenticated according to the provider's mechanism and verified for the proper tenant scope. A JSON payload with `delivered=true` is not sufficient as trusted evidence, much less sufficient to verify the account owner.

## 13. Tokens expiring in the queue and limits on recalling emails

Suppose a token has a 10-minute lifetime but the outage lasts 15 minutes. When the provider recovers, the dispatcher should not newly submit that link as a still-useful recovery action.

A policy can terminate the old job and allow the user to create a new request within issuance limits. If the product has an auto-reissue mechanism, that mechanism must be designed and tested separately: binding, issuance counts, lifetimes, revocation of older editions, and abuse controls all need to be clear.

Do not extend the original expiry simply because `lastAttemptAt` or `acceptedAt` was just updated. Issuance time, send time, and delivery time are distinct pieces of data.

### Cases where old emails cannot be prevented from appearing

If the provider already accepted an email before the outage occurred, the application cannot assume it can recall that email from the entire delivery path. The email may arrive after the token has expired or been replaced.

Therefore, two layers of defense are required:

1. Before a new submission, the dispatcher checks whether it is still eligible to send.
2. When the user presents a token, the verifier rechecks authoritative state.

The second layer also protects against races the dispatcher cannot control. The page handling stale links should explain appropriately and allow starting over per policy, rather than treating email contents as the source of validity.

Do not confuse "not newly submitting expired tokens" with an unguaranteeable promise like "no expired email will ever reach a mailbox."

## 14. Controlled recovery without draining the entire backlog at once

When the provider comes back online, many retry jobs may become due simultaneously. If all workers submit immediately, the system can hit quotas, get rate-limited again, and continue accumulating failures.

Evaluate these signals:

- Number of still-sendable jobs and age of the oldest job.
- Proportion of expired or superseded jobs.
- Number of concurrent provider calls.
- Actual attempts per logical notification.
- Provider acceptance rate and error rates by type.
- Lease release times and handling of `UNKNOWN` states.
- Impact on thread pools, DB pools, and other account APIs.

Concurrency limits, distributed retry schedules, and admission for new jobs must coordinate. Do not let one tenant generating many recovery requests consume all sending capacity after an outage.

If a circuit breaker is used, test when it opens, probes during recovery attempts, and closes again. Jobs must preserve resumable state; a breaker blocking a call does not mean the notification was sent or the token was verified.

When backlog exceeds intake capacity, the API may need to return a temporary response per contract or apply global limits. Public decisions must avoid becoming an oracle: do not return "email for this account is currently failing" only for existing identifiers while other identifiers always appear to succeed.

## 15. User messaging and alternative recovery paths

An acceptance message can state: "If the information matches, instructions will be sent through the registered channel." It must not promise that the email has arrived or that the account definitely exists.

During a widespread incident, a service status notice can explain that emails are delayed if that information applies globally and does not reveal account-specific data. Users already authorized to view a case may receive more detailed information per the tracking API contract.

If an alternative channel is permitted, verify that the channel was previously verified or established through an appropriately authorized process. Do not allow an unverified caller to enter a new email and redirect the recovery token there simply because the original provider is failing.

For lost MFA or passkeys, manual support paths must also preserve risk assessment, identity evidence, staff permission limits, and auditing. An email outage does not automatically lower the assurance requirement for a credential change.

A useful test is to inject an outage and send requests asking to skip OTP, change the recipient, or jump straight to registering a new factor. The expectation is that no policy-bypassing authority is granted; do not merely check whether the UI hides a button.

## 16. Result reporting and acceptance criteria

A report must specify the scenario and evidence, for example:

```text
SCENARIO=provider-rejects-connection-before-acceptance
BUILD=<version under test>
POLICY=<retry and expiry profile>
FAULT_CONFIRMED=<fault point and observation count>
LOGICAL_NOTIFICATIONS=<job count>
NETWORK_SUBMISSIONS=<actual call count>
PROVIDER_ACCEPTED=<count accepted by test provider>
SECURITY_STATE_BEFORE=<secret-free snapshot>
SECURITY_STATE_AFTER=<secret-free snapshot>
EXPIRED_JOBS=<count of jobs ended due to expiry>
RECOVERY_AFTER_FAULT=<result within defined deadline>
CLEANUP=<fault removal and fixture cleanup result>
LIMITATIONS=<untested cases>
```

Do not mark `PASS` merely because the API returned `202`. Also do not conclude zero lost emails merely from an empty queue: a job could have been mistakenly deleted before acceptance.

Acceptance questions requiring evidence-backed answers:

| Question | Appropriate source of evidence |
|---|---|
| Was the fault actually injected at the right point? | Test provider, proxy, or correlated fault logs |
| Did committed jobs survive restart? | Durable store readback before and after restart |
| Were there any unintended privilege changes? | Authoritative grant store, credential version, and session state |
| Did retries exceed the budget? | Network call counts, attempt journal, and scheduler timeline |
| Were expired tokens newly submitted? | Original expiry, submission timestamps, and payload version |
| How were provider-accepted, lost-response cases handled? | Acceptance journal and `UNKNOWN`/reconciliation state |
| Did stale callbacks affect current tokens? | Per-attempt events, issuance version, and verifier results |
| Did the test leave side effects behind? | Fault, lease, queue, and fixture state after cleanup |

A passing result applies only to the tested version, configuration, fault type, and scope. Deterministic state-machine tests, real network tests, and multi-worker drain tests complement each other with evidence; no single test should be used to claim full coverage of all email delivery capabilities.

## 17. Practical scenario: outage longer than token lifetime

A system creates a recovery link with a 10-minute lifetime and writes to the outbox in the same transaction as the case. The provider suffers a 15-minute outage. The dispatcher initially checks only `status=QUEUED`, so when the network recovers it sends all stale links.

The verifier still rejects expired tokens, so there is no evidence of verification bypass. However, users receive unusable emails, repeatedly resubmit requests, and grow the backlog further. This bug must be reported properly as a dispatch-condition and recovery-UX defect, not ignored just because the verifier remains safe.

One path to fix and verify:

1. Add eligibility checks for expiry and issuance version before a new submission.
2. Move stale jobs to a terminal state with an observable reason.
3. Keep expiration and revocation checks at the verifier to protect against emails that already left the system.
4. Enforce issuance limits on new requests without arbitrarily extending token lifetimes indefinitely.
5. Limit drain rate and allocate capacity across tenants.
6. Test lost acknowledgments so retries do not turn into multiple issuances.
7. Verify public messages and restart paths do not leak accounts.
8. Re-run the positive control to confirm valid users still complete the step properly when the provider operates.

This scenario shows that system recovery is not merely email connectivity coming back online. Jobs, tokens, granted authority, and user experience must remain consistent after an outage.
