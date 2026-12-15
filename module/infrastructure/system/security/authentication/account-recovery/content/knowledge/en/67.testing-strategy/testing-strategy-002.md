# Recovery integration tests

## 1. What must recovery integration tests prove?

**Recovery integration tests** verify that components of the recovery flow coordinate properly at security-sensitive boundaries: HTTP, databases, credential management, tokens, message queues, notifications, and sessions.

In the account recovery module, a token verification function returning `true` does not prove the system is secure. You need to know whether the token is consumed exactly once in a real transaction, whether credentials are changed on the right account, whether outcomes remain correct when two requests run concurrently, and whether post-recovery sessions have the right permissions.

For example, two requests use the same password reset token simultaneously. Unit tests on the verifier might accept both because each read sees the token as unused. Only by passing through a real database and real update mechanism can you observe whether the system blocks the second modification.

A good integration test describes:

1. **Initial conditions:** existing account, evidence, token, request state, and sessions.
2. **Stimulus:** a request or a failure scenario at a specific boundary.
3. **Public outcome:** response appropriate to the caller's permissions.
4. **Persistent state:** records, tokens, and credentials after the transaction finishes.
5. **Side effects:** events, notifications, decision logs, and session permissions.
6. **What must not happen:** out-of-scope changes, premature authorization, data leakage, or duplicate sensitive effects.

This lesson presents testing strategies and examples. Endpoint names, states, and fixtures below are illustrative contracts that must be mapped to the actual system design; they do not claim the repository already has those APIs or utilities.

## 2. Choosing the right integration boundary

Not every test that invokes multiple layers verifies the risk at the boundary of interest.

| Test type | Real components typically used | Primary goal |
|---|---|---|
| Unit test | One small component, dependencies replaced by test doubles | Local rules, mappings, and branching |
| Integration test | A group of components with real protocols, storage, or transactions | Behavior at boundaries such as HTTP–DB, consumer–DB, token–credential |
| Contract test | Two sides or a contract model of an API/event | Structure, semantics, and data compatibility |
| End-to-end test | A broad flow across the application and multiple services | Complete user journey and relevant deployment configuration |

To test race conditions during token consumption, you need a database and concurrency mechanism close to the deployment environment. A repository backed only by a `Map` or a database with different locking semantics can miss the exact bug you are looking for.

To test email provider timeouts, you can use a mock server at the HTTP/SMTP boundary with controllable behavior. You do not need to send to real mailboxes and should not use real users' account details.

If the goal is to test coordination through a broker, test the path through the broker or an environment supporting the exact characteristics under verification. Calling a consumer method directly can be useful, but it does not prove serialization, subscription configuration, acknowledgments, or redelivery work properly.

## 3. Define invariants before writing tests

A list of endpoints is not enough for a test plan. First, identify the safety conditions that must hold whether components succeed, fail, or run concurrently.

### 3.1. Identity and authorization invariants

- A token or evidence for account A does not allow modifying account B.
- A request belonging to tenant A does not affect tenant B's data.
- Evidence for password reset does not automatically allow removing MFA or registering a passkey.
- Knowing `requestId` is not enough to read a recovery record or complete recovery.
- A waiting period expiring does not replace missing identity evidence.
- A restricted session used for recovery does not carry full permissions of a normal login session.

### 3.2. Lifecycle invariants

- A single-use capability produces no further sensitive modifications after being consumed.
- Expired or revoked tokens cannot be used to create a new change.
- Cancelled, denied, or expired requests do not automatically reopen upon receiving stale events.
- Resending notifications does not automatically extend token lifetime or reset waiting periods.
- Stale evaluation results do not overwrite newer security state.

### 3.3. Side-effect invariants

- Never emit a success event for a rolled-back change.
- Infrastructure retries do not create additional credential modifications.
- Notification delivery failures must not turn into skipping verification.
- Never place passwords, OTPs, plaintext tokens, or URLs containing secrets into logs and unnecessary payloads.
- Post-recovery session policy is enforced where access permissions are checked, not merely in a database column.

Invariants must tie to specific policies. For instance, the system might allow returning the same result for an already-completed idempotent request. In that case, "single-use token" must be verified by the number of applied effects and issued grants, rather than assuming every HTTP success response after the first is a vulnerability.

## 4. Designing the test environment

A useful integration test suite typically needs the following components:

```mermaid
flowchart LR
    T[Test runner and fixtures] --> H[Real recovery HTTP API]
    H --> R[Real recovery logic and transactions]
    R --> D[Test database]
    R --> C[Real or sandbox credential service]
    D --> O[Outbox and relay]
    O --> B[Test broker when needed]
    B --> N[Real notification consumer]
    N --> P[Controllable mock provider]
    T --> S[Protected API for session verification]
    T --> Q[Read committed state and processing signals]
```

Not every test needs to start the entire diagram. You can separate HTTP–DB, consumer–DB, and recovery–identity suites, while keeping a few broad flows to check coordination. What matters is not replacing the very component containing the risk with a mock that always returns success.

### Real components vs. test doubles

| Boundary to prove | Appropriate choice | Setup that creates a false sense of security |
|---|---|---|
| Atomic token consumption | Same DB engine and corresponding transaction mechanism | Mock repository returning a predetermined result sequentially |
| Verifying new credential works | Real adapter and credential store in test env, or representative sandbox | Only verifying a password-change method was called |
| Provider protocol failures | Mock server capable of receiving requests, delaying, and dropping connections | Mock throwing an exception without simulating that the remote side may have processed it |
| Event redelivery | Path through broker/consumer with real ACK mechanism when required by goal | Calling consumer method once and concluding deduplication works |
| Post-recovery session permissions | Requests to protected APIs through the real authentication layer | Checking only a `revoked` flag in the DB |
| Recovery record access control | Real HTTP filters, authentication, and authorization | Calling the service directly with a trusted account ID |

Every test environment must isolate data, keys, provider credentials, and delivery destinations from production. Each test should use its own identifier to query the exact effects it created, rather than counting all emails or all records in a shared environment.

## 5. Risk-based test matrix

| Category | Integration scenario | Outcome to observe |
|---|---|---|
| Initiation | Create valid request via HTTP | Record and outbox commit together; response grants no premature access |
| Account enumeration prevention | Inputs with and without existing accounts | Public response matches contract; exposes no internal state |
| Token | Valid, invalid, expired, used, revoked | Only qualifying cases produce sensitive effects |
| Purpose binding | Use password reset token to remove MFA | Rejected; authentication factor unchanged |
| Identity binding | Account A token with account B request | No impact on B and no disclosure of A's data |
| Concurrency | Two completion attempts using the same token | Only one new effect is applied per contract |
| State | Cancel request while processing verification result | Stale decision does not complete the cancelled request |
| Waiting period | Before, at, and after next-evaluation deadline | Other conditions are not bypassed when clock passes deadline |
| Notification | Timeout, duplicate delivery, wrong binding, or expired delivery | Not sent to wrong destination; token lifecycle unchanged on retry |
| Credential | Change authentication factor via authorized flow | Right account, right change type, and right count |
| Session | Old sessions and restricted post-recovery sessions | Actual permissions match revocation and step-up policies |
| Audit | Success, failure, and retry | Properly linked to decisions; exposes no secrets |

Each row may require several small tests. Prioritize cases likely to lead to account takeover or hard to detect with unit tests, rather than inflating test counts with near-identical response variations.

## 6. Testing tokens over HTTP and committed data

A recovery completion scenario should verify inputs, persistent changes, and subsequent access permissions.

```text
Given:
  - account A has test credentials and sessions;
  - record R has met necessary conditions for the operation under test;
  - capability T matches purpose, is unused, and is unexpired.

When:
  - send completion request over HTTP using T and valid replacement data.

Then:
  - response matches contract;
  - exact change is applied to A;
  - capability can no longer produce additional new effects;
  - record state and corresponding events are consistent;
  - sessions follow post-recovery policy;
  - account B and out-of-scope factors remain unchanged.
```

For password reset, do not merely check that the password hash differs, because a hash might change while the credential remains unusable. Verify behavior via the proper authentication path: the old password no longer satisfies the password step, the new password satisfies it, while any remaining MFA requirements are preserved per policy.

For MFA or passkey recovery, verify the exact factor added, replaced, or disabled. Do not treat updating a display label as sufficient. Losing one passkey does not automatically require deleting all remaining passkeys; test outcomes must follow the defined business decision.

Minimum variants include a tampered token, another request's token, wrong purpose, wrong tenant, already consumed, expired, and revoked. For each failure case, verify that no new credential or unexpectedly privileged session appears.

### Do not retrieve tokens via a production backdoor

Fixtures can collect emails from a mock provider or create test data through an adapter that exists only in the test environment. Never add a public endpoint returning tokens just to make testing easier.

If a test directly creates an "evidence sufficient" state, it only tests the latter part of the flow. Another test is needed to verify the actual path that produces that state. Never use fixtures to bypass all verification and then conclude end-to-end recovery is tested.

## 7. Time, waiting periods, and token lifetimes

Time tests should use a controllable time source, such as a `Clock` injected into decision components, instead of waiting several minutes or changing the OS clock.

Identify where time is sourced: the application, database, token service, or verification service. If the application uses a fake clock while SQL still compares against real database time, tests may fail to check the intended condition. Never change the global clock of a shared environment to work around this difference.

### Example timing contract

Suppose the system specifies that a token is only valid when:

```text
now < expiresAt
```

Then you must test these points:

| Decision timestamp | Expectation |
|---|---|
| Immediately before `expiresAt` per storage precision | Can be valid if all other conditions are met |
| Exactly `expiresAt` | No longer valid |
| After `expiresAt` | Invalid |

Precision must match storage. If the database only stores up to milliseconds, using a one-nanosecond delta without checking rounding behavior can cause tests to misread boundaries.

Also test requests that start before the deadline but are delayed before the sensitive mutation step. The contract must define when validity is checked rather than accidentally relying on when the controller reads the clock. For long transactions, understand how the database defines time within a transaction and enforce the chosen rule.

For waiting periods, test before the next evaluation milestone, at the milestone, and after the milestone. After the milestone, a request still missing evidence or already cancelled must still not be allowed to complete. Advancing the clock must never become a way to bypass those conditions.

## 8. Concurrency testing: two requests using the same token

This is a critical integration scenario because both requests can pass the check step before either records the token as used.

A scenario should:

1. Create a dedicated account and record for the test, ensuring the token has authority for the operation under test.
2. Send two requests through the same real HTTP path, using the same token but two different operation keys.
3. Start both requests close together using a synchronization point in the test runner.
4. Wait for both to complete with a finite timeout.
5. Check committed effects, token state, and responses against the API contract.
6. Retry the token with a new operation and verify no further changes occur.

Two different operation keys distinguish reusing the same token from returning the result for the same successful idempotent request. If both requests use the same idempotency key, the test might only prove request deduplication works.

### Java example with JUnit and integration fixture

The example below is a base test class. Projects must provide a subclass implementing `RecoveryFixture`; fixture methods must call HTTP and read committed data in the real environment under test, without replacing services with mocks.

The illustrative contract specifies that two different operations contending for the same token yield one `APPLIED` result and one `TOKEN_REJECTED` result. Each successful credential change increments `credentialRevision` exactly once. If the real API has a different idempotency contract, map outcomes accordingly while still checking invariants on effects.

```java
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

abstract class RecoveryTokenConcurrencyIT {
    protected abstract RecoveryFixture fixture();

    @Test
    void sameTokenCannotApplyTwoCredentialChanges() throws Exception {
        RecoveryFixture fx = fixture();
        Scenario scenario = fx.createReadyScenario();
        Snapshot before = fx.committedSnapshot(scenario);

        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        Callable<Outcome> attempt = () -> {
            UUID operationKey = UUID.randomUUID();
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start barrier timed out");
            }
            return fx.completeOverHttp(scenario, operationKey);
        };

        try {
            var first = pool.submit(attempt);
            var second = pool.submit(attempt);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            List<Outcome> outcomes = List.of(
                    first.get(10, TimeUnit.SECONDS),
                    second.get(10, TimeUnit.SECONDS));

            assertEquals(1L, outcomes.stream()
                    .filter(o -> o == Outcome.APPLIED).count());
            assertEquals(1L, outcomes.stream()
                    .filter(o -> o == Outcome.TOKEN_REJECTED).count());

            Snapshot after = fx.committedSnapshot(scenario);
            assertTrue(after.tokenConsumed());
            assertEquals(before.credentialRevision() + 1,
                    after.credentialRevision());

            assertEquals(Outcome.TOKEN_REJECTED,
                    fx.completeOverHttp(scenario, UUID.randomUUID()));
            assertEquals(after.credentialRevision(),
                    fx.committedSnapshot(scenario).credentialRevision());
        } finally {
            start.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
        }
    }

    enum Outcome { APPLIED, TOKEN_REJECTED }

    record Scenario(UUID requestId) {}

    record Snapshot(long credentialRevision, boolean tokenConsumed) {}

    interface RecoveryFixture {
        Scenario createReadyScenario();
        Outcome completeOverHttp(Scenario scenario, UUID operationKey)
                throws Exception;
        Snapshot committedSnapshot(Scenario scenario);
    }
}
```

The fixture keeps tokens and sensitive data internally per scenario, preventing them from automatically appearing in a record's `toString()` or assertion messages. The fixture must also be safe under concurrent access by two threads; never share an unsuitable stateful connection or HTTP request object.

Timeouts in the example are illustrative operational bounds, not standard performance thresholds. Choose them based on the CI environment and ensure timeouts do not leave hanging tasks continuing to write data after the test has ended.

A client-side synchronization point only increases the chance of overlapping requests. It does not prove two transactions collided at the exact point of contention in the DB. When you need to verify a specific execution schedule, use transaction orchestration tools or an internal test seam to pause at the critical boundary, then observe locks and outcomes. Test seams must never become transaction-control endpoints accessible in production.

Never conclude "no race condition" just because running a loop a few hundred times stayed green. Combine orchestrated scenarios with enforcement mechanisms such as conditional updates, unique constraints, or appropriate transaction locks.

## 9. Testing transactions and mid-step failures

### 9.1. When token and credential live in the same local transaction

Inject controlled failures at points such as:

| Failure point | Expected outcome under atomic model |
|---|---|
| After checking token, before changing credential | No committed credential change |
| After writing credential, before commit | Credential, token state, and record state all roll back |
| After writing outbox event, transaction rolls back | No success event relayed as committed fact |
| After commit, before returning HTTP response | Retry causes no additional effect and can query durable outcome per contract |

The last condition is vital: a client-side timeout does not prove a change was not applied. Tests must simulate a lost response after commit and verify behavior when the client retries.

Do not test rollback merely by throwing an exception before the transaction starts. Fail at a sufficiently late point to verify the exact set of data sharing the commit boundary.

### 9.2. When Recovery Service and Identity Service have separate databases

Never assume a transaction in Recovery Service spans credential changes in another service. Test intermediate states and recovery mechanisms of the actual protocol.

For example, Identity Service changed the password but the response was lost. Recovery Service must reconcile or retry using a stable operation identifier, instead of changing the password again uncontrollably or reopening the token as if no effect occurred.

Outcomes to observe include:

- Credentials are changed only under a valid decision and an identified business operation.
- Requests in a completed or intermediate state have clear recovery mechanisms and do not report success prior to conditions required by the contract.
- Tokens cannot be arbitrarily restored as a fresh grant after credentials have changed.
- Sessions are not over-provisioned while cross-service state remains inconsistent.
- Retries and reconciliation converge to a stable outcome within defined operational limits.

Do not treat "restoring the old password" as a default compensation plan. For credential changes, compensating operations may be infeasible or increase risk; test the recovery protocol the system actually designed.

## 10. Testing queues, outbox, and notifications

### 10.1. Ensuring outbound intent matches business state

One test can create a request over HTTP, read the committed record, and verify the corresponding outbox entry. Another test fails the transaction and verifies no spurious initiation or completion event is emitted.

For relays, test the case where the process sends the event but fails to mark it succeeded. When the same event reappears, the consumer must not re-create business effects. If an external party can receive duplicates, the system must tolerate duplicates; an inbox record alone does not guarantee every provider delivers exactly once.

### 10.2. Controlling mock provider behavior

A test provider should be able to simulate:

- Rejecting before accepting payload.
- Receiving and persisting the request, then closing the connection so the caller does not know the outcome.
- Delaying responses or applying rate limits.
- Sending duplicate, late, out-of-order, or invalidly signed callbacks.
- Reporting that a destination is invalid or no longer permitted.

From these scenarios, test bounded retries, stable deduplication keys, and how undetermined outcomes are recorded. Do not merely assert the adapter was called once, because retrying may itself be the right behavior.

### 10.3. Verifying content and recipients

Notifications must go to policy-approved channels, never switching automatically to a new email entered by the requester. If contact bindings change while a job is pending, the outcome must follow rules for that alert type rather than mechanically picking the latest email.

Verify that tokens and URLs containing secrets are not placed into logs, traces, or widely distributed events. For action links, a GET by an email scanner must not automatically change passwords, remove MFA, or consume a recovery grant in violation of the contract.

Do not send stale notifications claiming "authorized to continue" when the request is already cancelled. Test both while the event is still in the queue and after the message has left the system; the latter requires status pages and instructions resilient to stale notifications, because delivered emails cannot be assumed revocable.

## 11. Testing post-recovery session permissions

A session test should call a protected API using real session credentials. Updating a `revoked = true` column does not prove active authentication nodes or issued access tokens have been affected.

Objects to distinguish:

| Object | What to verify |
|---|---|
| Account's old sessions | Whether access continues per policy after the change |
| Old refresh tokens | Whether rejected, rotated, or restricted per design |
| Issued access tokens | Effective validity matches advertised revocation, introspection, version, or TTL mechanisms |
| Restricted session used for recovery | Only accesses required steps and resources |
| New session after completion | Authentication level and permissions are not elevated beyond achieved evidence |
| Other accounts' sessions | Not unintentionally revoked or altered |

If the design requires immediate access token revocation, test both the real authentication path and propagation to relevant nodes. If the system uses self-contained tokens valid until a bounded TTL expires, tests must reflect that commitment accurately; never infer immediate revocation from refresh token invalidation alone.

A password recovery session might be allowed to set a new password while still being barred from reading sensitive data, adding payment methods, or changing email. Tests should attempt accessing out-of-scope resources before and after each step-up action.

If the browser uses cookies, add CSRF checks for state-changing operations and test session rotation or termination per policy. Knowing a recovery token must not accidentally turn an insufficiently trusted session cookie into a full-privilege session.

## 12. Testing anti-abuse, access control, and sensitive data

### 12.1. Account enumeration prevention

Compare paths for existing accounts, non-existing accounts, ineligible accounts, and rate-limited requests against the public contract. Inspect response bodies, status codes, headers, and internal ID leakage, not just a generic message string.

Do not write tests requiring the processing times of two branches to be strictly equal. Environmental latency adds noise, and one fast run does not prove the absence of timing side channels. You can use repeated measurements and defined thresholds in a controlled environment alongside architecture review; do not treat that as absolute proof against timing attacks.

### 12.2. Properly scoped rate limiting

Verify limits by account or relevant identifier, request source, and organization scope per policy. Multiple IPs should not automatically bypass account-level controls; multiple users sharing one IP should not be affected beyond designed rules.

Ensure internal retries are not counted as a burst of new user requests, and generating many idempotency keys does not bypass business limits. Tests do not need uncontrolled high traffic; configure low test-specific thresholds.

### 12.3. Cross-account and cross-tenant access

Try reading status, adding evidence, cancelling, or completing B's record using A's session or capability. Verify both the response and that B's data did not change. Do not just check for `403` if the service still writes a change before returning the error.

### 12.4. Secrets do not appear in secondary outputs

Use synthetic data with distinctive markers to inspect outputs permitted for collection in the test environment: HTTP responses, logs, traces, outbox payloads, and notifications. Never print real tokens into test reports when assertions fail.

Identify where secrets are permitted to appear, such as payload content sent to a mock provider for the intended recipient. Do not write an assertion banning tokens everywhere if the email channel itself is designed to carry that link. The goal is to prevent leaking onto unintended surfaces or unauthorized scopes.

## 13. Keeping the integration suite stable and diagnosable

### Visible data must be committed data

If a test sends HTTP requests to an application on another thread, a transaction wrapping the test method does not automatically wrap the request's transaction. Uncommitted fixture data may be invisible to the application, while a test-end rollback may fail to clean up data committed by the request.

Fixture setup and cleanup must match real boundaries. Use test-specific tenants, accounts, or IDs and clean up only resources created by that test. Avoid truncating entire tables in environments where other tests run in parallel.

### Bounded waiting for conditions

For asynchronous processing, wait for an observable condition using bounded polling or appropriate synchronization signals. Never use a fixed sleep and assume the queue has finished processing.

Wait conditions must be tight enough: matching `requestId`, matching result type, and matching version. Seeing "some email exists" does not prove this test's email was sent.

Some negative assertions also need to wait until an appropriate endpoint. You cannot prove "no more will be sent" merely by counting immediately after issuing a command while the queue is still processing. Verify the job reached a terminal state, relevant work items were processed, or the contract-allowed window elapsed, then evaluate effects.

### Timeouts and meaningful failure traces

When a test times out, report non-sensitive identifiers, record state, outbox state, and the pending step. Avoid dumping the entire database or email contents containing secrets.

Do not automatically rerun every failing test to mask flakiness. Distinguish failures caused by wrong synchronization assumptions, shared data, incomplete cleanup, clock differences, and genuine product bugs. Concurrency and fault tests must release latches, stop workers, and finish transactions even when assertions fail.

## 14. Selecting test suites and completion criteria

Suites can be organized by cost and risk:

- An HTTP–DB suite running frequently to verify access control, tokens, transactions, and state.
- A concurrency and fault-injection suite verifying invariants hard to observe in normal flows.
- A broker, mock-provider, and session suite verifying cross-boundary coordination.
- A few broad journeys confirming components are configured to work together.

For each change, select affected groups based on actual boundaries. Modifying token consumption requires testing transactions and concurrency; modifying email adapters requires testing protocol errors, retries, and data protection; modifying session policies requires testing access with real sessions.

A recovery flow passes integration criteria when valid cases reach defined outcomes, invalid cases create no out-of-scope grants or changes, and inter-component failures do not break security invariants. Test reports should state which boundaries used real components and which remained simulated, so results are interpreted with accurate verification confidence.
