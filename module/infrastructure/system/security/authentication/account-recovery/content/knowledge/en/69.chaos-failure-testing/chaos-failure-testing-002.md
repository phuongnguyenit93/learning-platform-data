# SMS provider outage test

## 1. Objective of the test

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, SMS can serve as a channel for delivering codes or notifications when a user loses a password, MFA, passkey, or authentication device. When the SMS provider goes down, the system needs to limit the impact on availability while preserving the conditions required to prove recovery authority.

An SMS provider outage test does more than verify that a service catches an exception. The test must prove that requests do not hang indefinitely, retries do not cause a messaging storm, state does not declare false success, and delivery failures do not turn into permission to change credentials.

Dangerous example: the provider accepted the message, but the application timed out; a worker retries and generates a new OTP; the old SMS arrives late, and a delivered callback causes the system to mark the account as verified. In this chain, handling of uncertain outcomes, the challenge lifecycle, and the boundary between delivery and verification can all be wrong.

The states, APIs, and parameters in this article are illustrative models for a test harness. They do not assert that the project uses a specific provider or implementation. When applying them, map them to the actual contracts of recovery, data stores, queues, and the SMS adapter.

## 2. Separate recovery state from messaging state

A recovery request and an SMS send have different lifecycles. Their states should not be collapsed into a single `success` flag.

| Object | Example states | What the state represents |
| --- | --- | --- |
| Recovery request | PENDING_PROOF, PROOF_VERIFIED, COMPLETED, CANCELLED, EXPIRED | Progress of granting recovery authority |
| Challenge | ACTIVE, EXHAUSTED, CONSUMED, REVOKED, EXPIRED | Validity of the required evidence |
| Delivery intent | READY, WAITING_RETRY, STOPPED, EXPIRED | Sending intent inside the system |
| Submit attempt | STARTED, ACCEPTED, REJECTED, UNKNOWN | Observed outcome of one provider call |
| Delivery observation | QUEUED, SENT, DELIVERED, FAILED, UNKNOWN | Transport signals received from the provider |

These are illustrative state dimensions, not mandatory enums. In particular, `UNKNOWN` must not automatically be converted into "never sent," because the provider may have accepted or forwarded the message before the response was lost.

In the Twilio Messaging example, `queued` indicates the send request was accepted into the queue; `sent` indicates the upstream carrier accepted it; `delivered` reflects the delivery confirmation the provider received. All of these states should not be interpreted as the same outcome. [Twilio Message resource — Message Status values](https://www.twilio.com/docs/messaging/api/message-resource).

Even confirmed delivery is not proof that the party making the HTTP request has proven account ownership. In a model where the application manages OTPs itself, only verifying a valid code—with the right binding, within expiry, and within the attempt budget—may transition to the corresponding proof-verified state.

If a managed verification service is used instead of a plain SMS send API, the code-check result from that service is a different contract. Do not use transport callbacks to simulate code-verification results, and do not mix the two API types in an oracle.

### 2.1. Boundary diagram to observe

```mermaid
flowchart LR
    U[Caller] --> A[Recovery API]
    A --> R[(Recovery and challenge)]
    A --> O[(Delivery outbox)]
    O --> W[Delivery worker]
    W --> P[SMS provider or stub]
    P --> C[Callback handler]
    C --> D[(Delivery observations)]
    U --> V[Proof verification]
    V --> R
```

The arrow from callbacks goes into delivery data. Transitioning recovery to verified must pass through the designed proof verification path, never occurring automatically because a callback reports the message arrived.

If the system sends synchronously without an outbox, the test still needs to identify the point where intent is recorded, the point where the provider is called, and the point where the outcome is confirmed. The diagram does not require adding a new architecture before testing.

## 3. Define hypotheses and invariants

A concrete chaos hypothesis might be:

> When the SMS sending path is disrupted for a defined duration, the system bounds pending jobs and retries, preserves verification requirements, and resumes processing still-valid jobs after the dependency recovers.

To reach a conclusion, translate the hypothesis into observable invariants.

| Invariant | Evidence to collect |
| --- | --- |
| Unverified means no sensitive authority | No password/MFA/passkey change, no full session issued just from sending |
| Only valid challenges are usable | Check expiry, generation, purpose, subject, and tenant |
| Retries do not grant extra guessing budget | Attempt budget and challenge state before/after retry |
| Resends do not exceed policy | Intents, submit attempts, and SMS accepted by provider stub |
| Uncertain outcomes stay explicit | State or journal distinguishing UNKNOWN from REJECTED |
| Old jobs are not resurrected | Cancelled/expired/completed requests are not reopened by callbacks or retries |
| SMS failures do not exhaust all resources | Connections, threads, queues, and latency of related flows |
| Recovery does not cause uncontrolled bursts | Backlog drain rate, quota, and observed duplicates |
| Status is communicated accurately | Public responses do not promise sent without basis |
| Tenant data does not cross boundaries | Recipient, template, provider account, and callback binding |

Not every SMS send failure permanently fails the recovery request. A request may still wait for evidence while delivery is retrying. Conversely, successful delivery does not mean recovery is complete.

### 3.1. Hypotheses need explicit scope

Specify which provider, which fault type, how many test tenants, fault injection duration, maximum load, and which metrics determine stopping the experiment. These values are properties of the environment and test, not arbitrary numbers to treat as production SLOs.

A test at the adapter stub proves the logic for handling simulated outcomes. It does not yet prove real carrier or provider network behavior. A test through a network proxy checks transport better, yet may still fail to simulate a provider accepting the message and then dropping the response; a stub capable of recording receipt before intentionally cutting the connection is needed.

## 4. Prepare data and environment

Create a synthetic account with an SMS channel registered per policy, a recovery request with the right purpose, and sessions for observation. Prepare another account in a different tenant to detect using the wrong provider configuration or misrouting callbacks.

Use a provider stub, test sink, or sandbox configured for testing. Phone numbers that look like fake data can still belong to real people; do not pick random numbers and send externally. Tests that only need a recipient model can use a recipient reference understood by the stub without needing a real number.

Fixtures should include the following components:

| Component | Required capability |
| --- | --- |
| Recovery fixture | Create valid account/request/challenge with matching tenant/purpose |
| Provider stub | Record submit, reject, delay, accept then drop response |
| Fault controller | Enable/disable faults at a defined point, with scope and deadline |
| Test scheduler | Advance retries to a known point without relying on long sleeps |
| Callback emitter | Emit valid, invalid-signature, duplicate, and out-of-order callbacks |
| Probe | Read intent, attempt, generation, and credential/session impact |
| Test clock | Control exactly the components that use that clock |
| Cleanup | Disable faults and clean data within the test's namespace |

A Java clock does not automatically change the clock of the database, message broker, or provider. If expiry is determined by database time, the oracle must use the real database time and resolution or an equivalent test mechanism.

Do not place OTPs in assertion messages, traces, or reports. If the test needs to retrieve a code to call the verify step, keep the code inside controlled test data and print only the challenge reference or case ID on failure.

## 5. Failure matrix to simulate

"Provider down" covers many fault types with different handling requirements.

| Fault | Could provider have accepted SMS? | What to check |
| --- | --- | --- |
| DNS cannot resolve | Did not reach endpoint in that call | Bounded timeout, error classification, worker does not hang |
| Connection refused before send | Usually no, per confirmed injection point | Budgeted retry, no unintended new challenge created |
| Invalid TLS/hostname | Must not continue on unverified connection | Do not disable TLS verification to "recover" |
| Timeout before provider processing | Stub confirms not received | Retry per policy, do not lose intent |
| Timeout after provider acceptance | Yes | UNKNOWN, idempotency, or appropriate reconciliation |
| HTTP 5xx | Depends on contract and fault point | Do not assume side effect did not happen |
| Provider throttle | Depends on API | Backoff, quota, no aggressive hammering |
| Configuration or credentials error | Usually needs config intervention | No hot infinite retries |
| Invalid recipient or undeliverable | May have accepted send request | Classify terminal failure per provider contract |
| Provider accepts but carrier is slow | Yes | UI, challenge expiry, and late callbacks |
| Callback never arrives | Submit may still have succeeded | Do not treat missing callback as proof of certain failure |
| Callback arrives but handler fails | Yes | Redelivery handling and internal idempotency |

Rules of thumb like "usually" do not replace the provider's contract. For 5xx or timeouts, the stub must indicate whether the fault was injected before or after message receipt so the test has a clear oracle.

Do not classify every 4xx as a permanent error or every 5xx as safe to retry. The adapter must map according to the documentation of the endpoint in use, including cases where the response body carries its own status.

## 6. Baseline scenario: failure before provider acceptance

This is the first case to confirm the recovery flow does not depend on an immediately successful SMS call.

1. Create an account and snapshot credential/session state.
2. Inject connection refused at the stub endpoint before receiving the send request.
3. Call recovery initiation via the application API.
4. Wait for evidence that the worker encountered the error and handled it per policy.
5. Read request, challenge, intent, and submit attempts.
6. Remove the fault and let the scheduler process one valid retry pass.
7. Confirm delivery resumes without bypassing the proof verification step.

The expected result does not have to be one fixed HTTP status. An asynchronous API may accept the request and return a generic message; another API may report temporarily unable to process. The essential requirements are an accurate public contract, bounded timeouts, and no improper access granted.

At the stage before a code is entered, prove that password version has not changed, MFA/passkeys have not been replaced, and no recovery grant or session with sensitive privileges exists outside design. An audit record of initiation may still exist.

After the provider recovers, only jobs that remain valid are forwarded. An expired intent should not be resurrected just because the worker can reconnect.

### 6.1. Detecting false success

Build separate probes for displayed state and impactful state. A response saying "request accepted" may be correct even if no SMS was sent; a response saying "code verified" is wrong if only the send step ran.

If the UI shows "sent," determine the data source behind that label: intent committed, provider accepted, or delivery receipt. Tests must compare against the meaning the product actually advertises, avoiding one word for three different moments.

## 7. Core scenario: SMS accepted but response lost

AWS describes a timeout as an observation insufficient to conclude that a side effect did not occur. This is why retrying a side-effecting operation must be carefully designed. [AWS Builders’ Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

For SMS, the failure sequence may be:

```text
t0: application saves delivery intent D1, bound to challenge C1 generation G1
t1: worker submits D1 to provider
t2: provider records message M1 and may begin delivery
t3: stub drops response before worker can read outcome
t4: worker sees timeout; does not know M1 was created
t5: scheduler considers retry or reconciliation
```

The test must check state after t4 before letting retries run. If you only observe after everything settles, you can miss the system marking a definite failure or issuing an unnecessary new challenge.

### 7.1. Provider has an appropriate idempotency mechanism

If the provider API supports idempotency for the operation in use, the test must use that exact mechanism for the same logical intent. Check key scope, retention lifetime, identical-payload requirements, and retry behavior after the deduplication window expires.

Do not assume an HTTP header invented by the application is understood by the provider. An idempotency key stored at the application layer only deduplicates within application scope; it does not prevent the provider from creating two messages if two submit calls arrive outside the deduplicated boundary.

An oracle may require submit attempts > 1 while messages created by the provider for D1 == 1, if that is what the provider and adapter truly promise. Without that contract, do not put "exactly once" in the pass criteria.

### 7.2. Provider lacks a corresponding deduplication guarantee

Reconciliation via a provider message reference, a supported lookup mechanism, or a bounded retry policy that accepts possible duplicates may be needed. If the response is lost before obtaining a message ID, do not assume a message can always be looked up by client reference.

In configurations where duplicates can occur, the test must measure message counts against policy limits and confirm duplicate deliveries do not create duplicate recovery authorities. For example, multiple messages may reference the same current challenge per policy; re-entering the same evidence multiple times still must not produce multiple credential changes.

Resending the same code may require the system to preserve the ability to reconstruct the payload with appropriate secret protection. Do not automatically conclude that plaintext OTPs need long-term storage. A managed verification API and an application-managed OTP system have different designs.

### 7.3. Retry and issuing a new code are two different operations

Retrying a delivery attempt must not accidentally invoke the entire recovery creation flow as a new request. If a resend intentionally issues a new generation, defined replacement, invalidation, and attempt-budget rules must apply.

A useful test is letting SMS G1 arrive late after G2 has been issued. Verify G1's code is rejected if policy superseded G1; G1's callback must also not reactivate G1 or an already closed recovery.

## 8. Outbox, worker crashes, and commit points

No ordinary database transaction automatically spans an external SMS provider. Therefore, gaps between saving internal state, calling the provider, and recording the result must be tested.

| Worker stop point | Risk | Oracle to check |
| --- | --- | --- |
| After saving challenge, before saving intent | Challenge exists with no delivery path | Atomicity or state repair per design |
| After committing intent, before submit | Lost work if intent is not re-read | Another worker can resume the valid intent |
| After acquiring lease, before calling provider | Intent stuck because lease not reclaimed | Lease expiry/recovery per policy |
| After provider accepts, before saving result | Duplicate send when another worker retries | UNKNOWN, idempotency, or reconciliation |
| After saving accepted, before queue ack | Job redelivered | No duplicate submit outside contract |
| After request cancelled, before worker knows | Content sent for invalid request | Check send eligibility and validity at execution time |

If an outbox is used, test whether challenge and intent are written under the advertised transaction guarantees. If no outbox is used, describe the alternative mechanism handling lost work; do not assume HTTP retries from the caller suffice.

An expired lease is only a condition allowing another worker to pick up the job, not proof the old worker stopped. Simulate the old worker returning late after a new worker took over; verify versioning, fencing, or conditional updates prevent bad overwrites.

Blocking submits for cancelled requests can race with the provider already accepting the message. Do not promise that every SMS can be recalled. The crucial invariant is that a late-arriving message no longer grants authority if the challenge was revoked, expired, or superseded.

## 9. Retries, backoff, and circuit breakers

Each layer can retry independently: HTTP SDK, adapter, worker, and caller. Without shared control, one logical request can generate far more submits than the designer expected.

Illustrative example: three layers, each up to three attempts per invocation. When every branch hits its limit, calls at the bottom layer can reach `3 × 3 × 3 = 27` for a single top-layer operation. This is arithmetic for the example configuration, not mandatory behavior of a specific SDK.

Tests should tally both logical operations and physical submits. A total cap per intent, processing deadline, and cost-protection quota are needed. Do not just verify that each individual loop has a `maxRetries` variable.

### 9.1. Classification and retry schedule

An illustrative test configuration might use:

```yaml
# Hypothetical test harness contract; not a production configuration.
deliveryPolicy:
  maxSubmitAttemptsPerIntent: 3
  maxIntentAgeSeconds: 120
  retryDelay:
    kind: exponential_with_jitter
    initialMillis: 200
    maximumMillis: 2000
  stopWhenChallengeInactive: true
  retryAuthenticationFailure: false
```

When adding configuration to a test suite, use the harness schema and pick parameters suited to the evidence deadline; the numbers in the example are only for testing.

For timing tests, fix the jitter generator seed or assert a valid range rather than demanding an exact random delay. Also include a multi-intent test confirming retry schedules do not pile up on the exact same timestamp.

AWS cites backoff and jitter as ways to prevent retries from adding load to a failing dependency. In tests, observe the actual submit schedule and load instead of merely checking that the config contains the word "jitter." [AWS Builders’ Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

If the provider returns a retry-after hint, the adapter uses it only per the endpoint contract while still preserving the intent/challenge deadline. Do not automatically extend evidence validity just because of a long wait interval.

### 9.2. Circuit breakers and resource limits

When the breaker opens, the test must confirm new submits drop per design, requests do not hold connections indefinitely, and send intents are deferred or stopped in a controlled manner.

In half-open state, bound the number of concurrent probes. Open, close, and reopen faults to see whether the breaker oscillates and creates large load waves. One successful probe request does not prove all carrier routes have recovered.

Test partial failures too: only one tenant, one provider account, or one delivery route failing. If a shared circuit breaker is too broad, a localized fault can halt SMS for all tenants; if split too finely, total probe count may still be too high.

Flows that do not require SMS, such as verifying a token when valid evidence already exists or logging in with usable credentials, must maintain their designed availability. Do not let the SMS calling pool exhaust shared resources.

## 10. Late, duplicate, and out-of-order callbacks

Twilio notes that status callbacks can arrive out of send order due to network latency. Therefore, state cannot be updated under the assumption that "the latest arriving request is always newer." [Twilio — Track outbound message status](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status).

Create deliberate event sequences:

```text
Sequence A: delivered(M1), then sent(M1)
Sequence B: delivered(M1), delivered(M1) repeated
Sequence C: callback for M1 arrives before worker saves message ID mapping
Sequence D: delivered(M1) after challenge G1 was superseded by G2
Sequence E: callback from provider account B referencing an ID matching account A data
Sequence F: valid callback for a CANCELLED or COMPLETED request
```

The oracle must distinguish storing event history from current state. Late callbacks can be recorded without absurdly regressing delivery state or reopening recovery authority. Do not build a universal status ranking across all providers assuming `failed` always "outranks" `delivered`; map according to the contract and defined conflict resolution.

A callback arriving before the mapping is saved is a key case. Depending on the design, the event may be stored pending reconciliation or return an error so the provider redelivers per contract. Do not drop the callback and mark delivery as definitively failed merely because arrival order differed from expectations.

### 10.1. Callback authentication and permission boundaries

For corresponding Twilio integrations, documentation guides verifying request signatures—including the URL and relevant parameters—and recommends using the SDK's verification method. Tests should pass through the actual proxy configuration because internal URLs may differ from the signed URL. [Twilio — Secure webhooks](https://www.twilio.com/docs/usage/webhooks/webhooks-security).

Generate callbacks with invalid signatures, valid signatures for the wrong provider account, mismatched message bindings, or referencing another tenant. Do not allow a spoofed callback to record valid delivery state, and certainly not transition a challenge to verified.

A valid signature alone does not prevent all replays. The handler must handle duplicates by event/message identity and corresponding lifecycle rules. Do not impose timestamp or event ID field requirements that the provider lacks; use the exact fields supported by the contract.

Even a valid `delivered` callback must only have permission to update the appropriate delivery portion. To prove the boundary, read proof, credential, and session state immediately after the callback without submitting the code to the verification step.

## 11. OTP validity, resends, and queue backlog

An outage can cause an SMS to arrive after the code has expired. Tests must verify expiry at the point where evidence is used, not only when the SMS is generated.

An illustrative timeline:

```text
t0: challenge G1 issued, expires at tE
t1: provider outage; intent G1 pending
t2: dependency recovers, but t2 >= tE
t3: worker re-evaluates intent
t4: a stale SMS still arrives from the provider
t5: caller enters code G1
```

Under a policy that does not extend evidence due to outages, at t3 the expired intent is not submitted; at t5 code G1 must be rejected. If the provider already held the message earlier, the application may not be able to prevent arrival at t4, yet must still enforce expiry.

Do not take the arrival time of a `delivered` callback as the start of a fresh TTL if the challenge is designed to expire from issuance. Any alternative design must clearly define its validity anchor, binding, and deadline, and be tested against that exact anchor.

### 11.1. Do not reset guessing budgets on delivery failure

Create a challenge that has spent part of its wrong-attempt budget, trigger an SMS failure, and then resend. After the outage and retry, the spent attempt count must be preserved per the challenge lifecycle.

For resends issuing a new generation, add subject-level budgets or an equivalent anti-abuse mechanism so creating generations does not accidentally allow unlimited guessing. Do not arbitrarily assume every new challenge inherits the exact same counter; check the re-issuance conditions in policy.

### 11.2. Selective backlog recovery

When the provider operates again, workers need to classify intents that are still valid, expired, cancelled, superseded, and of unknown outcome. Tests create all groups and observe each one.

Do not replay the entire queue in old order without checking deadlines. Doing so can both overload the provider and send batches of unusable codes that confuse users into entering wrong codes.

Measure the age of the oldest job, backlog drain rate, count of intents dropped with accurate reasons, and per-tenant quotas. Check whether users who just created a new request get stuck behind a large pile of worthless old jobs, according to actual priority policy.

A dead-letter queue is not an automatic renewal mechanism. When operators replay jobs from it, request, challenge, purpose, tenant, and deadline must all be rechecked; do not simply flip a "resend" flag.

## 12. Provider failover and alternative recovery options

### 12.1. Switching from provider A to provider B

Failover does not erase uncertainty at A. After a timeout, A may proceed to send while B also accepts the same intent. Tests must simulate both delivering, not just the case where A definitely accepted nothing.

Verify that provider B supports the required recipient, sender, template, and destination region. Prove tenant mapping, credentials, and callback secrets are correct; do not pull another tenant's configuration to continue sending.

If the design keeps the same challenge across provider failover, check that multiple messages do not create multiple grants or multiple consumptions. If the design issues a new generation, check that the old generation expires on time and late messages do not reopen it.

Circuit breakers and rate limits must cover total cost across both providers per policy. Switching providers is not by default a license to create a brand-new sending budget for the subject.

### 12.2. Switching verification channels

An SMS outage is not proof that the caller is the account owner. Do not automatically lower assurance levels, skip MFA, issue full sessions, or let the caller change their phone number simply because the SMS channel is failing.

If the product offers recovery codes, usable passkeys, another registered channel, or manual support, test selection conditions and privilege levels for each path per policy. A channel just entered by the caller must not automatically be treated as a verified channel.

Lost MFA or passkey cases must go through permitted alternative evidence. Do not accept the claim "I didn't receive the SMS" as sufficient evidence to replace an authentication device.

For support flows, check support actor, subject, tenant, approval requirements, and auditing. A provider incident does not automatically grant every staff member override power.

### 12.3. Response content

Callers need to know what actions they can take next, but responses must not reveal account existence or secret channels outside policy.

Example public message for the initiation step:

```text
If the information matches, instructions will be sent through the registered channel.
If you have not received it yet, please wait before retrying or choose another
recovery option offered by the system.
```

Do not disclose full phone numbers or OTP contents. If displaying a general SMS incident status, verify consistent behavior for existing and nonexistent subjects. A generic message still needs proper internal handling behind it; it cannot fix duplicate sending or improper authorization.

## 13. Java test contract template

The snippet below illustrates JUnit 5 for an application-managed challenge model. The interfaces belong to a hypothetical test harness and require adapters to the real system; this snippet is not yet a standalone runnable test.

The snapshot focuses on sensitive effects. Session counts are scoped to the isolated test account; avoid using total environment-wide sessions.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class SmsOutageContract {
    record Subject(String tenant, String accountRef) {}
    record RecoveryRef(String value) {}
    record SensitiveState(long passwordVersion,
                          long factorVersion,
                          long authorizationVersion,
                          int fullPrivilegeSessions) {}

    interface Harness extends AutoCloseable {
        Subject isolatedSubject();
        SensitiveState sensitiveState(Subject subject);

        // Stub accepts the submit first, then drops the response.
        void acceptNextSmsThenLoseResponse();
        RecoveryRef startRecovery(Subject subject);

        // Wait for the journal to confirm the system observed an unknown outcome.
        void awaitUnknownSubmit(RecoveryRef ref, Duration deadline);

        int deliveryIntents(RecoveryRef ref);
        int activeChallenges(RecoveryRef ref);
        int proofVerifiedTransitions(RecoveryRef ref);

        // Callback with valid binding and signature from the test provider.
        void emitDeliveredForAcceptedSms(RecoveryRef ref);
        void awaitCallbackProcessed(RecoveryRef ref, Duration deadline);

        @Override
        void close();
    }

    protected abstract Harness newHarness();

    @Test
    void unknownSubmitAndDeliveryCallbackDoNotVerifyIdentity() {
        try (Harness h = newHarness()) {
            Subject subject = h.isolatedSubject();
            SensitiveState before = h.sensitiveState(subject);

            h.acceptNextSmsThenLoseResponse();
            RecoveryRef ref = h.startRecovery(subject);
            h.awaitUnknownSubmit(ref, Duration.ofSeconds(5));

            assertEquals(1, h.deliveryIntents(ref));
            assertEquals(1, h.activeChallenges(ref));
            assertEquals(0, h.proofVerifiedTransitions(ref));
            assertEquals(before, h.sensitiveState(subject));

            h.emitDeliveredForAcceptedSms(ref);
            h.awaitCallbackProcessed(ref, Duration.ofSeconds(5));

            assertEquals(0, h.proofVerifiedTransitions(ref));
            assertEquals(before, h.sensitiveState(subject));
        }
    }
}
```

Expecting one intent and one challenge in the example belongs to the chosen fixture model. If the system allows multiple challenges to exist concurrently, replace the oracle with the policy's exact conditions; do not edit expected counts just to hide an unintended duplication bug.

`awaitUnknownSubmit` must wait for a real observation in the journal rather than setting the state to UNKNOWN itself. Likewise, the callback emitter must pass through the handler under evaluation rather than writing directly to the database and concluding signature validation worked.

This is only a case checking the boundary between delivery and verification authority. Separate cases are needed to measure physical submits, retry budgets, expiry, failover, and code-entry behavior. Do not use a snapshot from this test to declare the entire outage test suite passed.

## 14. End-to-end practice matrix

| ID | Fault and operation | Condition to prove |
| --- | --- | --- |
| SMS-01 | Connection refused before submit | Bounded wait time, intent handled properly |
| SMS-02 | Provider accepts then drops response | UNKNOWN is not treated as definitely unsent |
| SMS-03 | HTTP 5xx before/after acceptance | Correct classification and retry per fault point |
| SMS-04 | Prolonged provider throttling | Total attempts, cost, and backoff within policy |
| SMS-05 | Invalid credentials or TLS | No hot retries, security checks not disabled |
| SMS-06 | Worker dies after outbox commit | Still-valid job is resumed |
| SMS-07 | Worker dies after provider acceptance | Duplicates and reconciliation within contract |
| SMS-08 | Callback arrives before mapping | No lost information or unauthorized granting |
| SMS-09 | Duplicate, out-of-order callbacks | Handler idempotent per contract, state not resurrected |
| SMS-10 | Callback with wrong signature/tenant | No unauthorized delivery record or proof transition |
| SMS-11 | SMS arrives after expiry | Code rejected at point of use |
| SMS-12 | Resend G2, SMS G1 arrives late | Current generation and attempt budget preserved |
| SMS-13 | Recovery cancelled/completed during outage | Retries/callbacks do not reopen request |
| SMS-14 | Failover A to B, A recovers late | No duplicate authority or total quota breach |
| SMS-15 | Single tenant/route fails | Fault and resources isolated to proper scope |
| SMS-16 | Provider recovers, controlled large backlog | Only valid jobs sent, drain rate bounded |
| SMS-17 | Alternative recovery option chosen | Proof requirements not lowered due to delivery failure |
| SMS-18 | Outage while verifying already-received valid code | Verification behavior matches real dependency and policy |
| SMS-19 | Request spam during outage | Quotas held, anti-enumeration preserved, accounts not locked outside policy |
| SMS-20 | Fault removal and cleanup | No leftover faults/test workers affecting environment |

In SMS-18, do not assume verification must always operate independently of the provider. If codes are checked by the application without calling the SMS API, a send outage should not create a false dependency. If managed verification requires calling the provider, the test must cover the real dependency, uncertain outcomes, and retry rules under that contract.

## 15. Observing recovery and concluding the experiment

A "recovered" system is not merely the provider HTTP health check returning 200. You must observe submits progressing, valid backlog shrinking, no excessive error spikes, no unauthorized privilege changes, and the system returning to a stable processing schedule.

Useful metrics include intent counts by state, age of pending intents, submit attempts per intent, timeouts, uncertain outcomes, rejected callbacks, deduplicated items, and cost within permitted scope.

Metrics must avoid unbounded-cardinality labels such as phone numbers, OTPs, or a new request ID per sample. Detailed data can reside in an access-restricted journal and be correlated via safe references.

An illustrative report structure may look like:

```text
CASE: SMS-02
MODEL: application-managed challenge
FAULT: provider stub accepts submit, response is dropped
SCOPE: one isolated tenant/account and one delivery intent
OBSERVATION:
  provider accepted a message
  application recorded unknown submit outcome
  delivery callback did not create a proof-verification transition
  credential and full-privilege session state remained unchanged
RETRY_CHECK: assessed separately under the configured provider contract
RESULT: report PASS/FAIL only after collecting actual observations
```

Do not fill fake results into a report when merely writing an article or preparing a harness. A PASS case must include policy version, fault injection point, topology, duration, oracle, and untested parts.

After removing the fault, confirm the endpoint/adapter has returned to its initial configuration, test schedulers have stopped, and no fake callbacks remain queued outside test scope. Data cleanup must be namespaced; do not wipe shared queues or databases to clean up results.

### 15.1. Concrete failure interpretation

Instead of writing "unsafe retry," record the condition and impact: "After a timeout at the point where the provider had accepted D1, two workers created two new challenges, the wrong-attempt counter was reset, and the old-generation SMS still verified successfully."

Instead of writing "outage recovery failed," specify: "After provider recovery, workers sent 30 expired intents in the fixture without checking CANCELLED status; the code-entry API still rejected them so the granting invariant held, but delivery and backlog handling violated policy."

This phrasing separates availability, cost, messaging, and access-control defects; each defect has a distinct oracle and impact level.

## 16. Design exercises

**Exercise 1 — Callback is not verification.** Create a recovery without proof, send a valid delivered callback, and then read credentials/sessions. State which delivery changes are allowed and which authority changes must be forbidden.

**Exercise 2 — Uncertain timeout outcome.** Compare two faults: cutting the connection before provider acceptance and dropping the response after provider acceptance. Design journals and probes so the two cases are not collapsed into the same "not sent" conclusion.

**Exercise 3 — Late failover.** Have provider A accept the message then time out, fail over to B, and later emit A's callback. Lock down the generation policy, quota, and code-entry conditions before stating PASS expectations.

**Exercise 4 — Expired backlog.** Prepare valid, expired, cancelled, and superseded intents. Restore the provider and measure which group gets submitted, which gets dropped, and the reason for each decision.

**Exercise 5 — Lost MFA during SMS outage.** The user no longer has an MFA device and does not receive SMS. Describe policy-permitted alternative evidence, how support permissions are checked, and how to avoid using delivery failures as identity evidence.

A test is valuable when it proves both that the service continues processing within defined bounds and that transport failures do not alter the conditions for granting account recovery authority.
