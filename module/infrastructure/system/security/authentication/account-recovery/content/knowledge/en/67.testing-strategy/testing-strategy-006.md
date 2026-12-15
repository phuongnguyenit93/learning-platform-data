# Recovery regression suite

## 1. Purpose of the regression suite

A UI notification fix can inadvertently leak account existence. A query optimization can accidentally drop the unused-token condition. A change in a support portal can allow staff to reset MFA when a case has only just been opened. These bugs rarely appear in the "receive email, click link, set new password" scenario.

A recovery regression suite is a repeatable test suite executed to detect unintended regressions in previously safe behavior. Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the suite must track password recovery, lost MFA, lost passkeys, lost authentication devices, and subsequent impacts on sessions. The goal is preserving account owners' ability to regain access while preventing others from using recovery paths to take over accounts.

This lesson focuses on designing, organizing, and maintaining the suite. The examples below are reference designs for a hypothetical system; endpoints, deadlines, status codes, and table names must be adapted to the product's actual contract.

After this lesson, learners should be able to:

- Translate recovery policies into testable invariants.
- Build a test catalog organized by risk rather than solely by screen.
- Simultaneously verify API outcomes, persistent data, access permissions, and side effects.
- Reproduce timing bugs, replays, concurrency races, and dependency failures in a controlled way.
- Partition the suite for fast feedback while keeping critical safety gates.
- Add regression tests from incidents without tying the suite to random data or wall-clock time.

A green run does not prove the system is unhackable. It provides evidence that modeled scenarios and invariants still hold under the tested configuration.

## 2. Establish the contract before writing assertions

Tests need an oracle: an independent rule for determining the right outcome. If the oracle is merely "whatever the current function returns gets saved as expected", the suite can freeze existing bugs in place.

For example, a hypothetical product publishes this policy:

| Decision | Illustrative policy | What the suite must prove |
|---|---|---|
| Password reset initiation | Uniform public response for existing and non-existing accounts | No existence leakage via body, headers, or response shape |
| Token lifetime | Valid when evaluation time is strictly less than `expiresAt` | Rejected immediately at `expiresAt` |
| Token scope | Bound to account, tenant, purpose, and recovery transaction | Context cannot be swapped to use for another operation |
| Reset completion | Replace credential and consume reset grant in one consistent transaction | No new credential exists while token remains reusable |
| Post password reset | User logs in again through normal flow | Reset token never implicitly grants a full-privilege session |
| MFA recovery | Requires evidence matching account assurance policy | Password reset email alone does not grant MFA removal |
| Recovery cancellation | Blocks incomplete steps of cancelled transaction | Slow workers or stale callbacks cannot revive the transaction |
| Session revocation | Has specified validity window and corresponding enforcement | Old sessions lose access to protected resources within that limit |

This is an illustrative policy, not a mandatory set of values for every system. For instance, a product may invalidate all prior tokens on resend, or allow multiple tokens to coexist briefly. The suite must test the approved choice, especially its behavior under two concurrent requests.

Foundational recommendations such as uniform public responses and time-limited, single-use tokens are presented in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). The matrices, case IDs, and suite structure in this lesson are design proposals derived from a hypothetical system's security goals, not a test catalog mandated by OWASP.

### 2.1. Core invariants

You can start with six invariants:

1. Without sufficient evidence, credentials must not be changed nor permissions elevated.
2. Evidence must not be used outside its bound account, tenant, purpose, and transaction.
3. A single-use grant must not produce two successful credential changes.
4. Once completed or cancelled, late-arriving tasks must not reopen terminated authority.
5. Recovery must not silently downgrade an account's authentication requirements.
6. A change reported as succeeded must have durable data and security effects matching the contract.

The third invariant concerns the count of effective state transitions, not merely the count of HTTP 200 responses. Idempotency mechanisms may return the previous success result when a client resends the identical request; that is valid if only one business change occurred.

### 2.2. Specify every timing boundary

Do not lump everything into "timeout". The system may have:

- Token or challenge lifetimes.
- Identity verification record lifetimes.
- Waiting periods before factor replacement is permitted.
- Rate-limit windows.
- Allowed session revocation propagation latency.
- Notification wait deadlines in asynchronous tests.

Each milestone needs its own time source, acceptance boundary, and observation condition. If the application uses database time to consume tokens, swapping only `Clock` in the service is insufficient to test the real boundary.

## 3. Test state sequences, not just individual endpoints

A generalized recovery flow can be modeled as follows:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_PENDING
    PROOF_PENDING --> PROOF_ACCEPTED: evidence meets requirements
    PROOF_ACCEPTED --> REBIND_ALLOWED: policy conditions met
    REBIND_ALLOWED --> COMPLETED: update credentials
    REQUESTED --> CANCELLED: cancel
    PROOF_PENDING --> CANCELLED: cancel
    PROOF_ACCEPTED --> CANCELLED: cancel
    REBIND_ALLOWED --> CANCELLED: cancel
    PROOF_PENDING --> EXPIRED: expired
    PROOF_ACCEPTED --> EXPIRED: expired
    REBIND_ALLOWED --> EXPIRED: expired
    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

A simple password reset flow may collapse some states. Support-assisted or factor-recovery flows may add manual review and waiting-period states. What must be preserved is that permission for each step derives from server state and still-valid evidence, not merely from whichever button appears in the UI.

Each state transition needs valid-path tests, missing-condition tests, and repeat tests. For MFA replacement, the suite must try calling the endpoint directly while the record is still in `PROOF_PENDING`; for cancelled records, test both direct API calls and late verification callbacks.

An often-missed case:

~~~text
1. Create record R for account A.
2. Accept evidence for R.
3. User cancels R.
4. Background job created before step 3 continues running.
5. That job requests unlocking new factor enrollment authority.
~~~

Expected outcome is that no new grant is issued. The suite must read persistent state and attempt to use the factor enrollment grant, because a recorded "cancelled" event alone does not guarantee step 5 is actually blocked.

## 4. Risk-based regression catalog

A good catalog links every case to its risk, contract, and execution layer. The IDs below are illustrative for maintaining traceability.

| ID | Scenario | Outcome or invariant to verify | Priority layer |
|---|---|---|---|
| REC-001 | Valid password reset | Right account updated, token consumed, re-login succeeds | Integration + E2E |
| REC-002 | Non-existing email | Public response matches contract; no record created for another account | API |
| REC-003 | Expired token | Credentials unchanged and no session issued | Domain + database |
| REC-004 | Exact expiration timestamp | Enforces exact specified time boundary | Domain + database |
| REC-005 | Reuse consumed token | No second credential change created | Database |
| REC-006 | Account A token with request for B | Rejected; both A and B maintain proper state | API + database |
| REC-007 | Tenant A token used in tenant B | No cross-tenant reads or mutations | Integration |
| REC-008 | Password reset token used to reset MFA | Rejected for wrong purpose | Domain + API |
| REC-009 | Resend link | Old and new tokens obey supersession policy | Integration |
| REC-010 | Two completion requests with same token | At most one credential-changing state transition | Database |
| REC-011 | Client retry after lost response | Effects not duplicated and retry outcome is clear | Integration |
| REC-012 | Repeated request bursts | Anti-abuse limits active; plain reset requests do not lock login | API |
| REC-013 | Multiple wrong codes | Attempt budget decremented properly and not reset by switching nodes | Integration |
| REC-014 | Lost MFA while password known | Password alone insufficient if policy requires more evidence | API + E2E |
| REC-015 | Already-used recovery code | Cannot be reused, including concurrently | Database |
| REC-016 | Lost passkey | New credential registered only after authorized recovery step | Integration + E2E |
| REC-017 | Old session after recovery | Requests to protected resources rejected per revocation contract | Integration |
| REC-018 | Old refresh token | Cannot re-mint sessions bypassing revocation decision | Integration |
| REC-019 | Cancel during waiting period | Credentials unchanged when stale job wakes up | Integration |
| REC-020 | Verifier timeout | Does not auto-elevate trust or skip evidence | Contract + integration |
| REC-021 | Mail provider error or slow send | Consistent state and retries; no fabricated delivery status | Integration |
| REC-022 | Support agent lacks authority | Cannot approve or modify factors out of scope | API |
| REC-023 | Post-completion notification/audit | Event has right IDs and contains no secrets | Integration |
| REC-024 | Untrusted URL, redirect, or host | Never sends token to caller-chosen arbitrary destination | API + browser |
| REC-025 | GET by email scanner | Does not change credentials or complete recovery merely by opening link | Browser + API |
| REC-026 | Deploy new version with existing records | Does not break bindings or reopen closed authority | Migration integration |

You do not need every combination of every dimension. Keep direct tests for critical invariants, then pick additional combinations based on shared code paths, recent changes, and incident history.

For instance, combining "different tenant + used token + different language" is usually less valuable than "two tenants sharing an email + first tenant's token + endpoint deriving tenant from host". The latter targets how accounts are actually resolved.

## 5. Repeatable fixtures and test data

### 5.1. Build a few clear personas

The dataset should include password-only accounts, MFA-enabled accounts, passkey-only accounts, multi-factor accounts, and accounts with active sessions across multiple devices. Add two tenants sharing identical email addresses to catch queries missing tenant filters.

An illustrative fixture:

~~~yaml
caseId: REC-017
policyVersion: recovery-policy-v3
account:
  reference: account-a
  tenant: tenant-a
  assurance: mfa-required
  factors:
    - password
    - totp
sessions:
  - reference: browser-before-recovery
  - reference: mobile-before-recovery
recovery:
  purpose: PASSWORD_RESET
  issuedAt: 2030-01-01T00:00:00Z
  expiresAt: 2030-01-01T00:15:00Z
expected:
  passwordChanges: 1
  mfaStillRequired: true
  oldSessionsUsableAfterDeadline: false
~~~

Dates and lifetimes in the fixture are merely fixed values for test reproducibility. Never interpret 15 minutes as an appropriate lifetime for every recovery form.

Fixture data contains no real accounts, real personal emails, production TOTP seeds, or real passkey keys. Test emails can use example domains such as `example.test` and be captured in the test environment's mail sink.

### 5.2. Create data through the right layer

Integration tests for tokens should issue tokens via real APIs or services to exercise the actual token-creation and storage path. Parser tests can use dummy strings. Expired-token tests can control clocks instead of waiting in real time.

When a record must be placed into a rare state for migration testing, you can seed the database directly via controlled fixtures. Document clearly which steps the test skips; never treat that fixture as proof for the entire token issuance flow.

Each test should have its own account, transaction, cache namespace, and idempotency identifiers. Database rollback alone does not necessarily clean up message queues, caches, or requests already sent to a provider stub.

### 5.3. Distinguish randomness control from cryptographic verification

Use controllable token generators in unit tests to create readable cases. However, that does not verify production tokens are generated from an appropriate random source.

The suite needs a separate check on production wiring: issuance paths use the intended token generator, secrets stay out of logs, and stored data follows design. Never write an assertion "all tokens across 100 samples are distinct so it is secure"; small sample counts do not prove entropy or cryptographic quality.

## 6. Structuring the suite by layer

| Layer | Primary checks | Real dependencies to keep |
|---|---|---|
| Domain/unit | Purpose, state machine, time boundaries, policy conditions | Business logic |
| Component/API | Request mapping, tenant resolution, caller authorization, public responses | Routing and middleware under test |
| Database integration | Atomic consumption, transactions, unique constraints, migrations | Target engine and transactional behavior |
| Provider contract | Timeouts, error codes, callback schemas, callback authentication | Adapters and provider contracts |
| End-to-end | User journeys, links, cookies, re-login | Deployed components in test environment |
| Distributed system | Multi-node revocation, redelivery, retries, cache consistency | Real shared-state components |

Passing unit tests do not replace database race tests. Passing provider stubs do not prove credentials configured for the provider sandbox still work. Passing E2E tests can also miss tokens being stored improperly if storage is never inspected.

In a password-reset E2E test, a useful journey is:

1. Create an account and log in to obtain an old session.
2. Initiate recovery via the public UI or API.
3. Retrieve the email from the test mail sink, not from the database table holding token hashes.
4. Open the link and submit the form.
5. Log in with the new credential through the normal mechanism.
6. Test the old credential, old recovery token, and old session per policy.
7. Observe generated notifications and audit records.

The mail sink must filter by transaction or test identifier. Always fetching "the latest email" causes two parallel tests to grab each other's tokens and produce flaky failures.

## 7. Java example: testing expiration boundaries

The example below uses JUnit Jupiter and Java 17+. It encapsulates model logic for a timing rule; this illustrates how to write boundary tests and is not yet an integration test of the recovery service.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RecoveryExpiryBoundaryTest {

    private static final Instant EXPIRES_AT =
            Instant.parse("2030-01-01T00:15:00Z");

    private static boolean isTimeValid(
            Instant expiresAt, Clock clock) {
        return clock.instant().isBefore(expiresAt);
    }

    @ParameterizedTest(name = "offsetMillis={0}, valid={1}")
    @CsvSource({
            "-1, true",
            "0, false",
            "1, false"
    })
    void expiryUsesExclusiveUpperBound(
            long offsetMillis, boolean expected) {
        Clock clock = Clock.fixed(
                EXPIRES_AT.plusMillis(offsetMillis),
                ZoneOffset.UTC);

        assertEquals(
                expected,
                isTimeValid(EXPIRES_AT, clock));
    }
}
~~~

In production code, replace the model function with the real policy component, accompanied by dedicated tests at the token-consumption layer. This suite proves only the representation of `now < expiresAt`; it does not prove used tokens, wrong purposes, or wrong accounts are rejected.

If storage keeps only millisecond precision, do not create nanosecond fixtures and assume the database preserves them. Test before, at, and after the boundary at actual precision. When database time governs decisions, use time-control mechanisms appropriate to that layer or seed relative timestamps with clear margins; avoid gambling on a few milliseconds on CI runners.

In JUnit Jupiter, parameterized tests require the `junit-jupiter-params` module matching your test suite version; see [JUnit User Guide — Parameterized Tests](https://docs.junit.org/current/writing-tests/parameterized-classes-and-tests.html). You do not need to change the project's JUnit version solely to apply this idea.

## 8. Single-use tokens: test both state and behavior

A single-use token test must at minimum prove:

- The first attempt creates the exact allowed change.
- The token or grant transitions to a non-reusable state.
- A second attempt does not modify credentials, factors, or sessions again.
- Concurrent requests do not bypass the unused condition.
- Mid-step errors leave no dangerous partial state.

A database-level consumption operation might be expressed by the following SQL:

~~~sql
UPDATE recovery_grant
SET consumed_at = :now
WHERE id = :grant_id
  AND token_digest = :token_digest
  AND account_id = :account_id
  AND tenant_id = :tenant_id
  AND purpose = :purpose
  AND consumed_at IS NULL
  AND cancelled_at IS NULL
  AND expires_at > :now;
~~~

A row update count of 1 is the signal for winning authority to perform the next step in this design. That is not the entire safety workflow: changing credentials and closing the recovery transaction must reside within the same designed consistency boundary. If accounts and grants reside in the same database, one transaction can be used; if in two services, a state model and dedicated orchestration mechanism are needed.

In this lesson, the SQL is an example of a conditional update, not a complete formula for every schema. Policy or evidence-version checks may demand extra conditions.

### 8.1. Assertions must observe actual effects

Checking only `consumed_at IS NOT NULL` can miss cases where credentials never changed yet the token was lost. Checking only that the new credential works can miss tokens remaining active.

After a passing test, inspect the target credential, grant reusability, credential version increment count if tracked, and committed business events. For password hashes with random salts, never compare the new hash against a fixed hash string; verify credentials through the password verifier or login flow.

For rejected outcomes, verify credentials, factors, and session permissions did not change. Rejection audits or anti-abuse counters may still increment; "no side effects" here must be stated specifically without forbidding necessary security logging.

### 8.2. Idempotency does not replace single-use

There are two distinct cases:

~~~text
A. Same idempotency key + same request:
   May return the stored result without creating a new change.

B. Different idempotency key + same token:
   Must not create a second credential change.
~~~

Also test the same key with a different payload. For example, first request sets password P1, next request with the same key sets P2. The contract should reject the conflict or handle it per explicit rules; never silently return success causing the client to believe P2 took effect.

Never log passwords or raw tokens into assertion reports on payload mismatch. Use test data labels and compare digests intended for controlled internal observation.

## 9. Reproducing concurrency bugs in a controlled way

Two requests sent "close together" do not necessarily traverse the danger zone together. Schedulers, connection pools, or databases can accidentally serialize them, letting a buggy implementation pass.

A useful concurrency test must create a situation where two requests simultaneously attempt to consume one valid grant across two independent transactions and connections. The synchronization point must sit right before the atomic contention step or at the read-then-write boundary under test.

### 9.1. Integration test harness

The Java snippet below is an illustrative skeleton for a project's test harness. `RecoveryFixture`, `ResetResult`, and fixture methods are hypothetical APIs to implement; this snippet is not a standalone compilable test file.

~~~java
@Test
void concurrentAttemptsChangeCredentialOnlyOnce() throws Exception {
    RecoveryFixture fixture = fixtures.accountWithIssuedResetGrant();
    long versionBefore = fixture.credentialVersion();
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        // Hook existing only in the test adapter.
        // Both transactions pause right before grant consumption.
        fixture.armBeforeConsumeBarrier(2);

        Future<ResetResult> first = pool.submit(() ->
                fixture.resetOnIndependentConnection(
                        "request-a", "new-password-a"));
        Future<ResetResult> second = pool.submit(() ->
                fixture.resetOnIndependentConnection(
                        "request-b", "new-password-b"));

        fixture.awaitBothAtBarrier(Duration.ofSeconds(5));
        fixture.releaseConsumeBarrier();

        ResetResult a = first.get(5, TimeUnit.SECONDS);
        ResetResult b = second.get(5, TimeUnit.SECONDS);

        assertEquals(1,
                Stream.of(a, b)
                        .filter(ResetResult::changedCredential)
                        .count());

        assertEquals(versionBefore + 1,
                fixture.readCredentialVersionFromDatabase());
        assertEquals(1, fixture.countCommittedCompletionEvents());
        assertFalse(fixture.canUseGrantForAnotherReset());
    } finally {
        // Release even if an assertion or worker fails.
        fixture.releaseConsumeBarrier();
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
    }
}
~~~

In this test, two different idempotency keys attempt to create two credential changes. Asserting "one `changedCredential` result" fits the defined harness return type and does not prescribe that every API must return one 200 and one 409 response.

An implementation that internally retries serialization failures can still be correct. The harness must bound retries, observe final outcomes, and ensure retries do not emit extra completion events. Event counts in the example count committed business events with distinct logical IDs, not how many times a message broker delivered the same event.

### 9.2. Barrier placement matters

Never place a barrier after the first transaction has already acquired a row lock that the second transaction needs before reaching the barrier. Doing so creates a self-inflicted deadlock in the harness: the first request waits for the second, while the second waits on the first's lock.

For atomic conditional updates, the barrier can sit right before the `UPDATE` statement. For implementations suspected of a "read unused then update" bug, use a coordinating test adapter so both reads observe the unused state before releasing both updates.

Test hooks must never be exposed via operational endpoints or become policy-bypass privileges in production. Every wait point needs a timeout so system bugs fail with clear reports rather than hanging the entire suite.

Concurrency tests also need these event pairs:

| Event pair | What must be preserved |
|---|---|
| Complete and cancel on same record | Final outcome matches one valid ordering; never both effectively cancelled and subsequently completed |
| Use old token and resend token | Supersession rule applied accurately at decision time |
| Use recovery code across two nodes | At most one code consumption succeeds |
| Change recovery address and stale callback | Callback grants no authority based on replaced evidence version |
| Concurrent session revocation and refresh | Refresh creates no path bypassing revocation decision |
| Two recovery records on same account | Older record cannot restore authority already revoked by newer record |

A single run with a barrier proves a specific coordinated schedule. You can supplement with multiple seeds or execution schedules in longer runs, always saving seeds and traces sufficient to reproduce failures.

## 10. MFA, passkeys, and support flows

### 10.1. Separate password changes from factor recovery

For MFA-enabled accounts, a successful password reset does not mean the user proved authority to replace MFA. The suite must continue through login and confirm the factor requirement persists per policy.

For MFA recovery, test cases where the user retains an independent factor, retains a recovery code, and has lost all factors. Policies for each case may differ. What must be tested is that evidence from one branch cannot be reused to bypass conditions of another branch.

[OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) emphasizes that regaining access must not create an MFA bypass, and recovery options must fit application context. Following that principle, the product's suite needs direct cases for factor replacement and support approval paths.

Example support case:

~~~text
Given:
  Record R in tenant A is awaiting review.
  Support agent S only has read permission on records in tenant A.

When:
  S calls the API to approve recovery and set a new factor.

Then:
  State does not transition to factor-replacement allowed.
  No new factor exists.
  The rejected action is recorded per audit policy.
~~~

If the product requires dual approval, verify that one actor cannot play both roles using two sessions or two different APIs. If the product has no such rule, do not invent expectations in the suite.

### 10.2. Passkeys are new credentials, not private-key recovery

When a passkey is lost, a recovery design typically issues a scoped grant to register a replacement credential. The suite must track that grant from issuance until consumption or expiration.

Cases should include:

- Calling the new-credential registration endpoint directly before completing recovery.
- Account A's grant used inside account B's recovery session.
- Grant matches account but wrong tenant or wrong purpose.
- Reusing a registration challenge or replaying an already-processed callback.
- Registration fails yet the system already disabled the sole remaining valid factor.
- Completing recovery then continuing to use the temporary registration grant to add out-of-scope factors.

Validating challenge, origin, and RP ID must go through real WebAuthn verification components at the appropriate layer; mocks always returning "valid" only test the orchestration around them. For E2E, use virtual authenticators provided by the testing tool and document their configuration. They do not replace compatibility testing against target hardware and platforms.

Never assume all old passkeys must be deleted after recovery. Some passkeys belong to lost devices not yet determined compromised; other credentials have been confirmed compromised. The suite must apply revocation policy per situation without unexpectedly wiping safe access methods.

## 11. Post-recovery sessions: test real access permissions

A successfully recorded "revoke sessions" event does not prove old sessions lost access. The final check must call a protected resource using the old session.

Illustrative scenario:

~~~text
1. Log in before recovery, obtaining session S1 and refresh token F1.
2. Complete recovery for the same account.
3. Call a protected resource using S1.
4. Try refreshing with F1.
5. Call again through a different node or after caches warm up.
6. Log in using new credential and remaining required factors.
~~~

Expected outcomes in steps 3–5 must adhere to the chosen revocation contract. If immediate revocation is required, do not use long polling to hide a window where old sessions remain usable. If the system permits propagation within an advertised bound, measure the deadline and fail when exceeded.

With self-contained access tokens, invalidating a refresh token does not automatically invalidate access tokens. The suite must reflect actual architecture: testing session versions, revocation lists, introspection, TTLs, or whatever mechanism resources enforce.

A critical regression is refresh running concurrently with recovery:

1. Refresh reads old session state.
2. Recovery updates security version or revocation state.
3. Refresh proceeds to issue a new token from data read in step 1.
4. Resource accepts the new token.

Expected outcome is that the newly issued token creates no path bypassing the revocation decision. Depending on design, refresh must be rejected, must re-check version at commit, or resources must reject the new token. The suite checks end effectiveness while also verifying the mechanism committed to by the system.

Keep a positive control too: after old sessions are revoked, a fresh login meeting all conditions still works. If tests only assert every request is rejected, a bug breaking login system-wide could still appear green.

## 12. Fault injection and asynchronous notifications

Recovery spans multiple dependencies, so the suite must intentionally inject faults at boundaries where data can become inconsistent.

| Fault point | Expected state | Follow-up check |
|---|---|---|
| Before committing credential change | Do not declare completion; changes rolled back per design | Token and credential stay consistent; retries follow clear rules |
| After commit, before sending response | Completion state is durable | Retries do not create a second change |
| Mail provider times out | Delivery state is undetermined or awaiting retry per adapter | Does not issue unbounded tokens or bypass rate limits |
| Outbox write fails in shared transaction | Do not commit half-changes if outbox is mandatory | Verify rollback and retry capability |
| Broker redelivers event | Do not repeat business effects outside contract | Deduplication tied to event ID or matching key |
| Verification callback arrives after cancel | Record stays cancelled | Factor replacement authority not opened |
| Risk service unresponsive | Do not assume low risk | Fallback branch matches approved policy |
| Rate-limit store errors | Fail-open/fail-closed behavior matches defined choice | Infrastructure errors do not turn into unintended control bypasses |
| Process dies between two distributed steps | Recoverable state exists per design | Workers resume or reconcile without granting extra authority |

Fail-closed is commonly suitable for sensitive authorization decisions, yet the suite must not guess fallback behavior. Contracts must state outcomes when dependencies cannot determine evidence. Never report "secure" merely because every infrastructure error permanently locks out all users.

### 12.1. Testing outbox at the right assurance level

If updating credentials and creating an outbox record share one transaction, tests must verify both commit together or both roll back together. Separately test the publisher to confirm retries and redelivery handling.

An outbox does not guarantee a physical email is sent strictly once. The provider might receive the email while the client misses the ACK; retries can cause duplicate sends unless the provider supports suitable idempotency. Therefore, distinguish:

- One completed recovery business event.
- One or more notification delivery attempts.
- Provider acceptance outcome.
- Whether the user actually received the notification.

Never use received email count as sole proof that credentials changed only once.

### 12.2. Wait on conditions instead of fixed sleeps

For asynchronous jobs, tests should wait on a condition with a deadline, such as "outbox record for transaction R has been processed". Every poll must filter by the test's own identifier.

Sleeping two seconds and asserting flakes when CI is slow and wastes time when the system is fast. However, replacing sleeps with polling does not mean loosening deadlines arbitrarily. Deadlines must have clear intent: checking security validity bounds or merely bounding harness wait time—and those two must never be conflated.

## 13. Enumeration, notifications, and data leakage

### 13.1. Do not use a single request to draw conclusions about timing

For existing and non-existing accounts, verifying response contracts is step one: designed status codes, public bodies, headers, redirects, and observable field sizes.

For timing, do not write an assertion like "two calls differ by less than 10 ms" on shared runners and treat it as proof against enumeration. Network jitter, JVM warmup, GC, and caches can exceed the signal being measured.

A sounder strategy:

1. Keep fast logic checks to catch early-return branches diverging from intended execution paths.
2. Perform dedicated measurements in a stable environment, interleaving existing and non-existing account groups.
3. Warm up, collect many samples, and analyze distributions against predetermined criteria.
4. Investigate reproducible differences instead of raising thresholds until tests turn green.
5. Test variants with warm caches, rate-limited accounts, and provider errors.

Timing tests evaluate only the conditions measured. Never interpret a measurement finding no difference as proof that all side channels are gone.

### 13.2. Opening links must not automatically complete recovery

Email scanners, link previews, and users opening multiple tabs can all issue GET requests. Case `REC-025` must open links multiple times and confirm credentials did not change, no full-privilege session was issued, and the transaction did not complete.

If the design exchanges a URL token for a restricted session immediately upon opening the link, tests must verify that session holds only necessary permissions, has the right lifetime, and does not turn a scanner reading the link into an unrecoverable action for the user. Which step consumes the link must derive from the specific contract.

For URLs and browsers, keep cases for untrusted hosts, disallowed redirects, referrers, recovery page caching, and restricted session cookies. Also test behind reverse proxies if the proxy determines host headers or rewrites URLs; testing controllers directly can skip the very component causing bugs.

### 13.3. Collecting evidence without collecting secrets

Use structured test logs with case ID, correlation ID, synthetic account reference, state transitions, and internal error codes. Never write raw tokens, passwords, recovery codes, TOTP seeds, or full URLs containing secrets into CI artifacts.

Inspect access logs, trace spans, exceptions, screenshots, and HTTP dumps as well. A failing assertion might print the entire request even when application logs were properly redacted.

Leakage tests can search for fixture-generated secrets across sinks permitted for collection. Finding nothing in one sink does not prove remaining sinks are safe; the check list must match the observability pipeline of the deployed environment.

## 14. Integrating the suite into CI and keeping gates meaningful

Schedule tiers based on risk and runtime rather than pushing all hard tests to nightly builds and ignoring them on release.

| Tier | Suggested trigger | Primary scope |
|---|---|---|
| Fast regression | Every relevant change | Policies, state transitions, token scope, expiry, authorization |
| Mandatory integration | Before merging recovery/auth/session changes | Atomic consumption, transactions, critical races, revocation |
| Cross-system flows | Before releasing related config | Password, representative MFA/passkey, mail sink, re-login |
| Extended checks | Scheduled or before major changes | Multi-node, broad fault injection, timing analysis, migrations |

If a severe bug is caught only in the extended tier, evaluate whether a smaller, deterministic, faster variant can be added to a mandatory gate. Single-token race cases can usually run at the integration tier without needing browsers or real providers.

### 14.1. Select tests by impact while keeping a fixed core

An email template change should still run link tests, public response tests, and secret-leakage tests. A session middleware change must run `REC-017`/`018` even when the recovery directory was untouched.

Maintain a fixed core covering scope, single-use, expiry, authorization, and contract-defined session behavior. Path-based test selectors may add tests, but must not drop the core merely because an indirect dependency was undeclared.

Configurations should cover at least one representative set: differing tenant policies, feature flags on/off, and schema versions before and after migration. Config or policy version snapshots must appear in reports for reproducibility.

### 14.2. Handling flaky tests

Never automatically rerun until green and ignore the first failure. A single failure can be rare evidence of a race condition or shared state.

When a test is flaky, classify it: product bug, shared fixture, harness timeout, or environment condition. Preserve logs and seeds before cleanup. If a test must be temporarily quarantined, assign an owner, deadline, and alternative verification for the corresponding invariant.

A critical single-use test currently quarantined cannot count as that gate having PASSED.

### 14.3. Checking suite sensitivity

Controlled mutations in a test environment can test whether the suite catches dropping a purpose check, changing `>` to `>=` on expiry, omitting `consumed_at`, or failing to increment session version.

Surviving mutants may indicate missing tests, weak oracles, or unexecuted paths. Investigate rather than merely chasing mutation score percentages. Never run security-weakening mutations against systems using real data.

## 15. Turning an incident into a durable regression test

Suppose users report that after recovery, the mobile app retains access even though the browser was logged out. One way to update the suite is:

1. State the broken invariant: old sessions across all client types must lose access within the policy window.
2. Reproduce with a test account having both a browser session and a mobile refresh token.
3. Observe differences between UI logout, session store state, and resource APIs.
4. Write a failing test on the buggy build calling a real resource with the old mobile token.
5. Fix the root cause, then confirm the test turns green.
6. Add a concurrent refresh variant if the cause involved credential versions or caching.
7. Keep the test at the lowest layer that catches the bug, plus one representative E2E test if needed.

Never permanently bind regression tests to real incident account IDs, tokens, or timestamps. Convert failure conditions into generalized fixtures and keep incident references only in the team's tracking metadata.

A case record might be written as follows:

~~~yaml
id: REC-017-mobile-refresh
invariant: old-session-cannot-regain-access-after-recovery
risk: account-takeover
policyVersion: recovery-policy-v3
level: integration
preconditions:
  - active-mobile-session-before-recovery
  - refresh-route-enabled
actions:
  - complete-authorized-recovery
  - refresh-with-old-token
  - call-protected-resource
expected:
  - no-access-beyond-revocation-deadline
  - no-second-credential-change
  - fresh-login-with-required-factors-still-works
~~~

This documents the suite and is not a proposal to add fields to lesson YAML metadata or alter module schemas.

## 16. Practical exercises

### Exercise 1: Find gaps in a passing suite

A suite has only three tests:

- Password reset with a valid token returns success.
- Expired token returns an error.
- After reset, the new password can log in.

Propose five priority tests to add and explain what kind of bug each test catches.

Hint: reusing a token to catch missing consumption; two concurrent requests to catch read-then-write races; wrong account/tenant to catch missing scope checks; password reset without removing MFA to catch authentication downgrade; old sessions losing access to catch missing revocation. If session policy varies by recovery type, state explicitly which type is under test.

### Exercise 2: Design assertions for a lost-response failure

Credentials changed and the transaction committed, but the connection dropped before the client received the response. The client resends the same idempotency key.

Specify what must be observed beyond the HTTP status code.

Hint: credential change count, grant state, payload bound to the idempotency key, logical completion event count, ability to log in with the newly set credential, and behavior if a retry carries a different payload. Returning the old result can be valid; changing credentials a second time is an invariant violation.

### Exercise 3: Distinguish harness bugs from product bugs

A race test always times out. Traces show the first request already holds a row lock before the barrier; the second request never reaches the barrier because it is waiting on that same row lock.

Adjust the reproduction setup while still testing single-use enforcement.

Hint: move the synchronization point before the lock-acquiring operation or use a test adapter at the exact boundary to test; ensure two independent connections, finite timeouts, and cleanup releasing wait points. Then assert committed state transition counts in the database and grant reusability.

### Exercise 4: Testing a new fallback

The team proposes allowing recovery to continue via email when the risk-scoring service times out, to reduce blocked users.

Identify what conditions must be settled before writing expected results.

Hint: clarify account assurance level, remaining independent evidence, scope of issued grants, and approved policy decisions. A timeout is not itself evidence of low risk. The suite must test both permitted fallback branches and accounts where fallback does not meet requirements.

## 17. Criteria for using a run as evidence

When using regression suite results for release decisions, record code version, schema, policy, feature flags, environment, and the list of cases actually executed. Reports must distinguish `PASS`, `FAIL`, `SKIPPED`, and quarantined cases.

Critical checks need both negative controls and positive controls: wrong evidence is rejected while valid evidence still works; old sessions lose access while valid new logins still succeed. That prevents a suite from turning green simply because the service rejects everyone.

The value of a recovery regression suite lies in preserving invariants across changes: users can recover accounts with appropriate evidence; tokens, factors, and sessions are handled within proper scope; dependency failures or concurrency do not create extra authority. The suite must continue evolving alongside policies, architecture, and real incidents encountered by the system.

## References

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): fundamentals on responses, tokens, and password reset workflows.
- [OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa): considerations when regaining access after losing a factor.
- [JUnit User Guide — Parameterized Classes and Tests](https://docs.junit.org/current/writing-tests/parameterized-classes-and-tests.html): how to declare and supply data for parameterized tests.
