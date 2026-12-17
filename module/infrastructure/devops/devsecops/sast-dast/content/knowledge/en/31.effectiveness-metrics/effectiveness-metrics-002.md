# Tracking Scan Success Rate and Valid Login Rate

A DevSecOps team runs OWASP ZAP nightly against a Java/Spring Boot application and reports: “98% scan success, 99% of login requests returned HTTP 200.” Yet most of the time, the scanner only saw the login page rather than the authenticated APIs. Another team reports CodeQL exit code 0 while the analysis database omitted the payment-processing module. Every dashboard is green, while **actual analysis scope remains unverified**.

Scan success rate and valid login rate help monitor SAST/DAST operational effectiveness, but they are meaningful only when you explicitly define the **unit of measurement, numerator, denominator, time window, verification criteria, recording timestamp, and retry handling**. A tool finishing does not by itself prove the right surface was tested; HTTP 200 is not enough to prove a session cleared authentication and authorization.

The lesson **“Tracking Scan Success Rate and Valid Login Rate”** belongs to the chapter **Effectiveness Metrics** in module **DEVSECOPS_SAST_DAST**. The module focuses on distinguishing **SAST and DAST**, reading and verifying vulnerabilities, and integrating **Semgrep, CodeQL, and OWASP ZAP** into **CI/CD**. The metrics in this lesson help teams evaluate **check reliability and reachability of the functions under test**, without replacing true positive, false positive, false negative, and security impact analysis.

> **Scope and Limitations:** The formulas, YAML/JSON, SQL, Prometheus, and Python snippets in this lesson are internal practice models. They are not official schemas of ZAP, Semgrep, CodeQL, or Burp. State names, features, and APIs may differ by version. Never run a scanner against an unauthorized target; never log tokens, session cookies, passwords, or personal data into telemetry.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **execution success**, **scan completion**, **verified coverage**, **authentication validity**, and **security gate result**.
2. Define **scan obligation, run attempt, auth attempt, session checkpoint, and required operation** to design accurate denominators.
3. Compute scan success rates by obligation, first attempt, and eventual completion, handling retries, timeouts, and un-triggered scans.
4. Compute valid login rates by login flow, session, or checkpoint without confusing HTTP status with authentication.
5. Design positive/negative controls for users, roles, tenants, object ownership, and API handler reachability.
6. Classify 200/302/401/403/429, CSRF, session expiry, token refresh, and authentication-induced detection failures.
7. Verify distinct outcomes for **Semgrep/CodeQL SAST** and **ZAP DAST** using appropriate evidence.
8. Design events/manifests containing run ID, commit/image digest, scope, rules, auth principal, status, and provenance.
9. Build dashboards, SLIs/SLOs, alerts, and CI gates that prevent failed scans from becoming “0 vulnerabilities”.
10. Analyze drift, zero denominators, retries, aggregation bias, missing data, and telemetry protection requirements.
11. Practice calculating metrics and completing offline Python labs with illustrative unit tests.

## 1. Why Must These Two Rates Be Tracked Separately?

**Scan success rate** answers: out of the scans required to run, how many completed **under approved conditions**? It detects CI flakiness, scanner timeouts, rule/config changes, missing build extraction, wrong targets, and invalid reports.

**Valid login rate** answers: when DAST needs to reach authenticated functionality, did sessions or authentication checks actually use the right principal/role/tenant to reach the target APIs? It detects broken login scripts, expired cookies/tokens, bad CSRF handling, SSO redirects, lockouts, or scans drifting into public scope.

The two rates cannot be combined into a single “security score”. A scanner can:
- Achieve 100% execution completion while reaching only 20% of operations under the right role.
- Achieve 99% valid logins while most scans time out.
- Scan all APIs yet discover a critical vulnerability; **the scan succeeded, the release fails**.
- Send requests anonymously and report 0 findings; **runtime coverage failed**.

### 1.1. Five-Layer Verification Table

| Layer | Question | Typical Failure |
| --- | --- | --- |
| Scheduler/CI | Was the mandatory job triggered? | Path filter skipped job, queue lacked workers |
| Execution | Did the scanner reach a valid terminal result? | Timeout, crash, report export error |
| Source/runtime scope | Were required files/modules or routes actually analyzed? | Build missing module, scanned login page only |
| DAST authentication | Right user/role/tenant/session and handler? | Login redirect, bad CSRF, expired token |
| Findings/gate | Were findings reviewed and risk decided? | Empty report from parse error, unaddressed High issue |

**Passing one layer does not guarantee subsequent layers.** Record each layer as a separate event and preserve the reason.

## 2. Unit of Measurement: Obligation Differs from Attempt

A **scan obligation** is a policy requirement to scan an artifact/scope by the time results are needed. An **attempt** is a single scanner execution aimed at fulfilling an obligation.

Example:
- A PR at commit A requires a CodeQL scan.
- The first run fails due to a build error.
- The second retry completes with the right database/modules.
- That is **one obligation, two attempts**, not two scanned PRs.

### 2.1. Each Metric Type Has a Distinct Unit

| Unit | Example | Used to Measure |
| --- | --- | --- |
| Scheduled obligation | One required release-gate DAST run | End-to-end verified success |
| Scan attempt | One scanner invocation including retries | Tool reliability, retry load |
| Verified scan | Analysis finished with right source/target/scope/policy | Count of runs with usable evidence |
| Login attempt | One login flow executed | Login-flow success |
| Authenticated session | One post-login/refresh session with confirmed identity | Session validity |
| Session checkpoint | Probe `/api/me`, role/tenant, own-object test | Auth validity over time |
| Required operation | API/method/role needing verification | Authenticated operation coverage |
| Security finding | Issue reported by SAST/DAST | TP/FP/FN, remediation |

Do not divide successful HTTP request counts by scan attempts. Do not substitute login attempt counts for session checkpoint counts during a long run.

### 2.2. Separating Cohorts

Group by at least:
- Scanner and technique (Semgrep, CodeQL, ZAP).
- Project/service and criticality.
- Environment, build/image digest, commit.
- Policy/rule configuration revision.
- Scan mode: PR, nightly, release.
- DAST role/tenant/auth method.
- Time window and due obligations.

An overall 99% rate can hide a payment service that fails every time; inspect **per-service distributions** and high-priority tiers.

## 3. Scan Lifecycle and Status Dictionary

An observability system can use internal statuses:

| Status | Meaning | Verified Success? |
| --- | --- | --- |
| `PLANNED` | Scan obligation created | Not yet |
| `QUEUED` / `RUNNING` | Waiting / running | Not yet |
| `COMPLETE_VERIFIED` | Right artifact, scope, policy, completion, and report | Yes |
| `COMPLETE_PARTIAL` | Tool finished yet missed scope/modules/rules | No |
| `AUTH_COVERAGE_GAP` | DAST failed to maintain auth or handler reachability | No for authenticated scans |
| `TARGET_MISMATCH` | Scanned wrong host/image/commit | No |
| `FAILED` | Build/scanner/runner error | No |
| `TIMED_OUT` / `CANCELLED` | Did not finish validly | No |
| `BLOCKED_SAFETY` | Scope/side effects exceeded authorization | No |
| `INVALID_REPORT` | Invalid parse/schema/pagination | No |
| `NOT_RUN` | Obligation had zero attempts | No |
| `NOT_APPLICABLE` | Outside cohort per approved policy | Excluded from relevant denominator |

These names are **not vendor enums**; build an adapter mapping source statuses under a versioned policy.

**A scan that finds a High issue can still be `COMPLETE_VERIFIED`.** That is the scanner doing its job; the **security gate** result may be `BLOCK_FINDINGS`. Never mark a scan “failed” just because it discovered a vulnerability.

### 3.1. Flow Model

```mermaid
flowchart TD
 A["Required scan obligation"] --> B{"Scheduler invoked?"}
 B -- "No" --> C["NOT_RUN"]
 B -- "Yes" --> D{"Scanner terminal status valid?"}
 D -- "No" --> E["FAILED / TIMEOUT / CANCELLED"]
 D -- "Yes" --> F{"Right artifact, policy and scope?"}
 F -- "No" --> G["PARTIAL / TARGET_MISMATCH"]
 F -- "Yes" --> H{"Authenticated DAST required?"}
 H -- "Yes" --> I{"Valid principal and required APIs reached?"}
 I -- "No" --> J["AUTH_COVERAGE_GAP"]
 I -- "Yes" --> K["COMPLETE_VERIFIED"]
 H -- "No" --> K
 K --> L["Independent findings triage and gate"]
```

A timed-out scan may already have found a real vulnerability. **Retain the finding for review**, but do not use the incomplete report to grant a release PASS.

## 4. Deadline-Aware Scan Success Rate Formula

For a cohort of obligations **due** within the observation window:

\[
\mathrm{VerifiedOnTimeScanRate}
=\frac{\#\{\text{obligations completed, verified and on time}\}}
{\#\{\text{required obligations due}\}}\times100\%.
\]

Where:
- **Required** is determined by approved policy/scheduler, not chosen dynamically by the scanner.
- **Due** means the obligation's deadline falls inside the window.
- **Verified** requires matching source/target, scanner output, scope, and report.
- **On time** requires completion before the deadline and defined grace period.
- **N/A** when zero obligations are due; do not assign 100%.

### 4.1. Numerical Example

In one week there are 20 scan obligations:
- 14 complete fully on time.
- 2 finish, but DAST auth is broken.
- 1 scanner times out.
- 1 job is missed by the scheduler.
- 1 completes validly after the deadline.
- 1 report export/parse fails.

Then:
- On-time verified success = `14/20 = 70%`.
- Eventual verified success = `15/20 = 75%` if the late scan finishes within the reporting cutoff.
- Do not call `18/20` a success simply because the 2 auth-gap scans exited with terminal codes.
- Record the breakdown: 2 auth gaps, 1 timeout, 1 missing, 1 late, 1 invalid report.

An SLO may pick the on-time metric as the headline and the eventual metric as secondary; do not change the definition after seeing the numbers.

## 5. Attempt Completion, First-Pass Success, and Retry Amplification

To surface retry load hidden beneath obligation metrics:

\[
\mathrm{AttemptCompletionRate}
=\frac{\#\{\text{eligible attempts terminal-complete}\}}
{\#\{\text{eligible attempts started}\}}\times100\%
\]

\[
\mathrm{FirstAttemptVerifiedRate}
=\frac{\#\{\text{obligations verified validly on first attempt}\}}
{\#\{\text{due obligations}\}}\times100\%.
\]

\[
\mathrm{RetryAmplification}
=\frac{\text{actual number of attempts}}{\text{number of obligations with at least one attempt}}.
\]

**Terminal-complete** only measures that the scanner exited; it can exceed verified success when scope or auth is missing. Keep both fields.

### 5.1. Retries Example

10 obligations:
- 7 succeed on the first try.
- 2 fail the first try then succeed on retry.
- 1 fails both tries.

Total attempts = `7 + 4 + 2 = 13`.
- First-attempt verified = `7/10 = 70%`.
- Eventual verified = `9/10 = 90%`.
- Retry amplification = `13/10 = 1.3`.
- Attempt-level verified = `9/13 ≈ 69.2%` assuming each obligation has at most one validly completed attempt.

Reporting only “90% eventually pass” hides scanner flakiness and extra compute cost. Dashboards should display both first pass and retries.

## 6. Zero Denominators, Missing Runs, and Exclusions

With zero due obligations on a given day, the rate is **N/A**, not 100%. Similarly, with zero login checkpoints, valid login rate is undefined.

| Scenario | Denominator Decision |
| --- | --- |
| Zero obligations in window | Denominator=0, rate N/A |
| Required job not triggered | Still an obligation failure |
| Scanner offline with zero attempts | Do not auto-exclude from required cohort |
| Exploratory ad-hoc scan | Report separately; do not mix with required scans |
| Multiple retries for one obligation | One obligation, multiple attempts |
| Scan not yet due | Pending; do not trigger premature false fail |
| Accepted skip per pre-run policy | Record reason/approval, versioned cohort |
| Report/telemetry lost | UNKNOWN, never auto-pass |
| Service decommissioned | Approved change required to drop future obligations |
| Scanner login N/A for SAST | Exclude from DAST auth denominator |

Do not allow PR authors to set `skip=true` or alter denominators to turn dashboards green.

## 7. Time Windows, Cohorts, and Weighted Aggregation

A scan running from 23:55 Monday to 00:30 Tuesday can be bucketed by **start time**, **completion time**, or **obligation due date**. Document your choice and apply it consistently.

- **Due-time cohort** fits scan obligation SLOs.
- **Execution-time cohort** fits diagnosing attempt counts, scanner load, retries, and latency.
- Store UTC timestamps in events and render in team timezones if needed.
- Do not pull obligations whose deadlines have not arrived into false failures.

### 7.1. Aggregation Trap

Project A: 99/100 scan success. Project B: 0/2.

- Global volume-weighted rate = `99/102 ≈ 97.1%`.
- Unweighted per-project mean = `(99% + 0%)/2 = 49.5%`.

Both answer different questions, but **97.1% does not prove Project B is protected**. Display raw counts and slice by service, risk tier, environment, and auth role.

## 8. SAST and DAST Have Different Verified Completion Criteria

### 8.1. Semgrep SAST

A verified scan requires:
- Correct source commit and source roots.
- Approved rule/config versions actually loaded.
- Mandatory files/languages/modules analyzed.
- Parser errors, skipped files, and ignore patterns recorded.
- Valid report, not truncated by parser drops.
- Tool execution completed per scanner contract.
- Findings reported separately from scan execution.

A non-zero CI exit code caused by a **policy-violating finding** can be a gate failure rather than a broken scanner. Separate `execution_status` and `finding_gate_status`.

### 8.2. CodeQL SAST

Additionally verify:
- Database creation and build extraction succeeded.
- Expected modules/languages captured.
- Correct query suite/pack versions.
- Query execution completed and SARIF/report valid.
- No stale or module-deficient database used.
- Report linked to the exact source commit.

A CodeQL report showing “0 issues” from a DB missing the auth module is **not full-scope success**.

### 8.3. ZAP DAST and Comparable Scanners

Verified completion requires:
- Right running target image, environment, and scan policy.
- Valid scope/authorization, zero out-of-target traffic.
- Required routes/methods/roles reached/tested.
- Valid session/CSRF if the scan requires authenticated APIs.
- Passive/active stages completed per plan.
- Valid report, without missing pages or findings due to parser issues.
- No fatal scanner errors/timeouts, no safety-limit breaches.
- Cleanup verified if part of the required run contract.

**Terminal COMPLETED while testing only the login page = execution complete, authenticated coverage failure.**

### 8.4. Why Does SAST Have No “Application Login Validity Rate”?

Semgrep/CodeQL analyze source code; they hold no user session in a running app. `app_login_validity` must be `NOT_APPLICABLE` for SAST rather than defaulting to 0% or 100%. If a CI token expires while uploading SARIF, that is **CI credential health**, distinct from **DAST app login**.

## 9. Scan Success Is Not Detection Effectiveness

A reliable completed scan may report zero issues, yet that does not prove:
- Zero vulnerabilities exist.
- Rules have sufficient sensitivity.
- Zero false negatives exist.
- Authorization and business logic were tested.
- Feature flags turned off in staging were tested.
- Findings were triaged properly.

To measure detection capability, use **ground-truth cases** and separate metrics:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

Never treat a scan that failed to reach an API as a TN. **Zero findings + auth coverage gap ≠ zero vulnerabilities**. Teams should maintain two linked dashboards: *scan reliability/authenticated coverage* and *verified findings/remediation*.

## 10. “Valid Login” Is Not Merely HTTP 200

For DAST, separate three levels:
1. **Login-flow validity:** did login/refresh create a session for the right test principal?
2. **Session checkpoint validity:** at a given time, is the session still active with the right role/tenant?
3. **Authenticated operation coverage:** did that session actually test the mandatory APIs?

`POST /login` returning 200 with HTML “Invalid password” fails. `GET /api/me` returning 200 with buyer B's identity when testing as buyer A also fails. Conversely, buyer A reading object B2 and receiving 403 **may be a passing authorization negative control**, not a login failure.

### 10.1. Valid Oracle for Login

A login is `VALID` when:
- Target host/environment and test account are authorized.
- Read-only identity endpoint confirms expected **principal, role, and tenant**.
- An authorized positive-control operation is genuinely reached/allowed.
- Not relying solely on cookie presence, client-side token decoding, redirects, or status 200.
- No login page, anonymous fallback, or cached response from another user.
- Evidence is reviewable without storing raw tokens/session IDs in metrics.

Not every system exposes `/api/me`. Use an equivalent identity endpoint or read-only control defined by the service owner; if it cannot be verified safely, record auth validity as `UNKNOWN`.

### 10.2. Classifying via Positive/Negative Controls

| Scenario | Auth/Session | Authorization | Assessment |
| --- | --- | --- | --- |
| A reads A1 200 matching fixture | VALID if identity A verified | Positive PASS | Can scan A |
| A reads B2 returns 403 | Possibly VALID | Negative PASS | Do not count as login fail |
| Both A→A1 and A→B2 return 403 | UNKNOWN | Deny-all or bad CSRF | `AUTH_COVERAGE_GAP` |
| 200 but body is login HTML | INVALID | Untested | `AUTH_COVERAGE_GAP` |
| `/api/me` returns principal B instead of A | INVALID | Untested | `PRINCIPAL_MISMATCH`, investigate |
| Positive API returns 429 | Possibly VALID | Did not reach handler | `THROTTLED_COVERAGE_GAP` |
| 401 token expired | INVALID at checkpoint | Did not reach authz | Bounded refresh |

## 11. Valid Login-Flow Rate Formula

An **eligible login attempt** is an attempt to log in or refresh **using test credentials expected to be valid**. Negative security tests intentionally submitting wrong passwords are **excluded** from this denominator.

\[
\mathrm{ValidLoginFlowRate}
=\frac{\text{eligible attempts passing identity + positive controls}}
{\text{eligible login attempts executed}}\times100\%.
\]

If you want to measure reliability against **scheduled** login obligations, create a separate metric with denominator `required planned login attempts`. Never use executed attempts as the sole denominator, or skipped login jobs vanish.

### 11.1. Example

Out of 20 eligible login attempts:
- 15 confirm buyer A/role/tenant.
- 2 return the login page despite HTTP 200.
- 1 token is expired when calling the identity endpoint.
- 1 times out.
- 1 returns principal B instead of A.

Rate = `15/20 = 75%`.

The principal B case is a severe isolation issue beyond a normal low metric. Do not retry infinitely and overwrite the wrong-identity evidence.

### 11.2. Zero Denominator

A public-only run requiring no login has metric **N/A** (auth requirement `NONE`), not 100%. An authenticated run requiring login where the script failed to execute is a **planned login failure**, not `N/A`.

## 12. Session Checkpoint Rate and Missing Telemetry

To know if a session stays alive during a long scan, place checkpoints before the scan, between route groups, after refresh, and before completion.

\[
\mathrm{ObservedCheckpointValidity}
=\frac{\text{checkpoints executed and VALID}}
{\text{checkpoints with observable results}}\times100\%.
\]

\[
\mathrm{PlannedCheckpointCoverage}
=\frac{\text{checkpoints with results}}
{\text{required checkpoints per plan}}\times100\%.
\]

\[
\mathrm{PlannedCheckpointSuccess}
=\frac{\text{required checkpoints VALID}}
{\text{required checkpoints per plan}}\times100\%.
\]

### 12.1. Commonly Misread Example

A run requires 10 checkpoints:
- 6 have results: 5 valid, 1 invalid.
- 4 are lost due to a runner crash.

Then:
- Observed validity = `5/6 ≈ 83.3%`.
- Planned coverage = `6/10 = 60%`.
- Planned success = `5/10 = 50%`.

A dashboard printing only 83.3% hides **40% missing checkpoint evidence**. Always display all three alongside raw counts. If the plan contains no checkpoints, the rate is N/A—do not assume the session was healthy.

## 13. Authenticated API Coverage Rate

A valid session does not prove the scanner tested every necessary endpoint. Define the set of **required operation-role pairs** = `(method, route template, principal/role, tenant/test state)`.

\[
\mathrm{AuthenticatedOperationCoverage}
=\frac{\text{required pairs tested with valid identity}}
{\text{required pairs in approved scope}}\times100\%.
\]

Include in the numerator when:
- The request actually reached the handler.
- Principal/role/tenant matched.
- Input/state were valid for the operation.
- Planned checks completed.
- No login redirect, CSRF failure, or 429 occurred before the handler.
- No scan safety violations occurred.

### 13.1. Example

| Required Operation | Identity | Handler | Tested | Count |
| --- | --- | --- | --- | --- |
| GET /api/me as buyer A | VALID | Reached | YES | 1 |
| GET /orders/A1 as buyer A | VALID | Reached | YES | 1 |
| GET /orders/B2 as buyer A | VALID | Reached | Negative oracle YES | 1 |
| GET /orders/search as buyer A | EXPIRED | NO | NO | 0 |
| GET /exports/{id} as support S | UNKNOWN | NO | NO | 0 |
| GET /api/me as support S | VALID | Reached | YES | 1 |

Coverage = `4/6 ≈ 66.7%`. Do not claim “private API tested” just because buyer A logged in at the start of the scan.

### 13.2. Do Not Substitute Admin for Every Role

Buyer, support, and admin have different surfaces. Running the whole scan with an admin account does not prove buyer policies were tested. BOLA requires A1/B2 fixtures, positive A→A1 and B→B2, and negative A→B2 per real permissions. If an expected deny returns 403, do not decrement the login-validity metric.

## 14. Session Continuity: Gaps Between Checkpoints

Two valid checkpoints at start and finish do not guarantee the session remained valid throughout the middle. A token could expire mid-scan, causing some probes to get 401 before an auth refresh succeeds prior to the final checkpoint.

Record:
- Timestamps of auth state transitions.
- Unexpected 401/302 responses on authenticated operations.
- Checkpoints before each critical operation group.
- Checkpoints immediately after refresh/re-login.
- Operations missed during an invalid session window.
- Retry/refresh counts to spot login storms.
- Maximum sampling interval and uncertainty.

If telemetry is dense enough, you can **estimate**:

\[
\mathrm{ValidSessionTimeFraction}
=\frac{\text{time verified valid}}
{\text{time session required}}\times100\%.
\]

Do not interpolate continuous validity from only start/end checks. For sparse samples, rely on checkpoint validity and operation coverage as primary metrics.

## 15. Reading 200/302/401/403/429 in Test Context

| Code / Symptom | Possible Meaning | Cross-Check With |
| --- | --- | --- |
| 200 JSON matching principal | Session likely valid | Schema, identity, role, tenant |
| 200 HTML login | Unauthenticated for API | Content-Type/body signature |
| 204 on dedicated probe | Possibly valid | Independent identity oracle |
| 302/303 to login | Session expired / auth required | Redirect chain |
| 401 | Missing/expired token | Challenge/token lifecycle |
| 403 | Authorization deny or CSRF/WAF | Positive control, handler logs |
| 404 | Route/object nonexistent | Route inventory, test fixture |
| 429 | Rate limit | Retry-After, scanner budget |
| 5xx | App/proxy error | Healthcheck/traces, impact |
| 200 with another user's data | Identity/cache mismatch | **Stop and investigate** |
| MFA/CAPTCHA challenge | Automation lacks approved test flow | Approval/identity governance |

A 403 on A→B2 may be a passing negative authorization test. A 403 on A→A1 when allow is expected may indicate a broken session or CSRF failure. **Do not count all 2xx as valid logins, nor all 4xx as invalid logins.**

### 15.1. Interpreting Deny-All

- A→A1 returns 200 with A1 JSON, A→B2 returns 403: evidence of valid auth and passing negative authz.
- Both A→A1 and A→B2 return 403: possibly missing CSRF or wrong principal; **does not prove BOLA is prevented**.
- A→B2 returns 200 with B2 data: potential BOLA requiring oracle/triage; not merely a “login success issue”.

## 16. Cookies, OAuth/OIDC, SSO, and Token Refresh

Common causes of declining valid-login rates:
- Incomplete OAuth/OIDC redirect/state/nonce handling.
- Expired access token with failing refresh flow.
- Cookie `Secure`, `HttpOnly`, `SameSite`, or Domain/Path preventing transmission.
- CSRF token out of sync with the login session.
- Scanner accidentally fuzzing `Authorization`/cookie headers.
- Unapproved SSO/MFA/CAPTCHA automation flows.
- Session rotation invalidating old cookies.
- Wrong `Host`/proxy domain causing cross-site redirects.
- Sticky session, load balancer, or cache inconsistency.
- Login retries triggering rate limits or lockouts.

| Mechanism | Verification Point | Notes |
| --- | --- | --- |
| Form + session cookie | Identity API, own-object positive | Never log cookie values |
| Bearer/JWT | Server identity and operation reachability | Client-side claim decoding is insufficient |
| OAuth/OIDC | Full approved login flow and app session | Never bypass MFA without authorization |
| API key | Identity/role at handler | Never use production keys |
| mTLS | Test cert identity and authorized API | Valid cert ≠ valid authz |
| Multi-role | Separate contexts and checkpoints | Never substitute admin for buyer |

If auth cannot be automated safely, record `AUTH_AUTOMATION_UNSUPPORTED` and transition to controlled manual/API testing; never lower oracle validity just to boost rates.

## 17. Auth Failure Taxonomy to Fix Root Causes

| Internal Reason Code | Symptom | Owner |
| --- | --- | --- |
| `INVALID_CREDENTIAL` | Wrong/expired test credential | Identity fixture owner |
| `LOGIN_REDIRECT_LOOP` | Repeated 302s | SSO/proxy/app |
| `CSRF_MISMATCH` | Positive operation returns 403 | Login script/app |
| `EXPIRED_SESSION` | Valid earlier, 401 later | Session/refresh |
| `WRONG_PRINCIPAL` | Identity differs from expected | **Security incident review** |
| `ROLE_TENANT_MISMATCH` | Wrong role/tenant | Test identity/app |
| `REFRESH_FAILED` | Renewal failed | Automation/identity |
| `RATE_LIMITED` | 429 or account lockout | Scanner budget/auth |
| `MFA_UNSUPPORTED` | No authorized test flow | Governance |
| `MISSING_POSITIVE_CONTROL` | Own-object unverified | Test harness |
| `HANDLER_NOT_REACHED` | Login/404 instead of API | Discovery/scope |
| `TELEMETRY_MISSING` | Checkpoints not recorded | Metrics pipeline |
| `PRINCIPAL_CACHE_LEAK` | Another tenant's data returned | App/cache, high priority |

Store **multiple reason codes per run** when applicable instead of keeping a single generic failure field. An intentional negative test returning 401 must not be logged as the scanner losing its session.

## 18. Safe Session Healthcheck Scenario

On staging `orders-api` with synthetic data:
1. Seed buyer A/B and objects A1/B2.
2. Record run ID and non-sensitive fixture principal IDs.
3. Log in buyer A via the official flow.
4. `GET /api/me` verifies identity/role/tenant A.
5. `GET /api/orders/A1` must succeed.
6. `GET /api/orders/B2` must be denied without leaking B2 data.
7. Verify CSRF with authorized requests without triggering dangerous mutations.
8. Record redacted checkpoints; never store raw bearer tokens/cookies.
9. Re-check between operation groups, after refresh, and at scan end.
10. If the principal changes, stop and investigate; mark operations in the affected interval as untested.
11. Revoke credentials, reset synthetic fixtures, and verify cleanup.

### 18.1. Sample State Machine

```mermaid
stateDiagram-v2
    [*] --> AUTH_REQUIRED
    AUTH_REQUIRED --> LOGIN_IN_PROGRESS
    LOGIN_IN_PROGRESS --> VALIDATED: identity + own-object
    LOGIN_IN_PROGRESS --> AUTH_FAILED: invalid identity
    VALIDATED --> EXPIRED: 401 or expiration
    VALIDATED --> PRINCIPAL_MISMATCH: unexpected identity
    EXPIRED --> REFRESHING
    REFRESHING --> VALIDATED: refreshed + revalidated
    REFRESHING --> AUTH_FAILED
    PRINCIPAL_MISMATCH --> STOP_AND_INVESTIGATE
    AUTH_FAILED --> STOP_OR_APPROVED_RETRY
```

Do not treat the fact that the scanner is still sending HTTP traffic as proof of a valid session. **Identity and handler reachability** are two separate conditions.

## 19. Event Metrics Design: More Than a Single Boolean

A scan obligation should store:
- `obligation_id`, `attempt_id`, `run_id`.
- `service`, `environment`, `scanner`, and `technique`.
- `source_commit`, `target_image_digest`.
- `scope_revision`, `rule_or_policy_revision`.
- `required_modules` or `required_operation_role_pairs`.
- `scheduled_at`, `deadline_at`, `started_at`, `completed_at` UTC.
- `execution_state`, `coverage_state`, `report_state`, `safety_state`.
- `retry_index`, `terminal_reason_codes`.
- Raw findings and reviewed findings separated.
- `data_quality_state` when events are missing/corrupt.

For DAST, also store:
- `auth_context_id` (opaque ID containing no secrets).
- `test_role`, `test_tenant_fixture` as synthetic labels.
- `login_flow_id`, `checkpoint_id`.
- `principal_match`, `role_match`, `tenant_match` verified by trusted probes.
- `positive_control_passed`, `negative_control_passed`.
- `reached_operation_pairs`/`coverage_gaps`.
- `refresh_count`, `auth_failure_reasons`.

### 19.1. Illustrative Internal JSON Event

```json
{
  "schema_version": "training-effectiveness-v1",
  "event_type": "scan_attempt_finished",
  "obligation_id": "OB-2026-EXAMPLE-001",
  "run_id": "RUN-001",
  "attempt_id": "RUN-001-A2",
  "service": "synthetic-orders-api",
  "scanner": "ZAP",
  "technique": "DAST_AUTHENTICATED",
  "environment": "isolated-staging",
  "target_image_digest": "record-from-deployment-controller",
  "scope_revision": "approved-api-scope-v1",
  "policy_revision": "approved-zap-policy-v1",
  "scheduled_at_utc": "2026-12-01T00:00:00Z",
  "deadline_at_utc": "2026-12-01T02:00:00Z",
  "execution_state": "COMPLETE",
  "coverage_state": "AUTH_COVERAGE_GAP",
  "report_state": "VALID",
  "auth": {
    "required": true,
    "test_role": "buyer-a-fixture",
    "required_checkpoints": 10,
    "observed_checkpoints": 6,
    "valid_checkpoints": 5,
    "required_operation_pairs": 6,
    "tested_operation_pairs": 4,
    "reason_codes": ["EXPIRED_SESSION"]
  },
  "verified_scan_success": false,
  "blocking_findings": null,
  "evidence": "restricted-redacted-run-record"
}
```

This is **not ZAP-native JSON**. `verified_scan_success=false` even when the scanner is COMPLETE and the report is VALID is right, because authenticated coverage is missing. `blocking_findings=null` means **undetermined**, not zero findings.

### 19.2. Ensuring Trustworthy Data Sources

A trusted collector/evaluator must source evidence from:
- Scheduler/obligation registry.
- CI/scanner run events.
- Deployment artifact identity.
- Trusted scan config registry.
- API identity checkpoints/gateway access logs.
- Report parser with version/schema tests.
- Cleanup/authorization records.

A JSON file inside a PR self-declaring `scan_success=true` is not independent evidence. Never let PR authors edit policies or scan IDs to self-approve a gate.

## 20. Normalizing Events by Schema and Provenance

Do not calculate rates by grepping “Scan finished” in logs:
- The tool may log finished before exporting the report.
- A job may retry or have multiple phases.
- Logs may be lost in a runner crash.
- An old report may be uploaded during a new run.
- An identity checkpoint may belong to the previous image before deployment.
- The scheduler may fail to create a job without the metrics pipeline knowing.

### 20.1. Data Flow

```mermaid
flowchart LR
    A["Trusted scheduler"] --> B["Required obligations"]
    C["Scanner and CI attempts"] --> D["Schema validation + event storage"]
    E["Auth probes and gateway"] --> D
    F["Artifact + policy registry"] --> D
    B --> G["Metric evaluation"]
    D --> G
    G --> H["Versioned verdict + reason codes"]
    H --> I["Dashboard, SLO, alerts"]
    H --> J["Current-artifact CI gate"]
```

Handle duplicate events, out-of-order messages, partial writes, and retries. Preserve event history; snapshot aggregations are **logic-versioned** outputs rather than overwriting raw events.

### 20.2. Three Concurrent States

A run can simultaneously have:
- `execution_state=COMPLETE`.
- `coverage_state=AUTH_COVERAGE_GAP`.
- `security_finding_state=CONFIRMED_HIGH`.

Interpretation: the tool finished running, authenticated testing was insufficient, and there is still a real vulnerability to fix. A single PASS/FAIL label does not support debugging.

## 21. Collecting Data from Each Tool Type

### 21.1. Semgrep

- Source commit/ruleset hash.
- CLI/CI result, exit mode.
- Files analyzed, skipped/ignored, parser/config errors.
- JSON/SARIF report when supported by the workflow.
- Scan duration and warnings.
- Positive-control fixture when evaluating rule quality.

If Semgrep exits nonzero due to a **policy-violating finding**, that may be a **gate failure**, not an execution failure. Read the contract of the actual invocation/version used.

### 21.2. CodeQL

- Database create/build/extraction results.
- Captured languages/modules.
- Query suite/pack revisions.
- Query execution completion and valid SARIF/report.
- Source commit.
- Extraction/capture error status.

If the database lacks the auth module, a successful query run still has a **source coverage gap**.

### 21.3. ZAP

- Plan/job/stage status, policy revision, rule config.
- Context, test user/role/session config.
- Discovered/reached/tested operation inventory.
- Identity and own-object positive controls.
- Auth checkpoints/refresh events.
- Passive/active completion, scan errors.
- Report validity and normalized findings.
- Request budgets/safety/cleanup.

Zero ZAP alerts when only seeing `302 /login` is **not DAST success**.

### 21.4. Burp or Other DAST Tools When Present

Automated API capabilities may depend on edition/license. If tested manually only, report **human-reviewed coverage/sign-off** separately instead of fabricating scanner API completion. For real orchestration, check terminal job status, pagination, identity, and report provenance.

## 22. CI/CD Pipeline: Running Scan Metrics Alongside Finding Gates

A pipeline can:
1. Create an obligation from a trusted PR/release policy.
2. Pin the commit and deploy the matching image digest.
3. Verify scanner credentials/scope/ruleset.
4. Run Semgrep/CodeQL/ZAP per respective jobs.
5. Collect exit codes, errors, stages, reports, and metadata.
6. Run auth probes if DAST requires login.
7. Compare actual coverage against the approved inventory.
8. Compute the obligation verdict and store reason codes.
9. Compute dashboard metrics using the same versioned logic.
10. Triage findings and apply a separate finding gate.
11. Clean up/revoke test credentials and store evidence.
12. Return a release decision with scope limitations.

| Event | Scan Verified? | Finding/Release Gate |
| --- | --- | --- |
| Semgrep full scope detects High issue | Yes | May `BLOCK_FINDINGS` |
| CodeQL completes query yet DB misses module | No | `BLOCK_INCOMPLETE` |
| ZAP full auth/coverage and no blocking findings | Yes | May `PASS_WITH_SCOPE` |
| ZAP “COMPLETE” yet only saw login | No | `BLOCK_AUTH_COVERAGE` |
| Runner timeout, empty JSON | No | `BLOCK_INCOMPLETE` |
| Report parse error | No | `BLOCK_INVALID_REPORT` |
| Complete scan yet sent out of scope | Invalid / safety breach | `SAFETY_INCIDENT_STOP` |

**A 99% weekly SLO does not permit a specific release to skip a required scan.** Gates must be based on scans of the **exact build/artifact**, not an org-wide percentage.

### 22.1. Pipeline Contract Example, Not Vendor Config

```yaml
# Internal, NOT a ZAP/GitHub Actions schema.
scan_effectiveness_contract:
  service: "synthetic-orders-api"
  obligation_source: "trusted-release-policy"
  techniques:
    - "Semgrep-SAST"
    - "CodeQL-SAST"
    - "ZAP-authenticated-DAST"
  artifact:
    source_commit: "resolve-from-ci"
    staging_image_digest: "resolve-from-deployment"
    scan_scope_revision: "resolve-from-trusted-registry"
  execution:
    full_scan_completion_required: true
    required_modules_or_operations_verified: true
    report_valid_required: true
    failure_state: "BLOCK_INCOMPLETE"
  dast_auth:
    roles: ["buyer-a-test", "support-test"]
    identity_oracle: "approved-read-only-identity-probe"
    own_object_positive: true
    other_tenant_negative: true
    checkpoint_schedule: "before-between-after"
    on_principal_mismatch: "STOP_AND_INVESTIGATE"
    on_missing_checkpoints: "BLOCK_COVERAGE"
  metrics:
    obligation_success: "trusted-evaluator-calculates"
    first_attempt_success: "trusted-evaluator-calculates"
    login_validity: "trusted-evaluator-calculates"
    checkpoint_coverage: "trusted-evaluator-calculates"
    authenticated_operation_coverage: "trusted-evaluator-calculates"
  release:
    require_current_build_verified: true
    unknown_data_fails_closed: true
    findings_evaluated_separately: true
```

The `true` fields above are only **policy requirements**, not proof that jobs ran or were approved.

## 23. Derived Metrics That Should Appear on Dashboards

| Metric | Formula / Meaning | Purpose |
| --- | --- | --- |
| `required_scan_obligations` | Count of due obligations | Denominator |
| `verified_on_time_scans` | Valid obligations completed on time | Numerator |
| `first_pass_verified` | Verified on first attempt | Stability |
| `eventually_verified` | Verified after retries | Recovery |
| `scan_attempts_total` | Actual attempts | Cost and load |
| `execution_completed_attempts` | Terminal-complete attempts | Tool health |
| `required_auth_logins` | Planned login flows | Planned denominator |
| `eligible_login_attempts` | Executed eligible login attempts | Flow health |
| `valid_login_attempts` | Passed identity + positive control | Login-flow numerator |
| `required_auth_checkpoints` | Planned checkpoints | Planned denominator |
| `observed_auth_checkpoints` | Probes with results | Data availability |
| `valid_auth_checkpoints` | Valid probes | Checkpoint numerator |
| `required_operation_pairs` | Approved operation × role set | Coverage denominator |
| `tested_authenticated_pairs` | Reached handler with right identity | Coverage numerator |
| `auth_gap_runs` | Runs with auth coverage gap | Root-cause trend |
| `missing_scan_runs` | Obligations with zero attempts | Scheduler health |
| `invalid_report_runs` | Report parse/format errors | Adapter health |
| `scan_duration_seconds` | Elapsed time per attempt | Timeout/budget |
| `login_refresh_attempts` | Refresh volume | Session churn |
| `session_mismatch_events` | Principal differs from expected | **Security investigation** |

### 23.1. Do Not Confuse Metrics with Goals

A team may set operational SLOs, such as **98% of obligations verified complete on time monthly** for a cohort and **99% checkpoint validity** for authenticated DAST. These are **illustrative internal goals**, not industry or OWASP standards.

Document:
- Cohort and scope.
- Minimum denominator/sample count.
- Monitoring window.
- SLO owner and incident threshold.
- Handling of excluded/unknown cases.
- Whether the SLO applies after retries or on first pass.
- What consequences follow (alerts, reliability work), and note that it **does not replace release gates**.

## 24. Dashboards Should Answer Both “How Much” and “Why”

A useful dashboard has four sections:

**A. Obligation Coverage**
- Required scans due and completed.
- Verified on-time / eventual / first-attempt rates.
- Missing runs, overdue pending runs, retry amplification.
- Critical services lacking valid scans.

**B. Execution Health**
- Scanner failures/timeouts/cancellations.
- Duration p50/p95, queue latency, retry counts.
- Invalid parsers/reports, rule-loading/extraction errors.
- Policy/target artifact drift.

**C. DAST Authentication Health**
- Eligible login attempts, valid login rate.
- Planned/observed/valid session checkpoints.
- Role-specific operation coverage.
- 401/302(login)/403(CSRF)/429 frequencies by meaning.
- Token refresh failures, wrong-principal alerts.

**D. Security Results**
- Confirmed High-impact findings, FP/duplicate/unknown counts.
- Time to triage/remediate/retest.
- Critical uncovered risk classes.
- Findings surfaced even when scans were incomplete.

### 24.1. Example Weekly Table

| Service | Due Scans | Verified On Time | Success | Auth Checkpoints VALID/Required | Required API Pairs Tested |
| --- | ---: | ---: | ---: | ---: | ---: |
| orders-api | 20 | 18 | 90% | 84/100 (84%) | 18/20 (90%) |
| identity-api | 10 | 6 | 60% | 30/80 (37.5%) | 5/12 (41.7%) |
| public-catalog | 20 | 20 | 100% | N/A (public-only) | N/A for auth |
| **Total** | **50** | **44** | **88%** | **114/180 (63.3%)** | **23/32 (71.9%)** |

**Figures are illustrative only.** The overall 88% rate easily masks `identity-api` at 60% with low authenticated coverage. When aggregating auth metrics, **exclude N/A cohorts** while displaying the public-only reason separately.

### 24.2. Useful Visual Narrative

- Weekly success line chart keeping numerator/denominator visible.
- Stacked bar of reason codes per service rather than one generic “failed”.
- Heatmap of scan × role × operation showing reached/tested/missing.
- Latency/retry chart to spot scheduler bottlenecks.
- “Last verified scan age” for critical services.
- Top auth failures table: expired tokens, redirect loops, CSRF mismatches.
- Widgets stay **N/A** instead of turning green when observations are missing.

Never draw fake metric lines and claim them as real results. Dashboards should read from a verified event registry.

## 25. Choosing SLIs/SLOs: Serving Reliability, Not Auto-Compliance

An **SLI** is a defined measurement; an **SLO** is a target for that SLI over a window, for example:
- `VerifiedOnTimeScanRate ≥ 98%` monthly for required nightly SAST.
- `PlannedCheckpointSuccess ≥ 99%` over a rolling window for authenticated DAST.
- `AuthenticatedOperationCoverage = 100%` for required operations of **a release** before using the DAST gate.

These are **example targets** that must be finalized by service/AppSec/platform owners based on risk, budget, and environment.

### 25.1. “Every Route” Differs from “99% Checkpoints”

An operational SLO may tolerate a few failed checkpoints if recovery occurs, but you cannot skip scanning a route handling sensitive customer data when release policy requires full coverage. An average SLO **is not automatically a quality gate for a specific artifact**.

### 25.2. Error Budget

If the success SLO is 99%, the allowed operational failure rate is 1%. Across 1,000 eligible obligations, the theoretical error budget is 10 failed obligations.

If 30 actually fail:
- Success = 970/1000 = 97%.
- Failure fraction = 3%.
- Failure fraction / allowed = 3% / 1% = **3× error-budget burn**.

**This does not mean you are allowed to skip 10 mandatory release scans.** Budgets help prioritize reliability work, not override security decisions.

### 25.3. Small Sample Rates

If today has 1 mandatory scan and it fails, arithmetic success is 0%, which is not enough to conclude the whole system is trending poorly. Therefore:
- Display sample sizes.
- Enforce minimum sample counts for paging thresholds or combine with incident signals.
- Track missing runs on critical services independently of sample thresholds.
- Compare across cohorts and sensible rolling windows.
- Never “smooth” away High-impact failures.

## 26. Alerting: Effective Operations Require Tiering

### 26.1. Urgent or Requiring Immediate Investigation

- Scanner sent requests outside approved scope.
- DAST identity probe saw **wrong principal/tenant**.
- Cross-tenant data leak in auth regression.
- Scan caused unexpected state mutations or external payments/emails.
- Credentials/tokens leaked into reports/logs.
- Required release scan targeted wrong image/commit.
- A critical service lacks a verified scan before gate.

These are not merely “low metrics”; they may be security or governance incidents.

### 26.2. Same-Day Action Alerts

- On-time verified scan success drops below SLO on a sufficiently large cohort.
- Auth checkpoint success drops sharply after deployment.
- Spike in `401`/login redirects on required operation pairs.
- CodeQL extraction fails on a mandatory module.
- Semgrep skipped files climb due to rule/ignore drift.
- Repeated report parser/schema errors.
- Retry amplification exceeds baseline.
- DAST scan duration repeatedly approaches timeout.

### 26.3. Long-Term Tracking

- Scope coverage drifting behind new modules/routes.
- Token refresh failing on TTL cycles.
- Scan duration growing as repo/scope expands.
- High false positives overloading reviewers.
- Critical services showing widening gaps between verified scans.

### 26.4. Avoiding Alert Storms

If one SSO outage causes 200 requests to receive 401, do not fire 200 identical pages. Group by `run_id + auth_context + reason_code`, open one incident, and list affected operations. Still, **do not delete request counts**, as they are needed to analyze load and when sessions broke.

## 27. When Rates Drop, Do Not Immediately Blame the Scanner

A drop may result from:
- Changes to tool version, rule pack, or scan configuration.
- Application deploy changing auth/session behavior.
- Test identity locked or expired.
- Staging network/proxy/certificate error.
- Increased CI concurrency.
- Database/memory exhaustion causing scanner timeout.
- New source module outside scan scope.
- API spec missing route or changed method.
- Report adapter version incompatibility.
- Telemetry collector dropping events.
- Expanded scan schedule changing the denominator.
- Metric calculation revision changing.

To investigate, correlate the **changepoint** against:
- Deploy/build/config changes.
- Scanner/CI upgrades.
- Auth provider changes.
- Source/route inventories.
- Failure taxonomy and top impacted services.
- Raw results/provenance.
- Positive/negative controls before and after.

Never “fix the metric” by removing failures from the denominator or lowering auth validity criteria.

## 28. Relational Data Model for Accurate Calculation

Data can be stored in **internal** tables like the following (not native tables of SonarQube/CodeQL/ZAP):

### 28.1. `scan_obligations` Table

| Column | Meaning |
| --- | --- |
| `obligation_id` | Unique ID for obligation |
| `service_id` | Service |
| `technique` | SAST/DAST mode |
| `due_at_utc` | Deadline |
| `required` | In cohort per policy |
| `policy_revision` | Policy snapshot |
| `source_commit` / `image_digest` | Target identity |
| `verified_at_utc` | Timestamp of verified completion if achieved |
| `verified_success` | Boolean from trusted evaluator, not from PR |
| `on_time` | Completed before deadline |
| `terminal_reason` | Failure/success reason |

### 28.2. `scan_attempts` Table

| Column | Meaning |
| --- | --- |
| `attempt_id` | Unique ID |
| `obligation_id` | Foreign key |
| `attempt_index` | 1, 2, ... |
| `started_at_utc` / `ended_at_utc` | Timing |
| `execution_status` | Complete/failed/timeout... |
| `coverage_status` | Complete/partial/auth gap |
| `report_valid` | Parser/schema evidence |
| `scanner_version` / `ruleset_digest` | Provenance |
| `reason_codes` | Breakdown |

### 28.3. `auth_checkpoints` Table

| Column | Meaning |
| --- | --- |
| `checkpoint_id` | Unique within run |
| `obligation_id` | Links to scan |
| `auth_context_id` | Contains no credentials |
| `role` / `fixture_tenant` | Safe labels |
| `planned_at_utc` | Scheduled timestamp |
| `observed_at_utc` | Null if no evidence |
| `identity_valid` | Null if unknown |
| `positive_control_valid` | Null if unknown |
| `reason_codes` | Auth failure taxonomy |

**Recommendation:** Separate scheduled/expected checkpoint rows from observed events; if you store only observed events, lost events **disappear from the denominator**.

## 29. Illustrative SQL: Calculating Rates by Due Obligations

Assuming PostgreSQL and the internal schema above. This is **training pseudocode SQL**, not for running on production, and may require adjusting types/schemas:

```sql
-- Example 1: denominator from obligation registry, not from scan logs.
SELECT
    service_id,
    technique,
    COUNT(*) AS due_obligations,
    COUNT(*) FILTER (
        WHERE verified_success = TRUE
          AND on_time = TRUE
    ) AS verified_on_time,
    ROUND(
      100.0 * COUNT(*) FILTER (
          WHERE verified_success = TRUE
            AND on_time = TRUE
      ) / NULLIF(COUNT(*), 0),
      2
    ) AS success_pct
FROM scan_obligations
WHERE required = TRUE
  AND due_at_utc >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND due_at_utc <  TIMESTAMPTZ '2026-12-08 00:00:00+00'
GROUP BY service_id, technique
ORDER BY service_id, technique;
```

`NULLIF(COUNT(*),0)` avoids division by zero. The query above emits no row for a service with **zero obligations**; dashboards must reconcile against the **service inventory** to show N/A and alert on missing expected schedules.

### 29.1. Avoiding Multiplying Obligations by Joining Attempts

Common bug: joining `scan_obligations` with `scan_attempts` and running `COUNT(*)`, causing an obligation with 3 retries to occupy 3× the denominator. If attempt counts are needed, compute them in a subquery/CTE first and join results aggregated by `obligation_id`.

```sql
WITH attempt_count AS (
    SELECT obligation_id, COUNT(*) AS attempts
    FROM scan_attempts
    GROUP BY obligation_id
)
SELECT
    o.service_id,
    COUNT(*) AS obligations_with_any_attempt,
    SUM(a.attempts) AS total_attempts,
    ROUND(
      SUM(a.attempts)::numeric / NULLIF(COUNT(*), 0), 2
    ) AS retry_amplification
FROM scan_obligations o
JOIN attempt_count a USING (obligation_id)
WHERE o.required = TRUE
GROUP BY o.service_id;
```

This query counts **only obligations with at least one attempt**, matching the definition of amplification. Report obligations with zero attempts in a separate metric.

### 29.2. Checkpoint Coverage and Validity in SQL

Assuming one row exists for **each planned checkpoint**, even when no event arrived:

```sql
SELECT
    role,
    COUNT(*) AS required_checkpoints,
    COUNT(*) FILTER (
        WHERE observed_at_utc IS NOT NULL
    ) AS observed_checkpoints,
    COUNT(*) FILTER (
        WHERE observed_at_utc IS NOT NULL
          AND identity_valid = TRUE
          AND positive_control_valid = TRUE
    ) AS valid_checkpoints,
    ROUND(
      100.0 * COUNT(*) FILTER (
          WHERE observed_at_utc IS NOT NULL
            AND identity_valid = TRUE
            AND positive_control_valid = TRUE
      ) / NULLIF(COUNT(*), 0),
      2
    ) AS planned_success_pct
FROM auth_checkpoints
WHERE planned_at_utc >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND planned_at_utc <  TIMESTAMPTZ '2026-12-08 00:00:00+00'
GROUP BY role;
```

This measures planned success, **not observed validity**; for observed validity, divide by the observed count. In a real system, use `role` as a group label only if roles are a small category that does not expose identities.

## 30. Prometheus: Counters/Gauges and Cardinality Limits

A metric design can use counters:
- `devsecops_scan_obligations_finalized_total{scanner,service_tier,result}`.
- `devsecops_scan_attempts_total{scanner,result,reason}`.
- `devsecops_auth_checkpoints_total{service_tier,role,result}`.
- `devsecops_auth_checkpoints_planned_total{service_tier,role}`.
- `devsecops_authenticated_operations_total{service_tier,role,result}`.

Ensure **exact-once or idempotent increments** from the trusted evaluator; never replay counters on collector retries. Each finalized scan obligation is **one event**, not one event per attempt.

### 30.1. PromQL Example for On-Time Rate

```promql
sum(increase(
  devsecops_scan_obligations_finalized_total{result="verified_on_time"}[7d]
))
/
sum(increase(
  devsecops_scan_obligations_finalized_total[7d]
))
```

If the denominator is 0, display **N/A / No data** instead of substituting 100%. `increase()` can produce floating-point values from extrapolation when scrapes are irregular; for exact audit counts, also rely on the event store.

### 30.2. PromQL Example for Checkpoint Validity

```promql
sum(increase(
  devsecops_auth_checkpoints_total{result="valid"}[7d]
))
/
sum(increase(
  devsecops_auth_checkpoints_total[7d]
))
```

This returns **observed checkpoint validity** when the counter increments for valid/invalid/unknown observed checkpoints per contract. To report planned checkpoint success, use the **planned denominator** rather than treating missing telemetry checkpoints as observed invalid without recording a reason.

### 30.3. Never Put High-Cardinality or Secret Data in Labels

Do not use as Prometheus labels:
- Full URLs/query strings.
- Raw usernames/emails/tenant IDs.
- Bearer tokens/cookies/session IDs.
- Raw scanner issue IDs or per-run UUIDs.
- Unique image digests/commits on long-lived metrics.
- Arbitrary error messages or HTTP bodies.

These cause **cardinality explosion** and security exposure. Use stable categorical labels such as `scanner`, `service_tier`, `role_class`, `result`, and `reason_code`; store run-level detail in an access-restricted log/event store.

## 31. Integrity and Privacy of the Metrics Themselves

Security scan metrics are themselves sensitive data:
- Knowing which service lacks scans helps attackers.
- Auth failure logs can contain test principals, tenants, or tokens.
- Reports can contain source snippets or HTTP response PII.
- Run IDs/URLs can map internal endpoints.
- Tags can expose architecture or testing schedules.

Practices:
1. Log the minimum data necessary for diagnosis.
2. Redact all secrets/PII; never put raw HTTP in metrics.
3. Enforce need-to-know access control on dashboards.
4. Store raw evidence in a restricted repository with retention/TTL.
5. Hash/digest for integrity checks where needed, without treating hashing as hiding everything.
6. Record policy/schema versions and provenance.
7. Monitor metrics collector errors and missing events.
8. Test parsers and deduplication to prevent double counting.
9. Enforce ownership and approval when changing SLOs/denominators.
10. Maintain an incident procedure if logs/reports leak credentials.

A dashboard fed by PR-authored JSON declaring `success=true` without a trusted source **cannot serve as a security gate**.

## 32. Offline Python Lab 1: Measuring Scan Success Without Double-Counting Retries

This lab models a registry of **required scan obligations**. It does not invoke Semgrep, CodeQL, ZAP, CI, or the network, and touches no filesystem. Goals:
- Compute obligation-level success rates accurately.
- Separate first-attempt and eventual completion.
- Keep required scans with zero runs in the denominator.
- Avoid multiplying the denominator on retries.
- Return `None` when the denominator is zero.
- Reject inconsistent data and duplicate IDs.
- Disallow `AUTH_COVERAGE_GAP`/`INVALID_REPORT` as verified success.

### 32.1. Input and Output Model

```python
# training_scan_reliability.py
# Python 3.10+, standard library only.
from dataclasses import dataclass
from typing import Optional
import unittest


TERMINAL_OUTCOMES = frozenset({
    "COMPLETE_VERIFIED",
    "COMPLETE_PARTIAL",
    "AUTH_COVERAGE_GAP",
    "TARGET_MISMATCH",
    "FAILED",
    "TIMED_OUT",
    "CANCELLED",
    "BLOCKED_SAFETY",
    "INVALID_REPORT",
    "NOT_RUN",
    "UNKNOWN",
})


@dataclass(frozen=True)
class ScanObligation:
    obligation_id: str
    required: bool
    due: bool
    outcome: str
    on_time: bool
    attempts: int
    first_attempt_verified: bool


@dataclass(frozen=True)
class ScanMetrics:
    due: int
    on_time_verified: int
    eventual_verified: int
    first_pass_verified: int
    obligations_with_attempt: int
    total_attempts: int
    missing_run: int
    failed_or_unknown: int

    def on_time_rate(self) -> Optional[float]:
        return self.on_time_verified / self.due if self.due else None

    def eventual_rate(self) -> Optional[float]:
        return self.eventual_verified / self.due if self.due else None

    def first_pass_rate(self) -> Optional[float]:
        return self.first_pass_verified / self.due if self.due else None

    def retry_amplification(self) -> Optional[float]:
        return (
            self.total_attempts / self.obligations_with_attempt
            if self.obligations_with_attempt else None
        )


def evaluate_scans(rows: list[ScanObligation]) -> ScanMetrics:
    seen: set[str] = set()
    due = on_time = eventual = first = attempted = tries = missing = bad = 0

    for row in rows:
        if not row.obligation_id.strip():
            raise ValueError("blank obligation ID")
        if row.obligation_id in seen:
            raise ValueError("duplicate obligation ID")
        seen.add(row.obligation_id)

        if row.outcome not in TERMINAL_OUTCOMES:
            raise ValueError("invalid outcome")
        if row.attempts < 0:
            raise ValueError("negative attempt count")
        if row.outcome == "NOT_RUN" and row.attempts != 0:
            raise ValueError("NOT_RUN must have zero attempts")
        if row.outcome != "NOT_RUN" and row.attempts == 0:
            raise ValueError("outcome cannot exist without attempt")
        if row.first_attempt_verified:
            if row.outcome != "COMPLETE_VERIFIED" or row.attempts < 1:
                raise ValueError("first pass cannot be unverified")
        if row.on_time and row.outcome != "COMPLETE_VERIFIED":
            raise ValueError("on-time verification needs verified outcome")

        # Only required obligations THAT ARE DUE enter the denominator.
        if not row.required or not row.due:
            continue

        due += 1
        verified = row.outcome == "COMPLETE_VERIFIED"

        if verified:
            eventual += 1
            if row.on_time:
                on_time += 1
            if row.first_attempt_verified:
                first += 1
        else:
            bad += 1

        if row.attempts > 0:
            attempted += 1
            tries += row.attempts
        else:
            missing += 1

    return ScanMetrics(
        due=due,
        on_time_verified=on_time,
        eventual_verified=eventual,
        first_pass_verified=first,
        obligations_with_attempt=attempted,
        total_attempts=tries,
        missing_run=missing,
        failed_or_unknown=bad,
    )


def obligation(
    obligation_id: str,
    outcome: str = "COMPLETE_VERIFIED",
    attempts: int = 1,
    on_time: bool = True,
    first_pass: bool = True,
    required: bool = True,
    due: bool = True,
) -> ScanObligation:
    return ScanObligation(
        obligation_id, required, due, outcome,
        on_time, attempts, first_pass
    )


class ScanReliabilityTests(unittest.TestCase):
    def test_one_success(self):
        m = evaluate_scans([obligation("a")])
        self.assertEqual(m.on_time_rate(), 1.0)
        self.assertEqual(m.eventual_rate(), 1.0)

    def test_zero_obligations_is_na(self):
        m = evaluate_scans([])
        self.assertIsNone(m.on_time_rate())
        self.assertIsNone(m.eventual_rate())
        self.assertIsNone(m.retry_amplification())

    def test_missing_required_run_is_failure(self):
        m = evaluate_scans([
            obligation("a", "NOT_RUN", attempts=0,
                       on_time=False, first_pass=False),
        ])
        self.assertEqual(m.due, 1)
        self.assertEqual(m.missing_run, 1)
        self.assertEqual(m.on_time_rate(), 0.0)

    def test_auth_gap_not_verified(self):
        m = evaluate_scans([
            obligation("a", "AUTH_COVERAGE_GAP",
                       on_time=False, first_pass=False),
        ])
        self.assertEqual(m.eventual_rate(), 0.0)

    def test_invalid_report_not_verified(self):
        m = evaluate_scans([
            obligation("a", "INVALID_REPORT",
                       on_time=False, first_pass=False),
        ])
        self.assertEqual(m.failed_or_unknown, 1)

    def test_late_verified_not_on_time(self):
        m = evaluate_scans([
            obligation("a", on_time=False, first_pass=True),
        ])
        self.assertEqual(m.on_time_rate(), 0.0)
        self.assertEqual(m.eventual_rate(), 1.0)
        self.assertEqual(m.first_pass_rate(), 1.0)

    def test_retry_does_not_multiply_obligation(self):
        m = evaluate_scans([
            obligation("a", attempts=2, first_pass=False),
        ])
        self.assertEqual(m.due, 1)
        self.assertEqual(m.total_attempts, 2)
        self.assertEqual(m.retry_amplification(), 2.0)

    def test_ten_obligations_thirteen_attempts(self):
        rows = [
            obligation(f"first-{i}") for i in range(7)
        ]
        rows.extend([
            obligation(f"retry-{i}", attempts=2, first_pass=False)
            for i in range(2)
        ])
        rows.append(
            obligation("failed", "FAILED", attempts=2,
                       on_time=False, first_pass=False)
        )
        m = evaluate_scans(rows)
        self.assertEqual((m.due, m.total_attempts), (10, 13))
        self.assertAlmostEqual(m.on_time_rate(), 0.9)
        self.assertAlmostEqual(m.first_pass_rate(), 0.7)
        self.assertAlmostEqual(m.retry_amplification(), 1.3)

    def test_not_due_not_in_denominator(self):
        m = evaluate_scans([
            obligation("future", due=False),
        ])
        self.assertEqual(m.due, 0)

    def test_nonrequired_not_in_denominator(self):
        m = evaluate_scans([
            obligation("ad-hoc", required=False),
        ])
        self.assertEqual(m.due, 0)

    def test_duplicate_id_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([obligation("a"), obligation("a")])

    def test_blank_id_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([obligation(" ")])

    def test_invalid_outcome_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([obligation("a", outcome="MAGIC_PASS")])

    def test_negative_attempt_count_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", attempts=-1)
            ])

    def test_not_run_with_attempts_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="NOT_RUN", attempts=1,
                           on_time=False, first_pass=False)
            ])

    def test_outcome_without_attempt_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="FAILED", attempts=0,
                           on_time=False, first_pass=False)
            ])

    def test_first_pass_invalid_status_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="FAILED",
                           on_time=False, first_pass=True)
            ])

    def test_unverified_on_time_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_scans([
                obligation("a", outcome="FAILED",
                           on_time=True, first_pass=False)
            ])


if __name__ == "__main__":
    unittest.main()
```

If learners save the file in a **separate lab**, they can run:

```bash
python -m unittest -v training_scan_reliability
```

**Python or unit tests were not executed in STEP 4.** The 18 tests above illustrate the logic and do not verify a real scanner. In production:
- The registry must record obligations prior to execution.
- Outcome and on-time status must be computed from trusted status/provenance.
- All attempts/retries must be captured completely.
- `COMPLETE_VERIFIED` must check source/target/scope and report.
- Scans occurring after deadlines may generate multiple timestamps requiring a clear policy.
- Never allow PRs to self-declare outcomes/first pass.
- Not-yet-due obligations should not fail prematurely.
- If data looks suspicious, mark it unknown and reconcile against sources.

### 32.2. Intentional Limitations of the Exercise

This model does not handle:
- Event time vs due-time windows.
- Retry ordering and idempotent event ingestion.
- Per-module partial coverage.
- Auth checkpoints/tenants.
- Findings risk/quality gates.
- Safety incidents and cleanup on canceled runs.
- Confidence intervals/trend detection.
- Duplicate worker jobs within the same attempt.
- Eventual completion after the observation window.

Each piece should be verified via integration tests before using verdicts on releases.

## 33. Offline Python Lab 2: Login and Checkpoint Rates Without Artificial Inflation

The second exercise separates three datasets:
- **Login attempts:** login attempts expected to use valid accounts.
- **Required checkpoints:** scheduled identity/session checks, even if telemetry is lost.
- **Required operation-role pairs:** APIs actually requiring testing under the right principal.

This enables distinguishing:
- Login flow working yet checkpoints lost.
- Checkpoints valid yet API unreached.
- Positive control failing due to account/role.
- Negative logins intentionally using wrong passwords not depressing normal scanner login reliability.
- Zero denominator returning `N/A`.
- Duplicate events not double-counted.

### 33.1. Computation Model

```python
# training_auth_reliability.py
# Python 3.10+, standard library only.
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class LoginAttempt:
    attempt_id: str
    eligible: bool
    started: bool
    identity_match: Optional[bool]
    own_object_positive: Optional[bool]


@dataclass(frozen=True)
class AuthCheckpoint:
    checkpoint_id: str
    required: bool
    observed: bool
    identity_match: Optional[bool]
    own_object_positive: Optional[bool]


@dataclass(frozen=True)
class RequiredOperation:
    operation_key: str
    required: bool
    reached: bool
    session_valid: bool
    tested: bool


@dataclass(frozen=True)
class AuthMetrics:
    planned_logins: int
    attempted_eligible_logins: int
    valid_login_attempts: int
    required_checkpoints: int
    observed_checkpoints: int
    valid_checkpoints: int
    required_operations: int
    tested_authenticated_operations: int

    def valid_login_rate(self) -> Optional[float]:
        n = self.attempted_eligible_logins
        return self.valid_login_attempts / n if n else None

    def planned_login_success(self) -> Optional[float]:
        n = self.planned_logins
        return self.valid_login_attempts / n if n else None

    def observed_checkpoint_validity(self) -> Optional[float]:
        n = self.observed_checkpoints
        return self.valid_checkpoints / n if n else None

    def planned_checkpoint_coverage(self) -> Optional[float]:
        n = self.required_checkpoints
        return self.observed_checkpoints / n if n else None

    def planned_checkpoint_success(self) -> Optional[float]:
        n = self.required_checkpoints
        return self.valid_checkpoints / n if n else None

    def authenticated_operation_coverage(self) -> Optional[float]:
        n = self.required_operations
        return self.tested_authenticated_operations / n if n else None


def unique_nonempty_ids(items, key_name: str) -> None:
    seen: set[str] = set()
    for item in items:
        key = getattr(item, key_name)
        if not isinstance(key, str) or not key.strip():
            raise ValueError("missing unique key")
        if key in seen:
            raise ValueError("duplicate key")
        seen.add(key)


def evaluate_auth(
    logins: list[LoginAttempt],
    checks: list[AuthCheckpoint],
    operations: list[RequiredOperation],
) -> AuthMetrics:
    unique_nonempty_ids(logins, "attempt_id")
    unique_nonempty_ids(checks, "checkpoint_id")
    unique_nonempty_ids(operations, "operation_key")

    planned_login = attempted_login = valid_login = 0
    required_checks = observed_checks = valid_checks = 0
    required_ops = tested_ops = 0

    for login in logins:
        if not login.started and (
            login.identity_match is not None
            or login.own_object_positive is not None
        ):
            raise ValueError("unstarted login has result")

        # eligible=False: intentional bad-credential negative tests
        # do not belong to the normal scanner login SLI.
        if not login.eligible:
            continue

        planned_login += 1
        if login.started:
            attempted_login += 1
            if (
                login.identity_match is True
                and login.own_object_positive is True
            ):
                valid_login += 1

    for check in checks:
        if not check.observed and (
            check.identity_match is not None
            or check.own_object_positive is not None
        ):
            raise ValueError("missing checkpoint has invented result")

        if not check.required:
            continue

        required_checks += 1
        if check.observed:
            observed_checks += 1
            if (
                check.identity_match is True
                and check.own_object_positive is True
            ):
                valid_checks += 1

    for operation in operations:
        if operation.tested and (
            not operation.reached or not operation.session_valid
        ):
            raise ValueError("tested operation lacks valid session/handler")

        if not operation.required:
            continue

        required_ops += 1
        if operation.tested:
            tested_ops += 1

    return AuthMetrics(
        planned_logins=planned_login,
        attempted_eligible_logins=attempted_login,
        valid_login_attempts=valid_login,
        required_checkpoints=required_checks,
        observed_checkpoints=observed_checks,
        valid_checkpoints=valid_checks,
        required_operations=required_ops,
        tested_authenticated_operations=tested_ops,
    )


def valid_login(key="l1") -> LoginAttempt:
    return LoginAttempt(key, True, True, True, True)


def valid_check(key="c1") -> AuthCheckpoint:
    return AuthCheckpoint(key, True, True, True, True)


def valid_operation(key="GET:orders:buyer-A") -> RequiredOperation:
    return RequiredOperation(key, True, True, True, True)


class AuthReliabilityTests(unittest.TestCase):
    def test_all_three_rates_one(self):
        m = evaluate_auth(
            [valid_login()], [valid_check()], [valid_operation()]
        )
        self.assertEqual(m.valid_login_rate(), 1.0)
        self.assertEqual(m.planned_checkpoint_success(), 1.0)
        self.assertEqual(m.authenticated_operation_coverage(), 1.0)

    def test_zero_samples_is_not_100_percent(self):
        m = evaluate_auth([], [], [])
        self.assertIsNone(m.valid_login_rate())
        self.assertIsNone(m.planned_checkpoint_success())
        self.assertIsNone(m.authenticated_operation_coverage())

    def test_missing_planned_login_not_excluded(self):
        m = evaluate_auth(
            [
                valid_login(),
                LoginAttempt("missing", True, False, None, None),
            ], [], []
        )
        self.assertEqual(m.valid_login_rate(), 1.0)
        self.assertEqual(m.planned_login_success(), 0.5)

    def test_invalid_login_reduces_attempt_rate(self):
        m = evaluate_auth([
            valid_login("good"),
            LoginAttempt("bad", True, True, False, False),
        ], [], [])
        self.assertEqual(m.valid_login_rate(), 0.5)

    def test_wrong_principal_is_invalid(self):
        m = evaluate_auth([
            LoginAttempt("mismatch", True, True, False, True),
        ], [], [])
        self.assertEqual(m.valid_login_rate(), 0.0)

    def test_negative_bad_password_excluded(self):
        m = evaluate_auth([
            valid_login("real"),
            LoginAttempt("negative-test", False, True, False, False),
        ], [], [])
        self.assertEqual(m.planned_logins, 1)
        self.assertEqual(m.valid_login_rate(), 1.0)

    def test_missing_checkpoint_lowers_planned_success(self):
        m = evaluate_auth([], [
            valid_check(),
            AuthCheckpoint("missing", True, False, None, None),
        ], [])
        self.assertEqual(m.observed_checkpoint_validity(), 1.0)
        self.assertEqual(m.planned_checkpoint_coverage(), 0.5)
        self.assertEqual(m.planned_checkpoint_success(), 0.5)

    def test_observed_invalid_checkpoint(self):
        m = evaluate_auth([], [
            AuthCheckpoint("expired", True, True, False, False),
        ], [])
        self.assertEqual(m.observed_checkpoint_validity(), 0.0)

    def test_unknown_observed_identity_not_valid(self):
        m = evaluate_auth([], [
            AuthCheckpoint("unknown", True, True, None, None),
        ], [])
        self.assertEqual(m.planned_checkpoint_success(), 0.0)

    def test_zero_checkpoints_na(self):
        m = evaluate_auth([valid_login()], [], [])
        self.assertIsNone(m.observed_checkpoint_validity())

    def test_optional_checkpoint_not_counted(self):
        m = evaluate_auth([], [
            AuthCheckpoint("optional", False, False, None, None),
        ], [])
        self.assertEqual(m.required_checkpoints, 0)

    def test_missing_operation_lowers_coverage(self):
        m = evaluate_auth([], [], [
            valid_operation("own"),
            RequiredOperation("search", True, False, False, False),
        ])
        self.assertEqual(m.authenticated_operation_coverage(), 0.5)

    def test_operation_claimed_tested_without_auth_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [], [
                RequiredOperation("bad", True, True, False, True),
            ])

    def test_operation_claimed_tested_without_handler_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [], [
                RequiredOperation("bad", True, False, True, True),
            ])

    def test_optional_operation_not_in_denominator(self):
        m = evaluate_auth([], [], [
            RequiredOperation("optional", False, False, False, False),
        ])
        self.assertIsNone(m.authenticated_operation_coverage())

    def test_duplicate_login_ids_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([valid_login(), valid_login()], [], [])

    def test_duplicate_checkpoint_ids_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [valid_check(), valid_check()], [])

    def test_duplicate_operation_ids_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [], [
                valid_operation(), valid_operation()
            ])

    def test_missing_checkpoint_with_result_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([], [
                AuthCheckpoint("c", True, False, True, True),
            ], [])

    def test_unstarted_login_with_result_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_auth([
                LoginAttempt("l", True, False, True, True),
            ], [], [])


if __name__ == "__main__":
    unittest.main()
```

Learners can save the file in a separate lab and run:

```bash
python -m unittest -v training_auth_reliability
```

**Python/tests were not executed during authoring.** The 20 test functions only illustrate logic invariants; they do not claim QA execution. Inputs `identity_match=True` and `session_valid=True` in production must be **verified by trusted probes**, not self-declared by PRs.

### 33.2. Model Limitations

- Does not execute logins, CSRF/OIDC/SSO.
- Does not understand owner/tenant permissions in business DBs.
- Does not distinguish expected 403 denials from automatic CSRF denials.
- Does not classify partial scan stages/false positives.
- Does not block out-of-scope scanners.
- Does not support continuous valid-session-time integration.
- Does not integrate real OpenTelemetry/Prometheus.
- Does not verify test fixtures were seeded properly.
- Does not verify scan completion/rule execution.
- Does not reflect role-dependent coverage if `operation_key` is mapped poorly.
- Does not handle security incidents on `wrong principal`.
- Does not produce an independent release verdict.

The goal is for learners to recognize that **login success, checkpoint validity, and operation coverage are three distinct measurements**.

## 34. Linking Both Labs: Scan Success Must Depend on Required Auth Evidence

A real system can combine:
1. Is the scan obligation complete?
2. Did tool execution finish?
3. Do target/build/rule/scope match?
4. For authenticated DAST, did the login plan pass identity checks?
5. Did required session checkpoints and operations satisfy the contract?
6. Is the report valid and were all pages of data retrieved?
7. Did safety/cleanup pass?
8. Should the findings risk gate block?

Conditions 1–7 determine **verified scan completion**; condition 8 determines **security risk acceptance**.

### 34.1. Example of Two Different Outcomes

**Run A:** ZAP finishes, report valid, no High findings, yet authenticated operation coverage is only 3/10. Verdict: `AUTH_COVERAGE_GAP`; metric `success=false`, no release PASS.

**Run B:** ZAP finishes, all 10/10 required operations reached, one confirmed High issue found. Verdict: scan `COMPLETE_VERIFIED`; security gate `BLOCK_FINDINGS`.

This is the core pair of examples: **a tool finding a vulnerability is not a broken tool**; a tool that checks insufficiently cannot be trusted even with a clean report.

## 35. Twenty Scenarios That Distort Rates

| Code | Observation | Wrong Conclusion | Proper Handling |
| --- | --- | --- | --- |
| T1 | ZAP zero alerts because it saw only login | DAST success | `AUTH_COVERAGE_GAP` |
| T2 | Semgrep nonzero exit due to security findings | Scanner crash | Separate execution and finding gate |
| T3 | CodeQL DB misses auth module | Full scan success | `PARTIAL_COVERAGE` |
| T4 | Required PR scan skipped by scheduler | Omitted from denominator | `NOT_RUN` still counted |
| T5 | One scan retried four times | Four release scans | One obligation, four attempts |
| T6 | Zero scans due | Report 100% | `N/A`, count=0 |
| T7 | HTTP 200 yet body is login HTML | Valid login | Identity and positive control |
| T8 | Buyer A→B2 gets 403 | Login failed | Negative authz may PASS |
| T9 | Both A→A1 and A→B2 get 403 | BOLA blocked | Deny-all/CSRF may be broken |
| T10 | Token refreshed at end of run | Entire run valid | Check invalid interval, missed APIs |
| T11 | Four checkpoints lost | Report only 5/6 validity | Report planned 5/10 and missing |
| T12 | SAST has no user login | Login validity 100% | `N/A` |
| T13 | DAST uses admin | Buyer routes tested | Separate role/tenant |
| T14 | Global success 99%, critical service 0% | System healthy | Alert separately on critical service |
| T15 | Scan completes after deadline | On-time success | Separate eventual/on-time |
| T16 | JSON parser fails returning `[]` | No vulnerabilities | `INVALID_REPORT` |
| T17 | Image changes mid-scan | Result usable | `TARGET_MISMATCH` |
| T18 | Most DAST probes hit 429 | Scan tested enough | `THROTTLED_COVERAGE_GAP` |
| T19 | Login negative test uses wrong password | Lowers scanner login reliability | Separate intentional negative cohort |
| T20 | Scanner finds High issue | Scan failed | Verified scan, finding gate BLOCK |

For every scenario, determine the **unit of measurement, numerator/denominator, evidence, failure reason, owner, and whether the current artifact provides sufficient basis for a release decision**.

## 36. Case Study: A Week with 30 Scan Obligations

Suppose an operations team has:
- 30 required scan obligations due.
- 24 completed verified on time.
- 2 completed verified late.
- 2 DAST execution complete yet auth coverage gap.
- 1 CodeQL timeout.
- 1 scheduler skip.

Across the DAST jobs:
- 40 planned eligible login flows, 32 executed, 28 valid.
- 120 required session checkpoints, 100 observed, 85 valid.
- 70 required authenticated operation-role pairs, 42 tested.

### 36.1. Calculating the Numbers

| Metric | Calculation | Result |
| --- | --- | --- |
| On-time verified scan success | `24/30` | 80% |
| Eventual verified success | `26/30` | 86.7% |
| Login validity among attempted | `28/32` | 87.5% |
| Planned login success | `28/40` | 70% |
| Observed checkpoint validity | `85/100` | 85% |
| Planned checkpoint coverage | `100/120` | 83.3% |
| Planned checkpoint success | `85/120` | 70.8% |
| Authenticated operation coverage | `42/70` | 60% |

**All figures are hypothetical.** Do not compare SAST rates against login rates, as their subjects and denominators differ. A week with 80% on-time scan success still faces a more serious issue: missing auth coverage on mandatory APIs.

### 36.2. Reading the Numbers Properly

- The two auth-gap scans cannot count as verified completion.
- Planned login success of 70% is lower than 87.5% observed because 8 flows **did not run**.
- Missing 20/120 session checkpoints may conceal intervals where the session was invalid.
- 60% operation coverage is insufficient if release policy requires 100% on critical routes.
- A CodeQL timeout is a SAST/CI issue, **not placed in the login denominator**.
- Findings from partial runs are still retained and triaged.

### 36.3. Improvement Priorities

Fix the scheduler skip, CodeQL timeout, and auth refresh/CSRF; add checkpoint telemetry and check positive controls; curb login retry storms; rerun affected operations on the right image; keep quality gates fail-closed until evidence is sufficient.

## 37. Runbook When Success Rates Drop

```mermaid
flowchart TD
    A["SLI falls / required scan missing"] --> B{"Metric cohort or data pipeline changed?"}
    B -- "Yes" --> C["Audit schema, denominator, duplicates"]
    B -- "No" --> D{"Scheduler and scanner started?"}
    D -- "No" --> E["Fix CI, queue, permissions"]
    D -- "Yes" --> F{"Execution, scope and report verified?"}
    F -- "No" --> G["Build, rules, extraction, target, parser"]
    F -- "Yes" --> H{"DAST requires auth?"}
    H -- "Yes" --> I{"Identity and operations reached?"}
    I -- "No" --> J["Login, CSRF, session, role, fixture"]
    I -- "Yes" --> K["Triage findings separately"]
    H -- "No" --> K
    C --> L["Recompute trusted metrics"]
    E --> L
    G --> L
    J --> L
    K --> L
```

### 37.1. On-Call Checklist

1. Record SLI revision, cohort, time window, and counts.
2. Compare planned obligations against attempts present in the collector.
3. Break down affected services, scanners, and auth roles.
4. Inspect top reason codes and scanner completion.
5. Compare source/image/policy versions before and after.
6. For SAST, check file inventory, CodeQL extraction, and rule loading.
7. For DAST, check identity, own-object control, CSRF, token refresh, and reached operations.
8. Look for missing events, duplicate event IDs, or parser errors.
9. If wrong principal/out-of-scope/side effects appear, **stop and handle per incident policy**.
10. Fix root causes and rerun within authorized scope under the retry budget.
11. Recompute metrics from the trusted registry without manually editing denominators.
12. Write a postmortem and update automation/regression tests.

Never retry indefinitely: repeated logins can lock accounts, and excessive active probes can overload staging.

## 38. Monitoring the Measurement System Itself

A metrics pipeline can also break. Monitor:
- Event ingestion success rate.
- Required obligations with zero attempts.
- Latency from scanner completion to finalized metric.
- Count of duplicate/out-of-order events.
- Count of `UNKNOWN`, `INVALID_REPORT`, `TELEMETRY_MISSING`.
- Schema migration/adapter version mismatches.
- Checkpoint emission gaps.
- Stale reports or target mismatches.
- On-call response latency.
- Unapproved policy/exception changes.

### 38.1. Triggers to Re-Evaluate SLIs

- Scanner/CI/ruleset version changes.
- Application adds a language, module, route, or role.
- Auth flow changes from session cookie to OIDC or changes token TTL.
- PR/nightly/release cadence changes.
- New scanner added or coverage policy changed.
- Metrics schema/Prometheus exporter changed.
- A false PASS occurred due to auth or report integrity.
- A service begins handling more sensitive data.

**SLIs must be versioned and recomputable from raw events**, or trends before and after changes will be incomparable.

## 39. Weekly Effectiveness Report Template (Illustrative)

```yaml
# Internal report, NOT a vendor schema and NOT real data.
weekly_scan_effectiveness:
  report_id: "TRAINING-METRICS-031"
  period_utc: "2026-12-01/2026-12-08"
  cohort: "required-due-obligations"
  formula_revision: "training-v1"
  source: "trusted-obligation-and-events"
  reviewed_by: "NOT_ASSIGNED"

  scan_results:
    due_required: 30
    verified_on_time: 24
    verified_eventual: 26
    auth_coverage_gap: 2
    tool_timeout: 1
    missing_run: 1
    on_time_pct: 80.0
    eventual_pct: 86.67

  auth_results:
    planned_eligible_logins: 40
    attempted_eligible_logins: 32
    valid_logins: 28
    attempted_login_valid_pct: 87.5
    planned_login_success_pct: 70.0
    required_checkpoints: 120
    observed_checkpoints: 100
    valid_checkpoints: 85
    planned_checkpoint_success_pct: 70.83

  api_coverage:
    required_operation_role_pairs: 70
    tested_operation_role_pairs: 42
    coverage_pct: 60.0

  controls:
    source_and_policy_provenance: "NOT_MEASURED"
    scanner_report_integrity: "NOT_MEASURED"
    credentials_revoked: "NOT_VERIFIED"

  security_findings:
    confirmed_critical: null
    pending_triage: null
    release_decision: "NOT_EVALUATED"

  actions:
    - "investigate-scheduler-skip"
    - "fix-auth-refresh-and-checkpoints"
    - "investigate-codeql-timeout"
    - "improve-required-route-coverage"

  limitations:
    - "All values are synthetic training examples"
```

Do not treat `NOT_MEASURED` as success. Real reports require owners, redacted run links/evidence, scan versions, timestamps, exclusion conditions, and failure remediation plans.

## 40. Practice: Calculating Rates for Six Scan Obligations

Suppose a CI pipeline has the following data:

| ID | Scanner | Attempts | Execution | Coverage | On-Time Verified? | Finding |
| --- | --- | ---: | --- | --- | --- | --- |
| R1 | Semgrep | 1 | COMPLETE | VERIFIED | YES | High confirmed |
| R2 | CodeQL | 2 | Retry then COMPLETE | VERIFIED | YES | 0 new |
| R3 | ZAP | 1 | COMPLETE | LOGIN_ONLY | NO | 0 |
| R4 | ZAP | 1 | COMPLETE | VERIFIED | YES | Medium pending |
| R5 | Semgrep | 1 | TIMED_OUT | UNKNOWN | NO | Partial |
| R6 | ZAP | 0 | NOT_RUN | UNKNOWN | NO | Unknown |

R1–R6 are **six required obligations**, all due. R2 has two attempts due to a retry.

### 40.1. Problems

1. Count obligations, attempts, and obligations with at least one attempt.
2. Calculate eventual verified scan success.
3. Calculate first-attempt verified rate.
4. Calculate on-time verified rate.
5. Calculate retry amplification.
6. Explain why R1 can be a scan success yet block the release.
7. Explain why R3 lacks DAST verified coverage.
8. How should R5's partial findings be handled?
9. Where must R6's missing run appear?
10. Design two auth probes for buyer A and support S.
11. Choose Prometheus labels without tokens/user IDs.
12. Explain why Medium pending in R4 is not automatically a false positive.

### 40.2. Guided Answers

- Required obligations: **6**.
- Attempts: **6** (R1=1, R2=2, R3=1, R4=1, R5=1, R6=0).
- Obligations with attempt: **5**.
- Verified obligations: R1, R2, R4 = **3/6 = 50%** eventual/on-time verified.
- First-attempt verified: R1, R4 = **2/6 ≈ 33.3%**.
- Retry amplification: `6/5 = 1.2`.
- R1 scanner worked validly; the High finding can trigger `BLOCK_FINDINGS`.
- R3 execution finished, yet auth was invalid: `AUTH_COVERAGE_GAP`.
- R5 is incomplete, yet already-observed findings are retained for triage.
- R6 stays in the denominator; zero attempts happened because the scheduler failed.
- R4 requires reviewing Medium in context rather than automatically downgrading severity.

**Note:** Total attempts = 6, not 7; when joining a multi-attempt table, sum properly per obligation and avoid multiplying the denominator on joins. If a report miscalculates, fix it before acting on conclusions.

## 41. Self-Check Questions

1. Why is scanner exit 0 not necessarily verified scan success?
2. Why does a CodeQL database missing a module not count as full-scope success?
3. Is Semgrep detecting a High issue a scanner failure?
4. Why is an obligation registry needed to measure missing runs?
5. Do four retries increase obligations or attempts?
6. Distinguish first-pass, eventual, and on-time verified.
7. With zero obligations due, what is the rate?
8. Why can a company-wide weighted rate hide a 0% critical service?
9. Is HTTP 200 login HTML a valid login?
10. How do you verify the right principal, role, and tenant?
11. Does A→B2 returning 403 mean the session is invalid?
12. What must be checked if A→A1 also returns 403?
13. Why is checkpoint validity insufficient if telemetry is lost?
14. Distinguish login-flow validity and authenticated operation coverage.
15. Does a successful refresh at the end of a scan prove the whole scan was valid?
16. How do 401, 403, and 429 differ semantically?
17. Should SAST login validity be N/A or 100%?
18. Are intentional wrong-password tests included in reliability?
19. Scanner times out yet finds a real issue: what do you do?
20. How do the security findings gate and scan integrity gate differ?
21. Name three fields that must not go into metric labels.
22. What risk arises if a parser fails and returns `[]`?
23. Who has authority to change cohort/exception policies?
24. Does a 99% weekly SLO allow a release to skip a mandatory scan?
25. What must you do when an identity probe returns an unexpected principal?

### 41.1. Short Answers

1. Scope/coverage/report may be missing.
2. Source data is missing.
3. No; the finding gate can block.
4. To count skipped obligations that produced no scanner event.
5. Attempts increase; obligations stay unchanged.
6. They differ by attempt order and deadline.
7. N/A, count=0.
8. High-volume projects can overwhelm low-volume critical services.
9. No; identity and positive controls are required.
10. Identity endpoint and own-object positive oracle.
11. No; negative authz deny may be working as intended.
12. Session/CSRF/harness and positive control.
13. Observed only measures surviving data; a planned denominator is needed.
14. One measures the login flow; the other measures APIs actually tested.
15. No; permissions could have dropped mid-scan.
16. Missing auth, authz/CSRF deny, throttling.
17. N/A for application login.
18. No; that is a separate negative-test cohort.
19. Retain the finding and mark the scan incomplete.
20. A scan finding issues can still be completed.
21. Cookies/tokens, user emails, full URLs/queries.
22. False-clean security verdict.
23. Authorized owner with approval and audit.
24. No; releases evaluate their own specific artifact.
25. Stop/investigate principal mismatch and preserve evidence safely.

## 42. Implementation Checklist for Scan and Auth Effectiveness Measurement

### A. Defining the Two Metric Groups

- [ ] Owner and metric definition revision assigned.
- [ ] Required obligations recorded before scanner runs.
- [ ] Consistent time window / due-time cohort selected.
- [ ] Scan obligation, attempt, and retry distinguished.
- [ ] Execution completion separated from verified coverage.
- [ ] First-pass, on-time, and eventual metrics tracked.
- [ ] Zero denominator returns N/A, never auto-100%.
- [ ] Missing or unknown data never auto-passes.
- [ ] Approved exclusions / accepted skips policy defined.
- [ ] Operational SLOs do not replace finding/release gates.

### B. DAST Authentication and Operation Reachability

- [ ] Authorized test accounts/tenants used.
- [ ] Identity endpoint or equivalent oracle present.
- [ ] Positive own-object control confirms valid access.
- [ ] Negative other-object control yields expected denial.
- [ ] 200 HTML login page never counted as valid.
- [ ] Not every 403 counted as login failure.
- [ ] Checkpoints track planned, observed, and missing counts.
- [ ] Re-verified after refresh/session rotation.
- [ ] Separate operation-role inventory and coverage tracked.
- [ ] Intentionally invalid password tests placed in a separate cohort.
- [ ] Login retry/rate/account-lockout limits enforced.
- [ ] Wrong principal/tenant mismatch investigated as top priority.

### C. Scanners and Observational Data

- [ ] Semgrep source/rules/files/ignored paths verified.
- [ ] CodeQL build extraction/modules/query suites verified.
- [ ] ZAP context/auth/operations/rules/report match plan.
- [ ] Reports linked to exact source commit/image/scan run.
- [ ] Finding-related CI exit codes not confused with scanner crashes.
- [ ] Scanner timeouts/invalid reports do not create fake zero findings.
- [ ] Event IDs and retries not double-counted.
- [ ] Missing ingested events detected.
- [ ] Metrics include numerator, denominator, sample count, and time window.
- [ ] Breakdowns exist by service, scanner, environment, and role.
- [ ] Tokens, cookies, emails, and run UUIDs omitted from Prometheus labels.
- [ ] Raw evidence redacted and stored restricted with retention.

### D. CI/CD, Quality Gates, and Response

- [ ] Missing required scan → `BLOCK_INCOMPLETE`.
- [ ] Wrong artifact → `TARGET_MISMATCH`.
- [ ] Missing source module → `COVERAGE_GAP`.
- [ ] Login-page-only → `AUTH_COVERAGE_GAP`.
- [ ] Incomplete scanner → never PASS even if partial findings are useful.
- [ ] Completed scan with real issues → separate security finding gate.
- [ ] High overall SLO does not override a missing release scan.
- [ ] Request/time/role/tenant safety controls enforced for DAST.
- [ ] Temporary credentials cleaned up/revoked post-scan.
- [ ] Runbook, owner, escalation, and incident handling established.
- [ ] Canary/regression tests executed on auth/scanner/policy changes.
- [ ] Plan exists to re-evaluate SLIs when scope/stack changes.

## 43. Summary

- **Scan success rate must be measured by required obligations**, including jobs missed by the scheduler. Retries are separate attempts; do not multiply the obligation denominator.
- **Tool terminal completion differs from verified scan completion.** You need the matching artifact, source/module/API scope, rule policy, authentication (if required by DAST), and a valid report.
- **Login validity is not the HTTP 200 rate.** Identity/role/tenant and positive controls must pass; a 403 on a negative authorization test can be completely valid.
- **There are three distinct authentication lenses:** login-flow success, session checkpoint validity/coverage, and authenticated operation coverage. Never substitute one for another.
- **N/A and UNKNOWN must retain their meaning.** Missing checkpoints, parser failures, or zero sample sizes must never become 100% or “0 vulnerabilities”.
- **Semgrep/CodeQL are SAST** and have no application login session like ZAP. They must be measured via source extraction, rulesets, and report integrity.
- **Findings and scanner reliability are independent:** a scanner discovering a vulnerability is not a tool failure; a scanner with insufficient coverage returning an empty report is not a security success.
- **SLOs serve operational improvement**, whereas release gates evaluate the scan and findings of the exact artifact under risk policy.
- **Trustworthy dashboards require counts, denominators, cohorts, reasons, provenance, and limitations**, not a single green number.
- **Metrics are security data that require protection:** prevent PRs from self-declaring success, telemetry loss, duplicate events, secret leaks, and policy drift.

Applying these principles enables DevSecOps teams to measure **whether scanners actually reached what needed testing** before relying on SAST/DAST findings for security decisions.
