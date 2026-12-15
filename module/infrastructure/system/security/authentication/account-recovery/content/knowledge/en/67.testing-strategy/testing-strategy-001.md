# Recovery unit tests

## 1. What should unit tests protect in the recovery flow?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, account recovery helps users regain access when they lose a password, MFA, passkey, or authentication device. It is also a path an attacker might try to exploit to replace credentials without knowing the current login secret.

A unit test verifies a unit of behavior under controlled inputs and dependencies. That unit can be a token lifetime policy, a recovery authorization decider, a state machine, or an application service using mocked or stubbed dependency ports. It does not necessarily correspond to a single Java method.

A good unit test must answer a clear business question, such as:

> When a recovery grant has expired at the exact time of the request, does the system reject the password change and leave the account state unchanged?

This question is stronger than merely verifying that `repository.findById()` was called once. An implementation can still invoke all the expected methods while modifying the wrong account, accepting an expired token, or marking completion too early.

The goal is to protect security invariants: conditions that must always hold regardless of which branch a user takes. Unit tests provide fast feedback on logic; guarantees involving real databases, networks, brokers, and session systems need to be verified at other appropriate layers.

## 2. Choosing test boundaries

| Unit | Example behavior to test | Dependencies to control |
| --- | --- | --- |
| Lifetime policy | Grant expires at or after the specified deadline | Server-side clock |
| Binding policy | Account A's token cannot be used for B | Account, tenant, and action fixtures |
| Evidence policy | Email control alone is insufficient to replace MFA under the policy under test | Verification results and baseline requirements |
| State machine | A cancelled transaction cannot return to an authorized state | State, version, event type |
| Recovery orchestrator | Risk timeout leads to waiting or rejection per contract | Risk port, state store, authorization grant port |
| Event handler | Stale events do not grant additional authority | Mocked inbox store, evidence, transaction state |
| Session policy | Selects the right revocation request scope after the corresponding recovery type | Incident type and credential change outcome |

Separating decision logic from infrastructure calls lets unit tests focus on rules. For example, a `RecoveryAuthorizationPolicy` can receive loaded state and return a decision; the application service is responsible for fetching data, invoking the policy, and then performing conditional operations.

However, do not split things so finely that every test only verifies a single assignment. A useful boundary is where a behavior can be described independently and has clear consequences when wrong.

## 3. Write invariants before writing test cases

Suppose the system has a short-lived recovery grant allowing a password reset or MFA replacement. The invariants below are a starting point, not a mandatory policy for every product.

| Invariant | Example of a violating request | Outcome to observe |
| --- | --- | --- |
| Correct subject | Using account A's grant for B | Rejected; neither A nor B is modified |
| Correct tenant | Matching account ID but different tenant | Rejected; no cross-tenant impact |
| Correct purpose | Using a password reset grant to replace MFA | Out-of-scope action rejected |
| Still valid | Time of use equals expiration timestamp | Rejected according to the chosen boundary convention |
| Unconsumed | Reusing an already-used grant | Produces no further effective changes |
| Sufficient evidence | Risk evaluates favorably but baseline evidence is missing | No grant issued or no credential changed |
| Valid state | Completing a cancelled transaction | Terminal state preserved |
| Valid version | Account underwent security changes after evaluation | Stale result is not used for execution |
| Rejection causes no unauthorized changes | Wrong code or inappropriate evidence | Account credentials and permissions are not expanded |

A rejected request may still increment attempt counters, write audit logs, or emit alerts per policy. Therefore, "no impact" must be stated precisely: do not change credentials or grant unintended permissions, while still allowing defined protective side effects.

From each invariant, create at least one valid case, one violating case, and meaningful boundary points. The valid case ensures the system still helps the account owner; the remaining cases ensure it rejects under the right conditions.

## 4. State model as the basis for test design

An illustrative flow might consist of the following states:

```mermaid
stateDiagram-v2
    [*] --> AwaitingEvidence
    AwaitingEvidence --> EvidenceVerified: Evidence accepted
    EvidenceVerified --> AwaitingReview: Policy requires review
    EvidenceVerified --> Authorized: All conditions met
    AwaitingReview --> Authorized: Review approved with proper authority
    Authorized --> Completed: Change executed validly
    AwaitingEvidence --> Cancelled: Cancelled
    EvidenceVerified --> Cancelled: Cancelled
    Authorized --> Expired: Grant expired
    Completed --> [*]
    Cancelled --> [*]
    Expired --> [*]
```

Do not use the diagram merely as a list of names to boost coverage. Use it to determine which state transitions are allowed and which transitions must be blocked.

For example, you can test that a valid `VerificationPassed` moves a transaction from `AwaitingEvidence` to `EvidenceVerified`, but does not jump straight to `Completed`. A similar event arriving after `Cancelled` must preserve the cancelled state.

In particular, distinguish three outcomes:

- Evidence has been checked successfully.
- The transaction is authorized to perform a change.
- The change and remaining mandatory steps have completed.

Collapsing all three into a single `success` flag makes it hard for tests to detect premature authorization or premature completion notifications.

## 5. Designing understandable and stable test data

### 5.1. Valid fixture first, then change one condition intentionally

A baseline fixture might describe account `account-a`, tenant `tenant-1`, an open transaction, and a valid, unused password reset grant. A "wrong tenant" test changes only the request's tenant, keeping all remaining conditions valid.

If a test simultaneously uses the wrong token, wrong tenant, and wrong action, it only proves that one of those conditions causes the system to reject. It does not prove that all three checks exist.

Name fixtures after their business role, such as `validPasswordResetGrant` or `cancelledRecoveryAttempt`. Avoid names like `data1` and `setup2`, which force readers to open multiple helper functions to understand why a test failed.

Builders also need clear defaults. Do not grant administrative privileges to everything or automatically generate the strongest evidence just to make tests pass; such defaults easily mask gaps in baseline requirement checks.

### 5.2. Do not use real data

Account IDs, emails, phone numbers, and verification records in tests should be synthetic data. Never copy production tokens, identity document photos, cookies, or real user information into fixtures or assertion messages.

A test-only token string can be fixed for controllability. That does not permit configuring the production token generator to be deterministic. Tests must maintain a clear boundary between fake data and real runtime configuration.

### 5.3. Control volatile dependencies

Dependencies such as time, Risk results, code generators, and repository state should be injected via interfaces or appropriate objects. That way, tests can precisely set conditions such as "one second remaining", "already used", or "Risk source timed out".

Do not use `Thread.sleep()` to wait for a token to expire in unit tests. That is both slow and dependent on machine scheduling. Similarly, avoid using the network, real email, or a shared database for tests meant to be isolated unit tests.

## 6. Testing expiration using a controllable clock

Suppose the contract specifies that a grant is usable when `now < expiresAt`; at exactly `expiresAt`, it is expired. The points to test are before the deadline, at the exact deadline, and after the deadline.

The following Java example illustrates a simplified lifetime policy and tests using only the standard library. The entire example can be saved in a file named `GrantLifetimePolicyUnitTest.java` for practice. It is not a complete recovery system implementation and does not require a testing framework to express assertions.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class GrantLifetimePolicyUnitTest {
    enum Decision {
        ACTIVE, EXPIRED, ALREADY_USED
    }

    static final class GrantLifetimePolicy {
        private final Clock clock;

        GrantLifetimePolicy(Clock clock) {
            this.clock = clock;
        }

        Decision evaluate(Instant expiresAt, boolean consumed) {
            if (consumed) {
                return Decision.ALREADY_USED;
            }
            if (!clock.instant().isBefore(expiresAt)) {
                return Decision.EXPIRED;
            }
            return Decision.ACTIVE;
        }
    }

    private static final Instant DEADLINE =
            Instant.parse("2026-11-24T03:05:00Z");

    public static void main(String[] args) {
        remainsActiveImmediatelyBeforeDeadline();
        expiresExactlyAtDeadline();
        remainsExpiredAfterDeadline();
        rejectsConsumedGrantEvenBeforeDeadline();
    }

    static void remainsActiveImmediatelyBeforeDeadline() {
        expect(Decision.ACTIVE, evaluateAt(DEADLINE.minusSeconds(1), false),
                "Unused grant should remain active before its deadline");
    }

    static void expiresExactlyAtDeadline() {
        expect(Decision.EXPIRED, evaluateAt(DEADLINE, false),
                "Grant should expire exactly at its deadline");
    }

    static void remainsExpiredAfterDeadline() {
        expect(Decision.EXPIRED, evaluateAt(DEADLINE.plusSeconds(1), false),
                "Grant should remain expired after its deadline");
    }

    static void rejectsConsumedGrantEvenBeforeDeadline() {
        expect(Decision.ALREADY_USED,
                evaluateAt(DEADLINE.minusSeconds(1), true),
                "Consumed grant must not become usable again");
    }

    private static Decision evaluateAt(Instant now, boolean consumed) {
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        GrantLifetimePolicy policy = new GrantLifetimePolicy(clock);
        return policy.evaluate(DEADLINE, consumed);
    }

    private static void expect(Decision expected, Decision actual,
                               String message) {
        if (expected != actual) {
            throw new AssertionError(message + ": expected=" + expected
                    + ", actual=" + actual);
        }
    }
}
```

Expected values in tests are chosen from the timing contract, not recomputed using the same `isBefore()` expression as the code under test. If the expected value copies the implementation logic, both could be wrong together while the test stays green.

The example uses a one-second offset for readability. In a real system, add boundaries matching the actual precision of the stored data, such as milliseconds if storage only retains millisecond precision. A unit test using nanoseconds does not prove the database preserves that precision.

If the product allows a grace window or tolerance, make it an explicit rule and test both sides of that tolerance window. Never silently add buffer time in tests to dodge boundary bugs.

## 7. Testing tokens, one-time codes, and grant binding

### 7.1. A token is not merely "valid" or "invalid"

An input matrix for a recovery grant might look like this:

| Scenario | Business expectation |
| --- | --- |
| Grant matches account, tenant, action, unexpired, unused | Allowed to proceed if remaining conditions also pass |
| Token not found or fails verification value match | No grant issued and no credential changed |
| Token belongs to a different account | Rejected; wrong account is not updated |
| Token belongs to a different tenant | Rejected across tenants |
| `RESET_PASSWORD` grant invokes `REPLACE_MFA` operation | Out-of-scope action rejected |
| Grant already used or revoked | No further changes performed |
| Account security version has incremented | Do not execute based on stale state |
| Change payload differs from bound payload | Do not expand grant to a new request |

Do not assert only on error codes. For rejection branches, verify that credential state, active grant counts, and sensitive mutations all preserve their invariants.

### 7.2. Sequential single-use vs. concurrent single-use

A unit test can verify the sequence: first attempt is valid, the grant is marked consumed in the model, and the second attempt is rejected. This test is useful for logic and does not require multithreading.

However, it does not prove that two concurrent requests across two instances will allow only one to succeed. An in-memory fake repository backed by a single object can accidentally serialize all operations, hiding transaction or conditional-update bugs in a real database.

At the unit layer, test the contract required by the application service, such as `consumeIfActive(expectedVersion)` returning `CONSUMED` or `CONFLICT`. When `CONFLICT` is returned, the system must not change credentials. At the integration layer, verify that consumption and credential replacement have an appropriate atomic boundary on real infrastructure.

If grant consumption and credential replacement live in two separate services, a fake repository cannot be treated as proof of a cross-service transaction. You need an idempotency model, intermediate states, and corresponding recovery mechanisms, tested at the appropriate layers.

### 7.3. Bounded input normalization

Allowing code pasting and stripping defined separators can improve usability. Unit tests should verify the exact normalization scope: which whitespace is allowed, whether codes are case-sensitive, and how unexpected characters are rejected.

Do not write tests encouraging stripping all non-digit characters to "rescue" input. That approach can turn an invalid string into a different piece of evidence. The format contract must dictate normalization, not ad-hoc string manipulation convenience.

## 8. Testing evidence and risk evaluation

### 8.1. One passing check is not enough for every action

Unit tests for the authorization policy should accept verification results carrying type, scope, timestamp, and trusted source according to the internal model. Create explicit cases:

- Control of the registered email is sufficient for an allowed step, but insufficient to replace MFA under the policy under test.
- A valid backup code belongs to the right transaction, but must not be counted twice as two independent pieces of evidence.
- Evidence was verified successfully, but is past its validity window at authorization time.
- A new email declared by the requester has no authoritative link to the existing account.
- The client sends a `verified=true` flag itself without any result from an accepted source.

When an application service unit test mocks a verifier to return `PASSED`, the test only checks how the service uses that result. It does not prove the verifier actually validates signatures, OTPs, or authenticators properly. Verification algorithms and adapters need dedicated tests with valid inputs, invalid inputs, and appropriate cryptographic libraries.

### 8.2. Low risk does not replace baseline evidence

| Mocked Risk result | Baseline evidence | Expectation |
| --- | --- | --- |
| No additional conditions required | Sufficient | Can proceed to check remaining execution conditions |
| No additional conditions required | Missing | Do not issue recovery grant |
| Additional evidence required | Meets only baseline requirements | Keep waiting state; do not change credentials |
| Review required | Self-service steps sufficient | Wait for authorized review process |
| Transaction denied | Any | Do not proceed with transaction per policy |
| Timeout or inconclusive | Any | Enter the degradation policy for the specific action |

Timeout tests should simulate an error at the Risk port or an explicit inconclusive outcome. Never let a fake default to returning `LOW` when unconfigured, as that can cause every test to skip failure paths.

Beyond the outcome, test freshness and scope of the evaluation: same account but different action, same action but different transaction, or a still-valid result whose security version has changed must all be handled per contract.

## 9. Testing orchestration, side effects, and step-by-step failures

An application service typically has to persist state, change credentials, request session revocation, emit events, and send notifications. Unit tests need to look at the business effects of those steps.

### 9.1. Choosing the right test double

| Test double | How to use | What to avoid |
| --- | --- | --- |
| Stub | Returns predefined Risk results, time, or state | Defaulting to allowing all requests when unconfigured |
| Fake | Stateful in-memory store simulating conditional operations | Assuming a fake proves real database transactions, locks, or consistency |
| Mock or spy | Observes meaningful interactions, such as not calling credential change when grant is invalid | Asserting every method call detail, making internal refactors break tests without behavior changes |

You do not need to pick only one type for the entire project. A single test can use a fake to observe final state and a spy to confirm the notification port does not receive secrets.

### 9.2. Given–When–Then test pattern

```text
Given:
    transaction is awaiting password reset completion
    valid grant and sufficient evidence
    state store returns CONFLICT when locking the expected version

When:
    application service processes the completion request

Then:
    request is not reported as completed
    no credential change occurs violating the state-locking contract
    no RecoveryCompleted event is emitted
    information needed to handle the conflict is recorded per policy
```

Tests must match the actual architecture. If credentials are updated in a local transaction and rolled back, a unit test with a fake does not prove rollback. In that case, test orchestration behavior in unit tests and test rollback with integration tests.

### 9.3. Intentional failure matrix

| Simulated failure point | What to verify in unit tests |
| --- | --- |
| Failed to load trusted state | Do not proceed with data assumed to be valid |
| Verifier rejects evidence | No grant issued; counters and audit follow policy |
| Grant already consumed by prior request | No additional changes or new grants created |
| Credential change fails before taking effect per contract | Do not report success or emit a false completion event |
| Session handling request fails after credential change | Enter appropriate recovery state; do not claim sessions were revoked |
| Recording notification intent fails within a mandatory transaction domain | Do not treat notification as guaranteed if no corresponding record exists |
| Response to client lost after a committed change | Retries are handled idempotently without duplicating changes |

Do not simulate a post-commit failure as if no effect ever occurred. For example, a timeout calling the Credential service may mean an unknown outcome, not certainty that the credential did not change. Return contracts and query or retry mechanisms must reflect this distinction.

## 10. Testing sessions and events without confusing assurance scope

### 10.1. Post-recovery session policy

Unit tests can verify that the incident type requests revocation of the appropriate sessions or refresh tokens, that the request specifies the right account, and that the flow does not declare completion while mandatory steps remain pending.

However, asserting "`revokeSessions()` was called" does not prove old access tokens are rejected across all services. That requires system testing with real session enforcement components.

If an account security version is used, unit tests should check how the expected version is selected and how conflicts are handled. Adapter and system tests confirm that session-accepting endpoints read or enforce the version correctly.

### 10.2. Verification passed events

For a handler receiving `VerificationPassed`, valuable unit test cases include:

- Matching subject, transaction, and verification round attaches the result once.
- Redelivering the same event produces no further progress.
- Two different event IDs pointing to the same evidence are not counted as two pieces of evidence.
- Events from an old round, expired evidence, or cancelled transaction do not reopen the flow.
- A verification result alone does not move the transaction to credential-change completed.
- An event with an unrecognized scope or type is not treated as the strongest evidence.

Unit tests using a fake inbox only test deduplication logic. Writing to the inbox and updating state in the same transaction, real redelivery handling, and broker behavior must be tested with appropriate infrastructure.

## 11. Anti-abuse and information leakage cases

### 11.1. Attempt limits must not vanish when switching paths

Test cases where a requester switches methods, creates resend requests, or changes IP after failed attempts. Per policy, these actions must not automatically clear the relevant attempt budget.

Counter models must state their scope clearly: account, tenant, transaction, access source, or action type. Do not use a bare account ID if the same ID can appear across multiple tenants.

At the unit level, a controllable clock helps test attempt-window resets and boundary points. Atomicity of distributed counters and effectiveness across multiple instances belong to integration or system tests.

Tests must also consider the possibility of outsiders abusing recovery requests to lock out the account owner. Do not assume every failed attempt must permanently lock the account; behavior must follow the defined policy.

### 11.2. Neutral messages and controlled errors

Unit tests can check that existing and non-existing identifiers map to the public response structure per policy, without accidentally returning full email addresses, phone numbers, registered factor names, or sensitive internal reasons.

That does not prove the system resists account enumeration via timing, HTTP status codes, redirects, or infrastructure differences. Do not assert that two unit calls must take equal wall-clock time; such measurements are both noisy and unrepresentative of real network paths.

### 11.3. Secrets do not appear in side effects

For controlled audit, event, or telemetry ports, verify that payloads do not contain plaintext tokens, OTPs, passwords, or unnecessary identity documents. Focus on the structured data actually crossing the boundary, not just searching for a string in a single log message.

Unit tests can only observe ports modeled into the unit. Access log, proxy, APM, and URL leakage configurations must be evaluated at the corresponding deployment layer.

## 12. Assertion quality, coverage, and fault detection capability

A test should fail when a business rule is broken, not merely when an implementation detail changes. Valuable assertions cover decisions, final states, issued grants, affected subjects, and prohibited sensitive side effects.

Avoid computing expected values by calling the tested function itself or copying its algorithm into a test helper. For state transition sequences, you can build a small independent model from the specification and compare invariants after each step.

Line and branch coverage help locate unexecuted code, but do not prove assertions are strong enough. A test traversing a rejection branch without checking credentials can still miss an unauthorized change occurring before the error is returned.

You can evaluate test strength using small intentional fault mutations in a test environment, such as:

- Changing the expiration condition from `now >= expiresAt` to `now > expiresAt`.
- Removing the tenant or action check.
- Accepting an already-consumed grant.
- Mapping a Risk timeout to allow.
- Letting a success event reopen a cancelled transaction.

If tests remain green after such a mutation, review whether tests check the corresponding invariant. Injecting faults to evaluate tests must stay within a controlled testing scope; never alter production behavior just to make an existing test suite pass.

For token generators, checking length, character set, or a few non-duplicate samples can catch coarse formatting bugs. They do not prove entropy or cryptographic security. Rely on cryptographic random sources and reviewed design, together with appropriate adapter tests.

## 13. Division of responsibilities across test layers

| What needs to be proven | What unit tests contribute | Where else to verify |
| --- | --- | --- |
| Token expires at the exact boundary | Time logic with a fixed clock | Storage precision and data conversion |
| One grant produces only one change | Single-use logic and conflict handling | Real transactions, locks, or conditional updates |
| Credential change and outbox are consistent | Write intents per contract | Real commits, rollbacks, constraints, and data errors |
| Two services understand the same payload | Local mapping rules | Contract tests and schema compatibility |
| Old sessions are revoked | Choosing the right policy, handling error outcomes | Integration or end-to-end with session validation components |
| Accounts cannot be enumerated | Messages and response mapping | API, timing, and full processing path behavior |
| Users can complete the flow | Decisions and states for the right path | Browser, assistive technologies, email, and relevant devices |

This division helps interpret a green unit test suite accurately. When unit tests pass, the reasonable conclusion is that logic has been verified under modeled conditions; not that the entire distributed flow has been proven secure.

## 14. Organizing the test suite by behavior

Group tests by policy, state transitions, and orchestration. Test names should state the condition and outcome clearly, such as `rejectsMfaReplacementUsingPasswordResetGrant`, `doesNotAuthorizeWhenRiskIsLowButEvidenceIsMissing`, or `doesNotReopenCancelledAttemptOnLateVerification`.

Parameterized test tables work well for multiple boundary values or a single binding rule. Each row should still indicate its business meaning; avoid giant tables mixing unrelated rules that make failures hard to diagnose.

Keep each test setting up its own state. Never require test B to run after test A to obtain an already-used token. Never share a mutable clock or fake repository without explicitly resetting it between tests.

When a test is flaky, look for sources of randomness, time, shared state, or environment dependencies. Increasing retry counts does not fix a test that checks non-deterministic conditions.

For new passwords, avoid asserting against a fixed hash string if the hashing mechanism uses a random salt. In orchestration unit tests, use a controlled hashing port; in cryptographic component tests, verify that the right password is accepted and a wrong password is rejected using the appropriate verification mechanism. Do not alter real security configuration to force deterministic hashes for tests.

## 15. Practical exercise

Design a unit test suite for replacing MFA when a phone is lost. Assume the user already has one verification result, but you still need to consider baseline evidence requirements, Risk, grant lifetime, transaction state, and account security version.

Build a matrix with one valid case and cases for wrong account, wrong tenant, wrong action, exact expiration deadline, already consumed, Risk timeout, cancelled transaction, and changed account state. For each row, state the expected decision, final state, and sensitive side effects that must not occur.

Then add two retry scenarios: lost response after a committed change and a verification event arriving again after transaction completion. Specify which parts are proven by unit tests and which require contract, integration, or end-to-end tests on real infrastructure.
