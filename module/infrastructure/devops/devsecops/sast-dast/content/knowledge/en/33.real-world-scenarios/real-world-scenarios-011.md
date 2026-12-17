# Pipeline Requires Emergency Release When the Security Gate Fails

## Learning Objectives and Central Scenario

In the **DEVSECOPS_SAST_DAST** module, learners distinguish **SAST** (pre-runtime source code analysis) from **DAST** (testing a running application), use evidence from **Semgrep, CodeQL, and OWASP ZAP** to verify vulnerabilities, and integrate checks into **CI/CD**. One difficult scenario is not getting the scanner to run, but **deciding what to do when the system needs an emergency patch while the security quality gate reports a failure**.

After this lesson, you can:

1. Distinguish a **gate failing due to missing test evidence** from a **gate blocking due to real security risk** and a **gate error caused by CI/configuration**.
2. Decide when an "emergency release" request is a **valid incident/emergency change**, rather than an arbitrary excuse to bypass controls.
3. Organize cross-functional triage among incident commander, engineering, security, SRE, release approver, and business owner.
4. Read Semgrep, CodeQL, and ZAP results by **source SHA, deployed artifact, rule profile, scope, authentication, and coverage**, avoiding "0 alerts = safe."
5. Propose alternatives—**hold release, evaluated rollback, feature flag disablement, narrowed patch, fast fix, re-run checks**—before considering a conditional emergency release mechanism.
6. Design an **emergency change/break-glass mechanism with approval, bounded scope and time, automated controls, audit, and follow-up**, without disabling SAST/DAST.
7. Document decisions including **risk acceptance**, monitoring/rollback conditions, owner, expiration, and follow-up obligations, even when a scanner failed.
8. Build a decision matrix and practice contrasting scenarios: scanner failure, false positive alert, CRITICAL vulnerability, unauthenticated scan, and wrong build.
9. Quickly calculate emergency release quality metrics and identify false green reports caused by hiding blockers or altering workflows.

### Core Problem

A failing security gate **does not always mean there is a confirmed vulnerability**. It may mean:

- The tool did not produce sufficient data, so **no conclusion can be reached**.
- The scanner ran properly and found an issue needing review or already confirmed.
- The release artifact is not the same artifact that was scanned.
- An exception expired, has the wrong scope, or lacks approval.
- CI configured the policy incorrectly or it was changed outside process.

Conversely, **urgency does not make a risk disappear**. One must choose the option that restores service with the lowest overall risk, backed by properly authorized decisions and auditable evidence.

## 1. Fictional Profile: Incident Near Release Time

### 1.1. Service and Scope

Consider a fictional enterprise operating **Reports API** in Java/Spring Boot. The application serves reports for multiple tenants. A current production bug causes the reporting endpoint to return 503 for a portion of requests; the engineering team prepared a hotfix to mitigate the errors.

~~~text
Service: reports-api
Current production artifact: sha256:prod-old (source c410)
Emergency candidate artifact: sha256:hotfix-c411 (source c411)
Environment allowed for DAST: staging-test-ring
Illustrative API origin: https://reports.staging.example.test
Incident ticket: INC-2026-117 (fictional)
Release candidate: RC-411
Requesting owner: team-reports
Target: restore API availability without expanding report access permissions
~~~

Addresses under the **example.test** domain are used as documentation examples, not targets that may be arbitrarily scanned. HTTP/ZAP steps in this lesson are performed only on an **owned or authorized test ring**, using synthetic accounts and data.

### 1.2. Policy Before the Incident Occurred

The enterprise defined a **release gate** on main and production environments:

| Condition | Requirement on the Standard Release Path |
|---|---|
| Build/test | Build and unit/integration tests succeed on approved source |
| Semgrep | Scanned exact commit/ruleset, valid report, blockers handled per policy |
| CodeQL | Valid database/analysis, approved query pack, no unresolved blockers |
| ZAP/DAST | Tested exact artifact in staging; required auth and coverage met |
| Findings | Verified HIGH/CRITICAL fixed or handled per policy; non-waivable levels always block |
| Provenance | Promoted artifact matches tested artifact |
| Acceptance | Exceptions have scope, expiry, approver, mitigation, and evidence |
| Release controls | Protected environment, approvals, canary/rollback, and audit |

**This is an illustrative lesson policy**, not the default policy of GitHub Actions, GitLab, CodeQL, Semgrep, or ZAP. Every organization must define its own severity thresholds, exception eligibility, and approval authority.

### 1.3. Incident Timeline

| Timestamp (Fictional) | Event |
|---|---|
| 15:40 | Production 503 errors spike; on-call opens an incident and gathers metrics |
| 15:55 | Developer finds a timeout configuration bug and creates hotfix c411 |
| 16:05 | Build and unit tests pass; RC-411 is created |
| 16:12 | Semgrep flags a potential missing owner check in an API path |
| 16:16 | CodeQL fails to create its database because the build extraction job fails |
| 16:22 | ZAP returns 0 alerts but fails to log into the private API |
| 16:25 | Quality gate returns **HOLD_EVIDENCE** and **HOLD_SECURITY/NEEDS_REVIEW** |
| 16:30 | Incident commander requests an evaluation of options to reduce downtime |

In reality, timestamps may shift and stakeholders may not all be present at once. This illustrative scenario intentionally includes **multiple independent blocking reasons**: fixing the CodeQL error does not automatically make the Semgrep alert disappear; resolving the Semgrep alert does not prove DAST was authenticated.

### 1.4. Details of the Disputed Findings

~~~text
SAST:
  Semgrep: "review authorization" in ReportController
  CodeQL: ERROR before database analysis

DAST:
  ZAP process: completed, 0 alerts
  GET /api/me for MEMBER_B: 302 -> /login
  Verified private actor-route pairs: 0 / 12

Candidate:
  source SHA c411
  trusted build digest hotfix-c411
  deploy to staging: c411 (not fully verified)

Business pressure:
  API outages continue
  proposed change should only fix timeout/connection pool handling
~~~

Two questions must be answered separately:

1. **Can the outage-mitigating fix be released safely?**
2. **Is the current level of security assurance sufficient for that decision?**

The answer may be "not sufficient yet, but an approved containment/emergency option exists"—not automatically "bypass the gate and deploy all changes."

## 2. Correctly Classifying Why the Gate Failed

### 2.1. Four Decision Outcome Groups

| Group | Meaning | Example | First Response Direction |
|---|---|---|---|
| **HOLD_EVIDENCE** | No valid/sufficient scan evidence | CodeQL extraction fail; ZAP auth 0/12 | Fix scan conditions, rerun, or evaluate a grounded alternative path |
| **HOLD_SECURITY** | Risk exceeds policy or lacks risk review decision | Confirmed HIGH/CRITICAL BOLA; expired exception | Fix, isolate, or handle under authorized risk policy |
| **HOLD_PROVENANCE** | Cannot prove the promoted build was tested | SAST c411, ZAP c409 | Align SHA/digest and re-verify |
| **HOLD_CONTROL** | Invalid CI/enforcement/approval | Gate in HOLD but job exits 0; unauthorized approver | Restore protected controls and audit |

These labels are an **illustrative decision model**. One gate may carry multiple reason codes simultaneously; **do not pick the easiest reason to fix and ignore the rest**.

### 2.2. Distinguishing Three Events Often Mislabeled as "Fail"

**Scanner infrastructure failure:** CodeQL failed to create a database, producing no new SARIF. Do not conclude "CodeQL found 0 vulnerabilities"; treat this as **no analysis data**.

**Coverage/precondition failure:** ZAP could not access the private API. Even with a 0-alert report, one cannot confirm owner authorization or headers on private endpoints.

**Genuine finding or candidate:** Semgrep flags a missing guard site. This may be a false positive, an intentional config, or a real bug. **Triage with the code path and policy** before calling it confirmed, though an unresolved high-severity finding may still hold the gate as HOLD_REVIEW per policy.

### 2.3. Initial Decision Tree

~~~mermaid
flowchart TD
    A[Emergency release requested] --> B{Verified incident/emergency change?}
    B -->|No| C[Follow standard release path]
    B -->|Yes| D[Freeze candidate SHA and scope]
    D --> E{Gate inputs complete and matching artifact?}
    E -->|No| F[HOLD_EVIDENCE/PROVENANCE]
    E -->|Yes| G{Findings exceed policy?}
    G -->|No| H[Standard release with monitoring]
    G -->|Yes or untriaged| I[HOLD_SECURITY/REVIEW]
    F --> J[Fix scanner, targeted safe verification, alternatives]
    I --> J
    J --> K{Safer recovery option available?}
    K -->|Yes| L[Revert/flag/rollback/minimal hotfix]
    K -->|No| M[Authorized emergency risk decision]
    L --> N[Run required applicable checks]
    M --> N
    N --> O{Policy controls and approvals met?}
    O -->|No| P[Do not promote; containment/escalation]
    O -->|Yes| Q[Controlled canary + monitoring + follow-up]
~~~

When policy forbids release for a certain risk class, **the emergency path cannot unilaterally override that ban**. Remaining options are containment, scope reduction, an alternate fix, or a formal policy-change decision at the authorized level—not editing the gate file to make it green.

## 3. Verifying an Emergency Request: Pressure Does Not Grant Inspection Immunity

### 3.1. What Information Does an Emergency Incident Require?

Before considering any change to the release process, the coordinator must have:

- **Verified incident:** symptoms, user impact, error rate, start time, blast radius.
- **Priority level:** based on incident policy, not because "marketing deadline is near."
- **Recovery objective:** service-level objective, whether recovery is possible via config/feature flag or requires binary deployment.
- **Risk of inaction:** downtime and business/technical impact if the patch is delayed.
- **Risk of action:** changes to security controls, exposure, data, tenant boundaries, deployment blast radius.
- **Alternatives:** rollback, isolation, rate limiting, traffic shifting, reconfiguration, partial fixes.
- **Unknowns:** scanner failures, DAST blocked sessions, incomplete authorization tests.
- **Decision authority:** incident commander, release owner, security/risk approver, service owner.

If the incident can be resolved via a **controlled feature flag** or an already evaluated safe rollback, there is no reason to invent justification to ship an under-tested candidate.

### 3.2. Separating a Minimal Hotfix From a Bundled Multi-Feature Release

Suppose branch c411 contains:

~~~text
Commit c411a: fix report service timeout
Commit c411b: add exportAll field to API
Commit c411c: modify authorization logic
Commit c411d: upgrade unrelated dependencies
~~~

Such an "emergency release c411" **has a broader scope than the incident**. Before taking the emergency path, isolate the timeout fix commit—cherry-pick or build a **minimal hotfix branch** from the known production version—then run the applicable checks for the new artifact.

Critically, **the exact new artifact must be checked**. Cherry-picking creates a different SHA/digest, so SAST/DAST reports from c411 must not be reused if the code/build path is not equivalent and lacks policy-accepted evidence.

### 3.3. When Is It Called an Emergency?

An illustrative table:

| Situation | Might Require Emergency Change? | Reason |
|---|---|---|
| Widespread production 503 impacting core business | Possibly | Real incident with concrete recovery goal |
| Active exploitation of a critical vulnerability | Possibly | Urgent containment/fix needed with security coordination |
| Scheduled sprint release approaching deadline | Usually no | Schedule pressure is not an incident |
| Customer demo this afternoon, want to turn off scanner to make it | Usually no | Does not alter risk acceptance authority |
| A CodeQL job is 15 minutes slow, safe rollback exists | Uncertain | Prefer fixing workflow, retrying, or running previous build |
| Expiring certificate causing service outage | Possibly | Verify impact and lowest-risk change method |

These are training examples and do not dictate incident severity for any enterprise. Only authorized personnel under process may declare emergency status.

### 3.4. Two Opposite Mistakes

**Mistake A: "Even if production is down, if the gate is red we must do nothing."** Operationally incorrect: there are many actions besides shipping the candidate, such as traffic shifting, disabling a feature, an evaluated rollback, load shedding, or config fixes. An emergency process can be pre-designed and pre-approved.

**Mistake B: "In a P1 incident, anyone can skip the gate."** Also incorrect: an emergency does not grant blanket authority to accept all risks, especially violations of data isolation or authorization changes.

**Professional choice:** reduce overall risk, preserve evidence, limit change scope, and require the proper decision-makers.

## 4. Short-Time Triage Without Trading Away Evidence

### 4.1. Initial Phase: Assemble the Right People and Freeze State

When a gate fails, the incident commander should not ask developers to directly edit the policy. Instead:

1. **Record the incident/change ID**, impact level, application, and environment.
2. **Freeze source SHA, artifact digest, ruleset, scanner versions, and policy revision** of the candidate under review.
3. Assign three parallel analysis tracks: **application/hotfix**, **SAST findings/scan-health**, **DAST auth/coverage**.
4. Set stop criteria, rollback criteria, and privilege boundaries in the test ring before rerunning scanners.
5. Gather input from security and service owner on **necessity, risk level, and safer alternatives**.
6. Do not alter approvals, exceptions, or scan timestamps to make results look better.

### 4.2. Evidence Matrix at 16:30

| Item | Current Data | Valid Conclusion | Unknown |
|---|---|---|---|
| Production impact | 503 spike since 15:40 | Incident needs investigation/recovery | Did the hotfix eliminate the true root cause? |
| Candidate | Source c411, digest hotfix-c411 | Identified artifact exists | Compatible with staging/prod config? |
| Unit tests | PASS | Unit assertions ran | Sufficient regression/security tests? |
| Semgrep | One owner-guard alert | Suspicion needing review | True positive? part of hotfix diff? |
| CodeQL | Database build ERROR | **No valid CodeQL results** | Risks CodeQL might have caught? |
| ZAP | 0 alerts, 0/12 private coverage | **Private API not yet tested** | Authz/runtime vulnerabilities present? |
| Risk acceptance | No valid approval for candidate | Cannot assume an exception exists | Is the case eligible? |
| Release gate | HOLD | Insufficient basis for standard promotion | Can an approved emergency path be used? |

**An accurate summary sentence:** "A production incident is confirmed; the hotfix candidate requires further evaluation. One SAST alert is untriaged, CodeQL did not complete, and DAST has not tested the private API. There is no evidence allowing c411 to be declared passing the security gate."

### 4.3. Ask the Right Questions Before Touching the Pipeline

**Engineering:** Does the hotfix diff only fix the timeout, or does it touch authentication/authorization, deserialization, SQL, files, or secrets? Can the feature be reverted or restricted?

**Security:** Which code path does the Semgrep alert involve? Confirmed, false positive, or inconclusive? Is urgent code review plus permission testing needed?

**Platform:** Did CodeQL fail due to runner, JDK, dependencies, path extraction, or query suite? Is there a valid cached/existing database for the exact SHA to rerun? Can a new report be generated per policy without altering source?

**Test/DAST:** Did ZAP fail login flow, expire session, redirect to an out-of-scope IdP, lack fixtures, or hit the wrong deployment? Need to check GET /api/me, positive control A GET RPT-A, and negative control B GET RPT-A on exact c411.

**Incident commander:** What is the real impact of delaying for one verification step? Is there an option to reduce 503s without a new binary?

### 4.4. Avoid "Fixes" That Erase Evidence

The following actions are not valid triage:

- Removing the CodeQL job from required checks because "there is no time."
- Changing ZAP authenticated coverage to PASS when only login was seen.
- Disabling a Semgrep rule without review and treating the finding as fixed.
- Overwriting the source SHA in a report to match the candidate SHA.
- Adding a wildcard ignore for all HIGH/CRITICAL issues in the repo.
- Creating an exception with no expiry or self-signing approval in place of the risk owner.
- Using an admin account for DAST so every request returns 200 and calling it full authorization coverage.

If an emergency workflow must be used, evidence gaps must **appear in the risk decision record**, not vanish from history.

## 5. SAST Verification Workflow Under Time Constraints

### 5.1. Semgrep Finding: Determine the Code Path and Relevance

Suppose Semgrep points to a controller:

~~~java
// Suspicious example: takes ID from request and queries repository.
@GetMapping("/api/reports/{id}")
public ReportDto get(@PathVariable String id) {
    Report report = repository.findById(id)
        .orElseThrow(NotFoundException::new);
    return mapper.toDto(report);
}
~~~

This is an **incomplete snippet**: the application might enforce permissions in an interceptor, method security, or repository filter; or it might completely lack an owner/tenant guard. **Do not conclude BOLA from this snippet alone.** Reviewers must determine:

- Where does the principal come from, and is it verified?
- What is the object/tenant ownership and sharing policy?
- Is there a guard before data access/response, or logic in the service/database?
- Which filter chain covers the endpoint, and is it default-deny?
- Did the c411 hotfix configuration touch this path, or is it inherited from c410?
- What do integration tests with matching user/fixture/build show?

### 5.2. Recognizing Three Triage Outcomes

| Triage | Typical Evidence | Required Action |
|---|---|---|
| **FALSE_POSITIVE** | Guard genuinely applies across all paths; review + tests on exact build | May resolve alert per policy, record reviewer/evidence |
| **CONFIRMED** | Another actor can read an unauthorized object in valid fixtures | Block/fix/isolate per severity and risk policy |
| **INCONCLUSIVE/NEEDS_REVIEW** | Insufficient code context/DAST auth/fixtures | Do not convert to false positive; keep HOLD_REVIEW per policy |

If an alert appears in c411 but not in c410, compare **rule profile, source scope, scanner version, and code diff** before calling it a "new vulnerability." The same code path may have been flagged by a newer rule. Even so, an unresolved pre-existing issue still matters for production.

### 5.3. CodeQL Did Not Complete: Fix Scan Health, Do Not Call It 0 Findings

A pipeline example:

~~~text
CODEQL_DB_CREATE=FAILED
CODEQL_ANALYZE=NOT_RUN
SARIF_ARTIFACT=NONE
EXIT_STATUS=NONZERO
REQUIRED_CHECK=HOLD_EVIDENCE
~~~

Remediation plan:

1. Inspect the **exact command and runner errors**, verifying JDK/build tool.
2. Verify SHA/source checkout and target language scope.
3. If a valid database exists for the **exact same artifact**, use it per reproducibility policy; do not reuse a c409 report for c411.
4. Rerun extraction/analysis with the approved query suite; store exit code, logs, SARIF, and metadata.
5. If it cannot run, record **CODEQL_UNAVAILABLE** in the emergency decision record. Manual review/targeted SAST can reduce risk, but **must not be labeled equivalent to full CodeQL** when coverage differs.

### 5.4. Limited Alternative Verification Options

When CodeQL remains unavailable, you can:

- Review **changed files and direct callers/callees**, especially auth, serialization, file, SQL, and secrets.
- Run the approved Semgrep ruleset on **exact c411**, verifying all expected/inspected sources.
- Run unit/integration security regression tests with explicit assertions.
- Inspect dependency deltas and secrets exposure if the commit touches them.
- Read the latest SAST results of c410 **to understand the baseline**, not as proof that c411 was scanned.

All of these are **compensating evidence**, not automatic permission to drop a required scan. Whether they are sufficient is a decision for the **policy owner** on a valid emergency path, explicitly documenting what remains unverified.

## 6. DAST Verification When OWASP ZAP Fails to Authenticate

### 6.1. Why Are 0 Alerts Not Enough?

ZAP can finish a baseline/passive scan while **never reaching the endpoints that need verification**. In case c411:

~~~http
GET /api/me HTTP/1.1
Host: reports.staging.example.test
Cookie: sid=<REDACTED_TEST_SESSION>
Accept: application/json
~~~

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

This signals **failed authentication** for a private API, not evidence that the app is secure. If subsequent requests only see the login page, "0 alerts" merely describes what the scanner observed within that narrow surface.

### 6.2. Preflight Required Before Counting DAST Coverage

Suppose the test ring has three synthetic users:

~~~text
MEMBER_A — tenant T1, owns RPT-A
MEMBER_B — tenant T1, owns RPT-B
MEMBER_C — tenant T2, owns RPT-C
~~~

Verify in order:

| Step | Identity | Operation | Expectation |
|---|---|---|---|
| 1 | A | GET /api/me | Principal A, tenant T1 |
| 2 | A | GET /api/reports/RPT-A | 200 JSON, owner A |
| 3 | B | GET /api/me | Principal B, tenant T1 |
| 4 | B | GET /api/reports/RPT-B | 200 JSON, owner B |
| 5 | B | GET /api/reports/RPT-A | Does not disclose A's data |
| 6 | C | GET /api/me | Principal C, tenant T2 |
| 7 | C | GET /api/reports/RPT-A | Does not disclose T1 data |

If B GET RPT-A returns 401 because B was logged out, **do not count it as a negative authorization PASS**. If 403 comes from a WAF or CSRF check at a gateway in front of the service, confirm the business guard with another valid test. **A 200 HTML login shell also does not prove the API ran.**

### 6.3. Causes of Blocked DAST and Proper Adjustments

| Symptom | Likely Cause | Non-Destructive Investigation |
|---|---|---|
| GET /api/me → 302 login | Session cookie not sent or expired | Check ZAP Context, auth helper, cookie scope, session verification |
| 200 HTML on /api/reports | Redirect followed or SPA fallback | Check final URL, Content-Type, response schema |
| Continuous 401s in long scan | Token expiry/refresh not running | Configure test user reauth, verify after each batch |
| 403 before reaching service | CSRF/WAF/gateway | Identify error layer, valid request format, and allowed methods |
| 404 on RPT-A | Missing fixture or stale staging | Verify fixture and deployed SHA |
| No JSON requests seen | Browser crawler only sees SPA shell | Guided browser/API test harness via ZAP proxy |
| Rising 429/503s | Scanner sending too fast or target overloaded | Stop per budget, throttle after approval |
| Requests to external IdP | Out-of-scope redirect | Stop, adjust allowlist; never scan the IdP |

An **active scan** is not a cure for missing authentication or fixtures. Enabling active payloads on shared staging can worsen incident impact, corrupt data, or induce new false negatives.

### 6.4. High-Value Checks in a Hot Situation

When time is tight, prioritize decisive assertions for **changed code areas and stated risks**:

1. Exact artifact c411 is running on the test ring.
2. Actors are verified via positive controls.
3. RPT-A/RPT-B have accurate owner/tenant fixtures.
4. If Semgrep suspects an owner guard, run B→A and C→A **confirming no data disclosure**.
5. Tested endpoint set matches the required subset approved by the risk reviewer.
6. ZAP/passive findings are saved along with **achieved coverage and unachieved coverage**.

Such targeted verification **can provide crucial evidence**. Still, it does not automatically replace all required DAST checks; when standard coverage is unmet, missing portions must be recorded in the emergency decision with an owner and remediation deadline.

### 6.5. DAST Safety During an Active Production Incident

Do not point the scanner at production merely because production has 503s and richer routes/data. An impaired environment is vulnerable to extra traffic. Prioritize:

- Isolated test ring, synthetic data, and least privilege.
- Source reading + integration tests when DAST cannot run safely.
- Traffic budgets and stop conditions approved by the service owner.
- Never use mutation/export/email requests to prove route accessibility on shared staging.
- If production checks are needed, perform only **health/telemetry or extremely limited checks** approved as normal operations—never arbitrary active scans.

## 7. Comparing Alternatives Before Proposing to Bypass the Standard Release Path

### 7.1. Selection Principle

The goal is not "deploy at any cost," but **to minimize total damage and exposure within acceptable risk limits**. When evaluating options, weigh together:

- Incident impact if **nothing changes**.
- Security and regression risk when **deploying the candidate**.
- Change surface area and number of affected components/tenants.
- Ability to **cleanly reverse** and rollback reliability.
- Level of evidence obtainable under current conditions.
- Duration and authority for a risk acceptance decision if needed.

### 7.2. Options Table

| Option | When Appropriate | What Must Be Verified | Weaknesses |
|---|---|---|---|
| **Hold current build and shed load** | Incident reducible via traffic shaping/config | SLO/error rates, no privilege expansion | May not resolve root cause |
| **Feature flag off broken feature** | Flag exists, tested, low side effects | Target flags, tenant scope, monitoring | May degrade functionality |
| **Controlled rollback** | Prior version safer and data/schema compatible | Migrations, authz posture, data integrity | Rollback can reintroduce old vulnerabilities |
| **Minimal hotfix from production** | Only one code/config path needs fixing | Small diff, regression tests, artifact SHA | Still needs security evidence for new artifact |
| **Fix blocker before deploy** | Finding directly relevant or severe risk | Verified positive/negative controls | May extend incident duration |
| **Isolate route/tenant/feature** | Can reduce exposure without full deploy | Proxy/router/feature policy and testing | Mitigation may not cover all paths |
| **Approved emergency change** | Verified incident, lower-risk options insufficient | Policy eligibility, bounded approval, monitor/rollback | Carries residual risk and testing debt |
| **Halt release, redirect incident response** | Risk non-waivable or lacks minimum controls | Escalation/containment | Downtime increases |

There is no rigid order for every incident, but **favoring options with smaller change and higher verifiability** generally reduces blast radius.

### 7.3. Example Instead of Shipping Full c411

Suppose investigation shows 503s stem from a timeout setting changed in the prior release. If configuration can be restored through a controlled operational path without changing the binary, the team can:

1. Confirm **before/after config values** and the timestamp where errors started.
2. Test in an equivalent environment, checking timeouts/connection usage.
3. Obtain incident/release owner approval for the small change.
4. Roll out incrementally and monitor 5xx/latency/errors.
5. Keep c411 in HOLD for security triage instead of pushing it as a production hotfix.

This is a **fictional option** and does not guarantee safety for every config type. Runtime changes still require change control and a rollback plan.

### 7.4. Example of Isolating a Route With BOLA

If review confirms BOLA on the report detail endpoint while a hotfix must deploy a timeout fix for a different worker:

- Consider **splitting the release** so new authorization changes are not bundled into the hotfix.
- If the detail route is at risk, **temporarily disable or restrict access** via a verified control rather than deploying an insecure endpoint.
- Avoid a blunt WAF rule that blocks all private APIs or **mistaking a WAF 403 response for a fixed owner guard**.
- Verify **all equivalent access paths** (API, batch, alternate route, service-to-service) in scope; otherwise mitigation can be bypassed elsewhere.

A good compensating control must have **owner, configuration, testing, monitoring, expiry, and revocation conditions**. Writing "WAF enabled" alone is insufficient.

### 7.5. Rollback Is Not Safe by Default

When c410 has 503 errors or contains a vulnerability fixed in c411, rolling back may:

- Reopen an old vulnerability.
- Hit incompatible schema migrations.
- Cause data loss or inconsistent transaction state.
- Concentrate traffic onto a weakened tier.

Therefore, rollback also requires **assessing changes, data, and security posture**, not treating it as an automatic escape hatch from security questions.

## 8. Emergency Release / Break-Glass Is Not Turning Off the Gate

### 8.1. Two Things to Distinguish

**Emergency change path** is the operational workflow for urgent changes: authorized roles, scope, minimum checks, approvals, deployment, and post-release review.

**Security exception/risk acceptance** is the decision to accept a **specific risk** within a defined scope and timeframe. An emergency change may require multiple risk decisions, yet **being allowed to open the emergency path does not automatically imply all security exceptions are approved**.

For instance, an incident commander can confirm a P1 incident, yet **cannot self-approve a CRITICAL exception** if policy requires an independent security executive. Authorities must stay separate.

### 8.2. Minimum Requirements for a Valid Emergency Path

A pre-designed emergency release path should include:

1. **Valid incident ID**, impact, and reason the standard path cannot be used.
2. **Immutable release candidate** bound to source SHA/digest and change list.
3. **Evidence of completed and missing checks**, without faking PASS.
4. **Risk review** of each finding/scan gap with corresponding owner and severity.
5. **Non-waivable conditions** per policy (e.g., extreme-severity defect classes).
6. **Independent approvals** by authorized parties, with two-person control where required.
7. **Bounded scope**: exact environment, component/route/tenant/traffic share, and expiration.
8. **Verified compensating controls**, telemetry/canary/kill switch/rollback where feasible.
9. **Deadline to pay down security debt**, rerun full scans post-incident, and postmortem report.
10. **Immutable audit trail**: who decided, when, why, and which artifact was deployed.

If a non-waivable policy condition fails, the result is **no promotion via that emergency path**. Never set an indefinite expiration just because an incident is hard to resolve.

### 8.3. Approvals Must Verify Both Person and Context

In a lab setting, consider this matrix:

| Role | Reasonable Authority | Must Not Do Unilaterally |
|---|---|---|
| **Incident commander** | Confirm incident priority, coordinate options and decision meeting | Self-sign all security acceptances |
| **Engineering lead/service owner** | Verify diff, tests, service impact, rollback | Alter scanner results to pass the gate |
| **Security reviewer** | Triage findings, evaluate compensating evidence | Declare an untested issue fixed |
| **Authorized risk approver** | Accept risk within delegated policy bounds | Accept policy-prohibited risk classes |
| **SRE/release owner** | Execute controlled promotion, canary, monitoring, rollback | Deploy an artifact different from the approved one |
| **Audit/change manager** | Preserve events, decisions, review schedules, follow-ups | Erase prior HOLD events to report green |

This is an **illustrative RACI** and does not assume every organization has these exact six titles. In smaller teams, one person may wear multiple hats, yet **policy-defined separation of duties must be maintained**.

### 8.4. Controlled Approval Workflow

~~~mermaid
flowchart TD
    A[Incident confirmed] --> B[Freeze release candidate and test evidence]
    B --> C{Lower-risk recovery option available?}
    C -->|Yes| D[Use contained/standard recovery]
    C -->|No| E[Document residual risks and unverified checks]
    E --> F{Eligible under emergency policy?}
    F -->|No| G[Keep standard gate HOLD; contain and escalate]
    F -->|Yes| H[Independent authorized risk + release reviews]
    H --> I{Required approvals complete?}
    I -->|No| G
    I -->|Yes| J[Time-limited emergency authorization]
    J --> K[Trusted controller verifies artifact, scope, conditions]
    K --> L{All non-waivable controls satisfied?}
    L -->|No| G
    L -->|Yes| M[Canary / staged rollout]
    M --> N[Monitor health and security guardrails]
    N --> O{Stop or rollback condition met?}
    O -->|Yes| P[Contain/revert and incident escalation]
    O -->|No| Q[Finish authorized rollout]
    P --> R[Full scans, fix gaps, retrospective]
    Q --> R
~~~

**Do not overwrite a prior HOLD value to PASS.** Records should distinguish: **standard security gate = HOLD**, **emergency authorization = APPROVED/REJECTED**, **final promotion = CONDITIONAL_RELEASE or DENIED**. This lets auditors see clearly which risks were temporarily accepted and which checks remain owed.

### 8.5. An Auditable Decision Record

~~~yaml
# Fictional decision record; not scanner/native CI config YAML.
decision_id: "EMG-2026-117-01"
incident_id: "INC-2026-117"
candidate:
  repository: reports-api
  source_sha: "c411"
  artifact_digest: "sha256:hotfix-c411"
  target_environment: "production"
requested_change:
  purpose: "Mitigate 503 caused by timeout"
  allowed_components: ["reports-timeout-handling"]
standard_gate:
  result: "HOLD"
  reasons:
    - "CODEQL_ANALYSIS_INCOMPLETE"
    - "ZAP_AUTHENTICATED_COVERAGE_0_OF_12"
    - "SEMGREP_AUTHORIZATION_FINDING_NEEDS_REVIEW"
residual_risk:
  status: "PENDING_RISK_REVIEW"
  affected_routes: ["/api/reports/{id}"]
  mitigation: "REQUIRES_VALIDATION"
authorization:
  incident_confirmed_by: "INCIDENT_COMMANDER_ROLE"
  risk_approved_by: null
  release_approved_by: null
  expires_at: "2026-12-08T23:59:59+07:00"
deployment:
  allowed: false
  rollout: "canary"
  rollback_plan_ref: "restricted-plan/INC-2026-117"
follow_up:
  owner: "team-reports"
  rerun_full_sast_dast_required: true
  due_at: "2026-12-09T12:00:00+07:00"
~~~

With **PENDING** fields, null approvers, and `allowed=false`, the decision is **not permitted to release**. This illustrates a **record needing completion**, not an approved document. One cannot simply flip `allowed` to `true` in a developer-owned file; a trusted system must verify approvals/conditions from a protected source.

### 8.6. Narrower Scope Is Easier to Defend

A well-formed emergency authorization explicitly defines:

~~~text
Specific candidate SHA and immutable digest
Production region/cluster or canary cohort approved
Approved set of changed components
Known findings, scan gaps and their risk levels
Maximum traffic share during first rollout
Monitoring owners and stop thresholds
Short expiry/review time
Post-release full verification deadline
Explicit prohibition on broader reuse
~~~

Do not grant an "emergency exception" for the entire repository, every branch, every scanner, and every release. When the candidate changes from c411 to c412, **scope and evidence must be re-evaluated**; c411 approval does not carry over to c412.

### 8.7. Emergency Approval Differs From Permanently Altering Branch Protection

A proper execution path can use:

- **Protected environment** with delegated emergency reviewers and auditing.
- **Separate emergency-release workflow** running from trusted code/runners, never executing policy supplied by an untrusted PR.
- **Release attestation** containing decision ID, exact SHA/digest, approvers, expiry, scope, and test debt.
- **Release controller** allowing promotion under an approved conditional state while preserving the standard check as HOLD in history.
- **Automatic expiry and revocation** of emergency privileges after the event.

Do not disable default branch protection or force-push directly to "go faster," as this weakens all future controls. The emergency process should be **designed and tested before an incident happens**, not hacked together as a scanner-skipping script mid-outage.

### 8.8. Red Flags That Must Reject an Emergency Request

Certain signals are incompatible with responsible risk acceptance:

- No real incident or evidence of impact requiring recovery.
- Candidate lacks a fixed SHA/digest or contains unrelated unreviewed changes.
- System owner and authorized approvers cannot be identified.
- Vulnerability class is **designated non-waivable by policy**.
- No feasible way to bound blast radius, monitor, or canary/roll back that type of change.
- Compensating control is purely hypothetical and untested.
- Post-release follow-up plan has no owner or deadline.
- The emergency path allows a PR submitter to bypass all required checks at will.

In such cases, continue containment, escalate, and find another approach instead of redefining "PASS."

## 9. Modeling Decision Conditions in CI/CD

### 9.1. Three-Part Decoupled Decision Structure

A crisis-capable release system should separate:

~~~text
STANDARD_GATE:
  PASS | HOLD_EVIDENCE | HOLD_SECURITY | HOLD_PROVENANCE | HOLD_CONTROL

EMERGENCY_AUTHORIZATION:
  NOT_REQUESTED | PENDING | REJECTED | APPROVED_BOUNDED | REVOKED

RELEASE_CONTROLLER:
  DENIED | STANDARD_RELEASE | EMERGENCY_CONDITIONAL_RELEASE
~~~

When `standard_gate` is HOLD and `emergency` approval is still PENDING, the release outcome is **DENIED**. Only when emergency policy genuinely permits it, valid approvals exist, and **non-waivable controls** pass does the controller emit **EMERGENCY_CONDITIONAL_RELEASE**. Never force the system to report `STANDARD_GATE=PASS`.

### 9.2. Evaluator Input — Abbreviated Example

~~~json
{
  "incident": {
    "id": "INC-2026-117",
    "severity": "SEV1",
    "confirmed": true
  },
  "candidate": {
    "source_sha": "c411",
    "artifact_digest": "sha256:hotfix-c411",
    "target_environment": "production"
  },
  "standard_gate": {
    "decision": "HOLD",
    "scan_gaps": [
      "CODEQL_ANALYSIS_INCOMPLETE",
      "ZAP_AUTHENTICATED_COVERAGE_0_OF_12"
    ],
    "security_review": "NEEDS_REVIEW"
  },
  "emergency": {
    "requested": true,
    "policy_eligible": false,
    "authorized_risk_decision": false,
    "authorized_release_decision": false,
    "expiry": "2026-12-08T23:59:59+07:00"
  },
  "release_controller": {
    "candidate_digest_verified": true,
    "mitigations_verified": false,
    "monitoring_and_rollback_ready": false
  }
}
~~~

**Expected:** DENIED. This is fictional exercise data, **not a native schema** of Semgrep, CodeQL, ZAP, or any CI provider. In practice, approval flags must come from a **trusted source**, never edited in JSON by a PR submitter.

### 9.3. Fail-Closed Pseudocode

~~~python
# Educational pseudocode, NOT a production gate.
def decide_release(event, trusted_policy):
    if not trusted_policy.validate_schema_and_provenance(event):
        return "DENIED", "INVALID_EVIDENCE"

    if not trusted_policy.immutable_artifact_matches(event):
        return "DENIED", "ARTIFACT_MISMATCH"

    if trusted_policy.has_non_waivable_violation(event):
        return "DENIED", "NON_WAIVABLE_SECURITY_BLOCKER"

    if event.standard_gate == "PASS":
        if trusted_policy.normal_release_controls_ready(event):
            return "STANDARD_RELEASE", "ALL_REQUIRED_CHECKS_PASS"
        return "DENIED", "RELEASE_CONTROLS_MISSING"

    if not trusted_policy.valid_confirmed_emergency(event):
        return "DENIED", "NO_VALID_EMERGENCY"

    if not trusted_policy.independent_approvals_valid(event):
        return "DENIED", "MISSING_OR_EXPIRED_APPROVALS"

    if not trusted_policy.all_relevant_gaps_reviewed(event):
        return "DENIED", "UNREVIEWED_SCAN_GAP_OR_FINDING"

    if not trusted_policy.mitigations_and_rollout_ready(event):
        return "DENIED", "SAFETY_CONTROLS_NOT_READY"

    return "EMERGENCY_CONDITIONAL_RELEASE", "AUDITED_BOUNDED_EXCEPTION"
~~~

The example above is **not a standalone runnable script**: `trusted_policy` methods are intentionally interfaces for teams to implement using a policy engine and verified data sources. It illustrates **evaluation order**, not a shortcut to bypass checks.

### 9.4. A Conceptual CI Workflow for Discussion

~~~yaml
# CONCEPTUAL JOB MAP, DO NOT COPY AS NATIVE CI YAML.
workflow: emergency-reports-release
trusted_source: protected_release_ref
jobs:
  - id: build_and_provenance
    emits: [source_sha, immutable_digest, build_tests]

  - id: static_security_checks
    needs: [build_and_provenance]
    runs: [semgrep, codeql]
    emits: [tool_health, canonical_findings]

  - id: staging_deploy
    needs: [build_and_provenance]
    target: authorized_test_ring

  - id: safe_dast_verification
    needs: [staging_deploy]
    runs: [zap_passive, api_authz_assertions]
    emits: [auth_health, actor_route_coverage, alerts]

  - id: standard_gate
    needs: [static_security_checks, safe_dast_verification]
    emits: [standard_decision, reasons]

  - id: authorized_emergency_review
    needs: [standard_gate]
    access: protected_approvers
    emits: [risk_decision, release_decision, expiry]

  - id: immutable_release_controller
    needs: [authorized_emergency_review]
    requires: [artifact_match, policy_eligibility, mitigations, rollout_plan]
    emits: [DENIED_or_CONDITIONAL_RELEASE]

  - id: canary_monitor
    needs: [immutable_release_controller]
    requires: [approved_deployment_only]

  - id: follow_up_and_cleanup
    runs_even_when_failed: true
    emits: [test_cleanup, evidence, post_release_tasks]
~~~

In a real system, ensure **a failed `standard_gate` is not skipped by the workflow dependency engine in a way that prevents `emergency_review` from running safely**. A trusted controller can consume the HOLD result via a **result artifact** with accurate job status and explicit conditions, while still enforcing DENIED whenever approvals are missing. Specific configuration depends on the CI provider and must undergo security review.

### 9.5. Preserving Trusted Sources and Detailed Outcomes

Minimum record per release attempt:

~~~text
incident_id
source_sha / build_digest / target_environment
tool_versions / rule_profiles / scan_status
CodeQL extraction outcome
ZAP auth health and route/actor coverage
canonical findings and triage states
waivable vs non-waivable policy decisions
authorized risk/release approvers and expiry
rollout/rollback plan and monitoring ownership
final release-controller decision
post-release verification and deadline
~~~

Report consumers need to see **what evidence exists, what is missing, and under which rules the decision was permitted**. A log saying "force deploy by admin" does not prove risk acceptance or decision scope.

## 10. Decision Progression: Three Possible Branches for the Same Incident

### 10.1. Branch A — Fast Scanner Recovery, Release via Standard Path

Suppose at 16:40, the platform team fixes CodeQL's JDK/build extraction and the test team fixes the ZAP auth helper. Everything runs on **exact artifact c411**:

~~~text
Semgrep:
  complete, correct sources, one candidate -> reviewed
CodeQL:
  database/extraction COMPLETE, analysis COMPLETE
  query suite/version correct
ZAP:
  authenticated principal A/B/C verified
  12/12 required actor-route pairs verified
  no blocking finding after triage
Provenance:
  scanned source c411 == staged source c411
~~~

If the Semgrep candidate is marked **false positive with evidence** or fixed, no other blockers exist, and the standard gate passes, the team can release via the **standard path**, even in an urgent incident. **Never use the emergency path when the standard path already has sufficient evidence.**

Key evaluation point: **fixing the scanner is not fixing a vulnerability**. Only when findings are triaged and required tests pass does the gate have a basis to PASS.

### 10.2. Branch B — Minimal Change, Approved Conditional Release

Suppose CodeQL still fails due to runner issues and the generic ZAP workflow still cannot log in, while the 503 incident continues causing major impact. The team:

1. Splits the timeout fix into **c411-hotfix-min**, dropping unrelated export/authorization commits.
2. Verifies the source diff: does not modify auth, tenancy, controller routing, crypto, secret handling, or DB schema.
3. Runs **full Semgrep with the approved ruleset** on exact c411-hotfix-min; triages the owner-guard alert via source review, finds **the service guard is enforced**, and verifies independent positive/negative tests pass on the exact artifact. Marks the finding **FALSE_POSITIVE** only if evidence is sufficient; otherwise it stays NEEDS_REVIEW.
4. Sets up the test ring with A/B/C fixtures, runs an **approved API authorization harness** to verify a critical subset of actor–route pairs; collects ZAP passive traffic if possible, yet reports **generic authenticated ZAP scan failed**, never flipping it to PASS.
5. Confirms **residual risk is a test-evidence gap**, with no confirmed non-waivable blocker detected.
6. Assesses that rollback/feature flag cannot restore 503s quickly enough, and confirms practical monitoring and canary readiness.
7. Risk approver and release owner under a **pre-approved emergency policy** review the evidence and set expiration, scope, traffic limits, and remaining test-debt items.
8. Trusted release controller grants **conditional release** only for the approved digest with mandatory guardrails.

This branch is **valid only if organizational policy permits accepting risk from missing checks in an emergency**, and all non-waivable conditions are satisfied. Some organizations prohibit skipping CodeQL/DAST in production even during incidents; in that case, Branch B must be **DENIED**.

### 10.3. Branch C — Real Finding Exceeds Policy, Candidate Cannot Be Released

Suppose testing with a valid MEMBER_B session reveals:

~~~text
GET /api/me under B -> MEMBER_B/T1
GET /api/reports/RPT-B under B -> 200, owner B
GET /api/reports/RPT-A under B -> 200, full private data of A
No valid sharing grant exists
Security triage -> CONFIRMED CRITICAL under policy
~~~

If this class of CRITICAL **is non-waivable**, there is **no valid break-glass path for the candidate carrying that bug**. Options are isolating/disabling the route, fixing authorization, choosing a different patch without the vulnerable path, or reducing impact via config/traffic. Never downgrade it to MEDIUM to "clear the gate."

Even if an executive asks to waive it, only the governance-authorized risk-decision process can review the policy; an engineer must never fabricate approval. Meanwhile, use containment to protect data.

### 10.4. Comparison Table of the Three Branches

| Factor | Branch A: Standard | Branch B: Conditional | Branch C: Deny |
|---|---|---|---|
| CodeQL | Completed | Missing, gap and debt recorded | Insufficient to excuse blocker |
| DAST | Full required coverage met | Targeted tests partially met, gap still disclosed | Evidence of severe authorization breach |
| Finding | Fixed/triaged validly | No confirmed non-waivable blocker; residual uncertainty reviewed | Confirmed non-waivable blocker |
| Authority | Standard release approval | Policy-compliant emergency + risk + release approvals | Candidate blocked from promotion |
| Result | STANDARD_RELEASE | CONDITIONAL_RELEASE if conditions met | DENIED, containment/fix |
| Follow-up | Standard process | Rerun full scans, expiry, early follow-up | Remediate and retest before release |

### 10.5. Illustrative Approved Conditional Outcome

~~~json
{
  "incident_id": "INC-2026-117",
  "candidate_sha": "c411-hotfix-min",
  "candidate_digest": "sha256:hotfix-min-example",
  "standard_gate": "HOLD_EVIDENCE",
  "standard_gate_reasons": [
    "CODEQL_UNAVAILABLE",
    "GENERIC_ZAP_AUTH_FLOW_UNAVAILABLE"
  ],
  "security_review": "NO_CONFIRMED_NON_WAIVABLE_BLOCKER_IN_TESTED_SCOPE",
  "emergency_policy": "APPROVED_ELIGIBLE_CATEGORY",
  "emergency_risk_approval": "TRUSTED_APPROVAL_REF",
  "emergency_release_approval": "TRUSTED_RELEASE_APPROVAL_REF",
  "scope": {
    "environment": "production",
    "region": "canary-region-1",
    "initial_traffic_percent": 5,
    "allowed_component": "reports-timeout-handling"
  },
  "safety_controls": {
    "monitoring_ready": true,
    "rollback_plan_verified": true,
    "targeted_authz_tests_verified": true
  },
  "authorization_expires_at": "2026-12-08T23:59:59+07:00",
  "follow_up_deadline": "2026-12-09T12:00:00+07:00",
  "decision": "EMERGENCY_CONDITIONAL_RELEASE"
}
~~~

This is a **fictional outcome after approvals were verified from a trusted system**, not instructions for faking approval via JSON. Fields like 5%, region, and expiry are example values that must be set by owners based on canary capability and policy. Do not equate **no blockers found in tested scope** with **no blockers exist in untested scope**.

## 11. Controlled Rollout, Observability, and Stop Plan

### 11.1. What Must Be Known Before Promotion

An emergency deployment plan must specify:

- **Exact artifact digest** authorized; do not silently rebuild and reuse an old approval.
- Affected scope: tenant, region, cluster, route, traffic share.
- Health checks: 5xx, p95 latency, pool saturation, DB errors, queue backlog.
- Security checks: authentication error anomalies, authorization denies, audit anomalies, unusual data-access patterns.
- Quantitative stop/rollback conditions **agreed in advance**.
- On-call monitoring owner, communication channel, and authority to execute a stop.
- Rollback safety level regarding data/schema/permissions.
- Plan to narrow or revoke emergency permissions immediately post-rollout.

### 11.2. Canaries Do Not Prove Security

Suppose a canary serves only 5% of traffic:

~~~text
Canary phase:
  source SHA/digest attested
  initial traffic: 5%
  observe: 503 rate, latency, error budget, security telemetry
  require: human acknowledgement / automated stop threshold
  expand only after conditions remain within approved bounds
~~~

**Canaries limit blast radius**, but they do not guarantee catching a BOLA bug if canary traffic never exercises the required permission scenarios. Therefore, deliberate authorization tests must still run in an appropriate test environment, while production monitoring serves for **anomaly detection and protection**.

### 11.3. Example Stop/Rollback Policy

~~~yaml
# ILLUSTRATIVE MONITORING DESCRIPTION, not native config.
deployment:
  digest: "sha256:hotfix-min-example"
  phase: "canary"
  first_traffic_percent: 5
monitors:
  - name: "http_5xx_error_rate"
    evaluation: "compare with pre-release incident baseline"
  - name: "p95_latency"
    evaluation: "compare with approved service threshold"
  - name: "authorization_anomaly"
    evaluation: "review unauthorized data access signals"
  - name: "unexpected_data_mutation"
    evaluation: "zero tolerance according to test plan"
stop_if:
  - "Security isolation regression detected"
  - "Error rate worsens beyond approved threshold"
  - "Unexpected cross-tenant access observed"
  - "Artifact/provenance mismatch detected"
rollback:
  owner: "oncall-release-owner"
  procedure_ref: "restricted-runbook/INC-2026-117"
~~~

Do not invent numeric thresholds without SLOs, traffic characteristics, or owner decisions. **Rollback** must also be checked for compatibility and prior-vulnerability risk; when rollback is unsafe, the plan may rely on disabling a feature, shifting traffic, or other containment.

### 11.4. What Must Be Recorded Immediately After Each Phase

| Checkpoint | Evidence to Store |
|---|---|
| Before rollout | SHA/digest, approved decision, SLO/security baseline |
| At initial canary | Region/traffic %, start time, authorizer |
| During observation | Time windows, 5xx/latency, authz anomalies, incident notes |
| Expand traffic | Met criteria, approver, timestamp, and new scope |
| Stop/revert | Trigger, executor, post-state, data validation |
| Finish rollout | Final digest/coverage, monitoring continuity, test-debt owners |

Completing an emergency deployment does not mean the incident is closed or all security debt has been resolved.

## 12. Follow-Up After an Emergency Release

### 12.1. Time-Bound Post-Release Checklist

If the emergency path was used, create tasks to:

1. **Restore CodeQL** on the exact released artifact; verify database/analysis/query suite.
2. **Fix ZAP authentication/fixtures** and rerun required DAST coverage on the matching build in the test ring.
3. **Triage all open findings**, not only the alert that triggered the initial HOLD.
4. Verify **negative authorization** across relevant actors/tenants.
5. Evaluate mitigations and production anomalies during the conditional release window.
6. Revoke emergency privileges and close/transition exceptional grants with audit trails.
7. Record **remediation deadlines, owners, evidence, and status**, including unmet conditions.
8. Conduct a retrospective to prevent recurring runner/secret/auth flow failures.

If post-release scans discover a real CRITICAL bug, trigger **immediate incident escalation and containment** without waiting for reporting cycles or exception expiry.

### 12.2. Obligation Deadlines and Auditability

A test-debt case:

~~~text
TD-411-CODEQL
  type: required scanner not run successfully
  source: c411-hotfix-min
  owner: platform-security
  due: 2026-12-09 12:00 Asia/Ho_Chi_Minh
  requirement: CodeQL DB + analysis PASS, SARIF and scope verified

TD-411-DAST
  type: incomplete authenticated DAST coverage
  source: c411-hotfix-min
  owner: application-security
  due: 2026-12-09 12:00 Asia/Ho_Chi_Minh
  requirement: required private actor-route matrix verified
~~~

These are **illustrative deadlines**, not default SLAs. If test debt comes due without completion, escalate per policy rather than deleting debt when incident severity drops.

### 12.3. "Fix Merged" Differs From "Fix Verified"

If CodeQL later flags a vulnerability in c411:

~~~text
09:00: Developer merges remediation PR
10:00: Build and static scans PASS on new SHA
11:00: Staging deploy and authz regression PASS
13:00: Production deploy verified on new digest
~~~

Only close the finding at the **exact milestone required by policy** (e.g., verified production deployment), rather than using merge time to flatter SLA metrics. An alert disappearing because a rule was excluded or ZAP lost its session is **not verification**.

### 12.4. Postmortem Focused on Systems, Not Just Individuals

Questions to answer:

- Why did the CodeQL database fail, and could preflight have caught it earlier?
- Why did the ZAP auth helper fail to verify the principal before running the baseline?
- Could the emergency hotfix have been split minimally from the start?
- Which required checks lacked evidence, and who accepted that risk?
- Were any alerts left untriaged before release pressure hit?
- Did the emergency authorization have proper scope/expiry and get revoked afterward?
- Did the gate genuinely enforce, or was there a "HOLD yet exit 0" flaw?
- Which tools/fixtures need optimization to restore standard-path speed?

The focus is **measurable operational change**, not concluding every incident requires more paperwork or skipping scanners for being slow.

## 13. Measuring the Quality of the Emergency Release Process

### 13.1. Measure Outcomes, Do Not Reward Bypassing

A dashboard tracking only "successful emergency releases" encourages teams to use the emergency path instead of the standard path. Monitor **operational reliability, check compliance, and security debt** in parallel:

| Metric | Definition | How to Avoid Misinterpretation |
|---|---|---|
| Emergency requests | Number of requests opened in period | Does not automatically equal releases executed |
| Emergency conditional releases | Artifacts actually promoted via conditional emergency path | Do not include rejected requests |
| Standard gate still HOLD | Number of conditional releases where standard gate failed | Keep intact for audit, do not flip to PASS |
| Evidence gap count | Required checks unable to complete or lacking coverage | Count per check and release, do not mask with exceptions |
| High-impact unresolved risks | Open canonical HIGH/CRITICAL findings post-release | Avoid double-counting Semgrep/CodeQL/ZAP |
| Follow-up on-time rate | Debt items verified closed on time / items due in period | Include open overdue items in denominator |
| Repeated emergency use | Services invoking emergency repeatedly across periods | Investigate slow/broken pipeline causes |
| Emergency control failures | Bad approvals, artifact mismatches, gate bypasses, cleanup fails | Do not treat "deploy succeeded" as safe |
| Post-release rollback rate | Emergency releases rolled back/contained due to new issues | May reflect risk or good monitoring; needs context |
| Time to restore service | Time from incident to SLO recovery | Do not trade off via hidden security violations |

When reporting rates, include **numerator, denominator, cohort, cutoff, timezone, and policy version**. "Zero rollbacks" can be a good sign or a sign of insufficient monitoring; never infer from a single number.

### 13.2. Illustrative Numerical Problem

Suppose in one month there are **10 emergency requests**:

~~~text
Requests opened: 10
Resolved via standard gate after retry/fix: 5
Conditional releases with valid approvals: 3
Denied/contained without release: 2

Follow-up debt items due in reporting month: 6
Verified completed on/before due: 4
Completed late: 1
Still open and overdue: 1
~~~

The rate of **requests leading to a conditional release** is 3/10 = **30%**, yet this is **not "30% safe bypass."** The **on-time follow-up rate by due cohort** is 4/6 ≈ **66.7%**; do not use 4/5 = 80% from closed items only to hide the still-open debt.

The units above—**request**, **release**, and **debt item**—are distinct; do not divide debt items by emergency requests and call it compliance.

### 13.3. Balancing Developer Experience and Safety Together

To reduce unnecessary emergency requests:

- Track **p50/p90 scan durations**, scanner infrastructure failures, and causes.
- Use **controlled incremental/cached analysis** if tools and policy support it, preserving provenance.
- Verify ZAP auth/fixtures before starting long scans.
- Separate **PR fast feedback** from heavier pre-release checks per policy.
- Shorten **false-positive triage time** with code owners/rule tests.
- Maintain rehearsed **feature flags, canaries, and rollbacks** so teams do not push untested code under pressure.
- Never reward a "fewer alerts is better" KPI when it can be achieved via exclusions or skipping scans.

### 13.4. Warning Against Metric Manipulation

Certain changes do not reflect real progress:

~~~text
Before: 2 confirmed HIGH blockers, 2 failed release attempts
After: 2 rules suppressed, pipeline green, 0 blocker count
Verified fixes: 0
~~~

This is a **change in visibility**, not remediation. Dashboards must still track canonical issues and risk acceptances from a trusted source; tool suppressions must not erase obligations.

## 14. Realistic Variants to Practice Decision-Making

### 14.1. Scenario A — Only CodeQL Hits an Infrastructure Failure

~~~text
Incident SEV1 is confirmed.
Semgrep COMPLETE, policy OK.
CodeQL database creation ERROR on the exact SHA.
ZAP authenticated 12/12, no blocking finding.
Hotfix minimal, staging functional tests PASS.
~~~

**Classification:** HOLD_EVIDENCE. **Priority:** fix CodeQL runner/extraction and rerun; may try a trusted rerun on a backup runner. If policy permits conditional emergency skipping, explicitly document missing CodeQL, manual code review and compensating tests, approvals, and rerun deadline. Do not forge an empty SARIF to bypass the gate.

### 14.2. Scenario B — Semgrep Alert Confirmed as False Positive

~~~text
Semgrep flags broad permitAll pattern.
Security reviewer finds a verified deny-by-default service guard.
Integration tests A->A PASS; B->A DENY with valid session.
CodeQL and ZAP required checks also PASS.
~~~

**Classification:** SAST alert triaged **FALSE_POSITIVE with evidence** if the policy/guard applies to all relevant paths. Once all standard checks pass, release via the **standard path**. Do not request an exception to hide a false positive; tune rules and record reviewer notes.

### 14.3. Scenario C — Confirmed Cross-Tenant Data Exposure

~~~text
MEMBER_C/T2 reads RPT-A/T1 under valid session.
Business policy forbids this.
Data exposure assessed CRITICAL and non-waivable.
Incident still causes 503.
~~~

**Classification:** HOLD_SECURITY. **Options:** isolate the route, fix the owner/tenant guard and retest, or recover 503 via a change not carrying the bug. Never use lower-level emergency approval to override a prohibition rule.

### 14.4. Scenario D — ZAP Scan Overloading Staging

~~~text
Staging begins returning 429 and 503.
ZAP scanner concurrency unexpectedly high.
Production incident still ongoing.
Private coverage incomplete.
~~~

**Classification:** HOLD_EVIDENCE and **STOP_SCAN** condition. Stop/throttle traffic with the owner, inspect impact, and use targeted read-only API tests at permitted rates once the environment recovers. Do not treat error responses as proof that request validation is safe.

### 14.5. Scenario E — Approval Issued for Wrong Digest

~~~text
Emergency approval is for sha256:hotfix-min-A.
Actual deployment tries sha256:hotfix-min-B.
Both images claim to be based on source c411.
~~~

**Classification:** HOLD_PROVENANCE/ARTIFACT_MISMATCH. Same source commit does not prove identical images: dependencies, build args, and layers can differ. The trusted controller must halt promotion and require approval/verification for the exact immutable digest.

### 14.6. Scenario F — Emergency Permission Expired

~~~text
Authorization valid until 20:00.
Canary started at 19:50 with approval.
At 20:05, operator requests expansion to 100% traffic.
No renewed approval exists.
~~~

**Classification:** Do not expand scope after permission expires. Halt expansion per policy and seek a new authorized decision; meanwhile evaluate the deployed canary state and containment obligations if policy requires revocation on expiry. Do not infer "already deployed 5%" means "allowed to proceed to 100%."

### 14.7. Scenario G — Rollback Target Contains a Patched Bug

~~~text
Release c410 has a confirmed vulnerability fixed in c411.
Service c411 experiences a 503 regression.
Team proposes rollback to c410 without a risk review.
~~~

**Classification:** rollback is **a change requiring security-posture review**, not safe by default. Evaluate disabling the feature, fixing configuration, or picking another artifact; if rollback requires risk acceptance, follow policy and scope checks rather than assuming rollbacks are exempt.

### 14.8. Scenario H — PR Modifies Gate Policy and Deploys

~~~text
PR changes:
  removes CodeQL required status
  sets DAST coverage threshold to zero
  changes emergency_eligible to true
  edits evaluator to return exit 0 on HOLD
~~~

**Classification:** violates **HOLD_CONTROL/UNTRUSTED_POLICY_CHANGE**. Gates must evaluate using a trusted policy/release controller and independently reviewed workflow changes; never use policy modified by an unapproved PR to decide that very PR.

### 14.9. Scenario I — Cannot Roll Back Due to Schema Migration

~~~text
Hotfix candidate includes irreversible database schema change.
Rollback procedure restores binary but not data compatibility.
No isolated migration test has been completed.
~~~

**Classification:** rollout/rollback safety **failed**. Design a forward-fix, compatibility strategy, or postpone the candidate; never claim `rollback plan ready` when data compatibility is unverified. Emergency approval does not make an impossible rollback feasible.

### 14.10. Scenario J — HIGH Finding Awaiting Triage During Crunch Time

~~~text
Semgrep finds suspicious SQL construction in changed code.
CodeQL unavailable.
DAST cannot reach the endpoint due to incomplete fixture.
No reviewer can confirm sanitizer or safe parameter binding.
~~~

**Classification:** HOLD_REVIEW + HOLD_EVIDENCE. If policy requires resolving HIGH candidates before release, keep HOLD; if an emergency path exists, all uncertainty and alternative verification must be evaluated by qualified reviewers. Do not mark FALSE_POSITIVE simply due to lack of time to prove it.

## 15. Lab Exercises: Making Decisions Under Incident Pressure

### 15.1. Shared Context

The following exercises are **fictional scenarios** based on the Reports API case and do not require sending requests to real systems. Use **16:30 on 2026-12-08, Asia/Ho_Chi_Minh** for deadline comparisons; all other timestamps are local unless stated otherwise.

~~~text
Incident: INC-2026-117, confirmed SEV1, production reports 503
Current production: c410
Candidate: c411, digest hotfix-c411
Semgrep: one authorization candidate NEEDS_REVIEW
CodeQL: extraction failed, no valid report
ZAP: 0 alerts; private actor-route coverage = 0/12
Required standard gate: Semgrep + CodeQL + authenticated DAST
Emergency policy: only pre-authorized incident class;
  independent risk/release approvals; no non-waivable blocker;
  immutable artifact, tested controls, expiry and follow-up
~~~

**General requirement:** Each answer must state **what is observed**, **what is unknown**, **the appropriate decision**, **the accountable party**, and **evidence to add**. Do not treat emergency as a default shortcut.

### 15.2. Exercise A — Assign Correct Reason Codes

For the three Semgrep, CodeQL, and ZAP issues in the shared context:

1. Classify each as **scan-health gap**, **candidate finding**, or **confirmed vulnerability**.
2. Write at least three corresponding reason codes.
3. State whether the standard gate is eligible to PASS.
4. Explain why fixing CodeQL alone does not make the release pass.

### 15.3. Exercise B — Distinguish a Real Incident From Schedule Pressure

Two teams submit requests:

~~~text
Request 1:
  Production 503 in critical reporting, SLO impact confirmed,
  incident commander assigned, no user-data exposure known.

Request 2:
  Marketing demo starts in two hours, no service incident,
  developer wants to skip CodeQL and ZAP.
~~~

Which request has **grounds to evaluate the emergency path**? What further questions must be asked before allowing it? Why does "grounds to evaluate" not mean "immediate release"?

### 15.4. Exercise C — Choose the Lowest-Risk Recovery Option

Given three options:

| Option | Expected Impact | Characteristics |
|---|---|---|
| C1 | Reduce 503 errors | Change runtime timeout config with rollback/monitoring |
| C2 | Reduce 503 errors | Deploy bundled c411 with timeout + exportAll + auth refactor |
| C3 | Reduce 503 errors | Isolate timeout-only hotfix, build new artifact |

Rank the **investigation priority order** (not a guaranteed conclusion), state what must be tested for each option, and explain how to prevent reusing wrong-SHA scan reports for C3.

### 15.5. Exercise D — Triage the Semgrep Owner-Guard Finding

A controller returns data by `reportId`, and Semgrep flags it for review. Source review shows the service has a `canReadReport(principal, reportId)` check, but it is unclear whether it is invoked on all paths.

Design a test table with **A→A, B→B, B→A, C/T2→A**. When can you conclude FALSE_POSITIVE? When must you keep NEEDS_REVIEW or CONFIRMED?

### 15.6. Exercise E — CodeQL Fails Before Emitting SARIF

~~~text
CodeQL source SHA intended: c411
Build extraction: failed due to JDK error
SARIF on shared artifact store: source c409, no results
Semgrep c411: complete
~~~

Can c409's SARIF be used to mark CodeQL c411 PASS? Propose a **before-and-after rerun verification plan**. If rerun fails, what debt must be recorded in the emergency decision record?

### 15.7. Exercise F — ZAP 0 Alerts and Authentication Gap

~~~text
Required authenticated actor-route pairs: 12
Verified under correct principals: 0
Sent requests with expired session: 9
Never reached: 3
ZAP alerts: 0
~~~

Calculate **valid coverage**. Can the 9 requests returning 401 be counted in the numerator of negative authorization tests? For standard release, what is the result? For emergency review, how must the gap be described?

### 15.8. Exercise G — Two Different Override Proposals

A developer says "change the gate exit code to 0." An incident commander says "open an emergency change request, I confirm SEV1; security reviewer and release approver need to decide independently."

Compare the two proposals on **authority, audit, scope, and preservation of branch protection**. If security policy forbids CRITICAL exceptions, who can override that ban with a single ordinary click?

### 15.9. Exercise H — Invalid Decision Record

Given the record:

~~~json
{
  "incident_id": "INC-2026-117",
  "candidate_sha": "c411",
  "approved_by": "requester",
  "artifact_digest": null,
  "target": "all environments",
  "expiry": null,
  "risk_assessment": "no time",
  "scanner_status": "PASS"
}
~~~

List at least **six reasons** this record is unacceptable and list fields/mechanisms that must be added. If a submitter self-fills `approved_by`, how do you prevent tampering?

### 15.10. Exercise I — Approval Expires Between Canary and Rollout

Suppose an emergency grant covers only **5% traffic in one region**, expiring at **20:00**. By **20:05**, the canary has successfully reduced 503s; the operator wants to expand to **100% production**.

Can they expand to 100%? Who must be contacted? Propose actions for the current canary and a new decision record if needed.

### 15.11. Exercise J — CRITICAL BOLA Found in Test Ring

MEMBER_B is confirmed separately logged in, B GET RPT-B succeeds, but B GET RPT-A returns personal data belonging to A with no sharing grant. Policy dictates **confirmed CRITICAL data isolation is non-waivable**.

Can you release c411 via the emergency path simply because 503s remain severe? Propose **three alternatives** and post-fix/isolation tests.

### 15.12. Exercise K — Rollback Conditions

The hotfix includes a migration creating a new field that c410 cannot read. The team writes "rollback plan: redeploy c410" without testing data.

Explain why `rollback_plan_verified=false`. Propose a safe rollback checklist or forward-fix/feature-off approach if rollback is unfeasible.

### 15.13. Exercise L — Proving the Gate Actually Enforces

A workflow prints:

~~~text
STANDARD_GATE = HOLD_SECURITY
EMERGENCY_AUTHORIZATION = NOT_REQUESTED
CI job exits 0
Deploy production job starts
~~~

Identify the control failure, how to fix it, and an integration test with a **dummy artifact** proving production deployment does not occur without approval.

### 15.14. Exercise M — Computing Test-Debt Compliance

In a month there are 10 emergency requests: 5 resolved normally, 3 conditional releases, 2 denied. There are 6 follow-up items due: 4 verified on time, 1 completed late, 1 still overdue.

Compute:

- Rate of requests leading to conditional release.
- On-time follow-up rate by due cohort.
- On-time rate if counting only closed items.
- Explain why the third metric must not replace the second.

### 15.15. Exercise N — Advising on a Final Decision

You are the security reviewer for case c411. Choose **one of three states** depending on additional fictional data:

1. CodeQL and DAST are fully recovered; Semgrep finding is triaged false positive with test proof.
2. CodeQL/DAST remain incomplete, yet policy accepts emergency evidence gaps; independent approvals, minimal hotfix, targeted tests, canary/monitor/rollback, and rerun deadline exist.
3. Targeted tests confirm a CRITICAL cross-tenant BOLA that policy marks non-waivable.

Write a short **decision memo** for each branch: standard gate, emergency authorization, release outcome, owner, and next conditions.

## 16. Suggested Answers and Rationale

### 16.1. Answer A — Three HOLD Reasons Do Not Cancel Each Other Out

| Observation | Classification | Reason |
|---|---|---|
| Semgrep flags suspicious guard site | Candidate/NEEDS_REVIEW | SEMGREP_AUTHZ_FINDING_NEEDS_REVIEW |
| CodeQL failed to create database | Evidence/scan-health gap | CODEQL_ANALYSIS_INCOMPLETE |
| ZAP saw only login, 0/12 private pairs | Auth/coverage gap | ZAP_BLOCKED_AUTH / PARTIAL_DAST_COVERAGE |

**Standard gate = HOLD** because CodeQL and DAST evidence are missing, and Semgrep is untriaged. Fixing CodeQL removes one gap but **does not restore the ZAP session or resolve the Semgrep finding**. Only mark "confirmed vulnerability" when there is sufficient evidence of a policy violation, not from a heuristic alone.

### 16.2. Answer B — Valid Incident Differs From Business Deadline

Request 1 has **grounds for emergency evaluation** due to confirmed 503/SLO impact and an assigned incident commander. One must still verify blast radius, rollback/config options, exact candidate, security blockers, and authority. Request 2 is solely demo pressure and does not qualify for emergency status; it should follow the standard release path or adjust the demo plan.

Even for Request 1, **incident classification only opens the review**; it does not automatically grant risk acceptance or make non-waivable security requirements disappear.

### 16.3. Answer C — Prioritize Minimal-Change Options

An initial **investigation order** before full feasibility is known:

1. **C1:** examine whether runtime config can safely solve 503s with rollback and monitoring.
2. **C3:** if binary change is required, isolate a timeout-only patch from the known production build and scan/test the exact new SHA.
3. **C2:** full release bundling auth refactor/export expands change surface; consider only if truly needed and evidence passes.

Order can change if C1 is risky or cannot roll back. **Do not reuse c411 SAST/DAST reports for c411-hotfix-min** when code/artifacts differ without a policy-backed evaluation. Trusted attestation and matching required checks are needed.

### 16.4. Answer D — Owner Guard

| Case | Valid Principal | Object | Expectation |
|---|---|---|---|
| P1 | A/T1 | RPT-A of A | Allowed |
| P2 | B/T1 | RPT-B of B | Allowed |
| N1 | B/T1 | RPT-A of A | No disclosure |
| N2 | C/T2 | RPT-A of A/T1 | No disclosure |

**FALSE_POSITIVE** only when code review proves the guard is always applied, tests on the exact build/identity/fixtures pass, and no bypass path exists in relevant scope. **NEEDS_REVIEW** when context is missing or tests did not reach the service. **CONFIRMED** when B/C with a valid session receives A's data against policy, after ruling out cache/fixture/incorrect sharing grants.

### 16.5. Answer E — CodeQL c409 Does Not Prove c411

**No.** The c409 report is evidence for revision c409 under its rule profile, insufficient for c411. Plan:

1. Check JDK version, build command, dependency resolution, and tool CLI logs.
2. Confirm database source root/language and exact c411.
3. Rerun create/analyze using the approved query suite.
4. Validate SARIF, run metadata, and report freshness; compare SHA.
5. If still failing, declare **CODEQL_UNAVAILABLE** as scan debt, execute permitted review/unit/targeted analysis, seek an emergency policy decision, and set a rerun deadline.

Do not manually craft an "empty SARIF c411" to pass the gate.

### 16.6. Answer F — DAST Coverage

\[
\text{Valid coverage}=\frac{0}{12}\times100\%=0\%
\]

The 9 requests after token expiry **do not count** toward authenticated coverage, even though they returned 401. The three untested pairs also fail. **Standard gate HOLD_EVIDENCE/BLOCKED_AUTH**. In emergency review, explicitly state 0/12, cause, and gap—never describe it as "ZAP found zero vulnerabilities"; if policy permits, supplemental targeted tests must be scoped separately without altering the original scan result.

### 16.7. Answer G — Script Override vs. Approved Workflow

Changing exit status to 0 masks the gate and can subvert branch protection; it provides no risk assessment, approver identification, or expiration. A valid emergency request enables **audited review** and can route through a separate trusted release controller after approvals, while the standard gate stays HOLD.

If policy prohibits CRITICAL exceptions, **the incident commander cannot unilaterally click away the rule**, and certainly not the developer. Only the governance-authorized body/role under organizational policy may consider policy changes; incident severity confers no automatic override power.

### 16.8. Answer H — Record Lacking Controls

At least six flaws:

1. **`artifact_digest` null** fails to pin the exact binary.
2. **`approved_by=requester`** lacks independent authority verification.
3. **`target=all environments`** expands scope unreasonably.
4. **`expiry` null** grants indefinite approval.
5. **`risk_assessment=no time`** fails to describe findings/scan gaps.
6. **`scanner_status=PASS`** contradicts incomplete CodeQL and ZAP.
7. Missing mitigating controls/monitoring/rollback.
8. Missing follow-up requirements/owner/due date.
9. Missing policy version, incident confirmation, and audit references.

Source/digest must come from a trusted build, approvals from a **protected approval service**, with scope/time limits, evidence, mitigation, rollout, and follow-up. Never trust an `approved_by` string in a file editable by the PR author; the release controller must verify **identity, role, approval event, and artifact binding**.

### 16.9. Answer I — Expired Permission

**Do not unilaterally expand to 100%** after 20:00. Approval covered only 5%/one region and expired, so expansion requires a new decision with the right approvers and scope. The operator must notify the incident/release owner and risk approver, check risk/health of the current canary, apply approved conditions for retaining/revoking the canary, and if needed create a **new decision record** with artifact digest, 100% scope, telemetry, mitigation, expiry, and independent approvals.

Never extend authorization by editing the expiry in the pipeline or claiming "canary successful" suffices. If policy mandates revocation on expiry, execute containment/rollback per plan and log the audit.

### 16.10. Answer J — Non-Waivable CRITICAL BOLA

**Do not promote a candidate carrying a confirmed non-waivable blocker.** Three possible alternatives:

1. **Fix the owner/tenant guard**, run positive/negative tests on the exact artifact, then release properly.
2. **Isolate/disable the affected API route** or restrict access using a reviewed mitigation while checking alternate paths.
3. **Recover 503 via config/feature flag/timeout-only patch** without pulling risky authorization changes into the deployment.

After fixing, verify A→A allow, B→B allow, B→A deny, C/T2→A deny, anonymous→A no data, and inspect service filters/gateways rather than raw status codes alone. Never use an expired-session 401 to claim the guard works.

### 16.11. Answer K — Rollback Requires Compatibility

Simply "redeploying c410" without checking data/schema compatibility leaves `rollback_plan_verified=false`. Check:

- Is the migration reversible? Is there a reliable backup/restore?
- Can c410 read/write data under the new schema?
- Are there irreversible backfills/data transformations?
- Are sessions/events/queues and secrets/configs compatible?
- Was it tested in a production-like lab environment?
- Who approves and who verifies post-rollback?

If rollback is unfeasible, design **expand-contract compatibility**, a forward fix, flag-off, or traffic isolation per approval and policy; do not pretend rollback is ready.

### 16.12. Answer L — Gate Must Enforce

A gate emitting **HOLD_SECURITY** while the CI job exits 0 and deployment proceeds is a **CONTROL_ENFORCEMENT_FAILURE**. Fix via required status checks, nonzero/deny propagation, protected environments, and a trusted release controller checking approvals/digests. In a sandbox, submit a dummy artifact with standard HOLD and emergency NOT_REQUESTED; expect **no production deployment event**, not merely "log printed HOLD." Verify both branch merge and environment promotion paths.

### 16.13. Answer M — Do Not Count Only Closed Tickets

- Conditional releases / requests = **3/10 = 30%**.
- On-time verified follow-ups by due cohort = **4/6 ≈ 66.7%**.
- Counting only closed debt items = **4/5 = 80%**.

The 80% rate **excludes the open and overdue case** from the denominator, making results appear better. For post-release governance, use the **due** cohort, including unclosed items. Also report the **1 open overdue item** and severity/risk impact, not just a percentage.

### 16.14. Answer N — Three Decision Memo Templates

**Branch 1 — Checks and triage recovered:**

~~~text
Decision: STANDARD_RELEASE (if all other release controls pass).
Observed: CodeQL COMPLETE; ZAP authenticated required coverage PASS;
          Semgrep finding FALSE_POSITIVE with code/test evidence.
Emergency authorization: Not needed.
Owner: Release owner / service owner.
Next: Canary/monitor per standard rollout; retain triage evidence.
~~~

**Branch 2 — Policy-permitted conditional path:**

~~~text
Decision: EMERGENCY_CONDITIONAL_RELEASE if approvals are sufficient
          and no non-waivable blocker exists.
Standard gate: HOLD_EVIDENCE preserved in audit.
Observed: Limited targeted tests and code review;
          CodeQL/generic ZAP incomplete.
Authorization: Independent risk + release approvers,
               exact artifact digest, narrow scope, short expiry.
Owner: Incident commander, risk owner, SRE/release owner.
Next: Phased rollout, monitor/stop; rerun full required scans
      and resolve test debt before the approved deadline.
~~~

**Branch 3 — Non-waivable confirmed CRITICAL:**

~~~text
Decision: DENIED for current candidate.
Standard gate: HOLD_SECURITY / NON_WAIVABLE_BLOCKER.
Emergency authorization: Not eligible under current policy.
Observed: B/T1 can read RPT-A of A/T1; no share grant.
Owner: Service owner and security incident response.
Next: Isolate/fix the route or use safe alternative recovery;
      run positive and negative authorization regression,
      then reconsider a verified candidate.
~~~

### 16.15. Self-Grading Criteria

An answer passes when it:

- Does not equate scanner infrastructure errors with 0 findings.
- Correctly states **0/12 private actor–route coverage is not a DAST PASS**.
- Evaluates incident conditions and safer alternatives before the emergency path.
- Distinguishes **standard gate**, **emergency approval**, and **release-controller decision**.
- Recognizes release is permitted only for the exact artifact, scope, expiry, and under non-waivable policy.
- Includes canary/monitoring/rollback/stop plans and test-debt remediation.
- Does not use expired permissions to expand rollout.
- Outputs DENIED for a non-waivable confirmed CRITICAL.
- Does not arbitrarily alter policy, source scan reports, or branch protection.
- Records complete owners, approvers, evidence, expiry, follow-up, and audit trails.

## 17. Operational Checklist for an Emergency Release When the Gate Fails

### A. Before the Decision Meeting

- [ ] Incident/change ID and verified production impact exist.
- [ ] **Real emergency** distinguished from deadline pressure; incident commander assigned.
- [ ] Source SHA, artifact digest, target environment, ruleset, policy, and timestamp frozen.
- [ ] Team understands **which specific reason codes put the standard gate in HOLD**.
- [ ] CodeQL scan failure or ZAP 0/12 coverage is not called a security PASS.
- [ ] Engineering, security/risk, release/SRE owners, and policy approvers present.
- [ ] **Feature flags, config reverts, rollbacks, traffic shifts, minimal hotfixes** evaluated.
- [ ] Candidate assessed on whether changes touch auth, tenant, or data/secret controls.
- [ ] No untrusted PR/workflow can drop required checks or forge source SHAs.

### B. Reviewing Semgrep, CodeQL, and ZAP Evidence

- [ ] Semgrep scanned the exact expected files/ruleset/source SHA.
- [ ] Semgrep findings triaged in code context; false positives have reviewer/evidence.
- [ ] CodeQL database/analysis status and query suite verified; no SARIF from other commits used.
- [ ] Missing CodeQL logged as **HOLD_EVIDENCE** with cause and action.
- [ ] DAST targets the exact build and origin; does not spill onto production/IdP.
- [ ] ZAP session verified exact principal/tenant via positive controls.
- [ ] Negative authorization has clear owner/tenant fixtures.
- [ ] Expired-session 401s or gateway 403s are not treated as proof of owner authorization.
- [ ] Coverage has actor–route numerator/denominator, not URL count alone.
- [ ] Limited alternative tests are **explicitly named and scoped**, not claimed as full scans.
- [ ] No confirmed non-waivable blocker under policy.

### C. Approving the Emergency Path

- [ ] Incident severity and emergency eligibility confirmed from a trusted source.
- [ ] Security risk decision separated from incident classification.
- [ ] Authorized approvers signed off; no self-approval or forged JSON approvals.
- [ ] Approval covers the exact finding/gap, asset, environment, release digest, and risk level.
- [ ] Short expiry, mitigation conditions, and clear responsibilities defined.
- [ ] No wildcard exception for the whole repo or all environments.
- [ ] Non-waivable controls remain enforced; emergency path does not erase standard HOLD.
- [ ] Release controller genuinely checks digest, approvals, expiration, and constraints.
- [ ] Every override has an audit trail and is revocable.
- [ ] Operators know the **permission expiration timestamp** and will not expand past expiry.

### D. Rollout, Monitoring, and Rollback

- [ ] Canary/rollout schedule and blast radius pre-defined.
- [ ] Health/error budgets and security telemetry have an active monitoring owner.
- [ ] Explicit **stop conditions** defined for SLOs, authorization anomalies, and out-of-scope behavior.
- [ ] Rollback evaluated for both migration/data/schema and security posture.
- [ ] If rollback is unsafe, reviewed containment/forward-fix plan exists.
- [ ] Active ZAP scans are not enabled against impaired production just to "get a report."
- [ ] Clear incident communication channel, decision checkpoints, and responsibilities exist.
- [ ] Deployment logs bind exact source SHA, immutable digest, and decision record.

### E. Post-Release and Closing the Incident

- [ ] CodeQL/ZAP gaps have tracked test debt, owner, due date, and verification criteria.
- [ ] Full required scans rerun on the matching artifact and reported by scope.
- [ ] Findings closed only upon **verified remediation**, not merely PR merge or alert disappearance.
- [ ] Emergency permissions/credentials revoked or expired per policy.
- [ ] Test fixtures, tokens, and raw session artifacts cleaned up/protected.
- [ ] Overdue debt escalated, never deleted when incident severity lowers.
- [ ] Conditional releases, missing checks, findings, and original breaches measured with consistent denominators.
- [ ] Postmortem includes action items to improve scanner reliability and prevent recurrence.
- [ ] Records of decisions, approvals, mitigations, canary, rollback, and evidence stored per retention policy.

## 18. Quick Decision Card for On-Call and Release Owners

| Question | If **No** | If **Yes** |
|---|---|---|
| Is there an emergency-eligible incident per policy? | Follow standard path or operational containment | Review lowest-risk option |
| Are artifact/source SHA/digest locked? | HOLD_PROVENANCE | Align scan, build, deploy |
| Did required scanners meet execution, scope, and data validity? | HOLD_EVIDENCE; fix or record authorized gap | Review findings |
| Have critical/high findings been triaged on evidence? | HOLD_REVIEW | Apply security policy |
| Is there a non-waivable blocker? | May consider next options | **DENIED**, fix/contain |
| Is there a smaller-change option that still restores service? | Emergency review if still truly needed | Prefer lower-risk option |
| Do emergency risk + release approvals match scope, expiry, artifact? | DENIED | Verify mitigation and rollout |
| Are monitoring, rollback/containment, and non-waivable controls ready? | DENIED | Conditional canary per policy |
| Did the canary exceed a stop threshold? | May continue within approved scope | Stop/contain/rollback |
| Is post-release test debt verified resolved? | Keep debt and escalate | Close per evidence/policy |

**How to read the table:** In the "Is there a non-waivable blocker?" row, **Yes** leads to **DENIED**; in "Did the canary exceed a stop threshold?", **Yes** leads to stopping. In "Is there a smaller-change option?", Yes leads to prioritizing that option. Always read the condition in each row rather than assuming all Yes answers mean PASS.

## Summary

**Pipeline requiring an emergency release when the security gate fails** is a situation requiring simultaneous management of **two kinds of risk**: production outage damage from delaying a change, and security risk from shipping with incomplete testing or real vulnerabilities. In the illustrative scenario, **Semgrep having an alert needing triage, CodeQL failing to complete, and ZAP being unauthenticated** are three independent reasons the standard security gate fails; **0 alerts** from a DAST scan with 0/12 private coverage proves nothing about safety.

A sound decision starts by **confirming the incident, freezing the artifact, classifying failures, and looking for lower-change recovery options**. If the scanner can be fixed quickly and full checks pass, choose **standard release**. If evidence is missing yet policy allows an emergency risk decision, use a **separate, authorized, time-bounded conditional release** bound to SHA/digest, scope, approvals, mitigations, canary, monitoring, rollback, and post-release verification obligations—**never overwriting standard gate HOLD to PASS**. If a confirmed vulnerability belongs to a **non-waivable** class, **DENY that candidate**, and continue containment, fixing, or choosing an alternate path.

With **DEVSECOPS_SAST_DAST**, Semgrep and CodeQL provide the source-code perspective, OWASP ZAP provides the running-application perspective, and **quality gates plus emergency governance** turn that evidence into accountable decisions. Success is not "shipping regardless of alerts," but **restoring service with controlled risk, preserving security gate integrity, and fulfilling all outstanding verification obligations**.
