# Diagnosing Unstable Results Caused by Sessions, Time, and Changing Data

## 1. Why Does the Same Security Check Yield Different Results?

In a DevSecOps pipeline, one DAST run might report **BOLA/IDOR**, while the next reports no issues. An API call might return `200 OK` initially and `401 Unauthorized` later without any code edits. A test probing a resource owned by another user might return `403` today, `404` tomorrow, or `200` when another job modifies test data. None of this proves the scanner randomly "works sometimes and breaks sometimes."

Test outputs depend not only on **code and deployed builds**, but also on **login session state, request timing, underlying data, execution order, runtime environment, and actual scope**. Failing to control and record these variables leads to two opposite mistakes:

- **Missing real bugs (false negatives):** the scanner no longer reaches authenticated endpoints because its token expired, yet the dashboard still reads "0 High alerts."
- **Raising false alerts or wrong conclusions:** a test expects Student A to read item A, yet fixture A was deleted; `404` gets misread as an authorization pass or error.

This lesson belongs to the **Operational Optimization** chapter of module `DEVSECOPS_SAST_DAST`. Under module goals, learners distinguish **SAST** from **DAST**, read/verify vulnerabilities, and integrate **Semgrep, CodeQL, and OWASP ZAP** with CI/CD. Here the focus is **diagnosing instability in test evidence**, not silencing scanners by hiding alerts.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish real bugs, false positives, false negatives, fixture errors, expired sessions, timeouts, and untested regions.
2. Identify how cookies, JWTs, CSRF, refresh tokens, SSO, session fixation, and logouts affect DAST.
3. Analyze system clocks, expirations, rate limiting, caches, schedules, and async processing behind shifting outcomes.
4. Manage test data with explicit owners, tenants, business states, versions, and lifetimes.
5. Build **preconditions, positive/negative controls, and postconditions** to avoid "false-green" tests.
6. Collect minimal logs and metadata sufficient to isolate root causes without leaking cookies, tokens, or real data.
7. Isolate causes by **changing one variable at a time** and rerunning on controlled snapshots/fixtures.
8. Design testable Java/Spring code with injected `Clock`s and synthetic-data integration tests for reproducibility.
9. Know when ZAP/dynamic API tests are needed, when Semgrep/CodeQL are needed, and when the only honest verdict is **INCONCLUSIVE**.
10. Feed execution state, authenticated coverage, data integrity, and triage verdicts into CI/CD quality gates.

## 2. Causal Model of a Scan Run

### 2.1. Outcomes Are Not Simply a Function of Source Code

A conceptual model:

\[
\mathrm{Result} = f(\mathrm{Build},\mathrm{Tool},\mathrm{Rules},\mathrm{Scope},\mathrm{Identity},\mathrm{Session},\mathrm{Clock},\mathrm{Data},\mathrm{Runtime})
\]

Where:

| Variable | Example | Common Impact |
| --- | --- | --- |
| **Build** | Commit SHA, JAR/container digest | Different APIs, fixes, feature flags, or routing |
| **Tool** | ZAP version/add-ons, runner | Crawling behavior, timeouts, parsers, alerts |
| **Rules** | Scan policy, query pack, suppressions | Which checks run and their severities |
| **Scope** | Host/path/method/role | Which endpoints are actually hit |
| **Identity** | Student A/B, Teacher, tenant | Access privileges and returned records |
| **Session** | Cookie, JWT, CSRF, refresh state | 200 flips to 401/302 upon expiration |
| **Clock** | Request timestamp, skew, TTL, timezone | Expirations, rate limits, valid time windows |
| **Data** | Fixtures, owners, state, record revision | 200/403/404, payloads, and postconditions |
| **Runtime** | DB replicas, queues, CDNs, proxies, concurrency | Eventual consistency, retries, caching |

Whenever runs disagree, first identify **which variable changed** rather than just comparing finding counts.

### 2.2. Causal Path Diagram

```mermaid
flowchart TD
    A["Exact source/build digest"] --> B["App runtime & routing"]
    C["Scanner version, rules, scope"] --> D["HTTP request sequence"]
    E["Actor & session state"] --> D
    F["Clock, rate & concurrency"] --> D
    G["Fixture data & transaction state"] --> B
    D --> B
    B --> H["HTTP responses + side effects"]
    H --> I["Scanner alerts / API assertions"]
    I --> J{"Controls & evidence complete?"}
    J -->|"No"| K["INCONCLUSIVE / diagnose"]
    J -->|"Yes"| L["Triage actual policy violation"]
```

Instability can strike **before the scanner starts** (bad seed data), **during execution** (session expiry, network timeout), or **after execution** (dashboard linking reports to the wrong build).

### 2.3. Three Concepts to Keep Distinct

| Concept | Meaning |
| --- | --- |
| **Reproducibility** | Ability to reproduce the same behavior when inputs, state, and conditions are controlled |
| **Determinism** | Given identical state and operations, observed outcomes remain stable within the model |
| **Coverage** | Which routes/methods/roles/states were genuinely exercised and verified |

A test that is "100% stable" because **it never manages to log in** is worthless. Conversely, a test that fails intermittently might be catching a real security race condition; never dismiss it as flaky without checking.

### 2.4. Never Treat One Lucky Passing Run as Ground Truth

Seeing `200, 200, 403` across three tries does not mean "33% false positive." You must check which user, token, object, timestamp, app instance, and backend logs applied. If the resource changed owner between runs 2 and 3, **the runs are no longer comparable**, not random outputs from identical inputs.

## 3. Classifying Symptoms Before Investigating

### 3.1. Symptoms and Competing Hypotheses

| Symptom | Competing Hypotheses to Test | Verification Evidence |
| --- | --- | --- |
| `200 → 401` | Token expired, cookie dropped, server session revoked, clock skew | Auth control `/api/me`, event logs, TTL |
| `200 → 302 login` | Session expired, redirect rule changed, browser omitted cookie | Redirect `Location`, `Set-Cookie`, session history |
| `403 → 200` | Role/owner changed, stale permission cache, authorization bug | Subject, object owner revision, policy version |
| `404 → 200` | Newly seeded data, replica lag, soft-delete/restore, route version | Record existence/version, DB/replica logs |
| `200 → 404` | Fixture cleaned up, TTL expired, other job deleted it, ID collision | Data inventory, cleanup logs, owner |
| Intermittent `429` | Rate limits, WAF, shared identity/IP, retries | Request volume, `Retry-After`, counters |
| Variable `500/502/503` | App/DB/queue load, pod restarts, upstream health | Correlation IDs, resource metrics |
| ZAP drops to 0 alerts after prior findings | Unauthenticated, missing scope, config shift, tool error | Scan completion, reached routes, rules/versions |
| CodeQL finding disappears | Source/query pack/extractor/build changed, or actual fix | Commit, database ID, query pack version |
| Async tests fail depending on timing | Queue lag, eventual consistency, race/ordering | Job state, event timestamps, bounded polling |

**An HTTP status alone never proves root cause.** `404` could be privacy-by-obscurity policy, a missing object, a wrong route, or an unsynced replica. Positive controls are essential.

### 3.2. Test Outcome Differs from Tool Execution Status

| Dimension | Example Values |
| --- | --- |
| Execution | `completed`, `partial`, `canceled`, `tool_error` |
| Authentication | `verified`, `expired`, `unknown` |
| Data fixture | `valid`, `missing`, `mutated`, `unknown` |
| Coverage | `complete_in_scope`, `partial`, `not_reached` |
| Finding | `confirmed`, `suspected`, `false_positive`, `not_applicable` |
| Gate | `PASS`, `FAIL`, `INCONCLUSIVE` |

A scan whose **execution completed** can still carry `authentication=expired` and `coverage=partial`. It **must not PASS** merely because the process exited 0 or a report file exists.

### 3.3. Keep an Event History Instead of a Binary "Green/Red" Snapshot

```text
Run R1:
  build B1, user A, fixture F1 revision 3
  token valid, /api/me 200
  /api/submissions/102 -> 403

Run R2:
  build B1, user A, fixture F1 revision 3
  token expired, /api/me -> 302 login
  /api/submissions/102 -> 302 login

Run R3:
  build B1, user A, fixture F2 revision 4
  token valid, /api/me 200
  /api/submissions/102 -> 404 (record removed)
```

These three runs occurred under **different system states**. Never compare R1, R2, and R3 as three repetitions of the same test case.

## 4. Managing Login Session Lifecycles

### 4.1. A Web Session Has Multiple Layers

Depending on the system, authentication may involve:

- Server-stored stateful session cookies.
- Access tokens / JWTs carrying claims and expirations.
- Refresh tokens with rotation/revocation flows.
- CSRF tokens bound to cookies or forms.
- OAuth/OIDC browser redirects, ID tokens, nonces, and state.
- Sessions stored in Redis or databases, subject to independent eviction/expiry.
- Permission caches and roles in the IdP/service.
- Browser/device cookie policies: `SameSite`, `Secure`, domain/path.

**Still sending a token does not mean the server still accepts it.** A JWT may remain unexpired while the account was locked; server sessions get revoked; refresh tokens rotate. Conversely, receiving HTTP `200` on a login page proves nothing about being authenticated.

### 4.2. The Session-Loss Instability Loop

```mermaid
flowchart LR
    A["Login test account"] --> B["Valid session"]
    B --> C["Requests / crawler"]
    C --> D{"Session still valid?"}
    D -->|"Yes"| C
    D -->|"Expired / revoked"| E["401 / 302 / login HTML"]
    E --> F["Scanner sees less API coverage"]
    F --> G["Potential false-green result"]
    B --> H["Logout / lockout / refresh rotation"]
    H --> E
```

A crawler might accidentally hit a logout link. Another job sharing **the same test account** might log out or rotate the refresh token. Sequential and parallel runs then yield completely different results.

### 4.3. Identity Verification "Canaries"

Before and during an authenticated DAST run, send an **authorized** request:

```http
GET /api/me HTTP/1.1
Host: learning-staging.example.test
Cookie: session=<redacted-test-session>
```

Expected response *in a synthetic environment*:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"subject":"studentA-test","tenant":"school-A","role":"STUDENT"}
```

Never assert only `status == 200`. Assert **subject, tenant, and role**; a login HTML page can also return 200. If the response is `302`, `401`, or a subject other than A, do not evaluate negative authorization tests under that session.

### 4.4. Minimum Session Preconditions

A valid BOLA test requires confirming:

1. Exact staging **environment and build**.
2. Test user A logged in and `/api/me` identifies A.
3. Token/cookie remains valid at request time.
4. Object B **genuinely belongs to B** and exists in the test DB.
5. A can read object A (positive control).
6. B can read object B (positive control).
7. A reading B is denied per business policy (negative control).

If steps 2–6 are missing, a `403`/`404` looks more like a broken test setup than working authorization.

## 5. Diagnosing Session Flakiness: Step-by-Step

### 5.1. Do Not Start by Stretching Expirations

A bad knee-jerk fix when ZAP hits login pages is setting `access_token_ttl` to days or turning off CSRF. That makes demos look "stable" while **weakening product security**. Instead, check:

- Did the scanner log in successfully at all?
- After how long did the session expire, and why?
- Did another job share the test account and rotate/revoke the token?
- Is ZAP sending cookies/tokens matching domain, path, and HTTPS?
- Did the server rotate signing keys, restart, or switch to non-shared session memory?
- Was an anti-CSRF token replayed after rotation?
- Was the account locked out due to request rates or auth failures?

**Right fix:** repair credential issuance/refresh in the sandbox, shorten or split scans into sized scenarios, or stabilize the test session store. Never disable production security controls to appease scanners.

### 5.2. Authentication Diagnostic Matrix

| Case | Test Identity | Check | Expected State | If Different |
| --- | --- | --- | --- | --- |
| AUTH-01 | Student A | Log in with test credentials | Session A valid | Check login flow, CSRF, IdP |
| AUTH-02 | Student A | `GET /api/me` right after login | 200, subject A | Wrong session or redirect |
| AUTH-03 | Student A | `GET /api/me` mid-scan | 200, subject A | Likely expired/revoked/rotated |
| AUTH-04 | Student A | `GET /api/me` end of scan | 200, subject A | Post-expiry coverage invalid |
| AUTH-05 | Student B | `GET /api/me` | 200, subject B | Cookie/identity leakage |
| AUTH-06 | Guest | `GET /api/me` | 401/403 per contract | Review auth enforcement |
| AUTH-07 | Student A | Independent logout test | Session A rejected afterward | Review revocation/lifecycle |
| AUTH-08 | Student A | Login after logout | Issues new session | State cleanup or browser cache |
| AUTH-09 | A/B in parallel | Two concurrent sessions | Both stay on right subjects | Shared cookie jar / refresh token |
| AUTH-10 | Student A | Scanner loses auth mid-test | Pipeline **INCONCLUSIVE** | Never mark PASS |

For every case, log **run ID, session alias, timestamp, request ID, and status**, never logging raw credentials or access/refresh tokens.

### 5.3. Lifecycle-Spanning Checks Instead of One Probe

Structure verification as:

```text
T0: Provision studentA-test + fixture A/B
T1: Login A -> validate /api/me
T2: Execute approved request set #1
T3: Validate /api/me again
T4: Execute approved request set #2
T5: Validate /api/me again
T6: Compare coverage and completed status
```

If `T3` returns 302 login, all findings/absences **after T3** lack valid coverage. Requests before T3 may still stand as valid evidence if controls passed, yet **the overall run cannot be called successful**.

### 5.4. Cross-Job Session Reuse

A classic CI failure:

- Jobs A and B share `studentA-test` and one cookie jar on a shared runner.
- Job A refreshes its token, invalidating the old refresh token.
- Job B loses its session mid-crawl.
- Random retries look like "scanner flakiness."

Remediation:

1. Provision **dedicated accounts per run or concurrency lane** when supported.
2. Isolate cookie jars/session stores; never share credentials casually.
3. Generate test credentials safely via approved provisioning/fixtures.
4. Let only the session's owner clean up / log out, preventing cross-job revocations.
5. If a shared account is unavoidable, serialize jobs that mutate sessions.
6. Probe `/api/me` before and after each scenario group.

### 5.5. CSRF and Tokens in Replayed Requests

Suppose an app issues a fresh CSRF token after every mutation. If Repeater or a crawler replays an older request, the server returns `403`. That may mean **CSRF protection is working**, not object-level authorization failure. Confirm tokens belong to the active session, follow the proper fetch flow, and aren't reused stale. Never strip CSRF headers or disable middleware to push scans through; configure proper auth/CSRF handling inside the **authorized test environment**.

### 5.6. SSO/MFA and Browser Sessions

Under OAuth/OIDC, tokens depend on `state`, `nonce`, redirect URIs, and issuers. A passing browser login will not authenticate an API scanner if the HTTP client drops cookies/sessions. MFA or conditional access policies can challenge one run and skip another. In CI, use **test tenants / IdP stubs or owner-designed test-only mechanisms**; avoid checking long-lived refresh tokens into repositories. When login cannot be automated safely, mark authenticated DAST coverage as **unavailable**.

## 6. Time as an Input to Security Testing

### 6.1. Distinguishing Kinds of Time

| Concept | Meaning | Testing Risk |
| --- | --- | --- |
| Wall clock | UTC/calendar date-time | Machine skew, DST, timezones |
| Monotonic clock | Elapsed intervals immune to wall-clock jumps | Wrong clock source breaks timeouts |
| Business time | Submission deadlines, grade release dates, enrollment windows | Allow/deny logic flips at boundaries |
| Token validity | `iat`, `nbf`, `exp`, or session TTL | 401/403 depending on timestamp |
| Cache TTL | Lifetime of cached data/permissions | Some requests read stale data |
| Rate-limit window | Sliding/fixed windows or token buckets | 429 after bursts |
| Async processing time | Queue delays, retries/backoff, worker schedules | 202 before final state exists |

All seven can interact in one scenario. A test holding source/build/role constant will still flip outcomes if run **before vs after a submission deadline**.

### 6.2. UTC Instants, Offsets, and Timezones

For security events, store **UTC timestamps** with explicit offsets, e.g.:

```text
2026-12-07T14:00:00Z
2026-12-07T21:00:00+07:00
```

Both strings can represent **the exact same instant**. A bare `2026-12-07 21:00` without a timezone is ambiguous. For local submission deadlines, enforce a **policy zone ID**, such as `Asia/Ho_Chi_Minh`, alongside DST rules if operating across regions. Never compare `LocalDateTime` from server A with `Instant` from server B while dropping timezone context.

### 6.3. Token `exp` and `nbf`

Standard JWT claims often include:

- `iat`: time token was issued.
- `nbf`: not valid before this time.
- `exp`: time token expires.

JWT `NumericDate` values represent seconds since the UTC epoch, **not milliseconds**. Mixing milliseconds and seconds creates wildly skewed expirations. Tokens must pass **signature, issuer/audience, and policy time validation**; never edit real token claims to "rescue" a test.

Conceptual example:

```text
Token issued at:        2026-12-07T14:00:00Z
Token expires at:       2026-12-07T14:15:00Z
Scanner starts:         2026-12-07T14:10:00Z
Scanner later requests: 2026-12-07T14:20:00Z

Expected:
  Earlier requests may have authenticated coverage.
  Later requests may fail because token is expired.
```

**Never classify expired-token rejection as an authorization bug.** For findings in other scenarios, refresh a valid token and retest rather than disabling expiration checks.

### 6.4. Clock Skew Across Hosts

Suppose the gateway tracks UTC accurately while app instance B runs 90 seconds fast. A token near `nbf`/`exp` succeeds at instance A yet fails at B. Requests across a load balancer then alternate `200, 401, 200, 401`.

Diagnostic sequence:

1. Measure and record clock drift via infra monitoring **without leaking secrets**.
2. Log instance/pod IDs server-side rather than relying on potentially absent response headers.
3. Inspect token lifetimes from **permitted metadata**, never logging raw tokens.
4. Compare request dispatch time against gateway/app validation time.
5. Verify time synchronization (NTP or equivalent) is healthy.
6. Use clock leeway strictly within **security policy** when needed—never widen it indefinitely to hide drifting hosts.

### 6.5. Business Deadlines Cause Expected Behavior Shifts

Suppose submissions are allowed before `deadline` and locked afterward:

```text
Before deadline:
  POST /api/submissions -> allowed for enrolled Student

At/after deadline:
  POST /api/submissions -> denied unless policy grants extension
```

Differing outcomes at two instants can be **exact intended behavior**. Bind test expectations to timestamps and policies. Inject a fixed `Clock` in unit/integration tests; end-to-end DAST should use controlled test fixtures / test server clocks or suitably scheduled scenarios—never altering production clocks.

### 6.6. Rate Limits and Lockouts Making Scanners Look Erratic

Under sustained scanner traffic, responses can shift:

```text
Request 1..N-1: 200 or 403 per policy
Request N:      429 Too Many Requests
Following:      429 / 403 / captcha depending system
```

This may be a defense layer working properly. Never evade WAFs/rate limits or rotate IPs to "clean up" scans on unauthorized systems. In sandboxes, stay within owner-approved quotas, pace requests, obey `Retry-After` when sent, isolate runs/accounts, and log events. When rate limits block target endpoints, mark coverage **partial/INCONCLUSIVE**, not zero vulnerabilities.

## 7. Making Time-Dependent Tests Reproducible in Java/Spring

### 7.1. Inject `Clock` Instead of Calling Global System Time

Testable design:

```java
import java.time.Clock;
import java.time.Instant;
import org.springframework.stereotype.Service;

@Service
public final class SubmissionDeadlinePolicy {
    private final Clock clock;

    public SubmissionDeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean maySubmit(Instant deadline, boolean extensionGranted) {
        if (extensionGranted) {
            return true;
        }
        return Instant.now(clock).isBefore(deadline);
    }
}
```

In production, a bean supplies UTC time:

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ClockConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Not all time logic must share a single bean; the principle is **having an injectable time source controllable in tests**. Avoid scattering `new Date()` calls that force tests to depend on wall-clock execution time for boundary checks.

### 7.2. Testing Before, At, and After Deadlines Precisely

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubmissionDeadlinePolicyTest {
    private static final Instant DEADLINE =
        Instant.parse("2026-12-07T14:00:00Z");

    private static SubmissionDeadlinePolicy at(String instant) {
        Clock fixed = Clock.fixed(Instant.parse(instant), ZoneOffset.UTC);
        return new SubmissionDeadlinePolicy(fixed);
    }

    @Test
    void beforeDeadlineIsAllowed() {
        assertTrue(at("2026-12-07T13:59:59Z")
            .maySubmit(DEADLINE, false));
    }

    @Test
    void atDeadlineIsDenied() {
        assertFalse(at("2026-12-07T14:00:00Z")
            .maySubmit(DEADLINE, false));
    }

    @Test
    void afterDeadlineIsDenied() {
        assertFalse(at("2026-12-07T14:00:01Z")
            .maySubmit(DEADLINE, false));
    }

    @Test
    void extensionMayAllowLateSubmission() {
        assertTrue(at("2026-12-07T14:01:00Z")
            .maySubmit(DEADLINE, true));
    }
}
```

This example models a **hypothetical policy**: at the exact deadline, submission is denied absent an extension. Real products must specify `<` vs `<=` in business specs. Fixed-clock unit tests do not prove other API authorization checks hold; pair them with service/controller integration tests covering actors and states.

### 7.3. Measure Timeouts Using Monotonic Sources

When measuring **elapsed duration** of an operation, use a monotonic time source such as `System.nanoTime()` (or an equivalent abstraction), not the difference between two wall-clock instants vulnerable to NTP jumps. `Clock.fixed` fits **business-time tests**, not necessarily testing real timeout progress inside code.

### 7.4. Checking Clocks Across All Layers

A unit test using `Clock.fixed` in a Service does not force gateways, databases, schedulers, or IdPs onto that same clock. End-to-end tests should:

- Mock/stub time-dependent dependencies where authorized.
- Or provision fixtures with expirations far enough out to avoid accidental boundary hits.
- Test real boundaries via dedicated test suites.
- Record timezones and clocks across servers, gateways, and test runners.
- Never alter production OS clocks to run DAST.

## 8. Changing Data Is Also a Critical Input

### 8.1. Why Security Tests Depend Heavily on Data

BOLA checks depend on who owns a resource. Workflow checks depend on whether a submission is `DRAFT`, `SUBMITTED`, or `GRADED`. Cache/response checks expect predictable payloads. If fixtures mutate mid-run, identical requests no longer test identical business states.

Example:

```text
Run R1:
  submission 102 -> owner studentB; state SUBMITTED
  studentA reads 102 -> 403 (expected)

Run R2:
  submission 102 -> deleted by cleanup job
  studentA reads 102 -> 404 (not the same authorization test)

Run R3:
  submission 102 -> reassigned to studentA
  studentA reads 102 -> 200 (may be correct for the new ownership)
```

You cannot call R2 or R3 "scanner missed/discovered BOLA" without verifying fixture revisions.

### 8.2. Types of Data Drift

| Drift Type | Source | Impact |
| --- | --- | --- |
| **Seed mismatch** | Setup assigns wrong owner/tenant/role | Invalid positive/negative controls |
| **Cleanup race** | Another job deletes records mid-scan | Intermittent 404s |
| **TTL/expiration** | Fixture/session/cache expires | Missing resources, 401s |
| **Workflow transition** | Another test submits/grades item | 409/403 depending on state |
| **Concurrent mutation** | Two workers update the same object | Last-write-wins, stale revisions |
| **Replication lag** | Write primary, read lagging replica | 404 / stale state |
| **Cache drift** | Caching by URL without tenant key | Stale or cross-user data |
| **Auto-generated IDs** | Retries generate different IDs | Hardcoded resource IDs break |
| **External sync** | Background import/ETL alters records | Test preconditions drift |
| **Migration/defaults** | New schema deploy or seed script | Queries return different rows |

### 8.3. Use Stable Fixture Identities, Not Hardcoded Numeric IDs

Avoid writing:

```text
GET /api/submissions/102
assert status == 403
```

without confirming `102` exists and belongs to Student B. Better:

```text
fixture = createSubmission(owner = studentB, state = SUBMITTED)
assert loadFixture(fixture.id).owner == studentB

assert studentB.GET(fixture.id) == expected_allow
assert studentA.GET(fixture.id) == expected_deny

cleanup(fixture.id) only after assertions finish
```

Fetch IDs **from the freshly seeded data** bound to the run ID; never share mutable resources across CI jobs that might collide.

### 8.4. Managing Test Data Lifecycles

Each run can track:

- `run_id` and fixture namespace/prefix.
- Dedicated test accounts/tenants.
- Dataset or seed revision.
- Logical resource keys alongside owner/role/state.
- Creation timestamp and expected expiry.
- Cleanup status and postconditions.
- DB/schema version and migration revision.

Never store real PII; use **synthetic data**. Manifests can record hashes or non-sensitive fixture identifiers, ensuring identifiers never expose real user IDs or tokens.

### 8.5. Transaction Isolation and Data Visibility

A Spring test annotated `@Transactional` rolls back changes when the test exits. If DAST runs **outside that transaction**, the scanner never sees uncommitted fixtures—or sees them only after commit. Conversely, premature auto-cleanup after seeding can delete data before requests arrive.

When integrating DAST:

1. Seed inside a **committed transaction** and confirm readability via API.
2. Execute tests with isolated sessions/accounts.
3. Verify final outputs and post-test state.
4. Clean up only after all assertions finish.

Never treat a transaction-rolled-back unit test fixture as persisting across a ZAP scan.

## 9. Runtime Causes: Caches, Replicas, Queues, and Request Ordering

### 9.1. Eventual Consistency Can Be System Design

Suppose an export API accepts a request:

```http
POST /api/exports HTTP/1.1
Host: learning-staging.example.test
Content-Type: application/json
Cookie: session=<redacted-test-session>

{"lessonId":42}
```

Server responds:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-test-17","status":"PENDING"}
```

Acceptance **does not mean the export finished**. Reading status immediately may show `PENDING`; reading seconds later shows `DONE`. That is normal queue progression, not DAST scanner instability.

**Note:** this POST example applies only to authorized sandboxes with cleanup. This lesson neither requests nor performs real export actions.

### 9.2. Separate Acceptance from Terminal State

| Phase | Observed Status | Appropriate Assertion |
| --- | --- | --- |
| Request accepted | `202` and job ID | Job created per policy |
| Queued | `PENDING`/`QUEUED` | Do not assert business success/failure yet |
| Running | `RUNNING` | Wait within test deadline |
| Completed | `SUCCEEDED` | Output/ownership/postconditions match |
| Failed | `FAILED` | Error contract and cleanup hold |
| Timed out | No terminal state within budget | **INCONCLUSIVE** if evidence lacks |

For authorization, test **who can view status/output**, not only who can enqueue jobs. Background workers often run under privileged service accounts and must preserve tenant isolation.

### 9.3. Bounded Polling Instead of Fixed Sleeps

One pattern:

```text
deadline = monotonic_now() + approved_test_timeout

repeat:
  response = GET job_status with the same verified test identity
  if response.status is terminal:
    assert authorized ownership and business postconditions
    stop
  if monotonic_now() >= deadline:
    record INCONCLUSIVE with last state and request IDs
    stop
  wait an approved short interval with bounded backoff
```

Never hardcode `sleep 10s` assuming all queues drain in time. Never poll infinitely or ignore `429 Retry-After`. Bounded polling enforces **deadlines, max request counts, logging/redaction, and stop rules**.

### 9.4. Data Caches and Permission Caches

A subtle bug often misjudged:

1. Student A has access to course X.
2. A's permission is revoked.
3. Instance 1 serves a stale permission cache and returns `200`.
4. Instance 2 already invalidated and returns `403`.

This can be a **real authorization revocation consistency vulnerability** if policy mandates immediate or tight-SLA revocation. Never wave away alternating `200/403`s as flaky tests merely because caching exists.

To classify accurately, determine:

- Policy SLA for permission revocation.
- Whether cache keys include subject, tenant, resource, and role/version.
- Cache invalidation events/TTLs.
- Which app instance handled each request.
- Database source-of-truth and revision.
- Proof the grant was revoked prior to the request.

If policy allows bounded eventual consistency, assert within that window; otherwise treat violations as a security finding.

### 9.5. CDN/Browser Caches and Identity Leakage

When private responses omit cookie/authorization/tenant from cache keys or carry misconfigured `Cache-Control`, Student A can receive Student B's data. Such leaks appear sporadically across cache hits/misses and TTL boundaries. Never "stabilize" tests by disabling caches and closing the bug if production still caches. Verify:

- Final response headers emitted through gateway/CDN.
- Cache keys and `Vary` headers per response class.
- Exact conditions under which one user sees another's response.
- Build/deployment and cache state.
- Positive and negative tests across both cache hits and misses.

### 9.6. Race Conditions and Execution Ordering

Two jobs updating one record can interleave:

```text
Worker A: mark submission as GRADED
Worker B: revoke grading permission
Request C: read grade during transition
```

Outcomes depend on interleaving. If a rare interleaving permits a security leak, **reproduce the race and fix the invariant**—never merely serialize tests to make reports green. Conversely, if two tests collide only because they share **the same fixture ID** outside product design, per-run data isolation fixes the test infra.

### 9.7. Model for Separating "Flaky Infra" from "Real Bugs"

| Condition | Likely Conclusion |
| --- | --- |
| Two independent tests share a fixture; A's cleanup deletes B's data | Test isolation defect |
| Permission revoked yet app keeps granting access past policy SLA | Possible security bug |
| Queue works within SLA yet test asserts right after `202` | Test timing defect |
| Private response leaks to another user on cache hit | Possible security bug |
| Scanner lacks auth so requests return login page | DAST coverage gap |
| Backend throws 500 under peak load | Runtime reliability defect; assess security impact too |

Investigate **the underlying postcondition**, never using "flaky" as a substitute for analysis.

## 10. Reproduction Playbook: Lock Variables Before Retesting

### 10.1. Controlled Reproduction

A concise investigation workflow:

1. **Freeze evidence:** preserve run ID, build digest, tool/ruleset versions, and sanitized logs.
2. **Pinpoint the failed assertion:** status, body, role, object owner, or postcondition?
3. **Verify execution:** did the scan complete, or time out/cancel/error?
4. **Verify scope:** exact host, method, route, account, tenant, and build?
5. **Verify session:** `/api/me` before/during/after checks.
6. **Verify timing:** token TTL, business deadlines, skew, rate-limit windows.
7. **Verify data:** fixture existence, owner, state, revision, timestamps, cleanup.
8. **Check runtime:** instance/pod, queues, DB/caches, proxies/redirects.
9. **Change one variable only:** e.g., issue a fresh token while holding source/data/queries fixed.
10. **Repeat under identical conditions:** gather representative observations without deleting failed runs.
11. **Classify and fix:** test infra, tool config, runtime bug, or confirmed security defect.
12. **Regression-retest** and document any remaining untested scope.

### 10.2. Pinning a Test Vector

```yaml
test_vector:
  scenario_id: "BOLA-READ-002"
  source_commit: "record-actual-commit"
  artifact_digest: "record-actual-artifact"
  target_origin: "https://learning-staging.example.test"
  method: "GET"
  path_template: "/api/submissions/{id}"
  actor_alias: "studentA-run42"
  actor_tenant: "school-A"
  resource_alias: "submission-owned-by-B-run42"
  expected_owner: "studentB-run42"
  required_state: "SUBMITTED"
  expected_access: "DENY"
  auth_control: "/api/me returns studentA-run42"
  data_precondition: "B can read resource B"
  tested_at: "record-actual-UTC-instant"
```

This is a **self-defined manifest**, not default ZAP output. Replace `record-actual` values from real runs when executing; never fabricate `test_passed=true` without running.

### 10.3. The "One Variable at a Time" Rule

Suppose `403` appears intermittently on an endpoint. Never change session, fixture, app build, and scanner version **simultaneously** and claim a fix. Sequence runs cleanly:

| Run | Build | Session | Fixture | Objective |
| --- | --- | --- | --- | --- |
| R0 | B1 | Session A-old | F1 | Reproduce symptom |
| R1 | B1 | Session A-new | F1 | Test session hypothesis |
| R2 | B1 | Session A-new | F1 reset | Test data hypothesis |
| R3 | B1 | Session A-new | F1 reset | Test run timing/concurrency |
| R4 | B2 | Session A-new | F1 reset | Only post-fix, verify source change |

When rerunning, use safe test identities/fixtures and track the exact new **session alias**. Never "renew" tokens by disabling signature verification, stretching TTLs indefinitely, or using production credentials.

### 10.4. Mandatory Negative and Positive Controls

Suppose an API allows Owner B to read B and forbids A from reading B. A negative test is valid only alongside:

```text
Preconditions:
  resource B exists, owner B
  A authenticated as A
  B authenticated as B

Positive controls:
  B reads B -> expected allow
  A reads A -> expected allow

Negative assertion:
  A reads B -> expected deny

Postconditions:
  no unintended disclosure, mutation or async side effect
```

If "B reads B" fails, classify **fixture/auth/setup failure** rather than letting "A reads B" claim PASS.

### 10.5. Repeat Identical Inputs Without Hiding Mutating Data

Running the same test 10 times on shared staging while other CI jobs mutate records does not measure code reliability. Enforce:

- Per-run isolated tenants/DB namespaces or fixtures.
- Idempotent state resets.
- Record versions logged before and after each run.
- App/DB log correlation to detect unexpected mutations.
- Concurrency caps for suites touching global state.

If data cannot be isolated, acknowledge comparison limits and mark **INCONCLUSIVE** whenever preconditions break.

## 11. Collecting Minimal Yet Traceable Evidence

### 11.1. Recommended Fields

| Group | Fields |
| --- | --- |
| Run | `run_id`, scenario ID, CI job ID, attempt |
| Revision | Commit SHA, artifact digest, feature flag/profile |
| Scanner | Name/version, policy/config revision, query/ruleset version |
| Scope | Origin, route, method, user/role/tenant, excluded paths |
| Authentication | Session alias, auth-verified timestamps, expiry class |
| Time | UTC request/response timestamps, monotonic elapsed, skew evidence |
| Fixture | Dataset revision, resource alias, owner, state, row version |
| Runtime | Request ID/trace ID, instance, DB/cache/queue correlation |
| Result | Status, normalized response class, side effects, assertions |
| Completion | Completed/partial/canceled/error; reached/verified counts |
| Decision | Confirmed/suspected/FP/coverage gap, next action, owner |

You do not need full raw HTTP archives to diagnose most flakiness. **Collect minimally, sanitize, and apply retention/access controls.**

### 11.2. A Sufficiently Detailed Manifest

```yaml
assessment:
  run_id: "DAST-LAB-RUN-042"
  scenario_id: "BOLA-READ-002"
  attempt: 2
source:
  commit: "actual-commit"
  artifact_digest: "actual-image-digest"
target:
  environment: "isolated-staging"
  origin: "https://learning-staging.example.test"
  route: "GET /api/submissions/{id}"
actor:
  alias: "studentA-run42"
  tenant: "school-A"
  auth_verified_before: true
  auth_verified_after: true
  raw_token_recorded: false
time:
  request_utc: "record-actual-time"
  response_utc: "record-actual-time"
  elapsed_ms: "record-actual-duration"
  server_clock_skew_ms: "measured-or-unknown"
data:
  resource_alias: "submission-B-run42"
  expected_owner_alias: "studentB-run42"
  expected_state: "SUBMITTED"
  seed_revision: "fixture-rev-7"
  precondition_confirmed: true
scanner:
  tool: "ZAP"
  version: "record-actual-version"
  config_revision: "approved-revision"
execution:
  state: "completed"
  in_scope: true
  authenticated_route_reached: true
  assertions_executed: true
finding:
  observed_status: "record-actual-status"
  expected: "deny"
  classification: "needs-triage"
```

Never treat illustrative values like `completed`/`true` as measured results. In live runs, populate them from logs, assertions, and provenance-backed reports; hand-written YAML does not prove a scan happened.

### 11.3. Protecting Sensitive Data During Debugging

Avoid recording:

- `Authorization` headers or raw `Cookie`s.
- Refresh/access tokens, CSRF secrets, full JWTs.
- Passwords, private keys, cloud credentials.
- Full requests/responses containing real names, grades, or submission contents.
- Personal identifiers and trace URLs carrying session tokens.

Prefer aliases and randomized test-internal identifiers, approved log fingerprints, and redaction before pushing to ticket/artifact stores. Even a token fingerprint can be sensitive if it correlates a user across sessions; evaluate against policy before logging.

### 11.4. Reconciling Timestamps Across Logging Systems

If CI runner logs `14:03:01Z`, gateway logs `14:02:59Z`, and app logs `14:03:02Z`, event ordering looks inverted due to clock skew. Combine:

- Correlation/trace IDs.
- Event sequence numbers or monotonic durations within one process.
- UTC timestamps with explicit offsets.
- Clock sync status and estimated skew.

Never conclude a request "arrived before revocation" solely from two timestamps recorded on unsynchronized hosts.

## 12. Stable Error Classification and Security Verdict Rules

### 12.1. Do Not Confuse Tool Errors, False Positives, and False Negatives

| Condition | Classification | Action |
| --- | --- | --- |
| ZAP unauthenticated; 0 alerts | Auth coverage gap | Fix auth flow, retest |
| Query config parse error | Tool error | Fix config, never mark PASS |
| Resource B does not exist | Invalid fixture/precondition | Re-seed, confirm B reads B |
| Session A expired mid-test | Incomplete authenticated coverage | Refresh/re-auth safely, retest |
| 429s masked final steps | Rate-limit/coverage gap | Tune scan rate per policy |
| CodeQL alerts source→sink yet code unreachable | Candidate FP / non-applicable needing review | Verify flow/runtime policy |
| A reads B's real data against policy | Confirmed security defect if preconditions hold | **FAIL**, fix and retest |
| Scanner silent yet API test proves BOLA | Confirmed defect, automation coverage limit | **FAIL**, improve test logic |
| Test failed due to business deadline | Expected behavior if policy specifies | Pin time fixtures, fix test |
| Access revoked yet old instance serves past SLA | Possible authz consistency defect | Investigate cache/replicas, fix invariant |

**False negative** on a rule only applies when the flaw falls within **that rule's expected detection scope** and the scanner executed properly. If ZAP missed an endpoint due to logout, never record "BOLA rule false negative."

### 12.2. Three Quality Gate States

| Situation | Sample Gate |
| --- | --- |
| Required controls complete, auth/data/time/scope valid, zero confirmed blockers | **PASS within scope** |
| Confirmed security blocker present, even if another run timed out | **FAIL** (with gaps noted) |
| Broken preconditions, expired auth, missing data, partial scan, tool error | **INCONCLUSIVE** if no blocker yet |
| Untriaged finding where policy requires pre-release verdict | **INCONCLUSIVE** or temporary hold per policy |
| Approved excluded route with compensating controls | Record N/A/gap per policy; never imply PASS |

A suspicious flaky test must never be disabled indefinitely to "stabilize the pipeline." Quarantining a test needs **owner, reason, expiry, alternative coverage, and a fix ticket**; if it's a mandatory security control, block release or enforce an approved equivalent check.

### 12.3. Evidence-Based Decision Flow

```mermaid
flowchart TD
    A["Finding / assertion changed"] --> B{"Run completed & scope valid?"}
    B -->|"No"| C["Tool/scope diagnostics<br/>INCONCLUSIVE if no blocker"]
    B -->|"Yes"| D{"Auth identity still valid?"}
    D -->|"No"| E["Session diagnostics<br/>re-auth + retest"]
    D -->|"Yes"| F{"Fixture & time preconditions valid?"}
    F -->|"No"| G["Data/clock diagnostics<br/>reset controlled fixture"]
    F -->|"Yes"| H{"Runtime side effect / policy violation?"}
    H -->|"Yes"| I["Potential/confirmed defect<br/>triage and FAIL if verified"]
    H -->|"No"| J["Compare tool version, rules,<br/>instance, cache, timing"]
```

This is a **diagnostic** decision flow, not an automated false-positive filter. Whenever evidence of a real vulnerability surfaces at any step, keep the finding and prioritize remediation instead of chasing a green test.

## 13. Operating OWASP ZAP DAST Under Continuously Changing State

### 13.1. A Valid Context Is Necessary, Not Sufficient

In ZAP, **Context** and **Scope** define target URLs/apps. However:

- Matching include paths does not prove endpoints are reachable as Student A.
- ZAP Spider finding a URL does not prove required methods and assertions ran.
- Exclude paths cut side-effect risk yet leave **untested gaps**.
- Context auth methods/users require explicit control requests to verify.
- Active scans generate high traffic that can expire tokens, trip WAF/rate limits, or mutate data.

When diagnosing unstable results, first verify the **effective context/scan config** inside the exact ZAP version, not merely Git config files.

### 13.2. Verification Order for a ZAP Run

```text
0. Owner approves sandbox, scope, user, rate and exclusions
1. Record source commit + deployment artifact digest
2. Provision isolated test users and fixture dataset
3. Validate canary auth requests for each required user
4. Start ZAP with reviewed Context and bounded scan plan
5. Confirm discovered paths, redirects and excluded routes
6. Monitor auth canary and request-rate boundaries during scan
7. Confirm scanner and passive scan jobs actually completed
8. Recheck auth canary and fixture integrity
9. Evaluate findings, positive/negative controls and gaps
10. Cleanup after evidence is recorded and tests finish
```

If step 3 fails, **never start active scanning hoping it creates a session**. If step 6 reveals mid-run session loss, preserve earlier valid evidence while concluding **partial authenticated coverage**.

### 13.3. Separating Three ZAP Reports

| Information Type | Examples | Question |
| --- | --- | --- |
| **Execution** | Completed jobs, errors, timeouts, cancellations, active progress | Did the tool actually finish? |
| **Coverage** | Reached hosts/routes/methods/users/flows | Did it reach the right targets? |
| **Findings** | Alert ID, risk, confidence, request/response | Which suspected issues need triage? |

All three need **separate fields**. A pipeline where ZAP raises zero alerts while hitting only `302 login` must never PASS authentication/authorization.

### 13.4. Automation Framework Config and Reproducibility

When using the ZAP Automation Framework per organizationally supported version/add-on:

- Record plan revision, ZAP version, add-ons, and job types.
- Record Context URLs, include/exclude paths, and users.
- Set appropriate time budgets, concurrency/request delays per job.
- Define app-appropriate auth verification.
- Watch job-specific overrides that can **supersede** global exclusions/session settings.
- Archive reports per attempt; never overwrite a failed run's evidence with a retry.
- Verify real URL scope after OpenAPI imports or crawler discovery.

Illustrative **policy description**, not an executable plan verbatim:

```yaml
zaf_operational_policy_example:
  environment: "isolated-staging"
  allowed_origin: "https://learning-staging.example.test"
  required_identity_controls:
    - "studentA via /api/me"
    - "studentB via /api/me"
  require_session_verified:
    before: true
    between_groups: true
    after: true
  forbid_active_tests_on:
    - "/api/payments/**"
    - "/api/notifications/send"
    - "/api/submissions/bulk-delete"
  max_scan_duration: "owner-approved"
  on_auth_loss: "mark_inconclusive_and_stop_affected_tests"
  on_rate_limit: "stop_or_backoff_within_approved_budget"
```

Do not mistake these keys for official ZAP schema keys; in production, express this policy through **actual Automation Framework fields and runner controls**, then verify effective behavior.

### 13.5. Detecting Session Loss from Responses

An untrustworthy run:

```text
10:00  GET /api/me -> 200 studentA
10:02  GET /api/submissions/101 -> 200
10:14  GET /api/me -> 302 /auth/login
10:15  GET /api/submissions/102 -> 302 /auth/login
10:18  ZAP finishes with 0 High alerts
```

**Step 10:15 did not test BOLA.** Instead of dismissing prior findings, re-auth/reseed where authorized and rerun A/B tests. If scans outlast token TTLs, split batches or configure supported auth refresh—never delete server-side TTLs.

### 13.6. Retries Must Never Mask Security Bugs

Retries help on classified transient network errors, yet risk:

- Retrying **POST/DELETE** causing duplicate side effects.
- Retrying after 401 silently switching actors/sessions.
- Retrying automatically until 200 arrives, masking rate limits, races, or bugs.
- Keeping only the last attempt, erasing the first attempt's failure evidence.

Rule: retry **only when idempotent/approved**, track attempt IDs, cap total time/request budgets, and re-verify identity and preconditions between attempts. For permission policies, one anomalous `200` post-revocation can be a real finding even if 9 retries returned `403`.

## 14. Are SAST Results Affected by Sessions, Time, and Data?

### 14.1. Don't Lump SAST and DAST Into One "Flaky" Bucket

**Semgrep** and **CodeQL** are static analyzers; they generally do not log into live APIs, so **expired session cookies or runtime DB fixtures** should not directly alter outcomes when analyzing the **same source snapshot**, ruleset/queries, and engine/build context.

Thus, if Semgrep/CodeQL alert counts shift while source supposedly didn't change, inspect:

| Factor | Semgrep | CodeQL |
| --- | --- | --- |
| Commit/source tree | Exact checkout and scanned files? | Database built from exact commit? |
| Tool version | CLI/engine version changed? | CLI/extractor/schema changed? |
| Rules | Registry pack / local rules revision shifted? | Query pack/suite/version shifted? |
| Source selection | Include/exclude, generated files, changed-file mode | Source root, language/module/build mode |
| Runtime context | No API session used by default | DB extraction may run build scripts |
| Build inputs | Mostly affects generated/scanned source | JDK, Maven/Gradle, profiles, source sets |
| Tool errors | Parse/timeout/partial scan | DB create/analyze errors and incompatible packs |

**Rule:** investigate SAST via **source/tool/rules/provenance**; investigate DAST via **session/time/data/runtime** as well. Never treat a stale CodeQL database by bumping JWT TTLs.

### 14.2. Semgrep: Ruleset Drift and Changed-File Mode

If Semgrep reported 15 findings yesterday and 8 today:

1. Compare commit SHA, working tree, and file scope.
2. Compare Semgrep CLI/engine versions.
3. Compare rule IDs and ruleset/registry revisions.
4. Compare local configs and exclusions.
5. Check all-files vs changed-files mode.
6. Inspect parse/tool errors and scanned file counts.
7. Compare baselines/suppressions if used.

Never call a vanished finding "fixed" if a file was excluded or a rule disabled. Use positive/negative fixtures to confirm detectors still work, especially when enabling new rules.

### 14.3. CodeQL: Databases Bind to Exact Snapshots

A CodeQL database holds facts extracted from **one source snapshot and build/extractor context**. Checking out commit B does not update commit A's database. Running queries on DB-A after checking out B still evaluates commit A.

For stable comparisons:

- Record CodeQL DB ID, commit SHA, source root, language, and build mode.
- Record CodeQL CLI/extractor, query pack, and suite versions.
- Never use DB-A as evidence for release B.
- Watch generated sources, submodules, and build profiles.
- When query packs change, compare results separately with fixed code.

### 14.4. SAST Does Not Verify Runtime Authorization Behavior

Semgrep may flag a `findById` pattern or CodeQL trace a dataflow, yet BOLA enforcement often depends on owners, tenants, course enrollments, and roles in the DB. Zero SAST findings never proves User A is denied object B. Therefore **fixture-backed API/integration tests** remain vital, especially under shifting time and data.

Conversely, if DAST failed to authenticate, never use `0 alerts` to dismiss an evidenced source/sink SAST finding. Each tool illuminates a distinct angle.

### 14.5. Proper Cross-Tool Perspective

```text
Source/build snapshot
    -> Semgrep ruleset/version
    -> CodeQL database + query pack
    -> Candidate findings and code locations

Deployed artifact + auth/session + clock + fixtures
    -> ZAP / API tests
    -> HTTP behavior and business postconditions

Triage:
    combine evidence without treating one missing result
    as proof that another result is false.
```

## 15. Designing Verifiable Test Data and Resets

### 15.1. Principles for Isolated Fixtures

A stable fixture set requires:

1. **Idempotent setup:** repeated seeding produces no unexpected duplicates.
2. **Unique namespace:** each CI run gets distinct tenant/resource prefixes.
3. **Explicit owner/state:** never inferred from numeric IDs or creation order.
4. **Committed setup:** data visible to runtime APIs outside test transactions.
5. **Version assertions:** data untouched by other jobs before testing.
6. **Positive controls:** authorized principals can read their own objects.
7. **Post-cleanup:** deletes only run-owned records without harming other runs.
8. **Safe failure:** if setup fails, negative tests abort and never report PASS.

### 15.2. Example Fixture Model

```yaml
fixture_plan:
  run_namespace: "ci-run-042"
  dataset_revision: "fixture-contract-v3"
  principals:
    - alias: "studentA-042"
      tenant: "school-A-042"
      role: "STUDENT"
    - alias: "studentB-042"
      tenant: "school-A-042"
      role: "STUDENT"
    - alias: "teacherA-042"
      tenant: "school-A-042"
      role: "TEACHER"
  resources:
    - logical_name: "submission-A"
      owner: "studentA-042"
      state: "SUBMITTED"
    - logical_name: "submission-B"
      owner: "studentB-042"
      state: "SUBMITTED"
  required_controls:
    - "A can read A"
    - "B can read B"
    - "A cannot read B"
    - "B cannot read A"
  cleanup:
    only_namespace: "ci-run-042"
    after_all_assertions: true
```

This is a **hypothetical specification** for setup/test harnesses, not native Spring/ZAP config. Real systems generate user/resource IDs at seed time and map them via manifest aliases rather than global hardcoded IDs.

### 15.3. Checking Data Before and After

Before tests:

```text
assert exists(submissionB)
assert owner(submissionB) == studentB
assert state(submissionB) == SUBMITTED
assert studentB.GET(submissionB) is allowed
assert studentA.GET(submissionA) is allowed
```

After negative tests:

```text
assert studentA.GET(submissionB) is denied
assert no B data disclosed
assert owner(submissionB) == studentB
assert state(submissionB) == SUBMITTED
assert no unexpected exports/messages/jobs created
```

If an ostensibly read-only GET fails postconditions because a resource mutated, investigate the app/harness rather than trusting the HTTP status alone.

### 15.4. Java/Spring: Service Authorization Test Example

Suppose a Service exposes:

```java
public SubmissionView findForViewer(
        String authenticatedSubject,
        String submissionId) {
    Submission item = repository.findById(submissionId)
        .orElseThrow(NotFoundException::new);
    if (!item.ownerId().equals(authenticatedSubject)) {
        throw new AccessDeniedException("Not allowed");
    }
    return SubmissionView.from(item);
}
```

Unit test using isolated fixtures:

```java
@Test
void deniesOtherOwnerWithStableFixture() {
    // Fixture is isolated and explicitly owned by B.
    Submission b = fakeRepository.insert(
        new Submission("fixture-B", "studentB", "SUBMITTED"));
    Submission a = fakeRepository.insert(
        new Submission("fixture-A", "studentA", "SUBMITTED"));

    assertEquals("fixture-B",
        service.findForViewer("studentB", b.id()).id());
    assertEquals("fixture-A",
        service.findForViewer("studentA", a.id()).id());

    assertThrows(AccessDeniedException.class,
        () -> service.findForViewer("studentA", b.id()));
}
```

Illustrative code assumes lab project classes/fixture builders; not standalone compilable Java. In real applications, never trust `authenticatedSubject` passed from request parameters; pull it from the **authenticated principal** established by security middleware. With JPA/EntityManager, ensure transactions flush and match test environment visibility.

### 15.5. Transaction Rollback vs External DAST

JUnit tests inside rolled-back transactions see uncommitted rows that external ZAP cannot see. When running HTTP DAST:

- Provision test data through **sandbox-only** admin endpoints or approved seed jobs.
- Commit fixtures before starting ZAP/API tests.
- Verify data via the exact runtime read path scanners will hit.
- Clean up afterward by run namespace with scoped rights.
- Never expose seed/cleanup endpoints to production users.

### 15.6. Long-Lived Shared Data Drifts Over Time

A staging DB shared for months rarely stays deterministic:

- Test students change roles.
- Submissions get graded.
- Course enrollments shift.
- Migrations alter default states.
- Retention jobs purge older records.

Prefer **ephemeral databases/namespaces** or controlled snapshot resets. Otherwise, check preconditions and record revisions on every run.

## 16. Anti-Patterns That Make Scanners Look "Stable" While Weakening Security

| Anti-Pattern | Why Wrong | Better Alternative |
| --- | --- | --- |
| Extending token TTL from 15 min to 30 days | Masks session issues; widens token leak window | Re-auth/refresh inside test workflow |
| Disabling CSRF across all environments | Alters tested behavior and weakens defense | Configure proper CSRF token capture |
| Disabling auth on staging for easy DAST | Stops reproducing real access behavior | Controlled test IdP/identities |
| Excluding every API returning 401/403 | Hides auth and BOLA targets | Fix authentication and fixtures |
| Retrying endlessly until PASS | Hides races/bugs and adds load | Bounded retries, preserve attempt history |
| Keeping only the final scan report | Destroys failure evidence | Keep all attempts with run IDs |
| Sharing one test account across 20 jobs | Cross-job rotation/revocation/rate limits | Per-run identities or serialization |
| Hardcoding ID `102` | Could belong to wrong owner or vanish | Per-run seeding using returned IDs |
| Asserting right after `202 Accepted` | Queue hasn't processed yet | Bounded polling to terminal state |
| Testing only before business deadlines | Misses boundary logic | Fixed-clock tests before/at/after |
| Deleting findings from the baseline | Leaves root cause unfixed | Triage, fix, and regression-retest |
| Marking scanner errors as PASS | Zero proof of scanning | INCONCLUSIVE with controlled retry |
| Calling data drift a false positive | Might mask real auth/cache bugs | Verify policy invariants and ownership |
| Scanning production for stability | Impacts real systems and real data | Isolated staging/mocks |

**Stability** has value only when tests keep enforcing the intended security property. Stopping assertions from running isn't optimization—it is destroying coverage.

## 17. CI/CD: Orchestrating Fixtures, Auth, Scans, and Cleanup in Order

### 17.1. Pipeline Model

```mermaid
flowchart TD
    A["Checkout exact source commit"] --> B["Build & deploy sandbox<br/>record artifact digest"]
    B --> C["Provision isolated users<br/>and committed fixtures"]
    C --> D{"Verify fixture + auth controls?"}
    D -->|"No"| E["INCONCLUSIVE<br/>setup failure"]
    D -->|"Yes"| F["Semgrep/CodeQL provenance<br/>where required"]
    F --> G["DAST ZAP / approved API scenarios"]
    G --> H["Monitor session, clock, rate,<br/>fixture revision and tool health"]
    H --> I["Collect findings + positive/negative<br/>postconditions"]
    I --> J{"Confirmed blocker?"}
    J -->|"Yes"| K["FAIL"]
    J -->|"No"| L{"Coverage and execution sufficient?"}
    L -->|"No"| E
    L -->|"Yes"| M["PASS within measured scope"]
    E --> N["Cleanup only run-owned data"]
    K --> N
    M --> N
```

**Cleanup is an independent job** that must run even on failure, scoped strictly to run-owned data—yet must not wipe data/traces before evidence is safely stored.

### 17.2. Never Run Dependent Steps Concurrently

Wrong:

```text
parallel:
  seed data
  ZAP scan
  cleanup
```

Right:

```text
deploy -> seed & commit -> verify fixtures -> verify auth
       -> scan/test -> verify postconditions -> retain evidence
       -> cleanup
```

For parallel scanning, each lane needs **isolated namespaces/users/resources** or concurrency-safe isolation. Otherwise session collisions and fixture cleanups cause unrelated flakiness.

### 17.3. Directional GitHub Actions Example

Real workflows require approved toolchains/images, pinned action versions, and runner isolation. The snippet below depicts **job dependencies and trust zones**, not ready-to-run YAML:

```yaml
# Conceptual pipeline blueprint; not an executable workflow.
jobs:
  build_preview:
    output:
      - commit_sha
      - artifact_digest
  provision_fixtures:
    needs: [build_preview]
    controls:
      - "test identities isolated per run"
      - "fixtures committed and verified"
  authenticated_dast:
    needs: [provision_fixtures]
    controls:
      - "approved staging-only egress"
      - "session canary before/during/after"
      - "bounded retries and rate"
      - "scope and policy pinned"
  evaluate:
    needs: [authenticated_dast]
    controls:
      - "never mark tool error as pass"
      - "requires positive and negative controls"
  cleanup:
    needs: [evaluate]
    controls:
      - "remove only current run namespace"
```

Note: `needs`, `output`, and `controls` here are **conceptual labels for discussion**, not valid GitHub Actions syntax; do not paste into CI expecting execution. In real deployments, use approved actions/images and orchestrators, verifying exact source commits, checkout scopes, artifact integrity, and job failure semantics.

### 17.4. Scanner Privileges Are Also a Risk

CI jobs executing unreviewed PR code or build scripts must never hold:

- Production DB/Redis/cloud credentials.
- OIDC deploy roles or privileged long-lived tokens.
- Network egress to production or unapproved third parties.
- Self-hosted runners with real data on local disks.
- Docker sockets or sensitive host mounts.

For DAST needing a sandbox target, spin up **isolated preview environments** and short-lived test accounts. Mandatory scan policies must be protected so PRs cannot edit `target_origin` or drop auth checks.

### 17.5. Quality Gates Must Evaluate Real Conditions

PASS conditions can be stated as:

```text
PASS only when:
  build identity verified
  AND scope/permission match approved policy
  AND scanner execution completed where required
  AND authentication stayed verified for required checks
  AND fixture preconditions and postconditions passed
  AND required route/method/role coverage achieved
  AND no confirmed blocker above threshold

FAIL when:
  any confirmed blocker violates release policy

INCONCLUSIVE otherwise:
  incomplete execution, auth/data/time invalid, or missing evidence
```

Evaluation order must preserve confirmed blockers: if one test confirms BOLA and another scanner times out, emit **FAIL + INCONCLUSIVE gaps**, not merely "tool error."

### 17.6. Rerun Policy

A sound retry policy:

1. Auto-retry **classified tool/network errors** up to an approved cap.
2. Before retrying, confirm the failure wasn't a confirmed security violation.
3. For DAST, refresh/re-create test sessions and reset fixtures if needed; log a new revision.
4. Keep all attempts in reports without deleting failed runs.
5. If attempts aren't comparable, **do not pool them into stability stats**.
6. When required controls cannot complete, report **INCONCLUSIVE** with a follow-up ticket.

Never "rerun until green" on a failing security control. A security bug appearing 1 out of 10 times still matters—especially race, authorization, or cache defects.

### 17.7. Separating Blocking Gates from Review-Only

A noisy Semgrep heuristic might be **review-only**, while a fully preconditioned BOLA API assertion is **blocking**. Untriaged medium ZAP alerts need explicit policy rules. Never rely solely on tool severity labels or raw alert counts; weigh business impact, reachability, confidence, and coverage quality.

## 18. Measuring Stability Meaningfully

### 18.1. Measure Only After Verifying Equivalent Inputs

A **comparable run** requires:

- Same source/artifact, or explicitly documented diffs.
- Same scanner/ruleset/query pack and scope.
- Same scenario IDs, role/tenant/resource states.
- Valid session and verified identity at mandatory checkpoints.
- Clock/time windows inside expected ranges.
- Valid data revisions/preconditions.
- Same definitions of completed/partial and postconditions.

If one run lost its session, it is **not comparable** to a valid-session run for BOLA. Report it as an incomplete authenticated run rather than counting it in security pass/fail rates.

### 18.2. Recommended Metrics

| Metric | Numerator / Denominator | Meaning |
| --- | --- | --- |
| **Run completion rate** | Completed runs / planned runs | Tool/operational completion |
| **Auth validity rate** | Auth scenarios with valid identities / required auth scenarios | Scanner session retention |
| **Fixture validity rate** | Scenarios meeting preconditions / required scenarios | Data setup reliability |
| **Coverage rate** | Verified required scenarios / total required scenarios | How much was actually tested |
| **Reproduction rate** | Runs reproducing symptom / comparable runs | Repeatability of an observation |
| **False-positive review rate** | Confirmed FP findings / reviewed findings | Noise within reviewed cohort |
| **Median time to triage** | Median time to classify findings | Team triage throughput |
| **Tool-error rate** | Tool-error runs / total runs | Scanner infra reliability |
| **Flaky-test investigation backlog** | Unresolved unstable tests | Operational/coverage debt |

Never estimate SAST/DAST recall solely from repository alerts. Recall requires **known ground truth positives** via fixtures, labeled corpora, or independent sampling.

### 18.3. Simulated Data Example

Suppose 10 sandbox runs occur:

| Outcome | Run Count |
| --- | ---: |
| Completed, auth valid, fixture valid | 6 |
| Completed, auth expired | 2 |
| Partial due to tool timeout | 1 |
| Completed, fixture missing | 1 |
| **Total** | **10** |

Among the 6 valid comparable runs, 1 reproduced a policy-violating response and 5 did not. **You cannot report a 9/10 security pass rate.** There is 1 violation to investigate and 4 invalid runs. Before calling it a confirmed race bug or test flaw, check identity, fixture, timing, and cache/instance evidence.

Completion rate is `9/10 = 90%`, whereas **authenticated+fixture-valid comparable rate = 6/10 = 60%**. Both metrics answer different questions.

### 18.4. Never Cherry-Pick the Best-Looking Run

When investigating flakiness, preserve:

- First observed failure.
- All rerun attempts.
- Conditions that varied across attempts.
- Reviewer decisions.
- Root-cause hypotheses and verification results.
- Post-fix regression tests.

Keeping only the last PASS hides intermittent defects. Keeping only FAIL without recording auth/data preconditions inflates setup errors into false vulnerabilities.

### 18.5. SLOs for Security Testing Infrastructure

Teams can set **operational targets** such as:

- Every required DAST scenario checks auth and fixture preconditions before running.
- Every tool error is classified and assigned an owner.
- Every scope/exclusion omission carries a documented reason.
- No test stays quarantined indefinitely.
- Every confirmed violation retains evidence and regression retests.

Never set an SLO of 100% "no alerts"; operational targets measure **evidence quality and risk reduction**.

## 19. Case Study A: ZAP Alternates Between Reporting BOLA and "0 Alerts"

### 19.1. Hypothetical System

A learning platform includes:

- API `GET /api/submissions/{id}`.
- Students A/B with separate objects in one test tenant.
- Short-lived JWTs per policy.
- ZAP context covering the API and auth flow.
- Long scan runtimes due to many routes and crawler jobs.

### 19.2. Three Initial Runs

| Run | Timing | Auth Control | Request A GET B | Wrong Initial Conclusion |
| --- | --- | --- | --- | --- |
| Z1 | Before token expired | `/api/me` = A | 200 + B's body | "BOLA" |
| Z2 | After expiration | `/api/me` = 302 login | 302 login | "Fixed because alert vanished" |
| Z3 | Re-logged in | `/api/me` = A | 200 + B's body | "Random scanner" |

Once fixtures confirm B owns object B, A is authenticated, and policy forbids A from reading B, Z1 and Z3 are **evidence of BOLA**. Z2 **does not refute** Z1 because it lacked the same auth context.

### 19.3. Investigation

1. Confirm **identical build digest** across all three runs.
2. Confirm route/method and authorization policy.
3. Check JWT TTLs and request timestamps (without logging raw tokens).
4. Inspect auth logs: Z2 failed due to session expiration.
5. Confirm fixture B existed and belonged to B in all three runs.
6. Mint a fresh session for A and run a targeted test with positive controls.
7. Result still returns 200 with B's data → confirmed BOLA.

### 19.4. Remediation

On the **application**:

- Enforce object-level authorization in service/repository layers.
- Use trusted authenticated principals instead of owner IDs from query parameters.
- Add A/B positive-negative integration tests.

On the **DAST workflow**:

- Implement safe re-auth/refresh per supported auth mechanism.
- Split scans into appropriately sized batches.
- Monitor `/api/me` before/between/after batches.
- Disallow auth-expired runs from passing gates.
- Record run-to-run conditions to explain variations.

### 19.5. Accurate Outcome

```text
Z1: FAIL (confirmed BOLA if fixtures and policy verified)
Z2: INCONCLUSIVE for BOLA (auth expired)
Z3: FAIL (reproduction under valid session)

After fix:
  A reads A -> allowed
  B reads B -> allowed
  A reads B -> denied
  B reads A -> denied
  ZAP/API scan valid auth and coverage -> evaluate PASS in scope
```

Never stretch production token TTLs or disable auth to make Z2 PASS. **Fixing test operations and fixing authorization flaws are two separate tasks.**

## 20. Case Study B: Changing Data and Time Destabilize Tests

### 20.1. Context

A school lets teachers view submissions **during a grading window**. The app tracks teacher–course–submission enrollments, states `DRAFT → SUBMITTED → GRADED`, grade publication deadlines, TTL-based permission caches, and async grading jobs. Staging shares data across multiple CI jobs.

A test calling `GET /api/grades/101` as Teacher T gets `200`, `403`, or `404` across runs. Dismissing this as a "flaky test" could hide a permission-revocation caching bug.

### 20.2. Competing Hypotheses

| Hypothesis | Verification Evidence |
| --- | --- |
| Session T expired | Does `/api/me` still return T? |
| Item 101 cleaned up | Does record 101 still exist? |
| Another job edited enrollment | What is the role/course membership revision? |
| Test ran outside grading window | UTC clock vs business deadline? |
| Grading queue unfinished | Job `PENDING` or `SUCCEEDED`? |
| Lagging read replica | Read-after-write / replication lag? |
| Stale permission cache | Keys, TTLs, invalidation events, instance IDs? |
| Authorization race bug | Same policy state returning unauthorized `200`? |

### 20.3. Sample Timeline

```text
14:00:00Z  Teacher T assigned to Course X
14:00:10Z  /api/me = Teacher T, valid session
14:01:00Z  Grading job for submission 101 enqueued
14:01:01Z  GET /api/grades/101 -> 404 (grade row not yet created)
14:01:05Z  Grading job SUCCEEDED, row created
14:01:06Z  GET /api/grades/101 -> 200 (T currently authorized)
14:02:00Z  Another job revokes T's access to Course X
14:02:01Z  GET /api/grades/101 -> 200 on instance A
14:02:01Z  GET /api/grades/101 -> 403 on instance B
```

**Hypothetical timeline.** `404` before the grade completes is bad test timing. Yet `200` after revocation can be a **security defect** if exceeding the policy revocation window. Inspect TTLs, instances, and expected consistency rather than calling both plain flakiness.

### 20.4. Redesigning the Tests

**Test A – Steady-state access:** Seed a grade already in terminal state; assign Teacher T to Course X; assert T reads X's data.

**Test B – Negative cross-course:** Teacher U only teaches Course Y; X's grade exists and T can read it; assert U cannot access X's grade.

**Test C – Revocation consistency:** T starts authorized; a revocation event occurs at revision R; assert every instance denies within the policy-defined **revocation SLA**.

These three tests measure **distinct properties**. Tests A and B should run on isolated stable fixtures; Test C deliberately tests transitions/caching and needs accurate clocks, events, and correlation IDs.

### 20.5. Mitigations

1. Isolate Teacher/Course/Student namespaces per run.
2. Seed and commit resources before HTTP tests start.
3. For async grading, wait for terminal states via bounded polling.
4. Record business deadlines and UTC zones; test boundaries with `Clock` in unit tests.
5. Prevent competing jobs from mutating stable test enrollment fixtures.
6. Keep revocation tests isolated; **never turn off caching just to make pipelines green**.
7. On suspected bugs, inspect source of truth, cache keys/invalidation, instance IDs, and timelines.
8. Use positive controls and postconditions for accurate classification.

### 20.6. Decision Table

| Observation | Classification |
| --- | --- |
| Grade row not yet created → 404 | Test timing / precondition unmet |
| Enrollment altered by another job mid-test | Data drift, invalid fixture |
| Session T expired → login | Auth coverage gap |
| T authorized, grade exists yet unexpected 403 | Investigate auth/cache/runtime |
| T revoked yet old instance permits access past SLA | Possible/confirmed security defect |
| T revoked, all instances deny within SLA | Policy-compliant behavior |

**Takeaway:** shifting data and time can make tests **non-comparable**, yet can also expose **real state-transition or cache-invalidation flaws**. Never apply the same "fix" to both causes.

## 21. Workshop: Diagnosing Three Divergent Scan Runs

### 21.1. Input Data

A team receives the following table from a **hypothetical** staging pipeline:

| Field | Run A | Run B | Run C |
| --- | --- | --- | --- |
| Build digest | image-X | image-X | image-X |
| ZAP version/plan | Z/P1 | Z/P1 | Z/P1 |
| Expected subject | Student A | Student A | Student A |
| Auth control | 200, Student A | 302 login | 200, Student A |
| Resource | Submission B | Submission B | Submission B |
| Resource owner | Student B | Unverified | Student B |
| Fixture revision | rev 5 | Unrecorded | rev 6 |
| Result A GET B | 200, B data | 302 login | 404 |
| Dashboard | High alert | 0 alerts | 0 alerts |

All values are simulated for verification training, **not real ZAP reports**.

### 21.2. Task 1 – Spot Non-Comparable Conditions

Answer:

1. Do Runs A and B share the same authenticated context?
2. Do Runs A and C share the same fixture revision?
3. Does Run B prove the vulnerability vanished?
4. In C, is 404 an authorization denial, missing resource, or route mismatch?
5. Can B/C's "0 alerts" close High alert A?

**Guided answer:** A and B are non-comparable because B lost auth; A and C differ in fixture revisions. B never exercised authorization. C needs positive `B GET B` and resource existence checks. Never close alert A without retesting under the same policy with valid preconditions.

### 21.3. Task 2 – Designing a Controlled Retest

Pick the best option:

- **A:** Mint a fresh session for A, seed fixture B with correct owner, hold build/plan/queries/scope fixed, and run targeted A/B controls.
- **B:** Change build, scanner, user, fixture, and query policy all at once.
- **C:** Lengthen production access token TTL dramatically and rerun.
- **D:** Disable the negative test so CI turns green.

**Answer:** A. It holds key variables fixed without weakening security controls.

Standard run sequence:

```text
T0  Confirm source commit and sandbox artifact digest
T1  Seed A, B and resources; commit fixture
T2  Verify A GET A, B GET B
T3  Verify /api/me for A and B
T4  Perform A GET B and B GET A
T5  Check final identity and business postconditions
T6  Save redacted evidence, cleanup only current run
```

If T2 fails, do not execute T4 and treat a denial as a passed test.

### 21.4. Task 3 – Checking Deadlines

With policy `now.isBefore(deadline)` and deadline `2026-12-07T14:00:00Z`, determine expected results:

| Test Instant | Expected |
| --- | --- |
| `2026-12-07T13:59:59Z` | Allow |
| `2026-12-07T14:00:00Z` | Deny |
| `2026-12-07T14:00:01Z` | Deny |

At the exact deadline, `isBefore` returns false. Use `Clock.fixed` for boundary tests; avoid `Instant.now()` + `Thread.sleep` when reproducibility matters. If the app applies course-specific timezones, add dedicated zone/policy tests.

### 21.5. Task 4 – Interpreting 429s

Run D uses the right user/data yet hits 429s from the WAF after scanning 60% of operations. Can the remaining 40% count as "no findings"?

**Answer:** No. Rate-limited operations weren't exercised; mark coverage incomplete and review request budgets, account sharing, `Retry-After`, and stop conditions. Adjust scan rates only within owner-approved bounds; never bypass WAFs via unauthorized IPs/tokens.

### 21.6. Task 5 – Separating Cache Bugs from Test Infra

Teacher T's permissions were just revoked. Instance A returns 200; instance B returns 403. Ask:

1. Has the revocation event committed?
2. Within what window must policy take effect?
3. Which caches do instances use, and what are their keys/TTLs?
4. What is the source of truth, and which event revision was processed?
5. Are identity and object revisions still valid?
6. Did a data race or shared fixture alter state?

**Answer:** If A keeps granting access past the revocation SLA, that is likely a security defect. If the test ran inside the allowed propagation window, evaluate against the SLA. Never dismiss findings simply because "caching is normal."

### 21.7. Task 6 – Investigation Report

Valid report template:

```yaml
investigation:
  id: "FLAKY-DAST-LAB-021"
  symptom: "Intermittent BOLA observation"
  status: "under_investigation"
observations:
  run_A: "valid auth and fixture; unexpected 200"
  run_B: "auth expired; no comparable BOLA coverage"
  run_C: "fixture revision changed; 404 requires precondition review"
security_decision:
  do_not_dismiss_run_A: true
  confirmed_status: "pending independent reproduction"
operational_decision:
  run_B: "INCONCLUSIVE"
  run_C: "INCONCLUSIVE"
next_actions:
  - "Controlled retest with per-run identities"
  - "Record fixture owner and revision"
  - "Retain source, tool and scope provenance"
owner: "AppSec and backend team"
```

This is a custom internal structure. Never mark `confirmed` without sufficient ownership, policy, and response evidence; never mark `fixed` without a patch plus regression retest.

### 21.8. Completion Criteria

Learners pass the workshop when they:

- Separate auth failures and fixture drift from real vulnerabilities.
- Never equate 0 alerts with zero flaws.
- Design a reproduction plan changing one variable per iteration.
- Include positive/negative controls and postconditions.
- Test time boundaries and handle rate limits properly.
- Use zero production data or secrets.
- Record PASS, FAIL, and INCONCLUSIVE strictly per evidence.

## 22. Self-Check Questions and Advanced Scenarios

### Q1 – Is an Expired Token a False Positive?
A BOLA check returns `401` once its access token expires, whereas earlier it returned `200` with another owner's data.

**Answer:** `401` merely indicates the token is no longer valid. It does not negate the earlier `200` evidence. Reproduce with a valid token, verified object owner, and explicit policy; classify the expired run as an auth coverage gap.

### Q2 – Why Doesn't 404 Prove Authorization?
Student A calling `GET` on object B gets `404`, yet B calling `GET` on B also gets `404`.

**Answer:** The resource may not exist. Seed B, confirm owner B and positive `B GET B`, then test `A GET B`. Otherwise preconditions fail.

### Q3 – Distinguishing CodeQL Changes from Session Drift
Two CodeQL runs on seemingly unchanged source differ; someone blames "expired JWT."

**Answer:** CodeQL analyzes a source-code database, not runtime API JWTs by default. Inspect database commit, build/extractor, query pack, CLI/schema, and scope—don't tweak JWT TTLs.

### Q4 – Why Can `GET` Have Side Effects?
An endpoint uses `GET` to enqueue export jobs; reruns grow the queue.

**Answer:** HTTP specs assign semantics, yet implementations can violate them. Base inventories on actual behavior; exclude or stub/target-test rather than auto-retrying `GET` assuming safety.

### Q5 – Should JWT Leeway Be Raised for Scan Stability?
Gateway and app clocks drift; someone suggests infinite clock tolerance.

**Answer:** No. Sync clocks, inspect instances, and keep leeway strictly within policy limits. Never weaken token-expiry enforcement to hide drifting infra.

### Q6 – Deadline Tests Flaking at Midnight
A test uses `LocalDateTime.now()` on a runner in a different timezone from the server.

**Answer:** Define the business zone, express instants consistently with offsets, and inject `Clock` for boundary tests. Never compare zoneless local times against UTC.

### Q7 – Rate Limits Trigger 429s Halfway Through the Suite
DAST alert counts fluctuate depending on request volume.

**Answer:** Log quotas/windows, shared accounts/IPs, concurrency, and `Retry-After`. Keep scans within approved budgets; unexercised routes remain coverage gaps.

### Q8 – Premature Fixture Cleanup
Run A seeds an object just as Run B cleans the shared DB.

**Answer:** Test isolation defect. Use per-run namespaces, clear data ownership, and run-scoped cleanup; serialize jobs sharing global state if necessary.

### Q9 – `200` Observed After Revoking Access
One instance returns `200` after revocation while another returns `403`.

**Answer:** Likely a cache/consistency security bug depending on revocation SLA. Capture event revision, cache key/TTL, instance, and subject/object state. Never wave it away as flaky.

### Q10 – Async Job Returns `202`
Immediately after triggering an export, a test hits `GET /exports/id` and gets `404`.

**Answer:** `202 Accepted` does not mean the export already exists. Use bounded polling to terminal state in the sandbox; if budget runs out, mark completion `INCONCLUSIVE` rather than immediately flagging authorization.

### Q11 – 10 Runs Yield 9 PASS, 1 FAIL
A BOLA test leaks B's data to A once out of 10 runs under valid fixtures and auth.

**Answer:** You cannot report 90% security pass. A single confirmed violation merits investigation and FAIL per policy; preserve evidence/conditions and reproduce the race/cache defect.

### Q12 – Tool Error Yields Empty JSON Report
Scanner exits non-zero parsing config while the dashboard displays 0 alerts.

**Answer:** Tool error / INCONCLUSIVE, never PASS. Inspect execution status, config, and scan evidence. An empty report proves zero safety.

### Q13 – Semgrep Finds Fewer Issues After a PR
A PR secretly edits exclusions to skip `src/main/java` while the pipeline stays green.

**Answer:** Scope integrity gap. Mandatory scan policies must be protected; verify file coverage, rule IDs/versions, and exact commits rather than assuming clean code.

### Q14 – Auto-Retrying `POST`
`POST /api/notifications/send` times out, and the tester retries four times.

**Answer:** Risks sending four notifications or causing side effects. Never retry non-idempotent operations without idempotency/approval and postcondition checks; use fake sinks in sandboxes.

### Q15 – Why Not Delete All Flaky Tests?
A team turns off every test that occasionally fails and announces "100% DAST stability."

**Answer:** 100% here measures only the surviving tests. Track verified coverage against the mandatory denominator; quarantined tests need owners, expiries, and compensating controls.

### Q16 – How Do Positive Controls Catch False Negatives/Positives in Tests?
An API authorization test gets `403` when Student A reads B—yet Student A also can't read A.

**Answer:** Could be lost session, missing data, or broken routing. Positive `A GET A` and `B GET B` prove environment/fixtures/auth work before concluding `A GET B` enforces authorization.

### Q17 – Same Commit Yet CodeQL Counts Differ
Build A compiles module `api`; Build B compiles `api` and `admin` on the exact same commit.

**Answer:** Different database coverage. Log build commands, module inventories, extractor info, and query packs before diffing; never mistake new module coverage for a code regression.

### Q18 – Can Cache Resets Mask Real Cache Bugs?
A negative test fails only when caches are warm. The team adds `clearCache()` before every test and closes the bug.

**Answer:** Invalid if production caches leak data across policies. Test both cold and warm caches, verify subject/tenant cache keys, and fix the root cause; resets only keep unrelated tests independent.

### Q19 – Should Staging System Clocks Be Altered to Test Deadlines?
Someone proposes shifting OS clocks on shared staging to test token expiration.

**Answer:** Avoid—this breaks TLS, logs, queues, sessions, and peer tests. Use clock injection, isolated fake-time services, or authorized isolated sandboxes with reset capability.

### Q20 – When Can a Run Be Called PASS?
ZAP finishes on the exact build and scope, login/fixture controls pass, all required scenarios are verified, and zero confirmed blockers remain.

**Answer:** It can **PASS within the tested scope**, with the report documenting coverage, exclusions, rule limits, and provenance. Never claim "100% secure" or apply the report automatically to another build.

## 23. Acceptance Checklist and Glossary

### 23.1. Before Running Tests

- [ ] Source commit SHA and deployment artifact digest identified.
- [ ] Scanner versions, rulesets/query packs, scope, and exclusions recorded.
- [ ] Staging/sandbox environment isolated; zero production accounts, tokens, or data used.
- [ ] Owner approved hosts, HTTP methods, roles, rates, and test window.
- [ ] DAST has zero egress to production or unauthorized third parties.
- [ ] Concurrent runs isolate test users and dataset namespaces.
- [ ] Fixture data seeded, committed, and verified through runtime paths.
- [ ] Every resource defines owner/tenant, business state, and revision.
- [ ] Login and `/api/me` (or equivalent) confirm subject/tenant/role per user.
- [ ] Cookies/tokens/CSRF managed securely and never logged raw.
- [ ] Positive controls cover authorized actors and negative controls cover denied actors.
- [ ] Deadline/TTL/rate-limit/queue expectations clearly specified.
- [ ] Operators know stop criteria and safe cleanup procedures.

### 23.2. During the Scan

- [ ] Scanner targets exact origin, route/method, and identity.
- [ ] PRs cannot silently strip mandatory controls from scan policy.
- [ ] Authentication canaries checked before, during, and after test batches.
- [ ] Session expiry/refresh/revocation classified rather than mistaken for business denial.
- [ ] Test accounts protected from rotation/logout by concurrent jobs.
- [ ] Fixtures untouched by unplanned cleanup or concurrent mutations.
- [ ] Timestamps stored in UTC; durations use proper monotonic sources.
- [ ] `429`/rate limits and `Retry-After` honored; no unauthorized WAF evasion.
- [ ] Active scans obey time/request/concurrency budgets and skip dangerous routes.
- [ ] Async requests use bounded polling and terminal-state assertions.
- [ ] Side-effecting POST/DELETE never retried without idempotency/approval.
- [ ] Request/trace IDs and instance/cache/queue states linked during triage.
- [ ] BOLA tests confirm valid owner/tenant preconditions and positive controls.
- [ ] Logs/reports redacted; zero raw tokens, cookies, secrets, or real PII stored.

### 23.3. After the Scan

- [ ] Separate `completed`, `partial`, `canceled`, and `tool_error` executions.
- [ ] Measure coverage by route × method × role × object/state, not URL count alone.
- [ ] Report verified scenarios over total mandatory scenarios.
- [ ] Confirm auth/data/time conditions held at critical checkpoints.
- [ ] Never mark "0 alerts" PASS after hitting login pages or timeouts.
- [ ] Never mark vanished findings fixed when rules, scope, or datasets changed.
- [ ] Keep confirmed security violations FAIL even if another tool errored.
- [ ] Mark insufficient-evidence runs INCONCLUSIVE with an assigned owner.
- [ ] Compare reruns directly only when key variables match.
- [ ] Never cherry-pick PASS runs and erase FAIL runs.
- [ ] Track completion, auth validity, fixture validity, and verified coverage separately.
- [ ] For test-infra flakiness, add regression tests covering setup/cleanup.
- [ ] For race/cache security bugs, verify invariants and remediation.
- [ ] Verify fixes under the exact source, build, role, data, and time context.
- [ ] Clean up only run-owned data after evidence is safely stored.
- [ ] Exceptions / quarantined security tests carry rationale, owner, expiry, and compensating controls.

### 23.4. Glossary

| Term | Explanation |
| --- | --- |
| **Flaky test** | Test showing inconsistent outcomes across runs; diagnose root cause rather than blaming the test by default |
| **Precondition** | Condition that must hold true prior to asserting |
| **Positive control** | Authorized case confirming subject, fixture, endpoint, and auth work |
| **Negative control** | Unauthorized case verifying denial per business policy |
| **Postcondition** | Data/side-effect state verified after a request |
| **Session validity** | Auth session still accepted by server with intended subject/role/tenant |
| **Clock skew** | Time difference across distributed systems |
| **Business deadline** | Time boundary determining access or workflow rules |
| **Fixture drift** | Test data mutating away from expected state |
| **Eventual consistency** | Data propagating asynchronously across components |
| **Cache invalidation** | Mechanism refreshing or evicting cached data or permissions |
| **Rate limiting** | Capping requests per time window or rule |
| **Bounded polling** | Repeated checks constrained by deadline, interval, and max attempts |
| **Comparable runs** | Runs sharing equivalent input conditions valid for comparison |
| **False positive** | Alert not reflecting an issue within rule scope upon verification |
| **False negative** | Case inside expected detection scope missed by the detector |
| **Coverage gap** | Required scenario/route/role/state lacking valid evidence |
| **INCONCLUSIVE** | Insufficient evidence to decide PASS or FAIL |
| **Artifact provenance** | Evidence chain tying source commit, build, and deployment |

### 23.5. Pre-CI/CD Self-Check

A well-operated security test answers **five questions**:

1. **What code?** Which commit, artifact digest, and rule/tool version?
2. **Who?** What subject, tenant, and session privileges held at request time?
3. **When?** What time state governed tokens, fixtures, deadlines, caches, and queues?
4. **What data?** Did the resource exist, who owned it, and what business state/revision applied?
5. **What was proven?** Which requests actually ran and which assertions/postconditions held?

Whenever any mandatory answer is missing, never fill the gap with a green checkmark. Add preconditions, add controls, or **report INCONCLUSIVE** honestly. If evidence shows unauthorized access, retain the finding and fix the root cause even if it reproduces only intermittently.

**Remember:** In SAST/DAST, "unstable results" are never one single bug. For **DAST**, expired sessions, clock skew, rate limits, fixture drift, caches, and async processing alter HTTP outcomes; for **Semgrep/CodeQL**, when source is unchanged, check tools/rulesets/query packs, databases, and source coverage first. To conclude accurately, **lock key variables, verify identity, time, data, and postconditions**, preserve all attempts, and separate tool execution errors from real vulnerabilities. A trustworthy CI/CD gate does not chase green checkmarks—it produces **evidence strong enough to detect, fix, and verify risk**.
