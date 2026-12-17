# DAST Finds Nothing Because the Crawler Only Reached the Login Page

A DevSecOps pipeline reports **"OWASP ZAP: 0 High, 0 Medium; scan completed"** after a few minutes. The CI dashboard turns green and the team prepares to deploy. However, opening the HTTP History shows nearly all traffic was just **GET /login**, **GET /assets/login.js**, failed **POST /login**, or **302 redirects back to /login**. Post-authentication APIs—which hold sensitive data and may harbor authorization flaws—**were never called by the crawler with a valid session**.

**Finding no vulnerabilities in this case does not prove the application is secure.** It is a **coverage gap** caused by the scanner never reaching authenticated crawl/execution. Before increasing active scanning intensity or adding payloads, find out why only login was observed, establish evidence-backed authenticated checks, and fix CI policy so it never auto-PASSes when private handlers were not exercised.

The lesson **"DAST Finds Nothing Because the Crawler Only Reached the Login Page"** belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. The module focuses on **distinguishing SAST from DAST; verifying vulnerabilities with Semgrep, CodeQL, OWASP ZAP, and CI/CD**. This lesson reconstructs **a simulated scenario** following an auditable incident investigation workflow, then designs remediation, regression tests, and quality gates.

**Learning Outcomes:** After this lesson, learners can:

1. Explain why **scan completed** and **0 alerts** do not equal **private API coverage**.
2. Analyze **302/303→login**, **401/403**, `Cookie`, `Set-Cookie`, CSRF, `Authorization`, session expiry, and redirects.
3. Inspect **ZAP Context, User, authentication method, verification, session management, and job user selection**.
4. Choose **Authentication Tester, Browser-Based/Client Script Authentication, Client Spider, OpenAPI import, and Automation Framework** matching the tool version.
5. Use **positive controls** and **negative controls** to verify login and authorization.
6. Measure **inventory/discovery/import/execution/validation** by route–method and role–tenant–owner–state.
7. Block **false-green CI** when session, scan health, or coverage falls short.
8. Supplement with **Semgrep/CodeQL** SAST on source when runtime coverage has gaps, without treating SAST as a substitute for DAST.
9. Write an **incident timeline, root-cause analysis, runbook, coverage report, and regression plan**.
10. Practice using test realms, fake data, and scopes approved by the system owner.

> **Safety Scope:** All **example.test** domains, accounts, token markers, metrics, and logs in this lesson are **simulated**. Scan only authorized staging/sandbox apps using fake tenant data, time/rate budgets, exclusions, and stop conditions. Never run active scans on production, third-party identity providers, or unauthorized endpoints. Configs/commands are reference material for learners to verify against their versions and run in authorized labs; **no scanners, live code, or network requests were executed while authoring this document**.

## 1. Simulated Context: Multi-Tenant Billing Portal

The development team maintains a frontend SPA and a Java/Spring REST API backend.

~~~text
Frontend: https://portal.example.test
Backend:  https://api.example.test
Test IdP: https://idp.example.test
Environment: isolated staging only

Test identities:
  viewer-A: tenant-A, role viewer
  editor-A: tenant-A, role editor
  viewer-B: tenant-B, role viewer
  admin-A:  tenant-A, role tenant-admin

Synthetic resources:
  invoice-A1 -> tenant-A, marker A_ONLY_TEST
  invoice-B1 -> tenant-B, marker B_ONLY_TEST
~~~

### 1.1. Assets and Permissions to Test

| Operation | Login Required? | Lab Test Requirement |
|---|---|---|
| GET /login | No | Public login page |
| POST /login | No before login | Create test session |
| GET /app | Yes | Post-login SPA shell |
| GET /api/v1/me | Yes | Identify user/tenant |
| GET /api/v1/invoices | Yes | Filter by tenant |
| GET /api/v1/invoices/{id} | Yes | Object-level authorization |
| PATCH /api/v1/invoices/{id} | Editor + ownership | Draft fixture only |
| POST /api/v1/exports | Role per policy | Sandbox export job |
| GET /api/v1/exports/{jobId} | Job owner | Export status |
| GET /api/v1/admin/audit | Tenant admin | Function-level access |

The coverage denominator must come from an **independent API inventory** such as OpenAPI, Spring route maps, gateways, and service owners. If the crawler only sees login, private operations **must not be dropped from the denominator**.

### 1.2. Architecture and Data Flow

~~~mermaid
flowchart LR
    CI["CI/CD runner"] --> ZAP["OWASP ZAP"]
    ZAP --> WEB["Billing SPA"]
    ZAP --> API["Java/Spring API"]
    WEB --> IDP["Test IdP"]
    WEB --> API
    API --> DB["Synthetic tenant database"]
    ZAP --> REP["DAST report"]
    SCM["Source code"] --> SAST["Semgrep/CodeQL"]
    SAST --> REP
    REP --> GATE["Independent policy gate"]
~~~

A scanner hitting `/login` without a session sees public assets, while `/app` and `/api/v1/invoices` are redirected or denied by middleware. Zero findings on the login page is entirely possible **even when private APIs contain vulnerabilities**.

## 2. First Signal: Clean Report Showing Only Login

### 2.1. Initial CI Output — Illustrative Numbers

~~~text
Job: dast-nightly
Target: https://portal.example.test
ZAP status: completed
Elapsed: 00:04:13
Requests: 138
Site tree nodes: 9
Alerts: high 0, medium 0, low 1
Security decision: PASS   <-- WRONG POLICY
~~~

### 2.2. Recorded HTTP Requests — Simulated Log

| Time | Request | Status | Signal |
|---|---|---|---|
| T+00:03 | GET / | 302 | Redirect to login |
| T+00:05 | GET /login | 200 | Public page |
| T+00:07 | GET /assets/login.js | 200 | Static JS |
| T+00:09 | POST /login | 401 | Login failed |
| T+00:12 | GET /app | 302 | Invalid session |
| T+00:16 | GET /api/v1/me | 401 | Identity unverified |
| T+00:18 | GET /api/v1/invoices | 302 | Redirected to login |
| T+00:22 | GET /login | 200 | Crawler loop |
| T+00:29 | GET /assets/login.css | 200 | Static CSS |
| T+04:12 | Scan ended | — | No protected handler evidence |

**The problem is not the alert count.** HTTP History lacks a single `/me` returning the right identity, lacks own-resource positive controls, and shows no API handler returning data for the test account. The scanner never reached the target area.

### 2.3. Five Triage Questions

1. **What target was supposed to be tested?** Is there an official inventory of private routes?
2. **Which requests did the crawler actually send?** Were they mostly `/login` and static assets?
3. **Was any identity actually verified?** Did `/me` return `viewer-A`/`tenant-A` or `401`?
4. **Which jobs ran?** Spider/passive/active, and was a user selected?
5. **Why did the gate PASS?** Was it based on exit code and 0 alerts, or coverage and security oracles?

Do not crank up active scanning just to produce findings; fix **reachability, authentication, and coverage verification** first.

## 3. Scan Completed Differs from Sufficient Scope Scanning

~~~mermaid
flowchart LR
    END["Automation job completed"] --> REPORT["Report generated"]
    REPORT --> ZERO["0 alerts"]
    ZERO --> FALSE["False inference: secure app"]
    END --> TRAFFIC["History/auth statistics"]
    TRAFFIC --> GAP["Login-only coverage gap"]
    GAP --> FIX["Fix context/login/crawler + CI policy"]
~~~

Five distinct concepts:

- **Tool health:** did the scanner run completely with the right version and config?
- **Discovery coverage:** how many route-methods did the crawler/importer observe?
- **Authenticated execution coverage:** how many operations reached handlers under a valid session?
- **Security validation coverage:** how many role/resource/state scenarios have expected/observed assertions?
- **Detection quality:** did appropriate checks run on valid requests and were findings triaged?

### 3.1. Quantitative Measurement Example

~~~text
In-scope operation inventory: 18
Crawler discovered/imported: 2
Authenticated operations exercised: 0
Authorization scenarios validated: 0 out of 24

Discovery coverage = 2 / 18 = 11.1%
Authenticated execution = 0 / 18 = 0%
Authorization validation = 0 / 24 = 0%
Alerts = 0
Verdict: AUTH_COVERAGE_GAP, NOT security PASS.
~~~

All numbers are synthetic. Separate **public** and **protected** denominators so assets and login pages never inflate private coverage.

### 3.2. Accurate Status Table

| Status | Meaning |
|---|---|
| INVENTORIED | Operation belongs to the in-scope catalog |
| DISCOVERED | Crawler/import identified the route-method |
| AUTH_FAILED | Request blocked before protected handler |
| EXERCISED | Valid request reached the right handler and identity |
| VALIDATED | Security assertion and evidence exist |
| EXCLUDED_BY_POLICY | Not permitted for scanning; alternative test exists |
| INCOMPLETE | Tool/auth/scan/report insufficient |
| NO_FINDING_IN_TESTED_SCOPE | Executed checks reported no issues within tested scope |

A `GET /me` returning 401 is **not authenticated execution**, though it can be an expected negative assertion in a separate anonymous test. Never classify every 401 as a vulnerability.

## 4. Collecting ZAP Evidence Instead of Reading Only Alert Counts

| Source | What to Observe | Common Mistake |
|---|---|---|
| Automation Framework logs | Job success/warnings, duration, timeouts | Job complete = authenticated |
| HTTP History | Methods, response status, Location, headers | Only counting requests |
| Sites tree | Branches, discovered URLs | Listed = audited |
| Context | Scope include/exclude, auth method | Regex accidentally excludes API |
| Users | Test user belongs to the right context? | User exists yet job does not select it |
| Authentication Tester | Can log in and detect session? | Looking only at HTTP 200 on `/login` |
| Authentication Statistics | loggedin/loggedout/unknown/noindicator per component | Bad indicator creates false confidence |
| Cookies/session | Domain/Path/SameSite/Secure, refresh | Browser login = ZAP login |
| API identity | `/me` shows right user/tenant and content type? | HTML login 200 faking API success |
| Browser/network | JS routes/SPA fetches, errors | Traditional spider enough for SPA |
| Scan plan | Spider/Client Spider/activeScan, user/scope | Crawler ran without audit |
| Report | SHA/config/run IDs and file timestamps | Mistaking stale report as current |

### 4.1. Minimum Evidence Bundle

~~~yaml
# Internal incident evidence model; NOT a native ZAP plan.
investigationId: "LOGIN-ONLY-DAST-DEMO"
targetBuild: "DEMO-SHA"
zapVersion: "RECORD_REAL_VERSION"
planHash: "RECORD_REAL_HASH"
scanId: "RECORD_REAL_SCAN_ID"
context: "billing-staging"
userConfigured: "viewer-A"
userUsedBySpider: "UNKNOWN"
authProbe:
  path: "/api/v1/me"
  expectedIdentity: "viewer-A / tenant-A"
  actualStatus: 401
discoveredProtectedOperations: 0
scanResult: "INCOMPLETE_AUTHENTICATED_COVERAGE"
evidenceRefs: ["restricted://scan-history", "restricted://auth-stats"]
~~~

Never store real session cookies, JWTs, or passwords in reports, chats, repositories, or build logs. Record header presence or identity results with redaction.

## 5. Building an Investigation Timeline: Symptoms, Hypotheses, Causes

### 5.1. Illustrative Timeline

| Time | Event | Evidence |
|---|---|---|
| 09:00 | Build changed login UI | Deploy SHA |
| 09:03 | Nightly DAST started | CI run |
| 09:04 | Crawler only saw `/login` | ZAP History |
| 09:05 | POST login returned 401 | Redacted trace |
| 09:08 | Gate passed based on 0 alerts | CI script |
| 09:23 | QA noticed `/invoices` wasn't called | Inventory diff |
| 09:32 | Manual login with test identity succeeded | Controlled browser |
| 09:44 | ZAP job lacked user selection or auth verification | Config/log review |
| 10:25 | Fixed auth config in test plan | Authentication Tester |
| 10:48 | `/me` and private handlers exercised | Test telemetry |
| 11:15 | Reran restricted DAST | New scan ID |
| 11:40 | CI gained auth/coverage gate | Reviewed policy |

**Not a real incident.** Hypothetical milestones and root causes teach investigative discipline: separating what was observed from what is being verified.

### 5.2. Hypotheses to Test Sequentially

~~~text
Target reachable?
  -> /login present?
  -> manual login on lab succeeds?
  -> ZAP itself obtains a session?
  -> session remains valid during crawl?
  -> job actually uses configured user?
  -> private route-method operations discovered?
  -> requests hit intended handler with valid body?
  -> active/passive checks applied as authorized?
  -> report belongs to expected build?
  -> business security oracles validated?
~~~

A redirect to `/login` might stem from a missing cookie, scope mismatch, route guard, WAF, expired token, or SSO mismatch; never jump straight to blaming the scanner or target.

## 6. Taxonomy of Login-Only Crawl Causes

| Category | Symptom | Discriminating Check |
|---|---|---|
| No auth config | Anonymous spider | Context auth/User |
| User defined, not selected in job | All requests anonymous | AF spider `user` parameter |
| Wrong test credentials | Login 401 | Authentication Tester |
| Multi-step/SSO flow | Login stalls mid-flow | Browser-based/Client Script |
| Dynamic CSRF token | Replayed login 403 | Token and session flow |
| Cookie Domain/Path/SameSite/Secure | Browser logs in, crawler loses session | Redacted Cookie/Set-Cookie |
| Token in localStorage | API Bearer header absent | Browser client JS/Authorization |
| Bad logged-in regex | False `loggedin` | Negative control logged-out page |
| Bad logged-out regex | Logout undetected | Exact response status |
| Refresh/token expired | Mid-scan 401 | Re-auth/lifetime telemetry |
| WAF/rate limit | 429/challenge page | Throttling/approved staging |
| MFA/CAPTCHA | Automation cannot complete | Test IdP and approved auth method |
| Wrong Context include/exclude | `/app`/API out of scope | Match regex per route |
| IdP redirect outside network | Auth incomplete | Approved IdP connectivity |
| Traditional crawler on SPA | Few JS routes | Client Spider/API import |
| Missing API schema | UI never calls rare endpoints | OpenAPI/route inventory |
| Feature flag/restricted role | Private menus hidden | Identity and flags |
| TLS/proxy routing error | HTTPS handshake fails | Cert/network logs |
| Test data unseeded | UI lacks detail links | Synthetic fixtures |
| Passive scan only | No active findings | Scan policy / approval |

**Not every case is an application security flaw.** Some stem from scanner configuration or environment gaps; others reflect the app correctly blocking anonymous requests per policy. Conclusions must rest on evidence.

## 7. Reading HTTP Redirects, 401s, and 200 Login HTML

### 7.1. Redirect Due to Missing Session

~~~http
GET /app HTTP/1.1
Host: portal.example.test
Accept: text/html
~~~

~~~http
HTTP/1.1 302 Found
Location: /login?next=%2Fapp
Cache-Control: no-store
~~~

If `/app` keeps redirecting, reaching the private SPA is unproven. Inspect session state and the redirect chain first.

### 7.2. API Returns 401

~~~http
GET /api/v1/invoices HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"AUTHENTICATION_REQUIRED"}
~~~

This is an **auth boundary**, not an executed invoice handler. Ten thousand requests receiving 401 do not equal ten thousand private security checks.

### 7.3. Login Page Returned as 200 at an API URL

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Sign in</title>...</html>
~~~

Relying solely on status 200 creates false-positive coverage. Check `Content-Type`, JSON schema, `/me` identity, and fixture markers. For GraphQL, HTTP 200 can even wrap **errors**.

### 7.4. 403 Is Not Always a Failure

Viewer-A getting 403/404 on tenant B's invoice can be the right outcome **if** viewer-A succeeds on A1, viewer-B succeeds on B1, the resource exists, and no data or side effects occur. If positive controls also return 401/403, the negative assertion is **invalid**.

## 8. Successful Browser Login Does Not Mean the ZAP Job Logged In

A manual browser manages cookies, `localStorage`, PKCE/nonce, SSO state, hidden CSRF inputs, and MFA prompts; a ZAP job relies on separate **Context/User/session handling**.

### 8.1. Three Valid Approaches by Context

1. **Context-based authentication:** ZAP knows the login method, user, session management, and verification; the job must select the user.
2. **Manual/header-based:** supply a test token with managed lifecycle/refresh and properly scoped secrets.
3. **Browser-based/Client Script:** execute JS, SSO, and multi-step login flows per supported tool/version.

Never bypass production MFA. Design a **test realm** or authorized manual-assisted scan when automation does not fit.

### 8.2. Must Select the User in the Job

ZAP's Automation Framework spider job has a **`user`** parameter. Defining a user in Context without attaching it to the job **is insufficient** to prove authenticated crawling. Verify spider, Client Spider, active scan, or requestor jobs according to mode and authorization.

## 9. Positive and Negative Controls for Authenticated Scans

| Check | Expected | Meaning |
|---|---|---|
| Login handshake | Fresh test session/token | Auth flow |
| GET /api/v1/me | JSON userId=viewer-A, tenant-A | Identity confirmed |
| GET own A1 | 200 + A_ONLY_TEST | Own handler reached |
| GET own B1 as viewer-B | 200 + B_ONLY_TEST | Resource B exists |
| GET B1 as viewer-A | 403/404, no B leaked | Cross-tenant denied |
| Mid-scan /me | Still viewer-A in tenant-A | Re-auth/session health |
| Expired token | Expected rejection | Negative auth control |
| Request without session | Expected denied | Anonymous boundary |

One **positive `/me`** is not enough to prove all role/tenant authorizations, yet it is the **minimum prerequisite** before claiming protected DAST execution succeeded.

### 9.1. Do Not Log Raw Test Tokens

JWTs and cookies are credentials. Even test tokens can trigger side effects; log **present, valid, identity marker, and expiry time** rather than raw values. Store request/response evidence under restricted ACLs.

## 10. Two Causes to Fix: Job Config and CI Policy

**Symptom:** DAST finds 0 issues in private areas.

**Verifiable proximate cause:** Spider did not select a user, failed to maintain a session, or used a crawler that missed the SPA/API.

**Systemic cause:** CI checked only **scan complete + zero High alerts**, lacking **auth smoke checks, route-method execution floors, and security oracle checks**.

~~~mermaid
flowchart TD
    U["User not selected or login broken"] --> L["Login-only crawl"]
    L --> NO["Private API not exercised"]
    NO --> ZERO["0 scanner alerts"]
    ZERO --> PASS["False-green release"]
    G["No auth/coverage gate"] --> PASS
    U --> FIX["Fix Context/User/session"]
    G --> POLICY["Fail-closed CI health+coverage gate"]
~~~

Fixing authentication **without fixing the CI gate** allows the issue to recur whenever tokens expire, login UI changes, proxy scope drifts, or the browser engine fails to launch.

## 11. ZAP Context: Technical Boundary for Targets, Login, and Users

A ZAP **Context** groups URL patterns, authentication, session management, verification, and users. When an API spans multiple domains or uses SSO, verify which URLs belong to the Context so the scanner manages auth properly.

### 11.1. Decisions When Defining a Context

- **Name:** `billing-staging`, with an owner and plan version.
- **URLs:** only the portal, API, and hosts authorized by the system owner.
- **Include regex:** matches exact staging scheme/host/port/path equivalent to production.
- **Exclude regex:** unapproved destructive/admin operations; avoid excluding root API paths.
- **Authentication method:** browser, client script, form/JSON/script/manual/OAuth2 per version and app.
- **Session management:** cookie/header/script, or autodetect when supported by add-ons.
- **Verification:** indicator and/or polling URL supporting positive/negative checks.
- **Users:** `viewer-A`, `viewer-B`, `editor-A`, or required test roles.
- **Scan jobs:** spider, Client Spider, requestor, import, and activeScan configured with the right user.

### 11.2. Bad Regex Can Exclude the Entire Target Area

| Include Pattern | Effect | Risk |
|---|---|---|
| `portal.example.test/login` only | Crawler stays on login | Misses `/app` and API |
| `portal.example.test` only | Covers SPA host | `api.example.test` may be out of scope |
| API host wrong scheme or port | Fails to match real URLs | Import/crawl never exercises API |
| Overbroad regex including prod IdP | Adds unauthorized targets | Scope violation |
| Exclude `/api/v1/.*` | Drops all APIs | Zero private findings |

Never use a wildcard regex matching **every hostname** as a quick fix for login failures; active scans could hit IdPs, redirects, and unauthorized third-party domains.

### 11.3. Diagnosing Specific URLs

~~~text
Check these URLs independently:
  https://portal.example.test/login
  https://portal.example.test/app
  https://api.example.test/api/v1/me
  https://api.example.test/api/v1/invoices
  https://idp.example.test/authorize    (login flow only, if approved)

For each, record:
  included in Context? yes/no
  allowed for crawling? yes/no
  allowed for active scanning? yes/no
  auth session should be attached? yes/no
  response and identity under expected test user
~~~

An IdP may be needed during the **login flow**, which does not make it a **crawl/audit target**. Separate **authentication dependencies** from **authorized scan targets**.

## 12. Hands-On Diagnostics: ZAP Authentication Tester

Per ZAP **Authentication Helper** documentation, **Authentication Tester** tests whether ZAP can log in automatically and establish session/verification for a site.

### 12.1. Safe Manual Workflow

1. Launch ZAP Desktop on an authorized lab machine.
2. Open **Authentication Tester** per your ZAP version's menu path.
3. Set login URL to **https://portal.example.test/login**.
4. Choose **Browser Based** (or Client Script if incompatible).
5. Supply **test credentials** from an authorized secret store—never paste them into docs.
6. Specify a working test browser; verify WebDriver/Firefox if headless.
7. Run the test and observe login steps, redirects, and session detection.
8. Check whether ZAP detects session management and verification methods.
9. Use **/api/v1/me** to verify the right user/tenant independently.
10. Test logout/expired sessions to verify unauthenticated indicators.
11. Export/save the context for the Automation Framework **after** login succeeds.
12. Run the verified context/user in a narrow scan rather than immediately enabling full-site active scanning.

**Caution:** Authentication Tester may **delete and recreate a Context with the same name** when configured this way. Never run it casually inside a ZAP session holding unbacked-up critical configurations; use a separate test project.

### 12.2. Authentication Tester PASS Criteria

| Component | PASS When |
|---|---|
| Login page reachable | ZAP browser loads the exact staging page |
| Username/password flow | Progresses cleanly through required steps |
| Session token/cookie | ZAP identifies and reuses it properly |
| Login verification | Positive/negative results are distinguishable |
| /me identity | `viewer-A`/`tenant-A` confirmed in ZAP session |
| Context scope | Protected portal and API fall within context |
| Retry/re-auth | Expired tokens detected with a handling path |
| No side effects | No real data created or quotas exceeded |

**Do not mark PASS just because ZAP clicked the Sign in button.** If login returns 200 yet `/me` stays 401, authentication is incomplete.

### 12.3. When Browser-Based Auth Misses Fields

Apps may put username on step one, password on step two, plus tenant dropdowns, hidden inputs, or consent screens. ZAP Browser-Based Authentication supports step definitions such as **AUTO_STEPS, CLICK, CUSTOM_FIELD, USERNAME, PASSWORD, TOTP_FIELD, WAIT** depending on add-on/version. If the flow remains incompatible, use **Client Script Authentication** with an authorized test account rather than trying to defeat CAPTCHAs or production MFA.

## 13. Authentication Verification: Detecting Logged-In vs. Logged-Out

A scanner may log in successfully and then lose its session 10 minutes later. If **verification** falsely reports "logged-in" due to a generic pattern, the crawler keeps hitting login pages unknowingly.

### 13.1. Choosing Discriminating Indicators

**Weak indicators:**

~~~text
HTML contains "Welcome"
HTTP status == 200
A cookie named session exists
URL does not contain /logout
~~~

Login pages or static HTML can contain "Welcome" and return HTTP 200; cookies can expire or belong to no valid user.

**Stronger indicators:**

~~~text
GET /api/v1/me
  when authenticated as viewer-A:
    200 application/json
    userId == viewer-A
    tenantId == tenant-A

  when logged out/expired:
    401 (or documented denial response)
    no protected identity data
~~~

When ZAP verification relies on **regex** or a **poll strategy**, pick a marker **present exclusively when logged in**. JSON identity on `/me` can be asserted by an **independent test harness** if regex cannot check multiple fields well.

### 13.2. Positive/Negative Verification Tests

| Input | Expected Indicator | Check |
|---|---|---|
| Authenticated viewer-A | loggedin | `/me` returns viewer-A |
| Anonymous | loggedout | `/me` denies |
| Expired token | loggedout | `/me` denies |
| Authenticated viewer-B | loggedin, identity B | `/me` B |
| HTML login returned as 200 | loggedout | Lacks identity marker |
| WAF challenge page | unknown/failure | Not mistaken for loggedin |
| Gateway 302 loop | failure | Stop/retry config |
| Temporary server 5xx | unknown/incomplete | Not treated as definite loggedout |

### 13.3. Polling Must Verify Session Propagation

Verification polling may periodically request a URL like **`/me`**. If the cookie's `Domain`/`Path` prevents sending it to the API host, polling fails even while the portal browser page appears logged in. Fix **session propagation/cross-origin auth** per architecture rather than loosening regex until it always claims "logged-in."

### 13.4. Do Not Force Specific Patterns If the App Lacks Them

If the app has no `/me` endpoint, use an approved **user-specific page** or test status endpoint. Better yet, add an **identity-safe diagnostic** in staging if policy allows, without exposing PII or creating production backdoors.

## 14. ZAP Authentication Statistics: Reading States Accurately

ZAP **Authentication Statistics** include states such as:

- **loggedin:** logged-in indicator matched.
- **loggedout:** logged-out indicator matched.
- **noindicator:** no indicator configured.
- **unknown:** neither logged-in nor logged-out indicator matched.
- **loggedinandout:** both matched; inspect regex.
- **noauth:** Context has no auth method.
- **nothtml/notsuccess:** response is non-HTML or unsuitable for indicator matching per component.

Statistics can be broken down by **component**, such as **spider, ascan, proxy, manual, auth**.

### 14.1. Accurate Interpretation

| Observation | Likely Meaning | Action |
|---|---|---|
| `spider.loggedout` rising | Crawler hitting login pages | Check re-auth and session |
| `ascan.loggedout` rising | Active scan running unauthenticated | Reject protected audit validity |
| `loggedin` only in `auth` component | Login worked initially | Check `spider`/`ascan` separately |
| `noindicator` almost everywhere | Verification unconfigured | Add reliable indicator |
| High `unknown` | Indicator does not match responses | Test logged-in/out evidence |
| `loggedinandout > 0` | Regex too broad or HTML contains both | Fix indicator |
| `noauth` | Context lacks auth | Configure auth method |
| `nothtml` on JSON API | Possibly valid JSON responses | Use `/me` harness, do not assume loggedout |

**Note:** Stats depend on **configured indicators and response types**, and do not constitute complete authorization/security assertions. Use them to spot anomalies and cross-check HTTP History, not to calculate "100% authenticated operations."

### 14.2. Simulated Stats Report

~~~text
Before:
  spider.loggedin: 0
  spider.loggedout: 67
  spider.unknown: 11
  ascan.loggedin: 0

After fixing auth and user selection:
  spider.loggedin: 104
  spider.loggedout: 3
  spider.unknown: 8
  ascan.loggedin: 60

Important:
  Need route-method matching and /me checks too.
  Stats alone do not prove all private endpoints exercised.
~~~

All numbers are simulated. Some stats may differ across versions/components; check actual available stats via ZAP Internal Statistics/API on the running version.

## 15. Choosing a Login Method by Application Type

| Flow Type | Potentially Suitable ZAP Approach | Points to Verify |
|---|---|---|
| Simple username/password form | Form-based or Browser Based | CSRF/session, field names |
| JSON login returning bearer | JSON-based / header session | Token extraction, refresh |
| Spring Security + cookie | Browser Based + cookie handling | Cookie Domain/Path/SameSite |
| Multi-step SPA/OIDC | Browser Based/Client Script | Redirect, PKCE, state, identity |
| SAML with test IdP | Client Script/Browser Based | IdP scope and browser compatibility |
| Multi-factor in test realm | Supported TOTP field if add-on/version fits | Never bypass production MFA |
| OAuth2 client credentials API | Protocol-appropriate API auth strategy/header | Scopes/audience/expiry |
| Test service API key | Header-based manual auth | Token rotation/secrets |
| Certificate/mTLS | Scanner/platform networking config | Client cert, TLS trust |
| CAPTCHA challenge | Manual-assisted/test realm strategy | Never try bypassing production |
| WebAuthn/passkey login | Depends on ZAP version/integration | Never assume support |
| Third-party external identity | Approved login dependency | Never audit IdP by default |

Exact capabilities vary by **ZAP core/add-ons**. General rule: **pick the least-privileged solution and verify with an identity oracle**, never equating manual login success with scanner login.

### 15.1. Avoid Pasting JWTs into Automation YAML

Secret stores or CI environment variables can inject credentials/tokens at runtime. Never commit passwords in configs; never print raw `Authorization` headers during debugging. A static manual header can expire mid-scan, causing "API visible at start of scan, only `/login` at the end."

### 15.2. Never Disable Production CSRF/SSO

To scan a staging API, create a **test realm, seeded account, dedicated login flow, or integration harness** authorized by policy; **never** strip MFA, weaken CSRF, or open production networks just to help a crawler go deeper. Security adjustments belong exclusively in owner-approved isolated test environments and must carry caveats when compared against production.

## 16. ZAP Automation Framework Example: Minimal Verification Config

The sample below uses keys documented by ZAP Automation Framework / Authentication Helper, yet **has not been executed**. Learners must verify syntax against their core/add-on versions, install browser drivers, supply test secrets, and confirm valid scope.

~~~yaml
# EXAMPLE ONLY. Run exclusively on authorized isolated staging.
# Substitute fake values through a CI secret manager; do not commit
# actual passwords, JWTs, test TOTP seeds, or raw session cookies.
env:
  contexts:
    - name: billing-staging
      urls:
        - https://portal.example.test
        - https://api.example.test
      includePaths:
        - "^https://portal[.]example[.]test/.*"
        - "^https://api[.]example[.]test/api/v1/.*"
      excludePaths:
        - "^https://api[.]example[.]test/api/v1/payments/.*"
        - "^https://api[.]example[.]test/api/v1/admin/destructive/.*"
      authentication:
        method: browser
        parameters:
          loginPageUrl: https://portal.example.test/login
          browserId: firefox-headless
        verification:
          method: autodetect
      sessionManagement:
        method: autodetect
      users:
        - name: viewer-A
          credentials:
            username: "INJECT_TEST_USERNAME_FROM_SECRET_STORE"
            password: "INJECT_TEST_PASSWORD_FROM_SECRET_STORE"
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true

jobs:
  - type: spider
    parameters:
      context: billing-staging
      user: viewer-A
      url: https://portal.example.test/app
      maxDuration: 3
  - type: spiderClient
    parameters:
      context: billing-staging
      user: viewer-A
      url: https://portal.example.test/app
      maxDuration: 4
      numberOfBrowsers: 1
      browserId: firefox-headless
~~~

### 16.1. What to Understand Before Running

- **urls/includePaths/excludePaths:** only authorized hosts and paths. **Login IdP** may need traversal during authentication without being added as an active target.
- **authentication.method: browser:** per Authentication Helper, requires a runnable browser and valid test credentials.
- **verification.method: autodetect:** an add-on option; verify with logged-in/out controls rather than assuming the indicator is always right.
- **sessionManagement.method: autodetect:** requires the right add-on; custom apps may need explicit cookie/header/script configs.
- **users.name:** reused in spider/Client Spider; a mismatch causes the job to miss the intended identity.
- **spider:** traditional crawler, fast on HTML links, less effective on SPA JS.
- **spiderClient:** Client Spider for modern web apps; requires the corresponding add-on.
- **maxDuration:** units per job docs (minutes), does not guarantee full coverage.
- **parameters.failOnError:** framework errors should fail; an **external auth/coverage gate** is still required.
- **No activeScan job:** intentional so **discovery/login is fixed first** without generating active payloads.

### 16.2. Adjustments Needed for a Real Environment

- Replace fake URLs/users with authorized sandbox addresses and inject secrets securely.
- Verify redirect domains, cross-domain auth, session sharing, and API CORS.
- Verify Context regexes match `/login`, `/app`, and `/api/v1/me`.
- Check **ZAP version/add-ons** support `spiderClient` and browser auth.
- Verify test browser driver and resource limits.
- Keep **active scan** as a separate job triggered only after approval and coverage smoke checks.
- Add **API inventory import** when UI clicks cannot discover all operations.
- Add explicit **status verification** if autodetect fails to match.
- Save and parse **actual job results** and protect logs.

### 16.3. Never Accept Self-Reported "PASS" Without a User

A plan defining `context`/`users` without passing **`user`** to the spider can still crawl anonymously. **Verify results through traffic and `/me`**, not by configuration appearances alone.

## 17. Test Auth Before Expanding Crawl Scope

Raise safety levels step by step:

1. **Step 0 — Zero active payloads:** use manual browser/Authentication Tester to verify login.
2. **Step 1 — Identity smoke:** call `/me` alone with the scanner context user, checking user/tenant.
3. **Step 2 — Own-positive:** GET `invoice-A1` as `viewer-A`, GET `B1` as `viewer-B`.
4. **Step 3 — Authenticated discovery:** spider/Client Spider on `/app`, listing route-methods.
5. **Step 4 — API import:** add in-scope OpenAPI operations.
6. **Step 5 — Safe negative authz:** verify A→B1 is denied without leaking data.
7. **Step 6 — Approved bounded audit:** if authorized, enable active scan with excludes, rate caps, and watchdogs.
8. **Step 7 — CI regression:** enforce equivalent checks across the right build/role matrix.

**If any step lacks passing evidence, stop and tag `INCOMPLETE`/`COVERAGE_GAP`.** Never "jump" straight from `/login` 200 to a full active scan.

### 17.1. Diagnostic Output Sample

~~~text
Auth smoke status: FAIL
Identity /me: HTTP 401
Authenticated protected operations: 0
Source of failure: ZAP user not selected in spider job
Action: fix user selection, rerun auth only
Active audit: NOT_RUN
Security verdict: INCOMPLETE_AUTH_COVERAGE
~~~

These fields use an internal format, not verbatim ZAP console output.

## 18. Traditional Spider, Client Spider, and SPAs: Choosing the Right Crawler

For SPAs, the traditional spider reads HTML anchor links yet **does not fully execute JS navigation**. Current ZAP docs describe **Client Spider** as the improved choice for exploring modern web apps and note **AJAX Spider is no longer the default recommendation for modern web apps**.

| Crawler | Purpose | Still Missing |
|---|---|---|
| Traditional spider | Fast HTML link/form discovery | Dynamic JS routes |
| Client Spider | Executes client/browser interactions for modern routes | Role/state/complex flows |
| Legacy AJAX Spider | AJAX-based crawler, still used in some setups | Docs now favor Client Spider |
| Manual proxy browsing | Captures traffic from tester-driven flows | Does not explore unvisited areas |
| OpenAPI import | Adds API routes/methods from spec | Does not prove valid requests |
| Recorded/captured traffic | Seeds executed operations | Misses features/roles absent from HAR |

### 18.1. Client Spider Still Needs Valid Login

Switching to Client Spider **does not fix broken auth**. If user/verification is wrong, the browser merely clicks login links and never reaches the API. Run the **`/me` identity smoke** first, then browser crawling.

### 18.2. SPAs Can Hide Endpoints Behind Feature Flags and Data

A frontend route `/invoices` may not render if the test account owns no invoices; admin menus appear only for admins; export/download links appear only once jobs finish. Use **fake fixtures**, separate role scans, and API inventories—not just deeper crawl depth.

## 19. Supplementing with OpenAPI: Discovering Operations Without UI Clicks

The ZAP OpenAPI add-on can **import API definitions** or run the Automation Framework **`openapi` job**, using `apiFile`/`apiUrl`, `context`, `user`, and `targetUrl` per documentation.

~~~yaml
# Supplemental job fragment, not a complete plan.
# Use only an OpenAPI file from the authorized sandbox build.
jobs:
  - type: openapi
    parameters:
      apiFile: "api/billing-openapi.yaml"
      context: billing-staging
      user: viewer-A
      targetUrl: "https://api.example.test"
~~~

**This YAML is a fragment; do not add a second top-level `jobs` key when merging into the plan above.** Add the job inside the **same `jobs` array** at the appropriate position.

### 19.1. Importing Does Not Solve Login

A schema may list 18 operations, yet if the API returns 401 on every call, **import/discovery coverage** can read 100% while **authenticated execution** remains 0%. You still need the right user/auth context, valid headers/bodies/preconditions, and own-positive controls.

### 19.2. OpenAPI May Contain Production Server URLs

Import only after inspecting **`servers`/base URLs**; override `targetUrl` to the authorized sandbox per add-on support. Never inadvertently generate requests to production or third-party endpoints. Enforce external scope/network allowlists if required by the environment.

### 19.3. A Metric Worth Distinguishing

ZAP tracks **`openapi.urls.added`**, which counts only URLs added during import. It is **not** the number of successfully executed handlers, authenticated requests, or tested vulnerabilities.

## 20. Avoid the Mistake "Cookies Present Equals Logged In"

Cookies can be issued before login to hold CSRF tokens or pre-auth sessions. Checking simply `Cookie header present = authenticated` easily misleads pipelines.

### 20.1. Relevant Cookie Attributes

| Attribute | Why Check |
|---|---|
| Domain | Is the cookie sent from `portal` to `api.example.test`? |
| Path | Is the cookie scoped to `/app` instead of `/api`? |
| Secure | Sent only over HTTPS per policy |
| SameSite | Affects cross-site browser requests |
| HttpOnly | JS cannot read cookie (not an auth error) |
| Expires/Max-Age | Session may expire mid-scan |
| Rotation | Session ID changes after login/refresh |
| Cookie jar separation | User A/B sessions may mix |
| Redirect Set-Cookie | Cookie preserved across SSO chain? |

**Cross-origin differs from cross-site.** Portal and API can be different origins while remaining same-site; SameSite policies, CORS, and `fetch` credentials all affect request behavior depending on architecture. However, **CORS does not replace server-side authentication**, and a browser CORS block does not prove the backend ignored the request.

### 20.2. Authorization Headers in SPAs

SPAs may store access tokens in memory and inject **`Authorization: Bearer ...`** via a fetch interceptor. A traditional spider sending bare GETs **does not replay JS token forwarding**. Browser-based scans, header auth configs, or API client harnesses may be required. Never write raw bearers into Automation YAML.

### 20.3. Do Not Mix Users A and B in One Scan Context

Changing credentials while retaining an old cookie jar or HAR can trick a scan into thinking it is `viewer-B` while `/me` still shows `viewer-A`. Always verify identity, isolate contexts/sessions as needed, and record the **run → user → tenant → auth method** mapping.

## 21. Remeasuring Outcomes: Discovered, Exercised, and Validated

For before/after comparison, build a **canonical inventory** from service owners, versioned OpenAPI specs, and deployed route maps. For REST:

\[
\operatorname{OperationKey}=(service,apiVersion,method,routeTemplate)
\]

`GET /invoices/{id}` and `PATCH /invoices/{id}` are two operations. `GET /invoices/123` and `/invoices/456` are **one route-method**, though resource ownership requires separate tests.

### 21.1. Simulated Before–After Table

| Metric | Before Auth Fix | After Auth/Crawl Fix | Interpretation |
|---|---:|---:|---|
| In-scope REST operations | 18 | 18 | Fixed denominator |
| Discovered/imported | 2 | 16 | 11.1% → 88.9% |
| Authenticated/exercised | 0 | 13 | 0% → 72.2% |
| Operations with security oracle | 0 | 9 | 0% → 50% |
| Required authz scenarios | 24 | 24 | Separate denominator |
| Authz scenarios validated | 0 | 14 | 0% → 58.3% |
| Scanner alerts | 0 | 4 | Does not mean code degraded |
| High-risk missing scenarios | 8 | 3 | Remaining gaps to address |

### 21.2. Formulas

\[
C_{\text{discovery}}=\frac{|D\cap I|}{|I|},\qquad
C_{\text{execution}}=\frac{|E\cap I|}{|I|}
\]

\[
C_{\text{scenario validation}}=\frac{|V\cap S|}{|S|}
\]

Where **I** = in-scope operation inventory, **D** = imported/discovered, **E** = reached handler with valid preconditions and identity, **S** = required security scenarios, and **V** = validated assertions.

### 21.3. Alerts Increasing After Fixing Login Is Normal

Findings rising from 0 to 4 **does not automatically mean an application regression**; the scanner likely just reached private operations for the first time. Each finding still requires TP/FP, impact, and root-cause triage.

### 21.4. 401 Does Not Count as Authenticated Execution

`GET /api/v1/invoices` returning 401 did not reach the business handler under the intended role. Conversely, a 403 on a **negative scenario** counts as validated only when positive controls pass. Never conflate the two semantics.

## 22. Tenant A/B Permission Tests: What Login-Only Scans Miss

In a **synthetic sandbox**, an endpoint intentionally allows accessing tenant B's invoice as user A to teach BOLA/IDOR. No real resources are accessed.

### 22.1. Authorization Test Matrix

| ID | User | Method/Route | Object | Expected |
|---|---|---|---|---|
| AUTHZ-01 | viewer-A | GET /invoices/{id} | A1 | 200 + A_ONLY_TEST |
| AUTHZ-02 | viewer-B | GET /invoices/{id} | B1 | 200 + B_ONLY_TEST |
| AUTHZ-03 | viewer-A | GET /invoices/{id} | B1 | Denied, no B leaked |
| AUTHZ-04 | viewer-B | GET /invoices/{id} | A1 | Denied, no A leaked |
| AUTHZ-05 | viewer-A | PATCH /invoices/{id} | A1 | Denied |
| AUTHZ-06 | editor-A | PATCH /invoices/{id} | A1 draft | Allowed |
| AUTHZ-07 | editor-A | PATCH /invoices/{id} | B1 | Denied |
| AUTHZ-08 | editor-A | PATCH /invoices/{id} | A1 paid | Denied per state policy |

**AUTHZ-01 and AUTHZ-02 are positive controls.** If B1 does not exist or `viewer-B` is not logged in, a 404 on AUTHZ-03 does not prove BOLA protection.

### 22.2. Why Generic DAST Misses BOLA

- Lacks expected **object-owner/tenant policy**.
- Sees only IDs belonging to the logged-in account.
- Lacks tenant B fixtures or test user B.
- Single-role crawler does not try other roles.
- Bugs occur across multi-step business state transitions.
- DAST checks lack an oracle for the **`B_ONLY_TEST`** marker.

Authenticated crawling **does not guarantee authorization security coverage**. Combine API security integration tests with authorized manual review.

### 22.3. Side-Effect Oracles

If PATCH returns HTTP 403 yet the database, event bus, or queue changed, the assertion **FAILs**. Check before–after state on fake fixtures, never on real user data.

## 23. Measuring BOLA, BFLA, Field-Level, and Lifecycle Authorization Separately

| Layer | Question | Representative Test |
|---|---|---|
| Authentication | Who is the caller? | `/me` identity |
| BOLA | Is user authorized for the object? | A cannot read B1 |
| BFLA | Is role authorized for the function? | Viewer cannot call admin export |
| Property-level | Is role authorized to view/edit field? | Never leak `internalCost` |
| State | Is action valid in lifecycle? | Paid invoice cannot be PATCHed |
| Revocation | Do revoked permissions take effect? | Expired membership denied |
| Cross-tenant export | Does result set respect ownership? | Export A contains zero B rows |

Separate **role presence** (logged in as four roles) from **role–operation–owner–state validation** (behaved properly across scenarios). Many roles alone do not raise security assurance.

## 24. Enabling Active Scan: Verify Safety Conditions First

**Active scanning generates requests/payloads** that can write/delete data, send emails, queue jobs, lock accounts, and generate load.

### 24.1. Minimum Prerequisites

- Explicit authorization from app owner and defined network scope.
- Fake fixtures, backups, and restore paths.
- Exclusions for live payments, destructive admin ops, and external callbacks.
- Rate, time, concurrency, and request budgets.
- Stop conditions: 5xx, 429, DB drift, unexpected outbound calls.
- On-call owner, logs, and cleanup plan.
- Separate test sessions matching exact roles/tenants.
- Separate approval for OAST/third-party traffic if used.
- **Passing auth smoke and protected handler execution.**
- CI report capture that never prints raw tokens.

### 24.2. Fix Login Only; Do Not Auto-Escalate Payloads

ZAP Automation Framework's **`activeScan` job** actively probes the app and is strictly for authorized targets. The AF template in Section 16 **omits `activeScan` intentionally**: prove auth and crawling first. If authorization is lacking, stop at manual/passive/coverage verification.

### 24.3. Responsible Test Policy Template

~~~yaml
# Internal authorization model, not a ZAP native scan plan.
authorizedScan:
  environment: isolated-staging
  owner: billing-team
  approvedBy: appsec
  allowedHosts:
    - portal.example.test
    - api.example.test
  excludedActivities:
    - real-payments
    - real-notifications
    - destructive-admin
  testIdentities: [viewer-A, viewer-B, editor-A]
  maxDurationMinutes: 20
  maxRequestsPerSecond: 2
  stopOn:
    - persistent-5xx
    - unexpected-external-request
    - fixture-db-drift
  evidenceHandling: restricted-redacted
~~~

This policy is **not enforced automatically by ZAP**. The team must translate it into real Contexts, scanner configs, network allowlists, and sandbox runbooks.

## 25. Login with CSRF, PKCE, and Client-Side State

### 25.1. Dynamic CSRF Tokens

Replaying a POST login carrying an old token can return **403** due to session mismatch.

~~~http
POST /login HTTP/1.1
Host: portal.example.test
Content-Type: application/x-www-form-urlencoded

username=viewer-A&password=[SYNTHETIC_PLACEHOLDER]&csrf=STALE_TOKEN
~~~

Use a **session-bound token/browser-auth flow**; never disable production CSRF.

### 25.2. OIDC PKCE/Nonce

Authorization Code + PKCE generates fresh **state, nonce, and code verifier/challenge** per login attempt. Recorded static requests expire. Use browser/client scripts or test API authentication strategies authorized by the IdP/service owner.

### 25.3. SPAs Holding Bearer Tokens in Memory

A traditional spider sending simple requests cannot replicate fetch interceptors and `Authorization` headers. Client Spider/browser auth or header-based test strategies are better suited. Never commit hardcoded bearers into YAML.

### 25.4. Cross-Domain IdP

Redirecting to a staging IdP may be required for login, yet **do not crawl or audit the IdP by default**. If staging points to the production IdP in violation of policy, stop and fix the test realm.

## 26. Fixing Each Symptom Based on Evidence

| Symptom | Investigate | Appropriate Fix |
|---|---|---|
| Login POST 401 | Bad credentials/identity? | Approved test user / reset credentials |
| Login POST 403 | CSRF, WAF, IdP? | Browser-based flow and safe logs |
| `/me` 401 | Cookie/Authorization lost? | Context/session management |
| `/me` wrong identity | User A/B mixed? | Separate profiles/contexts |
| `/me` returns HTML login 200 | Gateway redirect rewrite? | Identity-aware oracle |
| Logged-in on public page | Overbroad indicator | Authenticated-only marker |
| Logout undetected | Verification regex/poll | Anonymous/expired controls |
| User defined yet spider anonymous | Job omits user | Set `user` on job |
| SPA shell without APIs | JS navigation missed | Client Spider/OpenAPI |
| Client Spider fails to start | Driver/browser/runtime | Fix browser dependency |
| No invoice detail links | Missing fixtures/feature flags | Seed fake data |
| All API POSTs return 415 | Wrong body/Content-Type | OpenAPI/valid payloads |
| Rate 429 at IdP | Login loop/anti-bot | Throttle, test realm, stop |
| API lacks bearer | Client JS/token propagation | Auth strategy |
| API host outside Context | Wrong `includePaths` | Narrow allowlist |
| Stale build report | Cache/run mismatch | Enforce SHA and freshness |
| CI PASS with 0 login-only alerts | Missing coverage gate | Independent fail-closed gate |

Fix **one hypothesis at a time**, retain logs, and rerun smoke checks; never widen all scopes, disable security, and boost threads simultaneously.

## 27. Feeding ZAP Data Into a CI Coverage Gate With an Independent Denominator

A finding-count-only gate:

~~~text
if high == 0 and medium == 0:
    release = PASS
~~~

is **broken policy** when authentication and coverage remain unverified.

### 27.1. Four Layers of the Gate

1. **Run health:** scan/report completed cleanly, matching SHA/config/version, no timeouts.
2. **Authentication:** `/me` verifies user/tenant before and during crawl.
3. **Coverage:** required operations exercised; high-risk authz scenarios validated.
4. **Findings:** confirmed blockers, triage, accepted risks, and FP evidence.

### 27.2. Pseudocode

~~~text
function decide(run, inventory, assertions, alerts):
    if run.status != COMPLETE:
        return INCOMPLETE
    if run.targetBuild != expectedBuild:
        return STALE_RESULT
    if run.planHash != approvedPlanHash:
        return POLICY_REVIEW
    if not run.identityVerified:
        return AUTH_INCOMPLETE
    if not run.authSessionHealthyDuringScan:
        return AUTH_INCOMPLETE
    if run.validProtectedOperations == 0:
        return COVERAGE_GAP
    if run.missingAnyCriticalOperation:
        return COVERAGE_GAP
    if run.executionCoverage < approvedCoverageFloor:
        return COVERAGE_GAP
    if assertions.requiredSecurityFailures > 0:
        return FAIL
    if assertions.missingHighRiskScenarios > 0:
        return COVERAGE_GAP
    if alerts.hasUnwaivedBlockingIssue:
        return FAIL
    return PASS_FOR_TESTED_SCOPE
~~~

This is **internal policy pseudocode**, not native ZAP YAML. `run.identityVerified` and `validProtectedOperations` must come from **auth smoke/trace/integration harnesses**; default scanner alert reports lack business-specific metadata.

### 27.3. Exit Code 0 Does Not Guarantee Coverage

The Automation Framework can finish successfully simply because configured jobs completed. It knows nothing about **18 required operations** without an independent inventory and assertions. Run policy checks after collecting evidence rather than treating "job green" as the sole release decision.

## 28. Ordering Jobs to Fail Fast When Auth Fails

~~~mermaid
flowchart TD
    DEP["Deploy isolated staging + fake data"] --> INV["Load route/role inventory"]
    INV --> AUTH["Authentication Tester + /me smoke"]
    AUTH --> CHECK{"Identity verified?"}
    CHECK -- "No" --> STOP["INCOMPLETE; stop active scan"]
    CHECK -- "Yes" --> CRAWL["Spider/Client Spider/OpenAPI"]
    CRAWL --> COVER{"Protected handlers reached?"}
    COVER -- "No" --> GAP["COVERAGE_GAP"]
    COVER -- "Yes" --> AUDIT{"Active scan authorized?"}
    AUDIT -- "No" --> REPORT["Passive + integration evidence"]
    AUDIT -- "Yes" --> ACTIVE["Bounded active scan"]
    ACTIVE --> REPORT
    REPORT --> ASSERT["Authz security assertions"]
    ASSERT --> GATE["Coverage + findings decision"]
~~~

### 28.1. Pre-Scan Must Run on the Appropriate Runner

A manual browser on a laptop differs from a CI runner in DNS, proxy, TLS, browser, and SSO state. Pre-scan smoke tests must run under the runner's network topology or equivalent setup, pinned to target SHA and test role identity.

### 28.2. Ordering Reduces Risk and Saves Resources

If `/me` consistently returns 401, stop; there is no reason for an active scan to hammer a login page with thousands of requests. Outcome is **AUTH_INCOMPLETE**, not 0 vulnerabilities.

### 28.3. Tiered CI Cadence

- PR: Semgrep/CodeQL SAST and quick auth smoke on preview.
- Nightly: authenticated DAST + role matrix on staging.
- Release: verify target digest, required critical routes, and residual gaps.

Full deep scans do not have to block every PR synchronously, but evidence freshness, scope, and policy must be explicit.

## 29. Semgrep and CodeQL: Valuable Even When DAST Cannot Log In

While ZAP is stuck at `/login`, **SAST can still analyze source code**, including paths lacking runtime access:

- SQL string concatenation reaching query execution.
- Request-derived URLs passed to outbound HTTP clients (SSRF).
- Output encoding and user-input handling risks.
- Unsafe deserialization or input parsing.
- Hardcoded secrets or insecure cryptography, depending on rules.
- Controllers/API paths lacking clear authorization guards.
- Missing cross-tenant filters in repositories/services.
- Sensitive logging, insecure configs, and path traversal patterns.

**Do not treat a matched pattern as runtime exploit proof.** Semgrep and CodeQL depend on rules, models, parsers, and extractors; an auth check in a filter or aspect may sit outside the snippet a scanner inspects.

### 29.1. Code Snippet Requiring Authorization Review

~~~java
// Deliberately simplified, do not deploy as a complete endpoint.
@GetMapping("/api/v1/invoices/{invoiceId}")
public Invoice find(@PathVariable String invoiceId) {
    return invoiceRepository.findById(invoiceId)
        .orElseThrow();
}
~~~

Reviewers must ask whether the repository query or service layer filters by **tenant/owner**, or whether Spring Security filters enforce permissions. The snippet alone **does not prove BOLA**, yet it is a prime review target when DAST cannot reach the handler.

### 29.2. Complementary Technique Matrix

| Technique | Strength | Does Not Prove Alone |
|---|---|---|
| Semgrep | Source AST/taint patterns and custom rules | Authenticated runtime execution |
| CodeQL | Database/query source-to-sink paths | Actual session/IdP/network |
| ZAP | HTTP behavior and generic DAST checks | All business authorization rules |
| Security integration tests | Allow/deny per owner/role/state | Other exploit classes |
| OpenAPI/route inventory | Expected operations | Requests actually succeeded |
| Identity `/me` smoke | Session user/tenant | All resource access policies |

### 29.3. Do Not Use SAST to "Auto-Compensate" for a DAST Coverage Gap

If Semgrep and CodeQL report 0 findings while ZAP sees only the login page, the verdict remains **DAST_AUTH_COVERAGE_GAP**. A risk owner may accept the missing scope with compensating controls per policy, yet must record **lack of DAST runtime evidence**.

### 29.4. Also Verify SAST Health

Zero SAST findings can stem from disabled rules, unextracted Kotlin in CodeQL, skipped files from Semgrep ignore globs, or empty SARIF on failure. Every tool requires **its own coverage and health evidence**.

## 30. Similar Behavior in Burp Scanner

This principle is not unique to ZAP. In **Burp Suite Professional or Burp Suite DAST**, a **recorded login sequence** may fail to replay, causing authenticated crawling to fail while scanning continues over public pages.

Per PortSwigger documentation updated **2026-12-02**:

- **Login credentials** suit simple single-step forms; **recorded login** supports SSO/multi-step flows.
- Recorded logins include a **status checker**, and DAST offers a **pre-scan check**.
- Recorded logins rely on browser-powered authentication; browser engine failures break authenticated crawling.
- Certain MFA/CAPTCHA flows have limitations; never bypass production controls.
- Do not mix both auth methods in one scan; recorded login takes precedence when both are supplied.
- End recorded sequences on an **in-scope post-login page**, avoiding extraneous navigation or logout.
- Out-of-scope links may be followed when needed for login per docs, without turning them into audit targets.

### 30.1. Burp Diagnostic Actions

- Inspect **event logs** and status checker output.
- Replay recorded login in a controlled test realm.
- Check browser health/driver and logged-in markers.
- Verify targets match build/scan scope.
- Verify `/me` identity and reachable API handlers.
- Only then review scanner findings.

### 30.2. Do Not Confuse Editions or Licenses

Burp Community provides a manual toolkit and **lacks the full automated Burp Scanner** of Professional. Burp Suite DAST requires matching platform licenses and scan resources; missing entitlements represent **`NOT_LICENSED`**, not "DAST scanned cleanly."

## 31. Findings Appearing After Fixing Login: Handle Carefully

Suppose post-fix authenticated DAST produces four simulated alerts:

~~~text
F-001: Cookie security flag discrepancy
F-002: Reflected input candidate in invoice search
F-003: Verbose application error in export API
F-004: Potential CORS misconfiguration on private API
~~~

Not every alert is a confirmed vulnerability. Every finding needs evidence:

- Target SHA, ZAP version/rule, scan ID, scope.
- Exact route-method, test identity/role, redacted request/response.
- Expected vs. actual behavior.
- Reproduction in authorized staging.
- Mitigations, business impact, root cause.
- Triage status (TP/FP/needs review) and remediation owner.
- Post-fix regression tests and affected versions.

### 31.1. CORS Needs More Than Checking Two Headers

A response combining `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true` is invalid for credentialed cross-origin reads; browsers **block JavaScript from reading responses** on credentialed fetches receiving a wildcard ACAO. Never claim exfiltration from that header pair alone; inspect Origin reflection, credential flow, browser enforcement, and response sensitivity.

### 31.2. Reflected Input Is Not Automatically XSS

If a response reflects text and the browser renders via `textContent` or context-appropriate encoding, a scanner candidate may be unexploitable. Check dataflow/rendering context on staging; never test dangerous payloads on production.

### 31.3. BOLA May Still Go Unreported

Generic scanners lack A/B ownership policies. Run **role–tenant–object security tests** to avoid concluding that 4 alerts cover every vulnerability.

## 32. Five "Why?" Questions in Root-Cause Analysis

Use **5 Whys** as an investigative guide rather than forcing every incident into exactly five levels.

| Level | Question | Example Answer |
|---|---|---|
| Why 1 | Why were there no private findings? | Crawler did not enter private APIs |
| Why 2 | Why didn't the crawler enter? | Login/user session was invalid |
| Why 3 | Why was the session invalid? | AF spider job did not attach the configured user |
| Why 4 | Why wasn't the bad config caught? | No `/me` identity smoke check existed |
| Why 5 | Why did CI still PASS? | Quality gate only counted High/Medium alerts |

### 32.1. Three Categories of Remediation

1. **Immediate correction:** add `user` parameter, fix browser auth, Context verification, and rerun.
2. **Long-term corrective action:** `/me` smoke test, route inventory, scan health/coverage gate.
3. **Preventive action:** protected CI config, change reviews, nightly regressions, alerts on rising 302/401s.

### 32.2. Another Hypothesis Could Be the Root Cause

If the user is selected properly yet the crawler still only sees `/login`, **SameSite/cookie scope, IdP redirects, or browser drivers** may be the direct cause. Never force the "missing user" narrative; update the RCA to match actual telemetry.

### 32.3. State Impact Precisely in the RCA

Never write "the scanner didn't work" if it checked public headers normally. Write "**Authenticated private-route coverage was absent**," specifying the timeframe, builds lacking evidence, and other active controls.

## 33. Aligning Language with Leadership and Developers

Avoid writing:

> DAST is clean, no security bugs remain.

Instead write:

> This scan completed operationally but failed to enter authenticated areas. There is no evidence of private API checks. The result must be marked **INCOMPLETE_AUTH_COVERAGE** and must not be used to PASS private scope. After fixing config and verifying identity, we will rerun the scanner and required authorization scenarios.

Give developers concrete items: **`/me` 401 traces, Context user, browser login flow**. Give release managers the **security evidence gap**, untested high-risk assets, and **hold/compensating control decisions per policy**. Give auditors **run IDs, SHA, scope, coverage denominator, and owners**.

### 33.1. Do Not Blame the Wrong Party

The application is **right to reject anonymous access**; that is not a bug to "fix so DAST gets in." Provide **authorized test identities and login workflows**, never ask devs to turn off authentication.

### 33.2. Never Fabricate Causes or Exploitability

Distinguish **observations**, **hypotheses**, **verified facts**, **out-of-scope untested items**, and **remaining risk**. Confirm vulnerabilities only with code/runtime evidence and authorized impact tests.

## 34. Long-Term Monitoring: Catching Crawler Drift Back to Login

Changes that can cause regression:

- Login form/UI changes classes or selectors.
- IdP upgrade adds consent prompts.
- Test account passwords expire or rotate.
- Test realm MFA/TOTP/captcha changes.
- Shortened token TTL drops sessions mid-scan.
- SPA switches API hosts or routes.
- Cookie Domain/Path/SameSite/Secure attributes change.
- ZAP browser/driver or add-on updates.
- Context regex edited incorrectly.
- CI runner DNS/proxy/TLS/network policy changes.
- New API schema/spec not imported.
- A job drops the `user` parameter or misspells a role name.
- Feature flag/test data hides UI routes.
- Scan profile switches from deep to shallow.

### 34.1. Useful Alerts

| Trigger | Meaning | Action |
|---|---|---|
| Auth smoke `/me` fails | Lost identity assurance | Stop active DAST |
| Login redirects > threshold | Session loop or wrong scope | Review History/auth |
| Protected operation execution drops to 0 | Private DAST lost coverage | Fail gate |
| Discovered routes drop sharply | Crawler/spec/login drift | Reconcile inventory |
| Unknown/noindicator stats rise | Verification issues | Test indicators |
| Scan runtime drops from 45m to 2m | Shallow crawl likely | Inspect jobs/URLs |
| Findings drop to 0 alongside coverage drop | Insufficient basis for cleaner code | Review gate |
| Stale report or mismatched source SHA | Old data | Rerun exact build |
| New high-risk route lacks owner | Inventory gap | Add to test matrix |
| Exclusion expired | Policy invalid | Review/expire exception |

### 34.2. Do Not Set Thresholds by Request Count Alone

A crawler can fire 500 requests at login and static assets. Base thresholds on **distinct protected route-method operations and identity validation**, not raw request counts.

## 35. End-to-End Case Study: Before, Fix, After

### Phase A — Reproducing Login-Only

~~~text
Input:
  viewer-A test credentials exist in a ZAP context
  spider job runs without a user
Observation:
  /app 302 -> /login
  /me 401
  private operations exercised 0/18
  0 high/medium alerts
Decision:
  INCOMPLETE_AUTH_COVERAGE
~~~

### Phase B — Verifying and Fixing

~~~text
Actions:
  Verify username/secret in isolated test realm
  Test browser login via Authentication Tester
  Configure session/verification/Context
  Select user=viewer-A in spider and Client Spider
  Confirm /me = viewer-A, tenant-A
  Confirm own A1 readable as viewer-A
  Confirm own B1 readable as viewer-B
  Add OpenAPI inventory import for non-UI routes
~~~

### Phase C — Controlled Rerun

~~~text
Results (illustrative only):
  discovered: 16/18
  authenticated exercised: 13/18
  security oracle operations: 9/18
  authz scenarios validated: 14/24
  alerts: 4 candidates, not yet all confirmed

Verdict:
  AUTH FIX VERIFIED
  COVERAGE STILL PARTIAL
  BLOCKING DECISION DEPENDS ON HIGH-RISK GAPS AND TRIAGE
~~~

### Phase D — Closing Root Causes and Continuing

- File issues for the 5 unexercised operations.
- Prioritize the 3 unvalidated high-risk authz scenarios.
- Triage the 4 DAST findings.
- Add `/me` smoke and inventory gates.
- Save updated plan/scan IDs, target SHA, and evidence.
- Review exceptions and owner-backed integration test alternatives.
- Do not claim "DAST full pass" until policy criteria are met.

### 35.1. Proof That "Login Is Fixed" Does Not Equal a Security Pass

**Auth fix** may be VERIFIED while **DAST coverage** remains PARTIAL. They are two separate determinations—a core takeaway for DevSecOps practitioners.

## 36. Unforgettable Lesson: Verify Prerequisites Before Findings

A durable evaluation chain:

~~~text
Authorized scope
  -> target/build identity verified
  -> authentication and session health verified
  -> private endpoint inventory reconciled
  -> valid handler execution under intended roles
  -> security assertions and scan checks applied
  -> findings triaged
  -> gate decision for tested scope
~~~

If an earlier step is missing, **never use downstream outputs to assume earlier steps succeeded**. Zero final findings cannot retroactively prove login worked.

### 36.1. SAST/DAST Boundaries Remain Unchanged

- SAST analyzes code; it cannot confirm browser/session reachability to a handler.
- DAST tests running apps; it needs auth/scope/roles to reach depth.
- Integration security tests verify business policies with clear oracles.
- CI combines evidence rather than summing alerts or exit codes.

### 36.2. A Practical Operating Rule

**"The scanner reported no errors" is meaningful only when you know what the scanner actually tested.** Always carry denominators, identity, source SHA, scan health, test evidence, and explicit gaps.

## 37. Matrix of 48 Test Cases to Reproduce and Prevent Login-Only Crawls

This matrix is a **sandbox test plan**, not executed tests. Group **A** tests authentication, **B** tests crawler/discovery, **C** tests security coverage, and **P** tests pipeline/governance.

| ID | Condition to Test | Expected Verdict / Evidence |
|---|---|---|
| A01 | No auth configured in Context | Authenticated coverage absent |
| A02 | Context has user yet spider omits user | Spider misses private handlers; `AUTH_GAP` |
| A03 | Context user and spider user names match | `/me` confirms exact identity |
| A04 | Test password expired | 401/login failure; `INCOMPLETE` |
| A05 | Login form issues fresh CSRF token per session | No stale token replay; browser auth |
| A06 | OIDC/PKCE state mismatch | Auth failure logged, no bypass |
| A07 | Cookie Domain/Path not sent to API | `/me` 401; session/config gap |
| A08 | Browser has localStorage token, traditional spider lacks it | Header/JS auth gap |
| A09 | Logged-in regex matches login page | False verification needing fix |
| A10 | Logged-out indicator never matches | Unknown/noindicator; not PASS |
| A11 | JWT expires mid-scan | Re-auth/refresh or `AUTH_INCOMPLETE` |
| A12 | Log in as A yet `/me` returns identity B | Session contamination; FAIL |
| B01 | Traditional spider sees only HTML shell | Use Client Spider suited to SPA |
| B02 | Client Spider lacks browser/WebDriver | `INCOMPLETE`; do not treat 0 findings as clean |
| B03 | Crawler has user yet `/app` outside Context | Scope gap |
| B04 | API host differs from SPA host, omitted from include | API coverage gap |
| B05 | IdP redirects out of scope to production | Stop; never scan IdP |
| B06 | OpenAPI import loads all routes yet all return 401 | Discovered, not exercised |
| B07 | GET and PATCH on one path counted as one | Fix operation denominator |
| B08 | `/items/1` and `/items/2` counted as two endpoints | Normalize route template |
| B09 | API POST returns 415 | Do not count as successful handler execution |
| B10 | Feature flag/account lacks data | Seed fake fixtures / test roles |
| B11 | Admin route visible only to admin | Separate role-specific runs |
| B12 | Spider sends 1,000 requests only to `/login`/assets | Request volume is not coverage |
| C01 | `/me` 200 matches `viewer-A`/`tenant-A` | Identity positive control |
| C02 | `/me` 200 yet body is HTML login | Invalid auth smoke |
| C03 | Viewer-A GET A1 200 with right marker | Own-positive validated |
| C04 | Viewer-B GET B1 200 with right marker | Resource B exists |
| C05 | Viewer-A GET B1 403 and positives pass | Potential valid negative oracle |
| C06 | Viewer-A GET B1 404 when B1 does not exist | Not validated |
| C07 | Viewer-A GET B1 returns `B_ONLY_TEST` | Confirmed lab BOLA FAIL |
| C08 | Viewer GET admin-only route returns 200 | Investigate BFLA |
| C09 | Editor PATCH paid invoice returns 200 | State authorization fail if prohibited by policy |
| C10 | Denied PATCH returns 403 yet DB changes | No-side-effect oracle FAIL |
| C11 | API scanned as admin, viewer untested | Role-scenario coverage gap |
| C12 | ZAP 0 alerts yet authz test fails | Security gate FAIL |
| P01 | Job completed with 0 alerts, no `/me` smoke | `INCOMPLETE_AUTH_COVERAGE` |
| P02 | ZAP warns/errors while CI uses `continue-on-error` | Tool health policy fail |
| P03 | DAST report belongs to old build SHA | `STALE_RESULT` |
| P04 | OpenAPI denominator shrinks without change approval | Inventory review |
| P05 | New high-risk route lacks security oracle | `COVERAGE_GAP` |
| P06 | Active scan hits destructive out-of-scope route | STOP / safety incident |
| P07 | Findings rise after auth fix | Check coverage before claiming regression |
| P08 | Authentication Statistics `noindicator` across run | Verification needs configuration |
| P09 | Client Spider runs yet all API calls 401 | Auth unfixed; no PASS |
| P10 | CI gate checks only 0 High alerts | False-green risk, fix policy |
| P11 | Test token leaked into public artifact | Security incident, revoke/rotate |
| P12 | Owner-approved exclusion with passing alternative test | Report scoped compensating evidence |

### 37.1. Individual Test Case Worksheet Template

~~~yaml
# Internal worksheet, not ZAP Automation Framework YAML.
testCaseId: "A03"
targetBuild: "DEMO-SHA"
context: "billing-staging"
testUser: "viewer-A"
expected: "/me 200 JSON identity viewer-A tenant-A"
actual: "NOT_RUN"
status: "NOT_TESTED"
evidence: "restricted://test/A03"
owner: "appsec"
reviewDate: "YYYY-MM-DD"
~~~

### 37.2. Do Not Mix Result Statuses

| Status | When Used |
|---|---|
| PASS | Expected behavior confirmed with sufficient evidence |
| FAIL | Expected security policy violated |
| NOT_TESTED | Not yet run, no conclusion |
| INCOMPLETE | Auth/tool/environment/report error |
| COVERAGE_GAP | Required routes/roles/scenarios untested |
| EXCLUDED_BY_POLICY | Scoped out with alternative test |
| STALE_RESULT | Wrong SHA/build/config |
| FP_REVIEWED | Scanner finding proven false |
| RISK_ACCEPTED | Real issue accepted by authorized approver |

A **NOT_TESTED** or **INCOMPLETE** case never counts as PASS regardless of 0 scanner alerts.

## 38. Twenty-Four Scenario Exercises with Solutions

### Exercise 1 — Scan Reports 0 Alerts While Traffic Shows Only `/login`

**Scenario:** CI scan completes with 0 High, yet HTTP History shows 90% of requests hitting login/static assets.

**Solution:** Check inventory and `/me` identity. Without private handler evidence, mark **INCOMPLETE_AUTH_COVERAGE**; do not grant PASS for 0 High.

### Exercise 2 — Context Has an Account Yet Crawler Stays Anonymous

**Scenario:** `viewer-A` is defined in Context, yet the spider job specifies no user.

**Solution:** Check the job's **`user`** parameter, select `viewer-A` in the matching Context, rerun auth smoke, verify `/me`, then crawl.

### Exercise 3 — Manual Login Works, ZAP Fails

**Scenario:** A developer's browser logs in fine, yet ZAP automation `/me` gets 401.

**Solution:** ZAP maintains its own session/context. Use Authentication Tester and check Cookie/`Authorization`, domain/path, and session management; never reuse personal cookies.

### Exercise 4 — Form POST Login Returns 403

**Scenario:** ZAP replays an old CSRF token.

**Solution:** Use browser login or session-fresh token handling inside the test realm. Never disable production CSRF to let scans pass.

### Exercise 5 — Redirect to Test IdP

**Scenario:** OIDC flow redirects to `idp.example.test` outside Context.

**Solution:** Distinguish a **login dependency** from **active scan scope**; allow the login flow if authorized without crawling/auditing the IdP by default.

### Exercise 6 — Redirect to Production IdP

**Scenario:** Staging unexpectedly sends the crawler to the production IdP.

**Solution:** Stop immediately, fix staging realm/redirect config and egress allowlists. Never use production credentials to proceed.

### Exercise 7 — Login Page Returns HTTP 200

**Scenario:** `GET /api/v1/me` returns 200 with `Content-Type: text/html` and a Sign in form.

**Solution:** Identity smoke FAILs. Require matching JSON user/tenant markers; never count HTTP status alone as exercised.

### Exercise 8 — High `unknown` in ZAP Authentication Statistics

**Scenario:** High `unknown` counts while the scanner lacks a logged-in regex.

**Solution:** Check verification configuration. Validate `/me` positive and expired negative controls alongside per-component stats.

### Exercise 9 — Logged-In Regex Matches Both Pages

**Scenario:** Pattern "Welcome" appears on both the login page and dashboard.

**Solution:** False logged-in indicator. Pick a marker exclusive to authenticated responses; verify both authenticated and logged-out states before scanning.

### Exercise 10 — Token Expires Mid-Scan

**Scenario:** First 10 minutes succeed, then all API calls return 401.

**Solution:** Check TTL, refresh/re-auth, mid-scan `/me`, and failure ratios. Report PARTIAL/`AUTH_INCOMPLETE`, retaining only valid pre-expiry evidence and never counting 401s as successful executions.

### Exercise 11 — Traditional Spider Misses SPA APIs

**Scenario:** HTML has only a shell; JS invokes the invoice API.

**Solution:** Run Client Spider and manual browser network inspection; add OpenAPI inventory/import. Fix auth first.

### Exercise 12 — Using AJAX Spider Based on an Old Guide

**Scenario:** Legacy docs claim AJAX Spider is the only option for SPAs.

**Solution:** Check current ZAP version/docs; newer docs favor Client Spider for modern apps, though you should still verify add-ons and test actual capability.

### Exercise 13 — OpenAPI Import 100%, `/me` 401

**Scenario:** 18/18 operations imported yet no handler is reached.

**Solution:** Discovery is 100% while authenticated execution is 0%; fix auth and request shapes before claiming the API was scanned.

### Exercise 14 — API POST Returns 415

**Scenario:** Scanner finds the export route yet body/Content-Type violates contract.

**Solution:** Supply OpenAPI-valid bodies and fixtures or a dedicated harness. Do not count the operation as exercised yet.

### Exercise 15 — Single Admin Account Sees Every Menu

**Scenario:** Crawler uses admin, sees 18 operations, and team claims 100% role coverage.

**Solution:** Only the admin role was tested. Add viewer/editor/tenant tests and object-owner negative scenarios; admin crawls miss BFLA/BOLA.

### Exercise 16 — Viewer-A GET B1 Returns 404

**Scenario:** QA declares BOLA fixed from a single 404.

**Solution:** Prove `viewer-B` GET B1 succeeds, `viewer-A` GET A1 succeeds, and identities are valid; a 404 for a non-existent resource proves nothing about authorization.

### Exercise 17 — Denied PATCH Still Queues Job

**Scenario:** HTTP 403 returned while an export job lands in the queue.

**Solution:** Security assertion FAILs. Use no-side-effect oracles on fake DB/queues and enforce authorization before state mutations.

### Exercise 18 — Active Scan Starts Before Auth Smoke

**Scenario:** Pipeline fires `activeScan` right after deploy without checking `/me`.

**Solution:** Reorder jobs; gate active work behind auth smoke, coverage gates, rate/safety controls, and scope authorization.

### Exercise 19 — Findings Spike After Auth Fix

**Scenario:** Alert count jumps from 0 to 4 with unchanged code.

**Solution:** Scanner likely just reached private endpoints; do not assume a code regression. Compare inventories, scan configs, coverage, and each finding.

### Exercise 20 — SAST Clean So DAST Dropped

**Scenario:** CodeQL/Semgrep report 0 findings while ZAP is login-only.

**Solution:** SAST alone cannot replace DAST runtime checks. Report the DAST coverage gap; independently verify SAST health/rules and run alternative tests when needed.

### Exercise 21 — CI Parses a Stale Report

**Scenario:** ZAP fails yet last week's report remains on disk, and the parser reads it.

**Solution:** Require matching run ID, timestamp, SHA, and plan hash; stale reports put the gate in `INCOMPLETE`/`STALE_RESULT`.

### Exercise 22 — Query Parameters Inflate URL Counts

**Scenario:** Spider logs 500 URLs from invoice ID and pagination parameters.

**Solution:** Normalize route-method operations and test IDs in object-owner scenarios. Raw request/URL variants must not alter the denominator.

### Exercise 23 — Proposal to Disable Staging Auth So Scanner "Reaches Everything"

**Scenario:** Developer suggests turning off authentication so DAST runs faster.

**Solution:** Eliminates authz testing and distorts security behavior. Keep production-equivalent auth and provide authorized test realms/identities; any isolated test adaptation requires an owner and explicit caveats.

### Exercise 24 — Endpoint Excluded Because It Is Destructive

**Scenario:** `DELETE /payments` is excluded despite being in the inventory.

**Solution:** Mark `EXCLUDED_BY_POLICY` with owner/approval and test via an isolated integration fixture. Never silently delete operations from the denominator to hit 100%.

## 39. Thirty Self-Assessment Questions and Answers

**Q1.** Why can 0 DAST alerts occur even when the app is vulnerable?

**A:** The scanner may never reach target areas due to auth/crawl/scope issues, lack enabled checks, or miss required runtime state.

**Q2.** What does an HTTP 302 to `/login` usually suggest?

**A:** A missing valid session, though you must inspect redirects, Context, auth guards, and routing before concluding.

**Q3.** If `/api/v1/me` returns 401, is authenticated execution coverage achieved?

**A:** No for that identity scenario; 401 may be expected only in a dedicated negative anonymous test.

**Q4.** Why is HTTP 200 returning login HTML not API success?

**A:** Status 200 does not prove a JSON handler or right identity; verify schema and markers.

**Q5.** What does a ZAP Context contain?

**A:** URLs/include-exclude scope, authentication/session/verification settings, and users.

**Q6.** Does having a Context user guarantee the spider uses it?

**A:** No; the job itself must be configured with the corresponding user for authenticated crawling.

**Q7.** Why is Authentication Tester important?

**A:** It verifies ZAP can log in, capture a session, and verify state before automation rather than trusting credentials look valid.

**Q8.** What makes a good logged-in indicator?

**A:** It appears exclusively when genuinely authenticated and has clear negative controls; ideally it verifies user/tenant identity.

**Q9.** What do `unknown` and `noindicator` in Authentication Statistics mean?

**A:** Verification is unclear or missing indicators; inspect config/responses rather than assuming logged-in.

**Q10.** What does high `loggedinandout` usually indicate?

**A:** Both indicators match simultaneously or regexes are flawed and need fixing.

**Q11.** Why is Browser-Based auth suited to SPAs/SSO?

**A:** It can execute JS and multi-step login actions per add-on/version, while still needing smoke tests and proper context.

**Q12.** How does Traditional Spider differ from Client Spider?

**A:** Traditional spider parses HTML links rapidly, whereas Client Spider explores modern JS app behavior more effectively per docs.

**Q13.** Does Client Spider fix broken login automatically?

**A:** No. It still requires valid Context, User, and session handling.

**Q14.** What does 100% OpenAPI import prove?

**A:** Operations were parsed from the spec; it does not prove execution, authentication, or security validation.

**Q15.** Why use a route–method denominator?

**A:** GET and PATCH on the same path have distinct behavior and authorization rules.

**Q16.** How does authenticated execution differ from discovered?

**A:** Exercised requires valid identity/body/state reaching the handler; discovered only means a URL or operation was identified.

**Q17.** Is `/me` 200 with the right user enough for BOLA coverage?

**A:** No. You need positive–negative object-owner/tenant scenarios.

**Q18.** What is the positive control for B1?

**A:** Authorized `viewer-B` calls GET B1 and receives the expected `B_ONLY_TEST`.

**Q19.** Why is `viewer-A` GET B1 returning 403 incomplete without checking side effects?

**A:** A denied request might still mutate the DB or queue before raising an error; check state oracles.

**Q20.** Does ZAP know the expected authorization matrix on its own?

**A:** Not by default; generic DAST needs security integration tests or manual oracles.

**Q21.** How can SAST help while ZAP is stuck at login?

**A:** It analyzes code paths and candidates independent of runtime reachability, though it does not replace authenticated DAST.

**Q22.** Do 0 CodeQL/Semgrep findings cure a ZAP auth gap?

**A:** No. They test different layers and must report statuses separately.

**Q23.** When should `activeScan` run?

**A:** Only after authorization, auth smoke, sufficient scope/rate/fixtures/stop conditions, and explicit active scan approval.

**Q24.** Is exit code 0 enough to PASS CI?

**A:** No. Require scan health, target SHA, auth, endpoint execution, security oracles, and findings policy.

**Q25.** If alerts rise after fixing auth, did the code just regress?

**A:** Not necessarily. The scanner may simply be seeing the private attack surface for the first time.

**Q26.** What is a major systemic cause of false-green CI?

**A:** Gates checking only 0 alerts or scan completion without auth and coverage evidence.

**Q27.** When Burp recorded login fails, does the whole scan always fail?

**A:** No; per PortSwigger docs, scanning can proceed over public content, requiring status checkers and coverage assertions.

**Q28.** Why not scan a production IdP during a login workflow?

**A:** A login dependency does not grant permission to audit a third-party/production IdP; restrict scan scope.

**Q29.** How does `INCOMPLETE` differ from security `FAIL`?

**A:** `INCOMPLETE` indicates missing evidence due to tooling or auth; `FAIL` means a security assertion failed or a confirmed blocker exists.

**Q30.** What belongs in a strong report for this case?

**A:** Verified root cause, run/build/plan IDs, redacted HTTP/auth evidence, before/after coverage, remaining gaps, owners, corrective/preventive actions, and retest outcomes.

## 40. DAST Audit Checklist When the Crawler Sees Only Login

### A. Authorization, Scope, and Safety

- [ ] Scanner targets only the staging environment approved by the owner.
- [ ] API/portal/IdP hosts classified as authorized targets vs. auth dependencies.
- [ ] No active scanning of out-of-scope IdPs or partners.
- [ ] Test identities and tenants use synthetic data, never real customers.
- [ ] Testing permissions approved per HTTP method (GET/POST/PATCH/DELETE).
- [ ] Destructive paths excluded and covered by alternative security tests.
- [ ] Rate/time/concurrency budgets and stop conditions defined.
- [ ] Test data reset/cleanup and on-call owner assigned.
- [ ] No real JWTs/cookies/passwords captured in reports.
- [ ] Active DAST checks kept off until auth and scope are validated.
- [ ] Scanner version/add-ons and browser/driver compatibility verified.
- [ ] Tool licenses never treated as authorization to scan arbitrary hosts.

### B. Inventory and Pre-Scan Baseline

- [ ] Source/build SHA and deployment digest recorded.
- [ ] Canonical route-method inventory obtained from API owner/route map.
- [ ] REST GET and PATCH on the same path counted as two operations.
- [ ] Public operations separated from protected operations.
- [ ] GraphQL/WebSocket/gRPC/async operations included if used.
- [ ] High-risk resources, tenant roles, and ownership matrix defined.
- [ ] Expected security positive/negative controls specified.
- [ ] Feature flags/test fixtures ensure UI exposes intended flows.
- [ ] Imported API schema points to test host, not production.
- [ ] Inventory matches the exact application version under test.
- [ ] Excluded routes documented in a ledger.
- [ ] Denominator kept independent of crawler site maps and alert reports.

### C. Context, Authentication Tester, and Sessions

- [ ] Context URLs and include/exclude regexes match portal and API.
- [ ] IdP treated as approved login dependency, not mixed into scan targets.
- [ ] Context configures an auth method suited to the app.
- [ ] Context configures Session Management matching cookie/header/script.
- [ ] Context contains users with test credentials from a secret store.
- [ ] Authentication Tester succeeds in the sandbox.
- [ ] Authentication Tester does not accidentally overwrite critical Contexts.
- [ ] Headless browser/driver and TLS trust work on the CI runner.
- [ ] CSRF token/login flow avoids stale replay.
- [ ] SSO state/nonce/PKCE flows handled properly.
- [ ] Production MFA/CAPTCHA never bypassed for scanning.
- [ ] Cookie Domain, Path, SameSite, Secure, and expiry verified.
- [ ] Bearer headers sent properly to API host/context where needed.
- [ ] Users A and B do not accidentally share tokens or cookie jars.
- [ ] Logout/expired session detection works.
- [ ] No hardcoded secrets in YAML or CI logs.

### D. Verification and HTTP Evidence

- [ ] `GET /me` returns expected JSON identity/tenant.
- [ ] Anonymous `/me` is denied per policy.
- [ ] Expired tokens are not misclassified as logged-in.
- [ ] Logged-in indicator does not match public HTML login pages.
- [ ] Logged-out indicator validated with negative controls.
- [ ] `loggedinandout`/`noindicator`/`unknown` reviewed.
- [ ] ZAP Authentication Statistics inspected per `spider`/`ascan` component.
- [ ] Mid-scan identity/session health check included.
- [ ] `GET own A1` succeeds containing marker A.
- [ ] `GET own B1` as `viewer-B` succeeds containing marker B.
- [ ] Cross-tenant negative controls paired with positive controls.
- [ ] 302/303 `Location` chains inspected.
- [ ] 401/403/415/429 interpreted in context.
- [ ] HTTP 200 returning HTML login never counted as API success.
- [ ] Cookies/tokens redacted in HTTP History.
- [ ] Evidence shows requests reached protected handlers, not just middleware.

### E. Crawler, Import, and Scan Modes

- [ ] Spider job attaches the exact Context user name.
- [ ] Client Spider job attaches the user if SPA requires it.
- [ ] Traditional vs. Client Spider chosen based on actual app behavior.
- [ ] Legacy AJAX Spider used only with version-specific justification.
- [ ] Browser crawling stays within allowed scope.
- [ ] No login loops occur during the scan.
- [ ] API definition imported with right servers and operations.
- [ ] Imported operations never called exercised when returning all 401s.
- [ ] POST/PATCH bodies and Content-Types match schemas.
- [ ] Scan config records enabled passive/active checks.
- [ ] Bounded active scan separately approved by app owner.
- [ ] OAST/redirects/external calls governed by egress policy.
- [ ] Scanner warnings/errors/timeouts collected and classified.
- [ ] Site map reconciled against inventory with missing items listed.
- [ ] Client/SPA routing and feature flags evaluated per role.

### F. Business Authorization and Test Data

- [ ] At least two identities across two synthetic tenants exist.
- [ ] Resource fixtures A1/B1 exist and are valid.
- [ ] Own-positive assertions exist for both A and B.
- [ ] Cross-tenant negative assertions run A→B and B→A.
- [ ] Function-level role-negative tests exist.
- [ ] Property-level security assertions cover sensitive fields.
- [ ] Lifecycle state tests cover draft/paid/export transitions.
- [ ] No-side-effect assertions check denied writes.
- [ ] Admin crawls never treated as testing viewer/editor permissions.
- [ ] Role-presence separated from role-scenario coverage.
- [ ] Negative 403/404 validated only when controls pass.
- [ ] Gaps assigned owners and due dates.
- [ ] Generic scanner findings not merged with business policy assertions.

### G. CI/CD, Reporting, and Governance

- [ ] Source SHA, target build, scanner version, and plan hash recorded.
- [ ] Report belongs to the current run, not cached/stale.
- [ ] Scanner failure, auth failure, and security findings have distinct statuses.
- [ ] CI blocks or triggers review when `/me` fails.
- [ ] CI detects when protected execution equals 0.
- [ ] CI enforces a coverage floor approved by the risk owner.
- [ ] High-risk missing route/role cases have dedicated hard gates.
- [ ] Coverage reports expose numerators, denominators, and exclusions.
- [ ] Zero alerts alone never triggers a security PASS.
- [ ] Semgrep/CodeQL SAST reports separate evidence/health, never replacing DAST.
- [ ] Authentication Stats used as signals, not business oracles.
- [ ] New findings post-auth fix triaged based on evidence.
- [ ] Duplicate findings deduplicated while preserving provenance.
- [ ] Approved risk exceptions include owner, expiry, and compensating controls.
- [ ] Scan profile, Context, authentication, and CI policy changes undergo review.
- [ ] Regression tests guard against dropping the `user` parameter or breaking login selectors.
- [ ] Alerts trigger if login redirects spike or scan runtime drops suddenly.
- [ ] Secrets/PII redacted; evidence has ACLs and retention policies.
- [ ] Incident report includes corrective and preventive actions.
- [ ] Release verdict applies strictly to **tested scope/build**, not the entire system.

## 41. Investigation and Handoff Report Template

The template below is for internal incident/work tracking; **it is neither a ZAP AF plan nor a real scan report**.

~~~yaml
incident:
  id: "DAST-LOGIN-ONLY-DEMO-001"
  title: "DAST Finds Nothing Because the Crawler Only Reached the Login Page"
  date: "2026-12-07"
  environment: "isolated-staging"
  classification: "INCOMPLETE_AUTHENTICATED_COVERAGE"
  affectedService: "Billing Portal"
  affectedBuild: "DEMO-BUILD-SHA"
  owner: "appsec-and-billing-team"
  approvedScopeRef: "restricted://scan-authorization"

observed:
  zapVersion: "RECORD_ACTUAL_VERSION"
  zapPlanHash: "RECORD_ACTUAL_HASH"
  ciRunId: "DEMO-CI-RUN"
  jobStatus: "COMPLETE"
  highAlerts: 0
  mediumAlerts: 0
  loginRedirectsObserved: true
  identitySmokeStatus: 401
  authenticationStatus: "NOT_VERIFIED"
  networkEvidenceRef: "restricted://history/redacted"
  authStatisticsRef: "restricted://auth-stats"

coverageBefore:
  expectedRestOperations: 18
  discoveredOperations: 2
  authenticatedExercisedOperations: 0
  requiredAuthorizationScenarios: 24
  validatedAuthorizationScenarios: 0
  verdict: "INCOMPLETE_AUTH_COVERAGE"

rootCause:
  symptom: "ZAP only reaches login/static pages"
  directlyObserved: "No authenticated /me response"
  candidateCause: "Spider user not selected or auth flow failed"
  verifiedRootCause: "RECORD_AFTER_INVESTIGATION"
  systemicCause: "CI gate considered zero alerts sufficient"
  confidence: "PENDING"

correctiveActions:
  - action: "Validate ZAP Authentication Tester flow"
    owner: "appsec"
    evidence: "NOT_EXECUTED"
  - action: "Select configured user in spider/Client Spider jobs"
    owner: "platform"
    evidence: "NOT_EXECUTED"
  - action: "Verify /me identity and A/B positive controls"
    owner: "billing-team"
    evidence: "NOT_EXECUTED"
  - action: "Compare protected route-method inventory"
    owner: "api-owner"
    evidence: "NOT_EXECUTED"

preventiveActions:
  - action: "Add fail-closed auth/coverage quality gate"
    owner: "devops"
  - action: "Protect ZAP Context/CI policy changes"
    owner: "appsec"
  - action: "Add nightly login/session regression smoke"
    owner: "platform"

coverageAfter:
  discoveredOperations: "RECORD_ACTUAL"
  authenticatedExercisedOperations: "RECORD_ACTUAL"
  validatedAuthorizationScenarios: "RECORD_ACTUAL"
  highRiskGaps: "RECORD_LIST"
  verdict: "NOT_YET_DETERMINED"

releaseDecision:
  status: "INCOMPLETE"
  approvedBy: "RECORD_AUTHORIZED_ROLE"
  nextReviewDate: "YYYY-MM-DD"
  caveat: "No security pass without verified protected coverage"
~~~

### 41.1. Turning the Template Into a Real Report

1. Capture **actual HTTP History and job logs** after redaction.
2. Fill `verifiedRootCause` only when backed by evidence; do not prematurely promote `candidateCause`.
3. Attach matching scan ID, build SHA, plan hash, and exact report.
4. Populate the inventory denominator from the API owner, not ZAP's crawler.
5. Record `/me` identity, positive controls, and verified operation counts.
6. Explicitly list **NOT_TESTED/INCOMPLETE/EXCLUDED_BY_POLICY** cases.
7. Separate **auth fix verified** from **overall security gate pass**.
8. Assign corrective/preventive actions with concrete due dates.
9. Approve releases solely under active organizational policy.
10. Watch for regressions whenever IdP, SPA, cookies, or scanner versions change.

### 41.2. Summary Snippet for the Development Team

> The previous DAST run produced no evidence of testing post-login APIs. HTTP History shows the crawler focused on `/login`, while `/api/v1/me` failed to verify the test identity. We will revalidate Context/User/verification with Authentication Tester, retry with a scoped crawler, and reconcile against the route-method inventory. Until private handler execution and required authorization checks pass, the status is **INCOMPLETE_AUTH_COVERAGE**, not **NO_VULNERABILITIES**.

### 41.3. Scope of Answers for Audit and Stakeholders

- **Verified:** job execution, HTTP traces, current auth status, route inventory.
- **Unverified:** root cause if further logs/indicators are needed.
- **Risk:** private API scan coverage missing, business authorization tests unexecuted.
- **Active controls:** SAST/other integration tests, with their own limitations.
- **Action:** fix auth, restore coverage, run approved tests, triage findings.
- **Release status:** governed by policy and risk owner, not inferred from scanner alerts.

## 42. Official References

The sources below are authoritative places to verify **syntax, tool behavior, and version limits**. All case study figures and internal YAML reports in this lesson are strictly illustrative. PortSwigger documentation on recorded logins lists an update date of **2026-12-02**; ZAP capabilities depend on actual **core and add-on versions**.

### OWASP ZAP — Authentication and Verification

- [ZAP — Authentication Overview](https://www.zaproxy.org/docs/authentication/) — approaches for authenticated scanning.
- [ZAP — Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — Context/auth methods, statistics, and GUI pre-testing advice.
- [ZAP — Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/) — Browser Based, auto-detect, and helper workflows.
- [ZAP — Authentication Tester Dialog](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/auth-tester/) — testing auth and sessions, plus Context caveats.
- [ZAP — Browser Based Authentication](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/browser-auth/) — browser steps, `browserId`, and AF config.
- [ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — `loggedin`/`loggedout`/`unknown`/`noindicator` per component.
- [ZAP — Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — Context, users, verification, session management, and parameters.
- [ZAP — Use the Authenticated Context](https://www.zaproxy.org/docs/authentication/use-the-context/) — exporting contexts, jobs with users, headless browsers.
- [ZAP — Authentication Tester Workflow](https://www.zaproxy.org/docs/authentication/run-auth-tester/) — testing Browser Based auth before automation.

### OWASP ZAP — Crawlers, API Imports, and CI

- [ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan jobs, `-autorun`, job ordering, and reports.
- [ZAP — Spider Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — spider job, `context`/`user`/`maxDuration`.
- [ZAP — Client Side Integration Automation](https://www.zaproxy.org/docs/desktop/addons/client-side-integration/automation/) — `spiderClient` for modern web apps.
- [ZAP — AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — capabilities and notes regarding Client Spider.
- [ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — API import, targets, and `openapi.urls.added`.
- [ZAP — OpenAPI Automation Framework](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) — `openapi` job, `apiFile`/`apiUrl`/`user`/`targetUrl`.
- [ZAP — Active Scan Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/) — `activeScan` strictly for authorized targets.
- [ZAP — Client Spider](https://www.zaproxy.org/docs/desktop/addons/client-side-integration/client-spider/) — browser/client crawling.
- [ZAP — Authentication Statistics API](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — component-level statistics.

### Burp Suite — A Comparable Case

- [PortSwigger — Authenticated Scanning](https://portswigger.net/burp/documentation/scanner/authenticated-scanning) — login credentials vs. recorded sequences.
- [PortSwigger — Recorded Login Sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences) — SSO/multi-step flows and recording.
- [PortSwigger — Best Practices for Recorded Logins](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice) — browsers, MFA, and login-only risks.
- [PortSwigger — Troubleshooting Recorded Logins](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/troubleshooting-recorded-logins) — event logs/status checker/replay.
- [PortSwigger — DAST Recorded Logins](https://portswigger.net/burp/documentation/dast/user-guide/scanning-web-apps/configure-authentication/recorded-logins) — status checker/pre-scan checks.

### SAST, API Security, and Verification Methodology

- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST patterns/taint and CI.
- [CodeQL Documentation](https://codeql.github.com/docs/) — source analysis, databases, and dataflow queries.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — testing authentication, sessions, and authorization.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — BOLA, BFLA, and API security.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny-by-default, least privilege, and authorization verification.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — canonical API operation inventory.

**Conclusion:** The scenario **"DAST finds nothing because the crawler only reached the login page"** is neither a victory for security controls nor proof of a weak DAST engine. It is a problem of **authenticated reachability and evidence quality**. Use **ZAP Authentication Tester, Context/User, verification indicators, HTTP History, Client Spider, and OpenAPI** to prove the crawler enters private territory; then measure **discovery → authenticated execution → security validation** against an independent inventory. Enforce these checks in a fail-closed CI gate, keep Semgrep/CodeQL as complementary SAST layers, and use security integration tests for role/tenant/ownership rules. A 0-alert result is meaningful only when you know **exactly which APIs, login sessions, and security scenarios the scanner verified**.
