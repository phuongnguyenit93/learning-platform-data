# Rate limit security test

## 1. What must rate-limit testing prove?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, rate limits protect abuse-prone points when users lose a password, MFA, passkey, or authenticator device. Those points include recovery initiation, notification resends, verification code attempts, support case creation, and sensitive post-verification operations.

A test that sends many requests and sees HTTP 429 is not enough. The system might return an error after already sending an SMS, calling a billed verification provider, or allowing several concurrent requests to mutate credentials. Or a limiter may work correctly on one instance while each instance grants an independent budget.

This lesson aims to design tests proving three things: sensitive actions do not exceed the allowed budget; budget scope cannot be altered via untrusted data; and legitimate users retain an appropriate recovery path after limits take effect.

OWASP recommends defending against excessive automated forgot-password requests, keeping responses consistent between existing and non-existent accounts, and avoiding locking accounts merely due to forgot-password requests. These requirements must be evaluated together when designing tests. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The endpoints, configurations, and Java APIs in this lesson are test harness examples, not assertions that the project already contains those classes or routes. Small thresholds are chosen for ease of testing; real thresholds must come from the target environment's policy.

## 2. Distinguish different budget types

Time-based rate limits, code-guessing budgets, and concurrency limits do not mean the same thing.

| Control type | What is limited | When can attempt rights be replenished? |
|---|---|---|
| Initiation limit | Recovery requests per subject or source | When algorithm and time window allow |
| Delivery limit | Notifications generated or sent | Per delivery budget and resend rules |
| Challenge attempt budget | Proof/code verification checks for a challenge | Per challenge lifecycle; not automatically reset every minute |
| Concurrency limit | Verification jobs currently in flight | When job finishes or lease expires per design |
| Cost limit | Provider cost per tenant or system | Per budget period and operational mechanisms |
| Manual support limit | Actions by staff or on a subject | Per support policy and authorization |

For example, a challenge allows at most five wrong attempts over its entire lifetime. Waiting out a one-minute IP limiter window must not automatically grant five more guesses on that challenge. Conversely, exhausting the email-delivery budget does not necessarily forbid a user from redeeming a valid token already received earlier.

For passkeys, there is no universal "recovery PIN" to guess against the backend in every design. You must test the actual fallback evidence used by the recovery flow; do not simulate a lost passkey by continuing to authenticate with the private key already assumed lost.

### 2.1. Identify the billed unit

A single request can trigger multiple pieces of work: account lookup, challenge creation, outbox writes, and provider calls. Explicitly state which unit the limit protects.

If the budget is "at most five send-intent creations in ten minutes," tests count committed intents. If the budget is "at most five provider calls," observe the provider-calling adapter, including retries. Do not substitute these two metrics for one another.

Similarly, one HTTP request could test multiple codes if the API accepts a list. A request limit does not automatically cap secret-checking attempts; the API must reject unsupported batches or charge the exact number of attempts per contract.

### 2.2. Decide where the counter increments

For anti-guessing budgets, the design must account for in-flight checks. If failure counts increment only after returning results, concurrent requests can all see remaining quota and perform checks. One approach reserves an attempt slot before checking and finalizes according to policy; another serializes on the challenge.

Tests must measure the number of checks actually started, not merely read the final counter. Furthermore, clarify whether malformed requests, duplicate requests, provider errors, and timeouts consume budget. Do not automatically assume every error refunds a slot.

## 3. Write the contract before generating load

A test contract can be described as follows:

```yaml
# Illustrative test data, not a recommended production configuration.
policyVersion: recovery-test-v1
startRecovery:
  algorithm: fixed_window
  subjectLimit: 5
  windowSeconds: 600
  countAt: admission
  blockedCallsExtendWindow: false
verifyChallenge:
  maxWrongAttemptsPerChallenge: 5
  resendResetsWrongAttempts: false
publicResponse:
  revealSubjectThrottle: false
storeFailure:
  allowSensitiveActionWithoutBudgetDecision: false
```

`revealSubjectThrottle: false` means an unauthenticated caller receives no dedicated signal disclosing that the subject is throttled. It does not forbid returning 429 for source-based limits designed independently of account existence.

For a fixed window with budget `L`, if all requests use the same key and land in the same window:

```text
Number of ALLOW decisions issued in the window <= L.

If there are at least L valid requests,
the counting store has no errors, no other policy blocks,
and the test invokes only the admission primitive:
    number of ALLOW = L.
```

In endpoint tests, do not assert that credential-change count equals `L`. Single-use tokens, challenge expiration, or failed verifications can make the success count lower. The limiter's invariant is never exceeding the budget; business invariants are tested separately.

### 3.1. Oracle covering both decisions and effects

An oracle is the ground truth determining correctness. Collect at least two observation layers.

| Layer | Required observations | Bugs easily missed if omitted |
|---|---|---|
| Admission | ALLOW, THROTTLE, UNAVAILABLE; scope and policy version | Timeouts lumped into normal rejections |
| Delivery | Outbox intents, provider calls, retry states | Returned an error yet still sent notification |
| Verification | Actual validator invocation count | Multiple requests exceeded guessing budget |
| Credential | Password version, enrolled or revoked MFA/passkeys | Blocked requests still caused mutations |
| Session | New sessions, refresh tokens, revocation steps per policy | Access created despite being blocked |
| Operational observability | Controlled audits, metrics, latency, queues | Blocking mechanism itself exhausts resources |

Blocked requests may still emit audits or increment anti-abuse counters. Statements like "no side effects" should be scoped to prohibited sensitive effects rather than forbidding all recording.

## 4. Test limit keys and trust boundaries

The key determines which requests share a budget. A conceptual representation:

```text
subjectScope = environment | tenant | purpose | canonicalSubject
sourceScope  = environment | resolvedClientSource | operationFamily
challengeScope = environment | tenant | serverBoundChallengeId
```

Not every budget has the same structure. Subject budgets typically require tenant isolation; global infrastructure budgets may intentionally be shared. Tests must distinguish "intentional sharing" from "unintended key collisions."

### 4.1. Fields that must never be left to client control

Tenant must be determined from routing context and valid authentication. Action purpose comes from the server-side operation rather than trusting an arbitrary body field. Challenge IDs must be bound to the server-confirmed subject and tenant.

Callers must not alter budgets by sending `policyVersion`, `risk=low`, `verified=true`, or a fresh request ID. Those fields may exist for other reasons, but must never serve as quota-granting proof.

For client IPs behind a reverse proxy, test both trusted-proxy paths and direct connections. `X-Forwarded-For` or `Forwarded` headers from untrusted peers must not turn into a source identity able to pick budgets. Do not rely solely on unit-testing a header-parsing helper.

### 4.2. Identifier normalization must follow real rules

Use variants the system treats as the same subject: allowed leading/trailing whitespace, confirmed internal aliases, or letter casing if identifier rules specify them. Those variants must share the same subject budget.

Do not universally apply dot-stripping or plus-address stripping to every email. Those may be distinct addresses at other providers. What the test must prove is that the limiter uses the exact same identification rules as recovery, rather than inventing its own account-merging rules.

For non-existent identifiers, consistent cost accounting and responses are still required. Do not generate a key only after finding an account, leaving the non-existent path completely different in timing, counters, or headers.

### 4.3. Key matrix

| Change across requests | Pre-determined expectation |
|---|---|
| Same subject, different network source | Subject budget remains enforced |
| Same source, multiple subjects | Source budget or total cost budget applies per policy |
| Same local account ID, two tenants | Subject budgets stay properly tenant-isolated |
| Two routes serving the same operation | Does not accidentally grant two independent budgets |
| Password recovery and MFA recovery | Isolated or shared per designed purpose |
| Each time a new challenge is created | Does not automatically refresh all anti-guessing budgets |
| Change request ID, unauthenticated cookie | Grants no fresh quota authority |
| Change source header from untrusted peer | Does not alter server-resolved source identity |

## 5. Sequential testing at the threshold

With fixture `L = 5`, a ten-minute window, and time held within the same window, exercise three groups: below threshold, at threshold, and past threshold.

```text
Requests 1..5: admission primitive returns ALLOW.
Request 6:     returns THROTTLE.
Request 7:     still THROTTLE while no replenishment condition holds.

Observations:
- Only admitted requests reach the protected effect.
- Blocked requests neither change credentials nor create recovery sessions.
- Delivery effects do not exceed the published budget unit.
```

Each request must be valid in all other respects so the test actually reaches the limiter. If all six requests fail schema validation and get rejected, six HTTP 400s do not prove rate limiting works.

Separate two tests: one for the admission primitive with valid inputs, and one through the endpoint proving middleware or service code invokes the primitive before sensitive effects.

If public endpoints always return a generic message, do not use the public response to count ALLOWs. Use internal test harness observations and the fake outbox/provider; those observations must not be exposed as public debug APIs.

## 6. Time boundaries and limiting algorithms

### 6.1. Fixed window

Suppose the window is `[10:00:00Z, 10:10:00Z)`. Tests must cover a timestamp before the boundary, right on the boundary, and after the boundary. Choose a resolution supported by both implementation and storage; do not assume Java nanoseconds survive database persistence intact.

Fixed windows can allow a burst at the end of one window and another immediately at the start of the next. That may be algorithmically accurate while failing a requirement of "no more than five times in any rolling ten minutes." In that case, record the finding as an inappropriate algorithm choice by policy rather than assuming boundary resets are coding bugs.

### 6.2. Sliding window and token bucket

For sliding windows, place two bursts straddling a fixed-window boundary to confirm the budget does not fully reset merely because the minute rolled over. Determine whether the implementation is an exact sliding log or an approximation with bounded error.

For token buckets, test initial burst capacity, refill rate, fractional token handling, and the ceiling after prolonged idleness. Over interval `Δt`, with capacity `B` and refill rate `r`, admissions consuming one token must not exceed initial budget plus allowed refill; calculate exact expectations based on rounding rules and initial state.

Do not apply a fixed-window oracle to a token bucket. A token refilling before "ten full minutes elapse" may be exact bucket behavior.

### 6.3. Windows must not extend beyond contract

If blocked requests must not extend lockouts, send additional blocked requests during the wait period and verify the unlock timestamp is not pushed out indefinitely. If policy intentionally uses exponential backoff, tests must cover the cap and recovery conditions.

For challenge code attempts, TTL expiration of a secondary rate-limit key must not erase the attempt counter bound to the challenge's lifecycle. Try resending a code or creating a new request to confirm subject-level budgets remain enforced.

### 6.4. Control the right time source

`Clock.fixed(...)` only controls code that actually reads that clock. It does not automatically change clocks in Redis, databases, gateways, or providers. An integration test using native TTLs must observe the real store's time, use short test windows with reasonable tolerances, or use a time-control mechanism supported by the test environment.

Do not add a public header letting clients set current time. Avoid relying solely on long `sleep` calls; prefer synchronization points and bounded-deadline polling for observable conditions.

## 7. Concurrent requests and multiple instances

A common bug separates "read count" and "increment count" into two unprotected steps. Two requests both read four and both get admitted despite a budget of five.

Tests must create deliberate contention:

1. Initialize a fresh scope with a budget of five.
2. Prepare multiple tasks and hold them at a single barrier.
3. Open the barrier to call admission concurrently within one window.
4. Collect all results, including exceptions and timeouts.
5. Count ALLOWs and reconcile against actual effects.

For limiters promising exact decisions in an error-free environment, primitive tests can require exactly five ALLOWs. If the system publishes an error bound due to distributed mechanisms, tests must use the specific approved error bound; never invent a tolerance just to make tests pass.

### 7.1. Java contract test template

The snippet below illustrates JUnit 5 for the primitive, with a `fixture` adapter provided by the test suite. This is not a limiter implementation and is not standalone. The fixture must create an isolated scope, connect to the real primitive under test, keep calls within the same window, and generate no extra admissions.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class AdmissionContract {
    enum Outcome { ALLOW, THROTTLE, UNAVAILABLE }

    record Scope(String tenant, String purpose, String subjectRef) {}

    interface Fixture extends AutoCloseable {
        // Create a fresh budget; do not reset other tests' namespaces.
        Scope freshScope(int capacity);

        // Call the primitive under evaluation, not a stand-in oracle.
        Outcome admit(Scope scope);

        @Override
        void close();
    }

    protected abstract Fixture newFixture();

    @Test
    void sixthAdmissionIsBlocked() {
        try (Fixture fixture = newFixture()) {
            Scope scope = fixture.freshScope(5);
            for (int i = 0; i < 5; i++) {
                assertEquals(Outcome.ALLOW, fixture.admit(scope));
            }
            assertEquals(Outcome.THROTTLE, fixture.admit(scope));
            assertEquals(Outcome.THROTTLE, fixture.admit(scope));
        }
    }

    @Test
    void concurrentAdmissionsShareOneBudget() throws Exception {
        int callers = 24;
        ExecutorService pool = Executors.newFixedThreadPool(callers);
        CountDownLatch ready = new CountDownLatch(callers);
        CountDownLatch start = new CountDownLatch(1);

        try (Fixture fixture = newFixture()) {
            Scope scope = fixture.freshScope(5);
            List<Future<Outcome>> futures = new ArrayList<>();
            try {
                for (int i = 0; i < callers; i++) {
                    futures.add(pool.submit(() -> {
                        ready.countDown();
                        if (!start.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("start barrier timeout");
                        }
                        return fixture.admit(scope);
                    }));
                }
                assertTrue(ready.await(5, TimeUnit.SECONDS));
                start.countDown();

                int allowed = 0;
                int throttled = 0;
                for (Future<Outcome> future : futures) {
                    Outcome outcome = future.get(10, TimeUnit.SECONDS);
                    assertNotEquals(Outcome.UNAVAILABLE, outcome);
                    if (outcome == Outcome.ALLOW) allowed++;
                    if (outcome == Outcome.THROTTLE) throttled++;
                }
                assertEquals(5, allowed);
                assertEquals(callers - 5, throttled);
            } finally {
                start.countDown();
                for (Future<Outcome> future : futures) future.cancel(true);
                pool.shutdownNow();
                assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

The barrier uses as many executor workers as waiting tasks; if a pool only has a few threads yet waits for all 24 tasks to report ready before releasing the barrier, the test will deadlock itself. Deadlines in the example are limits for the test environment, not production timeout configurations.

Do not ignore failed futures and count only the remaining results. If 20 requests time out and four ALLOW, that does not prove the system meets the threshold or maintains availability.

### 7.2. Crossing process boundaries

Run the same scenario with requests distributed across at least two instances using the same policy and budget store. Prove via test logs/traces that both instances handled requests; sticky sessions can make a test look distributed while actually hitting a single process.

Continue testing after restarting an instance. If a subject's quota within the window is still active, a restart must not automatically grant fresh budget. For limiters using local caching, clearly evaluate synchronization and committed error bounds.

A unit test using `synchronized` on a Java object only proves serialization within that object. It does not prove admission across multiple JVMs, deployment zones, or shards.

## 8. Counting stores, TTLs, and ambiguous errors

When using Redis, atomicity of individual commands does not mean a sequence of application commands is atomic. The `INCR` documentation highlights incrementing a counter without setting expiration if the client disconnects between `INCR` and `EXPIRE`, and illustrates combining operations in a script. Verify the exact mechanism your system deploys. [Redis INCR](https://redis.io/docs/latest/commands/incr/).

Tests must pay attention to intermediate states and lifecycles:

| Fault injected | Outcome to verify per contract |
|---|---|
| Process dies between increment and setting TTL | Does not leave a key permanently blocked or lose quota control |
| Continuously blocked requests | TTL changes only if policy permits |
| Store times out after accepting operation | System handles ambiguous outcome deterministically |
| Store unreachable | Does not treat missing decision as ALLOW |
| Lagging replica or failover | Quota and error margin stay within actual commitments |
| Key eviction | Budget-loss behavior is detected and handled per design |
| Multiple quotas checked sequentially | Deduction effects across scopes match policy |
| Script error or invalid data type | Does not silently bypass control |

Do not assume a transaction/script in one store spans the credential database or external providers. Admission and sensitive effects may require separate reservations, outboxes, or idempotency mechanisms; tests must observe that connecting path.

### 8.1. Do not equate timeouts with uncharged attempts

The server may have already incremented the counter while the response was lost. Blind retries can deduct twice, whereas blind refunds can undercount actually spent attempts. Inject faults at both points: before the store processes and after the store processes but before the client receives the result.

If idempotency is used, the contract must specify which operation, subject, tenant, and payload the key binds to. The same key must not allow switching to a different guess code while reusing the old decision. Request cost may still be charged against an infrastructure protection budget even if business effects are deduplicated.

### 8.2. Bounded degraded modes

For changing passwords, resetting MFA, or issuing recovery sessions, do not allow proceeding merely because budgets could not be read, unless an evaluated and verified fallback mechanism exists. If a local fallback limiter exists, tests must exercise that degraded limit and analyze the aggregate budget across instances.

Do not force every store error into 429. Throttled requests and indeterminate requests caused by dependency failures are two different operational states. Public responses may hide details, but metrics and test oracles must distinguish them.

## 9. Testing bypass paths and the recovery lifecycle

### 9.1. Initiation, resends, and issuing new challenges

Once a subject's budget is exhausted, try equivalent initiation paths exposed by the system: supported API versions, web/mobile UIs, and resend paths. The goal is to confirm semantically equivalent paths pass through the appropriate shared controls.

Creating a new challenge must not accidentally clear all limits on the subject. However, do not insist that every challenge over an account's lifetime shares a single never-reset failure counter. Policies must specify lifecycles and conditions for replenishing attempt rights based on proper evidence.

Resends must be checked on both sides: whether they properly count against delivery budgets, and whether they alter guessing budgets or invalidate old tokens per published policy.

### 9.2. Valid code when attempts are exhausted

Once a challenge exhausts its attempt budget, submit a valid code generated from the fixture and verify behavior against policy. Do not assume a valid code must always be accepted: if verification rights are exhausted, the system may require a different verification flow.

At the same time, exhausting initiation budgets should not automatically destroy validly issued existing tokens if policy does not require it. Test the two budgets independently to avoid turning anti-spam controls into a victim recovery-cancellation vector.

### 9.3. Post-verification effects

For requests blocked at sensitive steps, verify no new password version, no newly registered passkey/MFA, no full-privilege session issued, and no out-of-policy session changes.

A valid successful recovery must still consume the token and handle sessions per design. Rate limits do not replace identity verification, single-use tokens, or purpose checks; a request within quota may still need to be rejected.

### 9.4. Manual support flows

If staff have dedicated recovery paths, test actor permissions, tenant scope, and impact budgets on the subject. Do not test only the public API limiter and assume support paths are protected too.

Approved overrides require authorization proof, justification, and proper auditing. Adding a `support=true` field from the caller must not grant override authority.

## 10. Enumeration and availability for legitimate users

A limiter can leak account existence if only real accounts transition to a different state. Compare two synthetic subjects, one existing and one non-existent, with equivalent request histories.

Compare status codes, body structures, headers, cookies, and other public signals. For response timing, repeat samples in a controlled environment, reporting distributions and noise; a few requests with close latencies do not prove all timing channels are eliminated.

An example public message may remain:

```text
If the details match, recovery instructions will be sent through the registered channel.
```

Internal delivery behavior must still be throttled. A generic message offers no spam defense if every request still triggers a real SMS.

### 10.1. Do not turn recovery limits into login lockouts

In the test environment, have an actor exhaust the initiation budget on a sample account, then verify the account owner can still log in with valid credentials unless an independent reason requires locking. Check existing valid sessions and policy-permitted alternative recovery options.

A NAT network hosts many legitimate users. Generate a group of distinct users from the same source to measure source-limit impact. The goal is not exempting all same-IP requests, but proving the combination of source, subject, and risk preserves designed availability.

### 10.2. Do not let blocked requests hold locks too long

Check whether blocked requests hold database locks, occupy connections, or call providers before returning. Implementing backoff by sleeping request threads can exhaust system workers.

If the system uses queues, distinguish "accepted for processing" from "authorized to execute." When a worker executes later, permissions and expiration conditions must be checked where the design requires; an old admission decision does not implicitly authorize every future retry.

## 11. HTTP 429 and retry guidance

RFC 6585 defines 429 for too many requests within a time period and allows `Retry-After`; the RFC does not prescribe how a system identifies users or which key counts requests. Thus, the right status code does not prove the right scope. [RFC 6585 §4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Example when public policy allows returning 429:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 60

{"code":"RECOVERY_TEMPORARILY_LIMITED","message":"Please try again later."}
```

`Retry-After` may be expressed as an HTTP-date or a non-negative integer of seconds to wait. Test the parser and values according to the system's chosen format, including rounding boundaries. [RFC 9110 §10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

Public wait times must not become a channel leaking a subject's private quota history contrary to the anti-enumeration contract. If multiple quotas exist, test whether the published timestamp reflects the true limiting wait and whether additional conditions apply.

`Retry-After` is not a promise that the next request is guaranteed to succeed: others may continue consuming budget, evidence may expire, or dependencies may fail. Clients should display an appropriate status rather than aggressively auto-retrying.

Test through gateways and proxies to confirm block responses are not cached and served to other callers. RFC 6585 forbids caches from storing 429 responses; checking headers at the controller alone does not prove end-to-end path behavior. [RFC 6585 §4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

## 12. Test matrix for inclusion in the suite

| ID | Setup and operation | Pass criteria |
|---|---|---|
| RL-01 | Call primitive sequentially for L and L+1 attempts | Exact threshold, excess requests are not admitted |
| RL-02 | Call endpoint after subject budget exhausted | No prohibited sensitive effects occur |
| RL-03 | Multiple sources, same subject | Subject budget is not fragmented |
| RL-04 | Multiple subjects, same source | Source/total cost budget applies properly |
| RL-05 | Two tenants sharing a local ID | No unintended subject-key collisions |
| RL-06 | Valid identifier variants and spoofed headers | Keys derive from canonical identifier and trusted source |
| RL-07 | Send before/at/after time boundary | Matches exact algorithm, resolution, and policy |
| RL-08 | Blocked requests keep arriving | Window is not extended beyond contract |
| RL-09 | Concurrent requests released at same barrier | ALLOWs and verification checks stay within budget |
| RL-10 | Distribute across instances, then restart | Preserves quota scope and committed error bounds |
| RL-11 | Resend and create new challenge | Does not unintentionally reset anti-guessing budgets |
| RL-12 | Store timeout before/after applying | Handles unknown outcome properly; no blind authorization |
| RL-13 | Delivery retry or queue redelivery | Produces no duplicate effects beyond contract |
| RL-14 | Existing vs. non-existent account | No forbidden public discrepancies |
| RL-15 | Victim with valid credentials after spam | Availability matches policy, not locked due to recovery spam |
| RL-16 | Throttled sensitive request | Credential/session invariants hold |
| RL-17 | Cycle ends or recovery completes | State cleaned and quota replenished per lifecycle |
| RL-18 | Controlled volume of random identifiers | Key count, memory, logs, and cost stay within environment bounds |

Not all tests need to run at the same layer. Unit tests suit key generation and boundary math; integration tests suit atomicity, TTLs, and fault injection; end-to-end system tests suit proxies, multiple instances, queues, and delivery.

## 13. Organizing data and observability for trustworthy tests

Each test should have its own namespace or run ID. Clean up only keys and records belonging to that test; never wipe the entire shared store to zero out counters. Accounts, tokens, codes, and providers all use synthetic data or sandboxes.

Aggregate metrics of a shared environment are rarely enough for an accurate oracle because requests from other tests contribute. Emit test events tagged with correlation IDs or query records belonging to the running case's namespace. Correlation IDs are not quota-granting keys and must not serve as a way to bypass limits.

In logs and reports, record case ID, policy version, instance, scope type, and admission outcome. Never record raw tokens, OTPs, passwords, session cookies, or full personal identifiers. If a pseudonymized value is needed for correlation, use a designed mechanism and access scope; do not treat an unkeyed hash of a common email as reliable identity masking.

Also check cardinality: if every non-existent identifier creates an unbounded key or every blocked request creates a new metric label, the limiter itself can exhaust memory. Tests should use a bounded finite quantity and observe expiration, capacity caps, or corresponding safeguards.

Running concurrency tests repeatedly helps increase odds of catching scheduling bugs, yet does not replace creating an explicit contention point. One hundred passes when requests actually ran sequentially do not prove race conditions were evaluated.

## 14. Reading and reporting results

A useful report provides enough data for others to understand what was proven:

```text
CASE: RL-09
POLICY: recovery-test-v1
TARGET: admission primitive, single subject scope
SETUP: capacity=5; active window; isolated namespace
TRAFFIC: 24 callers released at same barrier
TOPOLOGY: 2 application instances, shared budget store
OBSERVED: allow=5; throttle=19; unavailable=0
SIDE_EFFECT_CHECK: only 5 admitted tasks reached test sink
TIMEOUT_OR_EXCEPTION: 0
RESULT: PASS for admission invariant in tested configuration
```

Do not fill out template results if the test has not actually been executed. When an illustrative test is newly written or checked only on one instance, state that scope clearly. A primitive PASS does not automatically translate into a PASS for endpoints, multi-region setups, or provider behavior.

An example bug requiring specific description: "With a five-attempt subject quota, 24 requests across two instances created eight delivery intents in the same window; HTTP still returned the generic message." This phrasing clarifies impact and reproduction conditions far better than "rate limit bypassed."

After fixing the implementation, rerun the reproduction case and neighboring related cases: sequential threshold, concurrency, expiration, store failure, and legitimate user availability. Requirements outside the executed test scope must remain marked as unproven.

## 15. Practice exercises

**Scenario A — Proper 429 yet SMS still sent.** The API calls the provider before consulting the limiter. Write an oracle counting provider calls and committed intents. Identify where the bug originates, the admission ordering that must be protected, and how to prove blocked requests no longer trigger new deliveries.

**Scenario B — Every instance is "correct."** Two instances keep separate counters, each granting five attempts on the same subject. Design a test with verifiable routing, state the maximum observable result under that model, and pinpoint which system-wide quota invariant is violated.

**Scenario C — Resend refreshes guessing rights.** A challenge has five wrong attempts, yet resending clears the attempt counter. Design a sequence of wrong guesses, resend, and further guesses; distinguish the challenge budget from subject and delivery budgets to choose pass conditions matching policy.

**Scenario D — Store incremented, client unaware.** Inject a timeout after the store applies admission. Compare retries with idempotency against retries using a new request ID. State what data must be observed to avoid both double-charging and improper refunds.

**Scenario E — Victim blocked from recovering.** An unauthenticated caller exhausts the initiation budget. Test the login path with existing credentials, redeeming an already issued valid token, and alternative recovery options per policy. Distinguish reasonable operation throttling from unintended account lockout.

A test suite achieves its objective when it ties each budget to trust boundaries, time algorithms, decision points, and protected effects. What matters is the count of actually authorized actions and subsequent account state, alongside evidence that legitimate users still experience designed behavior.
