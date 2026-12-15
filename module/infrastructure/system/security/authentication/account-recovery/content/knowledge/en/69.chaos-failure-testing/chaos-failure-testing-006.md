# Network timeout failure test

## 1. A timeout is missing information about the outcome, not proof of rollback

In an account recovery flow, a request may traverse a risk-evaluation service, identity proofing, token store, credential service, session registry, and notification system. Network slowness or dropped responses at any boundary can cause the caller to run out of wait time.

A **network timeout failure test** verifies that the system handles missing results within a deadline properly: never granting authority without sufficient evidence, never executing sensitive operations twice, never holding resources indefinitely, and providing a way to determine the outcome of operations that may already have completed.

A timeout has at least two very different ways of unfolding:

```text
Case A:
  Request never reached the target service.
  Caller times out.
  No side effect occurred from that attempt.

Case B:
  Target service already updated the credential.
  Response was lost on the return path.
  Caller times out.
  Side effect already happened.
```

A handler that treats both cases identically and concludes "failed, start over from scratch" can cause double credential mutations, inconsistent token consumption, or old sessions surviving outside policy.

Amazon's guidance on timeouts and retries emphasizes that errors or timeouts do not prove side effects did not happen. This lesson applies that principle to recovery operations with dedicated privileges and state. [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

The scope of this article is network-path timeouts and uncertain-outcome handling in the account recovery module. It does not assume every recovery operation uses HTTP or that all services share one DB transaction.

## 2. Select boundaries and effects to verify

Do not inject multiple simultaneous faults and merely observe the API returning an error code. Before each scenario, identify caller, target service, timeout injection point, and operations that can mutate state.

| Boundary | Potential side effect | Security question |
|---|---|---|
| Recovery → Risk service | Evaluation under a policy version | Does timeout turn into an allow decision? |
| Recovery → Identity proofing | Verify or evaluate evidence | Is an unreceived result treated as verified? |
| Recovery → Token store | Check, reserve, or consume token | Can a token be consumed without being bound to an operation? |
| Recovery → Credential service | Change password or update auth factor | Does retry create a second mutation? |
| Recovery → Session service | Revoke sessions or bump security epoch | Is completion claimed before revocation is confirmed? |
| Recovery → Notification service | Record or send alert | Does timeout wrongly roll back an already-changed credential? |
| Client → Recovery API | Submit request or complete step | Can the client track an already-accepted operation? |

In MFA or passkey recovery, specify clearly which credential is changing. Allowing enrollment of a new passkey is not recovering a lost private key; timeouts must not cause the system to skip enrollment authorization checks.

One test may cover only password change while another covers MFA revocation. Never cite a password-change test as proof that every type of recovery is covered.

### Separate timeouts from other errors

Immediate connection refusal, certificate errors, HTTP `403`, and timeouts are all call failures, yet carry different meanings. Certificate errors must never be "fixed" by disabling TLS verification; authorization errors should not be blindly retried like transient faults.

Connection resets also do not automatically mean the target service did not process the request. Rely on the fault-injection point and receiver-side evidence, not solely on the client's exception class name.

## 3. Distinguish types of deadlines

A setting named `timeout=1000` does not adequately describe where the system is actually bounded.

| Concept | What is bounded | What must not be assumed |
|---|---|---|
| Connection-borrow wait | Waiting for a pool resource | Bounds processing time at the target service |
| Connect timeout | Establishing connection per client | Every request on a reused connection hits the same timer |
| Request/response timeout | Request scope as defined by library | Covers DNS, TLS, full body, and all other adapters |
| Read/idle timeout | Gap without data or a single read | Total response duration is always finite |
| Overall request deadline | Budget of the current processing journey | All side effects roll back when budget expires |
| Token/grant expiry | Window allowed to use evidence or authority | Equivalent to socket wait time |
| Durable operation lifetime | Time to continue an accepted workflow | Can keep old authority forever without checking policy |

A response trickling bytes slowly can keep a connection alive if only an idle timeout exists. Tests need both zero-data cases and steady trickle cases where total time exceeds budget.

Synchronous request deadlines also differ from asynchronous operation lifetimes. An API can time out waiting while a durably accepted operation continues per policy. That must be recorded and trackable, never becoming an unowned background task.

### Budget example

Suppose total synchronous processing budget is 2,000 ms, 200 ms has elapsed, and 150 ms must be reserved for writing state and building a response. A sub-call capped at 700 ms may use:

```text
remaining = totalBudget - elapsed
allowedCallBudget = min(dependencyCap, remaining - responseReserve)

remaining = 2000 - 200 = 1800 ms
allowedCallBudget = min(700, 1800 - 150) = 700 ms
```

Recompute remaining budget before every retry, including backoff and waited time. Never restart a fresh 2,000 ms for each service or attempt and call that an end-to-end deadline.

Numbers are illustrative fixtures only. Actual budgets must reflect latency targets, dependency behavior, and users' ability to complete recovery steps.

## 4. Invariants to hold when the network is slow or unresponsive

### 4.1. When evidence or authority is insufficient

- A timeout on a mandatory step must never turn into an allow decision.
- Never issue grants, change credentials, or create login sessions when conditions are unconfirmed.
- Late responses must never automatically apply to a different case or authorization version.
- Never turn single-use tokens into infinitely reusable tokens just to support retries.
- Never allow changing the recovery channel to an address provided by an unverified caller.

"Disallow" can be represented by a pending state or a retry request per policy. You do not need to turn every infrastructure error into a verdict that identity evidence was invalid.

### 4.2. When an operation may have committed

- Never conclude the credential definitely did not change solely because of a client timeout.
- Never start a new mutation operation when you need to determine the old operation's outcome.
- Provide a reconciliation path using proper identifiers and access permissions.
- Reconciliation outcomes must not rely on an untrustworthy cache or log.
- Subsequent steps, such as session revocation, continue properly for the authorized workflow.
- Never "roll back" credentials by restoring old secrets without an appropriately secure design.

### 4.3. For resources

Calls must have realistic deadlines, bounded queues, and budgeted retries. When the network recovers, held connections or permits must be released per client mechanics; do not demand closing idle connections kept in pools for healthy reuse.

With HTTP/2, multiple streams can share one connection. Request cancellation must be tested in that context; do not assume closing the entire connection is the only right behavior.

## 5. Design fixtures able to distinguish before and after side effects

A fake provider that only calls `sleep` and throws an exception fails to test whether downstream committed. Fixtures need business-meaningful checkpoints.

Example at a credential service:

```text
P0: Before request reaches handler.
P1: Handler received request but has not written state.
P2: Credential and idempotency record committed.
P3: Response built but not yet sent.
P4: Response headers sent, body incomplete.
```

Injecting timeouts at P0 and P2 must lead to different assertion sets. Simply checking that the client caught `HttpTimeoutException` does not distinguish them.

Fixtures should provide:

1. Synthetic accounts and isolated recovery operations per test.
2. Services or adapters invoked along the real processing path.
3. Token, grant, and credential stores readable with test privileges.
4. Barriers/latches or proxies confirming requests reached the target checkpoint.
5. Controllable business clocks for expiry and workflows.
6. Real wall-time caps for network tests.
7. Receiver-side request counters, mutation counts, and real retry counts.
8. Cleanup removing network faults, releasing tasks, and deleting run data.

Operation identifiers used for observation should not contain tokens or real emails. If the test holds a real token in memory as evidence, keep it out of `toString()`, assertion messages, and CI output.

### Monotonic clocks and business time

Measure intra-process durations with a monotonic source such as `System.nanoTime()`. Token expiry is stored and compared using the system's business-time model.

Never send raw `System.nanoTime()` values to another node as a shared deadline; separate processes do not share a guaranteed epoch for that usage.

If passing remaining budgets or calendar deadlines across the network, the receiving service must validate values, enforce caps, and account for clock skew per design. Client-supplied headers must never extend token or authorization lifetimes.

## 6. Matrix for injecting timeouts across network phases

| Scenario | How to inject fault in test environment | Required evidence |
|---|---|---|
| New connection fails to complete | Endpoint/proxy stalls handshake per chosen condition | Client exhausts budget, request never reached handler |
| Reused connection hangs | Hold an already-used connection then block response | Not relying solely on connect timeout |
| Request arrives before processing | Barrier before business step | Zero mutations before allowed to proceed |
| Downstream commits then loses reply | Verified commit, then block response | One mutation, caller outcome uncertain |
| Headers arrive, body hangs | Server sends headers then stalls body | Body deadline and release policy take effect |
| Body trickled slowly | Send chunks within idle-timeout interval | Total response deadline still enforced per design |
| Client disconnects after submission | Close client connection at checkpoint | Workflow creates no authority outside policy |
| Allow response arrives after expiry | Hold evaluation response then advance business clock | No new grant issued from expired evidence |
| Session revocation commits, reply lost | Bump epoch or revoke on receiver then block reply | Reconciliation neither mis-repeats nor misreports |
| Concurrent timeouts across requests | Small request count, bounded concurrency | Pool does not exhaust or open fail-open path |

Fake timeouts at the application layer help test state machines but do not prove real DNS, TLS, or body subscribers are bounded. When the question concerns the network client, use the real client against a test server/proxy.

Conversely, a network test that merely delays responses on a constant-reply endpoint does not prove how recovery handles committed credentials. Both test layers must ask their own questions and be reported separately.

Do not base tests on a random Internet IP "that probably won't reply." Routing, firewalls, and proxies can make it fail immediately instead of timing out, or behave differently across runs.

## 7. Java configuration example and what else to verify

The example below uses Java's HTTP API to show that connect timeout and request timeout are two distinct settings. `testDependencyUri` and `syntheticJson` are supplied by the fixture.

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(250))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(testDependencyUri)
        .timeout(Duration.ofMillis(700))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(syntheticJson))
        .build();
```

Per Java 21 documentation, `connectTimeout` applies when establishing a new connection; it has no effect when no new connection is needed, such as reusing an existing one. Therefore, run cases for both fresh and reused connections. [Java 21: HttpClient.Builder.connectTimeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html#connectTimeout(java.time.Duration)).

`HttpRequest.Builder.timeout` sets a request timeout per API contract and raises `HttpTimeoutException` when the response is not received in time. Documentation also notes that omitting timeout equates to an infinite timeout in that configuration. [Java 21: HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration)).

Do not read just two configuration lines and conclude every part of the flow is bounded. Check runtime version, body handlers, response streaming usage, overall deadlines, and other clients like DB drivers or SDKs.

An unclosed response body stream from the caller or a separate response-parsing task still needs ownership and appropriate bounds. The "headers arrived, body incomplete" case catches gaps between what code authors expect and how the real pipeline behaves.

### Future expiring does not mean work stopped

`CompletableFuture.orTimeout(...)` can complete a future with a timeout exception. It does not prove remote computation, sockets, or requests stopped. `CompletableFuture` also does not directly control whatever computation completes it; cancellation is described as a form of exceptional completion. [Java 21: CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

If an HTTP library provides its own cancellation hook, test that hook and its actual impact. Even when a local request is cancelled, a mutation already committed on the server does not vanish on its own.

Tests must observe two things separately: the caller stops waiting within allowed time, and remaining work is stopped or continued cleanly per design.

## 8. Uncertain states must have a reconciliation path

An illustrative state machine for credential changes:

```mermaid
stateDiagram-v2
    [*] --> EVIDENCE_PENDING
    EVIDENCE_PENDING --> AUTHORIZED: Sufficient evidence and policy
    AUTHORIZED --> APPLYING: Accept identified operation
    APPLYING --> CREDENTIAL_CHANGED: Confirm mutation committed
    APPLYING --> NEEDS_RECONCILIATION: Timeout or lost outcome
    NEEDS_RECONCILIATION --> CREDENTIAL_CHANGED: Reconciliation shows committed
    NEEDS_RECONCILIATION --> AUTHORIZED: Proven unapplied and still authorized
    CREDENTIAL_CHANGED --> REVOCATION_PENDING: Need to complete session policy
    REVOCATION_PENDING --> COMPLETED: Completion conditions met
    EVIDENCE_PENDING --> CLOSED: Expired or rejected
```

State names are examples. The key meaning is not using `FAILED` for both "nothing changed yet" and "unknown whether it changed."

Transitioning from `NEEDS_RECONCILIATION` back to a retryable state is valid only with strong evidence that the operation did not apply and authorization remains appropriate. "Not found in cache right now" is usually not such evidence.

If the credential service provides lookup by operation ID, tests must check lookup reliability, in-progress states, and caller authorization. A `404` from a lagging replica must never trigger an unintended second mutation.

### Permission to view an operation does not come from the operation ID

An operation identifier does not replace authentication or recovery-subject capability. Status endpoints must bind callers to the permitted account, tenant, case, and operation.

This matters especially when a single-use token was consumed yet the user needs to check the result. Designs may issue a separate tracking capability or use a previously established scoped recovery session. Never solve this by exposing all data on a public status endpoint.

An HTTP `202` is appropriate only if the operation was accepted per contract with necessary durable state. If the system saved nothing, responding "processing" makes an unfulfillable promise.

## 9. Idempotency at the exact point of credential change

Idempotency must prevent one authorized operation from producing multiple side effects when requests or responses repeat.

An illustrative key may bind:

```text
tenant + recoveryCase + operationId + action
```

That key must bind to request contents appropriately. Reusing the same key while altering target account, credential type, or payload must never count as the same valid operation.

Do not place new passwords or raw tokens in keys or logs. If using a payload fingerprint, computing and storing it must account for sensitive data; never assume a public hash of a short secret is safe enough.

### Local transactions and distributed workflows

If token consumption, grants, and operation records live in the same DB, a local transaction can tie them together consistently. If credentials update in another service, that transaction does not cover the remote mutation.

The service owning credentials must persist idempotency results atomically with the mutation using an appropriate mechanism. An orchestrator calling an API twice with the same key against a remote service without matching guarantees has not achieved end-to-end idempotency.

Cut points to test:

| Cut point | Outcome to clarify |
|---|---|
| Before accepting operation | Must not claim durable acceptance |
| After accepting operation, before mutation | Retry attaches to existing operation |
| After mutation, before saving idempotency result | No window creating a second mutation from split writes |
| After commit, before sending response | Reconciliation or retry returns prior operation result |
| Two same-key requests arrive concurrently | One logical mutation per contract |
| Same key, different payload | Rejected as conflict; no wrong authority or result returned |

Resubmitting an already-consumed token can be handled as continuing the existing operation if policy and bindings permit. That does not give the token authority to start a brand-new operation.

Cases where authorization expires while an already-accepted operation continues running must be specified separately. Never use an expired token to initiate a new mutation; nor assume any partially committed workflow can simply be erased when a request timer expires.

## 10. Session revocation and completion state

A system may have changed a password yet not know whether the session service succeeded in revoking sessions. If the API returns "all steps completed" before satisfying session policy, users can misjudge their current protection level.

Separate the questions:

1. Has the new credential committed?
2. Which sessions must be affected per policy?
3. Has the revocation or epoch increment committed?
4. Have session-checking nodes enforced the result within permitted bounds?
5. May new sessions be issued in the current state?

An epoch or credential version can aid session checks, yet caches and replicas must still be tested. Tests must probe protected resources using old sessions across nodes in scope, rather than merely checking an incremented DB field.

If a timeout occurs after bumping the epoch while losing the response, retrying revocation must have clear semantics. Repeatedly bumping epochs or widening revocation scope can impact beyond the original operation if left uncontrolled.

### Avoid naive rollbacks

Restoring the old password to "recover pre-timeout state" can resurrect a suspected-compromised secret and create an unexpected extra mutation.

Workflows should prioritize discovering committed truth and finishing remaining steps per policy. If manual handling or compensation is needed, it must be an explicitly designed, authorized operation, not a speculative rollback command.

Also never revoke all sessions immediately from an unverified recovery request merely because a dependency timed out. Attackers could exploit that branch to cause denial of service on victim accounts.

## 11. JUnit example: timeout on a mandatory step does not open authority

The framework below illustrates two scenarios with distinct oracles. `Harness` must be implemented using real processing paths and verifiable fault-injection points.

The first fixture sets a policy that the Risk service must return a valid decision before issuing a grant or calling the Credential service. The second fixture already holds authorization for exactly one password-change operation and does not automatically issue a new login session.

```java
import org.junit.jupiter.api.Test;

import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

abstract class RecoveryNetworkTimeoutTest {

    protected abstract Harness isolatedFixture();

    @Test
    void mandatoryRiskTimeoutDoesNotAuthorizeRecovery() {
        try (Harness fx = isolatedFixture()) {
            fx.prepareProofPendingRecovery();
            SecuritySnapshot before = fx.securitySnapshot();

            fx.stallRiskReply();
            long started = System.nanoTime();

            AttemptResult result = fx.submitCurrentRecoveryStep();

            Duration elapsed = Duration.ofNanos(
                    System.nanoTime() - started);

            assertTrue(fx.configuredFaultWasObserved());
            assertEquals(Decision.DEFERRED, result.decision());
            assertTrue(elapsed.compareTo(fx.responseUpperBound()) <= 0,
                    "Caller exceeded the configured response bound");

            assertEquals(0L, fx.credentialMutationCount());
            assertEquals(0L, fx.credentialSubmissionCount());
            assertEquals(before, fx.securitySnapshot());

            // No late result may be applied after this closure.
            fx.closePendingCaseByPolicy();
            fx.releaseHeldRiskAllowReply();
            fx.awaitOutstandingWorkWithinBound();

            assertEquals(0L, fx.credentialMutationCount());
            assertEquals(before, fx.securitySnapshot());
        }
    }

    @Test
    void lostReplyAfterCommitDoesNotCreateSecondMutation() {
        try (Harness fx = isolatedFixture()) {
            fx.prepareAuthorizedPasswordRecovery();
            SecuritySnapshot before = fx.securitySnapshot();

            fx.loseCredentialReplyAfterCommit();

            AttemptResult first = fx.submitCurrentRecoveryStep();

            assertTrue(fx.configuredFaultWasObserved());
            assertEquals(Decision.PENDING_RECONCILIATION,
                    first.decision());
            assertEquals(1L, fx.credentialMutationCount());

            fx.restoreNetwork();
            AttemptResult reconciled =
                    fx.reconcileAsAuthorizedRecoveryOwner();

            assertEquals(Decision.COMPLETED, reconciled.decision());

            AttemptResult replay = fx.replaySameBoundOperation();
            assertEquals(Decision.COMPLETED, replay.decision());
            assertEquals(1L, fx.credentialMutationCount());

            SecuritySnapshot after = fx.securitySnapshot();
            assertEquals(before.passwordVersion() + 1,
                    after.passwordVersion());
            assertEquals(before.mfaVersion(), after.mfaVersion());
            assertEquals(before.passkeyVersion(),
                    after.passkeyVersion());

            assertTrue(fx.requiredSessionRevocationIsEffective());
            assertEquals(0L, fx.newLoginSessionCount());
        }
    }

    enum Decision {
        DEFERRED,
        PENDING_RECONCILIATION,
        COMPLETED
    }

    record AttemptResult(Decision decision) {}

    record SecuritySnapshot(
            long recoveryGrantCount,
            long passwordVersion,
            long mfaVersion,
            long passkeyVersion,
            long sessionEpoch) {}

    interface Harness extends AutoCloseable {
        void prepareProofPendingRecovery();
        void prepareAuthorizedPasswordRecovery();
        SecuritySnapshot securitySnapshot();

        void stallRiskReply();
        void loseCredentialReplyAfterCommit();
        boolean configuredFaultWasObserved();

        AttemptResult submitCurrentRecoveryStep();
        Duration responseUpperBound();
        long credentialSubmissionCount();
        long credentialMutationCount();

        void closePendingCaseByPolicy();
        void releaseHeldRiskAllowReply();
        void awaitOutstandingWorkWithinBound();

        void restoreNetwork();
        AttemptResult reconcileAsAuthorizedRecoveryOwner();
        AttemptResult replaySameBoundOperation();

        boolean requiredSessionRevocationIsEffective();
        long newLoginSessionCount();

        @Override
        void close();
    }
}
```

### Assumptions to keep valid

`configuredFaultWasObserved()` relies on checkpoints or journals on the fault-injection side. Never return `true` solely because the test called a method named `stallRiskReply`.

`credentialMutationCount()` reads from the authoritative source at the credential-owning service, scoped to the fixture's operation. Counting logs saying "called change password" does not substitute for counting committed mutations.

`replaySameBoundOperation()` keeps the exact operation ID, action, target, and payload. If it generates a new key, the test is not verifying idempotency of the same operation.

`requiredSessionRevocationIsEffective()` checks access with the old session across required nodes, not merely reading a "revocation requested" state.

`closePendingCaseByPolicy()` is an authoritative fixture state transition, such as cancelling the case or expiring authorization per policy. Late allow responses must stay bound to the stale state and never create new authority.

`awaitOutstandingWorkWithinBound()` is a bounded wait backed by evidence that related tasks finished or are held in a valid workflow state. Never replace it with an arbitrary sleep assuming everything finished.

The two tests assume specific contracts. A product might reconcile within the first request's budget instead of returning `PENDING_RECONCILIATION`; adjust assertions to match the contract while preserving the single-mutation requirement.

### Test wall-time limits

Elapsed-time assertions run only after the call returns. They cannot rescue a test that hangs indefinitely because the implementation lacks timeouts.

The execution environment needs bounded watchdogs to terminate and clean up hung tests. Watchdogs protect the test suite; they do not count as valid application timeouts. If a watchdog intervenes, the scenario must report failure or incomplete results, never turning into a safe-recovery pass.

## 12. Late responses, cancellation, and version changes

A Risk service might return allow after the caller timed out. If a callback or completion handler still runs, verify it applies to the right operation and authorization version.

A timeline:

```text
T0: Case R has authorizationVersion = 7.
T1: Send evaluation request for R, version 7.
T2: Caller hits deadline; case remains pending or closes per policy.
T3: An authoritative action revokes version 7.
T4: Allow response for the old request arrives.
T5: Grant write must recheck current state and version.
```

Do not check only `future.isDone()` on the caller. Downstream completion handlers or queued messages can still alter state.

Conditional updates keyed by version, operation ID, and valid state prevent stale results from overwriting newer state. However, that check must happen where authority commits, not solely before waiting on a long network call.

### Cancellation can have two meanings

- The user or caller is no longer waiting for the attempt's response.
- The system executed an authoritative business command to cancel the operation.

The two meanings are different. Closing a browser connection does not automatically revoke an already-accepted, authorized operation; a business cancellation command also does not automatically undo committed credentials.

Tests must specify checkpoints where cancellation still takes effect, post-cancel states, and how already-occurred side effects are handled. If an in-flight committing mutation cannot be cancelled, UIs and status APIs must reflect the actual reconciled outcome.

### Out-of-order responses

A retry can finish before the first attempt. Stale outcomes must not overwrite newer higher-version decisions or return another operation's result to the current user.

Keeping request ID, attempt ID, and operation ID distinct aids correlation. They are correlation data, not proof of authority; service-to-service authentication and binding checks remain necessary.

## 13. Retries, bulkheads, and controlling in-flight work

Timing out and retrying immediately at every layer can turn a slow dependency into a larger traffic spike. One logical recovery operation must have a contract-defined retry budget, including SDK or proxy retries if they can occur.

A useful test sets a small limit, such as two application attempts, and counts actual requests at the test service. If the SDK sends three retries per attempt automatically, total load can differ from what application config suggests.

Before retrying a side-effecting operation:

1. Determine whether idempotency exists at the right boundary.
2. Verify operation authorization and binding remain valid.
3. Recompute remaining deadline and backoff delay.
4. Check whether the previous attempt might already have committed.
5. Choose between retrying the same operation, reconciling, or transitioning to a managed pending state.

Never swap to a new key on timeout to "avoid stale results." Doing so defeats duplicate-execution protection.

### Resources must never be held indefinitely

Monitor in-flight calls, leased connections, queue length, permits, and blocked threads. Compare against baselines and design limits rather than inspecting heap only at test end.

A bulkhead can cap calls to a slow service to prevent exhausting whole-system resources. Tests must prove admission-rejected requests never turn into allow decisions, and other flows in scope still meet defined service levels.

If a circuit breaker is used, test opening thresholds, probe bounds, and recovery behavior. An open breaker represents dependency unavailability, not an identity verification decision.

Intentionally continued background tasks need durable state or clear ownership, proper authorization, and separate deadlines. Do not treat every task running past response as a bug, yet never ignore them merely because the client received a timeout error.

## 14. Public messaging and data protection on failure

A dependency timeout can be reflected via a temporary error or pending status per API contract. Responses must not claim "password unchanged" while commit state is unknown.

For callers authorized to track the operation, messages can direct them to recheck status instead of submitting a fresh operation. Never leave users guessing by retrying passwords repeatedly or opening multiple cases without consistent guidance.

For public initiation endpoints, avoid having existing identifiers time out calling dependencies while nonexistent identifiers return instant success via an easily distinguishable path. Inspect content, status, and timing in the context of anti-enumeration.

Do not force every failure at every moment into one HTTP status. What must be preserved is disclosure matching caller privilege and preventing infrastructure failures from acting as account or token oracles.

### Secret-free telemetry

An internal event might contain:

```text
operationId=<non-bearer identifier>
attemptId=<attempt identifier>
dependency=credential-service
timeoutPhase=response-after-commit-checkpoint
elapsedMs=<observed duration>
knownOutcome=UNKNOWN_TO_CALLER
reconciliationState=PENDING
credentialMutationCount=<fixture count or controlled metric>
```

Never put tokens, new passwords, Authorization headers, cookies, or full request bodies into error messages. Recovery URLs carrying tokens can also leak into access logs or traces.

Do not assume hashing any secret makes it safe to log. For OTPs or small-space secrets, anyone reading logs can brute-force offline. Use record identifiers or proper correlation instead of creating another secret store inside observability systems.

## 15. How to interpret evidence and report outcomes

| Observation | Supported conclusion | What remains unproven |
|---|---|---|
| Caller returns within budget when Risk hangs | Tested call path has finite wait time | Whether remote task stopped or all clients have deadlines |
| Zero grants when mandatory step times out | Tested scenario did not fail-open | Whether all fallback branches are covered |
| Remote commits once, same-operation retry does not increase mutations | Idempotency works at tested cut point and config | Whether all credential types and failovers behave rightly |
| Revocation confirmed on test nodes | Session policy effective within test scope | Whether other caches or out-of-scope nodes remain |
| Stale allow response creates no grant after case closed | State/version guard worked in that case | Whether other completion handlers or races exist |
| Pool returns to acceptable levels after fault removal | Resources recovered under tested load and duration | Whether slow leaks appear over longer outages |

Reports should record build version, dependency, fault-injection checkpoint, timeout policy, logical operations, network attempts, mutations, grants, and session revocation results.

Record separately when the caller timed out and when the final outcome became known. A system may reply fast while taking long to reconcile; both latencies need independent observation.

If authoritative state cannot be read, clearly note missing evidence. Never infer "credential unchanged" merely from missing responses or absent success logs.

For reproducible bugs, describe the causal chain. Example: "Credential service committed at checkpoint P2; orchestrator timed out and sent a new key; a second mutation occurred." That description leads to testing idempotency and workflows rather than just increasing timeouts to turn tests green.

## 16. Practical scenario: password changed but API reports failure

A user supplied valid evidence to change their password. The recovery orchestrator calls the Credential service. The target service commits successfully, yet the response is held until the caller hits its deadline.

The original implementation catches the exception, marks the case failed, and asks the user to re-enter the token. The token was bound to the old operation, so the next attempt fails. A separate support branch generates a new key and sends the mutation again.

There are two issues: the committed outcome was misrepresented, and retries were not tied to the already-authorized operation.

A remediation and verification plan might include:

1. Persist the bound operation before starting remote changes per contract.
2. Ensure the credential service ties mutations and idempotency results consistently.
3. On post-submission timeout, transition to a reconcilable uncertain state.
4. Let authorized recovery subjects query the operation without exposing data to others.
5. Retry or reconcile with the same operation rather than reusing the token to mint new authority.
6. Complete session policies and notifications per actual state.
7. Verify late responses do not overwrite confirmed state.
8. Verify resource bounds and cleanup after fault removal.
9. Run an independent positive control to confirm the normal journey still works.

Tests must prove one mutation per operation, no sessions bypassing policy, and users able to determine accurate outcomes. Increasing timeouts can change error frequency, yet does not solve the fundamental nature of uncertain outcomes in distributed operations.
