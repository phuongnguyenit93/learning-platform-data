# WAF Blocks Scanner Causing Reports to Misrepresent the Application Surface

A DevSecOps team runs OWASP ZAP to test a staging ordering application. The CI job succeeds, outputs HTML and JSON reports, and shows zero high-severity alerts. The dashboard turns green. Days later, calling the business API with a valid test account confirms an object-level authorization flaw that the DAST report never mentioned. Closer inspection reveals most of ZAP's requests **were blocked or diverted into challenge pages by a Web Application Firewall (WAF) before reaching the application**.

The WAF may be performing **a legitimate defensive function**, yet results from blocked traffic do not prove **the source code or business logic behind the WAF is free of vulnerabilities**. When a scanner sees only block pages, login pages, CAPTCHAs, or `429 Too Many Requests` responses, it never observes intended responses or sinks. Such a "0 alerts" report may be technically true in the sense of "nothing found in received traffic," yet **fails to answer the question the team thought they tested**.

This lesson belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. The module's overarching goal is distinguishing **SAST from DAST**, reading and verifying flaws with **Semgrep, CodeQL, and OWASP ZAP**, and integrating evidence-backed checks into **CI/CD**. This scenario focuses on **reading WAF signals accurately, preserving test scope, and preventing false safety conclusions from missing coverage**.

> **Safety boundary:** test only hosts, APIs, accounts, and data approved by the system owner. Never attempt to defeat CAPTCHAs, spoof scanner identities, rotate IPs, alter fingerprints, or disguise request origins to evade a production WAF. When assessing the application without WAF interference, use an **authorized isolated origin/staging environment with restricted egress and approved change policies**. All URLs, logs, and figures in these examples are training simulations, not evidence from a live system.

## 1. Learning Objectives and Completion Criteria

After this lesson, learners can:

1. Trace request flow across **client/scanner → CDN/WAF/reverse proxy → gateway → application → database/service** and distinguish where requests can be intercepted.
2. Recognize WAF behaviors including **403, 429, 503, redirects, JavaScript challenges, CAPTCHAs, and 200 HTML masquerading as API responses** without relying on status codes alone.
3. Explain why **scanner exit code 0, syntactically valid reports, and 0 alerts** do not prove the scanner reached routes, roles, or parameters in the test plan.
4. Design **positive controls and canaries** verifying target build, session/role, fixture, route, Content-Type/schema, and response origin.
5. Correlate request IDs, proxy history, **WAF logs**, gateway/origin access logs, and application traces to confirm whether requests reached business logic.
6. Measure **planned vs. attempted vs. edge-blocked vs. origin-reached vs. security-evaluated coverage** using explicit denominators.
7. Separate two distinct questions: **Which traffic did the WAF block?** and **What flaws exist in the backend app?** without mixing their evidence sets.
8. Design a **controlled two-lane approach**: test through the WAF to measure edge protection, and test against an authorized isolated origin to evaluate application vulnerabilities.
9. Handle ZAP/Semgrep/CodeQL outputs, false positives, false negatives, scanner misconfigurations, and coverage gaps with calibrated confidence.
10. Embed WAF-block detection, incomplete scan handling, preflight/postflight checks, and **PASS/WARN/BLOCK/INCOMPLETE** quality gates into CI/CD.

**Completion criteria:** learners can inspect a "ZAP completed, 0 high alerts" run, determine which requests actually reached the application, list targets lacking security testing, design an expansion plan **within authorization boundaries**, and rewrite reports so decision-makers do not mistake "WAF blocked scanner" for "application has no vulnerabilities."

## 2. Simulated Real-World Scenario Context

### 2.1. Ordering Application Behind CDN and WAF

A hypothetical team operates `orders-api`:

| Component | Simulated Example | Role |
| --- | --- | --- |
| Client browser | Alice/Bob test browsers | Sends business requests |
| Public staging hostname | `orders.staging.example.test` | Approved test hostname |
| CDN/WAF | Edge policy with bot detection and rate limits | Inspects requests before origin |
| API gateway | Forwards to `orders-api` | Routing, auth hooks, telemetry |
| Application | Spring Boot | Business logic, object authorization |
| Database | PostgreSQL with synthetic data | Orders/owner/tenant fixtures |
| DAST | OWASP ZAP runner | Authorized HTTP observation/scanning |
| SAST | Semgrep, CodeQL | Commit-level source analysis |
| CI/CD | Build → deploy → seed → auth → scan | Ties evidence to exact build |

Flow diagram:

```mermaid
flowchart LR
    C["Browser or ZAP runner"] --> E["CDN / WAF edge"]
    E --> G["Gateway / API routing"]
    G --> A["Spring Boot orders-api"]
    A --> DB["Database synthetic orders"]
    E --> W["WAF block / challenge response"]
    G --> L["Auth / routing denial"]
    A --> R["App response"]
```

ZAP sees responses from **the endpoint it connects to**, yet not every response comes from Spring Boot. The WAF can answer directly at the edge; the gateway can return `404`; a reverse proxy can return `503`; an identity provider can render a login challenge. A bare HTTP status code **is insufficient to identify which layer responded**.

### 2.2. Assigned Test Scope

The team plans to evaluate:

- Catalog API for anonymous users;
- `GET /api/orders/{id}` with Alice and Bob accounts sharing a role yet differing in ownership;
- Note-update API inside a **sandbox**;
- Security header/cookie controls;
- Inputs requiring authorized validation/injection tests;
- Regression checks after developer fixes.

The goal is verifying **application build `D-2026-12` on staging**. Pointing only at the WAF hostname without proving requests cross the edge to origin is a test-design flaw.

### 2.3. Simulated Incident Timeline

| Time | Event | Missed Signal |
| --- | --- | --- |
| 09:00 | CI deploys new image | Checked only deploy job success |
| 09:05 | Seeds `ORDER-A`, `ORDER-B` | No read-after-commit check via live route |
| 09:08 | ZAP runs against WAF hostname | No positive auth/route canary |
| 09:10 | WAF flags automation traffic and challenges | Logged only HTTP status, not response origin |
| 09:15 | Scanner finishes with 0 high alerts | Never compared against planned target matrix |
| 09:18 | Release dashboard turns green | Gate read only alert counts and exit code |
| Next day | Isolated Alice/Bob test confirms ownership flaw | Prior DAST never reached business route |

Timelines and WAF actions are **simulated**. They show failure occurring in **coordination and evidence interpretation**, rather than implying a specific WAF config is broken.

### 2.4. How the Misleading Assessment Was Written

> "ZAP ran successfully, zero significant vulnerabilities. System passed DAST testing."

This **overstates scope** when most requests never reached the application. Accurate reporting must separate **scanner execution**, **network/edge responses**, **target and test validity**, **coverage**, and **findings**.

### 2.5. Why You Should Not Assume the WAF Is Wrong Either

A WAF exists to block anomalous, high-rate, or policy-violating traffic. Blocking a scanner may be **100% expected** under WAF policy. The mistake is using a blocked run to **grade application source code** without stating the boundary. Two separate questions exist:

- **Assessing WAF effectiveness:** was traffic allowed or blocked per policy, with proper logging and false-positive review?
- **Assessing application flaws:** were business paths, inputs, and roles/tenants validly tested with behavioral evidence?

A WAF protects at the edge, yet if an origin route suffers from BOLA, server-side authorization still needs fixing. Edge protection **does not replace in-app access control**.

## 3. Understanding How a WAF Intervenes in the Request Chain

### 3.1. WAF Decides Before the App Sees Input

In a typical deployment:

```text
HTTP client / ZAP
   → DNS/TLS/CDN
   → WAF policy evaluation
       ├── ALLOW → gateway → auth → app/business handler
       ├── DENY  → edge-generated 403/other response
       ├── RATE  → edge-generated 429/other response
       └── CHALLENGE → browser-oriented verification flow
```

Exact statuses and headers vary by vendor, mode, edge tier, and custom policy. Never write detectors assuming "every 403 is WAF" or "every 200 is the application."

### 3.2. Common Interception Behaviors

| Mechanism | Tester Observes | Interpretation Risk |
| --- | --- | --- |
| Block rule | `403` with error page | Mistaken for app access-control denial |
| Rate limiting | `429`, possibly `Retry-After` | Mistaken for app input validation |
| Browser challenge | HTML/JS/CAPTCHA flow, sometimes `200` or redirect | Mistaken for successful JSON API response |
| Bot management | Repeated requests differ from real browsers | Mistaken for missing route error |
| Geo/IP/network policy | Scanner runner denied while another browser works | Conflating two traffic origins |
| Managed rules | Some paths/params blocked, others pass | Over-reporting coverage |
| Custom edge response | `404` or `503` with custom template | Confused with app/microservice response |
| CDN cache | Returns stale cached response | Mistaken for live app execution |

WAFs can also run in **detect/log-only** mode, so a rule match does not always block. Record the **actual action** from WAF logs rather than guessing from rule names or statuses.

### 3.3. Status Codes, Response Origin, and Business Oracles

Three responses all returning `200`:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORDER-A","ownerId":"alice","tenantId":"lab"}
```

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Browser verification</title>...</html>
```

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Sign in</title>...</html>
```

Only the first can serve as a **positive business oracle** for a JSON route, provided user, fixture, and build match. The two HTML responses indicate **invalid challenge/auth states** and cannot certify an API as tested.

### 3.4. Never Trust a Single Header

Some CDNs/WAFs attach request IDs, rule markers, or edge names in headers; however, headers can be rewritten, stripped, or spoofed across untrusted boundaries. Headers are **clues**, never ground truth alone.

Stronger evidence layers:

- Raw scanner requests/responses with timestamps and run IDs.
- WAF action logs for matching requests or correlation IDs.
- Gateway access logs.
- Origin access logs / application traces.
- Fixture/business oracles and identity confirmation.

If origin logs are unavailable, record **`ORIGIN_REACHABILITY_UNVERIFIED`** rather than claiming requests reached the app.

### 3.5. WAFs Do Not Block Only "Attack Payloads"

A job can get blocked because:

- concurrency or request rate exceeds quota;
- expected browser/session state is missing;
- CI runner egress IP is not allowlisted;
- automation traffic faces stricter policy than browsers;
- endpoint/action falls outside an allowlist;
- authentication/SSO flow triggers challenges;
- request body, `Content-Type`, or method deviates from contract.

None of these justify testers **spoofing identities, faking browser fingerprints, or evading rules**. The right next step is **analyzing policy, permissions, and test plans in coordination with the WAF owner**.

## 4. Warning Signs That the Scanner Sees the WAF Instead of the App

### 4.1. Anti-Patterns in DAST Reports

- Scanner sends many HTTP requests yet nearly all response bodies look identical.
- Requests across diverse routes all return `403/429` or HTML challenges.
- Protected APIs return 200 with `Content-Type: text/html`, failing JSON schemas.
- ZAP imports 60 OpenAPI operations yet only a handful yield **business-positive oracles**.
- Application logs/traces show zero entries matching scanner request IDs.
- Scan finishes very fast with 0 alerts despite failing baseline checks.
- Scan suddenly turns green right after a WAF policy change spikes block rates.
- On the same route, a test browser gets valid JSON while the CI scanner gets a challenge.
- Responses across multiple roles/tenants are all login pages; no subject canary passes.
- Security gate checks only report existence and `high_alerts == 0`.

Treat these signs as **investigative hypotheses**. Never declare WAF interference confirmed before comparing request logs and response sources.

### 4.2. Competing-Cause Matrix

| Observation | Possible WAF Cause | Alternate Cause | How to Distinguish |
| --- | --- | --- | --- |
| 403 | Edge block | Backend authorization | Correlate edge action + origin trace |
| 429 | Edge rate limit | App API quota | Log quota source, attribute response |
| 404 | Edge masking | Bad gateway route / app not-found | Gateway mapping + origin logs |
| 302 login | Edge identity policy | Expired app session | Redirect chain, auth canary, IdP logs |
| 200 HTML | Bot challenge | SPA fallback / login page | Content-Type, body markers, traces |
| 503 | Edge unavailable | Origin unhealthy | CDN/gateway health + app readiness |
| Timeout | WAF connection handling | DNS/TLS/network/app saturation | Layered connectivity and metrics |

Reliable classification requires **enough evidence** to rule out major competing causes. For example, if WAF logs show `ALLOW` while app logs show role rejection, do not label it `WAF_BLOCKED` just because status is 403.

### 4.3. Three Kinds of "No Data" to Separate

```text
NO_ALERTS_ON_VALID_TESTS
  Valid scanner tests ran and found no issues for executed checks.

NO_ALERTS_BECAUSE_EDGE_BLOCKED
  Scanner never reached intended origin path; no app conclusion possible.

NO_ALERTS_BECAUSE_SCANNER_FAILED
  Scanner process/rules/import/auth/report failed; cannot assess.
```

Never collapse these three states into the same zero. Even a fully valid clean run proves nothing beyond **its measured scope and detector coverage**.

## 5. Designing a Preflight Before Running ZAP

### 5.1. How Many Layers Must Align?

A preflight for DAST behind a WAF must check at least:

| Layer | Condition to Verify | Example Error State |
| --- | --- | --- |
| Scope/auth | Host, methods, scan mode, window, rate approved | `SCOPE_NOT_APPROVED` |
| Source/artifact | Commit, image digest, and build config pinned | `BUILD_IDENTITY_INVALID` |
| Deployment | Origin/gateway serves exact digest | `TARGET_BUILD_MISMATCH` |
| DNS/TLS/network | Scanner runner connects to right host/cert | `NETWORK_OR_TLS_INVALID` |
| WAF | Business canary allowed to origin per policy | `EDGE_CHALLENGE_OR_BLOCK` |
| App health | Readiness/dependencies meet baseline | `ORIGIN_UNHEALTHY` |
| Fixture | Test data committed; IDs and ownership accurate | `FIXTURE_INVALID` |
| Auth | Alice/Bob sessions hold right subject/role/tenant | `AUTH_CONTEXT_INVALID` |
| Route | Method/path/schema and expected body valid | `ROUTE_OR_SCHEMA_MISMATCH` |
| Scanner | Rules/add-ons/config/context/report store intact | `SCANNER_SETUP_INVALID` |

**Without a passing preflight, do not launch active DAST** when hard prerequisites apply. You may capture logs/diagnostics or authorized baseline requests, yet the verdict must be **`NO-GO`/`INCOMPLETE`**, never a 0-alert pass.

### 5.2. Sequential Preflight Flow

```mermaid
flowchart TD
    A["Approved scope + target artifact"] --> B{"Digest/gateway match?"}
    B -->|"No"| X["INCOMPLETE: wrong build"]
    B -->|"Yes"| C{"Health/readiness stable?"}
    C -->|"No"| Y["INCOMPLETE: unhealthy"]
    C -->|"Yes"| D{"Origin-reached canary?"}
    D -->|"No"| Z["INCOMPLETE: edge/network/routing"]
    D -->|"Yes"| E{"Fixture positive and auth canary?"}
    E -->|"No"| U["INCOMPLETE: data/identity"]
    E -->|"Yes"| F{"Scan plan/rules/scope validated?"}
    F -->|"No"| V["INCOMPLETE: scanner config"]
    F -->|"Yes"| G["Run authorized DAST with monitoring"]
```

This puts **provenance and scope** ahead of the scanner. If the WAF intentionally blocks all automated traffic per policy, revise the **owner-approved test plan** instead of forcing scans or evading policy.

### 5.3. Positive Canaries Must Have Business Meaning

`GET /health` might be CDN-cached or explicitly allowlisted by the WAF and return 200 while all real APIs are blocked. Add an in-scope read-only API with a clear oracle:

```text
Run: DAST-CI-104
Target: approved staging hostname
User: alice-ci-104 / customer / tenant-A
Fixture: synthetic ORDER-A-104 exists
Request: GET /api/orders/ORDER-A-104
Expected:
  HTTP 200
  Content-Type: application/json
  id = ORDER-A-104
  ownerId = alice-ci-104
  tenantId = tenant-A
Observed:
  request reached intended application route
  response contains expected synthetic fixture
```

If the scanner sees `200 text/html` browser verification, **the canary FAILs**. If GET returns `403` despite verified ownership/role, correlate logs to distinguish WAF, gateway, and app guards. If GET returns `404`, check fixtures or routes. Never "compensate" for a failed canary by sending heavier active tests.

### 5.4. Negative Controls and Valid Denial Signals

An authorization test might have Bob (in tenant A, not owning ORDER-A) request ORDER-A, expecting denial without data leakage (`403` or `404` per contract). Yet to prove app authz:

1. Alice can read ORDER-A with a valid session.
2. Bob can read his own ORDER-B.
3. Bob requests ORDER-A.
4. Bob is denied **at the application control layer per business oracle**, not merely blocked across the board at the edge.

If the WAF also blocks **Bob reading ORDER-B**, test preconditions are invalid. A WAF 403 proves nothing about application object-level authorization.

### 5.5. Checking Stability Across the Scan Window

WAFs use adaptive/rate-based rules, so a single passing canary at 09:00 does not guarantee validity at 09:15. Within an authorized run:

- record canaries at the start, periodically between target groups, and at the end;
- monitor block/challenge/rate-limit ratios alongside app health;
- re-verify canaries after session refreshes;
- never boost concurrency or rotate IPs to dodge 429s;
- if edge blocks begin, **stop/quarantine affected groups** and mark `PARTIAL`.

Keep canaries **lightweight, safe, and purposeful** within the approved budget—never turn them into load tests.

## 6. Inspecting HTTP Responses by Origin and Business Oracle

### 6.1. Three Steps to Read Any Response

For each key case:

1. **Right request?** Scheme, host, port, method, normalized path, API version, headers, body, principal, and timestamp.
2. **Where did the response come from?** Edge/WAF, gateway/IdP, or origin/app? Do WAF events, gateway logs, and origin traces line up?
3. **Does it satisfy the business contract?** Status, Content-Type, schema, fixture ID, subject/role/tenant, zero data leaks, and expected side effects?

Only when all three hold should a case count as **`VALID_EVALUATED`** in coverage.

### 6.2. WAF Block Page Signals

Simulated example:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Edge-Request-ID: demo-edge-001

<html><title>Request blocked</title><body>Contact support.</body></html>
```

Headers like `X-Edge-Request-ID` are **illustrative names**; real vendors use different names or omit headers. This response proves denial, **not whether the backend is flawed**. Cross-check WAF logs and origin traces.

### 6.3. Rate-Limiting Signals

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 60

{"error":"rate_limited"}
```

`429` can come from edge or app. `Retry-After` may be absent or altered across proxies. During active testing, 429 signals **stop or throttle within approved budget** and log a coverage gap. Never send extra payloads to probe WAF thresholds.

### 6.4. Challenges Disguised as 200

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Checking your browser</title><body>...</body></html>
```

If the contract expects `application/json` containing `orders`, status `200` means nothing. Likewise, an IdP/gateway HTML login page may appear at the end of auto-followed redirects. Inspect **redirect chains + Content-Type + schema + subject + origin reachability** before marking "tested."

### 6.5. Signals the Application Actually Processed the Request

A passing positive canary typically shows:

- JSON schema matching the route and seeded synthetic data;
- request ID appearing in both gateway **and origin** logs;
- app trace showing the intended handler/service ran (if telemetry exists);
- DB fixture read along the application path;
- response not served from a stale cache unrepresentative of the request;
- digest/build matching the target deployment.

Do not force APIs to leak internal build headers or traces to clients: use **restricted logs and telemetry** instead of exposing internals to the Internet. Without traces, lower confidence or record **`UNVERIFIED_ORIGIN`**.

### 6.6. Avoid Overbroad Status Checks

Never write:

```text
if status < 500:
    scan_valid = true
```

`403/404/429` and challenge `200`s all mask untested targets. Gate validity on **each operation's explicit oracle**, allowing specific statuses on negative authz checks only after positive controls pass.

## 7. Correlating ZAP History, WAF Events, and Origin Logs

### 7.1. No Single Log Source Is Enough

| Source | Answers | Cannot Prove Alone |
| --- | --- | --- |
| ZAP request/response history | What scanner sent, received, and when | Whether origin processed it |
| WAF event logs | Rule/action/edge request ID, block/challenge/allow | What business logic did |
| Gateway logs | Routing/identity/gateway status | DB access or object owner enforcement |
| App access logs/traces | Which handler/service ran, status/trace | Every packet hit edge cleanly |
| Database/test fixture audit | Object existence, state/side effects | Scanner/tool health |
| CI manifest | Commit, image digest, runner, plan, timestamps | Business oracle validity |

**Correlate across layers** and restrict access to raw logs containing sensitive data.

### 7.2. A Correlation Key Should Span Layers

In authorized labs/staging, CI can attach benign trace marker headers:

```http
GET /api/catalog HTTP/1.1
Host: orders.staging.example.test
X-Test-Run-ID: dast-ci-104
X-Test-Case-ID: catalog-positive-001
```

Where safely configurable, app/gateway/WAF logs record the **correlation ID** alongside trustworthy server-generated IDs; never trust client markers for **authorization decisions** or WAF bypasses. Never embed secrets or PII in headers. Some WAFs/gateways strip custom headers, so retain timestamps, network sources, and edge-generated IDs as backup correlation keys.

### 7.3. Trace Example for a Blocked Request

```text
ZAP:
  09:10:03.151 GET /api/orders/ORDER-A
  response 403 text/html
  test-case-id = orders-alice-positive

WAF:
  09:10:03.149 edge-event-8123
  action = BLOCK
  policy = automation-request-policy
  route = /api/orders/ORDER-A

Gateway:
  no matched forwarded request in correlated window

Origin application:
  no matched trace/handler invocation

Conclusion:
  EDGE_BLOCKED; business positive control NOT_EVALUATED
```

**Illustrative log.** Absence of origin logs alone could stem from log loss, sampling, or clock skew. Combining a WAF `BLOCK` action with zero gateway/origin traces yields higher confidence; always note telemetry limitations.

### 7.4. Trace Example Where WAF Allows Yet the App Denies

```text
ZAP:
  GET /api/orders/ORDER-A → 403 application/json

WAF:
  action = ALLOW

Gateway:
  routed to orders-api build D-104

App:
  authenticated principal = bob
  resource ORDER-A owned by alice
  authorization decision = DENY

Conclusion:
  ORIGIN_REACHED; correct negative BOLA control
  (only if Bob positive control and Alice ownership oracle valid)
```

Here, 403 is **not `WAF_BLOCKED`**; it is a potentially valid backend denial. A status-only classifier would confuse two opposite outcomes.

### 7.5. Clock Skew and Log Sampling

For reliable correlation:

- Sync clocks/timezones across systems, logging in UTC where possible.
- Log `test-case-id` and `run-id`, not just paths.
- Record request/response durations carefully, especially across retries.
- Know edge/origin sampling rates and log retention windows.
- Separate app 5xx overload errors from WAF policy blocks.
- Use system-generated trace IDs at trust boundaries.
- When logs are missing, downgrade confidence or mark **`UNATTRIBUTED_RESPONSE`** instead of guessing.

An edge request may be retried, cached, or fanned out across gateways; **one client request does not always equal one app handler invocation**.

### 7.6. Sensitive Data in Logs

Never write full `Authorization` headers, cookies, OAuth codes, PII-laden bodies, or sensitive payloads to broad-access dashboards. WAF logs can capture query strings and bodies too. Apply **schema-based redaction**, RBAC, retention limits, restricted evidence references, and sanitized PR summaries.

A client-controlled correlation marker **must never** bypass access controls or trigger allow rules merely by carrying a `"security-scan"` prefix.

## 8. Measuring Coverage Accurately When the WAF Blocks Traffic

### 8.1. Defining the Planned Target Unit

A URL in ZAP's Sites tree does not capture all behavior. Each evaluation unit should record:

```text
(environment, build, scheme/host/port,
 method, normalized route, API version,
 principal/role/tenant, fixture/workflow state,
 security hypothesis or check family)
```

For instance, `GET /api/orders/{id}` for Alice vs. Bob on the same object have **different security oracles**. `POST` and `GET` on the same path cannot collapse into one "tested URL."

### 8.2. Coverage Levels Must Never Be Mixed

| Level | Name | What Is Proven |
| --- | --- | --- |
| 0 | **PLANNED** | Case included in test plan |
| 1 | **DISCOVERED** | Route/object reference appeared in spec/UI/code |
| 2 | **ATTEMPTED** | Scanner/client actually sent the request |
| 3a | **EDGE_BLOCKED** | WAF blocked before origin |
| 3b | **EDGE_ALLOWED_OR_UNATTRIBUTED** | Edge likely forwarded; origin needs verification |
| 4 | **ORIGIN_REACHED** | Intended backend path received request |
| 5 | **VALID_BASELINE** | Health/auth/fixture/business oracle valid |
| 6 | **SECURITY_EVALUATED** | Check/hypothesis actually ran with evidence |

3a is a **blocked terminal branch**, not a step toward 4. Never count `EDGE_BLOCKED` toward "security evaluated" merely because the scanner received an HTTP response.

### 8.3. Example With 40 Targets

Suppose 40 target cases are planned. The scanner sends requests for 36:

- 22 blocked/challenged by WAF.
- 4 reached gateway yet failed route/identity/fixture setup.
- 10 have evidence reaching origin with valid baseline and security checks.
- 4 were never sent (scope/config/time).

```text
Planned:                     40
Attempted:                   36
Edge blocked/challenged:     22
Gateway/setup invalid:       4
Security evaluated:         10
Not attempted:               4
Raw HTTP messages:         1800
Raw high alerts:              0
```

Here, **security-evaluated coverage = 10/40 = 25%** per planned target unit. Never claim "100% endpoints scanned" based on 36 requests or 1,800 HTTP messages. And **never interpret 25% as "25% of the app is secure"**: it is the evaluated share of the plan, not eliminated risk.

### 8.4. Recommended Ratios

\[
\mathrm{AttemptRate}=\frac{N_{\mathrm{attempted}}}{N_{\mathrm{planned}}}
\]

\[
\mathrm{EdgeBlockRate}=\frac{N_{\mathrm{edgeBlocked}}}{N_{\mathrm{attempted}}}
\]

\[
\mathrm{ValidSecurityCoverage}=
\frac{N_{\mathrm{securityEvaluated}}}{N_{\mathrm{planned}}}.
\]

Using the example:

\[
\mathrm{AttemptRate}=36/40=90\%,
\quad \mathrm{EdgeBlockRate}=22/36\approx61{,}11\%,
\quad \mathrm{ValidSecurityCoverage}=10/40=25\%.
\]

State denominators and classify indeterminate cases; if `N_attempted=0`, `EdgeBlockRate` is **undefined**, not `0%`. A single case firing multiple HTTP messages must count once in the case-level denominator.

### 8.5. High Block Rate Does Not Automatically Mean Good or Bad WAF

A high edge block rate on **authorized scanner traffic** hurts DAST coverage. Yet in a **WAF enforcement test**, blocking unauthorized traffic can be the desired result. Judge WAF quality using its own test corpus and action oracle—including legitimate requests and authorized test scenarios—never from ZAP's block ratio alone.

### 8.6. Why 0 Alerts Cannot Measure False Negatives

A **detector false negative** requires a verified positive case evaluated under valid scanner conditions. When a WAF prevents a request from reaching the sink, classify that case **`NOT_EVALUATED`** in detector-quality benchmarks rather than FN; simultaneously, in **end-to-end release assurance**, it is a **coverage failure** that can leave the gate `INCOMPLETE`.

Only when the scanner runs validly against a known vulnerable case and misses it do you have evidence of an **FN** for that check. Separating these avoids blaming scanners unfairly while keeping operational gaps visible.

## 9. Two-Lane Approach: Evaluating the WAF vs. Evaluating the App

### 9.1. Two Questions Need Two Evidence Sets

A sound strategy for WAF-fronted systems uses two **system-owner-approved** lanes:

| Lane | Purpose | Traffic Path | Must Prove |
| --- | --- | --- | --- |
| **EDGE-PROTECTED** | Verify WAF/CDN protection and legitimate request flow | Scanner/test client → WAF → gateway/app | WAF actions/oracles match policy; legitimate traffic not misblocked |
| **ORIGIN-ISOLATED** | Evaluate business/API/code paths without edge masking | Test runner → **isolated** origin of exact artifact | Routes/roles/fixtures/sinks truly checked, with postflight |

The origin lane **is not a production WAF bypass**. It is a **separate test environment with restricted network egress, synthetic accounts/data, and explicit authorization**, running an equivalent artifact/config within documented limits.

### 9.2. Two-Lane Testing Diagram

```mermaid
flowchart TD
    S["Verified source + image digest D"] --> D["Deploy approved staging variants"]
    D --> E["Lane A: public-like WAF route"]
    D --> O["Lane B: isolated origin test route"]
    E --> W["WAF action/coverage baseline"]
    O --> P["App auth/fixture/business preflight"]
    P --> Q["Approved DAST security checks"]
    W --> R["Evidence aggregator"]
    Q --> R
    R --> G["Security quality gate"]
    G --> F["PASS / WARN / BLOCK / INCOMPLETE"]
```

Keep traffic paths and security checks for both lanes **independently traceable**. Never sum alerts across WAF and origin as if they were one homogeneous run.

### 9.3. What Does Lane A Test?

Lane A measures **how authorized legitimate requests traverse the edge**:

1. Benign health/business-oracle GET routes.
2. Auth/session canaries across exact roles and tenants.
3. Approved legitimate API flows reaching origin.
4. Edge actions matching policy across test cases **approved by the WAF owner**, without attempting evasion payloads.
5. WAF log correlation and false-positive tracking.
6. Rate, latency, and availability within the scan budget.

A valid finding in Lane A may be a **WAF false positive**: Alice's legitimate business request gets blocked. Resolve that by reviewing policy with the WAF owner—never ask clients to disguise traffic to slip past rules.

### 9.4. What Does Lane B Test?

Lane B measures **how the app enforces controls when requests validly reach origin**:

- Unit/integration security tests and authenticated DAST regressions.
- Scoped injection/input-validation checks on synthetic data.
- BOLA/IDOR checks across test accounts and owner fixtures.
- In-app session/auth boundary behavior.
- Deprecated API versions or legacy routes still reachable in test builds.
- Response encoding, headers, and business workflows matching the target.

Keep the **exact commit/artifact digest** of the release candidate and document differences that could alter results: removed WAF, gateway config, headers, auth, caches, network topology, or feature flags. If the origin lane omits a mandatory production security service, report **representativeness limitations** rather than calling it an identical production clone.

### 9.5. Should Scanners Be Allowlisted Through the WAF?

Only when **both the WAF owner and security owner approve** the purpose, scope, and duration. Preferred controls:

- **Staging-only rule adjustment** or named test policy configured by authorized owners.
- Scoped strictly by host, network path, test account, and specific testing window.
- Bounded rate/concurrency—never open the WAF to the public Internet.
- Change ticket, owner, audit logs, and automated/verified rollback.
- Never allow a client-supplied header to act as a **bypass credential**.
- Never allowlist unknown traffic sources or spoof origins to evade production controls.

If changing WAF policy is not permitted, keep Lane A testing current behavior and use an **isolated origin lab** or suitable source/integration tests; mark unreachable surfaces `NOT_TESTED`.

### 9.6. Does a WAF-Only Assessment Still Have Value?

Yes: it measures **edge enforcement for attempted requests** and client experience under policy. Yet it cannot prove the backend validates inputs or authorization properly. If the WAF blocks a harmful injection pattern, the backend still needs parameter binding and validation. If WAF policies differ across tenants, regions, or API hosts, the weak path can still be exposed; server-side defenses must stand independently.

### 9.7. When Lane B Is Not Possible

Where no isolated origin path or setup permission exists, state clearly:

```text
EDGE-PROTECTED lane: evaluated within approved scope
ORIGIN-ISOLATED lane: NOT_AVAILABLE / NOT_AUTHORIZED
Application DAST coverage: INCOMPLETE for WAF-blocked targets
Compensating evidence: SAST + unit/integration security tests
Residual uncertainty: runtime behavior behind edge not verified
Decision: policy owner review required
```

Never call alternative checks "DAST-equivalent" when valid runtime paths are absent, and never bypass production outside authorized testing.

## 10. Establishing Safe Scope When Investigating WAF Blocks

### 10.1. From Testing Permission to Test Plan

| Clause | Explicitly Recorded Example | When Missing |
| --- | --- | --- |
| Asset | Staging hostname, environment ID, image digest | Never guess and scan hosts |
| Identity | Alice/Bob synthetic accounts, roles/tenants | Never use real user credentials |
| Methods | GET and sandbox PATCH if approved | Never add DELETE/payment unilaterally |
| WAF owner | Edge policy/log owner | Never modify WAF rules yourself |
| Lane | Edge-protected and/or isolated-origin | Never hit production origin unapproved |
| Rate/concurrency | Capped per health/capacity | Never raise rate to bypass 429s |
| Data | Run-owned resettable dataset | Never test customer data |
| Stop conditions | Unexpected 429, 5xx/latency, WAF challenge, side effects | Stop to investigate |
| Evidence | Restricted raw; sanitized report | Never leak tokens in PRs |
| Window/rollback | Schedule, owner, policy revert steps | Never leave allowlists open-ended |

Approvals must come through a **trusted governance channel**, not a self-declared `approved=true` field inside an untrusted pull request YAML.

### 10.2. Discourage "WAF Evasion Tricks"

When blocked, rotating source IPs, spoofing browser fingerprints, crafting filter-evasion payloads, or hitting an unapproved origin IP **are not valid fixes**. They violate scope, break traceability, and risk system stability.

The proper workflow is:

1. Stop or throttle traffic exceeding policy.
2. Capture evidence of edge blocks and route coverage gaps.
3. Work with WAF/app owners to triage false positives or policy alignment.
4. Establish an approved staging lane or scoped temporary access.
5. Rerun on the exact artifact with preflight checks and logs.
6. Verify postflight/rollback and attach fresh results.

### 10.3. Limiting Impact on State-Changing APIs

Even when traffic passes the WAF, ZAP active scans can issue state-changing requests. Enforce:

- Run-owned synthetic data and identities.
- Separation of read-only routes from mutating write operations.
- Resettable/rollback DB/queue/mail sandboxes, never live payments.
- Avoiding non-idempotent endpoints without strict controls.
- Monitoring health/rates/errors and stopping on thresholds.
- Never replaying old state-changing requests from proxy history blindly.

WAF blocking **does not guarantee zero impact**: some requests may slip through to origin. Postflight verification remains mandatory even when "the WAF blocked most requests."

### 10.4. Scope Has Multiple Layers

A ZAP Context/Scope or Burp Scope helps testers **organize and bound tool actions**, yet does not replace network ACLs/firewalls, WAF policies, or legal authorization. Out-of-scope hosts/ports appearing via redirects/CDNs must be classified properly, never auto-promoted to active targets.

In Lane B, ensure the origin endpoint is **reachable solely from authorized test networks** and never exposed on public hostnames outside policy. When testing ends, close the route, revoke tokens/leases, and audit the config.

## 11. Configuring and Interpreting OWASP ZAP Purposefully

### 11.1. What Can ZAP Observe Here?

ZAP is an HTTP DAST tool. It can:

- import/discover routes per configuration;
- proxy traffic and record HTTP History;
- run passive checks on observed responses;
- send active requests per scan profile/authorization;
- generate alerts and reports.

Yet **importing OpenAPI does not mean ZAP reached business logic**. When the WAF returns `403/429` or HTML challenges, checks observe only edge responses—insufficient for evaluating XSS, injection, or BOLA at origin. Business authorization in particular requires team-designed identity/fixture oracles.

### 11.2. Recommended Configuration Order

1. Select the approved target, scope, and environment.
2. Pin ZAP engine, add-ons, and scan plan per organizational standards.
3. Verify host reachability and TLS from the runner.
4. Verify approved test accounts/sessions inside ZAP Context or harness.
5. Send benign traffic to routes carrying JSON business oracles.
6. Inspect ZAP History: **method/path/status/Content-Type/schema** and response origin.
7. Correlate WAF, gateway, and origin logs.
8. Only after positive preflight passes, run the **approved passive/active profile**.
9. Monitor 403/429/challenges and app health throughout the scan.
10. Produce reports including **coverage, statuses, and reasons**, not alerts alone.

ZAP menu paths and Automation Framework schemas vary by version. Commands/scripts are illustrative; verify against your pinned version before rollout.

### 11.3. Health Baseline Command With cURL

On an **authorized lab/staging test host**, run a safe baseline check:

```bash
# TARGET_BASE must be validated against the test system allowlist.
# Never pass arbitrary URLs supplied by untrusted PRs.
curl --silent --show-error --include --max-time 10 \
  --header "Accept: application/json" \
  --header "X-Test-Case-ID: baseline-health-001" \
  "$TARGET_BASE/health"
```

Look beyond `200`; inspect JSON/schema, environment, and response source. If the CDN caches `/health`, add an **authorized read-only business canary** to prove origin routing. Never add cache-busting hacks or disable WAF rules outside policy over a cached header.

### 11.4. Automation Framework Does Not Guarantee Validity

A command like:

```bash
# Illustrative: requires an existing owner-reviewed plan.
# Launcher syntax depends on actual ZAP image/installation.
zap.sh -cmd -autorun /zap/wrk/approved-zap-plan.yaml
```

shows only **how a pre-built plan is invoked in a real setup**. No plan file exists pre-made here, and the lesson does not ask learners to launch active tests immediately. Command success still fails to prove right origin, auth, fixtures, response origin, or full coverage. Pair it with an **independent validator**.

### 11.5. Never Mix Findings With Execution Errors in Reports

An explicit output breakdown:

```text
Execution:
  process_exit: 0
  scan_completed: true

Validity:
  target_build: VERIFIED
  origin_positive_canary: FAILED_EDGE_CHALLENGE
  auth_canary: NOT_EVALUATED
  planned_targets: 40
  security_evaluated: 10

Findings:
  high_alerts: 0
  medium_alerts: 2
  unreviewed_alerts: 2

Decision:
  INCOMPLETE — required DAST coverage not achieved
```

Parsers must never default **missing report = 0 alerts**. If file creation fails, schemas break, or ZAP crashes, emit `SCANNER_REPORT_INVALID`/`INCOMPLETE` and preserve diagnostics.

### 11.6. Can WAF Responses Generate False Alerts?

Yes. Scanners can:

- flag missing headers on a block page while origin responses include them;
- misread WAF HTML error text as an app injection signal;
- report XSS reflection on a challenge page unrelated to app routes;
- fingerprint edge technologies/versions rather than origin stacks;
- discover a real edge config flaw that reviewers mistakenly assign to the app.

Always **bind every alert to its response source** and security boundary. A WAF-page finding may still matter **to the WAF/edge team** if verified, yet should not be filed as a Spring Boot origin bug without source attribution.

### 11.7. What ZAP Cannot Infer Automatically

ZAP does not natively know:

- ownership relationships between Bob and Alice in the database;
- which roles/tenants may access `/api/orders/{id}`;
- which attachments are synthetic and safe to delete;
- how an edge 404 differs semantically from an app 404;
- whether every protected route passed a positive setup canary;
- whether a flaw was truly fixed on the **right build**.

These require **test contracts, telemetry, and human review**. Reliable DAST conclusions combine tool output with verified data, never raw scanner output alone.

## 12. Handling Authentication Across WAF, SSO, and Challenges

### 12.1. Never Skip Canaries Because "The Scanner Logs In Automatically"

Before testing protected routes, verify:

```text
GET /api/me
  Expected: 200 application/json
  subject = alice-test
  role = customer
  tenant = tenant-A

GET /api/orders/ORDER-A
  Expected: 200 application/json
  id = ORDER-A
  ownerId = alice-test
```

If ZAP sends auth headers yet gets an HTML challenge, **do not treat the session as valid**. A final `200` after redirects can still be a login page.

### 12.2. WAF and Identity Services Can Both Alter Flows

Flow:

```text
ZAP → WAF → SSO redirect/challenge → login page
                                    ↓
                         scanner auto-follow
                                    ↓
                             HTTP 200 HTML
```

The scanner may log "many 200 responses" while protected APIs went untouched. Separate **WAF challenges** from **identity authentication** via redirect chains and log correlation instead of applying a blanket status rule.

### 12.3. When Sessions Expire Mid-Run

A passing preflight at start does not guarantee valid tokens at the end. When later traffic shows `401/302`/login HTML:

- split runs into batches with mid-run canaries where appropriate;
- use owner-approved token refresh / re-auth;
- mark cases after auth failure as `PARTIAL`/`NOT_EVALUATED`;
- avoid blindly retrying payloads, especially mutating actions;
- keep valid findings gathered prior to expiry for triage.

If the WAF escalates challenges due to automation behavior, ask the WAF owner to review **test environment policy** rather than building challenge-evasion logic.

### 12.4. Separate Guest APIs and Protected APIs

Public catalog endpoints may pass cleanly while post-login orders are blocked. Report coverage by **route/role slice**:

| Group | Planned | Valid Evaluated | Conclusion |
| --- | ---: | ---: | --- |
| Public catalog | 12 | 12 | Results valid for executed checks |
| Authenticated orders | 16 | 0 | `AUTH_OR_EDGE_INCOMPLETE` |
| Admin API | 8 | 0 | `NOT_EVALUATED` |
| Deprecated v1 | 4 | 0 | `NOT_TESTED` |

Never claim "12/12 endpoints clean" when 40 cases were planned. Preserve both the aggregate report and per-slice breakdown.

## 13. Real-World APIs: OpenAPI, SPAs, Multi-Host, and Legacy Endpoints

### 13.1. OpenAPI Import Does Not Equal Coverage

Suppose OpenAPI defines:

```yaml
# Illustrative excerpt.
paths:
  /api/catalog:
    get: {}
  /api/orders/{id}:
    get: {}
    patch: {}
  /api/admin/reports:
    get: {}
```

ZAP reads the spec and populates routes, yet:

- authentication credentials may be missing or stale;
- path parameter `id` may lack a valid seeded fixture;
- `PATCH` needs a valid body, schema, and business state;
- admin operations may sit outside scan scope;
- WAF may block certain methods or paths;
- imports can miss GraphQL operations or undocumented routes.

Distinguish **`DISCOVERED_FROM_SPEC`**, **`REQUEST_ATTEMPTED`**, **`ORIGIN_REACHED`**, and **`SECURITY_EVALUATED`**. A route sitting in a spec without real requests is untested.

### 13.2. SPAs Can Mask Traffic Fluctuations

In a Single-Page Application:

- client-side routing updates the URL without issuing HTTP requests;
- API fetches fire only after login, clicks, or workflow state transitions;
- service workers/caches can answer offline;
- static frontend and API may sit on distinct hostnames;
- WAF policies for static assets often differ from API policies.

A scanner might crawl thousands of static URLs with nearly zero **authenticated API traffic**. Record real route/network requests, positive API oracles, and stack scope. Never equate a large Sites tree with deep coverage.

### 13.3. GraphQL and WebSockets

In GraphQL, diverse operations share `POST /graphql`; a WAF might permit the path yet block specific request bodies or all POSTs. One path never represents all queries, mutations, and field-level permissions.

For WebSockets, an HTTP handshake does not prove business messages or subscriptions succeeded. If the scanner lacks protocol support or the WAF blocks upgrades/sessions, mark **`TOOL_CAPABILITY_LIMIT`/`PROTOCOL_INCOMPLETE`** and use an authorized test client/harness.

### 13.4. API Versions and Shadow Routes

Consider:

```text
GET /api/v2/orders/{id}: current WAF policy
GET /api/v1/orders/{id}: deprecated route, different policy
orders-staging.example.test: WAF-enabled
legacy-orders-staging.example.test: separate gateway
```

Do not expand scans to legacy hostnames/routes unilaterally just because you know their names; verify inventory and permissions. A "v2 clean" report does not cover reachable v1 routes. If the WAF blocks v2 while exposing v1, investigate the **policy/inventory/attack-surface gap**; edge rules never replace server-side object authorization.

### 13.5. Multi-Origin and Caching

An edge may route across multiple origins or cache responses; one canary reaching origin A does not prove origin B was tested. Track:

- host/scheme/port;
- upstream service/build identity;
- gateway routing version;
- cache behavior and timestamps;
- API version/feature flags;
- principal/tenant;
- region when WAF policies vary geographically.

Never force apps to expose internals to clients; verify via trusted deployment logs and traces. If visibility is missing, report **`PARTIAL`/`UNKNOWN`** instead of guessing.

### 13.6. Reverse Proxies/WAFs With Custom Status Codes

A custom policy might rewrite `403` to `404` to hide resource existence or return a `200` notice page. Hence **regexes on status codes or HTML titles** provide only a preliminary signal. Separating edge from app requires **correlating WAF actions with origin evidence**; without it, label "suspected edge response" rather than asserting certainty.

## 14. Classifying Findings When ZAP Sees Edge Responses

### 14.1. Four States Never to Mix

| Concept | Example | Meaning |
| --- | --- | --- |
| **True application finding** | Bob reads ORDER-A on a verified route | Proven app/backend flaw |
| **Edge finding** | WAF misblocks legitimate traffic with verified impact | Edge policy/availability issue |
| **Scanner false positive** | Scanner flags reflection on WAF challenge with no XSS per oracle | Wrong detection hypothesis |
| **Test invalid / incomplete** | ZAP failed to enter app; auth/fixture/route failed | Insufficient test execution to score |

One run can contain **both** an edge finding and an application coverage gap. Do not throw out every alert from a partially blocked run; edge alerts may merit review. Just avoid labeling them "Spring Boot vulnerabilities" without confirming the response origin.

### 14.2. When Seeing XSS/Injection Alerts on a Block Page

Workflow:

1. Identify original request/response and rule match condition.
2. Determine whether the response was edge-generated or origin-generated.
3. Verify the hypothesis against output context, not a bare reflected string.
4. For edge issues, route to the WAF/CDN owner if genuine impact exists.
5. For origin issues, verify route, fixture, auth, and server handling.
6. If evidence is insufficient, mark `NEEDS_REVIEW`/`UNATTRIBUTED` rather than auto-FP.

Never assume every alert on a challenge page is false: genuine edge bugs exist. Simply assign the right **boundary and impact**.

### 14.3. Using False Positive and False Negative Accurately

- **FP:** scanner raised a hypothesis disproven by the oracle after a valid test.
- **FN:** scanner missed a positive case that ran validly within its supported scope.
- **`NOT_EVALUATED`:** WAF/SSO/network/fixture blocked the case from reaching the target.
- **`NOT_APPLICABLE`:** detector/protocol irrelevant to asset with architectural justification.
- **`UNRESOLVED`:** missing reviewer/evidence, unlabelled.

A source-level BOLA flaw blocked by the WAF is not automatically a ZAP FN; it is a **coverage gap** in the end-to-end DAST run. Reporting both separately improves scan planning instead of hiding risk.

### 14.4. Confidence and Severity Are Separate Axes

| Axis | Question |
| --- | --- |
| Confidence | Is there solid proof the WAF blocked vs. origin processed? |
| Security impact | If flawed, what data or action is exposed? |
| Exposure | Exploitable through the edge or only on isolated origin? |
| Compensating control | Which paths does the WAF currently block, and under what conditions can that change? |
| Residual risk | Does the backend remain vulnerable if edge policy changes or is legitimately bypassed? |
| Fix verification | Retested on exact fix build/policy and role/fixture? |

A BOLA flaw confirmed in an isolated origin lab can still carry substantial impact even if the WAF blocks some traffic today. Avoid claiming production edge exploitability without proof; **separate "backend flaw confirmed" from "edge exposure not established / mitigated on tested path."**

### 14.5. Remediation Is Not Just Adding Another WAF Rule

If the root cause is a missing owner check in `orders-api`:

- Primary fix: server-side principal + object authorization.
- Unit/integration tests: Alice/Bob same role, different owners.
- Runtime DAST regression: origin lane verifies fixed build.
- WAF regression: legitimate client paths pass; malicious patterns handled per authorized policy.
- Policy gate: track both evidence streams separately.

Never close an app finding merely because a new WAF rule blocks the test request; that is **edge mitigation**, not proof of backend root-cause remediation.

## 15. How Semgrep and CodeQL Supplement Testing When WAF Masks the App

### 15.1. SAST Does Not Traverse the WAF

**Semgrep** and **CodeQL** analyze source/IR/databases; they do not wait for HTTP requests to clear a WAF to detect code patterns and data flows. While DAST is blocked, SAST still supplies valuable evidence on:

- SQL statement concatenation and parameter binding;
- output encoding and template/HTML sinks;
- path traversal and unsafe file access;
- API controller/service paths missing clear guards;
- secret exposure within rules/query scope;
- SSRF input→HTTP client flows where supported by models.

Still, SAST cannot replace runtime/authorization oracles; **business state, roles, SSO, gateway/caches, and WAF policies** may sit outside its model.

### 15.2. Semgrep: Heuristic Findings Need Context Review

Suppose Semgrep flags:

```text
OrderController#getById
  → repository.findById(id)
  → response DTO
Potential missing object-level authorization
```

Reviewers inspect controllers, services, data layers, and policy filters for guards. If only role `customer` is checked without owner enforcement, the hypothesis warrants verification. If a service/repository guard enforces the right principal, the match may be an FP. Neither outcome depends on ZAP clearing the WAF.

### 15.3. CodeQL: Build/Extraction and Taint Paths

CodeQL traces source→sink paths across functions when queries and models fit. For Java/Spring, verify:

- exact source commit and build/extraction mode;
- database includes expected modules and source roots;
- query pack/version pinned or recorded explicitly;
- raw SARIF and analysis status preserved;
- source/sink/guard semantics reviewed.

If the database misses modules, report **`SAST_EXTRACTION_INCOMPLETE`**; never use "CodeQL 0 findings" to compensate for a WAF-blocked DAST run. Both tools have **distinct blind spots**, and a gap on one side never makes the other complete.

### 15.4. Mapping SAST Hypotheses to Runtime Test Plans

Pipelines can maintain a mapping table:

| SAST Hypothesis | Runtime Route to Test | Fixture / Oracle | WAF Status |
| --- | --- | --- | --- |
| SQL concat from `keyword` | `GET /api/catalog?keyword=...` | Valid catalog input reaches query | Edge blocked → DAST incomplete |
| Missing owner check | `GET /api/orders/{id}` | Alice A, Bob B same role; no cross-owner leak | Challenge → DAST incomplete |
| Unsafe file path | `GET /api/reports/{id}/download` | Synthetic file and allowed IDs | Method/route untested |
| Missing security header | Approved app page/API | Expected header in origin response | WAF page differs from origin |

This lets the security owner request **isolated origin regressions** rather than closing SAST alerts over a 0-alert ZAP run. Never turn every source finding into active attack probes automatically; enforce scope, safety, and ownership.

### 15.5. Cross-Tool Conclusions Must State Boundaries

An honest report:

```text
Semgrep: VALID on commit C, 2 candidate findings awaiting review
CodeQL: VALID on commit C, query pack Q, 1 candidate path
ZAP edge lane: COMPLETED, 22/36 attempted cases blocked
ZAP origin lane: NOT_EXECUTED / NOT_AUTHORIZED
Cross-tool conclusion:
  Application security hypotheses remain unverified by DAST;
  no clean bill of health can be issued for affected targets.
```

Never write "both SAST and DAST found no serious issues" if one side failed to reach assigned targets. Real fixes require **source patches + regressions on the exact build**, informed by WAF behavior.

## 16. Isolated Lab: Simulated WAF Returning 200 HTML Before Origin

### 16.1. Objectives and Boundaries

This lab demonstrates **two strictly local HTTP servers**:

- `127.0.0.1:3100`: **simulated** edge/WAF, not a commercial WAF.
- `127.0.0.1:3101`: **simulated** origin app with synthetic data and GET only.

Run exclusively on the learner's local lab machine. It demonstrates:

1. GET catalog through edge forwards to origin and returns JSON.
2. GET order through edge is intercepted with a **200 HTML challenge**.
3. GET order directly at the lab origin (local machine, authorized) returns business JSON.
4. A naive dashboard checking only HTTP 200 **falsely PASSes** the edge block.
5. Checking Content-Type/schema and request origin classifies outcomes accurately.

**Never use direct origin access as a technique to bypass a real system's WAF.** Here, both servers are local loopback mocks owned by the learner, and the origin path represents a **pre-authorized dedicated test lane**. In production organizations, create origin test lanes solely with approval and network isolation—never hunt for production origin IPs.

### 16.2. Lab Diagram

```mermaid
flowchart LR
    T["Test client on lab machine"] --> E["Mock edge 127.0.0.1:3100"]
    E -->|"/api/catalog"| O["Mock origin 127.0.0.1:3101"]
    E -->|"order route"| B["200 HTML challenge, no forward"]
    T -->|"separate lab lane"| O
    O --> A["JSON synthetic fixture"]
```

### 16.3. Standard-Library Node.js Server

In **the learner's lab workspace**, create `waf-origin-lab.mjs` using Node.js with ESM and global `fetch` (Node.js 18+). Authoring this lesson creates no lab files outside the assigned Markdown/YAML documents.

```javascript
import http from "node:http";

const HOST = "127.0.0.1";
const EDGE_PORT = 3100;
const ORIGIN_PORT = 3101;
const BUILD = "origin-lab-build-001";

function send(res, status, type, body, extra = {}) {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store",
    ...extra
  });
  res.end(body);
}

function json(res, status, value, extra = {}) {
  send(
    res, status, "application/json; charset=utf-8",
    JSON.stringify(value), extra
  );
}

// "Origin" only handles safe GET requests and has synthetic data.
const origin = http.createServer((req, res) => {
  const url = new URL(req.url, "http://" + HOST + ":" + ORIGIN_PORT);
  const caseId = req.headers["x-test-case-id"] || "missing-case-id";

  console.log("[origin] " + req.method + " " + url.pathname
    + " case=" + caseId);

  if (req.method !== "GET") {
    return json(res, 405, { error: "METHOD_NOT_ALLOWED" });
  }
  if (url.pathname === "/health") {
    return json(res, 200, { status: "ok", build: BUILD });
  }
  if (url.pathname === "/api/catalog") {
    return json(res, 200, {
      items: [{ id: "ITEM-1", label: "Synthetic pen" }],
      build: BUILD
    }, { "X-Lab-Origin": "true" });
  }
  if (url.pathname === "/api/orders/ORDER-A") {
    return json(res, 200, {
      id: "ORDER-A",
      ownerId: "alice-test",
      tenantId: "tenant-lab",
      build: BUILD
    }, { "X-Lab-Origin": "true" });
  }
  return json(res, 404, { error: "NOT_FOUND" });
});

// "Edge" represents a policy that chooses to challenge the order path.
// It does not inspect real attack payloads and is not security middleware.
const edge = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://" + HOST + ":" + EDGE_PORT);
  const caseId = req.headers["x-test-case-id"] || "missing-case-id";

  if (req.method !== "GET") {
    return json(res, 405, { error: "METHOD_NOT_ALLOWED" });
  }

  if (url.pathname.startsWith("/api/orders/")) {
    console.log("[edge] CHALLENGE " + url.pathname
      + " case=" + caseId + " (no origin forward)");
    const page = [
      "<!doctype html><html><head>",
      "<title>Lab browser verification</title>",
      "</head><body>Challenge page from lab edge</body></html>"
    ].join("");
    return send(res, 200, "text/html; charset=utf-8", page, {
      "X-Lab-Edge-Decision": "CHALLENGE"
    });
  }

  // Strict lab allowlist. Never proxy user-supplied arbitrary destinations.
  if (!["/health", "/api/catalog"].includes(url.pathname)) {
    return json(res, 404, { error: "NOT_IN_LAB_SCOPE" });
  }

  // Explicit fixed loopback origin, not a host derived from user input.
  try {
    const upstream = new URL("http://" + HOST + ":" + ORIGIN_PORT);
    upstream.pathname = url.pathname;
    upstream.search = url.search;
    console.log("[edge] ALLOW " + url.pathname
      + " case=" + caseId);
    const result = await fetch(upstream, {
      method: "GET",
      headers: { "X-Test-Case-ID": String(caseId) },
      redirect: "manual",
      signal: AbortSignal.timeout(3000)
    });
    const body = await result.text();
    const type = result.headers.get("content-type")
      || "application/octet-stream";
    return send(res, result.status, type, body, {
      "X-Lab-Edge-Decision": "ALLOW"
    });
  } catch {
    console.log("[edge] UPSTREAM_UNAVAILABLE case=" + caseId);
    return json(res, 503, { error: "UPSTREAM_UNAVAILABLE" });
  }
});

origin.listen(ORIGIN_PORT, HOST, () => {
  console.log("origin lab: http://" + HOST + ":" + ORIGIN_PORT);
  edge.listen(EDGE_PORT, HOST, () => {
    console.log("edge lab: http://" + HOST + ":" + EDGE_PORT);
  });
});
```

**Design notes:** contains no write endpoints, login, database, external callbacks, or real attack inspection. `X-Lab-Edge-Decision` and `X-Lab-Origin` merely aid observation in **this mock**; never rely on headers as ground truth in real environments since clients or proxies can manipulate them. Real systems require trusted WAF/gateway/origin logs and trace IDs.

### 16.4. Starting and Verifying Local Binding

```bash
node waf-origin-lab.mjs
```

The server prints two loopback addresses. If a port is busy, adjust constants and test URLs consistently. Never change `HOST` to `0.0.0.0` to expose it to a network; keep this strictly local.

### 16.5. First Command: Request Allowed Through Edge

```bash
curl --noproxy "*" --max-time 10 --include \
  -H "Accept: application/json" \
  -H "X-Test-Case-ID: catalog-positive" \
  http://127.0.0.1:3100/api/catalog
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Lab-Edge-Decision: ALLOW

{"items":[{"id":"ITEM-1","label":"Synthetic pen"}],"build":"origin-lab-build-001"}
```

The mock console logs both **edge ALLOW** and **origin GET /api/catalog** with the matching case ID. This is an **`origin-reached`** positive control for the simulated public route.

### 16.6. Second Command: 200 HTML from Edge

```bash
curl --noproxy "*" --max-time 10 --include \
  -H "Accept: application/json" \
  -H "X-Test-Case-ID: order-edge-challenge" \
  http://127.0.0.1:3100/api/orders/ORDER-A
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Lab-Edge-Decision: CHALLENGE

<!doctype html><html><head><title>Lab browser verification</title></head>...
```

Key observations:

- Status is still 200.
- Body is not JSON for `ORDER-A`.
- Edge console logs `CHALLENGE`.
- **Zero origin logs** appear for this case ID.
- A scanner checking status 200 alone is fooled; a proper checker flags **`EDGE_BLOCKED`/`NOT_EVALUATED`**.

### 16.7. Third Command: Origin Test Lane in the Lab

```bash
# Run exclusively against the loopback mock origin created by this lab.
curl --noproxy "*" --max-time 10 --include \
  -H "X-Test-Case-ID: order-origin-positive" \
  http://127.0.0.1:3101/api/orders/ORDER-A
```

Expected:

```json
{
  "id": "ORDER-A",
  "ownerId": "alice-test",
  "tenantId": "tenant-lab",
  "build": "origin-lab-build-001"
}
```

This is a **sandbox origin-positive oracle**, proving the route produces business JSON when bypassing the mock edge. It **does not test BOLA**, since this mock has no auth or ownership checks; it demonstrates separating **edge responses** from **app responses**.

### 16.8. Adding Node Assertions Instead of Eyeballing Output

In the lab workspace, create `edge-validity.test.mjs`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const EDGE = "http://127.0.0.1:3100";
const ORIGIN = "http://127.0.0.1:3101";

async function get(base, path, caseId) {
  return fetch(base + path, {
    headers: {
      Accept: "application/json",
      "X-Test-Case-ID": caseId
    },
    redirect: "manual"
  });
}

test("edge allows catalog with a valid business response", async () => {
  const response = await get(
    EDGE, "/api/catalog", "test-catalog-positive"
  );
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "", /application\/json/i
  );
  assert.equal(
    response.headers.get("x-lab-edge-decision"), "ALLOW"
  );
  const body = await response.json();
  assert.equal(body.build, "origin-lab-build-001");
  assert.equal(body.items[0].id, "ITEM-1");
});

test("edge challenge is not a valid order API response", async () => {
  const response = await get(
    EDGE, "/api/orders/ORDER-A", "test-order-edge"
  );
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "", /text\/html/i
  );
  assert.equal(
    response.headers.get("x-lab-edge-decision"), "CHALLENGE"
  );
  const body = await response.text();
  assert.match(body, /Lab browser verification/);
  // A test validity gate must mark this order case NOT_EVALUATED.
});

test("isolated origin lane produces business JSON", async () => {
  const response = await get(
    ORIGIN, "/api/orders/ORDER-A", "test-order-origin"
  );
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "", /application\/json/i
  );
  const body = await response.json();
  assert.equal(body.id, "ORDER-A");
  assert.equal(body.ownerId, "alice-test");
  assert.equal(body.build, "origin-lab-build-001");
});
```

Run in another terminal while the server is running:

```bash
node --test edge-validity.test.mjs
```

**All three assertions pass**, yet the second test confirms a **WAF challenge**, not a security pass on `ORDER-A`. Key lesson: a "PASSing" unit/E2E test can verify **you classified a blocked/failed condition properly**, without proving the backend is secure.

### 16.9. Using ZAP as a Passive Lab Proxy

If ZAP Desktop is installed with an active listener (e.g. `127.0.0.1:8080`), run:

```bash
# Loopback mock only.
curl --proxy http://127.0.0.1:8080 --noproxy "" \
  --max-time 10 --include \
  -H "X-Test-Case-ID: zap-edge-observation" \
  http://127.0.0.1:3100/api/orders/ORDER-A
```

Check **ZAP History** for the case marker and `200 HTML` response, comparing against edge/origin console logs. Do not enable active scan; observe only. If History is empty, check listener port, localhost proxy bypass settings, and filters—never claim you observed a request absent from History.

### 16.10. Cleaning Up the Lab

1. Stop the server and confirm no lab process remains.
2. Close the browser/proxy project or store under restricted access if raw traffic was saved.
3. Restore proxy settings and trust certificates if modified.
4. Record three distinct outcomes: `EDGE_ALLOWED_CATALOG`, `EDGE_CHALLENGED_ORDER`, `ORIGIN_REACHED_ORDER`.
5. Record **`application security check NOT_PERFORMED`** since the mock contains no auth or logic flaws.

Never copy the mock edge config into production. The lab teaches **response semantics and origin attribution**, not how to deploy a real WAF or evade edge policies.

### 16.11. Takeaways

| Request | Client Sees | Reached Origin? | Correct Classification |
| --- | --- | --- | --- |
| GET catalog through edge | 200 JSON | Yes, logged | `VALID_BASELINE` |
| GET order through edge | 200 HTML challenge | No | `EDGE_BLOCKED`/`NOT_EVALUATED` |
| GET order at lab origin | 200 JSON | Yes | `ORIGIN_REACHED` |

**Identical HTTP 200 statuses carry opposite meanings.** Transfer this skill to real ZAP setups by building **business response oracles + WAF/origin log correlation**, never by trying client tricks to turn an edge block into 200 JSON.

## 17. Integrating WAF Blockage Detection Into CI/CD Quality Gates

### 17.1. Gates Must Check "What Was Tested" Before "What Alerted"

A CI job might:

- build the right source;
- deploy the right artifact;
- exit ZAP with code 0;
- write JSON/HTML reports;
- have 0 high alerts.

Yet if 30/40 planned cases were blocked by the WAF, the gate must not PASS based on those five facts. Verify:

1. **Source/build identity** and observed deployment digest.
2. **Approved scope** and test plan/version.
3. **WAF/origin preflight** against expected oracles.
4. **Authentication/fixture readiness**.
5. **Coverage per target unit**, not raw request counts.
6. **Scanner execution/report integrity**.
7. **Findings, reviewer disposition, and residual risk**.
8. **Postflight health and cleanup**.

### 17.2. Sample DAG

```mermaid
flowchart TD
    C["Checkout verified source"] --> S["Semgrep / CodeQL source checks"]
    C --> B["Build immutable artifact"]
    B --> D["Deploy staging routes"]
    D --> H["Digest + health + fixture preflight"]
    H --> E["Edge lane: WAF canaries/actions"]
    H --> O["Origin lane: isolated app canaries"]
    E --> V["Edge evidence + coverage"]
    O --> P{"Origin security preflight valid?"}
    P -->|"No"| X["INCOMPLETE, skip active checks"]
    P -->|"Yes"| Z["Approved ZAP / API regression tests"]
    Z --> R["Postflight + raw report + app coverage"]
    R --> K["Cleanup / revoke test resources"]
    X --> K
    S --> G["Trusted policy gate"]
    V --> G
    K --> G
    G --> F["PASS / WARN / BLOCK / INCOMPLETE"]
```

Not every organization can operate both lanes. When an origin lane lacks authorization, report `NOT_AVAILABLE`/`INCOMPLETE` for mandatory checks instead of seeking bypasses. **Never treat WAF false positives as justification to weaken production WAF rules automatically.**

### 17.3. Job Contracts

| Job | Primary Input | Output Evidence | Errors to Classify |
| --- | --- | --- | --- |
| Build | Source SHA, lockfiles | Artifact digest, provenance | `ARTIFACT_MISSING` |
| SAST | Commit, rules/query packs | Raw findings, extraction/file coverage | `ANALYSIS_INCOMPLETE` |
| Deploy | Digest, environment ID | Observed serving digest | `BUILD_MISMATCH` |
| Seed/Auth | Dataset, test identities | Fixture/read and auth canaries | `FIXTURE`/`AUTH_INVALID` |
| Edge preflight | WAF route, approved cases | Action logs/correlation | `EDGE_BLOCKED`/`CHALLENGE` |
| Origin preflight | Isolated origin, business oracle | Reached handler/schema/fixture | `ORIGIN_UNREACHABLE` |
| ZAP | Approved plan, rate/time limits | Raw report, target coverage | `TIMEOUT`/`INVALID_REPORT` |
| Postflight | Run resources and baseline | Health/side effects, cleanup | `CLEANUP_FAILED` |
| Gate | All trusted job outcomes | Decision and reason codes | `EVIDENCE_INCOMPLETE` |

Every output must carry **run ID, timestamp, source/build identity, tool/config version**, and raw evidence reference. Never stitch "the latest run" of another job onto the current source commit.

### 17.4. Conceptual Plan YAML Model

```yaml
# Internal model ONLY, NOT a runnable native ZAP/CI config.
run_id: "DAST-CI-104"
source_commit: "<verified-full-sha>"
artifact_digest: "sha256:<verified-image>"
approved_scope_ref: "SCOPE-104"
test_data:
  owner_run_id: "DAST-CI-104"
  dataset: "orders-synthetic-104"
  schema_version: "fixture-v3"
lanes:
  edge:
    target_ref: "waf-protected-staging-host"
    allowed_actions: ["GET-read-only-canaries"]
    measure: ["waf_action", "legitimate_origin_reachability"]
  origin:
    target_ref: "isolated-origin-staging"
    allowed_actions: ["GET", "approved-fixture-PATCH"]
    requires: ["matching_digest", "health", "auth", "fixture"]
    security_checks: ["approved-ZAP-profile", "BOLA-regression"]
limits:
  request_rate: "<approved-limit>"
  concurrency: "<approved-limit>"
  stop_on_unexpected_429: true
  stop_on_health_degradation: true
reports:
  restricted_raw_store: "<rbac-protected-reference>"
  sanitized_summary: "<approved-output>"
gate:
  mandatory_case_coverage: "<owner-defined-policy>"
  fail_on_invalid_required_cases: true
  no_untrusted_policy_overrides: true
```

Replace placeholders with provenance-backed values; listing `target_ref` does not automatically establish network access. **Never paste this YAML into ZAP and claim a scan ran.** Implement dedicated runners/validators or translate into a version-matched Automation Framework plan tested in a sandbox.

### 17.5. Fail-Closed Evaluation Pseudocode

```text
collect every required outcome and trusted evidence reference

reasons = []
if unapproved_target_or_method:
    reasons += [SCOPE_VIOLATION]
if source_digest_does_not_match_deployment:
    reasons += [TARGET_BUILD_MISMATCH]
if edge_case_is_challenge_or_block:
    reasons += [EDGE_BLOCKED_CASES]
if origin_canary_or_auth_or_fixture_invalid:
    reasons += [APP_DAST_PRECONDITION_INVALID]
if scanner_failed_or_raw_report_missing:
    reasons += [SCANNER_REPORT_INVALID]
if mandatory_targets_not_security_evaluated:
    reasons += [REQUIRED_COVERAGE_INCOMPLETE]
if confirmed_risk_exceeds_threshold:
    reasons += [CONFIRMED_SECURITY_RISK]
if cleanup_failed:
    reasons += [CLEANUP_FAILED]

decision = trusted_policy_evaluate_all(reasons, reviewed_findings)
publish decision and all reasons with restricted evidence refs
```

**Not verbatim runnable code.** Real policies need **precedence rules**: scope violations or confirmed critical risks must never be masked by `INCOMPLETE`; missing mandatory evidence must never coerce to `PASS`. A PR setting `approved=true` carries zero authority.

### 17.6. Understandable Decision Matrix

| Runtime Test | WAF Status | Validity | Findings | Suggested Decision |
| --- | --- | --- | --- | --- |
| Origin checks complete | Edge actions match policy | `VALID` | None for executed checks | May PASS within scope |
| Origin checks complete | Edge blocks legitimate traffic | App `VALID`, edge issue | No app findings | `WARN`/`BLOCK` edge per policy |
| Origin unreachable due to WAF | `BLOCK`/`CHALLENGE` | App `INCOMPLETE` | 0 alerts | **`INCOMPLETE`**, not PASS |
| Origin checks complete | Any | `VALID` | Confirmed critical app flaw | **`BLOCK`** / approved exception |
| Auth token expires mid-run | Mixed | `PARTIAL` | Raw partial alerts | **`INCOMPLETE`**, triage alerts |
| Scanner process crashes | Unknown | `INVALID` | Report missing | **`INCOMPLETE`** |
| Unauthorized scope | Any | `INVALID` | With/without alerts | **`BLOCK`** and investigate |

"May PASS" always depends on security policy, mandatory routes, risk acceptances, and human review—no formula replaces release accountability.

### 17.7. Avoid Misplaced Metric Thresholds

A gate should never do:

```text
fail_if(high_alerts > 0)
pass_if(high_alerts == 0)
```

Place severity thresholds **after validity/coverage checks**, paired with reviewer disposition. "0 high" can be valid **within the executed checks**, without proving every vulnerability class was covered.

### 17.8. Cleanup Is Still Necessary Even When the WAF Blocks

Do not assume "zero requests hit the app" upon seeing many 403s: partial traffic may have forwarded. For potentially mutating fixtures/actions, inspect DB/queue/mail sandboxes, revoke test tokens, close isolated routes/temporary WAF rules, and verify postflight health. Run cleanup jobs even on failures/cancellations where supported, backed by **TTL sweepers/watchdogs** in case runners terminate abruptly.

## 18. Measuring WAF Policy Changes and Detector Quality Over Time

### 18.1. Group Metrics Properly

| Group | Metric | Denominator |
| --- | --- | --- |
| Traffic/edge | Edge block/challenge rate | Classified attempted cases/requests |
| Legitimate traffic | Legitimate origin reachability | Planned authorized positive controls |
| Application coverage | Security-evaluated target coverage | Planned target units |
| Scanner validity | Valid DAST runs | Scheduled/required DAST runs |
| Detector quality | TP/FP/FN/TN, precision, recall | Valid labeled corpus cases |
| Operations | p95 runtime, 429/5xx, retries | Runs/sessions under defined conditions |
| Risk response | Confirmed findings fixed/retested | Findings with owner/status |

Never confuse **WAF false-positive rate** (misblocking legitimate traffic) with **ZAP false-positive rate** (false security alerts). They share a name yet measure different systems and ground truths.

### 18.2. A/B Policy Comparisons Must Not Quietly Change the App

When comparing before/after a WAF change:

1. Keep the same artifact/build and fixtures whenever possible.
2. Pin test plan, scope, auth identities, and allowed traffic corpus.
3. Record edge policy version, rule changes, and time window.
4. Check canaries and origin reachability in both groups.
5. Measure false blocks on legitimate requests alongside policy enforcement.
6. Monitor side effects and health without raising scan rates beyond approval.
7. If the app also deployed a new version, log a **confounding variable** rather than attributing all differences to the WAF.

WAF policies can be dynamic/adaptive; when behavior depends on rate, time, or region, stratify results accordingly. Never treat a small A/B sample as absolute proof.

### 18.3. Hypothetical Comparison Table

| Metric Across 40 Planned Targets | WAF Policy P1 | WAF Policy P2 |
| --- | ---: | ---: |
| Attempted | 36 | 38 |
| Edge blocked | 22 | 8 |
| Valid origin security evaluations | 10 | 26 |
| Invalid auth/fixture/gateway | 4 | 4 |
| Not attempted | 4 | 2 |
| Raw high alerts | 0 | 2 |
| WAF legitimate false blocks | Unadjudicated | Unadjudicated |

P2 raised app coverage and surfaced alerts. Do not call P2 "less secure" because alerts rose; **the scanner likely finally reached vulnerable routes**. Conversely, lowering the WAF block rate is not automatically an improvement if dangerous traffic slipped through; evaluate policies against a dedicated corpus with approval.

### 18.4. Risk-Based Coverage

Beyond aggregate percentages, report coverage by:

- unauthenticated/public routes;
- authenticated customer routes;
- admin/support routes;
- API versions (v1/v2);
- read vs. write methods;
- injection vs. authorization vs. response security checks;
- high-impact data resources.

70% overall coverage while missing 100% of admin routes cannot be called "nearly done" if admin checks are mandatory. Maintain **per-slice counts and critical target gates**.

### 18.5. Scanner Rulepack Drift vs. WAF Drift

Two changes make alert counts fluctuate:

- **Detector drift:** ZAP add-on/ruleset/engine updates alter alerts on identical responses.
- **Exposure drift:** WAF/CDN/routing/auth changes alter which responses the scanner receives.

To diagnose shifts, archive **scanner version, scan plan digest, edge policy version, app digest, fixtures, and canary evidence**. Never compare daily dashboards stripped of context.

### 18.6. Never Discard Valid Partial DAST Data

If 10/40 cases ran validly and uncovered a serious finding, retain evidence and triage it. The run status stays **`INCOMPLETE`**, yet the observed finding may require **`BLOCK`/remediation**. Never discard alerts because the overall run was invalid, and never claim the other 39 cases were checked.

### 18.7. Reporting Quality Must Drive Action

Useful operational KPIs include **invalid run rate due to WAF/auth/fixtures** and **time to restore valid coverage**. Improve these through better environments, ownership, and canaries—never by filtering failed runs out of the denominator. Track history explicitly:

```text
Scheduled DAST runs: 50
Valid runs: 30
Partial due WAF challenge: 12
Invalid auth/fixture: 6
Scanner failures: 2
Valid-run ratio: 30/50 = 60%
```

Never claim "100% effective DAST" by cherry-picking the 30 green runs while 20 runs **failed to complete verification**.

## 19. Writing Reports That Do Not Mislead Decision-Makers

### 19.1. Open With Questions Answered vs. Unanswered

An accurate report states clearly:

> "During run DAST-CI-104 against the WAF-fronted hostname, ZAP sent requests for 36/40 planned target cases; 22 were edge-blocked/challenged before reaching origin, 4 failed preflight, and 10 received valid security evaluation. Zero high alerts were found within the evaluated subset. **There is insufficient evidence to conclude the remaining 30 target cases are secure**; required application DAST coverage is incomplete."

Avoid writing:

> "ZAP ran cleanly, 0 high alerts; staging is secure."

Readers care about **release readiness and residual risk**, making a "gaps and next actions" section far more valuable than bare alert counts.

### 19.2. Recommended Report Fields

```yaml
# INTERNAL REPORT TEMPLATE — not a ZAP-native export.
run_id: "DAST-CI-104"
kind: "DAST_WAF_INTERFERENCE_INVESTIGATION"
service: "orders-api"
environment: "isolated-staging"
source_commit: "<verified-full-sha>"
artifact_digest: "sha256:<verified>"
target_base_url_ref: "<approved-target-host-ref>"
waf_policy_version: "<captured-edge-policy-ref>"
scanner:
  name: "OWASP ZAP"
  version: "<captured-version>"
  add_on_bundle_ref: "<pinned-list>"
  scan_plan_ref: "<reviewed-plan>"
scope:
  approval_ref: "<trusted-approval-record>"
  approved_methods: ["GET", "explicitly-approved-PATCH"]
  active_testing: "<approved-or-not-performed>"
preflight:
  build_match: "PASS"
  health: "PASS"
  origin_positive_canary: "FAIL"
  auth_context: "NOT_EVALUATED"
  fixture: "NOT_EVALUATED"
coverage:
  planned_cases: 40
  attempted_cases: 36
  edge_blocked_or_challenged_cases: 22
  origin_or_setup_invalid_cases: 4
  security_evaluated_cases: 10
  not_attempted_cases: 4
execution:
  scanner_status: "COMPLETED"
  raw_high_alerts: 0
  raw_report_ref: "<restricted-evidence>"
analysis:
  validity: "PARTIAL"
  major_gap: "WAF or challenge prevented backend checks"
  code_review_required: true
postflight:
  app_health: "<actual-measurement>"
  cleanup: "<actual-status>"
policy:
  final_decision: "INCOMPLETE"
  reasons: ["EDGE_BLOCKED_CASES", "REQUIRED_COVERAGE_INCOMPLETE"]
  owner: "<security-and-platform-owner>"
  next_action: "approved isolated-origin or corrected staging test plan"
```

This is **a hypothetical record**; real fields (`source_commit`, digest, policy version, approvals, raw refs, health, cleanup) must come from actual measurements. Never treat example values as test proof, and never let `code_review_required` automatically replace security owner sign-off.

### 19.3. Summaries for Three Audiences

| Audience | Core Question | Highlighted Content |
| --- | --- | --- |
| Developer / app owner | Which backend routes/checks still lack verification? | Missing target matrix, fixture/auth/origin evidence |
| WAF / platform owner | Which legitimate test traffic did edge policy block and why? | WAF actions, correlation IDs, policy version, stop limits |
| Release / security owner | Is there sufficient release evidence? What risk remains? | Validity, coverage, confirmed findings, blocked critical cases, approvals |

Dumping 2,000 raw URLs/alerts is unactionable. Produce **sanitized summaries grouped by owner and reason**, keeping raw logs restricted.

### 19.4. Classifying Responses Into an Evidence Table

```text
case_id: orders-alice-positive
actor_ref: alice-ci-test (token redacted)
expected_business_oracle: 200 JSON owner=alice
observed_status: 200
observed_content_type: text/html
observed_body_summary: edge browser verification page
waf_event_ref: restricted://waf/edge-event-8123
gateway_trace: not observed
origin_trace: not observed
classification: EDGE_CHALLENGED
security_check_result: NOT_EVALUATED
next_step: review test-lane policy with WAF owner
```

`restricted://...` references are structural placeholders, not real URLs. In real setups, use role-restricted links and never drop raw tokens or PII into tickets.

### 19.5. Expressing Confidence Without Overclaiming

| Evidence | Appropriate Wording |
| --- | --- |
| WAF event `action=BLOCK`, matching request ID, no origin trace | "Strong evidence the request was blocked at the edge" |
| Only 403 HTML observed, no WAF logs available | "Suspected edge block; response origin unverified" |
| WAF `action=ALLOW`, gateway/app traces hit handler | "Request reached origin; check business oracle" |
| Missing app trace due to log sampling | "Origin reachability could not be fully verified" |
| Client gets 200 JSON matching fixture, yet caching may intervene | "Business oracle met at client; verify cache/origin path if hard-gated" |

Never upgrade "highly likely" to "proven" just to paint a report green. Confidence and severity are distinct: a coverage gap can carry **high confidence that a route went untested**, even while the severity of any underlying flaw remains unknown.

### 19.6. Short PR/Release Notice Template

> "DAST execution finished at the tool level yet **fails PASS criteria**: 22/36 target attempts were WAF-blocked/challenged, and only 10/40 planned security cases received valid evaluation. Protected APIs cannot be declared vulnerability-free. WAF owner to review staging test policy, app owner to prepare an isolated-origin regression lane, and security owner to review scope/gates before release."

This notice avoids printing payloads, tokens, or raw reports while clarifying **who acts next** and why extra checks are requested.

### 19.7. One Root Issue Can Span Two Workstreams

1. **WAF/test infrastructure:** establish an authorized test lane, reduce legitimate false blocks in staging if approved, and improve log correlation/health signals.
2. **Application assurance:** verify source findings, builds/fixtures/roles, and missing app security cases; remediate confirmed root causes.

Never close workstream 2 merely because workstream 1 finishes, or vice versa.

## 20. Incident Runbook When the WAF Blocks the Scanner

### 20.1. Early In-Run Detection

Trigger signals:

- `403/429` or HTML challenge rates exceed baseline;
- positive business canaries fail JSON/schema checks;
- WAF `BLOCK`/`CHALLENGE` events surge for the scanner run ID;
- origin access logs suddenly lack matching requests;
- scanner sends many requests while valid unique business routes barely grow;
- app health/latency degrades;
- alerts drop abruptly to 0 after a WAF policy or scanner plan edit.

Do not jump straight to declaring app bugs from triggers. Flag **`SUSPECTED_WAF_INTERFERENCE`**, gather minimal evidence, and inspect layers.

### 20.2. First Minutes: Limit Impact and Preserve Traces

1. Stop or pause **active requests** if thresholds or stop conditions trigger.
2. Record scanner process status, run ID, plan version, target URL, and timestamps.
3. Save raw reports/History to a restricted store per policy.
4. Confirm no background requests continue running.
5. Check app health, rates, `429/5xx`, and side effects.
6. Never tweak WAF rules or retry at high speed before diagnosing the cause.

Even when the WAF blocks most traffic, some `PATCH`/`POST` calls may still have hit origin. Postflight cleanup still applies.

### 20.3. Diagnosing Network and Application Layers

```mermaid
flowchart TD
    A["DAST has 0 alerts or anomalous traffic"] --> B{"Scan process/report valid?"}
    B -->|"No"| C["SCANNER_INVALID / diagnostics"]
    B -->|"Yes"| D{"Right host, build, and scope?"}
    D -->|"No"| E["TARGET_INVALID / stop"]
    D -->|"Yes"| F{"Positive canary matches schema/fixture?"}
    F -->|"Yes"| G["Correlate origin routes + coverage"]
    F -->|"No"| H{"Matching WAF block/challenge event?"}
    H -->|"Yes"| I["EDGE_BLOCKED / coordinate WAF owner"]
    H -->|"No"| J["Inspect gateway/auth/fixture/cache/TLS"]
    I --> K["Approved lane redesign / INCOMPLETE"]
    J --> K
    G --> L["Run only approved valid security cases"]
```

Investigate in strict order—**tool integrity → scope/build → positive oracle → response attribution → coverage**—avoiding changing multiple variables at once and losing root-cause traceability.

### 20.4. Coordinating With the WAF Owner

Information to share:

```text
Run ID and time window:
Approved hostname, methods, and scan mode:
Test identities/roles as safe references (no tokens):
Request IDs / WAF event refs:
Observed response status, content type, challenge/block:
Expected business oracle and positive control:
Rate/concurrency and app health observations:
Policy version/action and specific intended test traffic:
Requested review or isolated-staging configuration:
Rollback time and accountable approver:
```

Never ask to "turn off the WAF" or "allow all corporate IPs." Any staging rule adjustment must be **narrowly scoped, time-bound, monitored, audited, and rolled back** by the accountable owner.

### 20.5. Coordinating With the App Owner

The app owner confirms:

- which source commit/artifact digest is currently serving;
- which routes/operations exist with expected bodies/schemas;
- which test fixtures, roles, and tenants are valid;
- where app/gateway logs and trace IDs live;
- whether caches, SSO, or feature flags alter behavior;
- known app vulnerabilities or mandatory regression tests;
- whether an isolated origin lab with synthetic data can stand up.

If no origin environment is available, the security owner defines **assurance limitations** and relies on supplementary source/integration evidence—never building direct backdoors to production origin.

### 20.6. Separating Remediation Paths

| Cause | Permitted Fix | Must Re-Verify |
| --- | --- | --- |
| Staging WAF blocks legitimate canary | WAF owner reviews scoped test policy | Legitimate origin reachability + WAF security posture |
| CI runner outside network allowlist | Platform owner grants approved test path | Target/permission/correlation |
| ZAP loses auth session | Use authorized test identity/session, re-canary | Role/tenant/fixture |
| API route missing | Fix spec/target version or test plan | Route/path/origin logs |
| Fixture missing | Idempotently reseed in sandbox | Positive read-after-commit |
| Broken scanner plan | Fix rules/add-ons/config/report adapter | Scanner validity and evaluated cases |
| Vulnerable app backend | Fix server-side logic + regression | Source + runtime on exact build |
| Edge challenge breaks app coverage | Authorized isolated origin test lane | Business oracle and threat-model scope |

Each fix addresses **a distinct layer**. Never mark a vulnerability `FIXED` simply because the WAF let the scanner pass or the app returned extra HTTP messages.

### 20.7. Controlled Rerun

Before rerunning:

1. Freeze source commit, image digest, and scan plan version.
2. Verify policy/config changes are approved and rollback-ready.
3. Reset synthetic fixtures, test credentials, and network leases.
4. Rerun health + origin/reachability + auth/fixture positive canaries.
5. Check pass/fail criteria per target, method, and role.
6. Cap active rate/duration and watch WAF/app metrics.
7. Capture raw evidence, expected/actual states, and postflight status.
8. Compare against the previous run **by case ID**, not just alert counts.

If the WAF blocks again, halt per stop policy rather than tweaking the client until it "sneaks past" outside authorized processes.

### 20.8. Rollback and Cleanup

Every temporary staging WAF change requires:

- an explicit expiration time;
- named approver and rollback executor;
- before/after policy snapshots;
- verification the rule truly reverted;
- revocation of test routes/credentials;
- cleanup of fixtures and ephemeral resources;
- postflight checks on health, rate limits, and queue side effects.

If runners die unexpectedly, rely on **watchdogs/TTL sweepers** rather than trusting `finally` blocks. Never delete raw triage evidence prior to archiving per retention policy.

### 20.9. When to Escalate

Escalate to security/platform owners immediately when:

- real customer data or sensitive tokens appear in raw traffic/reports;
- testing touches unapproved hosts or tenants;
- an unexpected edge policy change drops protection for legitimate traffic;
- ZAP degrades app stability or triggers outages;
- a confirmed high-impact app finding passes a green release gate;
- a misconfigured backend origin becomes directly exposed outside the test zone.

Never post PII-containing evidence to public channels. Share only incident IDs and sanitized summaries, restricting raw evidence via RBAC.

### 20.10. Closing the Incident: Improvements Worth Keeping

A postmortem should record:

- which WAF conditions degraded DAST coverage;
- why preflight/gates failed to catch it early;
- which target units went untested;
- when source/edge/origin identities diverged;
- whether app flaws surfaced in subsequent isolated-origin runs;
- whether credentials and evidence stayed protected;
- which pipeline, WAF test policy, metric, and regression changes owners shipped;
- **proof** that updated runs classify `200 HTML` challenges as `NOT_EVALUATED`.

The goal is not blaming the WAF or scanner, but repairing the **evidence contract** between them.

## 21. Scenario Exercises with Answers

These exercises use **simulated environments and synthetic data**. Each asks you to separate **WAF responses**, **business oracles**, **coverage**, **authorization scope**, and **evidence-backed conclusions** without sending live requests to external hosts.

### Exercise 1 — ZAP 0 High Alerts, Every Route Returns 403

ZAP produces a valid report with 0 high alerts. Across 20 API cases, 18 receive `403 text/html` reading "Request blocked," WAF logs show `BLOCK`, and origin shows zero matching traces.

**Answer:** **`EDGE_BLOCKED`/`APP_DAST_INCOMPLETE`** for at least 18 cases. Zero high alerts prove nothing about origin safety. Check the remaining 2 cases, report coverage separately, and coordinate an approved test lane with the WAF owner. Never rotate source IPs or disguise requests to evade policy.

### Exercise 2 — 200 Yet It Is a CAPTCHA

ZAP calls `GET /api/orders/ORDER-A` and receives `200 text/html` titled "Verify you are human," whereas Alice's JSON order was expected.

**Answer:** **`CHALLENGE`/`NOT_EVALUATED`**, despite HTTP status 200. Inspect redirect chains, Content-Type/schema, and WAF events; fail the positive control. Run protected checks only after a valid preflight in an authorized lane.

### Exercise 3 — WAF Logs ALLOW, App Returns 403

Logged-in Bob reads ORDER-B cleanly. When Bob requests Alice's ORDER-A, WAF logs `ALLOW`, origin trace logs authorization `DENY`, and the app returns `403 application/json` leaking zero data.

**Answer:** **not a WAF block**. Provided Alice can still read ORDER-A, this can count as a **passing negative BOLA control** per contract. Record principal, fixture, and build rather than status alone.

### Exercise 4 — Bob Gets 403 on ORDER-A, Yet WAF Blocks Bob's Own ORDER-B

ZAP sees Bob `GET ORDER-A = 403` and declares object authorization passed. Yet Bob `GET ORDER-B` also returns 403, with WAF logging `BLOCK` on both.

**Answer:** **`AUTH`/`BUSINESS_COVERAGE_INCOMPLETE`**. Bob lacks a passing positive control; both 403s may be pure edge policy. Work with WAF/test owners to establish authorized route reachability and canaries before scoring BOLA.

### Exercise 5 — 429 From Scanning Too Fast

ZAP fires rapid requests per minute; the WAF returns 429 and app latency rises. A developer suggests raising concurrency and switching runner VMs.

**Answer:** **`STOP`/`REVIEW`** per scan budget. Log `RATE_LIMITED`/`PARTIAL`, inspect WAF/origin health and side effects, and seek approval before altering schedules/rates. Never switch origins to evade quotas. Retrying mutating operations blindly risks compounding side effects.

### Exercise 6 — Identical Response Body Across 60 URLs

ZAP reports crawling 60 paths all returning HTTP 200. Every body is identical: an HTML "Checking your browser" page.

**Answer:** 60 URL entries/200s do not mean 60 tested business routes. Classify **`CHALLENGED`** when backed by WAF logs/oracles; report 60 attempted vs. actual origin-reached separately. Without WAF logs, report **`SUSPECTED_CHALLENGE`/`UNATTRIBUTED`** without overstating certainty.

### Exercise 7 — New WAF Rule Makes Alerts Drop

Yesterday ZAP flagged 12 alerts; today zero alerts appear on the same app image, right after the WAF enabled a managed rule raising block rate from 5% to 80%.

**Answer:** Neither app remediation nor scanner improvement can be claimed. **Exposure/coverage drift** occurred from WAF policy. Compare per-case validity, logs, rulepacks, and builds; test on an authorized origin lane to measure app detection while separately testing WAF policy against its own corpus.

### Exercise 8 — OpenAPI Imports 100 Operations, 15 Reach Origin

ZAP's Sites tree lists 100 spec operations, yet origin logs show only 15 achieved valid baselines; others hit WAF blocks or missing auth.

**Answer:** 100 is **`DISCOVERED`**, not 100 security-evaluated. Build a planned-target matrix by method/route/version/role/fixture, separating blocked/auth-invalid items from truly evaluated checks. Never claim "100% DAST API coverage."

### Exercise 9 — Injection Found in Origin Lab While Edge WAF Blocks

On isolated staging with the exact build, a regression test confirms SQL string concatenation. On the WAF hostname, approved test probes are blocked at the edge.

**Answer:** **Backend flaw confirmed in tested origin environment**, **edge exposure not established for that path**; the WAF acts as a compensating control, not a substitute for a server-side fix. Implement parameter binding, retest the fixed build, and review WAF policy separately—never claim production exploitability without proof.

### Exercise 10 — Semgrep Finding Marked FP Because ZAP Stayed Silent

Semgrep flags a suspected missing authorization guard. ZAP returns zero alerts, yet the origin positive canary failed because the WAF blocked protected endpoints.

**Answer:** ZAP's result is **`NOT_EVALUATED`**, offering no refutation of the SAST hypothesis. Review the full call path, check CodeQL/models if applicable, and run Alice/Bob regression tests in an authorized sandbox. Mark FP only on disproving evidence, never because DAST failed to reach the route.

### Exercise 11 — 403 Observed While WAF Action Is ALLOW

WAF logs `ALLOW`, gateway traces the request, yet app auth middleware returns `401/403` due to an expired token.

**Answer:** **`AUTH_CONTEXT_INVALID`**, not `WAF_BLOCKED`. Fix test sessions/canaries per authority, mark protected cases `NOT_EVALUATED`, and rerun. Never weaken backend permissions or WAF rules just to force a 200.

### Exercise 12 — Coverage Rate Calculation

Plan has 50 target cases: 45 attempted, 30 edge blocked, 5 setup invalid, 10 security-evaluated, and 5 not attempted. Compute valid evaluated coverage and edge block rate over attempted.

**Answer:** valid coverage = `10/50 =` **20%**; edge block rate = `30/45 ≈` **66.67%**. Report denominators and the status of all 35 attempted yet unevaluated cases. Never describe 20% as "20% of the app is secure."

### Exercise 13 — No WAF Logs, Only 403 HTML

ZAP receives `403 HTML` resembling a WAF template, yet event logs are unavailable and origin logs are heavily sampled.

**Answer:** **`SUSPECTED_EDGE_RESPONSE`/`UNATTRIBUTED`**, lacking confidence to assert a definitive WAF block. Correlate timestamps/IDs, involve owners, and check response origin and competing causes. If origin reachability stays unverified, keep coverage **`INCOMPLETE`**.

### Exercise 14 — Active ZAP Scan Halted Mid-Run After Finding a Real Alert

ZAP evaluates 10/40 cases cleanly before challenges trigger a stop. Within those first 10 cases, a reviewer confirms a real finding.

**Answer:** **`PARTIAL`/`INCOMPLETE`** for the overall run, yet the **confirmed finding remains valid** and must be triaged. Never discard raw reports over incomplete jobs, and never claim all 40 cases passed. Clean up resources and plan a scoped rerun.

### Exercise 15 — Team Proposes `X-Skip-WAF: true` Header

A developer wants to add a client-controlled header telling the production WAF to bypass all rules so ZAP passes.

**Answer:** reject any **client-controlled bypass trigger** in production. When test access is needed, owners design a **staging-only scoped policy** with trust boundaries, approvals, TTLs, audits, and network restrictions—or an isolated origin lane. Never let PRs toggle skip flags.

### Exercise 16 — ZAP Allowed Past WAF, Test Credentials Unprepared

The WAF owner adjusts staging policy so the catalog API returns JSON, yet `/api/orders/{id}` still `302`s to `200` login HTML.

**Answer:** Edge interference dropped, yet **`AUTH_INVALID`** remains. Configure test sessions, roles/tenants, positive order fixtures, and origin traces; never treat a WAF policy adjustment as proof of protected DAST coverage.

### Exercise 17 — Both WAF and Backend Have Independent Flaws

Legitimate Alice `GET ORDER-A` is misblocked by the WAF. In the isolated origin lab, Bob reads ORDER-A without authorization.

**Answer:** **two independent issues**: WAF false-blocking legitimate traffic and backend BOLA. Both can coexist, needing distinct owners, fixes, and tests. Never excuse BOLA because the WAF blocks traffic; never weaken app auth guards to "fix" WAF false positives.

### Exercise 18 — Same Host, Different API Versions

The WAF blocks the scanner on `/api/v2/orders/{id}`, while deprecated `/api/v1/orders/{id}` remains reachable. Scope excludes v1.

**Answer:** mark **v1 `NOT_TESTED`/`OUT_OF_SCOPE`** per approval; never probe legacy routes unilaterally or guess whether they are safe or exploitable. Ask the asset owner to update API inventory and grant scope if needed, then verify server-side authorization across relevant versions.

### Exercise 19 — "Origin Test" Turns Out to Be Production Origin

A tester discovers an unapproved internal endpoint and plans to point ZAP directly at it to skip the WAF.

**Answer:** **do not execute**. The endpoint lacks authorization, crosses trust boundaries, and risks operational impact. Ask platform/security owners to provision an isolated test environment or formal access with synthetic data and network controls. Keep app DAST marked `INCOMPLETE` until an authorized path exists.

### Exercise 20 — Designing a Report and Coverage Restoration Plan

For an owned lab application, document:

```text
Service / app owner / WAF owner / security owner:
Approved target, host, methods, time and data policy:
Source commit / artifact digest / observed deployment:
WAF policy version / scanner version / scan plan digest:
Planned target matrix (route, method, role, fixture, check):
Edge canary / origin canary / auth / fixture preflight:
ZAP HTTP history request IDs and response schema:
WAF action events / gateway logs / origin traces:
Planned / attempted / blocked / invalid / evaluated counts:
False blocks for legitimate traffic with verified oracle:
SAST Semgrep/CodeQL findings and analysis validity:
Confirmed app findings vs WAF findings vs coverage gaps:
Approved remediation or isolated-origin test lane:
Rate/stop limits / postflight / cleanup:
Final quality gate and all reasons:
Owner, review and next verification:
```

**Completion criteria:** reviewers can prove **why a request was WAF-blocked**, which security checks **actually hit the app**, which routes **went untested**, and why a 0-alert report **cannot certify the entire application secure**—without disabling production WAFs or using evasion tricks.

## 22. Acceptance Checklist for DAST Testing Through a WAF

### A. Authorization and Test Scope

- [ ] Owner/approval secured for target host, APIs, methods, and scan mode?
- [ ] WAF/CDN owner, app owner, test/security owner, and change approver identified?
- [ ] Never targeting production origin IPs directly to evade WAF?
- [ ] Using strictly synthetic accounts, tokens, fixtures, and authorized environments?
- [ ] State-changing POST/PATCH/DELETE endpoints reviewed individually?
- [ ] Rate, concurrency, time budgets, stop conditions, and postflight defined?
- [ ] IdP/CDN/third-party hosts excluded from automatic active scanning?
- [ ] Any scoped WAF policy change carries approval, TTL, audit, and rollback?
- [ ] Client-controlled headers never act as "authorization bypasses"?
- [ ] Raw evidence restricted; sanitized summaries leak zero credentials?

### B. Source, Build, and Deployed Target

- [ ] Source commit / full SHA recorded from trusted provenance?
- [ ] Artifact/image digest taken from real build, not mutable tags alone?
- [ ] Serving origin replicas/gateways match the exact digest?
- [ ] Checked for mixed-version rollouts or routing to stale backends?
- [ ] Scanner runner uses exact scheme/host/port and API version?
- [ ] Test plan, scan config, ZAP version, and add-ons recorded?
- [ ] WAF/CDN policy version and scan window recorded?
- [ ] DNS, TLS, network, and certificate chains match test environment?
- [ ] Cached 200 `/health` never mistaken for all origin routes working?

### C. Preflight and Positive Controls

- [ ] App readiness and dependencies meet baseline?
- [ ] Synthetic fixtures match schema, committed and readable through app?
- [ ] Test accounts carry verified subject/role/tenant?
- [ ] Positive business canary returns right status, Content-Type, schema, and ID?
- [ ] Redirect chains checked; 200 login HTML never passed?
- [ ] 403 edge blocks distinguished from backend authorization denials?
- [ ] WAF allow/block/challenge actions backed by per-case evidence?
- [ ] Origin reachability verified via logs, traces, and oracles?
- [ ] Failed positive canary triggers active DAST NO-GO per policy?
- [ ] Mid-/post-run canaries check session or WAF/rate drift?

### D. ZAP/HTTP Observation and WAF Correlation

- [ ] Scanner HTTP History actually holds requests from the current run?
- [ ] Request IDs, timestamps, and test-case IDs recorded?
- [ ] Correlation across WAF events, gateway, and origin logs inspected?
- [ ] Response origin never guessed from HTTP status or a vendor header alone?
- [ ] `200 text/html` challenges classified, never scored as API success?
- [ ] `403/404/429/503` investigated by response source and context?
- [ ] Caching, retries, log sampling, and clock skew noted when origin traces lack matches?
- [ ] ZAP Sites/OpenAPI imports never counted as security-tested endpoints?
- [ ] Passive and active DAST separated by request side effects?
- [ ] Scanner errors/missing reports never converted into 0 alerts?

### E. Coverage and Application Assessment

- [ ] Planned targets specify method, normalized route, version, role, fixture, and check?
- [ ] `DISCOVERED`, `ATTEMPTED`, `EDGE_BLOCKED`, and `ORIGIN_REACHED` separated?
- [ ] `VALID_BASELINE` and `SECURITY_EVALUATED` tracked independently?
- [ ] Coverage denominator uses planned cases, not raw HTTP messages?
- [ ] Guest/customer/admin slices and API versions reported separately?
- [ ] Required protected cases never dropped from denominator?
- [ ] WAF-blocked cases marked `NOT_EVALUATED`, never auto-TN?
- [ ] Confirmed findings in valid subsets triaged even when overall run is partial?
- [ ] Per-case statuses and reasons documented for every untested target?
- [ ] Insufficient evidence yields `INCOMPLETE`/`UNKNOWN`, never `PASS`?

### F. Two-Lane Strategy and SAST

- [ ] WAF policy testing separated from application vulnerability testing?
- [ ] Edge lane measures legitimate reachability and WAF policy actions?
- [ ] Origin lane, if present, is **authorized isolated staging**?
- [ ] Origin lane runs exact artifact/build with synthetic data?
- [ ] Differences in WAF/gateway/cache/SSO between lanes documented?
- [ ] Isolated origin staging results never claimed as production edge exploitability?
- [ ] Semgrep ruleset/source coverage validated when used?
- [ ] CodeQL extraction/query packs/expected modules validated when used?
- [ ] SAST findings never closed solely due to WAF-blocked/0-alert ZAP runs?
- [ ] Root causes fixed in backend when source/fixtures confirm vulnerabilities?

### G. CI/CD Policy Gates and Postflight

- [ ] Gate inspects execution status, validity, coverage, findings, and cleanup?
- [ ] Target build mismatch or invalid auth/fixtures yield `NO-GO`/`INCOMPLETE`?
- [ ] WAF blocks on required targets mark app DAST incomplete?
- [ ] Scope violations or confirmed critical risks never overridden by PASS?
- [ ] Approved exceptions carry owner, authority, expiry, and audit trail?
- [ ] Untrusted PRs cannot alter gate thresholds, allowlists, or approvals?
- [ ] Rate, 429, 5xx, latency/queues, and stop policies monitored mid-scan?
- [ ] Side effects audited for potentially mutating requests?
- [ ] Test credentials revoked, fixtures cleaned, and WAF test policies rolled back?
- [ ] TTL/watchdog enforces cleanup if scanner runner dies/cancels?
- [ ] Reports and dashboards log reason codes and run/build/policy refs?
- [ ] Never state "application is secure" after testing only a valid subset?

## 23. Conclusion

**A WAF blocking a scanner so reports misrepresent the application surface illustrates the gap between a tool finishing cleanly and meaningful security testing.** The WAF may be enforcing policy properly—blocking bots, throttling load, issuing challenges, or stopping unapproved patterns. Yet a WAF-generated response **reveals nothing about how the backend handles inputs, sessions, or object authorization**. "ZAP 0 alerts" cannot certify an app vulnerability-free when requests never reach intended targets.

When facing anomalous results, verify in order: **authorization scope and build → health/fixture/auth positive controls → response Content-Type/schema → WAF action → gateway/origin traces → security check coverage**. Separate cases **discovered in specs**, **attempted**, **edge-blocked**, **origin-reached**, and **security-evaluated**. Use planned target units as denominators and mark shortfalls **`INCOMPLETE`/`NOT_EVALUATED`** instead of converting them into true negatives or safety claims.

Where authorized, adopt a **two-lane** model: the edge lane checks WAF behavior and false blocking; the **isolated origin staging** lane tests app security invariants unmasked by edge policies. Both lanes carry **distinct oracles, owners, logs, and authorization boundaries**. Never turn testing into production WAF evasion; every policy adjustment requires authorized approval, narrow scope, expiry, monitoring, and rollback.

**Semgrep and CodeQL** add source evidence when DAST lacks runtime coverage, without replacing auth or business oracles. **OWASP ZAP** checks HTTP behavior within runnable scope, yet cannot vouch for backend security if requests hit challenges. Quality CI/CD ties evidence together across **exact source/build, exact deployment, valid fixtures/sessions, traceable origin reachability, and fail-closed policy gates**.

The final practical lesson: **never measure application safety by scanner silence**—measure it by **valid security checks with verified scope, evidence, and explicit limits**. An honest report stating 30/40 cases remain untested tells the team what to do next far better than a misleading green checkmark.
